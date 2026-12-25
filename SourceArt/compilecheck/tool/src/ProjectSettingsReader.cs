using System.Text.RegularExpressions;

namespace UnityCompileCheck;

/// <summary>Minimal reader for the few ProjectSettings values that influence script compilation.</summary>
public sealed class ProjectSettingsInfo
{
    public string EditorVersion = "";
    public int ActiveInputHandler = 1;
    public bool AllowUnsafeCode;
    public bool SuppressCommonWarnings = true;
    public int ApiCompatibilityLevel = 6;                 // 6 = .NET Standard 2.1, 3 = .NET Framework
    public Dictionary<string, int> ApiCompatibilityPerPlatform = new();
    public int EditorAssembliesCompatibilityLevel = 1;    // 1 = Default (.NET Framework), 2 = .NET Framework, 3 = .NET Standard
    public Dictionary<string, string> ScriptingDefineSymbols = new();
    public Dictionary<string, string> AdditionalCompilerArguments = new();
    public Dictionary<string, int> ScriptingBackend = new();
    public List<string> Notes = new();

    public static ProjectSettingsInfo Read(string projectDir)
    {
        var info = new ProjectSettingsInfo();
        var pv = Path.Combine(projectDir, "ProjectSettings", "ProjectVersion.txt");
        if (File.Exists(pv))
        {
            var m = Regex.Match(File.ReadAllText(pv), @"m_EditorVersion:\s*(\S+)");
            if (m.Success) info.EditorVersion = m.Groups[1].Value;
        }
        var ps = Path.Combine(projectDir, "ProjectSettings", "ProjectSettings.asset");
        if (!File.Exists(ps)) { info.Notes.Add("ProjectSettings/ProjectSettings.asset not found: using defaults"); return info; }
        var lines = File.ReadAllLines(ps);
        for (int i = 0; i < lines.Length; i++)
        {
            var line = lines[i];
            var m = Regex.Match(line, @"^(\s*)([A-Za-z0-9_]+):\s*(.*)$");
            if (!m.Success) continue;
            string indent = m.Groups[1].Value, key = m.Groups[2].Value, val = m.Groups[3].Value.Trim();
            switch (key)
            {
                case "activeInputHandler": int.TryParse(val, out info.ActiveInputHandler); break;
                case "allowUnsafeCode": info.AllowUnsafeCode = val == "1"; break;
                case "suppressCommonWarnings": info.SuppressCommonWarnings = val != "0"; break;
                case "apiCompatibilityLevel": int.TryParse(val, out info.ApiCompatibilityLevel); break;
                case "editorAssembliesCompatibilityLevel": int.TryParse(val, out info.EditorAssembliesCompatibilityLevel); break;
                case "scriptingDefineSymbols": ReadMap(lines, ref i, indent, val, info.ScriptingDefineSymbols); break;
                case "additionalCompilerArguments": ReadMap(lines, ref i, indent, val, info.AdditionalCompilerArguments); break;
                case "apiCompatibilityLevelPerPlatform":
                {
                    var map = new Dictionary<string, string>();
                    ReadMap(lines, ref i, indent, val, map);
                    foreach (var kv in map) if (int.TryParse(kv.Value, out var n)) info.ApiCompatibilityPerPlatform[kv.Key] = n;
                    break;
                }
                case "scriptingBackend":
                {
                    var map = new Dictionary<string, string>();
                    ReadMap(lines, ref i, indent, val, map);
                    foreach (var kv in map) if (int.TryParse(kv.Value, out var n)) info.ScriptingBackend[kv.Key] = n;
                    break;
                }
            }
        }
        return info;
    }

    // Reads either "{}" / "{A: x, B: y}" inline maps or an indented block of "Key: value" lines.
    // additionalCompilerArguments uses lists ("Android:\n - -nowarn:0618") which are flattened with ';'.
    static void ReadMap(string[] lines, ref int i, string indent, string inline, Dictionary<string, string> map)
    {
        if (inline.StartsWith("{"))
        {
            var body = inline.Trim('{', '}').Trim();
            if (body.Length == 0) return;
            foreach (var part in body.Split(','))
            {
                var kv = part.Split(':', 2);
                if (kv.Length == 2) map[kv[0].Trim()] = kv[1].Trim();
            }
            return;
        }
        string lastKey = null;
        while (i + 1 < lines.Length)
        {
            var next = lines[i + 1];
            var m = Regex.Match(next, @"^(\s*)(.*)$");
            var ind = m.Groups[1].Value;
            if (ind.Length <= indent.Length && !next.TrimStart().StartsWith("- ")) break;
            if (next.TrimStart().StartsWith("- ") && ind.Length < indent.Length) break;
            i++;
            var t = next.Trim();
            if (t.StartsWith("- ") && lastKey != null)
            {
                map[lastKey] = (map.TryGetValue(lastKey, out var prev) && prev.Length > 0 ? prev + ";" : "") + t.Substring(2).Trim();
                continue;
            }
            var kv = t.Split(':', 2);
            if (kv.Length == 2) { lastKey = kv[0].Trim(); map[lastKey] = kv[1].Trim(); }
        }
    }
}
