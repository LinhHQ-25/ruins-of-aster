using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace UnityCompileCheck;

/// <summary>
/// UnityEngine is merged into a single stub, but in Unity each engine module (Physics, Physics2D, Audio...)
/// is only referenced when its built-in package (com.unity.modules.*) is enabled in Packages/manifest.json
/// (directly or as a dependency). This pass reports uses of engine types whose module is not enabled.
/// </summary>
public static class ModuleCheck
{
    // Engine module folder (UnityCsReference/Modules/X) -> built-in package that enables it
    static readonly Dictionary<string, string> ModuleFolderToPackage = new(StringComparer.OrdinalIgnoreCase)
    {
        ["AI"] = "com.unity.modules.ai",
        ["AndroidJNI"] = "com.unity.modules.androidjni",
        ["Animation"] = "com.unity.modules.animation",
        ["AssetBundle"] = "com.unity.modules.assetbundle",
        ["Audio"] = "com.unity.modules.audio",
        ["Cloth"] = "com.unity.modules.cloth",
        ["Director"] = "com.unity.modules.director",
        ["ImageConversion"] = "com.unity.modules.imageconversion",
        ["IMGUI"] = "com.unity.modules.imgui",
        ["JSONSerialize"] = "com.unity.modules.jsonserialize",
        ["ParticleSystem"] = "com.unity.modules.particlesystem",
        ["Physics"] = "com.unity.modules.physics",
        ["Physics2D"] = "com.unity.modules.physics2d",
        ["ScreenCapture"] = "com.unity.modules.screencapture",
        ["Terrain"] = "com.unity.modules.terrain",
        ["TerrainPhysics"] = "com.unity.modules.terrainphysics",
        ["Tilemap"] = "com.unity.modules.tilemap",
        ["UI"] = "com.unity.modules.ui",
        ["UIElements"] = "com.unity.modules.uielements",
        ["UnityAnalytics"] = "com.unity.modules.unityanalytics",
        ["UnityWebRequest"] = "com.unity.modules.unitywebrequest",
        ["UnityWebRequestAssetBundle"] = "com.unity.modules.unitywebrequestassetbundle",
        ["UnityWebRequestAudio"] = "com.unity.modules.unitywebrequestaudio",
        ["UnityWebRequestTexture"] = "com.unity.modules.unitywebrequesttexture",
        ["UnityWebRequestWWW"] = "com.unity.modules.unitywebrequestwww",
        ["Vehicles"] = "com.unity.modules.vehicles",
        ["Video"] = "com.unity.modules.video",
        ["VR"] = "com.unity.modules.vr",
        ["Wind"] = "com.unity.modules.wind",
        ["XR"] = "com.unity.modules.xr",
        ["Subsystems"] = "com.unity.modules.subsystems",
    };

    static Dictionary<string, string> LoadTypeMap(string stubDir)
    {
        var map = new Dictionary<string, string>(StringComparer.Ordinal);
        var p = Path.Combine(stubDir, "UnityEngine.typemap.tsv");
        if (!File.Exists(p)) return map;
        foreach (var line in File.ReadLines(p))
        {
            var t = line.Split('\t');
            if (t.Length == 2) map.TryAdd(t[0], t[1]);
        }
        return map;
    }

    public static List<string> Run(List<CSharpCompilation> comps, string stubDir, HashSet<string> enabledPackages, string proj)
    {
        var output = new List<string>();
        var typeMap = LoadTypeMap(stubDir);
        if (typeMap.Count == 0) return output;
        var reported = new HashSet<string>();
        foreach (var comp in comps)
        {
            foreach (var tree in comp.SyntaxTrees)
            {
                var model = comp.GetSemanticModel(tree);
                foreach (var node in tree.GetRoot().DescendantNodes().OfType<SimpleNameSyntax>())
                {
                    var sym = model.GetSymbolInfo(node).Symbol;
                    if (sym == null) continue;
                    var type = sym as INamedTypeSymbol ?? sym.ContainingType;
                    if (sym is IMethodSymbol { ReducedFrom: not null } red) type = red.ReducedFrom.ContainingType;
                    if (type == null) continue;
                    while (type.ContainingType != null) type = type.ContainingType;
                    if (type.ContainingAssembly?.Name != "UnityEngine") continue;
                    var full = type.ContainingNamespace.IsGlobalNamespace ? type.MetadataName : type.ContainingNamespace.ToDisplayString() + "." + type.MetadataName;
                    if (!typeMap.TryGetValue(full, out var src)) continue;
                    var parts = src.Replace('\\', '/').Split('/');
                    if (parts.Length < 2 || parts[0] != "Modules") continue;
                    if (!ModuleFolderToPackage.TryGetValue(parts[1], out var pkg)) continue;
                    if (enabledPackages.Contains(pkg)) continue;
                    var span = node.GetLocation().GetLineSpan();
                    var key = span.Path + "|" + full;
                    if (!reported.Add(key)) continue;
                    var rel = Path.GetRelativePath(proj, span.Path).Replace('\\', '/');
                    output.Add($"{rel}({span.StartLinePosition.Line + 1},{span.StartLinePosition.Character + 1}): warning UCC0001: '{type.ToDisplayString()}' belongs to the engine module '{parts[1]}', whose built-in package '{pkg}' is not enabled in Packages/manifest.json (nor pulled in by a dependency). Unity will not compile this unless the module is enabled.");
                }
            }
        }
        return output;
    }
}
