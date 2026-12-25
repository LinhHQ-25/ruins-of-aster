using System.Text.Json;
using System.Text.RegularExpressions;

namespace UnityCompileCheck;

public sealed class PackageSource
{
    public string Name = "";
    public string Version = "";
    public string Root = "";
    public Dictionary<string, string> Dependencies = new();
    public bool Embedded;
    public override string ToString() => $"{Name}@{Version} ({Root})";
}

public sealed class VersionDefine
{
    public string Name = "", Expression = "", Define = "";
}

public sealed class AsmDefInfo
{
    public string Name = "";
    public string FilePath = "";
    public string Dir = "";
    public string Guid = "";
    public List<string> References = new();
    public List<string> IncludePlatforms = new();
    public List<string> ExcludePlatforms = new();
    public bool AllowUnsafe;
    public bool AutoReferenced = true;
    public bool OverrideReferences;
    public bool NoEngineReferences;
    public List<string> PrecompiledReferences = new();
    public List<string> DefineConstraints = new();
    public List<string> OptionalUnityReferences = new();
    public List<VersionDefine> VersionDefines = new();
    public PackageSource Package; // null => inside Assets/
    public List<string> Files = new();
    public bool EditorOnly => IncludePlatforms.Count == 1 && IncludePlatforms[0] == "Editor";

    public bool IsTestAssembly =>
        DefineConstraints.Any(c => c.Contains("UNITY_INCLUDE_TESTS")) ||
        OptionalUnityReferences.Contains("TestAssemblies") ||
        References.Any(r => r is "UnityEngine.TestRunner" or "UnityEditor.TestRunner") ||
        PrecompiledReferences.Any(r => r.Equals("nunit.framework.dll", StringComparison.OrdinalIgnoreCase));

    static readonly JsonDocumentOptions JsonOpts = new() { CommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true };

    public static AsmDefInfo Load(string path)
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(path), JsonOpts);
        var r = doc.RootElement;
        var a = new AsmDefInfo { FilePath = path, Dir = Path.GetDirectoryName(path)! };
        a.Name = Str(r, "name") ?? Path.GetFileNameWithoutExtension(path);
        a.References = Arr(r, "references");
        a.IncludePlatforms = Arr(r, "includePlatforms");
        a.ExcludePlatforms = Arr(r, "excludePlatforms");
        a.AllowUnsafe = Bool(r, "allowUnsafeCode") ?? false;
        a.AutoReferenced = Bool(r, "autoReferenced") ?? true;
        a.OverrideReferences = Bool(r, "overrideReferences") ?? false;
        a.NoEngineReferences = Bool(r, "noEngineReferences") ?? false;
        a.PrecompiledReferences = Arr(r, "precompiledReferences");
        a.DefineConstraints = Arr(r, "defineConstraints");
        a.OptionalUnityReferences = Arr(r, "optionalUnityReferences");
        if (r.TryGetProperty("versionDefines", out var vds) && vds.ValueKind == JsonValueKind.Array)
            foreach (var v in vds.EnumerateArray())
                a.VersionDefines.Add(new VersionDefine { Name = Str(v, "name") ?? "", Expression = Str(v, "expression") ?? "", Define = Str(v, "define") ?? "" });
        a.Guid = MetaGuid(path) ?? "";
        return a;
    }

    public static string LoadAsmRefTarget(string path)
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(path), JsonOpts);
        return Str(doc.RootElement, "reference");
    }

    public static string MetaGuid(string assetPath)
    {
        var meta = assetPath + ".meta";
        if (!File.Exists(meta)) return null;
        foreach (var line in File.ReadLines(meta))
        {
            var m = Regex.Match(line, @"^guid:\s*([0-9a-fA-F]+)");
            if (m.Success) return m.Groups[1].Value.ToLowerInvariant();
        }
        return null;
    }

    static string Str(JsonElement e, string n) => e.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
    static bool? Bool(JsonElement e, string n) => e.TryGetProperty(n, out var v) && (v.ValueKind == JsonValueKind.True || v.ValueKind == JsonValueKind.False) ? v.GetBoolean() : null;
    static List<string> Arr(JsonElement e, string n)
    {
        var l = new List<string>();
        if (e.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.Array)
            foreach (var x in v.EnumerateArray()) if (x.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(x.GetString())) l.Add(x.GetString()!);
        return l;
    }

    /// <summary>Unity define-constraint semantics: every constraint must hold; a constraint is "A || !B || C".</summary>
    public static bool ConstraintsSatisfied(IEnumerable<string> constraints, ICollection<string> defines)
    {
        foreach (var c in constraints)
        {
            var terms = c.Split("||").Select(t => t.Trim()).Where(t => t.Length > 0).ToList();
            if (terms.Count == 0) continue;
            bool any = terms.Any(t => t.StartsWith("!") ? !defines.Contains(t.Substring(1).Trim()) : defines.Contains(t));
            if (!any) return false;
        }
        return true;
    }

    public bool IsCompatible(bool buildingForEditor, string platform)
    {
        if (IncludePlatforms.Count == 0 && ExcludePlatforms.Count == 0) return true;
        if (buildingForEditor)
        {
            if (ExcludePlatforms.Count > 0) return !ExcludePlatforms.Contains("Editor");
            return IncludePlatforms.Contains("Editor");
        }
        if (ExcludePlatforms.Count > 0) return !ExcludePlatforms.Contains(platform);
        return IncludePlatforms.Contains(platform);
    }
}

public static class UnityFiles
{
    /// <summary>Unity ignores hidden assets: names starting with '.', ending with '~', named cvs, or *.tmp.</summary>
    public static bool IsIgnoredName(string name) =>
        name.StartsWith(".") || name.EndsWith("~") || name.Equals("cvs", StringComparison.OrdinalIgnoreCase) || name.EndsWith(".tmp", StringComparison.OrdinalIgnoreCase);

    public static IEnumerable<string> Walk(string root)
    {
        var stack = new Stack<string>();
        stack.Push(root);
        while (stack.Count > 0)
        {
            var d = stack.Pop();
            IEnumerable<string> files, dirs;
            try { files = Directory.GetFiles(d); dirs = Directory.GetDirectories(d); } catch { continue; }
            foreach (var f in files.OrderBy(x => x, StringComparer.Ordinal))
                if (!IsIgnoredName(Path.GetFileName(f))) yield return f;
            foreach (var sub in dirs.OrderByDescending(x => x, StringComparer.Ordinal))
                if (!IsIgnoredName(Path.GetFileName(sub))) stack.Push(sub);
        }
    }
}

public static class PackageRegistry
{
    /// <summary>Built-in module packages and their dependencies (Unity 6 BuiltInPackages).</summary>
    public static readonly Dictionary<string, string[]> ModuleDeps = new()
    {
        ["com.unity.modules.accessibility"] = Array.Empty<string>(),
        ["com.unity.modules.adaptiveperformance"] = new[] { "com.unity.modules.subsystems" },
        ["com.unity.modules.ai"] = Array.Empty<string>(),
        ["com.unity.modules.androidjni"] = Array.Empty<string>(),
        ["com.unity.modules.animation"] = Array.Empty<string>(),
        ["com.unity.modules.assetbundle"] = Array.Empty<string>(),
        ["com.unity.modules.audio"] = Array.Empty<string>(),
        ["com.unity.modules.cloth"] = new[] { "com.unity.modules.physics" },
        ["com.unity.modules.director"] = new[] { "com.unity.modules.audio", "com.unity.modules.animation" },
        ["com.unity.modules.hierarchycore"] = Array.Empty<string>(),
        ["com.unity.modules.imageconversion"] = Array.Empty<string>(),
        ["com.unity.modules.imgui"] = Array.Empty<string>(),
        ["com.unity.modules.jsonserialize"] = Array.Empty<string>(),
        ["com.unity.modules.particlesystem"] = Array.Empty<string>(),
        ["com.unity.modules.physics"] = Array.Empty<string>(),
        ["com.unity.modules.physics2d"] = Array.Empty<string>(),
        ["com.unity.modules.screencapture"] = new[] { "com.unity.modules.imageconversion" },
        ["com.unity.modules.subsystems"] = new[] { "com.unity.modules.jsonserialize" },
        ["com.unity.modules.terrain"] = Array.Empty<string>(),
        ["com.unity.modules.terrainphysics"] = new[] { "com.unity.modules.physics", "com.unity.modules.terrain" },
        ["com.unity.modules.tilemap"] = new[] { "com.unity.modules.physics2d" },
        ["com.unity.modules.ui"] = Array.Empty<string>(),
        ["com.unity.modules.uielements"] = new[] { "com.unity.modules.ui", "com.unity.modules.imgui", "com.unity.modules.jsonserialize", "com.unity.modules.hierarchycore" },
        ["com.unity.modules.umbra"] = Array.Empty<string>(),
        ["com.unity.modules.unityanalytics"] = new[] { "com.unity.modules.unitywebrequest", "com.unity.modules.jsonserialize" },
        ["com.unity.modules.unitywebrequest"] = Array.Empty<string>(),
        ["com.unity.modules.unitywebrequestassetbundle"] = new[] { "com.unity.modules.assetbundle", "com.unity.modules.unitywebrequest" },
        ["com.unity.modules.unitywebrequestaudio"] = new[] { "com.unity.modules.unitywebrequest", "com.unity.modules.audio" },
        ["com.unity.modules.unitywebrequesttexture"] = new[] { "com.unity.modules.unitywebrequest", "com.unity.modules.imageconversion" },
        ["com.unity.modules.unitywebrequestwww"] = new[] { "com.unity.modules.unitywebrequest", "com.unity.modules.unitywebrequestassetbundle", "com.unity.modules.unitywebrequestaudio", "com.unity.modules.audio", "com.unity.modules.assetbundle", "com.unity.modules.imageconversion" },
        ["com.unity.modules.vectorgraphics"] = Array.Empty<string>(),
        ["com.unity.modules.vehicles"] = new[] { "com.unity.modules.physics" },
        ["com.unity.modules.video"] = new[] { "com.unity.modules.audio", "com.unity.modules.ui", "com.unity.modules.unitywebrequest" },
        ["com.unity.modules.vr"] = new[] { "com.unity.modules.jsonserialize", "com.unity.modules.physics", "com.unity.modules.xr" },
        ["com.unity.modules.wind"] = Array.Empty<string>(),
        ["com.unity.modules.xr"] = new[] { "com.unity.modules.physics", "com.unity.modules.jsonserialize", "com.unity.modules.subsystems" },
    };

    public static List<PackageSource> Scan(IEnumerable<string> dirs)
    {
        var list = new List<PackageSource>();
        foreach (var d in dirs)
        {
            if (!Directory.Exists(d)) continue;
            if (File.Exists(Path.Combine(d, "package.json"))) { var p = Read(d); if (p != null) list.Add(p); continue; }
            foreach (var sub in Directory.GetDirectories(d).OrderBy(x => x))
                if (File.Exists(Path.Combine(sub, "package.json"))) { var p = Read(sub); if (p != null) list.Add(p); }
        }
        return list;
    }

    public static PackageSource Read(string dir)
    {
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "package.json")), new JsonDocumentOptions { AllowTrailingCommas = true, CommentHandling = JsonCommentHandling.Skip });
            var r = doc.RootElement;
            var p = new PackageSource
            {
                Name = r.GetProperty("name").GetString() ?? "",
                Version = r.TryGetProperty("version", out var v) ? v.GetString() ?? "" : "",
                Root = Path.GetFullPath(dir),
            };
            if (r.TryGetProperty("dependencies", out var deps) && deps.ValueKind == JsonValueKind.Object)
                foreach (var kv in deps.EnumerateObject()) p.Dependencies[kv.Name] = kv.Value.GetString() ?? "";
            return p;
        }
        catch { return null; }
    }
}

public sealed class ResolvedPackages
{
    public Dictionary<string, string> Versions = new();          // every resolved package (incl. built-in modules)
    public Dictionary<string, PackageSource> Sources = new();     // packages with C# sources we compile
    public List<string> Warnings = new();
    public List<string> Missing = new();                          // packages with no source available

    public static ResolvedPackages Resolve(string projectDir, List<PackageSource> registry)
    {
        var res = new ResolvedPackages();
        var manifestPath = Path.Combine(projectDir, "Packages", "manifest.json");
        var requested = new Dictionary<string, string>();
        if (File.Exists(manifestPath))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(manifestPath), new JsonDocumentOptions { AllowTrailingCommas = true, CommentHandling = JsonCommentHandling.Skip });
            if (doc.RootElement.TryGetProperty("dependencies", out var deps))
                foreach (var kv in deps.EnumerateObject()) requested[kv.Name] = kv.Value.GetString() ?? "";
        }
        else res.Warnings.Add("Packages/manifest.json not found: assuming no packages");

        // Embedded packages (Packages/<folder>/package.json) always win
        var embedded = new Dictionary<string, PackageSource>();
        var pkgDir = Path.Combine(projectDir, "Packages");
        if (Directory.Exists(pkgDir))
            foreach (var sub in Directory.GetDirectories(pkgDir))
            {
                var p = PackageRegistry.Read(sub);
                if (p != null) { p.Embedded = true; embedded[p.Name] = p; }
            }
        // file: references in the manifest
        foreach (var kv in requested.ToList())
        {
            if (kv.Value.StartsWith("file:"))
            {
                var path = kv.Value.Substring(5);
                if (!Path.IsPathRooted(path)) path = Path.GetFullPath(Path.Combine(pkgDir, path));
                var p = PackageRegistry.Read(path);
                if (p != null) { p.Embedded = true; embedded[p.Name] = p; requested[kv.Key] = p.Version; }
            }
        }
        foreach (var e in embedded.Values) requested[e.Name] = e.Version;

        var pinned = new HashSet<string>(requested.Keys);
        var versions = new Dictionary<string, string>(requested);
        var queue = new Queue<string>(requested.Keys);
        var chosen = new Dictionary<string, PackageSource>();
        int guard = 0;
        while (queue.Count > 0 && guard++ < 10000)
        {
            var name = queue.Dequeue();
            var ver = versions[name];
            IEnumerable<KeyValuePair<string, string>> deps;
            if (PackageRegistry.ModuleDeps.TryGetValue(name, out var mdeps))
                deps = mdeps.Select(d => new KeyValuePair<string, string>(d, "1.0.0"));
            else
            {
                var src = embedded.TryGetValue(name, out var em) ? em : Pick(registry, name, ver);
                if (src == null) { deps = Enumerable.Empty<KeyValuePair<string, string>>(); chosen.Remove(name); }
                else { chosen[name] = src; deps = src.Dependencies; }
            }
            foreach (var d in deps)
            {
                if (pinned.Contains(d.Key)) continue;
                if (!versions.TryGetValue(d.Key, out var cur))
                {
                    versions[d.Key] = d.Value; queue.Enqueue(d.Key);
                }
                else
                {
                    var a = UVersion.Parse(cur); var b = UVersion.Parse(d.Value);
                    if (a != null && b != null && b.CompareTo(a) > 0) { versions[d.Key] = d.Value; queue.Enqueue(d.Key); }
                }
            }
        }
        res.Versions = versions;
        foreach (var (name, ver) in versions)
        {
            if (name.StartsWith("com.unity.modules.")) continue;
            if (chosen.TryGetValue(name, out var src))
            {
                res.Sources[name] = src;
                if (!src.Embedded && src.Version != ver)
                    res.Warnings.Add($"package {name}@{ver}: using sources of version {src.Version} (exact version not available offline)");
            }
            else
            {
                res.Missing.Add($"{name}@{ver}");
            }
        }
        return res;
    }

    static PackageSource Pick(List<PackageSource> registry, string name, string version)
    {
        var cands = registry.Where(p => p.Name == name).ToList();
        if (cands.Count == 0) return null;
        var exact = cands.FirstOrDefault(p => p.Version == version);
        if (exact != null) return exact;
        var want = UVersion.Parse(version);
        if (want == null) return cands.OrderByDescending(p => UVersion.Parse(p.Version)).First();
        // closest: prefer the nearest version (highest <= wanted, else lowest >= wanted)
        var below = cands.Where(p => UVersion.Parse(p.Version) is { } v && v.CompareTo(want) <= 0).OrderByDescending(p => UVersion.Parse(p.Version)).FirstOrDefault();
        return below ?? cands.OrderBy(p => UVersion.Parse(p.Version)).First();
    }
}
