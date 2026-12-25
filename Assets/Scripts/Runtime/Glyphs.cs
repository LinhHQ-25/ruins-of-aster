// Ruins of Aster — writes the Aster script onto the world: every inscription is laid out from Core.Lexicon on the G_ panel
// empties exported by Blender (so New Game+ meaning permutations and seeded answers always match what the player reads),
// plus the ring stones, the forest posts, the gear teeth counts, the restored stele and the shadow wall.
// Carved and bronze glyphs are lit decals with the engraving normal map, paper rubbings are charcoal, UV ink glows only
// inside the cone of the violet torch, and the pool reflection shimmers under the moon.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public enum GlyphInk { Carved, Bronze, Paper, Uv, Moon, Shadow }

    public static class GlyphAtlas
    {
        public const int Grid = 8;
        public const int Separator = -1;
        public const int CellBar = 28;          // digit 4 (horizontal bar): turned upright it is the separator mark

        /// <summary>UV rectangle of an atlas cell (cells run left→right, top→bottom; v grows upward in Unity).</summary>
        public static Rect Cell(int cell)
        {
            int col = cell % Grid, row = cell / Grid;
            float s = 1f / Grid;
            return new Rect(col * s, 1f - (row + 1) * s, s, s);
        }

        public static List<int> Cells(ExpeditionState s, List<Sym> text)
        {
            var r = new List<int>();
            foreach (var y in text) r.Add(Lexicon.Cell(s, y));
            return r;
        }

        public static Material Material(GlyphInk ink)
        {
            string n = ink == GlyphInk.Carved ? "GlyphCarved" : ink == GlyphInk.Bronze ? "GlyphBronze" : ink == GlyphInk.Paper ? "GlyphPaper" :
                       ink == GlyphInk.Uv ? "GlyphUv" : ink == GlyphInk.Moon ? "GlyphMoon" : "GlyphShadow";
            Material m;
            if (cache.TryGetValue(n, out m) && m != null) return m;
            m = Resources.Load<Material>("FX/" + n);
            if (m == null)
            {
                Debug.LogWarning("ASTER: Resources/FX/" + n + ".mat missing - glyphs use a plain transparent fallback.");
                var sh = Shader.Find("Legacy Shaders/Transparent/Diffuse");
                m = new Material(sh) { name = n + " (fallback)" };
                m.mainTexture = Resources.Load<Texture2D>("FX/T_Glyphs_A");
                m.color = ink == GlyphInk.Uv ? new Color(0.6f, 0.4f, 1f, 0.9f) : ink == GlyphInk.Moon ? new Color(0.8f, 0.9f, 1f, 0.8f) : new Color(0.15f, 0.12f, 0.1f, 0.9f);
            }
            cache[n] = m;
            return m;
        }

        static readonly Dictionary<string, Material> cache = new Dictionary<string, Material>();
    }

    /// <summary>One block of glyph quads in a panel frame. The mesh lives in the frame's parent so it rides with moving parts.</summary>
    public class GlyphPlate : MonoBehaviour
    {
        public string Id;
        public GlyphInk Ink;
        public float Reveal { get; private set; } = 1f;
        bool hidden;

        /// <summary>Hidden with the object it is written on (a gear in the satchel, the stele before it is restored).</summary>
        public void SetHidden(bool h) { hidden = h; Apply(); }
        float revealTarget = 1f, revealSpeed = 1f;
        MeshRenderer mr;
        MaterialPropertyBlock block;
        static readonly int RevealId = Shader.PropertyToID("_Reveal");

        public struct Placed
        {
            public int cell;          // atlas cell, or GlyphAtlas.Separator
            public Vector3 centre;    // world
            public float size;        // metres (edge of the square cell)
            public bool flipV;        // upside down (the pool reflection)
        }

        /// <summary>Lays out the cells in rows inside the frame (largest glyph size that fits), centred.</summary>
        public static List<Placed> Layout(GlyphFrame f, List<int> cells, float fill = 0.92f, int maxRows = 4)
        {
            var list = new List<Placed>();
            if (cells == null || cells.Count == 0) return list;
            float W = f.halfW * 2f * fill, H = f.halfH * 2f * fill;
            // widths in "cell units": a separator takes less room
            var w = new List<float>();
            foreach (int c in cells) w.Add(c == GlyphAtlas.Separator ? 0.5f : 1f);
            float best = 0f;
            List<List<int>> bestRows = null;
            for (int rows = 1; rows <= maxRows; rows++)
            {
                // greedy split into `rows` rows of about equal width, never starting a row with a separator
                float total = 0f;
                foreach (float x in w) total += x;
                float per = total / rows;
                var split = new List<List<int>>();
                var cur = new List<int>();
                float acc = 0f;
                for (int i = 0; i < cells.Count; i++)
                {
                    if (cur.Count == 0 && cells[i] == GlyphAtlas.Separator && split.Count > 0) continue;
                    cur.Add(i);
                    acc += w[i];
                    if (acc >= per - 0.01f && split.Count < rows - 1) { split.Add(cur); cur = new List<int>(); acc = 0f; }
                }
                if (cur.Count > 0) split.Add(cur);
                float widest = 0f;
                foreach (var row in split)
                {
                    float rw = 0f;
                    foreach (int i in row) rw += w[i];
                    // a trailing separator does not count
                    if (row.Count > 0 && cells[row[row.Count - 1]] == GlyphAtlas.Separator) rw -= 0.5f;
                    widest = Mathf.Max(widest, rw);
                }
                float s = Mathf.Min(W / Mathf.Max(1f, widest * 1.08f), H / (split.Count * 1.18f));
                if (s > best * 1.04f) { best = s; bestRows = split; }
            }
            if (bestRows == null) return list;
            float pitchY = best * 1.18f;
            float y0 = (bestRows.Count - 1) * pitchY * 0.5f;
            for (int r = 0; r < bestRows.Count; r++)
            {
                var row = bestRows[r];
                float rw = 0f;
                foreach (int i in row) rw += w[i] * best * 1.08f;
                if (row.Count > 0 && cells[row[row.Count - 1]] == GlyphAtlas.Separator) rw -= 0.5f * best * 1.08f;
                float x = -rw * 0.5f;
                float y = y0 - r * pitchY;
                foreach (int i in row)
                {
                    float cw = w[i] * best * 1.08f;
                    if (!(cells[i] == GlyphAtlas.Separator && i == row[row.Count - 1]))
                        list.Add(new Placed { cell = cells[i], centre = f.c + f.r * (x + cw * 0.5f) + f.u * y, size = best });
                    x += cw;
                }
            }
            return list;
        }

        /// <summary>Builds the quads (world placements) into a mesh parented to `parent`.</summary>
        public static GlyphPlate Create(string id, Transform parent, Vector3 normal, Vector3 right, List<Placed> placed, GlyphInk ink, float lift = 0.003f)
        {
            var go = new GameObject("Glyphs " + id);
            go.layer = 0;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = Vector3.zero;
            go.transform.localRotation = Quaternion.identity;
            go.transform.localScale = Vector3.one;
            var plate = go.AddComponent<GlyphPlate>();
            plate.Id = id;
            plate.Ink = ink;
            var mf = go.AddComponent<MeshFilter>();
            plate.mr = go.AddComponent<MeshRenderer>();
            plate.mr.sharedMaterial = GlyphAtlas.Material(ink);
            plate.mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            plate.mr.receiveShadows = ink == GlyphInk.Carved || ink == GlyphInk.Bronze || ink == GlyphInk.Shadow;
            plate.block = new MaterialPropertyBlock();
            mf.sharedMesh = BuildMesh(go.transform, normal, right, placed, lift);
            plate.Apply();
            return plate;
        }

        static Mesh BuildMesh(Transform t, Vector3 n, Vector3 r, List<Placed> placed, float lift)
        {
            n = n.normalized;
            r = (r - n * Vector3.Dot(r, n)).normalized;
            Vector3 u = Vector3.Cross(n, r);
            // keep the glyphs upright for a reader facing the panel: up = n × r points up when r is the reader's right
            if (Vector3.Dot(Vector3.Cross(r, u), n) > 0f) u = -u;
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var nr = new List<Vector3>();
            var tg = new List<Vector4>();
            var tri = new List<int>();
            Vector3 ln = t.InverseTransformDirection(n);
            Vector3 lr = t.InverseTransformDirection(r);
            foreach (var p in placed)
            {
                float h = p.size * 0.5f;
                int cell = p.cell == GlyphAtlas.Separator ? GlyphAtlas.CellBar : p.cell;
                Vector3 rr = r, uu = u;
                float sx = h, sy = h;
                if (p.cell == GlyphAtlas.Separator)
                {
                    // the bar turned upright and made smaller: a word divider, never mistaken for a digit
                    rr = u; uu = -r; sx = h * 0.55f; sy = h * 0.55f;
                }
                if (p.flipV) uu = -uu;
                Rect c = GlyphAtlas.Cell(cell);
                // a hair inside the cell so mip levels never bleed the neighbours in
                float e = c.width * 0.02f;
                Vector3 o = p.centre + n * lift;
                int k = v.Count;
                v.Add(t.InverseTransformPoint(o - rr * sx - uu * sy));
                v.Add(t.InverseTransformPoint(o + rr * sx - uu * sy));
                v.Add(t.InverseTransformPoint(o + rr * sx + uu * sy));
                v.Add(t.InverseTransformPoint(o - rr * sx + uu * sy));
                uv.Add(new Vector2(c.xMin + e, c.yMin + e)); uv.Add(new Vector2(c.xMax - e, c.yMin + e));
                uv.Add(new Vector2(c.xMax - e, c.yMax - e)); uv.Add(new Vector2(c.xMin + e, c.yMax - e));
                Vector3 lrr = t.InverseTransformDirection(rr);
                for (int i = 0; i < 4; i++) { nr.Add(ln); tg.Add(new Vector4(lrr.x, lrr.y, lrr.z, 1f)); }
                // wind so the front face looks along n (Unity: front = Cross(b - a, c - a) toward the viewer)
                Vector3 fn = Vector3.Cross(v[k + 1] - v[k], v[k + 2] - v[k]);
                if (Vector3.Dot(fn, ln) >= 0f) { tri.Add(k); tri.Add(k + 1); tri.Add(k + 2); tri.Add(k); tri.Add(k + 2); tri.Add(k + 3); }
                else { tri.Add(k); tri.Add(k + 2); tri.Add(k + 1); tri.Add(k); tri.Add(k + 3); tri.Add(k + 2); }
            }
            var m = new Mesh { name = "Glyphs" };
            m.SetVertices(v);
            m.SetUVs(0, uv);
            m.SetNormals(nr);
            m.SetTangents(tg);
            m.SetTriangles(tri, 0);
            m.RecalculateBounds();
            return m;
        }

        public void SetReveal(float target, float seconds, bool instant = false)
        {
            revealTarget = Mathf.Clamp01(target);
            revealSpeed = 1f / Mathf.Max(0.01f, seconds);
            if (instant) { Reveal = revealTarget; Apply(); }
        }

        void Update()
        {
            if (Mathf.Approximately(Reveal, revealTarget)) return;
            Reveal = Mathf.MoveTowards(Reveal, revealTarget, Time.deltaTime * revealSpeed);
            Apply();
        }

        void Apply()
        {
            if (mr == null) mr = GetComponent<MeshRenderer>();
            if (mr == null) return;
            if (block == null) block = new MaterialPropertyBlock();
            mr.enabled = Reveal > 0.001f && !hidden;
            mr.GetPropertyBlock(block);
            block.SetFloat(RevealId, Reveal);
            mr.SetPropertyBlock(block);
        }
    }

    /// <summary>Owns every glyph plate in the world and keeps their visibility in step with the story.</summary>
    public class GlyphSystem : MonoBehaviour
    {
        WorldRig rig;
        readonly Dictionary<string, GlyphPlate> plates = new Dictionary<string, GlyphPlate>();
        readonly List<GameObject> built = new List<GameObject>();
        int builtSeed = int.MinValue;
        bool builtPlus;

        public void Init(WorldRig r) { rig = r; }

        public GlyphPlate Plate(string id)
        {
            GlyphPlate p;
            return plates.TryGetValue(id, out p) ? p : null;
        }

        /// <summary>(Re)writes everything that depends on the save's seed and meaning permutation.</summary>
        public void Build(ExpeditionState s)
        {
            if (rig == null) return;
            if (builtSeed == s.seed && builtPlus == s.newGamePlus && plates.Count > 0) return;
            foreach (var g in built) if (g != null) Destroy(g);
            built.Clear();
            plates.Clear();
            builtSeed = s.seed;
            builtPlus = s.newGamePlus;
            // ---- the inscriptions of the lexicon
            foreach (var ins in Lexicon.All)
            {
                if (ins.ink == Ink.Ar && !ins.id.StartsWith("stele_")) continue;
                GlyphFrame f;
                if (!rig.Glyph(ins.anchor, out f)) continue;
                var cells = GlyphAtlas.Cells(s, ins.text(s));
                GlyphInk ink;
                switch (ins.ink)
                {
                    case Ink.Uv: ink = GlyphInk.Uv; break;
                    case Ink.Paper: ink = GlyphInk.Paper; break;
                    case Ink.Reflection: ink = GlyphInk.Moon; break;
                    default: ink = ins.id == "drawer_plate" ? GlyphInk.Bronze : GlyphInk.Carved; break;
                }
                List<GlyphPlate.Placed> placed;
                if (ins.id == "pool_ring") placed = RingRow(f, cells, true);
                else placed = GlyphPlate.Layout(f, cells, ins.ink == Ink.Paper ? 0.8f : 0.9f, ins.id.StartsWith("stele_") ? 8 : 4);
                Add(ins.id, f, placed, ink);
            }
            // ---- the sentence carved under the pool lintel (nobody sees it directly; the moon shows its reflection)
            GlyphFrame lf;
            if (rig.Glyph("G_PoolRing", out lf))
            {
                var cells = new List<int>();
                foreach (int w in Puzzle.RingWords) cells.Add(Lexicon.GlyphFor(s, w));
                Add("pool_lintel", lf, RingRow(lf, cells, false), GlyphInk.Carved);
            }
            // ---- eight faces on each rim stone
            for (int i = 0; i < Puzzle.RingStones; i++) BuildRingStone(s, i);
            // ---- direction words on the forest posts
            for (int j = 0; j < 3; j++)
                for (int w = 16; w < 20; w++)
                {
                    GlyphFrame f;
                    if (!rig.Glyph("G_Word" + w + "_J" + j, out f)) continue;
                    Add("post" + j + "_" + w, f, GlyphPlate.Layout(f, new List<int> { Lexicon.GlyphFor(s, w) }, 0.86f, 1), GlyphInk.Carved);
                }
            // ---- weir labels: which branch each board feeds
            for (int k = 0; k < 2; k++)
            {
                GlyphFrame f;
                if (!rig.Glyph("G_WeirLabel" + k, out f)) continue;
                int pict = Lexicon.Words + Lexicon.Digits + (k == 0 ? Lexicon.PWheel : Lexicon.PBasin);
                Add("weir" + k, f, GlyphPlate.Layout(f, new List<int> { pict }, 0.9f, 1), GlyphInk.Bronze);
            }
            // ---- the shadow room wall (appears when the three statues cast the sentence)
            GlyphFrame sf;
            if (rig.Glyph("G_Shrine3Wall", out sf))
            {
                var cells = new List<int> { Lexicon.GlyphFor(s, 15), Lexicon.GlyphFor(s, 10), Lexicon.GlyphFor(s, 21) };
                Add("shadow_wall", sf, GlyphPlate.Layout(sf, cells, 0.8f, 1), GlyphInk.Shadow);
            }
            // ---- tooth counts on the six gears (Aster digits around the hub, on both faces)
            for (int g = 0; g < Puzzle.GearCount; g++) BuildGearDigits("I_Gear" + g, g);
        }

        void Add(string id, GlyphFrame f, List<GlyphPlate.Placed> placed, GlyphInk ink)
        {
            if (placed == null || placed.Count == 0) return;
            var p = GlyphPlate.Create(id, f.parent != null ? f.parent : rig.Root, f.n, f.r, placed, ink);
            plates[id] = p;
            built.Add(p.gameObject);
        }

        /// <summary>One glyph per rim stone, centred on that stone's x (projected on the panel's writing axis).</summary>
        List<GlyphPlate.Placed> RingRow(GlyphFrame f, List<int> cells, bool flip)
        {
            var list = new List<GlyphPlate.Placed>();
            float size = Mathf.Min(f.halfH * 2f * 0.82f, 0.62f);
            for (int i = 0; i < cells.Count && i < Puzzle.RingStones; i++)
            {
                var stone = rig.Node("I_Ring" + i);
                Vector3 c = f.c;
                if (stone != null) c = f.c + f.r * Vector3.Dot(stone.position - f.c, f.r);
                list.Add(new GlyphPlate.Placed { cell = cells[i], centre = c, size = size, flipV = flip });
            }
            return list;
        }

        /// <summary>Face k of rim stone i carries RingFaces[i][k]; it is the face that turns to the reader at step k, so it is
        /// placed where the anchor's face sits after turning the drum back by k steps.</summary>
        void BuildRingStone(ExpeditionState s, int i)
        {
            GlyphFrame f;
            if (!rig.Glyph("G_Ring" + i, out f)) return;
            var drum = rig.GetMover("A_RingStone" + i);
            if (drum == null) return;
            Vector3 axis = drum.transform.parent != null ? drum.transform.parent.TransformDirection(drum.AxisLocal) : drum.AxisLocal;
            Vector3 pivot = drum.transform.position;
            // rotations about one axis commute: face k sits k steps "behind" the anchor's face in whatever pose the drum is now
            for (int k = 0; k < 8; k++)
            {
                Quaternion q = Quaternion.AngleAxis(-k * drum.Amount, axis);
                var one = new List<GlyphPlate.Placed> { new GlyphPlate.Placed { cell = Lexicon.GlyphFor(s, Puzzle.RingFaces[i][k]), centre = pivot + q * (f.c - pivot), size = f.halfH * 1.8f } };
                var p = GlyphPlate.Create("ring" + i + "_" + k, drum.transform, q * f.n, q * f.r, one, GlyphInk.Carved, 0.002f);
                built.Add(p.gameObject);
            }
        }

        void BuildGearDigits(string node, int gear)
        {
            var t = rig.Node(node);
            if (t == null) return;
            var mf = t.GetComponentInChildren<MeshFilter>();
            if (mf == null || mf.sharedMesh == null) return;
            // the pickup lies flat: its axis is world up, its hub at the pivot
            float r = Puzzle.GearTeeth[gear] * 0.04f * 0.5f;
            float thick = Puzzle.GearTeeth[gear] >= 24 ? 0.07f : 0.062f;
            var digits = Lexicon.Octal(Puzzle.GearTeeth[gear]);
            var cells = new List<int>();
            foreach (int d in digits) cells.Add(Lexicon.Words + d);
            Vector3 up = Vector3.up;
            Vector3 right = Vector3.ProjectOnPlane(t.forward, up).normalized;
            if (right.sqrMagnitude < 0.01f) right = Vector3.right;
            var f = new GlyphFrame { c = t.position + up * (thick * 0.5f + 0.002f) + Vector3.Cross(up, right) * (r * 0.55f), n = up, r = right,
                                     u = Vector3.Cross(up, right), halfW = r * 0.42f, halfH = r * 0.16f, parent = t };
            var p = GlyphPlate.Create("gear" + gear, t, f.n, f.r, GlyphPlate.Layout(f, cells, 0.95f, 1), GlyphInk.Bronze, 0.001f);
            plates["gear" + gear] = p;
            built.Add(p.gameObject);
        }

        /// <summary>Visibility of the plates that depend on the story (instant on load, eased otherwise).</summary>
        public void Sync(ExpeditionState s, bool instant)
        {
            foreach (var ins in Lexicon.All)
            {
                var p = Plate(ins.id);
                if (p == null) continue;
                float target = 1f;
                if (ins.ink == Ink.Carved && ins.chapter >= 2 && s.chapter < 2) target = 0.1f;      // still under moss and vines
                if (ins.ink == Ink.Reflection) target = s.moonOnPool && s.Night && !s.poolDrained ? 1f : 0f;
                if (ins.id.StartsWith("stele_")) target = s.steleRestored ? 1f : 0f;
                p.SetReveal(target, ins.ink == Ink.Reflection ? 3.5f : 1.5f, instant);
            }
            for (int j = 0; j < 3; j++)
                for (int w = 16; w < 20; w++)
                {
                    var p = Plate("post" + j + "_" + w);
                    if (p != null) p.SetReveal(s.chapter >= 2 ? 1f : 0.25f, 2f, instant);
                }
            var sh = Plate("shadow_wall");
            if (sh != null) sh.SetReveal(s.shrineDone[3] ? 1f : 0f, 2.5f, instant);
        }
    }
}
