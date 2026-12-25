// Ruins of Aster — signs of a site left alone for a long time (bản 8): cobwebs strung across the corners of walls and
// ceilings, a few spiders on them (one now and then lets itself down on a thread), and single dead leaves scattered over
// the floors, a few more of them where the wind leaves them against the walls.
//
// Nothing is hand-placed: at start the level's collision boxes are probed on a grid. Every floor found (the court, the
// halls, the cistern under them) is searched for inner corners (two walls meeting at about a right angle); upper corners
// get webs (under a ceiling when there is one); leaves are dropped one by one on the floors found. Spots near anything the
// player uses are left clear. All webs are one mesh, all leaves one mesh (two draw calls); textures are drawn in code.
// Phones get fewer.
using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    public class RuinDressing : MonoBehaviour
    {
        struct Floor { public Vector3 p; public float wall; }   // wall: distance to the nearest wall (9 = none close)

        struct Corner
        {
            public Vector3 k;            // corner point on the floor (x, z of the wall meeting; y = floor)
            public Vector3 n1, n2;        // wall normals (horizontal, into the room)
            public float ceiling;         // ceiling height above the floor (0 = open sky)
        }

        Material webMat, leafMat, spiderMat, threadMat;
        readonly List<SpiderLife> spiders = new List<SpiderLife>();
        System.Random rng;

        public void Init(WorldRig rig, bool mobile)
        {
            StartCoroutine(Build(rig, mobile));
        }

        // spread over the first frames (a few milliseconds each) so the probing never stalls the start of the game
        System.Collections.IEnumerator Build(WorldRig rig, bool mobile)
        {
            yield return null;
            rng = new System.Random(20261203);
            Physics.SyncTransforms();                    // the collision boxes were only just added
            var cols = new List<Collider>();
            Bounds area = new Bounds();
            bool any = false;
            foreach (var kv in rig.All())
            {
                if (!kv.Key.StartsWith("COL_", System.StringComparison.Ordinal) || kv.Key == "COL_Terrain") continue;
                var c = kv.Value.GetComponent<BoxCollider>();
                if (c == null) continue;
                cols.Add(c);
                if (!any) { area = c.bounds; any = true; } else area.Encapsulate(c.bounds);
            }
            if (!any) yield break;
            area.Expand(new Vector3(1f, 0f, 1f));

            var corners = new List<Corner>();
            var walls = new List<Corner>();               // single walls
            var floors = new List<Floor>();
            var probe = FindCorners(area, mobile ? 1.3f : 1.0f, corners, walls, floors);
            while (probe.MoveNext()) yield return null;

            Shader decal = Shader.Find("Aster/Decal");
            if (decal == null) decal = Shader.Find("Legacy Shaders/Transparent/Diffuse");
            if (decal == null) yield break;
            webMat = new Material(decal) { name = "Cobweb", color = new Color(0.92f, 0.9f, 0.86f, 0.72f) };
            webMat.SetFloat("_Wrap", 0.65f);                 // old silk, softly lit (no black undersides)
            webMat.mainTexture = WebTexture(mobile ? 256 : 512);
            Shader leafShader = Shader.Find("Aster/Leaf");
            if (leafShader == null) leafShader = Shader.Find("Legacy Shaders/Transparent/Cutout/Diffuse");
            leafMat = new Material(leafShader) { name = "Dead Leaves", color = Color.white };
            leafMat.mainTexture = LeafTexture(mobile ? 256 : 512);
            leafMat.SetFloat("_Cutoff", 0.45f);
            spiderMat = new Material(decal) { name = "Spider", color = new Color(0.07f, 0.06f, 0.05f, 1f) };
            spiderMat.SetFloat("_Wrap", 0.2f);
            spiderMat.renderQueue = 2990;
            threadMat = new Material(decal) { name = "Spider Thread", color = new Color(0.92f, 0.92f, 0.9f, 0.55f) };

            // the expedition's own camp (pitched a few days ago) stays clean
            Bounds camp = new Bounds();
            var campNode = rig.Node("PROP_Camp");
            if (campNode != null)
            {
                bool first = true;
                foreach (var r in campNode.GetComponentsInChildren<Renderer>(true))
                {
                    if (first) { camp = r.bounds; first = false; } else camp.Encapsulate(r.bounds);
                }
                if (!first) camp.Expand(new Vector3(1.5f, 4f, 1.5f));
            }
            BuildWebs(corners, walls, cols, camp, mobile ? 90 : 200, mobile ? 6 : 14);
            var leaves = BuildLeaves(floors, step: mobile ? 1.3f : 1.0f, max: mobile ? 700 : 1800);
            while (leaves.MoveNext()) yield return null;
        }

        void Update()
        {
            // once the site lives again (after the dawn ritual) the webs thin out a little
            float ruin = Mathf.Clamp01(Shader.GetGlobalFloat("_AsterRuin"));
            if (webMat != null) webMat.color = new Color(0.92f, 0.9f, 0.86f, Mathf.Lerp(0.4f, 0.72f, ruin));
        }

        float R(float a, float b) { return a + (float)rng.NextDouble() * (b - a); }

        static bool Solid(Collider c)
        {
            return c != null && !c.isTrigger && c.name.StartsWith("COL_", System.StringComparison.Ordinal);
        }

        // ------------------------------------------------------------------ probing the level
        System.Collections.IEnumerator FindCorners(Bounds area, float step, List<Corner> corners, List<Corner> walls, List<Floor> floors)
        {
            float budget = Time.realtimeSinceStartup;
            var seen = new HashSet<long>();
            var seenWall = new HashSet<long>();
            float top = area.max.y + 2f;
            float depth = area.size.y + 6f;
            var dirs = new Vector3[8];
            for (int i = 0; i < 8; i++) dirs[i] = Quaternion.Euler(0f, i * 45f, 0f) * Vector3.forward;
            var hitAt = new RaycastHit[8];
            var has = new bool[8];
            for (float x = area.min.x; x <= area.max.x; x += step)
            {
                if (Time.realtimeSinceStartup - budget > 0.004f) { yield return null; budget = Time.realtimeSinceStartup; }
                for (float z = area.min.z; z <= area.max.z; z += step)
                {
                    var down = Physics.RaycastAll(new Vector3(x, top, z), Vector3.down, depth, ~0, QueryTriggerInteraction.Ignore);
                    foreach (var f in down)
                    {
                        if (!Solid(f.collider) || f.normal.y < 0.75f) continue;
                        if (f.collider.name.StartsWith("COL_Wet", System.StringComparison.Ordinal)) continue;
                        // room above this floor?
                        RaycastHit ceil;
                        float head = 0f;
                        if (Physics.Raycast(f.point + Vector3.up * 0.15f, Vector3.up, out ceil, 6f, ~0, QueryTriggerInteraction.Ignore) && Solid(ceil.collider))
                        {
                            head = ceil.distance + 0.15f;
                            if (head < 1.7f) continue;               // inside a wall or under a low slab
                        }
                        Vector3 q = f.point + Vector3.up * 0.3f;
                        for (int i = 0; i < 8; i++)
                            has[i] = Physics.Raycast(q, dirs[i], out hitAt[i], 1.3f, ~0, QueryTriggerInteraction.Ignore)
                                     && Solid(hitAt[i].collider) && Mathf.Abs(hitAt[i].normal.y) < 0.3f;
                        float near = 9f;
                        for (int i = 0; i < 8; i++) if (has[i]) near = Mathf.Min(near, hitAt[i].distance);
                        floors.Add(new Floor { p = f.point, wall = near });
                        bool cornerFound = false;
                        for (int i = 0; i < 8 && !cornerFound; i++)
                        {
                            int j = (i + 2) % 8;
                            if (!has[i] || !has[j]) continue;
                            Vector3 n1 = Flat(hitAt[i].normal), n2 = Flat(hitAt[j].normal);
                            if (Mathf.Abs(Vector3.Dot(n1, n2)) > 0.35f) continue;
                            Vector3 k;
                            if (!Intersect(hitAt[i].point, n1, hitAt[j].point, n2, out k)) continue;
                            k.y = f.point.y;
                            if ((Flat(k - q)).magnitude > 1.6f) continue;
                            if (Vector3.Dot(q - hitAt[i].point, n1) < 0f || Vector3.Dot(q - hitAt[j].point, n2) < 0f) continue;
                            long key = Key(k, 0.9f);
                            cornerFound = true;
                            if (!seen.Add(key)) continue;
                            corners.Add(new Corner { k = k, n1 = n1, n2 = n2, ceiling = head });
                        }
                        if (!cornerFound)
                            for (int i = 0; i < 8; i += 2)
                                if (has[i] && hitAt[i].distance < 0.7f)
                                {
                                    Vector3 n1 = Flat(hitAt[i].normal);
                                    Vector3 p = hitAt[i].point;
                                    p.y = f.point.y;
                                    if (seenWall.Add(Key(p, 1.4f))) walls.Add(new Corner { k = p, n1 = n1, n2 = Vector3.zero, ceiling = head });
                                    break;
                                }
                    }
                }
            }
        }

        static Vector3 Flat(Vector3 v) { v.y = 0f; return v.sqrMagnitude > 1e-6f ? v.normalized : Vector3.forward; }

        static long Key(Vector3 p, float cell)
        {
            long x = Mathf.FloorToInt(p.x / cell), y = Mathf.FloorToInt(p.y / 1.2f), z = Mathf.FloorToInt(p.z / cell);
            return (x * 73856093L) ^ (y * 19349663L) ^ (z * 83492791L);
        }

        // where the two wall planes meet (in plan)
        static bool Intersect(Vector3 p1, Vector3 n1, Vector3 p2, Vector3 n2, out Vector3 k)
        {
            float d1 = n1.x * p1.x + n1.z * p1.z, d2 = n2.x * p2.x + n2.z * p2.z;
            float det = n1.x * n2.z - n1.z * n2.x;
            k = Vector3.zero;
            if (Mathf.Abs(det) < 0.2f) return false;
            k = new Vector3((d1 * n2.z - n1.z * d2) / det, 0f, (n1.x * d2 - d1 * n2.x) / det);
            return true;
        }

        static bool NearSomethingUsed(Vector3 p, float r)
        {
            foreach (var c in Physics.OverlapSphere(p, r, ~0, QueryTriggerInteraction.Collide))
                if (c.GetComponentInParent<Interactable>() != null) return true;
            return false;
        }

        // ------------------------------------------------------------------ cobwebs
        // Corners under a roof come first and are almost always webbed (a closed workshop or shelter is where webs
        // gather); corners in the open only now and then. Under a roof the web hangs right at the top of the corner: the
        // highest point where both walls are still there (the roof's collision slab floats above the rafters, so the
        // walls end below it).
        void BuildWebs(List<Corner> corners, List<Corner> walls, List<Collider> cols, Bounds camp, int max, int maxSpiders)
        {
            Shuffle(corners);
            corners.Sort((p, q) => (q.ceiling > 0f).CompareTo(p.ceiling > 0f));
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var nrm = new List<Vector3>();
            var tri = new List<int>();
            int made = 0;
            int cornerMax = max * 3 / 4;
            foreach (var c in corners)
            {
                if (made >= cornerMax) break;
                if (rng.NextDouble() > (c.ceiling > 0f ? 0.95 : 0.5)) continue;
                if (camp.size.x > 0f && camp.Contains(c.k + Vector3.up)) continue;     // the expedition's own camp is new
                // where up the corner: under a roof mostly right at the top, sometimes low down (behind a jar, near the
                // floor); in the open anywhere between knee and head height
                bool low = rng.NextDouble() < (c.ceiling > 0f ? 0.25 : 0.4);
                float yTop = low ? R(0.35f, 0.9f) : c.ceiling > 0f ? c.ceiling - 0.03f : R(1.1f, 2.3f);
                Vector3 apex = Vector3.zero;
                bool ok = false;
                for (float y = yTop; y >= 0.3f && !ok; y -= 0.15f)
                {
                    apex = c.k + Vector3.up * y;
                    ok = BothWalls(apex, c.n1, c.n2);
                    if (low || c.ceiling <= 0f) break;                // only the top-of-corner web searches down
                }
                if (!ok || NearSomethingUsed(apex, 0.8f)) continue;
                float sc = low ? R(0.2f, 0.45f) : c.ceiling > 0f ? R(0.3f, 0.75f) : R(0.25f, 0.6f);
                Vector3 inset = (c.n1 + c.n2) * 0.012f;
                Vector3 pa = apex + c.n2 * sc * R(0.7f, 1.3f) + inset;           // along wall 1, away from the corner
                Vector3 pb = apex + c.n1 * sc * R(0.7f, 1.3f) + inset;           // along wall 2
                float down = sc * R(0.8f, 1.4f);
                down = Mathf.Min(down, apex.y - c.k.y - 0.02f);                    // a low web ends on the floor, not under it
                if (down < 0.12f) continue;
                Vector3 pd = apex + Vector3.down * down + inset;                    // down the corner edge
                // every point it is strung from must be on stone: a web never ends in the air
                if (!OnWall(pa, c.n1) || !OnWall(pb, c.n2) || !BothWalls(pd, c.n1, c.n2)) continue;
                Vector3 n = AddWeb(pa, pb, pd, c.n1 + c.n2, v, uv, nrm, tri);
                made++;
                if (spiders.Count < maxSpiders && rng.NextDouble() < 0.3)
                {
                    Vector3 hub = pd + (pa - pd) * 0.33f + (pb - pd) * 0.33f + n * 0.004f;
                    AddSpider(hub, n, !low && (c.ceiling <= 0f || rng.NextDouble() < 0.5));
                }
            }
            made += FootWebs(walls, cols, camp, max - made, maxSpiders, v, uv, nrm, tri);
            if (made == 0) return;
            MakeMesh("Cobwebs", v, uv, nrm, tri, webMat);
        }

        // Low webs strung from an upright to the ground: at the foot of the tent and shelter posts (post colliders: thin,
        // tall timber boxes) and along the foot of walls. One end high on the upright, two ends on the floor beside it;
        // each end is checked against the real surface it hangs from.
        int FootWebs(List<Corner> walls, List<Collider> cols, Bounds camp, int max, int maxSpiders,
                     List<Vector3> v, List<Vector2> uv, List<Vector3> nrm, List<int> tri)
        {
            var spots = new List<KeyValuePair<Vector3, Vector3>>();          // point on the upright's face at floor level, outward normal
            foreach (var c in cols)
            {
                var bc = c as BoxCollider;
                if (bc == null || !c.name.StartsWith("COL_Wood", System.StringComparison.Ordinal)) continue;
                Bounds b = c.bounds;
                if (b.size.y < 1.6f || b.size.x > 0.45f || b.size.z > 0.45f) continue;
                if (camp.size.x > 0f && camp.Intersects(b)) continue;
                Vector3 ax = bc.transform.right, az = bc.transform.forward;
                ax.y = 0f; az.y = 0f;
                if (ax.sqrMagnitude < 0.1f || az.sqrMagnitude < 0.1f) continue;
                ax.Normalize(); az.Normalize();
                // the post's foot: the floor under its centre
                RaycastHit fl;
                Vector3 side = rng.NextDouble() < 0.5 ? (rng.NextDouble() < 0.5 ? ax : -ax) : (rng.NextDouble() < 0.5 ? az : -az);
                Vector3 face = new Vector3(b.center.x, b.min.y + 0.5f, b.center.z) + side * 0.5f;
                RaycastHit hf;
                if (!Physics.Raycast(face, -side, out hf, 0.6f, ~0, QueryTriggerInteraction.Ignore) || hf.collider != c) continue;
                if (!Physics.Raycast(hf.point + side * 0.05f + Vector3.up * 0.3f, Vector3.down, out fl, 1.2f, ~0, QueryTriggerInteraction.Ignore) || !Solid(fl.collider)) continue;
                spots.Add(new KeyValuePair<Vector3, Vector3>(new Vector3(hf.point.x, fl.point.y, hf.point.z), side));
                if (rng.NextDouble() < 0.4)
                {
                    Vector3 s2 = Vector3.Cross(Vector3.up, side);
                    if (Physics.Raycast(new Vector3(b.center.x, b.min.y + 0.5f, b.center.z) + s2 * 0.5f, -s2, out hf, 0.6f, ~0, QueryTriggerInteraction.Ignore) && hf.collider == c)
                        spots.Add(new KeyValuePair<Vector3, Vector3>(new Vector3(hf.point.x, fl.point.y, hf.point.z), s2));
                }
            }
            foreach (var w in walls)
                if (rng.NextDouble() < 0.35 && !(camp.size.x > 0f && camp.Contains(w.k + Vector3.up)))
                    spots.Add(new KeyValuePair<Vector3, Vector3>(w.k, w.n1));
            Shuffle(spots);
            int made = 0;
            foreach (var sp in spots)
            {
                if (made >= max) break;
                Vector3 foot = sp.Key, n0 = sp.Value;
                Vector3 along = Vector3.Cross(Vector3.up, n0);
                float h = R(0.25f, 0.8f);
                Vector3 pd = foot + Vector3.up * h + n0 * 0.012f;                  // high end, on the upright
                if (!OnWall(pd, n0) || NearSomethingUsed(pd, 0.6f)) continue;
                float reach = R(0.25f, 0.55f), spread = R(0.15f, 0.4f) * (rng.NextDouble() < 0.5 ? 1f : -1f);
                Vector3 pa = OnFloor(foot + n0 * reach + along * spread);
                Vector3 pb = OnFloor(foot + n0 * R(0.05f, 0.2f) + along * (spread + R(0.25f, 0.5f) * Mathf.Sign(spread)));
                if (float.IsNaN(pa.x) || float.IsNaN(pb.x)) continue;
                if (Mathf.Abs(pa.y - foot.y) > 0.12f || Mathf.Abs(pb.y - foot.y) > 0.12f) continue;
                Vector3 n = AddWeb(pa + Vector3.up * 0.01f, pb + Vector3.up * 0.01f, pd, n0 + Vector3.up, v, uv, nrm, tri);
                made++;
                if (spiders.Count < maxSpiders && rng.NextDouble() < 0.2)
                    AddSpider(pd + (pa - pd) * 0.35f + (pb - pd) * 0.3f + n * 0.004f, n, false);
            }
            return made;
        }

        static Vector3 OnFloor(Vector3 p)
        {
            RaycastHit h;
            if (Physics.Raycast(p + Vector3.up * 0.3f, Vector3.down, out h, 0.6f, ~0, QueryTriggerInteraction.Ignore) && Solid(h.collider)
                && h.normal.y > 0.8f && !h.collider.name.StartsWith("COL_Wet", System.StringComparison.Ordinal))
                return h.point;
            return new Vector3(float.NaN, 0f, 0f);
        }

        static bool OnWall(Vector3 p, Vector3 n)
        {
            RaycastHit h;
            return Physics.Raycast(p + n * 0.15f, -n, out h, 0.3f, ~0, QueryTriggerInteraction.Ignore) && Solid(h.collider)
                && Mathf.Abs(h.normal.y) < 0.3f;
        }

        static bool BothWalls(Vector3 apex, Vector3 n1, Vector3 n2)
        {
            Vector3 probe = apex + (n1 + n2) * 0.25f;
            RaycastHit h1, h2;
            return Physics.Raycast(probe, -n1, out h1, 0.6f, ~0, QueryTriggerInteraction.Ignore) && Solid(h1.collider)
                && Physics.Raycast(probe, -n2, out h2, 0.6f, ~0, QueryTriggerInteraction.Ignore) && Solid(h2.collider);
        }

        Vector3 AddWeb(Vector3 a, Vector3 b, Vector3 d, Vector3 outward, List<Vector3> v, List<Vector2> uv, List<Vector3> nrm, List<int> tri)
        {
            Vector3 n = Vector3.Cross(b - a, d - a).normalized;
            if (Vector3.Dot(n, outward) < 0f) n = -n;
            int i0 = v.Count;
            v.Add(a); v.Add(b); v.Add(d);
            bool flip = rng.NextDouble() < 0.5;
            int kind = rng.Next(4);
            float u0 = (kind % 2) * 0.5f, v0 = (kind / 2) * 0.5f, mg = 0.5f * 0.03f;
            uv.Add(new Vector2(u0 + (flip ? 0.5f - mg : mg), v0 + 0.5f - mg));
            uv.Add(new Vector2(u0 + (flip ? mg : 0.5f - mg), v0 + 0.5f - mg));
            uv.Add(new Vector2(u0 + 0.25f, v0 + mg));
            nrm.Add(n); nrm.Add(n); nrm.Add(n);
            tri.Add(i0); tri.Add(i0 + 1); tri.Add(i0 + 2);
            return n;
        }

        // ------------------------------------------------------------------ dead leaves
        // Single leaves dropped one by one, each lying on the floor right under it: thin everywhere, a few more within a
        // stride of a wall (where the wind leaves them), never on water, never in the air over an edge. Each leaf is
        // folded a little along its midrib and a few curl up at the tip, so they read as leaves and not as stickers.
        System.Collections.IEnumerator BuildLeaves(List<Floor> floors, float step, int max)
        {
            Shuffle(floors);
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var nrm = new List<Vector3>();
            var col = new List<Color>();
            var tri = new List<int>();
            int made = 0;
            float budget = Time.realtimeSinceStartup;
            foreach (var f in floors)
            {
                if (made >= max) break;
                if (Time.realtimeSinceStartup - budget > 0.004f) { yield return null; budget = Time.realtimeSinceStartup; }
                // how many leaves on this patch of floor (one grid cell): mostly none or one, more by the walls
                float mean = f.wall < 0.8f ? 1.6f : f.wall < 1.3f ? 0.9f : 0.45f;
                int n = 0;
                for (float acc = (float)rng.NextDouble(); acc < mean * 2f; acc += (float)rng.NextDouble() * 2f) n++;
                for (int i = 0; i < n && made < max; i++)
                {
                    Vector3 at = f.p + new Vector3(R(-0.5f, 0.5f) * step, 0f, R(-0.5f, 0.5f) * step);
                    RaycastHit h;
                    if (!Physics.Raycast(at + Vector3.up * 0.35f, Vector3.down, out h, 0.7f, ~0, QueryTriggerInteraction.Ignore)) continue;
                    if (!Solid(h.collider) || h.normal.y < 0.8f) continue;
                    if (h.collider.name.StartsWith("COL_Wet", System.StringComparison.Ordinal)) continue;
                    if (Mathf.Abs(h.point.y - f.p.y) > 0.3f) continue;               // fell to another level
                    // the whole leaf must lie on something (not hang over a step or a channel)
                    float len = R(0.055f, 0.12f);
                    bool edge = false;
                    for (int k = 0; k < 4 && !edge; k++)
                    {
                        Vector3 o = Quaternion.Euler(0f, k * 90f, 0f) * Vector3.forward * len * 0.6f;
                        RaycastHit e;
                        edge = !Physics.Raycast(h.point + o + Vector3.up * 0.1f, Vector3.down, out e, 0.16f, ~0, QueryTriggerInteraction.Ignore) || !Solid(e.collider);
                    }
                    if (edge) continue;
                    if (NearSomethingUsed(h.point + Vector3.up * 0.2f, 0.45f)) continue;
                    Leaf(h.point, h.normal, len, v, uv, nrm, col, tri);
                    made++;
                }
            }
            if (made > 0) MakeMesh("Dead Leaves", v, uv, nrm, tri, leafMat, col, true);
        }

        void Leaf(Vector3 p, Vector3 up, float len, List<Vector3> v, List<Vector2> uv, List<Vector3> nrm, List<Color> col, List<int> tri)
        {
            int tile = rng.Next(8);                                  // 4 x 2 atlas of leaf shapes
            float u0 = (tile % 4) * 0.25f, v0 = (tile / 4) * 0.5f;
            Quaternion yaw = Quaternion.AngleAxis(R(0f, 360f), up);
            Vector3 along = yaw * Vector3.ProjectOnPlane(Vector3.forward, up).normalized;
            Vector3 across = Vector3.Cross(up, along).normalized;
            float half = len * 0.5f, wid = len * 0.25f;             // tiles are 1:2 (half-width = a quarter of the length)
            float fold = R(0.05f, 0.3f) * wid;                       // edges lifted: folded along the midrib
            float curl = rng.NextDouble() < 0.3 ? R(0.1f, 0.35f) * len : R(0f, 0.04f) * len;   // tip curling up
            Vector3 c = p + up * 0.006f;
            Vector3 b = c - along * half, t = c + along * half + up * curl;
            Vector3 bl = b - across * wid + up * fold, br = b + across * wid + up * fold;
            Vector3 ml = c - across * wid + up * fold, mr = c + across * wid + up * fold;
            Vector3 tl = t - across * wid + up * fold, tr = t + across * wid + up * fold;
            Vector3 mb = b, mc = c, mt = t;
            int i0 = v.Count;
            v.Add(bl); v.Add(mb); v.Add(br);
            v.Add(ml); v.Add(mc); v.Add(mr);
            v.Add(tl); v.Add(mt); v.Add(tr);
            float uw = 0.25f, vh = 0.5f;
            for (int r = 0; r < 3; r++)
                for (int q = 0; q < 3; q++)
                    uv.Add(new Vector2(u0 + uw * q * 0.5f, v0 + vh * r * 0.5f));
            for (int k = 0; k < 9; k++) nrm.Add(up);
            float shade = R(0.75f, 1.1f);
            Color tint = new Color(shade * R(0.95f, 1.05f), shade, shade * R(0.9f, 1f), 1f);
            for (int k = 0; k < 9; k++) col.Add(tint);
            for (int r = 0; r < 2; r++)
                for (int q = 0; q < 2; q++)
                {
                    int a = i0 + r * 3 + q;
                    tri.Add(a); tri.Add(a + 3); tri.Add(a + 1);
                    tri.Add(a + 1); tri.Add(a + 3); tri.Add(a + 4);
                }
        }

        void MakeMesh(string name, List<Vector3> v, List<Vector2> uv, List<Vector3> nrm, List<int> tri, Material mat,
                      List<Color> col = null, bool shadows = false)
        {
            var mesh = new Mesh { name = name };
            if (v.Count > 65000) mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(v);
            mesh.SetUVs(0, uv);
            mesh.SetNormals(nrm);
            if (col != null) mesh.SetColors(col);
            mesh.SetTriangles(tri, 0);
            mesh.RecalculateBounds();
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.receiveShadows = shadows;
        }

        void Shuffle<T>(List<T> list)
        {
            for (int i = list.Count - 1; i > 0; i--)
            {
                int j = rng.Next(i + 1);
                var t = list[i]; list[i] = list[j]; list[j] = t;
            }
        }

        // ------------------------------------------------------------------ spiders
        static Mesh spiderMesh;

        void AddSpider(Vector3 pos, Vector3 normal, bool canDrop)
        {
            if (spiderMesh == null) spiderMesh = BuildSpiderMesh();
            var go = new GameObject("Spider");
            go.transform.SetParent(transform, false);
            go.transform.position = pos;
            go.transform.rotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(Vector3.down, normal).normalized, normal)
                                    * Quaternion.Euler(0f, R(-40f, 40f), 0f);
            go.transform.localScale = Vector3.one * R(0.8f, 1.3f);
            go.AddComponent<MeshFilter>().sharedMesh = spiderMesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = spiderMat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var life = go.AddComponent<SpiderLife>();
            life.Init(canDrop, threadMat, rng.Next());
            spiders.Add(life);
        }

        /// <summary>A small spider (body ~2.5 cm, legs ~6 cm across): two ovals and eight bent legs, one mesh. Local +Y is
        /// its back (away from the web), +Z its head.</summary>
        static Mesh BuildSpiderMesh()
        {
            var tmpS = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            var tmpC = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Mesh sphere = tmpS.GetComponent<MeshFilter>().sharedMesh, cube = tmpC.GetComponent<MeshFilter>().sharedMesh;
            var parts = new List<CombineInstance>();
            parts.Add(new CombineInstance { mesh = sphere, transform = Matrix4x4.TRS(new Vector3(0f, 0.006f, -0.011f), Quaternion.identity, new Vector3(0.016f, 0.012f, 0.02f)) });
            parts.Add(new CombineInstance { mesh = sphere, transform = Matrix4x4.TRS(new Vector3(0f, 0.005f, 0.006f), Quaternion.identity, new Vector3(0.011f, 0.008f, 0.012f)) });
            for (int side = -1; side <= 1; side += 2)
                for (int i = 0; i < 4; i++)
                {
                    float yaw = side * (35f + i * 32f);                     // fanned from forward to back
                    var q = Quaternion.Euler(0f, yaw, 0f);
                    Vector3 hip = new Vector3(0f, 0.005f, 0.006f);
                    Vector3 knee = hip + q * (Vector3.forward * 0.016f) + Vector3.up * 0.009f;
                    Vector3 foot = knee + q * (Vector3.forward * 0.02f) + Vector3.down * 0.013f;
                    parts.Add(Segment(cube, hip, knee, 0.0016f));
                    parts.Add(Segment(cube, knee, foot, 0.0013f));
                }
            var mesh = new Mesh { name = "Spider" };
            mesh.CombineMeshes(parts.ToArray(), true, true);
            mesh.RecalculateBounds();
            Object.Destroy(tmpS);
            Object.Destroy(tmpC);
            return mesh;
        }

        static CombineInstance Segment(Mesh cube, Vector3 a, Vector3 b, float thick)
        {
            Vector3 d = b - a;
            return new CombineInstance
            {
                mesh = cube,
                transform = Matrix4x4.TRS((a + b) * 0.5f, Quaternion.LookRotation(d.normalized, Vector3.up), new Vector3(thick, thick, d.magnitude))
            };
        }

        // ------------------------------------------------------------------ textures
        /// <summary>An orb web: radials from a hub to the edges of the triangle it is mapped on (A top-left, B top-right,
        /// C bottom-centre), a sagging spiral between them, a few broken and stray threads, a little dust caught in it.</summary>
        // Cobwebs drawn the way people picture them: white radials from a hub and the sticky spiral strung between them,
        // each span sagging in toward the hub. Four kinds in a 2 x 2 atlas, each in a triangle (top edge = the two walls'
        // angle, bottom point = down the corner / to the upright): 0 a corner fan with its hub up in the angle, 1 a whole
        // orb, 2 an orb torn open on one side with a loose strand, 3 a young sparse web with a few turns only.
        Texture2D WebTexture(int size)
        {
            int ts = size / 2;
            var px = new Color32[size * size];
            for (int kind = 0; kind < 4; kind++)
            {
                var a = WebTile(kind, ts);
                int ox = (kind % 2) * ts, oy = (kind / 2) * ts;
                // aged silk: never pure white — a dusty grey-ivory, each kind a little different, yellowed or greyed in
                // patches, the threads fading out here and there where they have broken or gone thin, and specks of dust
                // and grit caught on them
                Color[] tints = { new Color(0.86f, 0.83f, 0.76f), new Color(0.8f, 0.79f, 0.75f), new Color(0.84f, 0.8f, 0.71f), new Color(0.78f, 0.77f, 0.74f) };
                Color tint = tints[kind];
                float seed = kind * 9.1f;
                var dust = new bool[ts * ts];
                for (int i = 0; i < ts / 3; i++)
                {
                    int x = rng.Next(ts), y = rng.Next(ts);
                    if (a[y * ts + x] > 0.3f) { dust[y * ts + x] = true; if (x + 1 < ts) dust[y * ts + x + 1] = true; }
                }
                for (int y = 0; y < ts; y++)
                    for (int x = 0; x < ts; x++)
                    {
                        int k = y * ts + x;
                        float al = Mathf.Clamp01(a[k]);
                        if (al <= 0f) { px[(oy + y) * size + ox + x] = new Color32((byte)(tint.r * 255f), (byte)(tint.g * 255f), (byte)(tint.b * 255f), 0); continue; }
                        float big = Noise(x * 5f / ts + seed, y * 5f / ts);
                        float fine = Noise(x * 19f / ts + seed + 3f, y * 19f / ts);
                        float shade = 0.82f + 0.22f * big;
                        Color c = Color.Lerp(tint * shade, new Color(0.7f, 0.62f, 0.48f), Mathf.Clamp01((fine - 0.6f) * 1.5f) * 0.6f);   // yellowed patches
                        al *= Mathf.Lerp(0.45f, 1f, Mathf.Clamp01(big * 1.3f));                                                         // worn, thinner strands
                        if (dust[k]) { c = new Color(0.45f, 0.4f, 0.33f); al = Mathf.Max(al, 0.7f); }
                        px[(oy + y) * size + ox + x] = new Color32((byte)(Mathf.Clamp01(c.r) * 255f), (byte)(Mathf.Clamp01(c.g) * 255f), (byte)(Mathf.Clamp01(c.b) * 255f), (byte)Mathf.RoundToInt(al * 255f));
                    }
            }
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, true) { name = "Cobwebs", wrapMode = TextureWrapMode.Clamp, anisoLevel = 4 };
            tex.SetPixels32(px);
            tex.Apply(true, true);
            return tex;
        }

        float[] WebTile(int kind, int size)
        {
            var a = new float[size * size];
            float m = size * 0.03f;                                          // keep clear of the tile edge (mip bleed)
            Vector2 A = new Vector2(m, size - m), B = new Vector2(size - m, size - m), C = new Vector2(size * 0.5f, m);
            float px1 = size / 256f;
            bool fan = kind == 0;
            Vector2 hub;
            int n;
            float a0 = 0f, a1 = Mathf.PI * 2f;
            if (kind == 0) { hub = new Vector2(R(0.45f, 0.55f) * size, size - m - 1.5f * px1); n = rng.Next(7, 10); a0 = Mathf.PI * 1.03f; a1 = Mathf.PI * 1.97f; }
            else if (kind == 3) { hub = new Vector2(R(0.35f, 0.6f), R(0.7f, 0.85f)) * size; n = rng.Next(6, 8); }
            else { hub = new Vector2(R(0.42f, 0.58f), R(0.58f, 0.7f)) * size; n = rng.Next(10, 14); }
            var ends = new Vector2[n];
            for (int i = 0; i < n; i++)
            {
                float f = fan ? i / (float)(n - 1) : i / (float)n;
                float ang = a0 + (a1 - a0) * f + R(-0.12f, 0.12f) * (a1 - a0) / n;
                ends[i] = EdgeHit(hub, new Vector2(Mathf.Cos(ang), Mathf.Sin(ang)), A, B, C);
                Line(a, size, hub, ends[i], 0.9f);
            }
            int g = rng.Next(n);
            int pairs = fan ? n - 1 : n;
            int rings = kind == 3 ? 4 : 99;
            float step = kind == 3 ? 0.17f : kind == 1 ? 0.085f : 0.075f;
            float t = R(0.07f, 0.1f);
            for (int k = 0; t < 0.93f && k < rings; k++)
            {
                for (int i = 0; i < pairs; i++)
                {
                    int j = (i + 1) % n;
                    if (kind == 2 && t > 0.35f && (i == g || i == (g + 1) % n)) continue;    // the torn side
                    if (kind == 3 && rng.NextDouble() < 0.25) continue;
                    Vector2 p = hub + (ends[i] - hub) * t, q = hub + (ends[j] - hub) * t;
                    Vector2 mid = (p + q) * 0.5f;
                    float chord = (q - p).magnitude;
                    Vector2 toHub = (hub - mid).normalized;
                    Curve(a, size, p, mid + toHub * chord * 0.22f, q, 0.75f);
                }
                t += step * (0.8f + t);
            }
            // the small dense knot at the hub
            foreach (float r in new[] { 0.06f, 0.1f })
                for (int i = 0; i < pairs; i++)
                {
                    int j = (i + 1) % n;
                    Line(a, size, hub + (ends[i] - hub) * r * R(0.8f, 1.2f), hub + (ends[j] - hub) * r * R(0.8f, 1.2f), 0.5f);
                }
            // a loose strand looping off a torn or young web
            if (kind == 2 || kind == 3)
            {
                Vector2 e = ends[rng.Next(n)];
                Curve(a, size, hub + (e - hub) * 0.6f, hub + (e - hub) * 0.8f + Vector2.down * 0.1f * size, e + Vector2.right * R(-0.05f, 0.05f) * size, 0.7f);
            }
            return a;
        }

        static void Curve(float[] a, int size, Vector2 p, Vector2 ctrl, Vector2 q, float strength)
        {
            const int segs = 8;
            Vector2 prev = p;
            for (int i = 1; i <= segs; i++)
            {
                float t = i / (float)segs;
                Vector2 c = (1 - t) * (1 - t) * p + 2 * (1 - t) * t * ctrl + t * t * q;
                Line(a, size, prev, c, strength);
                prev = c;
            }
        }

        static Vector2 EdgeHit(Vector2 o, Vector2 d, Vector2 A, Vector2 B, Vector2 C)
        {
            float best = float.MaxValue;
            Vector2 hit = o;
            Vector2[] e = { A, B, B, C, C, A };
            for (int i = 0; i < 6; i += 2)
            {
                Vector2 p = e[i], q = e[i + 1], s = q - p;
                float den = d.x * s.y - d.y * s.x;
                if (Mathf.Abs(den) < 1e-5f) continue;
                Vector2 w = p - o;
                float t = (w.x * s.y - w.y * s.x) / den, u = (w.x * d.y - w.y * d.x) / den;
                if (t > 0f && u >= 0f && u <= 1f && t < best) { best = t; hit = o + d * t; }
            }
            return Vector2.Lerp(o, hit, 0.97f);
        }

        static void Line(float[] a, int size, Vector2 p, Vector2 q, float strength)
        {
            int n = Mathf.CeilToInt((q - p).magnitude * 1.5f) + 1;
            for (int i = 0; i <= n; i++)
            {
                Vector2 c = Vector2.Lerp(p, q, i / (float)n);
                int x0 = Mathf.FloorToInt(c.x), y0 = Mathf.FloorToInt(c.y);
                float fx = c.x - x0, fy = c.y - y0;
                Add(a, size, x0, y0, (1 - fx) * (1 - fy) * strength);
                Add(a, size, x0 + 1, y0, fx * (1 - fy) * strength);
                Add(a, size, x0, y0 + 1, (1 - fx) * fy * strength);
                Add(a, size, x0 + 1, y0 + 1, fx * fy * strength);
            }
        }

        static void Dot(float[] a, int size, int cx, int cy, float r, float strength)
        {
            int ri = Mathf.CeilToInt(r);
            for (int y = -ri; y <= ri; y++)
                for (int x = -ri; x <= ri; x++)
                {
                    float d = Mathf.Sqrt(x * x + y * y) / r;
                    if (d < 1f) Add(a, size, cx + x, cy + y, (1f - d) * strength);
                }
        }

        static void Add(float[] a, int size, int x, int y, float v)
        {
            if (x < 0 || y < 0 || x >= size || y >= size) return;
            a[y * size + x] = Mathf.Max(a[y * size + x], Mathf.Min(1f, a[y * size + x] * 0.5f + v));
        }

        /// <summary>Eight single dead leaves in a 4 x 2 atlas (each tile 1:2, stem at the bottom, tip at the top): oval,
        /// lance, broad, lobed and narrow shapes in browns, ochres, rust and grey, mottled, darker at the rim, with a midrib,
        /// side veins and now and then a hole eaten through.</summary>
        Texture2D LeafTexture(int size)
        {
            var px = new Color32[size * size];
            Color[] tones =
            {
                new Color(0.46f, 0.29f, 0.14f), new Color(0.6f, 0.43f, 0.18f), new Color(0.33f, 0.21f, 0.11f),
                new Color(0.55f, 0.27f, 0.12f), new Color(0.66f, 0.53f, 0.25f), new Color(0.42f, 0.38f, 0.3f),
                new Color(0.4f, 0.36f, 0.17f), new Color(0.5f, 0.24f, 0.14f),
            };
            int tw = size / 4, th = size / 2;
            for (int tile = 0; tile < 8; tile++)
            {
                int ox = (tile % 4) * tw, oy = (tile / 4) * th;
                int shape = tile % 5;
                Color tone = tones[tile];
                float seed = tile * 17.31f;
                var holes = new List<Vector3>();
                if (tile % 3 == 1)
                    for (int h = 0; h < 2; h++) holes.Add(new Vector3(R(-0.35f, 0.35f), R(0.35f, 0.8f), R(0.03f, 0.07f)));
                for (int y = 0; y < th; y++)
                    for (int x = 0; x < tw; x++)
                    {
                        float t = (y + 0.5f) / th;                               // 0 base … 1 tip
                        float sx = ((x + 0.5f) / tw - 0.5f) * 2f;                // -1 … 1 across
                        float l = (t - 0.1f) / 0.86f;                            // the blade
                        float w = 0f;
                        if (l > 0f && l < 1f)
                        {
                            switch (shape)
                            {
                                case 0: w = Mathf.Pow(Mathf.Sin(Mathf.PI * l), 0.75f) * (1f - 0.25f * l); break;         // oval
                                case 1: w = Mathf.Pow(Mathf.Sin(Mathf.PI * l), 1.3f) * 0.7f; break;                     // lance
                                case 2: w = Mathf.Pow(Mathf.Sin(Mathf.PI * Mathf.Pow(l, 0.75f)), 0.6f); break;           // broad tip
                                case 3: w = Mathf.Pow(Mathf.Sin(Mathf.PI * l), 0.7f) * (0.78f + 0.22f * Mathf.Cos(l * 6f * Mathf.PI)); break; // lobed
                                default: w = Mathf.Pow(Mathf.Sin(Mathf.PI * l), 0.9f) * 0.5f; break;                    // narrow
                            }
                            // a slightly ragged, dried edge
                            w *= 0.92f + 0.08f * Noise(l * 9f + seed, sx > 0 ? 1.7f : 4.3f);
                        }
                        float edgeDist = w - Mathf.Abs(sx);                     // > 0 inside the blade
                        float stem = (t < 0.13f && Mathf.Abs(sx) < 0.045f) ? 1f : 0f;
                        float a = Mathf.Clamp01(edgeDist * tw * 0.5f + 0.5f);
                        if (stem > 0f) a = 1f;
                        if (a <= 0f) continue;
                        foreach (var hole in holes)
                        {
                            float dx = sx - hole.x, dy = (l - hole.y) * 2f;
                            if (dx * dx + dy * dy < hole.z * hole.z) a = 0f;
                        }
                        if (a <= 0f) continue;
                        // colour: mottled, darker and browner toward the rim, veins
                        float mott = Noise(sx * 3f + seed, l * 7f) * 0.6f + Noise(sx * 9f - seed, l * 19f) * 0.4f;
                        Color c = tone * (0.78f + 0.38f * mott);
                        float rim = Mathf.Clamp01(1f - edgeDist / Mathf.Max(0.05f, w) * 3f);
                        c = Color.Lerp(c, tone * 0.55f, rim * 0.6f);
                        float mid = Mathf.Abs(sx) < 0.035f + 0.03f * (1f - l) ? 1f : 0f;
                        float side = Mathf.Abs(Mathf.Repeat((l - Mathf.Abs(sx) * 0.55f) * 7f, 1f) - 0.5f) < 0.06f && Mathf.Abs(sx) < w * 0.85f ? 1f : 0f;
                        c = Color.Lerp(c, tone * 1.18f, Mathf.Max(mid, side * 0.45f));
                        if (stem > 0f && l <= 0f) c = tone * 0.7f;
                        int k = (oy + y) * size + ox + x;
                        px[k] = new Color32((byte)(Mathf.Clamp01(c.r) * 255f), (byte)(Mathf.Clamp01(c.g) * 255f), (byte)(Mathf.Clamp01(c.b) * 255f), (byte)(a * 255f));
                    }
            }
            // bleed the leaf colours into the transparent texels so the mip levels don't fringe dark
            for (int pass = 0; pass < 4; pass++)
                for (int y = 0; y < size; y++)
                    for (int x = 0; x < size; x++)
                    {
                        int k = y * size + x;
                        if (px[k].a > 0 || (px[k].r | px[k].g | px[k].b) != 0) continue;
                        int nx = x > 0 ? k - 1 : (x < size - 1 ? k + 1 : k), ny = y > 0 ? k - size : k + size;
                        var src = (px[nx].r | px[nx].g | px[nx].b) != 0 ? px[nx] : px[ny];
                        px[k] = new Color32(src.r, src.g, src.b, 0);
                    }
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, true) { name = "Dead Leaves", wrapMode = TextureWrapMode.Clamp, anisoLevel = 4 };
            tex.SetPixels32(px);
            tex.Apply(true, true);
            return tex;
        }

        static float Noise(float x, float y)
        {
            int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y);
            float fx = x - ix, fy = y - iy;
            fx = fx * fx * (3f - 2f * fx); fy = fy * fy * (3f - 2f * fy);
            float a = Hash(ix, iy), b = Hash(ix + 1, iy), c = Hash(ix, iy + 1), d = Hash(ix + 1, iy + 1);
            return Mathf.Lerp(Mathf.Lerp(a, b, fx), Mathf.Lerp(c, d, fx), fy);
        }

        static float Hash(int x, int y)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263);
                h = (h ^ (h >> 13)) * 1274126177u;
                return ((h ^ (h >> 16)) & 0xffff) / 65535f;
            }
        }
    }

    /// <summary>A spider's small life: it sits, turns a little or takes a few steps on its web, and some now and then let
    /// themselves down on a thread and climb back.</summary>
    public class SpiderLife : MonoBehaviour
    {
        Vector3 home;
        Quaternion homeRot;
        bool canDrop;
        float wait, t;
        int mode;                // 0 idle, 1 shuffle, 2 dropping, 3 hanging, 4 climbing
        Vector3 from, to;
        Quaternion rotFrom, rotTo;
        float dropDepth;
        Transform thread;
        System.Random rng;

        public void Init(bool drop, Material threadMat, int seed)
        {
            home = transform.position;
            homeRot = transform.rotation;
            canDrop = drop;
            rng = new System.Random(seed);
            wait = R(2f, 8f);
            var th = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Object.Destroy(th.GetComponent<Collider>());
            th.name = "Thread";
            th.transform.SetParent(transform.parent, false);
            var r = th.GetComponent<MeshRenderer>();
            r.sharedMaterial = threadMat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            thread = th.transform;
            thread.gameObject.SetActive(false);
        }

        float R(float a, float b) { return a + (float)rng.NextDouble() * (b - a); }

        void Update()
        {
            float dt = Time.deltaTime;
            switch (mode)
            {
                case 0:
                    wait -= dt;
                    if (wait > 0f) return;
                    if (canDrop && rng.NextDouble() < 0.3)
                    {
                        mode = 2; t = 0f; dropDepth = R(0.25f, 0.7f);
                        from = transform.position; to = home + Vector3.down * dropDepth;
                        thread.gameObject.SetActive(true);
                    }
                    else
                    {
                        mode = 1; t = 0f;
                        from = transform.position;
                        Vector3 step = transform.rotation * new Vector3(R(-1f, 1f), 0f, R(-1f, 1f)) * 0.03f;
                        to = home + Vector3.ClampMagnitude(from + step - home, 0.06f);
                        rotFrom = transform.rotation;
                        rotTo = homeRot * Quaternion.Euler(0f, R(-50f, 50f), 0f);
                    }
                    break;
                case 1:
                    t += dt / 0.7f;
                    transform.position = Vector3.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t));
                    transform.rotation = Quaternion.Slerp(rotFrom, rotTo, t);
                    if (t >= 1f) { mode = 0; wait = R(3f, 9f); }
                    break;
                case 2:
                    t += dt / (dropDepth * 5f);
                    transform.position = Vector3.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t));
                    if (t >= 1f) { mode = 3; wait = R(3f, 7f); }
                    break;
                case 3:
                    wait -= dt;
                    transform.Rotate(0f, Mathf.Sin(Time.time * 0.7f) * dt * 10f, 0f, Space.World);
                    if (wait <= 0f) { mode = 4; t = 0f; from = transform.position; to = home; }
                    break;
                case 4:
                    t += dt / (dropDepth * 7f);
                    transform.position = Vector3.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t));
                    if (t >= 1f) { mode = 0; wait = R(4f, 10f); thread.gameObject.SetActive(false); transform.rotation = homeRot; }
                    break;
            }
            if (thread.gameObject.activeSelf)
            {
                // a silk line from the web down to the spider, turned to face the camera
                Vector3 top = home, bottom = transform.position;
                float len = Mathf.Max(0.001f, (top - bottom).magnitude);
                thread.position = (top + bottom) * 0.5f;
                var cam = Camera.main;
                Vector3 look = cam != null ? cam.transform.position - thread.position : Vector3.forward;
                look.y = 0f;
                if (look.sqrMagnitude < 1e-4f) look = Vector3.forward;
                thread.rotation = Quaternion.LookRotation(-look.normalized, Vector3.up);
                thread.localScale = new Vector3(0.0025f, len, 1f);
            }
        }
    }
}
