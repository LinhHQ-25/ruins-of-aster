namespace UnityCompileCheck;

public static class Program
{
    public static int Main(string[] args)
    {
        if (args.Length == 0) { Usage(); return 2; }
        try
        {
            switch (args[0])
            {
                case "engine-stubs":
                {
                    // engine-stubs <unitySourceRoot> <netstandardDir> <outDir> [--engine-only] [--patches dir] [--version 6000.3.9f1]
                    int pi = Array.IndexOf(args, "--patches");
                    int vi = Array.IndexOf(args, "--version");
                    int rc = EngineStubs.Build(args[1], args[2], args[3], args.Contains("--engine-only"), pi > 0 ? args[pi + 1] : null);
                    if (rc == 0 && vi > 0) File.WriteAllText(Path.Combine(args[3], "unity-version.txt"), args[vi + 1] + "\n");
                    return rc;
                }
                case "check":
                    return Check(args.Skip(1).ToArray());
                default:
                    Usage(); return 2;
            }
        }
        catch (Exception e)
        {
            Console.Error.WriteLine("internal error: " + e);
            return 3;
        }
    }

    static int Check(string[] a)
    {
        var o = new CheckOptions();
        string project = null;
        for (int i = 0; i < a.Length; i++)
        {
            string Next() => i + 1 < a.Length ? a[++i] : throw new ArgumentException("missing value for " + a[i]);
            switch (a[i])
            {
                case "--android": o.Player = true; o.Target = BuildTargetKind.Android; break;
                case "--android-editor": o.Player = false; o.Target = BuildTargetKind.Android; break;
                case "--standalone-player": o.Player = true; o.Target = BuildTargetKind.Standalone; break;
                case "--editor-os": o.EditorOs = Next(); break;
                case "--warnings": o.ShowWarnings = true; break;
                case "--dev": o.DevelopmentBuild = true; break;
                case "--define": case "-d": o.ExtraDefines.AddRange(Next().Split(';', StringSplitOptions.RemoveEmptyEntries)); break;
                case "--no-module-check": o.ModuleCheck = false; break;
                case "--rebuild-packages": o.Rebuild = true; break;
                case "--include-tests": o.IncludeTestAssemblies = true; break;
                case "--verbose": o.Verbose = true; break;
                case "--stubs": o.EngineStubDir = Next(); break;
                case "--netstandard": o.NetStandardDir = Next(); break;
                case "--cache": o.CacheDir = Next(); break;
                case "--packages": o.PackageSearchDirs.Add(Next()); break;
                default:
                    if (a[i].StartsWith("-")) throw new ArgumentException("unknown option " + a[i]);
                    if (project != null) throw new ArgumentException("more than one project path given");
                    project = a[i]; break;
            }
        }
        if (project == null) { Usage(); return 2; }
        o.ProjectDir = project;
        return new Checker(o).Run();
    }

    static void Usage()
    {
        Console.Error.WriteLine(@"usage:
  UnityCompileCheck engine-stubs <unitySourceRoot> <netstandardDir> <outDir> [--patches dir] [--version X]
  UnityCompileCheck check <UnityProject> --stubs dir --netstandard dir --cache dir --packages dir [--packages dir2...]
        [--android | --android-editor | --standalone-player] [--editor-os win|osx|linux] [--dev]
        [--warnings] [--define SYM[;SYM]] [--no-module-check] [--rebuild-packages] [--include-tests] [--verbose]");
    }
}
