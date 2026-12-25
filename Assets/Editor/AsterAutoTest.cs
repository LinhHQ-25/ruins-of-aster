// Ruins of Aster — automatic review run (menu Aster › Kiểm thử › Chạy kiểm thử tự động). Enters Play mode, continues the
// saved journey, opens the west postern if it is still shut (the state is put back at the end), takes pictures from the
// explorer's own camera at the postern and along the giant-tree stair, walks the explorer's real CharacterController up
// and down the stair and through the postern, writes everything to Logs/AsterAutoTest/<bộ> and leaves Play mode.
// A second set photographs the water network, the mechanisms and the sand table.
using System.Collections.Generic;
using System.IO;
using System.Text;
using Aster.Core;
using UnityEditor;
using UnityEngine;

namespace Aster.EditorTools
{
    [InitializeOnLoad]
    static class AsterAutoTest
    {
        const string Flag = "Aster.AutoTest";

        static AsterAutoTest()
        {
            EditorApplication.playModeStateChanged += s =>
            {
                if (s == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Flag, false))
                {
                    SessionState.SetBool(Flag, false);
                    Begin();
                }
            };
        }

        [MenuItem("Aster/Kiểm thử/Chạy kiểm thử tự động · cửa ngách + cầu thang cây (kết quả trong thư mục Logs)", false, 0)]
        static void RunForest() { Run(1); }

        [MenuItem("Aster/Kiểm thử/Chạy kiểm thử tự động · nước, cơ cấu, sa bàn (kết quả trong thư mục Logs)", false, 1)]
        static void RunWater() { Run(2); }

        [MenuItem("Aster/Kiểm thử/Chạy kiểm thử tự động · AI chương I: vẽ hình khắc + đom đóm (kết quả trong thư mục Logs)", false, 2)]
        static void RunAi() { Run(3); }

        [MenuItem("Aster/Kiểm thử/Chụp ảnh minh họa cho báo cáo · ngày, đêm, giao diện, AR (kết quả trong thư mục Logs)", false, 3)]
        static void RunReport() { Run(4); }

        static void Run(int suite)
        {
            SessionState.SetInt(SuiteKey, suite);
            if (Application.isPlaying) { Begin(); return; }
            SessionState.SetBool(Flag, true);
            EditorApplication.EnterPlaymode();
        }

        const string SuiteKey = "Aster.AutoTest.Suite";

        struct Step { public float after; public System.Action act; }
        static Queue<Step> queue;
        static double next;
        static StringBuilder log;
        static string dir;
        static string backup;
        static Expedition game;

        static void Do(System.Action a, float after) { queue.Enqueue(new Step { act = a, after = after }); }

        static void Begin()
        {
            int suiteNo = SessionState.GetInt(SuiteKey, 1);
            dir = Path.GetFullPath(Path.Combine(Application.dataPath, "../Logs/AsterAutoTest", suiteNo == 4 ? "baocao" : suiteNo == 3 ? "ai_chuong1" : suiteNo == 2 ? "nuoc_coso" : "cuangach_cauthang"));
            Directory.CreateDirectory(dir);
            foreach (var f in Directory.GetFiles(dir)) File.Delete(f);
            log = new StringBuilder();
            log.AppendLine("Aster kiểm thử tự động · " + System.DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
            queue = new Queue<Step>();
            backup = null;
            navLogged = false;

            Do(() =>
            {
                game = Object.FindFirstObjectByType<Expedition>();
                if (game == null) { log.AppendLine("Không thấy Expedition."); return; }
                if (!game.Playing) game.ContinueGame();
            }, 6f);
            if (suiteNo == 2) { WaterSuite(); return; }
            if (suiteNo == 3) { AiSuite(); return; }
            if (suiteNo == 4) { ReportSuite(); return; }
            Do(() =>
            {
                var s = game.State;
                log.AppendLine("Trạng thái: chương " + s.chapter + ", cửa ngách mở (lumenDone) = " + s.lumenDone);
                if (!s.lumenDone)
                {
                    backup = JsonUtility.ToJson(s);
                    s.lumenDone = true;
                    game.DebugResync();
                    log.AppendLine("→ tạm mở cửa ngách để kiểm thử (sẽ trả lại trạng thái cũ ở cuối).");
                }
                game.Player.Flashlight.enabled = true;
            }, 2f);

            // postern
            View("cuangach_1_phia_vuon", -16.6f, 16.0f, 0.45f, -19.7f, 16.0f, 1.4f);
            View("cuangach_2_phia_rung", -23.2f, 16.7f, 0.45f, -19.7f, 16.0f, 1.4f);
            View("cuangach_3_ban_le_phia_rung", -21.7f, 17.3f, 0.45f, -20.0f, 15.3f, 1.2f);
            View("cuangach_4_ban_le_phia_vuon", -18.2f, 17.2f, 0.45f, -20.0f, 15.3f, 1.2f);
            View("cuangach_5_canh_cua_tu_tren", -21.0f, 18.2f, 0.45f, -20.4f, 15.6f, 0.4f);

            // stair: bottom, the way up, the top, then the way down
            View("cauthang_00_chan", -42.8f, 22.8f, 0.5f, -44.05f, 25.6f, 1.8f);
            foreach (float tu in new[] { 300f, 380f, 440f }) StairView("cauthang_len_" + tu.ToString("000"), tu, tu + 28f, 1.65f);
            {
                float a = (AsterReview.StairSpan + 22f) * Mathf.Deg2Rad, b = (AsterReview.StairSpan - 25f) * Mathf.Deg2Rad;
                View("cauthang_50_dau_tren_san", AsterReview.StairCx + AsterReview.StairR * Mathf.Cos(a), AsterReview.StairCy + AsterReview.StairR * Mathf.Sin(a), 12.6f,
                     AsterReview.StairCx + AsterReview.StairR * Mathf.Cos(b), AsterReview.StairCy + AsterReview.StairR * Mathf.Sin(b), AsterReview.StairZ(AsterReview.StairSpan - 25f) + 1.0f);
            }
            foreach (float tu in new[] { 480f, 450f, 410f, 360f, 300f, 240f, 180f, 120f, 60f }) StairView("cauthang_xuong_" + tu.ToString("000"), tu, tu - 28f, 1.1f);

            // walks with the real capsule
            Do(() =>
            {
                log.AppendLine();
                log.AppendLine("ĐI BỘ BẰNG KHỐI NHÂN VẬT THẬT (CharacterController cao 1,75 m, bán kính 0,3 m, bậc tối đa 0,38 m):");
                log.AppendLine("• Cầu thang cây — đi lên: " + AsterReview.WalkStair(game, true));
                log.AppendLine("• Cầu thang cây — đi xuống: " + AsterReview.WalkStair(game, false));
                log.AppendLine("• Cửa ngách — vườn → rừng: " + AsterReview.WalkLine(game, new Vector2(-16.8f, 16.0f), new Vector2(-23.2f, 16.0f), 0.45f));
                log.AppendLine("• Cửa ngách — rừng → vườn: " + AsterReview.WalkLine(game, new Vector2(-23.2f, 16.0f), new Vector2(-16.8f, 16.0f), 0.45f));
            }, 0.5f);

            Do(() =>
            {
                if (backup != null)
                {
                    JsonUtility.FromJsonOverwrite(backup, game.State);
                    game.DebugResync();
                    log.AppendLine("Đã trả lại trạng thái ban đầu.");
                }
                game.Player.Flashlight.enabled = false;
            }, 1f);

            next = EditorApplication.timeSinceStartup + 4.0;
            EditorApplication.update -= Tick;
            EditorApplication.update += Tick;
        }

        static void WaterSuite()
        {
            Do(() =>
            {
                var s = game.State;
                log.AppendLine("Trạng thái: chương " + s.chapter + ", nước tới guồng = " + s.waterReachedWheel + ", bể lắng đầy = " + s.basinFilled + ", máy chạy = " + s.machineRunning + ", hồ đầy = " + s.poolFilled);
                game.Player.Flashlight.enabled = true;
            }, 1f);
            View("nuoc_01_be_dieu_tiet", 11.6f, 23.3f, 0.45f, 9.7f, 21.6f, 0.75f);
            View("nuoc_02_ban_xoay_1", 24.0f, 15.3f, 2.5f, 24.0f, 13.3f, 3.4f);
            View("nuoc_03_nga_ba", 27.2f, 14.6f, 2.5f, 26.0f, 13.3f, 3.5f);
            View("nuoc_04_guong", 21.2f, 10.6f, 2.5f, 18.4f, 12.3f, 2.6f);
            View("nuoc_05_thac", 31.6f, 23.3f, 3.95f, 30.2f, 21.3f, 4.5f);
            View("nuoc_06_be_lang_ong_tran", 24.6f, 9.4f, 2.5f, 22.6f, 7.0f, 3.0f);
            View("nuoc_07_voi_thung_doi_trong", 14.2f, 6.9f, 0.45f, 15.45f, 8.3f, 2.2f);
            View("nuoc_08_rach_vao_ho", 6.4f, -3.3f, 0.45f, 4.6f, -5.0f, 0.3f);
            View("nuoc_09_muong_xa_xuong", 10.4f, 12.0f, 0.45f, 9.0f, 15.0f, 0.4f);
            View("coso_10_bang_banh_rang", 14.3f, 12.6f, 0.45f, 16.0f, 12.5f, 2.3f);
            View("coso_11_dong_ho", 14.7f, 17.6f, 0.45f, 16.38f, 17.6f, 2.4f);
            View("coso_12_sa_ban", 0.0f, 16.6f, 1.65f, 0.0f, 19.4f, 2.4f);
            View("coso_13_cong_dien_tho", 1.2f, 8.4f, 1.0f, 0.0f, 12.0f, 2.6f);
            View("coso_14_hanh_lang_dong", 35.1f, 9.6f, 2.5f, 35.1f, 20.0f, 3.2f);
            Do(() => { game.Player.Flashlight.enabled = false; }, 0.5f);
            next = EditorApplication.timeSinceStartup + 4.0;
            EditorApplication.update -= Tick;
            EditorApplication.update += Tick;
        }

        // ================================================================== AI of chapter I
        static List<float[]> Sun()
        {
            var l = new List<float[]>();
            var c = new List<float>();
            for (int i = 0; i <= 40; i++) { float a = i / 40f * 6.2832f; c.Add(Mathf.Cos(a) * 0.3f); c.Add(Mathf.Sin(a) * 0.3f); }
            l.Add(c.ToArray());
            for (int k = 0; k < 8; k++) { float a = k * 0.7854f; l.Add(new[] { Mathf.Cos(a) * 0.4f, Mathf.Sin(a) * 0.4f, Mathf.Cos(a) * 0.62f, Mathf.Sin(a) * 0.62f }); }
            return l;
        }

        static List<float[]> Waves()
        {
            var l = new List<float[]>();
            for (int k = 0; k < 3; k++)
            {
                var c = new List<float>();
                for (int i = 0; i <= 60; i++) { float x = -0.5f + i / 60f; c.Add(x); c.Add(k * 0.25f + 0.07f * Mathf.Sin(x * 6.2832f * 2.5f)); }
                l.Add(c.ToArray());
            }
            return l;
        }

        static List<float[]> Mountain() { return new List<float[]> { new[] { -0.5f, 0f, -0.2f, 0.7f, 0.05f, 0.3f, 0.25f, 0.55f, 0.5f, 0f }, new[] { -0.6f, 0f, 0.6f, 0f } }; }

        static List<float[]> Leaf()
        {
            var r = new List<float>(); var lft = new List<float>();
            for (int i = 0; i <= 30; i++) { float t = i / 30f, w = 0.28f * Mathf.Sin(Mathf.PI * t); r.Add(w); r.Add(-0.5f + t); }
            for (int i = 30; i >= 0; i--) { float t = i / 30f, w = 0.28f * Mathf.Sin(Mathf.PI * t); r.Add(-w); r.Add(-0.5f + t); }
            var tilt = new List<float[]> { r.ToArray(), new[] { 0f, -0.6f, 0f, 0.35f } };
            foreach (var s in tilt)
                for (int i = 0; i + 1 < s.Length; i += 2) { float x = s[i], y = s[i + 1]; s[i] = x * 0.82f - y * 0.57f; s[i + 1] = x * 0.57f + y * 0.82f; }
            return tilt;
        }

        static Vector3 Ground(float bx, float by)
        {
            Vector3 p = game.Rig.FromBlender(bx, by, 8f);
            RaycastHit hit;
            if (Physics.Raycast(p + Vector3.up * 10f, Vector3.down, out hit, 40f, ~(1 << 2), QueryTriggerInteraction.Ignore)) return hit.point;
            return game.Rig.FromBlender(bx, by, 0.45f);
        }

        static Vector3 At(string id)
        {
            var t = game.Rig.Node(id);
            if (t == null) return Vector3.zero;
            var r = t.GetComponentInChildren<Renderer>();
            return r != null ? r.bounds.center : t.position;
        }

        static void AiSuite()
        {
            Do(() =>
            {
                log.AppendLine("Trạng thái: chương " + game.State.chapter);
                // ---- GlyphNet: Sentis (if installed) against the C# forward pass, on four drawings
                bool sentis = Aster.AI.NeuralBackend.GlyphNet != null;
                log.AppendLine();
                log.AppendLine("GLYPHNET (vẽ hình khắc): " + (sentis ? "chạy bằng Sentis (" + Aster.AI.NeuralBackend.GlyphNetName + ")" : "KHÔNG có Sentis — đang dùng bản C# dự phòng"));
                var ta = Resources.Load<TextAsset>("AI/GlyphNetWeights");
                var cpu = ta != null ? GlyphNet.Load(ta.bytes) : null;
                log.AppendLine("  trọng số C#: " + (cpu != null ? "đọc được (" + ta.bytes.Length + " byte)" : "KHÔNG tìm thấy Resources/AI/GlyphNetWeights.bytes"));
                var tests = new[] { new KeyValuePair<string, List<float[]>>("Nắng", Sun()), new KeyValuePair<string, List<float[]>>("Nước", Waves()),
                                    new KeyValuePair<string, List<float[]>>("Đá", Mountain()), new KeyValuePair<string, List<float[]>>("Lá", Leaf()) };
                foreach (var kv in tests)
                {
                    var r = GlyphReader.Read(kv.Value);
                    string got = r.symbol >= 0 ? Puzzle.SymbolNames[r.symbol] : "(không chắc / khác)";
                    float diff = 0f;
                    if (cpu != null) { var p = cpu.Forward(r.image); for (int i = 0; i < p.Length; i++) diff = Mathf.Max(diff, Mathf.Abs(p[i] - r.probs[i])); }
                    log.AppendLine("  vẽ " + kv.Key + " → đọc " + got + " (" + Mathf.RoundToInt(r.confidence * 100f) + "%) · " + r.backend + " · " + r.milliseconds.ToString("0.00") +
                                   " ms · lệch so với C#: " + diff.ToString("0.0e0") + (got == kv.Key ? "  ✔" : "  ✘"));
                }
                // ---- firefly: nav mesh
                log.AppendLine();
                log.AppendLine("ĐOM ĐÓM DẪN ĐƯỜNG:");
                game.Firefly.DebugBuildNav();
                t0 = EditorApplication.timeSinceStartup;
            }, 1f);
            for (int k = 0; k < 6; k++)
                Do(() =>
                {
                    if (navLogged) return;
                    if (!game.Firefly.DebugNavReady) { if (EditorApplication.timeSinceStartup - t0 > 30) { log.AppendLine("  lưới dẫn đường chưa xong sau 30 s"); navLogged = true; } return; }
                    navLogged = true;
                    log.AppendLine("  lưới dẫn đường (NavMesh) dựng xong sau " + (EditorApplication.timeSinceStartup - t0).ToString("0.0") + " s · " + game.Firefly.DebugNavTriangles() + " tam giác");
                    var trips = new[]
                    {
                        new { a = "trại", s = Ground(-4.5f, -28.5f), b = "vòng đá giữa (I_Dial1)", t = At("I_Dial1") },
                        new { a = "trại", s = Ground(-4.5f, -28.5f), b = "gương đền ánh sáng (I_Mirror0)", t = At("I_Mirror0") },
                        new { a = "sân", s = Ground(2.0f, -10.0f), b = "tay van khu thủy công (I_Handle)", t = At("I_Handle") },
                        new { a = "sân", s = Ground(2.0f, -10.0f), b = "ổ bánh răng xưởng (I_Socket0)", t = At("I_Socket0") },
                        new { a = "sân", s = Ground(2.0f, -10.0f), b = "van chính điện thờ (I_FinalValve1)", t = At("I_FinalValve1") },
                        new { a = "trại", s = Ground(-4.5f, -28.5f), b = "sa bàn (I_Diorama)", t = At("I_Diorama") },
                        // bản 9: the mesh covers the whole map — the forest, the cistern below ground
                        new { a = "sân", s = Ground(2.0f, -10.0f), b = "máy ghi âm dưới hầm (I_Recorder)", t = At("I_Recorder") },
                        new { a = "sân", s = Ground(2.0f, -10.0f), b = "đá chỉ đường trong rừng (I_Ins_forest_route)", t = At("I_Ins_forest_route") },
                        new { a = "trại", s = Ground(-4.5f, -28.5f), b = "cửa xả rừng (I_ForestSluice)", t = At("I_ForestSluice") },
                    };
                    foreach (var tr in trips)
                    {
                        float len; int corners;
                        string st = game.Firefly.DebugPath(tr.s, tr.t, out len, out corners);
                        log.AppendLine("  " + tr.a + " → " + tr.b + ": đường " + st + ", dài " + len.ToString("0.0") + " m, " + corners + " điểm gấp" +
                                       " (thẳng " + Vector3.Distance(tr.s, tr.t).ToString("0.0") + " m)");
                    }
                }, 5f);
            // ---- firefly: a flight from the court to the waterworks, the explorer following 3 m behind
            Do(() =>
            {
                Vector3 start = Ground(2.0f, -10.0f);
                game.Player.Teleport(start, At("I_Handle"));
                Physics.SyncTransforms();
                game.Firefly.DebugLead(At("I_Handle"));
                game.Player.Flashlight.enabled = true;
            }, 1.6f);
            Do(() => Capture("domdom_1_xuat_hien"), 0.2f);
            for (int k = 0; k < 14; k++)
            {
                int kk = k;
                Do(() =>
                {
                    Vector3 f = game.Firefly.DebugFireflyPos;
                    Vector3 me = game.Player.Feet;
                    Vector3 back = me - f; back.y = 0f;
                    Vector3 p = f + (back.sqrMagnitude > 0.01f ? back.normalized : Vector3.back) * 3f;
                    RaycastHit hit;
                    if (Physics.Raycast(p + Vector3.up * 2f, Vector3.down, out hit, 6f, ~(1 << 2), QueryTriggerInteraction.Ignore)) p = hit.point; else p.y = me.y;
                    game.Player.Teleport(p, f);
                    Physics.SyncTransforms();
                    log.AppendLine("  bay " + kk + ": đom đóm " + game.Firefly.DebugPhase + " tại " + game.Rig.BlenderPoint(f).ToString("F1") + " (tọa độ Blender)");
                }, 1.0f);
                if (k == 4 || k == 9 || k == 13) Do(() => Capture("domdom_" + (kk + 2) + "_dang_bay"), 0.2f);
            }
            Do(() => { game.Firefly.DebugStop(); game.Player.Flashlight.enabled = false; }, 0.5f);
            next = EditorApplication.timeSinceStartup + 4.0;
            EditorApplication.update -= Tick;
            EditorApplication.update += Tick;
        }

        // ================================================================== pictures for the report
        static void ReportSuite()
        {
            Do(() =>
            {
                log.AppendLine("Trạng thái: chương " + game.State.chapter);
                game.UI.CloseAll();
                game.Player.Flashlight.enabled = false;
                game.Atmos.GoTo(SkyPhase.Afternoon, 0f);
                game.Firefly.DebugBuildNav();
            }, 2f);
            // the ruins by day (coordinates in Blender metres: feet, then the point looked at)
            ViewHQ("01_trai_khao_sat", 1.6f, -36.5f, 0.0f, 0.4f, -18f, 2.4f);
            ViewHQ("02_san_den_ho", 0.0f, -17.5f, 0.45f, 0.0f, -8f, 2.4f);
            ViewHQ("03_ho_phan_chieu", -3.8f, -9.6f, 0.45f, 0.0f, -4f, -0.3f);
            ViewHQ("04_den_anh_sang", -10.6f, 3.6f, 0.45f, -17f, -6f, 1.6f);
            ViewHQ("05_cua_dien_tho", 0.0f, 5.6f, 0.45f, 0.0f, 14f, 2.6f);
            ViewHQ("06_vuon_tay", -9.6f, 21f, 0.45f, -15f, 13f, 1.4f);
            ViewHQ("07_rung_cau_thang", -41f, 25.8f, 0.6f, -47.5f, 25f, 5f);
            ViewHQ("08_ho_chua_thac", 25f, 15.6f, 4.1f, 30.2f, 22f, 4.6f);
            ViewHQ("09_ham_trai_cuoi", -4.2f, 13f, -4.5f, -1.5f, 18.5f, -3.9f);
            ViewHQ("10_phong_bia", 1.6f, 13f, -4.5f, 3.9f, 17.4f, -3.4f);
            ViewHQ("11_kenh_guong", 12.6f, 6.6f, 0.45f, 12.6f, 14f, 2.05f);
            // the firefly by day
            Do(() => { var h = At("I_Handle"); game.Player.Teleport(Ground(2.0f, -10.0f), h); Physics.SyncTransforms(); game.Firefly.DebugLead(h); }, 4f);
            Do(() => { var f = game.Firefly.DebugFireflyPos; var me = game.Player.Feet; game.Player.Teleport(me, f); Physics.SyncTransforms(); }, 0.4f);
            Do(() => CaptureHQ("12_dom_dom_ban_ngay"), 0.3f);
            Do(() => game.Firefly.DebugStop(), 0.5f);
            // night (chapter II)
            Do(() => { game.Atmos.GoTo(SkyPhase.Night, 0f); game.Player.Flashlight.enabled = true; }, 1.5f);
            ViewHQ("13_dem_vuon_tay", -9.6f, 21f, 0.45f, -15f, 13f, 1.4f);
            ViewHQ("14_dem_san_den", 0.0f, -17.5f, 0.45f, 0.0f, -8f, 2.4f);
            ViewHQ("15_dem_thac", 25f, 15.6f, 4.1f, 30.2f, 22f, 4.6f);
            Do(() => { game.Player.Flashlight.enabled = false; game.Atmos.GoTo(SkyPhase.Dawn, 0f); }, 1.5f);
            ViewHQ("16_binh_minh_san", 0.0f, -17.5f, 0.45f, 0.0f, -8f, 2.4f);
            Do(() => game.Atmos.GoTo(SkyPhase.Afternoon, 0f), 1.5f);
            // the interface, as the player sees it (screen capture of the Game view, with the UI)
            ViewHQ("17_hud_trai", 1.6f, -36.5f, 0.0f, 0.4f, -18f, 2.4f);
            Do(() => game.UI.SetHUDVisible(true), 0.8f);
            Do(() => ShotUI("17_hud_giao_dien"), 1.2f);
            for (int t = 0; t < 5; t++)
            {
                int tab = t;
                Do(() => game.UI.OpenJournal(tab), 1.6f);
                Do(() => ShotUI("18_nhat_ky_tab" + tab), 1.2f);
                Do(() => game.UI.CloseAll(), 0.8f);
            }
            Do(() => game.UI.DebugDrawPad(1, Waves()), 1.6f);
            Do(() => ShotUI("19_ve_hinh_khac_nuoc"), 1.2f);
            Do(() => game.UI.CloseAll(), 0.6f);
            Do(() => game.UI.DebugDrawPad(0, Leaf()), 1.6f);
            Do(() => ShotUI("19_ve_hinh_khac_la"), 1.2f);
            Do(() => game.UI.CloseAll(), 0.8f);
            // AR scenes on the virtual desk (the same scenes the phone places on a real table)
            foreach (int id in new[] { 7, 1, 2, 5, 6 })
            {
                int sid = id;
                Do(() => { game.UI.CloseAll(); game.Ar.Open(sid, 0); log.AppendLine("AR " + sid + (game.Ar.IsOpen ? " mở được" : " KHÔNG mở được (chưa tới bước này?)")); }, 4.5f);
                Do(() => { if (game.Ar.IsOpen) ShotUI("20_ar_ban_khao_co_" + sid); }, 1.2f);
                Do(() => game.Ar.Close(), 1.5f);
            }
            Do(() =>
            {
                game.UI.CloseAll();
                game.Atmos.Follow(game.State, true);
                game.Player.Flashlight.enabled = false;
            }, 1f);
            next = EditorApplication.timeSinceStartup + 4.0;
            EditorApplication.update -= Tick;
            EditorApplication.update += Tick;
        }

        static void ViewHQ(string name, float x, float y, float z, float lx, float ly, float lz)
        {
            Do(() =>
            {
                Vector3 feet = game.Rig.FromBlender(x, y, z);
                RaycastHit hit;
                if (Physics.Raycast(feet + Vector3.up * 1.2f, Vector3.down, out hit, 4f, ~(1 << 2), QueryTriggerInteraction.Ignore)) feet = hit.point;
                game.Player.Teleport(feet, game.Rig.FromBlender(lx, ly, lz));
                Physics.SyncTransforms();
            }, 2.2f);
            Do(() => CaptureHQ(name), 0.3f);
        }

        /// <summary>The explorer's camera alone (no interface), 1920×1080.</summary>
        static void CaptureHQ(string name)
        {
            var cam = game.Player.Cam;
            const int W = 1920, H = 1080;
            var rt = RenderTexture.GetTemporary(W, H, 24);
            var tex = new Texture2D(W, H, TextureFormat.RGB24, false);
            var prevT = cam.targetTexture;
            var prevA = RenderTexture.active;
            cam.targetTexture = rt; cam.Render();
            RenderTexture.active = rt; tex.ReadPixels(new Rect(0, 0, W, H), 0, 0); tex.Apply();
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            cam.targetTexture = prevT;
            RenderTexture.active = prevA;
            RenderTexture.ReleaseTemporary(rt);
            Object.DestroyImmediate(tex);
            log.AppendLine("ảnh " + name + " · chân tại " + game.Rig.BlenderPoint(game.Player.Feet).ToString("F1") + " (tọa độ Blender)");
        }

        /// <summary>The Game view as shown, interface included.</summary>
        static void ShotUI(string name)
        {
            ScreenCapture.CaptureScreenshot(Path.Combine(dir, name + ".png"), 1);
            log.AppendLine("ảnh giao diện " + name);
        }

        static double t0;
        static bool navLogged;

        static void StairView(string name, float tu, float lookTu, float lookUp)
        {
            float a = tu * Mathf.Deg2Rad, b = lookTu * Mathf.Deg2Rad;
            View(name, AsterReview.StairCx + AsterReview.StairR * Mathf.Cos(a), AsterReview.StairCy + AsterReview.StairR * Mathf.Sin(a), AsterReview.StairZ(tu),
                 AsterReview.StairCx + AsterReview.StairR * Mathf.Cos(b), AsterReview.StairCy + AsterReview.StairR * Mathf.Sin(b), AsterReview.StairZ(lookTu) + lookUp);
        }

        static void View(string name, float x, float y, float z, float lx, float ly, float lz)
        {
            Do(() =>
            {
                Vector3 feet = game.Rig.FromBlender(x, y, z);
                RaycastHit hit;
                if (Physics.Raycast(feet + Vector3.up * 1.2f, Vector3.down, out hit, 4f, ~(1 << 2), QueryTriggerInteraction.Ignore)) feet = hit.point;
                game.Player.Teleport(feet, game.Rig.FromBlender(lx, ly, lz));
                Physics.SyncTransforms();
            }, 1.4f);
            Do(() => Capture(name), 0.2f);
        }

        static void Capture(string name)
        {
            var cam = game.Player.Cam;
            const int W = 1280, H = 720;
            var rt = RenderTexture.GetTemporary(W, H, 24);
            var tex = new Texture2D(W, H, TextureFormat.RGB24, false);
            var prevT = cam.targetTexture;
            var prevA = RenderTexture.active;
            // as the player sees it
            cam.targetTexture = rt; cam.Render();
            RenderTexture.active = rt; tex.ReadPixels(new Rect(0, 0, W, H), 0, 0); tex.Apply();
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            // lit: flat bright ambient, no fog — only to read the geometry
            var mode = RenderSettings.ambientMode; var amb = RenderSettings.ambientLight; var fog = RenderSettings.fog;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.62f, 0.62f, 0.66f);
            RenderSettings.fog = false;
            cam.Render();
            RenderSettings.ambientMode = mode; RenderSettings.ambientLight = amb; RenderSettings.fog = fog;
            tex.ReadPixels(new Rect(0, 0, W, H), 0, 0); tex.Apply();
            File.WriteAllBytes(Path.Combine(dir, name + "_sang.png"), tex.EncodeToPNG());
            cam.targetTexture = prevT;
            RenderTexture.active = prevA;
            RenderTexture.ReleaseTemporary(rt);
            Object.DestroyImmediate(tex);
            Vector3 p = game.Player.transform.position;
            log.AppendLine("ảnh " + name + " · chân tại " + p.ToString("F2"));
        }

        static void Tick()
        {
            if (!Application.isPlaying) { EditorApplication.update -= Tick; Flush(); return; }
            if (EditorApplication.timeSinceStartup < next) return;
            if (queue.Count == 0)
            {
                EditorApplication.update -= Tick;
                log.AppendLine("XONG.");
                Flush();
                EditorApplication.ExitPlaymode();
                return;
            }
            var st = queue.Dequeue();
            try { st.act(); }
            catch (System.Exception e) { log.AppendLine("LỖI: " + e.Message + "\n" + e.StackTrace); }
            next = EditorApplication.timeSinceStartup + st.after;
            Flush();
        }

        static void Flush()
        {
            if (log == null || dir == null) return;
            File.WriteAllText(Path.Combine(dir, "ketqua.txt"), log.ToString(), new UTF8Encoding(false));
        }
    }
}
