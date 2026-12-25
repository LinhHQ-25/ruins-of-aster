using System.Collections.Concurrent;
using System.Collections.Immutable;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Emit;
using Microsoft.CodeAnalysis.Text;

namespace UnityCompileCheck;

/// <summary>
/// Builds a "reference assembly" (metadata only, no IL bodies) from real C# sources.
///
/// Roslyn's metadata-only emit never binds method bodies, field initialisers or
/// property initialisers, so only *declaration* errors (signatures, base types,
/// attributes, constants, default parameter values, constraints, usings) can block
/// it. Such errors happen because the Unity sources reference native-generated
/// code, private third-party DLLs, missing packages, etc. They are fixed iteratively
/// by deleting the smallest enclosing syntax unit (attribute, using, base-type entry,
/// constraint, member, enum member, or - last resort - type). Every deletion is logged.
/// </summary>
public sealed class StubBuildRequest
{
    public string AssemblyName = "";
    public List<string> Files = new();
    public List<string> Defines = new();
    public List<MetadataReference> References = new();
    public bool AllowUnsafe = true;
    public string OutputPath = "";
    public string LogPath = "";
    public string SourceRootForLog = "";
    public int MaxIterations = 80;
    /// <summary>Extra source text added to the compilation (polyfills etc).</summary>
    public List<(string path, string text)> ExtraSources = new();
    /// <summary>Optional map file to record "full type name -> source file" (used for module checks).</summary>
    public string TypeMapPath = "";
}

public sealed class StubBuildResult
{
    public bool Success;
    public int Iterations;
    public int RemovedCount;
    public int RemovedPublicCount;
    public List<string> FatalMessages = new();
}

public static class StubBuilder
{
    static readonly string Polyfills = @"
namespace System.Runtime.CompilerServices
{
    internal static class IsExternalInit { }
}
";

    public static StubBuildResult Build(StubBuildRequest req)
    {
        var result = new StubBuildResult();
        var log = new List<RemovalRecord>();
        var parseOptions = new CSharpParseOptions(LanguageVersion.Preview, DocumentationMode.None,
            SourceCodeKind.Regular, req.Defines.Distinct());

        var sw = System.Diagnostics.Stopwatch.StartNew();
        var trees = req.Files
            .AsParallel().AsOrdered()
            .Select(f => CSharpSyntaxTree.ParseText(SourceText.From(File.ReadAllText(f), Encoding.UTF8), parseOptions, path: f))
            .ToList();
        foreach (var (p, t) in req.ExtraSources)
            trees.Add(CSharpSyntaxTree.ParseText(SourceText.From(t, Encoding.UTF8), parseOptions, path: p));
        if (!req.ExtraSources.Any(e => e.text.Contains("class IsExternalInit")))
            trees.Add(CSharpSyntaxTree.ParseText(SourceText.From(Polyfills, Encoding.UTF8), parseOptions, path: "<stubgen-polyfills>.cs"));

        // Parse errors cannot be fixed by deleting declarations in a sane way: report but continue
        foreach (var t in trees)
            foreach (var d in t.GetDiagnostics().Where(d => d.Severity == DiagnosticSeverity.Error).Take(3))
                Console.WriteLine($"  [parse] {d}");

        var compOptions = new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary,
            allowUnsafe: req.AllowUnsafe,
            nullableContextOptions: NullableContextOptions.Disable,
            concurrentBuild: true,
            deterministic: true,
            reportSuppressedDiagnostics: false,
            generalDiagnosticOption: ReportDiagnostic.Default,
            specificDiagnosticOptions: new Dictionary<string, ReportDiagnostic>
            {
                // Things which are errors only because nothing is bound
                ["CS0626"] = ReportDiagnostic.Suppress,
            });

        CSharpCompilation comp = null;
        int iter = 0;
        for (; iter < req.MaxIterations; iter++)
        {
            comp = CSharpCompilation.Create(req.AssemblyName, trees, req.References, compOptions);
            var errors = comp.GetDeclarationDiagnostics().Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
            if (errors.Count == 0)
            {
                // Final check: metadata-only emit can report a few extra things
                using var ms = new MemoryStream();
                var emit = comp.Emit(ms, options: new EmitOptions(metadataOnly: true, includePrivateMembers: true));
                errors = emit.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
                if (emit.Success && errors.Count == 0)
                    break;
                if (errors.Count == 0)
                {
                    result.FatalMessages.Add("emit failed without errors");
                    break;
                }
            }
            Console.WriteLine($"  [{req.AssemblyName}] iteration {iter + 1}: {errors.Count} declaration errors ({sw.Elapsed.TotalSeconds:F0}s)");

            var plan = new Dictionary<SyntaxTree, FixPlan>();
            var unfixable = new List<Diagnostic>();
            foreach (var d in errors)
            {
                if (!d.Location.IsInSource) { unfixable.Add(d); continue; }
                var tree = d.Location.SourceTree;
                if (!plan.TryGetValue(tree, out var fp)) plan[tree] = fp = new FixPlan();
                if (!PlanFix(tree, d, fp, log, req)) unfixable.Add(d);
            }
            if (unfixable.Count > 0)
            {
                foreach (var d in unfixable.Take(20))
                    result.FatalMessages.Add("unfixable: " + d);
                if (plan.Count == 0) break;
            }
            // Apply
            var newTrees = new List<SyntaxTree>(trees.Count);
            foreach (var t in trees)
            {
                if (plan.TryGetValue(t, out var fp) && (fp.Remove.Count > 0 || fp.Replace.Count > 0))
                {
                    var root = t.GetRoot();
                    var rewritten = new FixRewriter(fp).Visit(root);
                    newTrees.Add(t.WithRootAndOptions(rewritten, t.Options));
                }
                else newTrees.Add(t);
            }
            trees = newTrees;
        }
        result.Iterations = iter + 1;

        if (comp == null) { result.FatalMessages.Add("no compilation"); return result; }
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(req.OutputPath))!);
        using (var fs = File.Create(req.OutputPath))
        {
            var emit = comp.Emit(fs, options: new EmitOptions(metadataOnly: true, includePrivateMembers: true));
            result.Success = emit.Success;
            if (!emit.Success)
                foreach (var d in emit.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).Take(30))
                    result.FatalMessages.Add(d.ToString());
        }
        if (!result.Success) { try { File.Delete(req.OutputPath); } catch { } }

        // Type map (namespace-qualified type name -> source file) for module checks
        if (!string.IsNullOrEmpty(req.TypeMapPath) && result.Success)
        {
            var sb = new StringBuilder();
            foreach (var t in trees)
            {
                if (string.IsNullOrEmpty(t.FilePath) || t.FilePath.StartsWith("<")) continue;
                var rel = string.IsNullOrEmpty(req.SourceRootForLog) ? t.FilePath : Path.GetRelativePath(req.SourceRootForLog, t.FilePath);
                foreach (var td in t.GetRoot().DescendantNodes().OfType<BaseTypeDeclarationSyntax>())
                {
                    if (td.Parent is BaseTypeDeclarationSyntax) continue; // top-level only
                    sb.Append(FullTypeName(td)).Append('\t').Append(rel).Append('\n');
                }
                foreach (var dd in t.GetRoot().DescendantNodes().OfType<DelegateDeclarationSyntax>())
                {
                    if (dd.Parent is BaseTypeDeclarationSyntax) continue;
                    sb.Append(FullTypeName(dd)).Append('\t').Append(rel).Append('\n');
                }
            }
            File.WriteAllText(req.TypeMapPath, sb.ToString());
        }

        result.RemovedCount = log.Count;
        result.RemovedPublicCount = log.Count(l => l.IsPublicApi);
        WriteLog(req, log, result);
        Console.WriteLine($"  [{req.AssemblyName}] {(result.Success ? "OK" : "FAILED")} after {result.Iterations} iteration(s), {sw.Elapsed.TotalSeconds:F0}s; removed {log.Count} declaration parts ({result.RemovedPublicCount} public/protected API)");
        return result;
    }

    static void WriteLog(StubBuildRequest req, List<RemovalRecord> log, StubBuildResult result)
    {
        if (string.IsNullOrEmpty(req.LogPath)) return;
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(req.LogPath))!);
        using var w = new StreamWriter(req.LogPath);
        w.WriteLine($"# Stub build log for {req.AssemblyName}");
        w.WriteLine($"# files: {req.Files.Count}, iterations: {result.Iterations}, success: {result.Success}");
        w.WriteLine($"# defines: {string.Join(";", req.Defines)}");
        w.WriteLine($"# Removed declaration parts: {log.Count} (public/protected API: {log.Count(l => l.IsPublicApi)})");
        foreach (var m in result.FatalMessages) w.WriteLine("# FATAL " + m);
        w.WriteLine();
        w.WriteLine("## PUBLIC / PROTECTED API removed (user code touching these would get a false error)");
        foreach (var r in log.Where(l => l.IsPublicApi).OrderBy(l => l.File).ThenBy(l => l.Line))
            w.WriteLine(r.Format(req.SourceRootForLog));
        w.WriteLine();
        w.WriteLine("## Non-public declarations / attributes / usings removed (harmless for user code)");
        foreach (var r in log.Where(l => !l.IsPublicApi).OrderBy(l => l.File).ThenBy(l => l.Line))
            w.WriteLine(r.Format(req.SourceRootForLog));
    }

    sealed class FixPlan
    {
        public HashSet<SyntaxNode> Remove = new();
        public Dictionary<SyntaxNode, SyntaxNode> Replace = new();
    }

    sealed class RemovalRecord
    {
        public string File = "";
        public int Line;
        public string What = "";
        public string Name = "";
        public bool IsPublicApi;
        public string Reason = "";
        public string Format(string root)
        {
            var f = string.IsNullOrEmpty(root) ? File : Path.GetRelativePath(root, File);
            return $"{f}({Line}): {What} {Name}  <= {Reason}";
        }
    }

    // ------------------------------------------------------------------ planning

    static bool PlanFix(SyntaxTree tree, Diagnostic d, FixPlan fp, List<RemovalRecord> log, StubBuildRequest req)
    {
        var root = tree.GetRoot();
        var node = root.FindNode(d.Location.SourceSpan, findInsideTrivia: false, getInnermostNodeForTie: true);
        string reason = $"{d.Id}: {d.GetMessage()}";

        // Special fixes by diagnostic id (on the declaration itself)
        switch (d.Id)
        {
            case "CS8795": // partial method with accessibility must have implementation
            case "CS8796":
            case "CS8797":
            case "CS8798":
            {
                var m = node.FirstAncestorOrSelf<MethodDeclarationSyntax>();
                if (m != null && m.Body == null && m.ExpressionBody == null)
                {
                    var mods = m.Modifiers;
                    var partialTok = mods.FirstOrDefault(t => t.IsKind(SyntaxKind.PartialKeyword));
                    if (partialTok != default)
                    {
                        mods = mods.Replace(partialTok, SyntaxFactory.Token(SyntaxKind.ExternKeyword).WithTriviaFrom(partialTok));
                        Replace(fp, m, m.WithModifiers(mods));
                        return true;
                    }
                }
                break;
            }
            case "CS0501": // must declare a body because it is not marked abstract, extern, or partial
            {
                var m = node.FirstAncestorOrSelf<BaseMethodDeclarationSyntax>();
                if (m != null && m.Body == null && m.ExpressionBody == null && !m.Modifiers.Any(SyntaxKind.ExternKeyword))
                {
                    Replace(fp, m, m.AddModifiers(SyntaxFactory.Token(SyntaxKind.ExternKeyword).WithTrailingTrivia(SyntaxFactory.Space)));
                    return true;
                }
                var acc = node.FirstAncestorOrSelf<AccessorDeclarationSyntax>();
                if (acc != null) break; // fall through to member removal
                break;
            }
            case "CS0260": // Missing partial modifier on declaration of type
            {
                var t = node.FirstAncestorOrSelf<TypeDeclarationSyntax>();
                if (t != null && !t.Modifiers.Any(SyntaxKind.PartialKeyword))
                {
                    Replace(fp, t, t.AddModifiers(SyntaxFactory.Token(SyntaxKind.PartialKeyword).WithTrailingTrivia(SyntaxFactory.Space)));
                    return true;
                }
                break;
            }
            case "CS0534": // does not implement inherited abstract member -> make abstract
            {
                var t = node.FirstAncestorOrSelf<ClassDeclarationSyntax>();
                if (t != null && IsHeaderLocation(t, d.Location.SourceSpan) && !t.Modifiers.Any(SyntaxKind.AbstractKeyword))
                {
                    var mods = t.Modifiers.Where(x => !x.IsKind(SyntaxKind.SealedKeyword) && !x.IsKind(SyntaxKind.StaticKeyword)).ToList();
                    int idx = mods.FindIndex(x => x.IsKind(SyntaxKind.PartialKeyword));
                    var abs = SyntaxFactory.Token(SyntaxKind.AbstractKeyword).WithTrailingTrivia(SyntaxFactory.Space);
                    if (idx >= 0) mods.Insert(idx, abs); else mods.Add(abs);
                    Replace(fp, t, t.WithModifiers(SyntaxFactory.TokenList(mods)));
                    Log(log, tree, t, "made-abstract", reason, IsPublicApi(t));
                    return true;
                }
                break;
            }
        }

        for (var n = node; n != null; n = n.Parent)
        {
            switch (n)
            {
                case AttributeSyntax a:
                {
                    var list = (AttributeListSyntax)a.Parent!;
                    // remove whole list when it is the only attribute
                    if (list.Attributes.Count == 1) Remove(fp, list); else Remove(fp, a);
                    Log(log, tree, a, "attribute", reason, false, a.Name.ToString());
                    return true;
                }
                case UsingDirectiveSyntax u:
                    Remove(fp, u);
                    Log(log, tree, u, "using", reason, false, u.ToString().Trim());
                    return true;
                case ExternAliasDirectiveSyntax ea:
                    Remove(fp, ea);
                    Log(log, tree, ea, "extern-alias", reason, false, ea.ToString().Trim());
                    return true;
                case BaseTypeSyntax bt when bt.Parent is BaseListSyntax bl && bl.Parent is BaseTypeDeclarationSyntax owner:
                {
                    if (bl.Types.Count == 1) Remove(fp, bl); else Remove(fp, bt);
                    Log(log, tree, owner, "base-type '" + bt.Type + "' of", reason, IsPublicApi(owner));
                    return true;
                }
                case TypeParameterConstraintSyntax tc when tc.Parent is TypeParameterConstraintClauseSyntax cc:
                {
                    var owner = cc.Parent!;
                    if (cc.Constraints.Count == 1) Remove(fp, cc); else Remove(fp, tc);
                    Log(log, tree, owner, "constraint '" + tc + "' of", reason, IsPublicApi(owner));
                    return true;
                }
                case EnumMemberDeclarationSyntax em:
                    Remove(fp, em);
                    Log(log, tree, em, "enum-member", reason, IsPublicApi(em.Parent!));
                    return true;
                case AccessorDeclarationSyntax:
                    continue; // remove the whole property/event
                case BaseTypeDeclarationSyntax td:
                    // Error located in the type header itself (name, type parameter list, modifiers...)
                    Remove(fp, td);
                    Log(log, tree, td, td is TypeDeclarationSyntax tds2 ? tds2.Keyword.Text : "enum", reason, IsPublicApi(td));
                    return true;
                case DelegateDeclarationSyntax dd:
                    Remove(fp, dd);
                    Log(log, tree, dd, "delegate", reason, IsPublicApi(dd));
                    return true;
                case MemberDeclarationSyntax md when md is not BaseNamespaceDeclarationSyntax:
                    Remove(fp, md);
                    Log(log, tree, md, MemberKind(md), reason, IsPublicApi(md));
                    return true;
                case BaseNamespaceDeclarationSyntax:
                case CompilationUnitSyntax:
                    // e.g. assembly-level attribute errors are caught above; anything else is unfixable
                    return false;
            }
        }
        return false;
    }

    static bool IsHeaderLocation(TypeDeclarationSyntax t, TextSpan span) => t.Identifier.Span.IntersectsWith(span) || span.Start < t.OpenBraceToken.SpanStart;

    static void Remove(FixPlan fp, SyntaxNode n) => fp.Remove.Add(n);
    static void Replace(FixPlan fp, SyntaxNode n, SyntaxNode with) { if (!fp.Replace.ContainsKey(n)) fp.Replace[n] = with; }

    static void Log(List<RemovalRecord> log, SyntaxTree tree, SyntaxNode n, string what, string reason, bool pub, string name = null)
    {
        log.Add(new RemovalRecord
        {
            File = tree.FilePath,
            Line = n.GetLocation().GetLineSpan().StartLinePosition.Line + 1,
            What = what,
            Name = name ?? DisplayName(n),
            IsPublicApi = pub,
            Reason = reason,
        });
    }

    static string MemberKind(MemberDeclarationSyntax m) => m switch
    {
        MethodDeclarationSyntax => "method",
        ConstructorDeclarationSyntax => "constructor",
        PropertyDeclarationSyntax => "property",
        IndexerDeclarationSyntax => "indexer",
        EventDeclarationSyntax or EventFieldDeclarationSyntax => "event",
        FieldDeclarationSyntax => "field",
        OperatorDeclarationSyntax => "operator",
        ConversionOperatorDeclarationSyntax => "conversion",
        DestructorDeclarationSyntax => "destructor",
        _ => m.Kind().ToString(),
    };

    internal static string DisplayName(SyntaxNode n)
    {
        string own = n switch
        {
            BaseTypeDeclarationSyntax t => t.Identifier.Text,
            DelegateDeclarationSyntax d => d.Identifier.Text,
            MethodDeclarationSyntax m => m.Identifier.Text + m.ParameterList,
            ConstructorDeclarationSyntax c => ".ctor" + c.ParameterList,
            PropertyDeclarationSyntax p => p.Identifier.Text,
            IndexerDeclarationSyntax i => "this" + i.ParameterList,
            EventDeclarationSyntax e => e.Identifier.Text,
            EventFieldDeclarationSyntax ef => string.Join(",", ef.Declaration.Variables.Select(v => v.Identifier.Text)),
            FieldDeclarationSyntax f => string.Join(",", f.Declaration.Variables.Select(v => v.Identifier.Text)),
            OperatorDeclarationSyntax o => "operator " + o.OperatorToken.Text + o.ParameterList,
            ConversionOperatorDeclarationSyntax co => co.ImplicitOrExplicitKeyword.Text + " operator " + co.Type,
            EnumMemberDeclarationSyntax em => em.Identifier.Text,
            _ => n.Kind().ToString(),
        };
        own = System.Text.RegularExpressions.Regex.Replace(own, @"\s+", " ");
        var parent = n.Parent;
        while (parent != null && parent is not BaseTypeDeclarationSyntax && parent is not BaseNamespaceDeclarationSyntax) parent = parent.Parent;
        if (parent is BaseTypeDeclarationSyntax pt) return DisplayName(pt) + "." + own;
        if (parent is BaseNamespaceDeclarationSyntax ns) return ns.Name + "." + own;
        // file-scoped / global
        var fsn = n.SyntaxTree.GetRoot().DescendantNodes().OfType<FileScopedNamespaceDeclarationSyntax>().FirstOrDefault();
        return fsn != null ? fsn.Name + "." + own : own;
    }

    internal static string FullTypeName(MemberDeclarationSyntax td)
    {
        var parts = new List<string>();
        string name = td is BaseTypeDeclarationSyntax b ? b.Identifier.Text : ((DelegateDeclarationSyntax)td).Identifier.Text;
        int arity = td is TypeDeclarationSyntax tds && tds.TypeParameterList != null ? tds.TypeParameterList.Parameters.Count
            : td is DelegateDeclarationSyntax dds && dds.TypeParameterList != null ? dds.TypeParameterList.Parameters.Count : 0;
        parts.Add(arity > 0 ? name + "`" + arity : name);
        for (var p = td.Parent; p != null; p = p.Parent)
            if (p is BaseNamespaceDeclarationSyntax ns) parts.Insert(0, ns.Name.ToString());
        return string.Join(".", parts);
    }

    /// <summary>True when the declaration is visible outside its assembly (public / protected chain).</summary>
    internal static bool IsPublicApi(SyntaxNode n)
    {
        for (var cur = n; cur != null; cur = cur.Parent)
        {
            SyntaxTokenList mods;
            bool inInterface = cur.Parent is InterfaceDeclarationSyntax;
            switch (cur)
            {
                case MemberDeclarationSyntax m when m is not BaseNamespaceDeclarationSyntax:
                    mods = m.Modifiers; break;
                case EnumMemberDeclarationSyntax:
                    continue;
                case AccessorDeclarationSyntax acc:
                    mods = acc.Modifiers;
                    if (mods.Any(SyntaxKind.PrivateKeyword) || (mods.Any(SyntaxKind.InternalKeyword) && !mods.Any(SyntaxKind.ProtectedKeyword))) return false;
                    continue;
                default:
                    continue;
            }
            if (inInterface && !mods.Any(SyntaxKind.PrivateKeyword) && !mods.Any(SyntaxKind.InternalKeyword)) continue;
            // explicit interface implementations are public API if the interface is
            if (cur is MethodDeclarationSyntax { ExplicitInterfaceSpecifier: not null } ||
                cur is PropertyDeclarationSyntax { ExplicitInterfaceSpecifier: not null } ||
                cur is IndexerDeclarationSyntax { ExplicitInterfaceSpecifier: not null } ||
                cur is EventDeclarationSyntax { ExplicitInterfaceSpecifier: not null }) continue;
            bool pub = mods.Any(SyntaxKind.PublicKeyword) || (mods.Any(SyntaxKind.ProtectedKeyword) && !mods.Any(SyntaxKind.PrivateKeyword));
            if (!pub) return false;
        }
        return true;
    }

    sealed class FixRewriter : CSharpSyntaxRewriter
    {
        readonly FixPlan _p;
        public FixRewriter(FixPlan p) { _p = p; }

        public override SyntaxNode Visit(SyntaxNode node)
        {
            if (node == null) return null;
            if (_p.Remove.Contains(node)) return null;
            if (_p.Replace.TryGetValue(node, out var rep))
            {
                // keep removals that happen inside the replaced node: apply them to the replacement
                // only if the node kinds are equal (replacement only touches modifiers)
                var visitedOriginal = base.Visit(node);
                if (visitedOriginal == null) return null;
                return ApplyModifierChange(node, rep, visitedOriginal);
            }
            return base.Visit(node);
        }

        static SyntaxNode ApplyModifierChange(SyntaxNode original, SyntaxNode replacement, SyntaxNode visited)
        {
            switch (replacement)
            {
                case MethodDeclarationSyntax rm when visited is MethodDeclarationSyntax vm:
                    return vm.WithModifiers(rm.Modifiers);
                case BaseMethodDeclarationSyntax rbm when visited is BaseMethodDeclarationSyntax vbm:
                    return vbm.WithModifiers(rbm.Modifiers);
                case TypeDeclarationSyntax rt when visited is TypeDeclarationSyntax vt:
                    return vt.WithModifiers(rt.Modifiers);
                default:
                    return replacement;
            }
        }

        public override SyntaxNode VisitAttributeList(AttributeListSyntax node)
        {
            var kept = new List<AttributeSyntax>();
            foreach (var a in node.Attributes) { var v = (AttributeSyntax)Visit(a); if (v != null) kept.Add(v); }
            if (kept.Count == 0) return null;
            return node.WithAttributes(SyntaxFactory.SeparatedList(kept));
        }

        public override SyntaxNode VisitBaseList(BaseListSyntax node)
        {
            var kept = new List<BaseTypeSyntax>();
            foreach (var t in node.Types) { var v = (BaseTypeSyntax)Visit(t); if (v != null) kept.Add(v); }
            if (kept.Count == 0) return null;
            return node.WithTypes(SyntaxFactory.SeparatedList(kept));
        }

        public override SyntaxNode VisitTypeParameterConstraintClause(TypeParameterConstraintClauseSyntax node)
        {
            var kept = new List<TypeParameterConstraintSyntax>();
            foreach (var c in node.Constraints) { var v = (TypeParameterConstraintSyntax)Visit(c); if (v != null) kept.Add(v); }
            if (kept.Count == 0) return null;
            return node.WithConstraints(SyntaxFactory.SeparatedList(kept));
        }

        public override SyntaxNode VisitClassDeclaration(ClassDeclarationSyntax node)
        {
            var v = (ClassDeclarationSyntax)base.VisitClassDeclaration(node);
            if (v != null && v.BaseList == null && node.BaseList != null)
                v = v.WithIdentifier(v.Identifier.WithTrailingTrivia(SyntaxFactory.Space));
            return v;
        }
    }
}
