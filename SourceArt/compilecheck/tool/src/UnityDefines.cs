namespace UnityCompileCheck;

public enum BuildTargetKind { Standalone, Android }

/// <summary>
/// The scripting define symbols Unity 6 passes to the C# compiler.
/// The list mirrors what Unity 6000.x writes into generated .csproj files
/// (editor: Windows host, Standalone or Android active build target).
/// </summary>
public sealed class DefineSettings
{
    public UVersion UnityVersion = UVersion.Parse("6000.3.9f1");
    public BuildTargetKind Target = BuildTargetKind.Standalone;
    public bool Editor = true;                 // compiling inside the editor (UNITY_EDITOR) vs a player build
    public string EditorOs = "win";            // win | osx | linux
    public int ActiveInputHandler = 1;         // 0 old, 1 new (Input System), 2 both
    public bool Il2Cpp = false;                // player scripting backend (only relevant when !Editor)
    public bool DevelopmentBuild = false;      // player development build
    public bool IncludeTests = true;           // UNITY_INCLUDE_TESTS (editor only)
    public List<string> ExtraDefines = new();  // ProjectSettings scriptingDefineSymbols + csc.rsp + --define

    public static readonly (int, int)[] VersionSteps =
    {
        (5,3),(5,4),(5,5),(5,6),
        (2017,1),(2017,2),(2017,3),(2017,4),
        (2018,1),(2018,2),(2018,3),(2018,4),
        (2019,1),(2019,2),(2019,3),(2019,4),
        (2020,1),(2020,2),(2020,3),
        (2021,1),(2021,2),(2021,3),
        (2022,1),(2022,2),(2022,3),
        (2023,1),(2023,2),(2023,3),
    };

    /// <summary>Defines for an assembly. editorOnlyAssembly: Assembly-CSharp-Editor / editor asmdefs.</summary>
    public List<string> Build(bool editorOnlyAssembly, bool netFrameworkProfile)
    {
        var d = new List<string>();
        var v = UnityVersion;
        d.Add($"UNITY_{v.Major}_{v.Minor}_{v.Patch}");
        d.Add($"UNITY_{v.Major}_{v.Minor}");
        d.Add($"UNITY_{v.Major}");
        foreach (var (maj, min) in VersionSteps)
            if (v.Major > maj || (v.Major == maj && v.Minor >= min)) d.Add($"UNITY_{maj}_{min}_OR_NEWER");
        if (v.Major >= 6000)
            for (int m = 0; m <= v.Minor; m++) d.Add($"UNITY_6000_{m}_OR_NEWER");

        d.AddRange(new[]
        {
            "PLATFORM_ARCH_64", "UNITY_64",
            "ENABLE_AR", "ENABLE_AUDIO", "ENABLE_CACHING", "ENABLE_CLOTH", "ENABLE_EVENT_QUEUE", "ENABLE_MICROPHONE",
            "ENABLE_MULTIPLE_DISPLAYS", "ENABLE_PHYSICS", "ENABLE_TEXTURE_STREAMING", "ENABLE_VIRTUALTEXTURING",
            "ENABLE_LZMA", "ENABLE_UNITYEVENTS", "ENABLE_VR", "ENABLE_WEBCAM", "ENABLE_UNITYWEBREQUEST", "ENABLE_WWW",
            "ENABLE_CLOUD_SERVICES", "ENABLE_CLOUD_SERVICES_ADS", "ENABLE_CLOUD_SERVICES_USE_WEBREQUEST",
            "ENABLE_UNITY_CONSENT", "ENABLE_UNITY_CLOUD_IDENTIFIERS", "ENABLE_CLOUD_SERVICES_CRASH_REPORTING",
            "ENABLE_CLOUD_SERVICES_PURCHASING", "ENABLE_CLOUD_SERVICES_ANALYTICS", "ENABLE_CLOUD_SERVICES_BUILD",
            "ENABLE_UNITY_GAME_SERVICES_ANALYTICS_SUPPORT", "ENABLE_WEBSOCKET_CLIENT",
            "ENABLE_GENERATE_NATIVE_PLUGINS_FOR_ASSEMBLIES_API", "ENABLE_DIRECTOR_AUDIO", "ENABLE_DIRECTOR_TEXTURE",
            "ENABLE_MANAGED_JOBS", "ENABLE_MANAGED_TRANSFORM_JOBS", "ENABLE_MANAGED_ANIMATION_JOBS",
            "ENABLE_MANAGED_AUDIO_JOBS", "ENABLE_MANAGED_UNITYTLS", "INCLUDE_DYNAMIC_GI", "ENABLE_SCRIPTING_GC_WBARRIERS",
            "PLATFORM_SUPPORTS_MONO", "RENDER_SOFTWARE_CURSOR", "ENABLE_VIDEO", "ENABLE_ACCELERATOR_CLIENT_DEBUGGING",
            "ENABLE_NAVIGATION_OFFMESHLINK_TO_NAVMESHLINK", "TEXTCORE_1_0_OR_NEWER", "ENABLE_RUNTIME_GI", "ENABLE_NETWORK",
            "ENABLE_CRUNCH_TEXTURE_COMPRESSION", "ENABLE_CLUSTER_SYNC", "ENABLE_CLUSTERINPUT",
            "ENABLE_CUSTOM_RENDER_TEXTURE", "ENABLE_DIRECTOR", "ENABLE_LOCALIZATION", "ENABLE_SPRITES", "ENABLE_TERRAIN",
            "ENABLE_TILEMAP", "ENABLE_TIMELINE", "TEXTCORE_FONT_ENGINE_1_5_OR_NEWER", "TEXTCORE_TEXT_ENGINE_1_5_OR_NEWER",
            "CSHARP_7_OR_LATER", "CSHARP_7_3_OR_NEWER",
        });

        // Platform
        if (Target == BuildTargetKind.Standalone)
        {
            string os = Editor ? EditorOs : "win";
            string suffix = os switch { "osx" => "OSX", "linux" => "LINUX", _ => "WIN" };
            d.AddRange(new[] { "PLATFORM_STANDALONE_" + suffix, "PLATFORM_STANDALONE", "UNITY_STANDALONE_" + suffix, "UNITY_STANDALONE",
                "ENABLE_MOVIES", "ENABLE_NVIDIA", "ENABLE_AMD", "ENABLE_OUT_OF_PROCESS_CRASH_HANDLER",
                "PLATFORM_UPDATES_TIME_OUTSIDE_OF_PLAYER_LOOP", "ENABLE_WEBSOCKET_HOST" });
        }
        else
        {
            d.AddRange(new[] { "PLATFORM_ANDROID", "UNITY_ANDROID", "UNITY_ANDROID_API", "ENABLE_EGL",
                "ENABLE_SPATIALTRACKING", "ENABLE_ETC_COMPRESSION", "PLATFORM_EXTENDS_VULKAN_DEVICE",
                "PLATFORM_HAS_MULTIPLE_SWAPCHAINS", "UNITY_CAN_SHOW_SPLASH_SCREEN", "UNITY_HAS_GOOGLEVR",
                "ENABLE_UNITYADS_RUNTIME", "UNITY_UNITYADS_API", "ENABLE_RUNTIME_PERMISSIONS", "ENABLE_ENGINE_CODE_STRIPPING",
                "UNITY_ASTC_ONLY_DECOMPRESS", "ANDROID_USE_SWAPPY", "ENABLE_ONSCREEN_KEYBOARD", "PLATFORM_SUPPORTS_ADS_ID" });
        }

        // Scripting backend / runtime
        if (Editor || !Il2Cpp) d.Add("ENABLE_MONO"); else d.Add("ENABLE_IL2CPP");

        // API compatibility
        if (netFrameworkProfile) { d.Add("NET_4_6"); d.Add("NET_UNITY_4_8"); }
        else { d.Add("NET_STANDARD_2_0"); d.Add("NET_STANDARD"); d.Add("NET_STANDARD_2_1"); d.Add("NETSTANDARD"); d.Add("NETSTANDARD2_1"); }

        if (Editor)
        {
            d.AddRange(new[] { "ENABLE_PROFILER", "DEBUG", "TRACE", "UNITY_ASSERTIONS", "UNITY_EDITOR", "UNITY_EDITOR_64",
                "UNITY_EDITOR_" + (EditorOs switch { "osx" => "OSX", "linux" => "LINUX", _ => "WIN" }),
                "ENABLE_UNITY_COLLECTIONS_CHECKS", "ENABLE_BURST_AOT", "UNITY_TEAM_LICENSE",
                "ENABLE_EDITOR_GAME_SERVICES", "ENABLE_CLOUD_LICENSE", "ENABLE_EDITOR_HUB_LICENSE" });
            if (IncludeTests) d.Add("UNITY_INCLUDE_TESTS");
        }
        else if (DevelopmentBuild)
        {
            d.AddRange(new[] { "DEVELOPMENT_BUILD", "ENABLE_PROFILER", "UNITY_ASSERTIONS" });
        }

        if (ActiveInputHandler == 0 || ActiveInputHandler == 2) d.Add("ENABLE_LEGACY_INPUT_MANAGER");
        if (ActiveInputHandler == 1 || ActiveInputHandler == 2) d.Add("ENABLE_INPUT_SYSTEM");

        if (editorOnlyAssembly) d.Add("UNITY_EDITOR_ONLY_COMPILATION");

        d.AddRange(ExtraDefines);
        return d.Where(x => !string.IsNullOrWhiteSpace(x)).Distinct().ToList();
    }

    public string Key() => $"{UnityVersion}|{Target}|{Editor}|{EditorOs}|{ActiveInputHandler}|{Il2Cpp}|{DevelopmentBuild}|{IncludeTests}|{string.Join(";", ExtraDefines)}";
}
