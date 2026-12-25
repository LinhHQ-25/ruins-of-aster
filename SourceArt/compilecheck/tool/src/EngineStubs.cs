using Microsoft.CodeAnalysis;

namespace UnityCompileCheck;

/// <summary>Builds UnityEngine.dll and UnityEditor.dll reference stubs from the UnityCsReference tree.</summary>
public static class EngineStubs
{
    // Modules whose folder name does not end in "Editor" but which ship in UnityEditor.*Module.dll
    static readonly HashSet<string> EditorOnlyModules = new(StringComparer.OrdinalIgnoreCase)
    {
        "AssetDatabase", "ContentBuild", "EditorToolbar", "GridAndSnap", "InAppPurchasing", "LevelPlay", "Licensing",
        "PackageManager", "PackageManagerUI", "Progress", "QuickSearch", "SafeMode", "SceneView", "ShaderFoundry",
        "ShortcutManager", "UMPE", "UIBuilder",
    };

    public static bool IsEditorFile(string relPath)
    {
        var parts = relPath.Replace('\\', '/').Split('/');
        if (parts[0] == "Editor") return true;
        if (parts[0] == "Modules" && parts.Length > 1)
        {
            var m = parts[1];
            if (m.EndsWith("Editor", StringComparison.Ordinal) || EditorOnlyModules.Contains(m)) return true;
        }
        // any "Editor" folder below a runtime module
        for (int i = 1; i < parts.Length - 1; i++) if (parts[i] == "Editor") return true;
        return false;
    }

    /// <summary>Module folder for a source file (used to map engine types to com.unity.modules.* packages).</summary>
    public static string ModuleOf(string relPath)
    {
        var parts = relPath.Replace('\\', '/').Split('/');
        if (parts[0] == "Modules" && parts.Length > 1) return parts[1];
        if (parts[0] == "Runtime") return "Core";
        return "Editor";
    }

    public static List<MetadataReference> NetStandardRefs(string dir)
    {
        return Directory.GetFiles(dir, "*.dll").OrderBy(x => x)
            .Select(p => (MetadataReference)MetadataReference.CreateFromFile(p)).ToList();
    }

    public static int Build(string unitySourceRoot, string netstandardDir, string outDir, bool onlyEngine, string patchesDir)
    {
        Directory.CreateDirectory(outDir);
        var all = Directory.EnumerateFiles(unitySourceRoot, "*.cs", SearchOption.AllDirectories)
            .Where(f => !f.Contains("/.git/"))
            .Select(f => (full: f, rel: Path.GetRelativePath(unitySourceRoot, f)))
            .ToList();
        var engine = all.Where(f => !IsEditorFile(f.rel)).Select(f => f.full).OrderBy(x => x, StringComparer.Ordinal).ToList();
        var editor = all.Where(f => IsEditorFile(f.rel)).Select(f => f.full).OrderBy(x => x, StringComparer.Ordinal).ToList();
        if (!string.IsNullOrEmpty(patchesDir))
        {
            // Hand-written replacements for code Unity generates at build time (not in UnityCsReference)
            var pe = Path.Combine(patchesDir, "UnityEngine");
            var pd = Path.Combine(patchesDir, "UnityEditor");
            if (Directory.Exists(pe)) engine.AddRange(Directory.GetFiles(pe, "*.cs").OrderBy(x => x));
            if (Directory.Exists(pd)) editor.AddRange(Directory.GetFiles(pd, "*.cs").OrderBy(x => x));
        }
        Console.WriteLine($"Unity source: {engine.Count} engine files, {editor.Count} editor files");

        var bcl = NetStandardRefs(netstandardDir);
        // The reference source is already preprocessed for the editor build; defines only matter for the odd leftover #if.
        var defines = new List<string> { "UNITY_EDITOR", "ENABLE_MONO", "UNITY_64" };

        var engineOut = Path.Combine(outDir, "UnityEngine.dll");
        var r1 = StubBuilder.Build(new StubBuildRequest
        {
            AssemblyName = "UnityEngine",
            Files = engine,
            Defines = defines,
            References = bcl,
            OutputPath = engineOut,
            LogPath = Path.Combine(outDir, "logs", "UnityEngine.removed.txt"),
            SourceRootForLog = unitySourceRoot,
            TypeMapPath = Path.Combine(outDir, "UnityEngine.typemap.tsv"),
        });
        if (!r1.Success) { foreach (var m in r1.FatalMessages) Console.WriteLine("  " + m); return 1; }
        if (onlyEngine) return 0;

        var refs = new List<MetadataReference>(bcl) { MetadataReference.CreateFromFile(engineOut) };
        var r2 = StubBuilder.Build(new StubBuildRequest
        {
            AssemblyName = "UnityEditor",
            Files = editor,
            Defines = defines,
            References = refs,
            OutputPath = Path.Combine(outDir, "UnityEditor.dll"),
            LogPath = Path.Combine(outDir, "logs", "UnityEditor.removed.txt"),
            SourceRootForLog = unitySourceRoot,
            TypeMapPath = Path.Combine(outDir, "UnityEditor.typemap.tsv"),
        });
        if (!r2.Success) { foreach (var m in r2.FatalMessages) Console.WriteLine("  " + m); return 1; }
        return 0;
    }
}
