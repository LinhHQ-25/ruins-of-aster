// Ruins of Aster — the six AR / desk scenes:
// 1 the stone disc under grazing light, 2 the sanctuary diorama with its x-ray and the hidden regulator, 3 the Aster night
// sky read with the star rule, 4 the six tablets of the stone door, 5 the dig (three soil layers, five fragments and their
// reassembly) and the restored Stele of the Promise read face by face, 6 the showcase of the artifacts found.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    // ====================================================================== AR-1 the disc
    public class DiscScene : ArScene
    {
        Transform disc, lantern;
        GlyphPlate back;
        Light light;
        bool flipped, flipping;
        float flipT, hold, lanternAz = 210f, lanternEl = 55f;
        bool dragLantern;

        public override string Title { get { return "Đĩa đá cổ · ánh sáng nghiêng"; } }
        public override string PlacedName { get { return "đĩa đá"; } }
        public override float PhoneScale { get { return 1.5f; } }
        public override float DeskScale { get { return 1.7f; } }
        public override float DeskDistance { get { return 0.9f; } }
        public override float DeskPitch { get { return 42f; } }
        public override float DeskPivotHeight { get { return 0.02f; } }
        public override string StartHint(ArMode m)
        {
            return S.clue ? "Mặt sau đã được chép. Lật đĩa để xem lại." :
                "Mặt sau quá mòn để đọc dưới ánh sáng thường. Lật đĩa rồi " + (m == ArMode.Phone ? "hạ camera thấp, gần như song song mặt bàn, và đi vòng quanh." : "kéo đèn bão xuống thấp và vòng quanh đĩa.");
        }

        protected override void Build()
        {
            disc = CloneMeshes(game.Rig.Node("I_Disc"), root, "Disc");
            disc.localPosition = new Vector3(0f, 0.021f, 0f);
            back = Write("disc_back_ar", disc, new Vector3(0f, -0.0205f, 0f), Vector3.down, Vector3.right, 0.085f, 0.06f, Cells("disc_back"), GlyphInk.Carved, 2);
            back.SetReveal(0f, 1f, true);
            var col = disc.gameObject.AddComponent<SphereCollider>();
            col.radius = 0.14f;
            if (host.Mode == ArMode.Phone)
            {
                var lg = new GameObject("Phone Light");
                lg.transform.SetParent(host.Cam.transform, false);
                light = lg.AddComponent<Light>();
                light.type = LightType.Point;
                light.range = 4f;
                light.intensity = 2.4f;
                light.color = new Color(1f, 0.93f, 0.82f);
                light.shadows = LightShadows.Hard;
                light.cullingMask = 1 << ArHost.Layer;
            }
            else
            {
                // a storm lantern hanging on a cord from the tent roof (the cord runs up out of view), so lowering it and
                // walking it round the disc reads as something you could do with your hands; it never goes into the table.
                // (It was a bare bronze can floating in the air.)
                lantern = new GameObject("Lantern").transform;
                lantern.SetParent(root, false);
                Material metal = null;
                var bronze = WorldMat(game.Rig, "M_Bronze");
                if (bronze != null)
                {
                    metal = new Material(bronze) { name = "Lantern Metal" };
                    if (metal.HasProperty("_MainTex")) metal.mainTexture = null;
                    if (metal.HasProperty("_Color")) metal.color = new Color(0.30f, 0.22f, 0.13f);
                }
                var gm = Resources.Load<Material>("FX/TorchLens");
                Cyl("Base", lantern, new Vector3(0f, -0.075f, 0f), 0.046f, 0.02f, metal, false);
                var glass = Cyl("Glass", lantern, new Vector3(0f, -0.012f, 0f), 0.031f, 0.105f, gm != null ? gm : metal, false);
                glass.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                for (int i = 0; i < 4; i++)
                {
                    float an = (45f + 90f * i) * Mathf.Deg2Rad;
                    Box("Post" + i, lantern, new Vector3(Mathf.Cos(an) * 0.04f, -0.012f, Mathf.Sin(an) * 0.04f), new Vector3(0.007f, 0.13f, 0.007f), metal, false);
                }
                Cyl("Cap", lantern, new Vector3(0f, 0.058f, 0f), 0.044f, 0.018f, metal, false);
                Cyl("Chimney", lantern, new Vector3(0f, 0.076f, 0f), 0.016f, 0.022f, metal, false);
                // wire bail over the top, and the cord from it straight up
                for (int i = 0; i < 6; i++)
                {
                    float t0 = Mathf.PI * i / 6f, t1 = Mathf.PI * (i + 1) / 6f;
                    var p0 = new Vector3(Mathf.Cos(t0) * 0.045f, 0.06f + Mathf.Sin(t0) * 0.05f, 0f);
                    var p1 = new Vector3(Mathf.Cos(t1) * 0.045f, 0.06f + Mathf.Sin(t1) * 0.05f, 0f);
                    var seg = Box("Bail" + i, lantern, (p0 + p1) * 0.5f, new Vector3(0.004f, (p1 - p0).magnitude + 0.002f, 0.004f), metal, false);
                    seg.transform.localRotation = Quaternion.FromToRotation(Vector3.up, p1 - p0);
                }
                var cord = Cyl("Cord", lantern, new Vector3(0f, 0.11f + 1.2f, 0f), 0.0025f, 2.4f, metal, false);
                cord.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                var grab = lantern.gameObject.AddComponent<BoxCollider>();      // what the pointer catches to drag it
                grab.center = new Vector3(0f, 0f, 0f);
                grab.size = new Vector3(0.12f, 0.2f, 0.12f);
                light = lantern.gameObject.AddComponent<Light>();
                light.type = LightType.Point;
                light.range = 3f;
                light.intensity = 2.6f;
                light.color = new Color(1f, 0.74f, 0.42f);
                light.shadows = LightShadows.Hard;
                if (host.DeskLamp != null) host.DeskLamp.intensity = 0.18f;
                PlaceLantern();
            }
            host.AddButton("Lật đĩa", "flip", Flip);
        }

        void PlaceLantern()
        {
            if (lantern == null) return;
            float a = lanternAz * Mathf.Deg2Rad, e = lanternEl * Mathf.Deg2Rad;
            var p = new Vector3(Mathf.Sin(a) * Mathf.Cos(e), Mathf.Sin(e), Mathf.Cos(a) * Mathf.Cos(e)) * 0.32f + Vector3.up * 0.02f;
            p.y = Mathf.Max(p.y, 0.09f);                // its base stays on/above the table top, never through it
            lantern.localPosition = p;
            lantern.localRotation = Quaternion.identity;  // hangs plumb on its cord
        }

        void Flip()
        {
            if (flipping) return;
            flipping = true;
            flipT = 0f;
            game.Sound.Play("stone_rotate", 0.6f, 1.2f);
        }

        public override bool OnDrag(Vector2 delta, Ray ray)
        {
            if (lantern == null) return false;
            if (!dragLantern)
            {
                var c = Hit(host.PressRay());           // where the finger went down, not where it is now
                if (c != null && c.transform.IsChildOf(lantern)) dragLantern = true;
                else return false;
            }
            lanternAz += delta.x * 0.35f;
            lanternEl = Mathf.Clamp(lanternEl + delta.y * 0.25f, 13f, 80f);   // 13 deg: the base just clears the table
            PlaceLantern();
            return true;
        }

        public override void Tick(float dt)
        {
            if (!host.PointerHeld) dragLantern = false;
            if (flipping)
            {
                flipT += dt / 0.9f;
                float e = Smooth(flipT);
                float from = flipped ? 180f : 0f, to = flipped ? 0f : 180f;
                disc.localRotation = Quaternion.AngleAxis(Mathf.Lerp(from, to, e), Vector3.right);
                disc.localPosition = new Vector3(0f, 0.021f + Mathf.Sin(e * Mathf.PI) * 0.12f, 0f);
                if (flipT >= 1f) { flipping = false; flipped = !flipped; game.Sound.Play("stone_thud", 0.4f, 1.4f); }
            }
            // grazing: the light skims the back face at a low angle (under ~25°) from the side the face looks at
            Vector3 lp = light != null ? light.transform.position : CamPos;
            Vector3 n = disc.TransformDirection(Vector3.down);
            Vector3 c = disc.position;
            Vector3 L = (lp - c).normalized;
            float side = Vector3.Dot(L, n);
            float elev = Mathf.Asin(Mathf.Clamp01(Mathf.Abs(side))) * Mathf.Rad2Deg;
            float graze = side > 0f && flipped && !flipping ? 1f - Smooth(Mathf.InverseLerp(14f, 32f, elev)) : 0f;
            back.SetReveal(S.clue && flipped && !flipping ? Mathf.Max(graze, 0.55f) : graze, 1f, true);
            if (!S.clue && graze > 0.75f)
            {
                hold += dt;
                host.SetHold(hold / 1.5f);
                if (hold >= 1.5f)
                {
                    game.ArRecordClue(host.Mode == ArMode.Phone);
                    host.SetHold(0f);
                }
            }
            else { hold = Mathf.Max(0f, hold - dt * 2f); host.SetHold(hold / 1.5f); }
            if (S.clue)
            {
                int unknown;
                host.SetStatus("Đã chép mặt sau. Bản dịch tạm: " + Lexicon.Translate(S, Lexicon.Find("disc_back").text(S), out unknown) + (unknown > 0 ? "  (còn " + unknown + " chữ chưa gán nghĩa)" : ""));
            }
            else if (!flipped) host.SetStatus("Mặt trước khắc ngôi sao Aster. Nhấn \"Lật đĩa\" để xem mặt sau.");
            else if (graze > 0.2f) host.SetStatus("Nét khắc đang hiện ra… giữ yên ánh sáng thấp.");
            else host.SetStatus(host.Mode == ArMode.Phone ? "Hạ camera thấp sát mặt bàn để ánh sáng lướt ngang mặt đĩa." : "Kéo đèn bão xuống thấp (gần mặt bàn) rồi vòng quanh đĩa.");
        }

        public override void Dispose()
        {
            if (light != null && host.Mode == ArMode.Phone) Object.Destroy(light.gameObject);
        }
    }

    // ====================================================================== AR-2 the diorama
    public class DioramaScene : ArScene
    {
        Transform mini, regulator;
        readonly List<Renderer> rends = new List<Renderer>();
        readonly List<Material[]> original = new List<Material[]>();
        Material ghost;
        float xray, rise, hold;
        Vector3 faceCentreLocal, faceNormalLocal;
        readonly Transform[] gates = new Transform[3];
        readonly float[] gateLift = new float[3];
        MaterialPropertyBlock block;
        bool ghosted, turnedToNorth;
        readonly List<TextMesh> labels = new List<TextMesh>();
        Transform marker;

        public override string Title { get { return "Sa bàn điện thờ · nhìn xuyên đất"; } }
        public override string PlacedName { get { return "sa bàn"; } }
        public override float PhoneScale { get { return 0.34f; } }
        public override float DeskScale { get { return 0.6f; } }
        public override float DeskDistance { get { return 1.25f; } }
        public override float DeskMinDistance { get { return 0.3f; } }
        public override float DeskMaxDistance { get { return 2.2f; } }
        public override float DeskPitch { get { return 50f; } }
        public override float DeskPivotHeight { get { return 0.12f; } }
        public override string StartHint(ArMode m) { return "Bước 1/3 · Đây là mô hình cả khu đền; vòng sáng vàng đánh dấu chỗ có bể ngầm dưới điện thờ. Kéo thanh \"Xuyên đất\" sang phải."; }

        protected override void Build()
        {
            block = new MaterialPropertyBlock();
            var src = game.Rig.Node("ENV_Diorama");
            mini = CloneMeshes(src, root, "Diorama", false);     // hundreds of small pieces: no shadows (they made the view stutter)
            // centre the miniature on the stage, its base on the surface
            var b = LocalBounds(mini);
            mini.localPosition = -new Vector3(b.center.x, b.min.y, b.center.z);
            foreach (var r in mini.GetComponentsInChildren<Renderer>()) { rends.Add(r); original.Add(r.sharedMaterials); }
            ghost = Resources.Load<Material>("FX/Ghost");
            // the hidden regulator, magnified, under the miniature's sanctuary: three gates in a stone basin
            Vector3 dio = game.Rig.BlenderPoint(game.Rig.Pos("I_Diorama"));
            Vector3 siteMini = game.Rig.FromBlender(dio.x + (9.1f - 2.6f) / 22f, dio.y + (21.6f + 1.8f) / 22f, dio.z);
            Vector3 local = root.InverseTransformPoint(siteMini) ;
            Vector3 localMini = src != null ? mini.InverseTransformPoint(mini.TransformPoint(Quaternion.Inverse(src.rotation) * (siteMini - src.position))) : Vector3.zero;
            regulator = new GameObject("Regulator").transform;
            regulator.SetParent(root, false);
            Vector3 rp = mini.localPosition + localMini;
            regulator.localPosition = new Vector3(rp.x, 0f, rp.z);
            Vector3 north = root.InverseTransformDirection(game.Rig.BlenderDir(0, 1, 0)).normalized;
            if (src != null) north = (Quaternion.Inverse(src.rotation) * game.Rig.BlenderDir(0, 1, 0)).normalized;
            north.y = 0f;
            north.Normalize();
            regulator.localRotation = Quaternion.LookRotation(north, Vector3.up);
            float k = 1f / host.StageScale;               // the regulator model is ~0.42 m wide whatever the stage scale
            var stone = WorldMat(game.Rig, "M_Sandstone");
            var bronze = WorldMat(game.Rig, "M_Bronze");
            var water = WorldMat(game.Rig, "M_Water");
            Box("Floor", regulator, new Vector3(0f, 0.01f, 0f) * k, new Vector3(0.44f, 0.02f, 0.3f) * k, stone);
            Box("West", regulator, new Vector3(-0.21f, 0.07f, 0f) * k, new Vector3(0.02f, 0.12f, 0.3f) * k, stone);
            Box("East", regulator, new Vector3(0.21f, 0.07f, 0f) * k, new Vector3(0.02f, 0.12f, 0.3f) * k, stone);
            Box("North", regulator, new Vector3(0f, 0.07f, 0.15f) * k, new Vector3(0.44f, 0.12f, 0.025f) * k, stone);
            Box("Water", regulator, new Vector3(0f, 0.045f, 0f) * k, new Vector3(0.4f, 0.004f, 0.27f) * k, water, false);
            for (int i = 0; i < 3; i++)
            {
                var g = Box("Gate" + i, regulator, new Vector3((-0.12f + i * 0.12f), 0.06f, -0.02f) * k, new Vector3(0.08f, 0.09f, 0.012f) * k, bronze);
                gates[i] = g.transform;
            }
            faceCentreLocal = new Vector3(0f, 0.075f, 0.164f) * k;
            faceNormalLocal = Vector3.forward;
            Write("diorama_north_ar", regulator, faceCentreLocal, Vector3.forward, Vector3.left, 0.17f * k, 0.045f * k, Cells("diorama_north"), GlyphInk.Carved, 1);
            regulator.gameObject.SetActive(false);
            // area names on the miniature, and a glowing ring where the hidden basin is, so the model reads at a glance
            var font = UIKit.Bold != null ? UIKit.Bold : UIKit.Body;
            var mb = LocalBounds(mini);
            float top = mb.max.y - mb.min.y;
            int[] show = { 1, 2, 3, 5, 6, 7 };
            foreach (int i in show)
            {
                Vector3 site = game.Rig.FromBlender(dio.x + (SiteScene.X[i] - 2.6f) / 22f, dio.y + (SiteScene.Y[i] + 1.8f) / 22f, dio.z);
                Vector3 loc = src != null ? Quaternion.Inverse(src.rotation) * (site - src.position) : Vector3.zero;
                Vector3 at = mini.localPosition + loc;
                var lg = new GameObject("Label " + SiteScene.Names[i]);
                lg.transform.SetParent(root, false);
                lg.transform.localPosition = new Vector3(at.x, top + 0.05f * k, at.z);
                var tm = lg.AddComponent<TextMesh>();
                tm.text = SiteScene.Names[i];
                tm.font = font;
                tm.fontSize = 48;
                tm.characterSize = 0.0019f * k;
                tm.anchor = TextAnchor.LowerCenter;
                tm.alignment = TextAlignment.Center;
                tm.color = i == 7 ? new Color(1f, 0.85f, 0.45f) : new Color(0.95f, 0.9f, 0.78f, 0.9f);
                if (font != null) lg.GetComponent<MeshRenderer>().sharedMaterial = font.material;
                labels.Add(tm);
            }
            var lumen = WorldMat(game.Rig, "M_Lumen");
            marker = new GameObject("Basin marker").transform;
            marker.SetParent(root, false);
            marker.localPosition = new Vector3(rp.x, top + 0.004f * k, rp.z);
            for (int i = 0; i < 16; i++)
            {
                float a = i * Mathf.PI * 2f / 16f;
                var seg = Box("Ring" + i, marker, new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * 0.09f * k, new Vector3(0.03f, 0.004f, 0.008f) * k, lumen != null ? lumen : bronze, false);
                seg.transform.localRotation = Quaternion.Euler(0f, -a * Mathf.Rad2Deg + 90f, 0f);
            }
            // north arrow at the miniature's north edge
            var na = new GameObject("North");
            na.transform.SetParent(root, false);
            na.transform.localPosition = north * (mb.size.z * 0.5f + 0.06f * k) + Vector3.up * (0.02f * k);
            var ntm = na.AddComponent<TextMesh>();
            ntm.text = "BẮC";
            ntm.font = font;
            ntm.fontSize = 48;
            ntm.characterSize = 0.0024f * k;
            ntm.anchor = TextAnchor.LowerCenter;
            ntm.alignment = TextAlignment.Center;
            ntm.color = new Color(1f, 0.85f, 0.45f);
            if (font != null) na.GetComponent<MeshRenderer>().sharedMaterial = font.material;
            labels.Add(ntm);
            host.ShowSlider("Xuyên đất", 0f, v => xray = v);
        }

        static Bounds LocalBounds(Transform t)
        {
            bool first = true;
            var b = new Bounds();
            foreach (var mf in t.GetComponentsInChildren<MeshFilter>())
            {
                var mb = mf.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 c = mb.center + Vector3.Scale(mb.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    Vector3 p = t.InverseTransformPoint(mf.transform.TransformPoint(c));
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; } else b.Encapsulate(p);
                }
            }
            return b;
        }

        public override bool OnTap(Ray ray)
        {
            var c = Hit(ray);
            if (c == null) return false;
            for (int i = 0; i < 3; i++)
                if (gates[i] != null && c.transform == gates[i])
                {
                    gateLift[i] = gateLift[i] > 0.5f ? 0f : 1f;
                    game.Sound.Play("stone_slide", 0.4f, 1.5f);
                    return true;
                }
            return false;
        }

        public override void Tick(float dt)
        {
            rise = Mathf.MoveTowards(rise, xray >= 0.5f ? 1f : 0f, dt * 1.2f);
            regulator.gameObject.SetActive(rise > 0.001f);
            float k = 1f / host.StageScale;
            regulator.localPosition = new Vector3(regulator.localPosition.x, Mathf.Lerp(-0.25f, 0.06f, Smooth(rise)) * k, regulator.localPosition.z);
            for (int i = 0; i < 3; i++)
                if (gates[i] != null)
                {
                    var p = gates[i].localPosition;
                    gates[i].localPosition = new Vector3(p.x, Mathf.MoveTowards(p.y, (0.06f + gateLift[i] * 0.06f) * k, dt * 0.2f * k), p.z);
                }
            // the miniature turns to ghost glass as the slider rises
            float a = 1f - 0.85f * xray;
            bool wantGhost = xray >= 0.02f && ghost != null;
            if (wantGhost != ghosted)
            {
                // swap materials only when the state changes (assigning every frame made the view stutter)
                ghosted = wantGhost;
                for (int i = 0; i < rends.Count; i++)
                {
                    if (!ghosted) { rends[i].sharedMaterials = original[i]; rends[i].SetPropertyBlock(null); continue; }
                    var arr = new Material[original[i].Length];
                    for (int j = 0; j < arr.Length; j++) arr[j] = ghost;
                    rends[i].sharedMaterials = arr;
                }
            }
            if (ghosted)
            {
                block.Clear();
                block.SetFloat("_Alpha", a);
                for (int i = 0; i < rends.Count; i++) rends[i].SetPropertyBlock(block);
            }
            Vector3 cam = CamPos;
            foreach (var tm in labels)
            {
                Vector3 d = tm.transform.position - cam;
                if (d.sqrMagnitude > 1e-6f) tm.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
            }
            if (marker != null)
            {
                marker.gameObject.SetActive(rise < 0.5f);
                marker.localScale = Vector3.one * (1f + 0.12f * Mathf.Sin(Time.unscaledTime * 3f));
            }
            // once the basin is up, the desk camera swings round to its north face by itself (it was easy to get lost)
            if (rise > 0.98f && !turnedToNorth && host.Mode == ArMode.Desk)
            {
                turnedToNorth = true;
                host.OrbitToward(regulator.TransformDirection(faceNormalLocal), 28f);
                host.FocusOn(regulator.TransformPoint(faceCentreLocal), 0.75f);      // and comes in close to it
            }
            // reading: stand on the north side of the basin with the earth see-through
            Vector3 fc = regulator.TransformPoint(faceCentreLocal);
            Vector3 fn = regulator.TransformDirection(faceNormalLocal);
            bool reading = rise > 0.95f && Facing(fc, fn, 0.45f, 4.5f);
            if (reading && !S.dioramaRead)
            {
                hold += dt;
                host.SetHold(hold / 1.2f);
                if (hold >= 1.2f) { game.ArRead("diorama_north"); host.SetHold(0f); }
            }
            else { hold = Mathf.Max(0f, hold - dt * 2f); host.SetHold(hold / 1.2f); }
            if (S.dioramaRead)
            {
                int u;
                host.SetStatus("Đã chép mặt bắc của bể điều tiết: " + Lexicon.Translate(S, Lexicon.Find("diorama_north").text(S), out u) + " — thứ tự mở ba cửa phai.");
            }
            else if (rise < 0.9f) host.SetStatus("Bước 1/3 · Kéo thanh \"Xuyên đất\" sang phải quá nửa: đất trong suốt dần và bể ngầm dưới điện thờ nổi lên ở vòng sáng vàng.");
            else if (reading) host.SetStatus("Bước 3/3 · Giữ yên để chép dòng chữ trên mặt bắc của bể…");
            else host.SetStatus(host.Mode == ArMode.Phone ? "Bước 2/3 · Đi vòng ra phía chữ BẮC của sa bàn, nhìn thẳng vào mặt bể có dòng chữ khắc." :
                                "Bước 2/3 · Kéo chuột (hoặc A/D, W/S) để xoay sang phía chữ BẮC, nhìn thẳng vào mặt bể có dòng chữ khắc. Cuộn chuột hoặc Q/E để lại gần.");
        }

        public override void Dispose() { host.ShowSlider(null, 0f, null); }
    }

    // ====================================================================== AR-3 the sky
    public class SkyScene : ArScene
    {
        Transform dome;
        float yaw0, hold;
        int holdK = -1;
        readonly GlyphPlate[] lines = new GlyphPlate[8];
        bool aligned;

        public override string Title { get { return "Bầu trời Aster"; } }
        public override bool SkyMode { get { return true; } }
        public override float DeskPitch { get { return 22f; } }
        public override string StartHint(ArMode m)
        {
            return (m == ArMode.Phone ? "Hướng camera lên cao và xoay người để tìm chòm sao. " : "Kéo chuột (hoặc W A S D) để ngước nhìn quanh. ") +
                   "Giữ khung ngắm lên một chòm hai giây để ghi lại." + (S.starRule ? " Thước sao cho biết phương vị và độ cao." : "");
        }

        protected override void Build()
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Object.Destroy(go.GetComponent<Collider>());
            go.name = "Sky Dome";
            dome = go.transform;
            dome.SetParent(root, false);
            dome.localScale = Vector3.one * 80f;
            var mat = Resources.Load<Material>("FX/SkyDome");
            if (mat != null) go.GetComponent<Renderer>().sharedMaterial = mat;
            go.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            // north of the dome: the explorer's heading at the sky seat maps to where the phone / desk camera looks first
            float heading = game.Rig.Heading(game.Player.Cam.transform.forward);
            yaw0 = host.Cam.transform.eulerAngles.y - heading;
            if (host.Mode == ArMode.Desk) yaw0 = host.Cam.transform.eulerAngles.y - heading;
            dome.rotation = Quaternion.Euler(0f, yaw0, 0f);
            for (int k = 0; k < 8; k++)
            {
                var d = Dir(k);
                var holder = new GameObject("Constellation " + k).transform;
                holder.SetParent(dome, true);
                Vector3 c = d * 36f;
                Vector3 r = Vector3.Cross(Vector3.up, d).normalized;
                var cells = new List<int> { Lexicon.Words + Lexicon.Digits + Lexicon.PConst0 + k };
                var f = new GlyphFrame { c = root.position + c, n = -d, r = -r, u = Vector3.up, halfW = 5f, halfH = 5f, parent = holder };
                var p = GlyphPlate.Create("const" + k, holder, -d, -r, GlyphPlate.Layout(f, cells, 1f, 1), GlyphInk.Moon, 0f);
                p.gameObject.layer = ArHost.Layer;
                p.SetReveal((S.constellationsSeen & (1 << k)) != 0 ? 0.8f : 0f, 1f, true);
                lines[k] = p;
            }
            host.ShowViewfinder(true);
        }

        /// <summary>World direction of constellation k (azimuth k·45° clockwise from north, altitude from the table).</summary>
        Vector3 Dir(int k)
        {
            float az = k * 45f * Mathf.Deg2Rad, alt = Puzzle.ConstellationAltitude[k] * 11.25f * Mathf.Deg2Rad;
            Vector3 local = new Vector3(Mathf.Sin(az) * Mathf.Cos(alt), Mathf.Sin(alt), Mathf.Cos(az) * Mathf.Cos(alt));
            return Quaternion.Euler(0f, yaw0, 0f) * local;
        }

        public override void Tick(float dt)
        {
            dome.position = host.Cam.transform.position;
            dome.rotation = Quaternion.Euler(0f, yaw0, 0f);
            Vector3 f = host.Cam.transform.forward;
            int best = -1;
            float bestA = 5f;
            for (int k = 0; k < 8; k++)
            {
                float a = Vector3.Angle(f, Dir(k));
                if (a < bestA) { bestA = a; best = k; }
            }
            if (best != holdK) { holdK = best; hold = 0f; }
            if (best >= 0)
            {
                hold += dt;
                host.SetHold(hold / 2f);
                if (hold >= 2f)
                {
                    hold = -3f;
                    var r = Rules.SeeConstellation(S, best);
                    lines[best].SetReveal(0.85f, 1.5f);
                    if (r.outcome != Outcome.None) game.ArResult(r);
                }
            }
            else host.SetHold(0f);
            // the star rule reads the viewfinder's coordinates in the keepers' notches
            Vector3 lf = Quaternion.Euler(0f, -yaw0, 0f) * f;
            float az = Mathf.Repeat(Mathf.Atan2(lf.x, lf.z) * Mathf.Rad2Deg, 360f);
            float alt = Mathf.Asin(Mathf.Clamp(lf.y, -1f, 1f)) * Mathf.Rad2Deg;
            string coord = S.starRule ? "Thước sao: phương vị " + Mathf.RoundToInt(az / 45f) % 8 + " · độ cao " + Mathf.Max(0, Mathf.RoundToInt(alt / 11.25f)) : "Cần thước sao để đọc tọa độ.";
            string found = "Đã thấy " + CountBits(S.constellationsSeen) + "/8 chòm";
            host.SetStatus(best >= 0 ? "Chòm " + Lexicon.PictName(Lexicon.PConst0 + best).Replace("chòm ", "") + " · giữ khung ngắm…" : found + " · " + coord);
            host.SetSub(S.skyRead ? "Đã đọc tọa độ cho quả cầu thiên văn: phương vị " + Solutions.ArmillaryTarget(S)[0] + ", độ cao " + Solutions.ArmillaryTarget(S)[1] + "." : null);
        }

        static int CountBits(int m) { int n = 0; while (m != 0) { n += m & 1; m >>= 1; } return n; }
    }

    // ====================================================================== AR-4 the tablets
    public class TabletScene : ArScene
    {
        Transform door;
        readonly Transform[] tablets = new Transform[Puzzle.Tablets];
        readonly Vector3[] home = new Vector3[Puzzle.Tablets];
        readonly Transform[] slots = new Transform[Puzzle.TabletSlots];
        readonly int[] placed = { -1, -1, -1, -1, -1 };
        int held = -1;
        bool compact, opened;
        float doorShake;

        public override string Title { get { return "Cửa sáu phiến"; } }
        public override string PlacedName { get { return "cánh cửa đá"; } }
        public override float PhoneScale { get { return compact ? 0.35f : 0.75f; } }
        public override float DeskScale { get { return 0.55f; } }
        public override string DeskAnchor { get { return "P_DeskDoor"; } }
        public override float DeskDistance { get { return 2.6f; } }
        public override float DeskPitch { get { return 30f; } }
        public override float DeskPivotHeight { get { return 0.9f; } }
        public override string PlaceHint { get { return "Tìm mặt sàn trống (khoảng 2 m quanh bạn) để dựng cánh cửa."; } }
        public override string StartHint(ArMode m)
        {
            return "Mỗi khe có một hình khắc bên cạnh. Nhặt phiến chữ (chạm) rồi đặt vào khe hợp nghĩa. Một phiến là nhiễu." + (m == ArMode.Phone ? " Đi quanh để tìm các phiến trên sàn." : "");
        }

        protected override void Build()
        {
            var stone = WorldMat(game.Rig, "M_Sandstone");
            var rock = WorldMat(game.Rig, "M_Rock");
            door = new GameObject("Door").transform;
            door.SetParent(root, false);
            Box("Slab", door, new Vector3(0f, 1.2f, 0f), new Vector3(1.4f, 2.4f, 0.3f), stone);
            var picts = Lexicon.Find("tablet_door").text(S);
            for (int k = 0; k < Puzzle.TabletSlots; k++)
            {
                float y = 0.55f + k * 0.38f;
                var slot = Box("Slot" + k, door, new Vector3(0.15f, y, -0.16f), new Vector3(0.44f, 0.3f, 0.04f), rock);
                slots[k] = slot.transform;
                // the pictogram that names this slot, carved to its left
                var cells = new List<int> { Lexicon.Cell(S, picts[k]) };
                Write("slotpict" + k, door, new Vector3(-0.42f, y, -0.152f), Vector3.back, Vector3.right, 0.13f, 0.13f, cells, GlyphInk.Carved, 1);
            }
            var rng = new System.Random(S.seed * 7 + 41);
            for (int t = 0; t < Puzzle.Tablets; t++)
            {
                var tab = Box("Tablet" + t, root, Vector3.zero, new Vector3(0.38f, 0.26f, 0.05f), stone).transform;
                Write("tabletword" + t, tab, new Vector3(0f, 0f, -0.52f), Vector3.back, Vector3.right, 0.4f, 0.38f,
                      new List<int> { Lexicon.GlyphFor(S, Puzzle.TabletWords[t]) }, GlyphInk.Carved, 1);
                float a = (float)(rng.NextDouble() * 300.0 - 150.0) * Mathf.Deg2Rad;
                float r = host.Mode == ArMode.Phone && !compact ? 1.4f + (float)rng.NextDouble() * 0.9f : 0.9f + (float)rng.NextDouble() * 0.5f;
                home[t] = new Vector3(Mathf.Sin(a) * r, 0.13f, -Mathf.Cos(a) * r - 0.4f);
                tab.localPosition = home[t];
                tab.localRotation = Quaternion.Euler(80f, (float)rng.NextDouble() * 360f, 0f);
                tablets[t] = tab;
            }
            host.AddButton("Đặt vào cửa", "check", Submit);
            host.SetButton("Đặt vào cửa", false);
            if (host.Mode == ArMode.Phone) host.AddButton(compact ? "Cỡ thật" : "Gọn trên bàn", "zoom_out", ToggleCompact);
        }

        void ToggleCompact()
        {
            compact = !compact;
            root.parent.localScale = Vector3.one * PhoneScale;
        }

        public override bool OnTap(Ray ray)
        {
            if (opened) return true;
            var c = Hit(ray);
            if (c == null) return false;
            for (int k = 0; k < Puzzle.TabletSlots; k++)
                if (c.transform == slots[k] && held >= 0)
                {
                    if (placed[k] >= 0) { int back = placed[k]; placed[k] = -1; Drop(back); }
                    placed[k] = held;
                    game.Sound.Play("stone_click", 0.8f, 1f + k * 0.04f);
                    held = -1;
                    Refresh();
                    return true;
                }
            for (int t = 0; t < Puzzle.Tablets; t++)
                if (c.transform == tablets[t] || c.transform.IsChildOf(tablets[t]))
                {
                    for (int k = 0; k < Puzzle.TabletSlots; k++) if (placed[k] == t) placed[k] = -1;
                    if (held >= 0 && held != t) Drop(held);
                    held = t;
                    game.Sound.Play("stone_slide", 0.5f, 1.4f);
                    Refresh();
                    return true;
                }
            return false;
        }

        /// <summary>A tablet let go: Tick glides it back to its place on the ground.</summary>
        void Drop(int t) { }

        void Refresh()
        {
            // the tablet in hand floats on the pointer ray: it must not catch the taps meant for the slots
            for (int t = 0; t < Puzzle.Tablets; t++)
                foreach (var col in tablets[t].GetComponentsInChildren<Collider>(true)) col.enabled = t != held;
            int n = 0;
            foreach (int p in placed) if (p >= 0) n++;
            host.SetButton("Đặt vào cửa", n == Puzzle.TabletSlots && !opened);
        }

        void Submit()
        {
            var r = Rules.PlaceTablets(S, (int[])placed.Clone());
            if (r.outcome == Outcome.TabletDoorOpened) { opened = true; game.Sound.Play("stone_click", 1f, 0.8f); host.SetStatus("Cánh cửa rung lên rồi trượt vào vách…"); }
            else doorShake = 1f;
            game.ArResult(r);
            if (opened) game.StartCoroutine(CloseSoon());
        }

        System.Collections.IEnumerator CloseSoon()
        {
            yield return new WaitForSecondsRealtime(2.2f);
            host.Close();
        }

        public override void Tick(float dt)
        {
            for (int t = 0; t < Puzzle.Tablets; t++)
            {
                if (t == held || System.Array.IndexOf(placed, t) >= 0) continue;
                tablets[t].localPosition = Vector3.Lerp(tablets[t].localPosition, home[t], 1f - Mathf.Exp(-dt * 9f));
                tablets[t].localRotation = Quaternion.Slerp(tablets[t].localRotation, Quaternion.Euler(80f, t * 47f, 0f), 1f - Mathf.Exp(-dt * 9f));
            }
            for (int k = 0; k < Puzzle.TabletSlots; k++)
            {
                int t = placed[k];
                if (t < 0) continue;
                var target = door.TransformPoint(slots[k].localPosition + new Vector3(0f, 0f, -0.035f));
                tablets[t].position = Vector3.Lerp(tablets[t].position, target, 1f - Mathf.Exp(-dt * 12f));
                tablets[t].rotation = Quaternion.Slerp(tablets[t].rotation, door.rotation, 1f - Mathf.Exp(-dt * 12f));
            }
            if (held >= 0)
            {
                Vector3 target;
                if (host.Mode == ArMode.Phone) target = host.Cam.transform.position + host.Cam.transform.forward * 0.5f;
                else
                {
                    var ray = host.PointerRay();
                    var plane = new Plane(root.up, root.position + root.up * 0.6f * host.StageScale);
                    float d;
                    target = plane.Raycast(ray, out d) ? ray.GetPoint(d) : root.position + root.up;
                }
                var tt = tablets[held];
                tt.position = Vector3.Lerp(tt.position, target, 1f - Mathf.Exp(-dt * 10f));
                Quaternion face = host.Cam != null ? Quaternion.LookRotation(tt.position - host.Cam.transform.position, Vector3.up) : tt.rotation;
                tt.rotation = Quaternion.Slerp(tt.rotation, face, 1f - Mathf.Exp(-dt * 8f));
            }
            if (doorShake > 0f)
            {
                doorShake = Mathf.MoveTowards(doorShake, 0f, dt * 2f);
                door.localPosition = new Vector3(Mathf.Sin(Time.unscaledTime * 60f) * 0.01f * doorShake, 0f, 0f);
            }
            if (opened) door.localPosition = Vector3.MoveTowards(door.localPosition, new Vector3(1.6f, 0f, 0f), dt * 0.8f);
        }
    }

    // ====================================================================== AR-5 the dig
    public class DigScene : ArScene
    {
        const int MaskSize = 64;
        readonly Transform[] layers = new Transform[3];
        readonly Texture2D[] masks = new Texture2D[3];
        readonly bool[] dirty = new bool[3];
        readonly float[] layerY = { 0.16f, 0.11f, 0.06f };
        // fragments: (u, v) in the 1 x 1 m pit and the layer they lie under (Lê Hạnh's map: two, two, one in the north-west corner)
        static readonly Vector2[] FragUv = { new Vector2(0.3f, 0.35f), new Vector2(0.72f, 0.62f), new Vector2(0.62f, 0.25f), new Vector2(0.28f, 0.7f), new Vector2(0.18f, 0.84f) };
        static readonly int[] FragLayer = { 0, 0, 1, 1, 2 };
        static readonly Vector2[] ShardUv = { new Vector2(0.5f, 0.5f), new Vector2(0.84f, 0.2f), new Vector2(0.16f, 0.16f) };
        static readonly int[] ShardLayer = { 0, 1, 2 };
        readonly Transform[] frags = new Transform[Puzzle.Fragments];
        readonly Transform[] shards = new Transform[3];
        // assembly
        bool assembling;
        Transform board;
        readonly Transform[] outlines = new Transform[Puzzle.Fragments];
        readonly int[] rot = new int[Puzzle.Fragments];
        readonly bool[] set = new bool[Puzzle.Fragments];
        int selected = -1;
        Material soilMat;

        // the title is read as the scene opens, before Begin(): never assume the game state is there yet
        public override string Title { get { return game != null && game.State != null && ExpeditionState.Count(game.State.fragments) >= Puzzle.Fragments ? "Ghép Bia Lời Hẹn · năm mảnh" : "Hố khai quật · buồng sập phía đông"; } }
        public override string PlacedName { get { return "hố đào"; } }
        public override float PhoneScale { get { return 1f; } }
        public override float DeskScale { get { return 0.6f; } }
        public override string DeskAnchor { get { return "P_DeskTray"; } }
        public override float DeskDistance { get { return 1.1f; } }
        public override float DeskPitch { get { return 55f; } }
        public override bool LockOrbit { get { return false; } }
        public override string PlaceHint { get { return "Tìm một khoảng sàn trống chừng 1 × 1 m để mở hố đào."; } }
        public override string StartHint(ArMode m) { return "Kéo ngón tay (hoặc chuột) để chải từng lớp đất. Mảnh bia màu xám xanh; mảnh gốm đỏ nâu là nhiễu. Chạm để nhặt."; }

        protected override void Build()
        {
            var wood = WorldMat(game.Rig, "M_Wood");
            soilMat = Resources.Load<Material>("FX/Soil");
            // pit frame
            for (int i = 0; i < 4; i++)
            {
                float a = i * 90f;
                var b = Box("Frame" + i, root, Quaternion.Euler(0f, a, 0f) * new Vector3(0f, 0.09f, 0.52f), new Vector3(1.08f, 0.18f, 0.04f), wood, false);
                b.transform.localRotation = Quaternion.Euler(0f, a, 0f);
            }
            // bản 8: the pit has a floor (packed grey-brown subsoil): brushing through all three layers used to open a hole
            // onto nothing — black, or the desk seen through it
            var bottom = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Object.Destroy(bottom.GetComponent<Collider>());
            bottom.name = "Pit floor";
            bottom.transform.SetParent(root, false);
            bottom.transform.localPosition = new Vector3(0f, 0.012f, 0f);
            bottom.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            bottom.transform.localScale = new Vector3(1.02f, 1.02f, 1f);
            var br = bottom.GetComponent<Renderer>();
            if (soilMat != null) br.material = new Material(soilMat);
            br.material.SetTexture("_Mask", Texture2D.whiteTexture);
            br.material.SetFloat("_Layer", 3f);
            // and a plank bottom under it, so the box is closed seen from any side
            Box("Pit base", root, new Vector3(0f, 0.004f, 0f), new Vector3(1.08f, 0.008f, 1.08f), wood, false);
            for (int l = 0; l < 3; l++)
            {
                var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
                Object.Destroy(q.GetComponent<Collider>());           // brushing uses plane maths; taps must reach the fragments
                q.name = "Soil layer " + (l + 1);
                q.transform.SetParent(root, false);
                q.transform.localPosition = new Vector3(0f, layerY[l], 0f);
                q.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
                q.transform.localScale = new Vector3(1f, 1f, 1f);
                var mask = new Texture2D(MaskSize, MaskSize, TextureFormat.R8, false);
                mask.wrapMode = TextureWrapMode.Clamp;
                var px = new Color32[MaskSize * MaskSize];
                for (int i = 0; i < px.Length; i++) px[i] = new Color32(255, 255, 255, 255);
                mask.SetPixels32(px);
                mask.Apply();
                masks[l] = mask;
                var r = q.GetComponent<Renderer>();
                if (soilMat != null) r.material = new Material(soilMat);
                r.material.SetTexture("_Mask", mask);
                r.material.SetFloat("_Layer", l);
                layers[l] = q.transform;
            }
            var stone = WorldMat(game.Rig, "M_Rock");
            var terra = WorldMat(game.Rig, "M_Terracotta");
            for (int k = 0; k < Puzzle.Fragments; k++)
            {
                if (S.fragments[k]) continue;
                var f = MakeFragment(k, stone);
                f.localPosition = new Vector3(FragUv[k].x - 0.5f, layerY[FragLayer[k]] - 0.025f, FragUv[k].y - 0.5f);
                frags[k] = f;
            }
            for (int k = 0; k < 3; k++)
            {
                var sh = Box("Shard" + k, root, new Vector3(ShardUv[k].x - 0.5f, layerY[ShardLayer[k]] - 0.02f, ShardUv[k].y - 0.5f), new Vector3(0.09f, 0.015f, 0.06f), terra);
                sh.transform.localRotation = Quaternion.Euler(0f, k * 70f, 8f);
                shards[k] = sh.transform;
            }
            if (ExpeditionState.Count(S.fragments) >= Puzzle.Fragments) StartAssembly();
        }

        /// <summary>The fragment's outline: three overlapping blocks (position, size, yaw), the same every time for k.</summary>
        static void FragmentShape(int k, Vector3[] pos, Vector3[] size, float[] yaw)
        {
            var rng = new System.Random(500 + k);
            for (int i = 0; i < 3; i++)
            {
                pos[i] = new Vector3((float)rng.NextDouble() * 0.06f - 0.03f, 0f, (float)rng.NextDouble() * 0.06f - 0.03f);
                size[i] = new Vector3(0.1f + (float)rng.NextDouble() * 0.05f, 0.03f, 0.08f + (float)rng.NextDouble() * 0.05f);
                yaw[i] = (float)rng.NextDouble() * 50f - 25f;
            }
        }

        List<int> FragmentCells(int k)
        {
            var text = Lexicon.Find("stele_front").text(S);
            var cells = new List<int>();
            for (int i = 0; i < 2; i++) { int idx = (k * 2 + i) % text.Count; int c = Lexicon.Cell(S, text[idx]); if (c >= 0) cells.Add(c); }
            return cells;
        }

        Transform MakeFragment(int k, Material stone)
        {
            var t = new GameObject("Fragment" + k).transform;
            t.SetParent(root, false);
            // an irregular slab: three overlapping blocks
            var pos = new Vector3[3]; var size = new Vector3[3]; var yaw = new float[3];
            FragmentShape(k, pos, size, yaw);
            for (int i = 0; i < 3; i++)
            {
                var b = Box("Piece", t, pos[i], size[i], stone);
                b.transform.localRotation = Quaternion.Euler(0f, yaw[i], 0f);
            }
            // a few strokes of the front face's script on it
            Write("frag" + k, t, new Vector3(0f, 0.016f, 0f), Vector3.up, Vector3.right, 0.06f, 0.035f, FragmentCells(k), GlyphInk.Carved, 1);
            return t;
        }

        /// <summary>Where fragment k goes: a shallow imprint of exactly its shape in the canvas, with the strokes it carries
        /// printed faintly the right way round — so each piece has one place, and turning it until its script lies on the
        /// faint strokes is the "nét chữ nối liền".</summary>
        Transform MakeImprint(int k, Vector3 at, Material mark)
        {
            var t = new GameObject("Outline" + k).transform;
            t.SetParent(root, false);
            t.localPosition = at;
            var pos = new Vector3[3]; var size = new Vector3[3]; var yaw = new float[3];
            FragmentShape(k, pos, size, yaw);
            for (int i = 0; i < 3; i++)
            {
                var b = Box("Imprint", t, pos[i], new Vector3(size[i].x + 0.012f, 0.004f, size[i].z + 0.012f), mark);
                b.transform.localRotation = Quaternion.Euler(0f, yaw[i], 0f);
            }
            Write("print" + k, t, new Vector3(0f, 0.0035f, 0f), Vector3.up, Vector3.right, 0.06f, 0.035f, FragmentCells(k), GlyphInk.Shadow, 1);
            return t;
        }

        float MaskAt(int l, Vector2 uv)
        {
            int x = Mathf.Clamp((int)(uv.x * MaskSize), 0, MaskSize - 1), y = Mathf.Clamp((int)(uv.y * MaskSize), 0, MaskSize - 1);
            return masks[l].GetPixel(x, y).r;
        }

        bool Uncovered(Vector2 uv, int underLayer)
        {
            for (int l = 0; l <= underLayer; l++) if (MaskAt(l, uv) > 0.35f) return false;
            return true;
        }

        public override bool OnDrag(Vector2 delta, Ray ray)
        {
            if (assembling) return false;
            // brush the top-most layer that still has soil under the pointer
            for (int l = 0; l < 3; l++)
            {
                var plane = new Plane(root.up, layers[l].position);
                float d;
                if (!plane.Raycast(ray, out d)) continue;
                Vector3 p = root.InverseTransformPoint(ray.GetPoint(d));
                Vector2 uv = new Vector2(p.x + 0.5f, p.z + 0.5f);
                if (uv.x < 0f || uv.y < 0f || uv.x > 1f || uv.y > 1f) return false;
                if (MaskAt(l, uv) < 0.2f) continue;
                Brush(l, uv);
                return true;
            }
            return true;
        }

        void Brush(int l, Vector2 uv)
        {
            var m = masks[l];
            int cx = (int)(uv.x * MaskSize), cy = (int)(uv.y * MaskSize);
            const int R = 5;
            for (int y = -R; y <= R; y++)
                for (int x = -R; x <= R; x++)
                {
                    int px = cx + x, py = cy + y;
                    if (px < 0 || py < 0 || px >= MaskSize || py >= MaskSize) continue;
                    float d = Mathf.Sqrt(x * x + y * y) / R;
                    if (d > 1f) continue;
                    float v = m.GetPixel(px, py).r;
                    v = Mathf.Min(v, Mathf.Lerp(v * 0.55f, v, d));
                    m.SetPixel(px, py, new Color(v, v, v, 1f));
                }
            dirty[l] = true;
            if (Random.value < 0.25f) game.Sound.Play("dig_brush", 0.35f, Random.Range(0.9f, 1.15f));
        }

        public override bool OnTap(Ray ray)
        {
            var c = Hit(ray);
            if (c == null) return false;
            if (!assembling)
            {
                for (int k = 0; k < Puzzle.Fragments; k++)
                    if (frags[k] != null && c.transform.IsChildOf(frags[k]) && Uncovered(FragUv[k], FragLayer[k]))
                    {
                        var r = Rules.DigFragment(S, k);
                        game.ArResult(r);
                        Object.Destroy(frags[k].gameObject);
                        frags[k] = null;
                        if (ExpeditionState.Count(S.fragments) >= Puzzle.Fragments) StartAssembly();
                        return true;
                    }
                for (int k = 0; k < 3; k++)
                    if (shards[k] != null && c.transform == shards[k] && Uncovered(ShardUv[k], ShardLayer[k]))
                    {
                        game.UI.Toast("Mảnh gốm vỡ màu đỏ nâu — không phải mảnh bia.", 3f);
                        Object.Destroy(shards[k].gameObject);
                        shards[k] = null;
                        return true;
                    }
                return false;
            }
            // assembly: pick a fragment, place it on its outline, turn it until the script lines up
            for (int k = 0; k < Puzzle.Fragments; k++)
            {
                if (frags[k] == null) continue;
                if (c.transform.IsChildOf(frags[k]))
                {
                    if (set[k]) return true;
                    if (IsOnOutline(k)) { rot[k] = (rot[k] + 1) % 4; game.Sound.Play("stone_rotate", 0.4f, 1.3f); CheckLock(k); }
                    else if (selected == k) selected = -1;
                    else { selected = k; game.Sound.Play("pickup", 0.35f, 1.2f); }
                    return true;
                }
                if (outlines[k] != null && c.transform.IsChildOf(outlines[k]))
                {
                    if (selected < 0) { game.UI.Toast("Chạm một mảnh bia trước, rồi chạm vào vết in cùng hình với nó.", 3f); return true; }
                    if (onOutline[selected]) return true;
                    if (selected != k) { game.UI.Toast("Mép vỡ không khớp vết in này — tìm vết cùng hình với mảnh.", 2.5f); game.Sound.Play("fail_soft", 0.5f); return true; }
                    onOutline[k] = true;
                    selected = -1;
                    game.Sound.Play("stone_click", 0.8f);
                    if (rot[k] != 0) game.UI.Toast("Đúng chỗ. Chạm vào mảnh để xoay đến khi nét chữ trùng vết in mờ.", 3f);
                    CheckLock(k);
                    return true;
                }
            }
            return false;
        }

        readonly bool[] onOutline = new bool[Puzzle.Fragments];
        bool IsOnOutline(int k) { return onOutline[k]; }

        void CheckLock(int k)
        {
            if (!onOutline[k] || rot[k] != 0) return;
            set[k] = true;
            game.Sound.Play("stone_thud", 0.7f, 1.2f);
            for (int i = 0; i < Puzzle.Fragments; i++) if (!set[i]) return;
            var r = Rules.AssembleStele(S);
            game.ArResult(r);
            game.StartCoroutine(CloseSoon());
        }

        System.Collections.IEnumerator CloseSoon()
        {
            yield return new WaitForSecondsRealtime(1.6f);
            host.Close();
        }

        // bản 8: the assembly is laid out on a canvas stretched over the pit's rim (it used to lie on the pit floor, half in
        // the shadow of the frame, so the pieces and the outlines were hard to see)
        const float BoardY = 0.195f;
        static Vector3 RowPos(int k, bool lifted) { return new Vector3(-0.38f + k * 0.19f, BoardY + (lifted ? 0.09f : 0.022f), -0.36f); }

        void StartAssembly()
        {
            if (assembling) return;
            assembling = true;
            foreach (var l in layers) if (l != null) l.gameObject.SetActive(false);
            foreach (var s in shards) if (s != null) s.gameObject.SetActive(false);
            var stone = WorldMat(game.Rig, "M_Rock");
            var cloth = WorldMat(game.Rig, "M_Canvas");
            var mark = WorldMat(game.Rig, "M_WoodDark") ?? stone;
            board = Box("Assembly cloth", root, new Vector3(0f, BoardY - 0.005f, 0f), new Vector3(1.06f, 0.01f, 1.06f), cloth, false).transform;
            var rng = new System.Random(S.seed + 77);
            for (int k = 0; k < Puzzle.Fragments; k++)
            {
                // the stele's front in five pieces: two, two, one (the layout of Lê Hạnh's sketch)
                Vector3 slot = new Vector3(k == 4 ? 0f : -0.2f + (k % 2) * 0.4f, BoardY + 0.001f, 0.34f - (k / 2) * 0.22f);
                outlines[k] = MakeImprint(k, slot, mark);
                if (frags[k] == null) frags[k] = MakeFragment(k, stone);
                frags[k].localPosition = RowPos(k, false);
                rot[k] = 1 + rng.Next(3);
            }
            // whatever is built after the scene began has to join the AR layer, or taps never reach it
            SetLayer(root, ArHost.Layer);
            host.SetStatus("Đủ năm mảnh. Chạm một mảnh (nó nhấc lên), rồi chạm vào vết in cùng hình với nó; sau đó chạm vào mảnh để xoay cho nét chữ trùng vết in mờ.");
        }

        public override void Tick(float dt)
        {
            for (int l = 0; l < 3; l++) if (dirty[l]) { masks[l].Apply(); dirty[l] = false; }
            if (!assembling)
            {
                // fragments show through as the soil above them is brushed away
                for (int k = 0; k < Puzzle.Fragments; k++)
                    if (frags[k] != null) foreach (var r in frags[k].GetComponentsInChildren<Renderer>()) r.enabled = Uncovered(FragUv[k], FragLayer[k]) || FragLayer[k] == 0 && MaskAt(0, FragUv[k]) < 0.6f;
                host.SetStatus("Mảnh bia " + ExpeditionState.Count(S.fragments) + "/5 · chải đất bằng cách kéo, chạm để nhặt.");
                return;
            }
            for (int k = 0; k < Puzzle.Fragments; k++)
            {
                if (frags[k] == null) continue;
                Vector3 target = onOutline[k] ? outlines[k].localPosition + new Vector3(0f, 0.018f, 0f) : RowPos(k, selected == k);
                frags[k].localPosition = Vector3.Lerp(frags[k].localPosition, target, 1f - Mathf.Exp(-dt * 10f));
                frags[k].localRotation = Quaternion.Slerp(frags[k].localRotation, Quaternion.Euler(0f, rot[k] * 90f, 0f), 1f - Mathf.Exp(-dt * 10f));
            }
        }

        public override void Dispose()
        {
            foreach (var m in masks) if (m != null) Object.Destroy(m);
        }
    }

    // ====================================================================== AR-5 the stele, face by face
    public class SteleScene : ArScene
    {
        Transform stele;
        readonly Vector3[] faceC = new Vector3[4];
        readonly Vector3[] faceN = new Vector3[4];
        float hold;
        int holdFace = -1;
        bool compact;

        public override string Title { get { return "Bia Lời Hẹn · bốn mặt"; } }
        public override string PlacedName { get { return "bia"; } }
        public override float PhoneScale { get { return compact ? 0.5f : 1f; } }
        public override float DeskScale { get { return 0.55f; } }
        public override string DeskAnchor { get { return "P_DeskStele"; } }
        // bản 8: 2 m (was 2.4) and no further than 2.2: the whole way round the stele the camera stays inside the desk tent
        // (behind the stele it used to be outside the back wall, looking at the canvas)
        public override float DeskDistance { get { return 2.0f; } }
        public override float DeskMinDistance { get { return 1.1f; } }
        public override float DeskMaxDistance { get { return 2.2f; } }
        public override float DeskPitch { get { return 18f; } }
        public override float DeskPivotHeight { get { return 1.2f; } }
        public override string PlaceHint { get { return "Tìm mặt sàn trống để dựng bia (cao khoảng 2 m)."; } }
        public override string StartHint(ArMode m) { return m == ArMode.Phone ? "Đi vòng quanh bia, đứng trước mỗi mặt để dập lại." : "Kéo chuột để đi vòng quanh bia; nhìn thẳng vào mỗi mặt để dập."; }

        protected override void Build()
        {
            var stone = WorldMat(game.Rig, "M_Sandstone");
            stele = new GameObject("Stele").transform;
            stele.SetParent(root, false);
            Box("Base", stele, new Vector3(0f, 0.175f, 0f), new Vector3(1.3f, 0.35f, 0.75f), stone);
            Box("Body", stele, new Vector3(0f, 1.35f, 0f), new Vector3(1.0f, 2.0f, 0.42f), stone);
            Box("Cap", stele, new Vector3(0f, 2.43f, 0f), new Vector3(1.16f, 0.16f, 0.58f), stone);
            string[] ids = { "stele_front", "stele_left", "stele_right", "stele_back" };
            Vector3[] n = { Vector3.back, Vector3.left, Vector3.right, Vector3.forward };
            Vector3[] r = { Vector3.right, Vector3.back, Vector3.forward, Vector3.left };
            float[] w = { 0.4f, 0.17f, 0.17f, 0.4f };
            for (int f = 0; f < 4; f++)
            {
                Vector3 c = new Vector3(0f, 1.35f, 0f) + Vector3.Scale(n[f], new Vector3(0.505f, 0f, 0.215f));
                faceC[f] = c;
                faceN[f] = n[f];
                Write(ids[f] + "_ar", stele, c, n[f], r[f], w[f], 0.85f, Cells(ids[f]), GlyphInk.Carved, 8);
            }
            if (host.Mode == ArMode.Phone) host.AddButton(compact ? "Cỡ thật" : "Thu nhỏ 50%", "zoom_out", () => { compact = !compact; root.parent.localScale = Vector3.one * PhoneScale; });
        }

        public override void Tick(float dt)
        {
            int face = -1;
            for (int f = 0; f < 4; f++)
            {
                Vector3 c = stele.TransformPoint(faceC[f]);
                Vector3 nn = stele.TransformDirection(faceN[f]);
                if (Facing(c, nn, 0.72f, 5f * Mathf.Max(0.5f, host.StageScale))) { face = f; break; }
            }
            if (face != holdFace) { holdFace = face; hold = 0f; }
            string[] names = { "mặt trước", "mặt trái", "mặt phải", "mặt sau" };
            // each face is read once; the back's full meaning comes later through the dictionary (ConfirmSteleBack)
            if (face >= 0 && !S.steleFaces[face])
            {
                hold += dt;
                host.SetHold(hold / 1.2f);
                if (hold >= 1.2f)
                {
                    hold = -2f;
                    var res = Rules.ReadSteleFace(S, face);
                    game.ArResult(res);
                }
            }
            else host.SetHold(0f);
            var sb = new System.Text.StringBuilder();
            for (int f = 0; f < 4; f++) sb.Append(f > 0 ? " · " : "").Append(S.steleFaces[f] ? "✓ " : "· ").Append(names[f]);
            host.SetStatus(sb.ToString());
            if (face >= 0)
            {
                int u;
                string ids = face == 0 ? "stele_front" : face == 1 ? "stele_left" : face == 2 ? "stele_right" : "stele_back";
                host.SetSub(Lexicon.Translate(S, Lexicon.Find(ids).text(S), out u));
            }
            else host.SetSub(null);
        }
    }

    // ====================================================================== 6 the showcase
    public class ShowcaseScene : ArScene
    {
        readonly Transform[] items = new Transform[Puzzle.Artifacts];
        bool dark;
        Light key;

        public override string Title { get { return "Tủ trưng bày hiện vật"; } }
        public override string PlacedName { get { return "tủ trưng bày"; } }
        public override float PhoneScale { get { return 0.8f; } }
        public override float DeskScale { get { return 0.7f; } }
        public override float DeskDistance { get { return 1.6f; } }
        public override float DeskPivotHeight { get { return 0.3f; } }
        public override string StartHint(ArMode m) { return S.ArtifactsFound + "/12 hiện vật. Chạm một hiện vật để xem tên."; }

        static readonly string[] WorldNode = { null, null, null, null, null, null, "I_Artifact6", null, "I_Artifact8", "I_Artifact9", "I_Artifact10", "I_Artifact11" };

        protected override void Build()
        {
            var stone = WorldMat(game.Rig, "M_Sandstone");
            var bronze = WorldMat(game.Rig, "M_Bronze");
            var terra = WorldMat(game.Rig, "M_Terracotta");
            var jade = WorldMat(game.Rig, "M_Jade");
            for (int k = 0; k < Puzzle.Artifacts; k++)
            {
                float a = (k / (float)Puzzle.Artifacts) * 360f * Mathf.Deg2Rad;
                Vector3 p = new Vector3(Mathf.Sin(a) * 0.55f, 0f, Mathf.Cos(a) * 0.55f);
                Box("Plinth" + k, root, p + new Vector3(0f, 0.08f, 0f), new Vector3(0.18f, 0.16f, 0.18f), stone, false);
                if (!S.artifacts[k]) continue;
                Transform t;
                if (WorldNode[k] != null) t = CloneMeshes(game.Rig.Node(WorldNode[k]), root, "Artifact" + k);
                else if (k == 7)
                {
                    t = new GameObject("Artifact7").transform;
                    t.SetParent(root, false);
                    CloneMeshes(game.Rig.Node("I_SealHalf0"), t, "Half0");
                    var h1 = CloneMeshes(game.Rig.Node("I_SealHalf1"), t, "Half1");
                    h1.localRotation = Quaternion.Euler(0f, 0f, 0f);
                }
                else
                {
                    // shrine rewards: small stand-ins for the six keepers' gifts
                    t = new GameObject("Artifact" + k).transform;
                    t.SetParent(root, false);
                    Material m = k == 1 ? terra : k == 2 ? WorldMat(game.Rig, "M_Wood") : k == 4 ? WorldMat(game.Rig, "M_Rock") : k == 5 ? WorldMat(game.Rig, "M_Glass") : bronze;
                    if (k == 2) for (int i = 0; i < 5; i++) Box("Tally", t, new Vector3(-0.06f + i * 0.03f, 0.01f, 0f), new Vector3(0.025f, 0.006f, 0.2f), m, false);
                    else if (k == 3) { Box("Plate", t, new Vector3(0f, 0.01f, 0f), new Vector3(0.18f, 0.02f, 0.18f), m, false); Box("Gnomon", t, new Vector3(0f, 0.06f, 0f), new Vector3(0.01f, 0.1f, 0.12f), m, false); }
                    else Cyl("Body", t, new Vector3(0f, 0.08f, 0f), k == 0 ? 0.11f : 0.07f, k == 0 ? 0.04f : 0.16f, m, false);
                    if (k == 0) t.localRotation = Quaternion.Euler(-80f, 0f, 0f);
                }
                t.localPosition = p + new Vector3(0f, 0.17f, 0f);
                var col = t.gameObject.AddComponent<SphereCollider>();
                col.radius = 0.12f;
                items[k] = t;
            }
            var kg = new GameObject("Showcase Light");
            kg.transform.SetParent(root, false);
            kg.transform.localPosition = new Vector3(0f, 0.9f, 0f);
            key = kg.AddComponent<Light>();
            key.type = LightType.Point;
            key.range = 3f;
            key.intensity = 1.6f;
            key.color = new Color(1f, 0.85f, 0.65f);
            key.cullingMask = 1 << ArHost.Layer;
            host.AddButton("Tắt đèn", "night", ToggleDark);
            host.AddButton("Chụp ảnh", "camera", Photo);
            if (S.artifacts[7]) game.ArResult(Rules.Secret(S, 2));
        }

        void ToggleDark()
        {
            dark = !dark;
            key.intensity = dark ? 0.05f : 1.6f;
            if (host.DeskLamp != null) host.DeskLamp.intensity = dark ? 0.03f : 1.3f;
            host.SetButton("Tắt đèn", true, dark ? "Bật đèn" : "Tắt đèn");
            if (dark && S.artifacts[0])
            {
                // the star mask's inlay keeps the light it drank by day
                foreach (var r in items[0].GetComponentsInChildren<Renderer>())
                {
                    var b = new MaterialPropertyBlock();
                    r.GetPropertyBlock(b);
                    b.SetFloat("_Glow", 1.4f);
                    r.SetPropertyBlock(b);
                }
                game.ArResult(Rules.Secret(S, 3));
            }
        }

        bool shooting;

        void Photo()
        {
            if (shooting) return;
            shooting = true;
            host.StartCoroutine(PhotoCo());
        }

        /// <summary>Reads the finished frame (overlay hidden for that frame) and saves it as a PNG in the game's data folder.</summary>
        System.Collections.IEnumerator PhotoCo()
        {
            host.SetOverlayVisible(false);
            yield return new WaitForEndOfFrame();
            int w = Screen.width, h = Screen.height;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply(false);
            host.SetOverlayVisible(true);
            game.Sound.Play("camera_shutter", 0.9f);
            byte[] png = tex.EncodeToPNG();
            Object.Destroy(tex);
            string path = System.IO.Path.Combine(Application.persistentDataPath, "aster_" + System.DateTime.Now.ToString("yyyyMMdd_HHmmss") + ".png");
            try
            {
                System.IO.File.WriteAllBytes(path, png);
                host.SetSub("Đã lưu ảnh tủ trưng bày (" + System.IO.Path.GetFileName(path) + ").");
            }
            catch (System.Exception e) { host.SetSub("Không lưu được ảnh: " + e.Message); }
            if (S.artifacts[10] && items[10] != null && host.Cam != null)
            {
                Vector3 v = host.Cam.WorldToViewportPoint(items[10].position);
                if (v.z > 0f && v.x > 0.1f && v.x < 0.9f && v.y > 0.1f && v.y < 0.9f) game.ArResult(Rules.Secret(S, 4));
            }
            shooting = false;
        }

        public override bool OnTap(Ray ray)
        {
            var c = Hit(ray);
            if (c == null) return false;
            for (int k = 0; k < Puzzle.Artifacts; k++)
                if (items[k] != null && c.transform.IsChildOf(items[k])) { host.SetStatus(Puzzle.ArtifactNames[k]); game.Sound.Play("ui_select", 0.6f); return true; }
            return false;
        }

        public override void Tick(float dt)
        {
            for (int k = 0; k < Puzzle.Artifacts; k++) if (items[k] != null) items[k].localRotation = Quaternion.Euler(k == 0 ? -80f : 0f, Time.unscaledTime * 12f + k * 30f, 0f);
        }
    }

    /// <summary>AR-0 · the survey team's site model: the miniature of the whole precinct (the same model the sanctuary
    /// diorama is cut from) set on a real table, with a pin on every area. The pin of the current objective glows and
    /// bobs; tapping a pin says what is there and what to do. Opens from the journal map from the first minute, so the
    /// phone is in use right away without any printed card or other device.</summary>
    public class SiteScene : ArScene
    {
        struct Pin { public string name, what; public float x, y; public Transform t; public TextMesh label; public Renderer head; public Vector3 baseScale; }
        readonly List<Pin> pins = new List<Pin>();
        Transform mini;
        int goal = -1;
        MaterialPropertyBlock block;

        public override string Title { get { return "Mô hình khu di tích"; } }
        public override string PlacedName { get { return "mô hình khu di tích"; } }
        public override float PhoneScale { get { return 0.32f; } }
        public override float DeskScale { get { return 0.42f; } }
        public override float DeskDistance { get { return 1.5f; } }
        public override float DeskPivotHeight { get { return 0.2f; } }
        public override string StartHint(ArMode m) { return "Mô hình khảo sát của đoàn. Điểm sáng vàng là nơi cần đến tiếp theo. Chạm vào một ghim để xem khu đó có gì."; }

        internal static readonly string[] Names = { "Trại khảo sát", "Cổng nam", "Sân · hồ thiêng", "Đền ánh sáng", "Vườn tây", "Thềm thủy công", "Xưởng cơ khí", "Điện thờ", "Đài thiên văn", "Rừng cổ thụ" };
        internal static readonly float[] X = { 0f, 0f, 0f, -14.5f, -13.5f, 26f, 13f, 0f, 30.5f, -24f };
        internal static readonly float[] Y = { -30f, -18.6f, -5f, -2f, 16f, 12f, 14.6f, 19.4f, 31f, 16f };
        static readonly string[] What =
        {
            "Lều, bàn và đồ của đoàn khảo sát: nhật ký, đèn pin, giấy dập. Bảng dập của Lê Hạnh dạy bốn chữ đầu.",
            "Cổng ba vòng đá. Thứ tự ký hiệu nằm ở mặt sau đĩa đá cổ trên bệ cạnh bậc cổng.",
            "Sân lát đá và hồ thiêng cạn nước. Ban đêm, mặt hồ phản chiếu một vòng chữ.",
            "Gian có hàng cột phía tây sân: khe mái, ba gương đồng và bia mặt trời.",
            "Khu vườn sau đền ánh sáng; cửa ngách ở tường tây dẫn ra rừng.",
            "Bể nguồn, van, năm đoạn kênh xoay và ngã ba chia nước về guồng và bể lắng.",
            "Bảng bánh răng hai cấp nối guồng nước với điện thờ.",
            "Sa bàn và ba bánh van đưa nước về hồ thiêng. Bên dưới là phòng bia.",
            "Trên vách đá sau thác nước, lên bằng cầu thang xoắn.",
            "Ngoài cửa ngách tường tây: lối mòn có ba ngã rẽ tới cây có cầu thang xoắn.",
        };

        protected override void Build()
        {
            block = new MaterialPropertyBlock();
            var src = game.Rig.Node("ENV_Diorama");
            mini = CloneMeshes(src, root, "Site", false);
            var b = LocalBounds(mini);
            mini.localPosition = -new Vector3(b.center.x, b.min.y, b.center.z);
            float top = b.max.y - b.min.y;
            float k = 1f / Mathf.Max(0.05f, host.StageScale);
            Vector3 dio = game.Rig.BlenderPoint(game.Rig.Pos("I_Diorama"));
            var bronze = WorldMat(game.Rig, "M_Bronze");
            var lumen = WorldMat(game.Rig, "M_Lumen");
            var font = UIKit.Bold != null ? UIKit.Bold : UIKit.Body;
            for (int i = 0; i < Names.Length; i++)
            {
                if (i == 8 && !S.fallStopped) continue;          // areas not reachable yet stay off the model
                if (i == 9 && !S.lumenDone) continue;
                Vector3 site = game.Rig.FromBlender(dio.x + (X[i] - 2.6f) / 22f, dio.y + (Y[i] + 1.8f) / 22f, dio.z);
                Vector3 local = src != null ? Quaternion.Inverse(src.rotation) * (site - src.position) : Vector3.zero;
                Vector3 at = mini.localPosition + local;
                var pin = new GameObject("Pin " + Names[i]).transform;
                pin.SetParent(root, false);
                pin.localPosition = new Vector3(at.x, top, at.z);
                Cyl("Pole", pin, new Vector3(0f, 0.03f * k, 0f), 0.0025f * k, 0.06f * k, bronze, false);
                var head = Cyl("Head", pin, new Vector3(0f, 0.065f * k, 0f), 0.012f * k, 0.012f * k, lumen != null ? lumen : bronze, true);
                head.name = "Pin" + i;
                var lg = new GameObject("Label");
                lg.transform.SetParent(pin, false);
                lg.transform.localPosition = new Vector3(0f, 0.09f * k, 0f);
                var tm = lg.AddComponent<TextMesh>();
                tm.text = Names[i];
                tm.font = font;
                tm.fontSize = 48;
                tm.characterSize = 0.0022f * k;
                tm.anchor = TextAnchor.LowerCenter;
                tm.alignment = TextAlignment.Center;
                tm.color = new Color(0.95f, 0.9f, 0.78f);
                if (font != null) lg.GetComponent<MeshRenderer>().sharedMaterial = font.material;
                pins.Add(new Pin { name = Names[i], what = What[i], x = X[i], y = Y[i], t = pin, label = tm, head = head.GetComponent<Renderer>(), baseScale = head.transform.localScale });
            }
            goal = GoalPin();
        }

        int GoalPin()
        {
            int want;
            switch (Guide.CurrentStage(S))
            {
                case Stage.Camp: case Stage.RubBoard: case Stage.Torch: want = 0; break;
                case Stage.Disc: case Stage.Clue: case Stage.Gate: want = 1; break;
                case Stage.Light: want = 3; break;
                case Stage.Handle: case Stage.Valve: case Stage.Network: case Stage.UvLines: case Stage.FallGate: case Stage.Eyes: want = 5; break;
                case Stage.Gears: case Stage.Machine: case Stage.Drawer: want = 6; break;
                case Stage.Diorama: case Stage.MainValves: case Stage.Rest: case Stage.Dig: case Stage.Stele: case Stage.Ritual: want = 7; break;
                case Stage.Lumen: case Stage.Sluice: want = 4; break;
                case Stage.Forest: case Stage.UvLens: want = 9; break;
                case Stage.Observatory: want = 8; break;
                case Stage.Ring: case Stage.Cistern: case Stage.Tablets: want = 2; break;
                default: want = -1; break;
            }
            for (int i = 0; i < pins.Count; i++) if (want >= 0 && pins[i].name == Names[want]) return i;
            return -1;
        }

        static Bounds LocalBounds(Transform t)
        {
            bool first = true;
            var b = new Bounds();
            foreach (var mf in t.GetComponentsInChildren<MeshFilter>())
            {
                var mb = mf.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 c = mb.center + Vector3.Scale(mb.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    Vector3 p = t.InverseTransformPoint(mf.transform.TransformPoint(c));
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; } else b.Encapsulate(p);
                }
            }
            return b;
        }

        public override bool OnTap(Ray ray)
        {
            var c = Hit(ray);
            if (c == null) return false;
            for (int i = 0; i < pins.Count; i++)
                if (c.transform.parent == pins[i].t)
                {
                    host.SetStatus(pins[i].name + ": " + pins[i].what + (i == goal ? " — Đây là nơi cần đến tiếp theo." : ""));
                    game.Sound.Play("ui_select", 0.6f);
                    return true;
                }
            return false;
        }

        public override void Tick(float dt)
        {
            Vector3 cam = CamPos;
            float t = Time.unscaledTime;
            for (int i = 0; i < pins.Count; i++)
            {
                var p = pins[i];
                // labels always face the viewer
                Vector3 d = p.label.transform.position - cam;
                if (d.sqrMagnitude > 1e-6f) p.label.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
                bool isGoal = i == goal;
                float pulse = isGoal ? 0.5f + 0.5f * Mathf.Sin(t * 4f) : 0f;
                p.head.transform.localScale = p.baseScale * (isGoal ? 1.3f + 0.25f * pulse : 1f);
                p.label.color = isGoal ? Color.Lerp(new Color(0.95f, 0.78f, 0.4f), Color.white, pulse * 0.4f) : new Color(0.95f, 0.9f, 0.78f, 0.85f);
                p.head.GetPropertyBlock(block);
                block.SetFloat("_Glow", isGoal ? 1.2f + pulse * 1.5f : 0.25f);
                block.SetColor("_Color", isGoal ? new Color(1f, 0.82f, 0.4f) : new Color(0.7f, 0.9f, 0.8f));
                p.head.SetPropertyBlock(block);
            }
        }
    }
}

