// Ruins of Aster — the guiding firefly (game AI: path finding + a small state machine), every chapter since bản 8.
//
// When the player wanders for a while far from the next step (or calls it: G, or the button in the hint panel), a glowing
// firefly appears in front of the camera and flies to the place of that step along a path found on a navigation mesh, at
// head height. It waits when the player falls behind, comes back when they wander off, circles the spot when it gets
// there, then fades away. It shows where to go, never the answer (targets: Core/FireflyPlan.cs).
//
// The nav mesh is built at run time from the world's physics colliders (agent = the explorer: radius 0.3 m, height
// 1.75 m, step 0.36 m), rebuilt a few seconds after each step of the story so opened doors count. The terrain collider's
// mesh is not readable in a built game, so the terrain is re-sampled with ray casts into a small readable mesh.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.InputSystem;

namespace Aster
{
    public class FireflyGuide : MonoBehaviour
    {
        enum Phase { Hidden, Appear, Plan, Lead, Regroup, Arrive, Leave }

        // the whole map in Blender coordinates (bản 9: the forest to the west, the cistern 5 m underground, the cliff path) —
        // it used to be chapter I only, so in the forest and below ground there was no mesh and the firefly flew straight
        static readonly Vector3 AreaMinB = new Vector3(-66.5f, -57f, -6.5f), AreaMaxB = new Vector3(51f, 44f, 14f);
        const float Height = 1.45f, Speed = 3.4f, WaitDist = 6.5f, LostDist = 20f, TerrainStep = 0.75f;
        static readonly Color Tint = new Color(0.86f, 1f, 0.45f, 1f);
        const string SeenKey = "aster.firefly.seen";

        Expedition game;
        Transform body;
        Light glow;
        ParticleSystem core, trail;
        Phase phase = Phase.Hidden;
        float phaseT, fade, stuck, cooldown, checkT, nearestGoal = 999f;
        Vector3 pos, vel;
        readonly List<Vector3> route = new List<Vector3>();
        int next;
        Vector3 goal;
        string goalName;
        Stage stage;
        bool stageKnown;

        // nav mesh
        NavMeshData navData;
        NavMeshDataInstance navInst;
        AsyncOperation navOp;
        bool navReady;
        float navDueAt = -1f;
        Bounds area;
        Mesh terrainMesh;

        public bool Visible { get { return phase != Phase.Hidden; } }

        /// <summary>The hint panel offers "follow the firefly" (chapter I, a place to go).</summary>
        public bool Offered { get { return game != null && game.State != null && FireflyPlan.Refusal(game.State) == null; } }

        /// <summary>The player did something (used an object): not lost.</summary>
        public void NoteActivity() { stuck = 0f; }

        public void Init(Expedition g)
        {
            game = g;
            BuildVisual();
            // the chapter I box in Unity space (the Blender → Unity map may flip axes)
            area = new Bounds(game.Rig.FromBlender(AreaMinB), Vector3.zero);
            for (int i = 0; i < 8; i++)
                area.Encapsulate(game.Rig.FromBlender(new Vector3((i & 1) == 0 ? AreaMinB.x : AreaMaxB.x, (i & 2) == 0 ? AreaMinB.y : AreaMaxB.y, (i & 4) == 0 ? AreaMinB.z : AreaMaxB.z)));
        }

        // ============================================================================ summon
        public void Summon(bool byPlayer)
        {
            var s = game.State;
            if (s == null || !game.Playing) return;
            string why = FireflyPlan.Refusal(s);
            if (why != null) { if (byPlayer) game.UI.Toast(why, 4.5f); return; }
            Vector3 g;
            string id;
            if (!PickTarget(out g, out id)) { if (byPlayer) game.UI.Toast("Đom đóm không tìm thấy nơi cần đến.", 3.5f); return; }
            if (Vector3.Distance(game.Player.Feet, g) < FireflyPlan.NearGoal)
            {
                if (byPlayer) game.UI.Toast("Nơi cần đến ở ngay quanh bạn — nhìn kỹ xung quanh.", 4f);
                return;
            }
            StartLead(g, id);
            if (PlayerPrefs.GetInt(SeenKey, 0) == 0)
            {
                PlayerPrefs.SetInt(SeenKey, 1);
                game.UI.Toast("Một con đom đóm dẫn đường bay tới — đi theo ánh sáng của nó. Gọi lại bất cứ lúc nào bằng phím G hoặc nút trong bảng Gợi ý.", 7f);
            }
            else game.UI.Toast("Đom đóm dẫn đường · " + Guide.ZoneTitle(Guide.CurrentStage(s)), 3.5f);
        }

        void StartLead(Vector3 g, string id)
        {
            goal = g;
            goalName = id;
            pos = InFront(2.2f);
            vel = Vector3.zero;
            route.Clear();
            next = 0;
            fade = 0f;
            body.position = pos;
            body.gameObject.SetActive(true);
            core.Play(); trail.Play();
            SetPhase(Phase.Appear);
            stuck = 0f;
            if ((!navReady || navDueAt >= 0f) && (navOp == null || navOp.isDone)) BuildNav();
            game.Sound.PlayAt("sparkle", pos, 0.8f, 1.2f);
        }

        /// <summary>A point in front of the camera that is not inside or behind a wall (the spot is cut short at the first
        /// thing in the way).</summary>
        Vector3 InFront(float dist)
        {
            var cam = game.Player.Cam.transform;
            Vector3 fwd = Vector3.ProjectOnPlane(cam.forward, Vector3.up).normalized;
            if (fwd.sqrMagnitude < 0.01f) fwd = cam.forward;
            Vector3 from = cam.position;
            RaycastHit hit;
            if (Physics.SphereCast(from, 0.12f, fwd, out hit, dist, ~((1 << 2) | (1 << 5)), QueryTriggerInteraction.Ignore))
                dist = Mathf.Max(0.45f, hit.distance - 0.25f);
            return from + fwd * dist + Vector3.up * 0.15f;
        }

        bool PickTarget(out Vector3 where, out string id)
        {
            where = Vector3.zero;
            id = null;
            var ids = FireflyPlan.Targets(game.State);
            if (ids == null) return false;
            float best = float.MaxValue;
            Vector3 feet = game.Player.Feet;
            foreach (var n in ids)
            {
                var t = game.Rig.Node(n);
                if (t == null || !t.gameObject.activeInHierarchy) continue;
                var r = t.GetComponentInChildren<Renderer>();
                Vector3 p = r != null ? r.bounds.center : t.position;
                float d = Vector3.Distance(feet, p);
                if (d < best) { best = d; where = p; id = n; goalBox = r != null ? r.bounds : new Bounds(p, Vector3.one * 0.4f); }
            }
            return id != null;
        }

        // ============================================================================ frame
        void Update()
        {
            if (game == null) return;
            if (navOp != null && navOp.isDone) { navOp = null; navReady = true; }
            var s = game.State;
            if (s == null || !game.Playing || !(FireflyPlan.InChapter(s) || debugForce))
            {
                if (phase != Phase.Hidden) Hide();
                return;
            }
            float dt = Time.deltaTime;
            if (debugForce) { if (phase != Phase.Hidden) Fly(dt); return; }
            var st = Guide.CurrentStage(s);
            if (!stageKnown || st != stage)
            {
                // a new step: doors may have opened → rebuild the nav mesh once they have
                stage = st;
                stageKnown = true;
                stuck = 0f;
                navDueAt = Time.time + (navData == null ? 3f : 6f);
                if (phase != Phase.Hidden && phase != Phase.Leave) SetPhase(Phase.Leave);
            }
            if (navDueAt >= 0f && Time.time >= navDueAt && (navOp == null || navOp.isDone)) BuildNav();

            if (phase == Phase.Hidden)
            {
                if (!game.WorldRunning) return;
                var kb = Keyboard.current;
                if (kb != null && kb.gKey.wasPressedThisFrame) { Summon(true); return; }
                Watch(s, dt);
                return;
            }
            Fly(dt);
        }

        /// <summary>Counts the time spent lost: far from the next place, not using anything.</summary>
        void Watch(ExpeditionState s, float dt)
        {
            if (cooldown > 0f) cooldown -= dt;
            float after = FireflyPlan.AutoAfter(s);
            if (after <= 0f || FireflyPlan.Refusal(s) != null) { stuck = 0f; return; }
            checkT -= dt;
            if (checkT <= 0f)
            {
                checkT = 1f;
                Vector3 g;
                string id;
                nearestGoal = PickTarget(out g, out id) ? Vector3.Distance(game.Player.Feet, g) : 0f;
            }
            if (nearestGoal < FireflyPlan.NearGoal + 3f) { stuck = 0f; return; }
            stuck += dt;
            if (stuck >= after && cooldown <= 0f) Summon(false);
        }

        void Fly(float dt)
        {
            phaseT += dt;
            Vector3 head = game.Player.Cam.transform.position;
            float toPlayer = Vector3.Distance(head, pos);
            Vector3 aim = pos;
            float speed = Speed;
            switch (phase)
            {
                case Phase.Appear:
                    fade = Mathf.MoveTowards(fade, 1f, dt / 0.6f);
                    if (phaseT > 0.9f) SetPhase(Phase.Plan);
                    break;
                case Phase.Plan:
                    // wait (hovering in front of the player) for the nav mesh: never fly a straight line through walls
                    fade = Mathf.MoveTowards(fade, 1f, dt / 0.6f);
                    aim = InFront(1.8f);
                    speed = Speed * 0.5f;
                    if (navReady && navOp == null)
                    {
                        if (PlanRoute(game.Player.Feet)) SetPhase(Phase.Lead);
                        else { game.UI.Toast("Đom đóm chưa tìm ra lối đi tới đó — có thể lối còn bị chặn.", 4f); SetPhase(Phase.Leave); }
                    }
                    else if (phaseT > 20f) { game.UI.Toast("Đom đóm còn đang dò đường — gọi lại sau ít giây.", 3.5f); SetPhase(Phase.Leave); }
                    break;
                case Phase.Lead:
                    if (toPlayer > LostDist) { SetPhase(Phase.Regroup); break; }
                    if (next >= route.Count) { SetPhase(Phase.Arrive); game.Sound.PlayAt("star_chime", pos, 0.7f); break; }
                    aim = route[next];
                    if (toPlayer > WaitDist) { aim = pos; speed = 0f; }          // wait for the player
                    else if (toPlayer < 2.5f) speed = Speed * 1.15f;
                    if (Vector3.Distance(pos, route[next]) < 0.55f) next++;
                    break;
                case Phase.Regroup:
                    {
                        // the player went elsewhere: fade out where it is, come back in front of them (not flying through
                        // walls to get there), then take the path again from where they now stand
                        aim = pos;
                        speed = 0f;
                        if (phaseT < 0.6f) fade = Mathf.MoveTowards(fade, 0f, dt / 0.5f);
                        else
                        {
                            if (fade <= 0f) { pos = InFront(1.8f); vel = Vector3.zero; body.position = pos; trail.Clear(); }
                            fade = Mathf.MoveTowards(fade, 1f, dt / 0.6f);
                            if (fade >= 1f)
                            {
                                if (PlanRoute(game.Player.Feet)) SetPhase(Phase.Lead);
                                else SetPhase(Phase.Leave);
                            }
                        }
                        break;
                    }
                case Phase.Arrive:
                    {
                        float a = phaseT * 2.2f;
                        aim = arriveAt + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * 0.45f;
                        speed = Speed * 0.6f;
                        bool there = Vector3.Distance(game.Player.Feet, goal) < 3.5f || Vector3.Distance(game.Player.Feet, arriveAt) < 2.5f;
                        if ((there && phaseT > 3f) || phaseT > 25f) SetPhase(Phase.Leave);
                        break;
                    }
                case Phase.Leave:
                    fade = Mathf.MoveTowards(fade, 0f, dt / 1.2f);
                    aim = pos + Vector3.up * 0.4f;
                    speed = 0.4f;
                    if (fade <= 0f) { Hide(); return; }
                    break;
            }
            Vector3 desired = aim - pos;
            float dist = desired.magnitude;
            Vector3 want = dist > 1e-3f ? desired / dist * Mathf.Min(speed, dist * 3f) : Vector3.zero;
            vel = Vector3.Lerp(vel, want, 1f - Mathf.Exp(-8f * dt));      // quick to turn: it keeps to the path's corners
            pos += vel * dt;
            float t = Time.time;
            Vector3 bob = new Vector3(Mathf.Sin(t * 2.3f) * 0.06f, Mathf.Sin(t * 3.1f) * 0.09f, Mathf.Cos(t * 1.7f) * 0.06f);
            body.position = pos + bob;
            float pulse = phase == Phase.Arrive ? 1.25f + 0.35f * Mathf.Sin(t * 6f) : (phase == Phase.Lead && toPlayer > WaitDist ? 1f + 0.4f * Mathf.Sin(t * 5f) : 1f);
            body.localScale = Vector3.one * Mathf.Max(0.001f, fade);
            glow.intensity = 1.6f * fade * pulse;
            var m = core.main;
            m.startColor = new Color(Tint.r, Tint.g, Tint.b, Mathf.Clamp01(fade * pulse));
        }

        void SetPhase(Phase p)
        {
            if (p == Phase.Leave && phase == Phase.Hidden) return;
            phase = p;
            phaseT = 0f;
        }

        void Hide()
        {
            phase = Phase.Hidden;
            fade = 0f;
            core.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            trail.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            body.gameObject.SetActive(false);
            cooldown = 45f;                      // not again right away
            stuck = 0f;
            debugForce = false;
        }

        bool debugForce;
#if UNITY_EDITOR
        // ---- review tools (Assets/Editor/AsterAutoTest.cs): build the nav mesh, query paths and lead anywhere, in any chapter
        public bool DebugNavReady { get { return navReady && navOp == null; } }
        public void DebugBuildNav() { if (navOp == null || navOp.isDone) BuildNav(); }
        public string DebugPath(Vector3 from, Vector3 to, out float length, out int corners)
        {
            length = 0f; corners = 0;
            NavMeshHit a, b;
            if (!NavMesh.SamplePosition(from, out a, 2.5f, NavMesh.AllAreas)) return "điểm đầu không nằm trên lưới";
            if (!SampleGoal(to, out b)) return "điểm đích không nằm gần lưới";
            var path = new NavMeshPath();
            if (!NavMesh.CalculatePath(a.position, b.position, NavMesh.AllAreas, path)) return "không tìm được đường";
            corners = path.corners.Length;
            for (int i = 1; i < path.corners.Length; i++) length += Vector3.Distance(path.corners[i - 1], path.corners[i]);
            return path.status == NavMeshPathStatus.PathComplete ? "đủ" : path.status == NavMeshPathStatus.PathPartial ? "một phần" : "không hợp lệ";
        }
        public int DebugNavTriangles() { return NavMesh.CalculateTriangulation().indices.Length / 3; }
        public void DebugLead(Vector3 where) { debugForce = true; goalBox = new Bounds(where, Vector3.one * 0.4f); StartLead(where, "debug"); }
        public void DebugStop() { if (phase != Phase.Hidden) Hide(); debugForce = false; }
        public Vector3 DebugFireflyPos { get { return body != null ? body.position : Vector3.zero; } }
        public string DebugPhase { get { return phase.ToString(); } }
#endif

        // ============================================================================ route
        Vector3 arriveAt;

        /// <summary>The walkable path to the goal at head height. False when there is no nav mesh path at all.</summary>
        bool PlanRoute(Vector3 from)
        {
            route.Clear();
            next = 0;
            arriveAt = goal + Vector3.up * 0.55f;
            NavMeshHit a;
            if (!navReady || !NavMesh.SamplePosition(from, out a, 2.5f, NavMesh.AllAreas)) return false;
            List<Vector3> best = null;
            bool bestFull = false;
            float bestLen = float.MaxValue;
            var path = new NavMeshPath();
            foreach (var end in GoalSpots(goal))
            {
                if (!NavMesh.CalculatePath(a.position, end, NavMesh.AllAreas, path) || path.status == NavMeshPathStatus.PathInvalid || path.corners.Length == 0) continue;
                bool full = path.status == NavMeshPathStatus.PathComplete;
                float len = 0f;
                for (int i = 1; i < path.corners.Length; i++) len += Vector3.Distance(path.corners[i - 1], path.corners[i]);
                if (!full) len += 1000f + Vector3.Distance(path.corners[path.corners.Length - 1], goal) * 10f;
                if (len < bestLen) { bestLen = len; best = new List<Vector3>(path.corners); bestFull = full; }
            }
            if (best == null) return false;
            for (int i = 1; i < best.Count; i++) route.Add(best[i] + Vector3.up * Height);
            Vector3 last = best[best.Count - 1] + Vector3.up * Height;
            if (bestFull && Clear(last, goal + Vector3.up * 0.55f)) route.Add(goal + Vector3.up * 0.55f);
            else
            {
                // the end of the walkable path does not see the object (a closed door, a wall between): stop there and
                // circle that spot instead of passing through the wall
                arriveAt = last;
                if (!bestFull) Debug.Log("ASTER firefly: partial path to " + goalName);
            }
            if (route.Count == 0) route.Add(last);
            return true;
        }

        static readonly int SolidMask = ~((1 << 2) | (1 << 5));

        Bounds goalBox;

        /// <summary>Nothing solid between two points; touching the object itself at the end does not count.</summary>
        bool Clear(Vector3 from, Vector3 to)
        {
            Vector3 d = to - from;
            float len = d.magnitude;
            if (len < 0.3f) return true;
            RaycastHit hit;
            if (!Physics.SphereCast(from, 0.08f, d / len, out hit, len - 0.2f, SolidMask, QueryTriggerInteraction.Ignore)) return true;
            var box = goalBox;
            box.Expand(0.5f);
            return box.Contains(hit.point);
        }

        /// <summary>Walkable spots near the object from which it can be seen: under it, then a ring around it. A spot on the
        /// far side of a wall (the nearest mesh point is often there) is skipped.</summary>
        IEnumerable<Vector3> GoalSpots(Vector3 to)
        {
            NavMeshHit h;
            if (SampleGoal(to, out h) && Clear(h.position + Vector3.up * Height, to)) yield return h.position;
            for (int r = 1; r <= 2; r++)
                for (int k = 0; k < 8; k++)
                {
                    float ang = k * Mathf.PI / 4f;
                    Vector3 p = to + new Vector3(Mathf.Cos(ang), 0f, Mathf.Sin(ang)) * (0.8f * r);
                    if (!Clear(to, p)) continue;
                    if (NavMesh.SamplePosition(p - Vector3.up * 1.0f, out h, 1.4f, NavMesh.AllAreas) && Clear(h.position + Vector3.up * Height, to))
                        yield return h.position;
                }
            if (SampleGoal(to, out h)) yield return h.position;           // last resort (judged by the caller)
        }

        /// <summary>The floor under the object first (not a roof or a shelf top above it), else anything near.</summary>
        static bool SampleGoal(Vector3 to, out NavMeshHit hit)
        {
            return NavMesh.SamplePosition(to - Vector3.up * 1.0f, out hit, 1.6f, NavMesh.AllAreas) || NavMesh.SamplePosition(to, out hit, 4f, NavMesh.AllAreas);
        }

        // ============================================================================ nav mesh
        void BuildNav()
        {
            navDueAt = -1f;
            var settings = NavMesh.GetSettingsByID(0);
            settings.agentRadius = 0.3f;
            settings.agentHeight = 1.75f;
            settings.agentClimb = 0.36f;                 // a hair under the explorer's step (0.38)
            settings.agentSlope = 50f;
            settings.overrideVoxelSize = true;
            settings.voxelSize = 0.15f;
            settings.overrideTileSize = true;
            settings.tileSize = 96;
            settings.minRegionArea = 1.5f;
            var sources = new List<NavMeshBuildSource>();
            NavMeshBuilder.CollectSources(area, ~((1 << 2) | (1 << 5)), NavMeshCollectGeometry.PhysicsColliders, 0, new List<NavMeshBuildMarkup>(), sources);
            // triggers are not floors; the terrain's mesh collider is replaced by a readable copy (see TerrainSource)
            sources.RemoveAll(src => { var c = src.component as Collider; return c != null && (c.isTrigger || c is MeshCollider || c is CharacterController); });
            NavMeshBuildSource terrain;
            if (TerrainSource(out terrain)) sources.Add(terrain);
            if (navData == null)
            {
                navData = new NavMeshData(settings.agentTypeID);
                navInst = NavMesh.AddNavMeshData(navData);
            }
            navOp = NavMeshBuilder.UpdateNavMeshDataAsync(navData, settings, sources, area);
        }

        bool TerrainSource(out NavMeshBuildSource src)
        {
            src = default(NavMeshBuildSource);
            if (terrainMesh == null)
            {
                var t = game.Rig.Node("COL_Terrain");
                var mc = t != null ? t.GetComponent<MeshCollider>() : null;
                if (mc == null) return false;
                int nx = Mathf.CeilToInt(area.size.x / TerrainStep) + 1, nz = Mathf.CeilToInt(area.size.z / TerrainStep) + 1;
                var verts = new Vector3[nx * nz];
                var ok = new bool[nx * nz];
                float top = area.max.y + 20f, len = area.size.y + 40f;
                for (int iz = 0; iz < nz; iz++)
                    for (int ix = 0; ix < nx; ix++)
                    {
                        float x = area.min.x + ix * TerrainStep, z = area.min.z + iz * TerrainStep;
                        RaycastHit hit;
                        int k = iz * nx + ix;
                        if (mc.Raycast(new Ray(new Vector3(x, top, z), Vector3.down), out hit, len)) { verts[k] = hit.point; ok[k] = true; }
                        else verts[k] = new Vector3(x, area.min.y - 50f, z);
                    }
                var tris = new List<int>();
                for (int iz = 0; iz + 1 < nz; iz++)
                    for (int ix = 0; ix + 1 < nx; ix++)
                    {
                        int a = iz * nx + ix, b = a + 1, c = a + nx, d = c + 1;
                        if (!(ok[a] && ok[b] && ok[c] && ok[d])) continue;
                        // both windings: whichever faces up is the walkable one
                        tris.Add(a); tris.Add(c); tris.Add(b); tris.Add(b); tris.Add(c); tris.Add(d);
                        tris.Add(a); tris.Add(b); tris.Add(c); tris.Add(b); tris.Add(d); tris.Add(c);
                    }
                if (tris.Count == 0) return false;
                terrainMesh = new Mesh { name = "Firefly terrain", indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
                terrainMesh.vertices = verts;
                terrainMesh.SetTriangles(tris, 0);
                terrainMesh.RecalculateBounds();
            }
            src.shape = NavMeshBuildSourceShape.Mesh;
            src.sourceObject = terrainMesh;
            src.transform = Matrix4x4.identity;
            src.area = 0;
            return true;
        }

        void OnDestroy()
        {
            if (navInst.valid) navInst.Remove();
            if (navData != null) Destroy(navData);
            if (terrainMesh != null) Destroy(terrainMesh);
        }

        // ============================================================================ look
        void BuildVisual()
        {
            var go = new GameObject("Firefly Guide");
            go.transform.SetParent(transform, false);
            body = go.transform;
            var mat = Resources.Load<Material>("FX/Firefly");
            if (mat == null) mat = Resources.Load<Material>("FX/Dust");

            core = MakeSystem("Core", body, mat, 40);
            {
                var m = core.main;
                m.simulationSpace = ParticleSystemSimulationSpace.Local;
                m.scalingMode = ParticleSystemScalingMode.Hierarchy;
                m.startLifetime = 0.35f;
                m.startSpeed = 0f;
                m.startSize = new ParticleSystem.MinMaxCurve(0.24f, 0.34f);
                m.startColor = Tint;
                var em = core.emission;
                em.rateOverTime = 40f;
                var sh = core.shape;
                sh.shapeType = ParticleSystemShapeType.Sphere;
                sh.radius = 0.02f;
                var col = core.colorOverLifetime;
                col.enabled = true;
                col.color = Fade(Tint);
            }
            trail = MakeSystem("Trail", body, mat, 120);
            {
                var m = trail.main;
                m.simulationSpace = ParticleSystemSimulationSpace.World;
                m.scalingMode = ParticleSystemScalingMode.Hierarchy;
                m.startLifetime = new ParticleSystem.MinMaxCurve(0.7f, 1.4f);
                m.startSpeed = new ParticleSystem.MinMaxCurve(0.02f, 0.12f);
                m.startSize = new ParticleSystem.MinMaxCurve(0.04f, 0.09f);
                m.startColor = Tint;
                m.gravityModifier = -0.02f;
                var em = trail.emission;
                em.rateOverTime = 6f;
                em.rateOverDistance = 9f;
                var sh = trail.shape;
                sh.shapeType = ParticleSystemShapeType.Sphere;
                sh.radius = 0.05f;
                var noise = trail.noise;
                noise.enabled = true;
                noise.strength = 0.25f;
                noise.frequency = 0.8f;
                var col = trail.colorOverLifetime;
                col.enabled = true;
                col.color = Fade(Tint);
            }
            glow = go.AddComponent<Light>();
            glow.type = LightType.Point;
            glow.range = 3.5f;
            glow.color = Tint;
            glow.intensity = 0f;
            glow.shadows = LightShadows.None;
            glow.renderMode = LightRenderMode.ForcePixel;
            go.SetActive(false);
        }

        static ParticleSystem MakeSystem(string name, Transform parent, Material mat, int max)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.maxParticles = max;
            main.playOnAwake = false;
            main.loop = true;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.receiveShadows = false;
            r.sortingFudge = 5f;
            return ps;
        }

        static Gradient Fade(Color c)
        {
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(c, 0f), new GradientColorKey(c, 1f) },
                      new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.15f), new GradientAlphaKey(0.8f, 0.6f), new GradientAlphaKey(0f, 1f) });
            return g;
        }
    }
}
