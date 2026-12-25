// Ruins of Aster — review helpers for the Editor (menu Aster › Kiểm thử). Only work in Play mode, inside a running
// expedition. They jump the explorer to the places that were reported (positions in Blender coordinates, as layout.py)
// and can put the world in a review state (the water network running, the night). The state you had before the first
// change is kept and can be restored from the same menu.
using Aster.Core;
using UnityEditor;
using UnityEngine;

namespace Aster.EditorTools
{
    static class AsterReview
    {
        const string BackupKey = "Aster.ReviewBackup";

        static Expedition Game()
        {
            if (!Application.isPlaying) { EditorUtility.DisplayDialog("Aster", "Hãy bấm Play và vào một chuyến khảo sát trước.", "OK"); return null; }
            var g = Object.FindFirstObjectByType<Expedition>();
            if (g == null || g.State == null || g.Player == null || g.Rig == null)
            {
                EditorUtility.DisplayDialog("Aster", "Chưa vào chuyến khảo sát (đang ở màn hình chính?).", "OK");
                return null;
            }
            return g;
        }

        static void Keep(Expedition g)
        {
            if (!EditorPrefs.HasKey(BackupKey)) EditorPrefs.SetString(BackupKey, JsonUtility.ToJson(g.State));
        }

        // ------------------------------------------------------------------ states
        [MenuItem("Aster/Kiểm thử/Trạng thái · nước chương I đã thông", false, 10)]
        static void WaterRunning()
        {
            var g = Game();
            if (g == null) return;
            Keep(g);
            var s = g.State;
            s.gateOpen = true; s.shutterOpen = true; s.lightSolved = true;
            s.handle = true; s.handleInstalled = true; s.valveNotch = Puzzle.ValveTarget;
            s.turns = Puzzle.TurntableSolutionDefault();
            s.weirs = new[] { 3, 1 };
            s.waterReachedWheel = true; s.basinFilled = true;
            g.DebugResync();
        }

        [MenuItem("Aster/Kiểm thử/Trạng thái · nước chưa thông (kênh tràn)", false, 11)]
        static void WaterOpen()
        {
            var g = Game();
            if (g == null) return;
            Keep(g);
            var s = g.State;
            s.gateOpen = true; s.shutterOpen = true; s.lightSolved = true;
            s.handle = true; s.handleInstalled = true; s.valveNotch = Puzzle.ValveTarget;
            s.turns = (int[])Puzzle.TurnInitial.Clone();
            s.weirs = new[] { 2, 2 };
            s.waterReachedWheel = false; s.basinFilled = false;
            g.DebugResync();
        }

        [MenuItem("Aster/Kiểm thử/Trạng thái · đêm chương II (hồ đầy, nước xả)", false, 12)]
        static void Night()
        {
            var g = Game();
            if (g == null) return;
            WaterRunning();
            var s = g.State;
            s.machineRunning = true; s.dioramaRead = true; s.finalStep = Puzzle.MainValves; s.poolFilled = true;
            s.chapter = 2; s.flashlight = true;
            g.DebugResync();
        }

        [MenuItem("Aster/Kiểm thử/Trạng thái · đêm chương II, cửa ngách đã mở (rừng cổ thụ)", false, 13)]
        static void PosternOpen()
        {
            var g = Game();
            if (g == null) return;
            Night();
            g.State.lumenDone = true;
            g.DebugResync();
        }

        [MenuItem("Aster/Kiểm thử/Khôi phục trạng thái trước kiểm thử", false, 30)]
        static void Restore()
        {
            var g = Game();
            if (g == null) return;
            if (!EditorPrefs.HasKey(BackupKey)) { EditorUtility.DisplayDialog("Aster", "Chưa có trạng thái nào được lưu.", "OK"); return; }
            JsonUtility.FromJsonOverwrite(EditorPrefs.GetString(BackupKey), g.State);
            EditorPrefs.DeleteKey(BackupKey);
            g.DebugResync();
        }

        [MenuItem("Aster/Kiểm thử/Vào tiếp hành trình đã lưu (bỏ qua màn hình chính)", false, 1)]
        static void ContinueSaved()
        {
            if (!Application.isPlaying) { EditorUtility.DisplayDialog("Aster", "Hãy bấm Play trước.", "OK"); return; }
            var g = Object.FindFirstObjectByType<Expedition>();
            if (g == null) return;
            if (g.Playing) return;
            g.ContinueGame();
        }

        // ------------------------------------------------------------------ walk tests (the real explorer capsule)
        // The explorer's CharacterController is moved step by step along a path, the way a player holding "forward"
        // would. It reports where it gets stuck and what it is pressed against.
        internal const float StairCx = -47.5f, StairCy = 25.0f, StairR = 3.5f, StairSpan = 1.361f * 360f;
        internal static float StairZ(float tu) { return 0.52f + Mathf.Clamp(tu, 0f, StairSpan) / StairSpan * (12.59f - 0.52f); }

        static string Blockers(Expedition g, Vector3 feet, Vector3 dir)
        {
            var cc = g.Player.Body;
            Vector3 c = feet + dir * 0.12f;
            var hits = Physics.OverlapCapsule(c + Vector3.up * (cc.radius + 0.4f), c + Vector3.up * (cc.height - cc.radius), cc.radius + 0.02f, ~(1 << 2), QueryTriggerInteraction.Ignore);
            var names = new System.Collections.Generic.List<string>();
            foreach (var h in hits) if (!names.Contains(h.name)) names.Add(h.name);
            return names.Count == 0 ? "(không có khối nào chặn — có thể là bậc quá cao/đáy hụt)" : string.Join(", ", names);
        }

        internal static string WalkStair(Expedition g, bool up)
        {
            var rig = g.Rig; var body = g.Player.Body;
            Vector3 o = rig.FromBlender(0, 0, 0);
            Vector3 ux = (rig.FromBlender(1, 0, 0) - o).normalized, uy = (rig.FromBlender(0, 1, 0) - o).normalized;
            Vector3 C = rig.FromBlender(StairCx, StairCy, 0);
            float tu = up ? 4f : StairSpan + 22f;
            float a0 = tu * Mathf.Deg2Rad;
            float z0 = up ? StairZ(tu) : 12.59f;
            Vector3 start = rig.FromBlender(StairCx + StairR * Mathf.Cos(a0), StairCy + StairR * Mathf.Sin(a0), z0 + 0.6f);
            RaycastHit hit;
            if (Physics.Raycast(start + Vector3.up * 0.5f, Vector3.down, out hit, 3f, ~(1 << 2), QueryTriggerInteraction.Ignore)) start = hit.point;
            g.Player.Teleport(start, start + Vector3.up * 1.6f + (up ? 1f : -1f) * Vector3.Cross(Vector3.up, (start - C)).normalized);
            Physics.SyncTransforms();
            float sgn = up ? 1f : -1f;
            float best = tu, lastAng = Mathf.Atan2(Vector3.Dot(start - C, uy), Vector3.Dot(start - C, ux));
            int still = 0;
            for (int i = 0; i < 9000; i++)
            {
                Vector3 p = g.Player.transform.position - C;
                float px = Vector3.Dot(p, ux), py = Vector3.Dot(p, uy);
                float ang = Mathf.Atan2(py, px);
                float d = Mathf.DeltaAngle(lastAng * Mathf.Rad2Deg, ang * Mathf.Rad2Deg);
                tu += d; lastAng = ang;
                if (up ? tu >= StairSpan + 12f : tu <= 2f) return "tới " + (up ? "sàn ngọn cây" : "chân cầu thang") + " — không vướng gì (" + i + " bước)";
                float r = Mathf.Sqrt(px * px + py * py);
                // fell off: well below the step under the current angle
                float expectY = rig.FromBlender(0, 0, StairZ(tu)).y;
                if (tu > 2f && tu < StairSpan && g.Player.transform.position.y < expectY - 1.2f) return "rơi khỏi cầu thang ở góc " + tu.ToString("0") + "° (cao " + StairZ(tu).ToString("0.0") + " m)";
                Vector3 tan = (-Mathf.Sin(ang) * ux + Mathf.Cos(ang) * uy) * sgn;
                Vector3 rad = (Mathf.Cos(ang) * ux + Mathf.Sin(ang) * uy);
                Vector3 dir = (tan + rad * (StairR - r) * 1.5f).normalized;
                body.Move(dir * 0.05f + Vector3.down * 0.06f);
                if ((tu - best) * sgn > 0.4f) { best = tu; still = 0; }
                else if (++still > 60)
                    return "KẸT ở góc " + tu.ToString("0") + "° (cao " + StairZ(tu).ToString("0.0") + " m, đang " + (up ? "đi lên" : "đi xuống") + "). Chặn bởi: " + Blockers(g, g.Player.transform.position, dir);
            }
            return "hết số bước thử (góc " + tu.ToString("0") + "°)";
        }

        internal static string WalkLine(Expedition g, Vector2 a, Vector2 b, float z)
        {
            var rig = g.Rig; var body = g.Player.Body;
            Vector3 A = rig.FromBlender(a.x, a.y, z), B = rig.FromBlender(b.x, b.y, z);
            RaycastHit hit;
            if (Physics.Raycast(A + Vector3.up * 2f, Vector3.down, out hit, 5f, ~(1 << 2), QueryTriggerInteraction.Ignore)) A = hit.point;
            g.Player.Teleport(A, B + Vector3.up * 1.6f);
            Physics.SyncTransforms();
            Vector3 flatB = new Vector3(B.x, 0, B.z);
            float best = float.MaxValue; int still = 0;
            for (int i = 0; i < 4000; i++)
            {
                Vector3 p = g.Player.transform.position;
                Vector3 to = flatB - new Vector3(p.x, 0, p.z);
                if (to.magnitude < 0.15f) return "đi qua được (" + i + " bước)";
                body.Move(to.normalized * 0.05f + Vector3.down * 0.06f);
                if (to.magnitude < best - 0.02f) { best = to.magnitude; still = 0; }
                else if (++still > 60) return "KẸT cách đích " + to.magnitude.ToString("0.00") + " m. Chặn bởi: " + Blockers(g, p, to.normalized);
            }
            return "hết số bước thử";
        }

        [MenuItem("Aster/Kiểm thử/Đo · đi bộ lên rồi xuống cầu thang cây cổ thụ", false, 80)]
        static void WalkStairs()
        {
            var g = Game();
            if (g == null) return;
            string upR = WalkStair(g, true);
            string downR = WalkStair(g, false);
            string msg = "Cầu thang cây cổ thụ (khối nhân vật thật, cao 1,75 m, bán kính 0,3 m)\n• Đi lên: " + upR + "\n• Đi xuống: " + downR;
            Debug.Log("[Aster kiểm thử] " + msg.Replace("\n", " | "));
            EditorUtility.DisplayDialog("Aster · đo cầu thang", msg, "OK");
        }

        [MenuItem("Aster/Kiểm thử/Đo · đi qua cửa ngách tường tây (cả hai chiều)", false, 81)]
        static void WalkPostern()
        {
            var g = Game();
            if (g == null) return;
            string inR = WalkLine(g, new Vector2(-16.8f, 16.0f), new Vector2(-23.2f, 16.0f), 0.45f);
            string outR = WalkLine(g, new Vector2(-23.2f, 16.0f), new Vector2(-16.8f, 16.0f), 0.45f);
            string msg = "Cửa ngách tường tây" + (g.State.lumenDone ? "" : " (CỬA ĐANG ĐÓNG — chưa giải đá nhớ)") + "\n• Vườn → rừng: " + inR + "\n• Rừng → vườn: " + outR;
            Debug.Log("[Aster kiểm thử] " + msg.Replace("\n", " | "));
            EditorUtility.DisplayDialog("Aster · đo cửa ngách", msg, "OK");
        }

        // ------------------------------------------------------------------ places
        static void Go(float x, float y, float z, float lx, float ly, float lz)
        {
            var g = Game();
            if (g == null) return;
            Vector3 feet = g.Rig.FromBlender(x, y, z);
            // stand on whatever is below (z is only a hint)
            RaycastHit hit;
            if (Physics.Raycast(feet + Vector3.up * 2.5f, Vector3.down, out hit, 6f, ~(1 << 2), QueryTriggerInteraction.Ignore)) feet = hit.point;
            g.Player.Teleport(feet, g.Rig.FromBlender(lx, ly, lz));
        }

        [MenuItem("Aster/Kiểm thử/Tới · bể điều tiết (nước vào)", false, 50)] static void P1() { Go(11.6f, 23.3f, 0.45f, 9.7f, 21.6f, 0.75f); }
        [MenuItem("Aster/Kiểm thử/Tới · bàn xoay kênh 1 (khớp nối)", false, 51)] static void P2() { Go(24.0f, 15.3f, 2.5f, 24.0f, 13.3f, 3.4f); }
        [MenuItem("Aster/Kiểm thử/Tới · ngã ba chia dòng", false, 52)] static void P2b() { Go(27.2f, 14.6f, 2.5f, 26.0f, 13.3f, 3.5f); }
        [MenuItem("Aster/Kiểm thử/Tới · guồng nước", false, 53)] static void P3() { Go(21.2f, 10.6f, 2.5f, 18.4f, 12.3f, 2.6f); }
        [MenuItem("Aster/Kiểm thử/Tới · thác nước (lối sau bể nguồn)", false, 54)] static void P4() { Go(31.6f, 23.3f, 3.95f, 30.2f, 21.3f, 4.5f); }
        [MenuItem("Aster/Kiểm thử/Tới · bể lắng và ống tràn", false, 55)] static void P5() { Go(24.6f, 9.4f, 2.5f, 22.6f, 7.0f, 3.0f); }
        [MenuItem("Aster/Kiểm thử/Tới · vòi nước vào thùng đối trọng", false, 56)] static void P6() { Go(14.2f, 6.9f, 0.45f, 15.45f, 8.3f, 2.2f); }
        [MenuItem("Aster/Kiểm thử/Tới · rạch nước vào hồ", false, 57)] static void P7() { Go(6.4f, -3.3f, 0.45f, 4.6f, -5.0f, 0.3f); }
        [MenuItem("Aster/Kiểm thử/Tới · bảng bánh răng", false, 58)] static void P8() { Go(14.3f, 12.6f, 0.45f, 16.0f, 12.5f, 2.3f); }
        [MenuItem("Aster/Kiểm thử/Tới · đồng hồ bánh răng", false, 59)] static void P9() { Go(14.7f, 17.6f, 0.45f, 16.38f, 17.6f, 2.4f); }
        [MenuItem("Aster/Kiểm thử/Tới · sa bàn điện thờ", false, 60)] static void P10() { Go(0.0f, 16.6f, 1.65f, 0.0f, 19.4f, 2.4f); }
        [MenuItem("Aster/Kiểm thử/Tới · cổng điện thờ", false, 61)] static void P11() { Go(1.2f, 8.4f, 1.0f, 0.0f, 12.0f, 2.6f); }
        [MenuItem("Aster/Kiểm thử/Tới · đền ánh sáng", false, 62)] static void P12() { Go(-11.0f, -6.0f, 0.45f, -14.0f, -1.0f, 3.0f); }
        [MenuItem("Aster/Kiểm thử/Tới · hành lang đông (lối sau)", false, 63)] static void P13() { Go(35.1f, 9.6f, 2.5f, 35.1f, 20.0f, 3.2f); }
        [MenuItem("Aster/Kiểm thử/Tới · mương xả cạnh xưởng", false, 64)] static void P14() { Go(10.4f, 12.0f, 0.45f, 9.0f, 15.0f, 0.4f); }
        [MenuItem("Aster/Kiểm thử/Tới · cửa ngách tường tây (phía vườn)", false, 70)] static void P15() { Go(-17.0f, 16.0f, 0.45f, -19.7f, 16.0f, 1.5f); }
        [MenuItem("Aster/Kiểm thử/Tới · cửa ngách tường tây (phía rừng)", false, 71)] static void P16() { Go(-22.6f, 16.3f, 0.45f, -19.7f, 16.0f, 1.5f); }
        [MenuItem("Aster/Kiểm thử/Tới · chân cầu thang cây cổ thụ", false, 72)] static void P17() { Go(-42.8f, 22.8f, 0.5f, -44.05f, 25.6f, 1.8f); }
        [MenuItem("Aster/Kiểm thử/Tới · cầu thang cây — vòng cuối (đi lên)", false, 73)] static void P18() { Go(-44.82f, 27.25f, 10.4f, -46.6f, 28.4f, 12.8f); }
        [MenuItem("Aster/Kiểm thử/Tới · sàn ngọn cây — đầu cầu thang (đi xuống)", false, 74)] static void P19() { Go(-50.9f, 25.9f, 12.6f, -48.7f, 28.3f, 11.6f); }
    }
}
