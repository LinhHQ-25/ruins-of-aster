// Ruins of Aster — editor menu: project check, ARCore setup, Android build.
// Nothing here runs automatically and nothing overwrites a working configuration silently:
// "Kiểm tra dự án" only reports; "Sửa cấu hình thiếu" lists each change and asks before applying it.
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEditor.XR.Management;
using UnityEditor.XR.Management.Metadata;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.XR.Management;

namespace Aster.EditorTools
{
    public static class AsterProjectSetup
    {
        const string MainScene = "Assets/Scenes/Main.unity";
        const string WorldPath = "Assets/Resources/Art/World.fbx";

        static readonly string[] RequiredNodes =
        {
            "P_Spawn", "P_SpawnLook", "P_Menu", "P_MenuLook", "P_EndCam", "P_EndLook", "P_Skylight", "P_ReceiverTarget",
            "P_ForestStart", "P_ForestStartLook", "P_DeskCam", "P_DeskCenter", "P_DeskTray", "P_DeskStele", "P_DeskDoor", "P_DeskLantern",
            "AX_O", "AX_X", "AX_Y", "AX_Z", "I_Journal", "I_Flashlight", "I_RubKit", "I_Disc", "I_GateLever", "I_ShutterLever", "I_Valve", "I_Handle",
            "I_MachineLever", "I_Diorama", "I_Drawer", "I_SkyAr", "I_TabletDoor", "I_TabletCrate", "I_DigSite", "I_Stele", "I_StarSluice", "I_ForestSluice",
            "I_Recorder", "I_Bedroll", "I_Backpack", "I_StarRule", "I_FallGate", "I_Shortcut", "A_GateDoorL", "A_GateDoorR", "A_Shutter",
            "A_Wheel", "A_LineShaft", "A_Banjo", "A_BanjoCarriage", "W_Pool", "W_Basin", "W_Reservoir", "W_StarBasin",
            "ZONE_Hall", "ZONE_Cistern", "ZONE_Forest", "TRIG_SteleRoom", "TRIG_Camp", "G_RubBoard", "G_SteleBack"
        };

        static readonly string[] RequiredFx =
        {
            "GlyphCarved", "GlyphBronze", "GlyphPaper", "GlyphUv", "GlyphMoon", "GlyphShadow", "Paint", "Firefly", "TorchLens", "TorchBeam",
            "StarGlow", "MoonRay", "Ghost", "SkyDome", "Soil", "Reticle"
        };

        [MenuItem("Aster/Kiểm tra dự án (chỉ báo cáo)")]
        public static void Validate()
        {
            var issues = new List<string>();
            var info = new List<string>();
            var world = AssetDatabase.LoadAssetAtPath<GameObject>(WorldPath);
            if (world == null) issues.Add("Thiếu " + WorldPath);
            else
            {
                var names = new HashSet<string>();
                foreach (var t in world.GetComponentsInChildren<Transform>(true)) names.Add(t.name);
                foreach (string n in RequiredNodes) if (!names.Contains(n)) issues.Add("World.fbx thiếu node " + n);
                foreach (string p in new[] { "I_Dial", "I_Mirror", "I_FinalValve", "I_DawnMirror", "A_DialDrum" })
                    for (int i = 0; i < 3; i++) if (!names.Contains(p + i)) issues.Add("World.fbx thiếu node " + p + i);
                for (int i = 0; i < 4; i++) foreach (string p in new[] { "I_Socket", "I_Eye" }) if (!names.Contains(p + i)) issues.Add("World.fbx thiếu node " + p + i);
                for (int i = 0; i < 5; i++) foreach (string p in new[] { "I_Turn", "I_Lumen" }) if (!names.Contains(p + i)) issues.Add("World.fbx thiếu node " + p + i);
                for (int i = 0; i < 6; i++) if (!names.Contains("I_Gear" + i)) issues.Add("World.fbx thiếu node I_Gear" + i);
                for (int i = 0; i < 8; i++) if (!names.Contains("I_Ring" + i)) issues.Add("World.fbx thiếu node I_Ring" + i);
                int missingMat = 0;
                foreach (var r in world.GetComponentsInChildren<Renderer>(true))
                    foreach (var m in r.sharedMaterials)
                        if (m == null || m.name.StartsWith("Default") || m.shader == null || m.shader.name == "Standard") missingMat++;
                if (missingMat > 0) issues.Add(missingMat + " ô vật liệu của World.fbx chưa trỏ tới Assets/Materials/M_*.mat (kiểm tra Materials remap trong Inspector của World.fbx).");
                info.Add("World.fbx: " + names.Count + " node.");
            }
            if (AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Resources/Art/WorldManifest.json") == null) issues.Add("Thiếu Resources/Art/WorldManifest.json");
            foreach (string fx in RequiredFx)
                if (AssetDatabase.LoadAssetAtPath<Material>("Assets/Resources/FX/" + fx + ".mat") == null) issues.Add("Thiếu vật liệu Resources/FX/" + fx + ".mat");
            if (AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Resources/FX/T_Glyphs_A.png") == null) issues.Add("Thiếu atlas chữ Aster Resources/FX/T_Glyphs_A.png");
            if (AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Resources/UI/Map/MapSurface.png") == null) issues.Add("Thiếu bản đồ Resources/UI/Map/MapSurface.png");
            int clips = AssetDatabase.FindAssets("t:AudioClip", new[] { "Assets/Resources/Audio" }).Length;
            info.Add("Âm thanh: " + clips + " clip.");
            if (clips < 100) issues.Add("Thiếu clip âm thanh (" + clips + " < 100).");
            bool inBuild = false;
            foreach (var s in EditorBuildSettings.scenes) if (s.path == MainScene && s.enabled) inBuild = true;
            if (!inBuild) issues.Add("Main.unity chưa nằm trong Build Settings.");
            if (PlayerSettings.colorSpace != ColorSpace.Linear) issues.Add("Color space không phải Linear (shader và vật liệu được chỉnh cho Linear).");
            var apis = PlayerSettings.GetGraphicsAPIs(BuildTarget.Android);
            info.Add("Android graphics API: " + string.Join(", ", apis));
            XRGeneralSettingsPerBuildTarget perTarget;
            if (!EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out perTarget) || perTarget.SettingsForBuildTarget(BuildTargetGroup.Android) == null)
                issues.Add("Chưa cấu hình XR Plug-in Management cho Android (ARCore).");
            else
            {
                var mgr = perTarget.SettingsForBuildTarget(BuildTargetGroup.Android).Manager;
                bool arcore = false;
                if (mgr != null) foreach (var l in mgr.activeLoaders) if (l != null && l.GetType().Name.Contains("ARCore")) arcore = true;
                if (!arcore) issues.Add("ARCore loader chưa bật cho Android.");
            }
            var scene = EditorSceneManager.GetActiveScene();
            if (scene.path == MainScene)
            {
                int listeners = Object.FindObjectsByType<AudioListener>(FindObjectsInactive.Include, FindObjectsSortMode.None).Length;
                if (listeners > 0) issues.Add("Scene có sẵn " + listeners + " AudioListener — trò chơi tự tạo đúng một listener khi chạy, hãy xóa các listener trong scene.");
                if (Object.FindFirstObjectByType<Expedition>() == null) issues.Add("Main.unity không có component Expedition.");
            }
            string report = "ASTER kiểm tra dự án\n" + string.Join("\n", info) + "\n" + (issues.Count == 0 ? "Không phát hiện vấn đề." : issues.Count + " vấn đề:\n- " + string.Join("\n- ", issues));
            if (issues.Count == 0) Debug.Log(report); else Debug.LogWarning(report);
            EditorUtility.DisplayDialog("Ruins of Aster", issues.Count == 0 ? "Không phát hiện vấn đề.\n\n" + string.Join("\n", info) : issues.Count + " vấn đề — xem Console để biết chi tiết.", "OK");
        }

        [MenuItem("Aster/Sửa cấu hình còn thiếu (hỏi trước khi đổi)")]
        public static void FixMissing()
        {
            var changes = new List<string>();
            bool inBuild = false;
            foreach (var s in EditorBuildSettings.scenes) if (s.path == MainScene && s.enabled) inBuild = true;
            if (!inBuild) changes.Add("Thêm Main.unity vào Build Settings");
            XRGeneralSettingsPerBuildTarget perTarget;
            bool xrOk = EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out perTarget) && perTarget.SettingsForBuildTarget(BuildTargetGroup.Android) != null;
            if (!xrOk) changes.Add("Bật ARCore trong XR Plug-in Management (Android)");
            if (changes.Count == 0)
            {
                EditorUtility.DisplayDialog("Ruins of Aster", "Cấu hình đã đầy đủ — không cần thay đổi.", "OK");
                return;
            }
            if (!EditorUtility.DisplayDialog("Ruins of Aster", "Sẽ thực hiện:\n- " + string.Join("\n- ", changes), "Áp dụng", "Hủy")) return;
            if (!inBuild)
            {
                var list = new List<EditorBuildSettingsScene>(EditorBuildSettings.scenes);
                list.Insert(0, new EditorBuildSettingsScene(MainScene, true));
                EditorBuildSettings.scenes = list.ToArray();
            }
            if (!xrOk) SetupArCore();
            AssetDatabase.SaveAssets();
            Debug.Log("ASTER: đã áp dụng " + changes.Count + " thay đổi: " + string.Join("; ", changes));
        }

        static void SetupArCore()
        {
            XRGeneralSettingsPerBuildTarget perTarget;
            if (!EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out perTarget))
            {
                Directory.CreateDirectory("Assets/XR");
                perTarget = ScriptableObject.CreateInstance<XRGeneralSettingsPerBuildTarget>();
                AssetDatabase.CreateAsset(perTarget, "Assets/XR/XRGeneralSettings.asset");
                EditorBuildSettings.AddConfigObject(XRGeneralSettings.k_SettingsKey, perTarget, true);
            }
            var settings = perTarget.SettingsForBuildTarget(BuildTargetGroup.Android);
            if (settings == null)
            {
                settings = ScriptableObject.CreateInstance<XRGeneralSettings>();
                settings.name = "Android Settings";
                AssetDatabase.AddObjectToAsset(settings, perTarget);
                perTarget.SetSettingsForBuildTarget(BuildTargetGroup.Android, settings);
            }
            if (settings.Manager == null)
            {
                var manager = ScriptableObject.CreateInstance<XRManagerSettings>();
                manager.name = "Android Providers";
                AssetDatabase.AddObjectToAsset(manager, perTarget);
                settings.Manager = manager;
            }
            settings.InitManagerOnStart = true;
            XRPackageMetadataStore.AssignLoader(settings.Manager, "UnityEngine.XR.ARCore.ARCoreLoader", BuildTargetGroup.Android);
            EditorUtility.SetDirty(settings);
            EditorUtility.SetDirty(perTarget);
        }

        [MenuItem("Aster/Build Android APK")]
        public static void BuildAndroid()
        {
            if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.Android &&
                !EditorUtility.DisplayDialog("Ruins of Aster", "Build target hiện tại không phải Android. Unity sẽ chuyển sang Android (có thể mất vài phút). Tiếp tục?", "Tiếp tục", "Hủy"))
                return;
            Directory.CreateDirectory("Builds");
            var opts = new BuildPlayerOptions
            {
                scenes = new[] { MainScene },
                locationPathName = "Builds/RuinsOfAster.apk",
                target = BuildTarget.Android,
                options = BuildOptions.None
            };
            var report = BuildPipeline.BuildPlayer(opts);
            var sum = report.summary;
            string msg = sum.result == BuildResult.Succeeded
                ? "Build thành công: Builds/RuinsOfAster.apk (" + (sum.totalSize / (1024 * 1024)) + " MB, " + sum.totalTime.TotalSeconds.ToString("0") + " s)"
                : "Build thất bại: " + sum.totalErrors + " lỗi — xem Console.";
            Debug.Log("ASTER: " + msg);
            EditorUtility.DisplayDialog("Ruins of Aster", msg, "OK");
        }

        /// <summary>Everything to hand in, in one go, into the NopBai folder beside Assets: the Windows build, the Assets
        /// as a .unitypackage, then the Android APK (built last: it switches the build target). Asks nothing on the way;
        /// writes NopBai/ketqua_dong_goi.txt and shows one dialog at the end.</summary>
        [MenuItem("Aster/Đóng gói nộp bài (Windows + APK + unitypackage)")]
        public static void PackForSubmission()
        {
            const string Dir = "NopBai";
            Directory.CreateDirectory(Dir);
            var log = new System.Text.StringBuilder();
            log.AppendLine("Ruins of Aster · đóng gói nộp bài · " + System.DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
            System.Func<BuildTarget, string, string> build = (target, path) =>
            {
                var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { MainScene }, locationPathName = path, target = target, options = BuildOptions.None });
                var sm = r.summary;
                return sm.result == BuildResult.Succeeded
                    ? "ĐẠT · " + path + " · " + (sm.totalSize / (1024 * 1024)) + " MB · " + sm.totalTime.TotalSeconds.ToString("0") + " s"
                    : "LỖI · " + path + " · " + sm.totalErrors + " lỗi (xem Console)";
            };
            if (Directory.Exists(Dir + "/Windows")) Directory.Delete(Dir + "/Windows", true);
            log.AppendLine("Windows 64-bit: " + build(BuildTarget.StandaloneWindows64, Dir + "/Windows/RuinsOfAster.exe"));
            File.WriteAllText(Dir + "/ketqua_dong_goi.txt", log.ToString());
            string pkg = Dir + "/RuinsOfAster_Source.unitypackage";
            AssetDatabase.ExportPackage("Assets", pkg, ExportPackageOptions.Recurse);
            log.AppendLine("unitypackage: " + (File.Exists(pkg) ? "ĐẠT · " + pkg + " · " + (new FileInfo(pkg).Length / (1024 * 1024)) + " MB" : "LỖI · không tạo được " + pkg));
            File.WriteAllText(Dir + "/ketqua_dong_goi.txt", log.ToString());
            log.AppendLine("Android APK: " + build(BuildTarget.Android, Dir + "/RuinsOfAster.apk"));
            if (File.Exists(Dir + "/RuinsOfAster.apk")) { Directory.CreateDirectory("Builds"); File.Copy(Dir + "/RuinsOfAster.apk", "Builds/RuinsOfAster.apk", true); }
            log.AppendLine("XONG.");
            File.WriteAllText(Dir + "/ketqua_dong_goi.txt", log.ToString());
            Debug.Log("ASTER: " + log);
            EditorUtility.DisplayDialog("Ruins of Aster", log.ToString(), "OK");
        }

        /// <summary>Zips what PackForSubmission built: NopBai/Windows → RuinsOfAster_Windows.zip, and the project's source
        /// (Assets, Packages, ProjectSettings, SourceArt, Docs, the three .md files; no Library) → RuinsOfAster_Project.zip.</summary>
        [MenuItem("Aster/Nén các file nộp bài (zip)")]
        public static void ZipSubmission()
        {
            const string Dir = "NopBai";
            Directory.CreateDirectory(Dir);
            foreach (var junk in new[] { Dir + "/RuinsOfAster_Project.zip.progress", Dir + "/zip_log.txt" })
                if (File.Exists(junk)) File.Delete(junk);
            var log = new System.Text.StringBuilder();
            try
            {
                EditorUtility.DisplayProgressBar("Ruins of Aster", "Nén bản Windows…", 0.1f);
                string win = Dir + "/RuinsOfAster_Windows.zip";
                if (File.Exists(win)) File.Delete(win);
                if (Directory.Exists(Dir + "/Windows"))
                {
                    using (var wz = System.IO.Compression.ZipFile.Open(win, System.IO.Compression.ZipArchiveMode.Create))
                        foreach (string f in Directory.GetFiles(Dir + "/Windows", "*", SearchOption.AllDirectories))
                        {
                            string rel = f.Substring(Dir.Length + 1).Replace('\\', '/');
                            if (rel.Contains("_DoNotShip")) continue;      // Burst debug symbols: not part of the game
                            System.IO.Compression.ZipFileExtensions.CreateEntryFromFile(wz, f, "RuinsOfAster_" + rel, System.IO.Compression.CompressionLevel.Optimal);
                        }
                    log.AppendLine("ĐẠT · " + win + " · " + (new FileInfo(win).Length / (1024 * 1024)) + " MB");
                }
                else log.AppendLine("Chưa có NopBai/Windows — chạy Aster › Đóng gói nộp bài trước.");
                string proj = Dir + "/RuinsOfAster_Project.zip";
                if (File.Exists(proj)) File.Delete(proj);
                using (var zip = System.IO.Compression.ZipFile.Open(proj, System.IO.Compression.ZipArchiveMode.Create))
                {
                    var items = new List<string>();
                    foreach (string d in new[] { "Assets", "Packages", "ProjectSettings", "SourceArt", "Docs" })
                        if (Directory.Exists(d))
                            foreach (string f in Directory.GetFiles(d, "*", SearchOption.AllDirectories))
                                if (!f.Replace('\\', '/').Contains("/__pycache__/")) items.Add(f);
                    foreach (string f in new[] { "README.md", "CHANGELOG.md", "CREDITS.md" }) if (File.Exists(f)) items.Add(f);
                    for (int i = 0; i < items.Count; i++)
                    {
                        if (i % 50 == 0) EditorUtility.DisplayProgressBar("Ruins of Aster", "Nén project… " + i + "/" + items.Count, 0.2f + 0.8f * i / items.Count);
                        string f = items[i], low = f.ToLowerInvariant();
                        bool packed = low.EndsWith(".fbx") || low.EndsWith(".png") || low.EndsWith(".jpg") || low.EndsWith(".ogg") || low.EndsWith(".onnx");
                        System.IO.Compression.ZipFileExtensions.CreateEntryFromFile(zip, f, "RuinsOfAster/" + f.Replace('\\', '/'),
                            packed ? System.IO.Compression.CompressionLevel.NoCompression : System.IO.Compression.CompressionLevel.Optimal);
                    }
                    log.AppendLine("ĐẠT · " + proj + " · " + items.Count + " file");
                }
                log.AppendLine("  (" + (new FileInfo(proj).Length / (1024 * 1024)) + " MB)");
            }
            catch (System.Exception e) { log.AppendLine("LỖI: " + e.Message); }
            finally { EditorUtility.ClearProgressBar(); }
            File.AppendAllText(Dir + "/ketqua_dong_goi.txt", "\nNén zip:\n" + log);
            Debug.Log("ASTER: " + log);
            EditorUtility.DisplayDialog("Ruins of Aster", log.ToString(), "OK");
        }

        [MenuItem("Aster/Mở thư mục lưu tiến trình")]
        public static void OpenSaveFolder()
        {
            EditorUtility.RevealInFinder(Application.persistentDataPath);
        }

        [MenuItem("Aster/Xóa tiến trình đã lưu")]
        public static void DeleteSave()
        {
            if (EditorUtility.DisplayDialog("Ruins of Aster", "Xóa tiến trình đã lưu trên máy này?", "Xóa", "Hủy"))
            {
                SaveSystem.Delete();
                Debug.Log("ASTER: đã xóa tiến trình đã lưu.");
            }
        }
    }
}
