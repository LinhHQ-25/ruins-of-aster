using System.Text.RegularExpressions;

namespace UnityCompileCheck;

/// <summary>Version parsing compatible with Unity editor versions (6000.3.9f1) and SemVer (1.1.0-pre.6).</summary>
public sealed class UVersion : IComparable<UVersion>
{
    public int Major, Minor, Patch;
    public int Rank;      // 0 = alpha/preview/exp/pre, 1 = beta, 2 = rc, 3 = release (f / none), 4 = patch release (p)
    public int RankNum;
    public string Raw = "";

    static readonly Regex Rx = new(@"^\s*(\d+)(?:\.(\d+))?(?:\.(\d+))?(.*)$");

    public static UVersion Parse(string s)
    {
        var v = new UVersion { Raw = s ?? "" };
        var m = Rx.Match(s ?? "");
        if (!m.Success) return null;
        v.Major = int.Parse(m.Groups[1].Value);
        v.Minor = m.Groups[2].Success ? int.Parse(m.Groups[2].Value) : 0;
        v.Patch = m.Groups[3].Success ? int.Parse(m.Groups[3].Value) : 0;
        var suffix = m.Groups[4].Value.Trim().TrimStart('-', '.').ToLowerInvariant();
        v.Rank = 3;
        if (suffix.Length > 0)
        {
            var num = Regex.Match(suffix, @"(\d+)\s*$");
            v.RankNum = num.Success ? int.Parse(num.Groups[1].Value) : 0;
            if (suffix.StartsWith("a") || suffix.StartsWith("pre") || suffix.StartsWith("exp") || suffix.StartsWith("x")) v.Rank = 0;
            else if (suffix.StartsWith("b")) v.Rank = 1;
            else if (suffix.StartsWith("rc") || suffix.StartsWith("c")) v.Rank = 2;
            else if (suffix.StartsWith("f")) v.Rank = 3;
            else if (suffix.StartsWith("p")) v.Rank = 4;
            else v.Rank = 0;
        }
        return v;
    }

    public int CompareTo(UVersion o)
    {
        int c = Major.CompareTo(o.Major); if (c != 0) return c;
        c = Minor.CompareTo(o.Minor); if (c != 0) return c;
        c = Patch.CompareTo(o.Patch); if (c != 0) return c;
        c = Rank.CompareTo(o.Rank); if (c != 0) return c;
        // "6000.3.9" (no suffix) vs "6000.3.9f1": treat as equal release
        if (Rank == 3) return 0;
        return RankNum.CompareTo(o.RankNum);
    }

    public override string ToString() => Raw;

    /// <summary>
    /// Evaluates a Unity asmdef versionDefines expression:
    /// "" (any), "1.0.0" (x &gt;= 1.0.0), "[1.0,2.0)", "(1.0,2.0]", "[1.0]" (exact).
    /// </summary>
    public static bool Satisfies(UVersion v, string expr)
    {
        if (v == null) return false;
        expr = (expr ?? "").Trim();
        if (expr.Length == 0) return true;
        if (expr[0] == '[' || expr[0] == '(')
        {
            bool minIncl = expr[0] == '[';
            char last = expr[^1];
            bool maxIncl = last == ']';
            var inner = expr.Substring(1, expr.Length - 2);
            var parts = inner.Split(',');
            if (parts.Length == 1)
            {
                var e = Parse(parts[0]);
                return e != null && v.CompareTo(e) == 0;
            }
            var lo = string.IsNullOrWhiteSpace(parts[0]) ? null : Parse(parts[0]);
            var hi = string.IsNullOrWhiteSpace(parts[1]) ? null : Parse(parts[1]);
            if (lo != null) { int c = v.CompareTo(lo); if (c < 0 || (c == 0 && !minIncl)) return false; }
            if (hi != null) { int c = v.CompareTo(hi); if (c > 0 || (c == 0 && !maxIncl)) return false; }
            return true;
        }
        var min = Parse(expr);
        return min != null && v.CompareTo(min) >= 0;
    }
}
