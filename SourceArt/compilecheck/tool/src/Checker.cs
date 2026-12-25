using System.Security.Cryptography;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Text;

namespace UnityCompileCheck;

public sealed class CheckOptions
{
    public string ProjectDir = "";
    public bool Player;                                   // player build (no UNITY_EDITOR, no editor assemblies)
    public BuildTargetKind Target = BuildTargetKind.Standalone;
    public string EditorOs = "win";
    public bool ShowWarnings;
    public bool DevelopmentBuild;
    public List<string> ExtraDefines = new();
    public string EngineStubDir = "";
    public string NetStandardDir = "";
    public string CacheDir = "";
    public List<string> PackageSearchDirs = new();
    public bool Verbose;
    public bool ModuleCheck = true;
    public bool Rebuild;
    public bool IncludeTestAssemblies;
}

/// <summary>Compiles a Unity project's scripts the way the Unity editor (or a player build) would.</summary>
public sealed class Checker
{
    sealed class Unit
    {
        public string Name = "";
        public AsmDefInfo Asm;                 // null => predefined (Assembly-CSharp...)
        public bool IsPackage;
        public bool EditorOnly;
        public bool AutoReferenced = true;
        public bool AllowUnsafe;
        public string Predefined;              // runtime-firstpass | runtime | editor-firstpass | editor
        public List<string> Files = new();
        public List<Unit> Deps = new();
        public List<string> Defines = new();
        public MetadataReference Output;
        public CSharpCompilation Compilation;
        public int Errors, Warnings;
        public override string ToString() => Name;
    }

    readonly CheckOptions _o;
    readonly List<string> _notes = new();
    ProjectSettingsInfo _ps;
    DefineSettings _ds;
    List<MetadataReference> _bcl;
    MetadataReference _unityEngine, _unityEditor;
    List<string> _nowarn = new();
    bool _rspUnsafe;

    public Checker(CheckOptions o) { _o = o; }

    void Note(string s) { _notes.Add(s); Console.WriteLine("note: " + s); }

    public int Run()
    {
        var proj = Path.GetFullPath(_o.ProjectDir);
        if (!Directory.Exists(Path.Combine(proj, "Assets")))
        {
            Console.Error.WriteLine($"error: '{proj}' is not a Unity project (no Assets/ folder)");
            return 2;
        }
        var total = System.Diagnostics.Stopwatch.StartNew();
        _ps = ProjectSettingsInfo.Read(proj);
        foreach (var n in _ps.Notes) Note(n);

        // ---------------------------------------------------------------- defines
        _ds = new DefineSettings
        {
            Target = _o.Target,
            Editor = !_o.Player,
            EditorOs = _o.EditorOs,
            ActiveInputHandler = _ps.ActiveInputHandler,
            DevelopmentBuild = _o.DevelopmentBuild,
        };
        var stubVersion = File.Exists(Path.Combine(_o.EngineStubDir, "unity-version.txt")) ? File.ReadAllText(Path.Combine(_o.EngineStubDir, "unity-version.txt")).Trim() : "6000.3.9f1";
        var uv = UVersion.Parse(string.IsNullOrEmpty(_ps.EditorVersion) ? stubVersion : _ps.EditorVersion) ?? UVersion.Parse(stubVersion);
        _ds.UnityVersion = uv;
        var sv = UVersion.Parse(stubVersion);
        if (sv != null && (sv.Major != uv.Major || sv.Minor != uv.Minor))
            Note($"project is Unity {uv}, but the API stubs were generated from Unity {stubVersion} sources: API differences between these versions are not detected");

        string group = _o.Target == BuildTargetKind.Android ? "Android" : "Standalone";
        _ds.Il2Cpp = _ps.ScriptingBackend.TryGetValue(group, out var be) ? be == 1 : _o.Target == BuildTargetKind.Android;
        if (_ps.ScriptingDefineSymbols.TryGetValue(group, out var sds))
            _ds.ExtraDefines.AddRange(sds.Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries));
        if (_ps.AdditionalCompilerArguments.TryGetValue(group, out var aca))
            ParseCompilerArgs(aca.Split(';', StringSplitOptions.RemoveEmptyEntries), "ProjectSettings additionalCompilerArguments");
        var rsp = Path.Combine(proj, "Assets", "csc.rsp");
        if (File.Exists(rsp))
            ParseCompilerArgs(File.ReadAllLines(rsp).SelectMany(l => l.Split(' ', StringSplitOptions.RemoveEmptyEntries)), "Assets/csc.rsp");
        _ds.ExtraDefines.AddRange(_o.ExtraDefines);
        if (_ps.SuppressCommonWarnings) _nowarn.AddRange(new[] { "CS0169", "CS0649" });
        _nowarn.AddRange(new[] { "CS1701", "CS1702", "CS0282" });

        int apiLevel = _ps.ApiCompatibilityPerPlatform.TryGetValue(group, out var al) ? al : _ps.ApiCompatibilityLevel;
        if (apiLevel != 6)
            Note($"Api Compatibility Level {apiLevel} (.NET Framework) is approximated with .NET Standard 2.1 reference assemblies (Framework-only APIs such as System.Drawing/System.Web will be reported missing)");

        // ---------------------------------------------------------------- references
        _bcl = EngineStubs.NetStandardRefs(_o.NetStandardDir);
        var ueng = Path.Combine(_o.EngineStubDir, "UnityEngine.dll");
        var uedi = Path.Combine(_o.EngineStubDir, "UnityEditor.dll");
        if (!File.Exists(ueng) || !File.Exists(uedi))
        {
            Console.Error.WriteLine($"error: engine stubs not found in {_o.EngineStubDir} (run build-stubs.sh first)");
            return 2;
        }
        _unityEngine = MetadataReference.CreateFromFile(ueng);
        _unityEditor = MetadataReference.CreateFromFile(uedi);

        // ---------------------------------------------------------------- packages
        var registry = PackageRegistry.Scan(_o.PackageSearchDirs);
        var resolved = ResolvedPackages.Resolve(proj, registry);
        foreach (var w in resolved.Warnings) Note(w);
        foreach (var m in resolved.Missing)
            Note($"package {m} has no offline sources: scripts using its API will fail to compile here (add its sources to a package search dir)");

        var units = new List<Unit>();
        var byName = new Dictionary<string, Unit>(StringComparer.Ordinal);
        var guidToName = new Dictionary<string, string>();
        var allAsm = new List<AsmDefInfo>();
        foreach (var pkg in resolved.Sources.Values.OrderBy(p => p.Name))
        {
            foreach (var a in CollectAsmDefs(pkg.Root, pkg, out _)) allAsm.Add(a);
        }
        var assetsAsm = CollectAsmDefs(Path.Combine(proj, "Assets"), null, out var looseAssetScripts);
        allAsm.AddRange(assetsAsm);
        foreach (var a in allAsm) if (!string.IsNullOrEmpty(a.Guid)) guidToName[a.Guid] = a.Name;
        if (assetsAsm.Count > 0)
            Note($"project has {assetsAsm.Count} assembly definition(s) under Assets/: compiled as separate assemblies (" + string.Join(", ", assetsAsm.Select(a => a.Name)) + ")");

        bool forEditor = !_o.Player;
        string platform = _o.Target == BuildTargetKind.Android ? "Android" : _o.EditorOs switch { "osx" => "macOSStandalone", "linux" => "LinuxStandalone64", _ => "WindowsStandalone64" };
        var versionsForDefines = new Dictionary<string, UVersion>();
        foreach (var (n, v) in resolved.Versions) { var pv = UVersion.Parse(v); if (pv != null) versionsForDefines[n] = pv; }
        versionsForDefines["Unity"] = uv;

        foreach (var a in allAsm)
        {
            bool isPkg = a.Package != null;
            if (a.IsTestAssembly && (isPkg || !_o.IncludeTestAssemblies))
            {
                if (!isPkg) Note($"test assembly '{a.Name}' skipped (Unity Test Framework stubs are not available)");
                continue;
            }
            if (!a.IsCompatible(forEditor, platform)) continue;
            var defines = _ds.Build(a.EditorOnly, a.EditorOnly ? EditorNetFramework() : apiLevel != 6);
            foreach (var vd in a.VersionDefines)
                if (!string.IsNullOrEmpty(vd.Define) && versionsForDefines.TryGetValue(vd.Name, out var pv) && UVersion.Satisfies(pv, vd.Expression))
                    defines.Add(vd.Define);
            defines = defines.Distinct().ToList();
            if (!AsmDefInfo.ConstraintsSatisfied(a.DefineConstraints, new HashSet<string>(defines))) continue;
            if (a.Files.Count == 0) continue;
            if (byName.ContainsKey(a.Name)) { Note($"duplicate assembly name '{a.Name}' ({a.FilePath}) ignored"); continue; }
            var u = new Unit
            {
                Name = a.Name, Asm = a, IsPackage = isPkg, EditorOnly = a.EditorOnly, AutoReferenced = a.AutoReferenced,
                AllowUnsafe = a.AllowUnsafe, Files = a.Files, Defines = defines,
            };
            units.Add(u); byName[u.Name] = u;
        }
        // custom references
        foreach (var u in units)
        {
            foreach (var r in u.Asm.References)
            {
                var name = r.StartsWith("GUID:", StringComparison.OrdinalIgnoreCase) ? (guidToName.TryGetValue(r.Substring(5).ToLowerInvariant(), out var gn) ? gn : null) : r;
                if (name != null && byName.TryGetValue(name, out var dep) && dep != u) u.Deps.Add(dep);
                else if (_o.Verbose) Console.WriteLine($"  [{u.Name}] reference '{r}' not available (ignored, as Unity does)");
            }
        }

        // predefined assemblies
        var pre = new Dictionary<string, Unit>();
        foreach (var f in looseAssetScripts)
        {
            var rel = Path.GetRelativePath(proj, f).Replace('\\', '/');
            var kind = PredefinedKind("/" + rel.ToLowerInvariant());
            if (_o.Player && kind.StartsWith("editor")) continue;
            if (!pre.TryGetValue(kind, out var u))
            {
                bool ed = kind.StartsWith("editor");
                u = new Unit
                {
                    Name = kind switch { "runtime-firstpass" => "Assembly-CSharp-firstpass", "runtime" => "Assembly-CSharp", "editor-firstpass" => "Assembly-CSharp-Editor-firstpass", _ => "Assembly-CSharp-Editor" },
                    Predefined = kind, EditorOnly = ed, AllowUnsafe = _ps.AllowUnsafeCode || _rspUnsafe,
                };
                u.Defines = _ds.Build(ed, ed ? EditorNetFramework() : apiLevel != 6);
                pre[kind] = u;
            }
            u.Files.Add(f);
        }
        var autoRefCustom = units.Where(x => x.AutoReferenced).ToList();
        void AddPre(string kind, params string[] deps)
        {
            if (!pre.TryGetValue(kind, out var u)) return;
            u.Deps.AddRange(autoRefCustom);
            foreach (var d in deps) if (pre.TryGetValue(d, out var du)) u.Deps.Add(du);
            units.Add(u);
        }
        AddPre("runtime-firstpass");
        AddPre("runtime", "runtime-firstpass");
        AddPre("editor-firstpass", "runtime-firstpass");
        AddPre("editor", "runtime-firstpass", "runtime", "editor-firstpass");

        // precompiled managed DLLs inside Assets (plugins)
        var pluginRefs = CollectAssetPlugins(proj);

        // ---------------------------------------------------------------- order
        var order = TopoSort(units);
        if (order == null) { Console.Error.WriteLine("error: cyclic assembly references"); return 2; }

        // ---------------------------------------------------------------- package stubs (cached)
        var pkgUnits = order.Where(u => u.IsPackage).ToList();
        var cacheKey = CacheKey(pkgUnits, ueng, uedi);
        var cacheDir = Path.Combine(_o.CacheDir, cacheKey);
        Directory.CreateDirectory(cacheDir);
        int pkgBuilt = 0;
        foreach (var u in pkgUnits)
        {
            var dll = Path.Combine(cacheDir, u.Name + ".dll");
            if (!_o.Rebuild && File.Exists(dll) && File.Exists(dll + ".ok"))
            {
                u.Output = MetadataReference.CreateFromFile(dll);
                continue;
            }
            if (pkgBuilt++ == 0) Console.WriteLine($"Building package API stubs (cached in {cacheDir}) ...");
            var res = StubBuilder.Build(new StubBuildRequest
            {
                AssemblyName = u.Name,
                Files = u.Files,
                Defines = u.Defines,
                References = ReferencesFor(u, pluginRefs: null),
                AllowUnsafe = true,
                OutputPath = dll,
                LogPath = Path.Combine(cacheDir, "logs", u.Name + ".removed.txt"),
                SourceRootForLog = u.Asm.Package.Root,
            });
            if (!res.Success)
            {
                foreach (var m in res.FatalMessages) Console.WriteLine("  " + m);
                Console.Error.WriteLine($"error: could not build API stub for package assembly {u.Name}");
                return 2;
            }
            File.WriteAllText(dll + ".ok", "");
            u.Output = MetadataReference.CreateFromFile(dll);
        }

        // ---------------------------------------------------------------- user assemblies
        var userUnits = order.Where(u => !u.IsPackage).ToList();
        if (userUnits.Count == 0) Note("no C# scripts found under Assets/");
        var parseCache = new Dictionary<string, SyntaxTree>();
        int totalErrors = 0, totalWarnings = 0;
        var printed = new List<string>();
        foreach (var u in userUnits)
        {
            var po = new CSharpParseOptions(LanguageVersion.CSharp9, DocumentationMode.Parse, SourceCodeKind.Regular, u.Defines);
            var trees = u.Files.Select(f => CSharpSyntaxTree.ParseText(SourceText.From(File.ReadAllText(f), Encoding.UTF8), po, path: f)).ToList();
            var diagOpts = _nowarn.Distinct().ToDictionary(x => x, _ => ReportDiagnostic.Suppress);
            diagOpts["CS1591"] = ReportDiagnostic.Suppress; // missing XML comment
            var co = new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary,
                allowUnsafe: u.AllowUnsafe, deterministic: true, warningLevel: 4,
                nullableContextOptions: NullableContextOptions.Disable,
                specificDiagnosticOptions: diagOpts);
            var refs = ReferencesFor(u, pluginRefs);
            var comp = CSharpCompilation.Create(u.Name, trees, refs, co);
            u.Compilation = comp;
            var diags = comp.GetDiagnostics()
                .Where(d => d.Severity == DiagnosticSeverity.Error || (d.Severity == DiagnosticSeverity.Warning && !d.IsSuppressed))
                .OrderBy(d => d.Location.SourceTree?.FilePath ?? "").ThenBy(d => d.Location.SourceSpan.Start).ToList();
            u.Errors = diags.Count(d => d.Severity == DiagnosticSeverity.Error);
            u.Warnings = diags.Count(d => d.Severity == DiagnosticSeverity.Warning);
            totalErrors += u.Errors; totalWarnings += u.Warnings;
            foreach (var d in diags)
            {
                if (d.Severity == DiagnosticSeverity.Warning && !_o.ShowWarnings) continue;
                printed.Add(Format(d, proj));
            }
            u.Output = comp.ToMetadataReference();
        }

        // ---------------------------------------------------------------- module availability (warnings)
        var moduleWarnings = new List<string>();
        if (_o.ModuleCheck)
            moduleWarnings = ModuleCheck.Run(userUnits.Select(u => u.Compilation).Where(c => c != null).ToList(), _o.EngineStubDir, resolved.Versions.Keys.ToHashSet(), proj);

        foreach (var line in printed) Console.WriteLine(line);
        foreach (var line in moduleWarnings) Console.WriteLine(line);

        // ---------------------------------------------------------------- summary
        Console.WriteLine();
        string mode = _o.Player ? $"player build ({_o.Target})" : $"editor ({_o.Target} target)";
        Console.WriteLine($"Unity {uv} script compile check - {mode}");
        foreach (var u in userUnits)
            Console.WriteLine($"  {u.Name,-34} {u.Files.Count,4} file(s)  {u.Errors,4} error(s)  {u.Warnings,4} warning(s)");
        if (moduleWarnings.Count > 0) Console.WriteLine($"  module availability warnings: {moduleWarnings.Count}");
        Console.WriteLine($"Result: {(totalErrors == 0 ? "OK" : "FAILED")} - {totalErrors} error(s), {totalWarnings} warning(s){(_o.ShowWarnings || totalWarnings == 0 ? "" : " (use --warnings to list)")}  [{total.Elapsed.TotalSeconds:F1}s]");
        return totalErrors == 0 ? 0 : 1;
    }

    bool EditorNetFramework() => _ps.EditorAssembliesCompatibilityLevel != 3;

    void ParseCompilerArgs(IEnumerable<string> args, string origin)
    {
        foreach (var raw in args)
        {
            var a = raw.Trim();
            if (a.Length == 0) continue;
            var lower = a.ToLowerInvariant();
            string val(string s) { var i = s.IndexOf(':'); return i >= 0 ? s.Substring(i + 1) : ""; }
            if (lower.StartsWith("-define:") || lower.StartsWith("/define:") || lower.StartsWith("-d:") || lower.StartsWith("/d:"))
                _ds.ExtraDefines.AddRange(val(a).Split(new[] { ';', ',' }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries));
            else if (lower.StartsWith("-nowarn:") || lower.StartsWith("/nowarn:"))
                _nowarn.AddRange(val(a).Split(new[] { ';', ',' }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Select(x => x.StartsWith("CS", StringComparison.OrdinalIgnoreCase) ? x.ToUpperInvariant() : "CS" + x.PadLeft(4, '0')));
            else if (lower is "-unsafe" or "/unsafe" or "-unsafe+" or "/unsafe+")
                _rspUnsafe = true;
            else
                Note($"{origin}: compiler argument '{a}' is not interpreted by this checker");
        }
    }

    static string PredefinedKind(string lowerPath)
    {
        int Firstpass(string p)
        {
            foreach (var pre in new[] { "/assets/plugins/", "/assets/standard assets/", "/assets/pro standard assets/", "/assets/iphone standard assets/" })
                if (p.StartsWith(pre, StringComparison.Ordinal)) return pre.Length;
            return -1;
        }
        int EditorF(string p) { int i = p.IndexOf("/editor/", StringComparison.Ordinal); return i < 0 ? -1 : i + "/editor/".Length; }
        int EditorFirstpass(string p) => Firstpass(p) == -1 ? -1 : EditorF(p);
        var cands = new (string kind, int depth)[]
        {
            ("runtime-firstpass", Firstpass(lowerPath)), ("runtime", 0), ("editor-firstpass", EditorFirstpass(lowerPath)), ("editor", EditorF(lowerPath)),
        };
        string best = "runtime"; int bestDepth = -1;
        foreach (var (k, d) in cands) { if (d <= bestDepth) continue; best = k; bestDepth = d; }
        return best;
    }

    /// <summary>Finds asmdefs/asmrefs under root and assigns .cs files to them. Returns scripts not covered by any asmdef.</summary>
    static List<AsmDefInfo> CollectAsmDefs(string root, PackageSource pkg, out List<string> loose)
    {
        loose = new List<string>();
        var result = new List<AsmDefInfo>();
        if (!Directory.Exists(root)) return result;
        var files = UnityFiles.Walk(root).ToList();
        var dirAsm = new Dictionary<string, AsmDefInfo>(StringComparer.Ordinal);
        var dirAsmRef = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var f in files)
        {
            if (f.EndsWith(".asmdef", StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    var a = AsmDefInfo.Load(f); a.Package = pkg;
                    var dir = Path.GetDirectoryName(f)!;
                    if (dirAsm.ContainsKey(dir)) { Console.WriteLine($"note: more than one .asmdef in {dir} - using the first"); continue; }
                    dirAsm[dir] = a; result.Add(a);
                }
                catch (Exception e) { Console.WriteLine($"note: cannot read {f}: {e.Message}"); }
            }
            else if (f.EndsWith(".asmref", StringComparison.OrdinalIgnoreCase))
            {
                try { var t = AsmDefInfo.LoadAsmRefTarget(f); if (t != null) dirAsmRef[Path.GetDirectoryName(f)!] = t; }
                catch (Exception e) { Console.WriteLine($"note: cannot read {f}: {e.Message}"); }
            }
        }
        var pendingRefs = new List<(string target, string file)>();
        foreach (var f in files.Where(x => x.EndsWith(".cs", StringComparison.OrdinalIgnoreCase)))
        {
            var dir = Path.GetDirectoryName(f)!;
            bool assigned = false;
            while (dir != null && dir.Length >= root.Length)
            {
                if (dirAsm.TryGetValue(dir, out var a)) { a.Files.Add(f); assigned = true; break; }
                if (dirAsmRef.TryGetValue(dir, out var target)) { pendingRefs.Add((target, f)); assigned = true; break; }
                if (dir == root) break;
                dir = Path.GetDirectoryName(dir);
            }
            if (!assigned) loose.Add(f);
        }
        // asmref targets may live in another package/root: resolved by name or GUID within this root,
        // others are attached later (rare) - unsupported ones are reported.
        foreach (var (target, file) in pendingRefs)
        {
            var t = result.FirstOrDefault(a => a.Name == target || ("GUID:" + a.Guid).Equals(target, StringComparison.OrdinalIgnoreCase));
            if (t != null) t.Files.Add(file);
            else Console.WriteLine($"note: {file}: asmref target '{target}' outside its root is not supported - file skipped");
        }
        return result;
    }

    static List<MetadataReference> CollectAssetPlugins(string proj)
    {
        var list = new List<MetadataReference>();
        foreach (var f in UnityFiles.Walk(Path.Combine(proj, "Assets")).Where(x => x.EndsWith(".dll", StringComparison.OrdinalIgnoreCase)))
        {
            try
            {
                using var s = File.OpenRead(f);
                using var pe = new System.Reflection.PortableExecutable.PEReader(s);
                if (!pe.HasMetadata) continue;
                list.Add(MetadataReference.CreateFromFile(f));
                Console.WriteLine($"note: referencing managed plugin {Path.GetRelativePath(proj, f)}");
            }
            catch { }
        }
        return list;
    }

    List<MetadataReference> ReferencesFor(Unit u, List<MetadataReference> pluginRefs)
    {
        var refs = new List<MetadataReference>(_bcl);
        bool noEngine = u.Asm?.NoEngineReferences ?? false;
        if (!noEngine)
        {
            refs.Add(_unityEngine);
            // In the editor every assembly (even runtime ones) is compiled against UnityEditor.dll
            if (!_o.Player || u.EditorOnly) refs.Add(_unityEditor);
        }
        var seen = new HashSet<Unit>();
        foreach (var d in u.Deps)
            if (seen.Add(d) && d.Output != null) refs.Add(d.Output);
        if (pluginRefs != null && !(u.Asm?.OverrideReferences ?? false)) refs.AddRange(pluginRefs);
        return refs;
    }

    static List<Unit> TopoSort(List<Unit> units)
    {
        var result = new List<Unit>();
        var state = new Dictionary<Unit, int>();
        bool Visit(Unit u)
        {
            if (state.TryGetValue(u, out var s)) return s == 2;
            state[u] = 1;
            foreach (var d in u.Deps) if (!Visit(d)) { Console.Error.WriteLine($"cycle via {u.Name} -> {d.Name}"); return false; }
            state[u] = 2; result.Add(u); return true;
        }
        foreach (var u in units) if (!Visit(u)) return null;
        return result;
    }

    string CacheKey(List<Unit> pkgUnits, string ueng, string uedi)
    {
        var sb = new StringBuilder();
        sb.Append("v3|");
        var tool = typeof(Checker).Assembly.Location;
        foreach (var f in new[] { ueng, uedi, tool })
        {
            var fi = new FileInfo(f); sb.Append(fi.Length).Append(':').Append(fi.LastWriteTimeUtc.Ticks).Append('|');
        }
        sb.Append(_o.Player).Append('|').Append(_ds.Key()).Append('|');
        foreach (var u in pkgUnits)
        {
            sb.Append(u.Name).Append('@').Append(u.Asm.Package.Version).Append(':').Append(u.Asm.Package.Root).Append(':').Append(u.Files.Count).Append(':');
            sb.Append(string.Join(",", u.Defines)).Append(':').Append(string.Join(",", u.Deps.Select(d => d.Name))).Append('|');
        }
        var hash = SHA1.HashData(Encoding.UTF8.GetBytes(sb.ToString()));
        return Convert.ToHexString(hash).Substring(0, 16).ToLowerInvariant();
    }

    static string Format(Diagnostic d, string proj)
    {
        var sev = d.Severity == DiagnosticSeverity.Error ? "error" : "warning";
        if (!d.Location.IsInSource) return $"{sev} {d.Id}: {d.GetMessage()}";
        var span = d.Location.GetLineSpan();
        var path = Path.GetRelativePath(proj, span.Path).Replace('\\', '/');
        return $"{path}({span.StartLinePosition.Line + 1},{span.StartLinePosition.Character + 1}): {sev} {d.Id}: {d.GetMessage()}";
    }
}
