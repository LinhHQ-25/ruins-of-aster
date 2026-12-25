// Ruins of Aster — binds the imported World.fbx hierarchy (stable names exported by SourceArt/blender/world) to runtime
// components: colliders (COL_ static, COLX_ switchable, TRIG_ gameplay triggers), movers, interactables, lights, effects,
// glyph anchors and water. All names are validated once at start-up; a missing name is reported instead of failing silently.
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    [Serializable]
    public class MoverSpec
    {
        public string type;
        public float angle;
        public float distance;
        public bool driven;
    }

    /// <summary>Parsed WorldManifest.json (version 3, exported next to World.fbx).</summary>
    public class WorldManifest
    {
        public int Version;
        public readonly Dictionary<string, MoverSpec> Movers = new Dictionary<string, MoverSpec>();
        public readonly List<string> SolidMovers = new List<string>();
        public readonly List<string> Triggers = new List<string>();
        public readonly List<string> Switchable = new List<string>();
        public readonly List<string> Emitters = new List<string>();
        public readonly List<string> Lights = new List<string>();
        public readonly Dictionary<string, string> LightKinds = new Dictionary<string, string>();
        public readonly List<string> WaterOrder = new List<string>(), WaterBranch = new List<string>(), WaterCistern = new List<string>();
        public float PoolFloor = -0.25f, PoolFull = 0.32f, BasinFloor = 2.8f, BasinFull = 3.22f;
        public float CisternFloor = -4.5f, CisternWalk = -4.35f, CisternSurge = -3.55f, CisternLow = -4.75f, CorridorFloor = -4.8f;
        public readonly Dictionary<string, Vector3> ItemsBlender = new Dictionary<string, Vector3>();

        public static WorldManifest Load()
        {
            var m = new WorldManifest();
            var text = Resources.Load<TextAsset>("Art/WorldManifest");
            if (text == null)
            {
                Debug.LogWarning("ASTER: Resources/Art/WorldManifest.json missing - using built-in defaults.");
                return m;
            }
            var root = MiniJson.Parse(text.text);
            if (root == null) { Debug.LogError("ASTER: WorldManifest.json could not be parsed."); return m; }
            m.Version = (int)MiniJson.F(root, "version", 0);
            var mv = MiniJson.O(root, "movers");
            if (mv != null)
                foreach (var kv in mv)
                {
                    var row = kv.Value;
                    m.Movers[kv.Key] = new MoverSpec
                    {
                        type = MiniJson.S(row, "type", "hinge"), angle = MiniJson.F(row, "angle", 0f), distance = MiniJson.F(row, "distance", 0f),
                        driven = MiniJson.B(row, "driven")
                    };
                }
            m.SolidMovers.AddRange(MiniJson.Strings(MiniJson.A(root, "solid_movers")));
            m.Triggers.AddRange(MiniJson.Strings(MiniJson.A(root, "triggers")));
            m.Switchable.AddRange(MiniJson.Strings(MiniJson.A(root, "switchable")));
            m.Emitters.AddRange(MiniJson.Strings(MiniJson.A(root, "emitters")));
            var lights = MiniJson.A(root, "lights");
            if (lights != null)
                foreach (var l in lights)
                {
                    string n = MiniJson.S(l, "name");
                    if (n == null) continue;
                    m.Lights.Add(n);
                    m.LightKinds[n] = MiniJson.S(l, "kind", "lantern");
                }
            var w = MiniJson.O(root, "water");
            if (w != null)
            {
                m.WaterOrder.AddRange(MiniJson.Strings(MiniJson.A(w, "order")));
                m.WaterBranch.AddRange(MiniJson.Strings(MiniJson.A(w, "branch")));
                m.WaterCistern.AddRange(MiniJson.Strings(MiniJson.A(w, "cistern")));
                m.PoolFloor = MiniJson.F(w, "pool_floor", m.PoolFloor);
                m.PoolFull = MiniJson.F(w, "pool_full", m.PoolFull);
                var b = MiniJson.O(w, "basin");
                m.BasinFloor = MiniJson.F(b, "floor", m.BasinFloor);
                m.BasinFull = MiniJson.F(b, "full", m.BasinFull);
                var c = MiniJson.O(w, "cistern_levels");
                m.CisternFloor = MiniJson.F(c, "floor", m.CisternFloor);
                m.CisternWalk = MiniJson.F(c, "walk", m.CisternWalk);
                m.CisternSurge = MiniJson.F(c, "surge", m.CisternSurge);
                m.CisternLow = MiniJson.F(c, "low", m.CisternLow);
                m.CorridorFloor = MiniJson.F(c, "corridor_floor", m.CorridorFloor);
            }
            else
            {
                // version 2 manifests kept the pool at the top level
                m.PoolFloor = MiniJson.F(root, "pool_floor", m.PoolFloor);
                m.PoolFull = MiniJson.F(root, "pool_full", m.PoolFull);
            }
            var items = MiniJson.O(root, "items");
            if (items != null)
                foreach (var kv in items)
                {
                    var p = MiniJson.A(kv.Value, "pos");
                    if (p != null && p.Count >= 3 && p[0] is double && p[1] is double && p[2] is double)
                        m.ItemsBlender[kv.Key] = new Vector3((float)(double)p[0], (float)(double)p[1], (float)(double)p[2]);
                }
            return m;
        }
    }

    /// <summary>A glyph panel described by the G_ empties: centre, outward normal, writing direction (right), up, half sizes.</summary>
    public struct GlyphFrame
    {
        public Vector3 c, n, r, u;
        public float halfW, halfH;
        public Transform parent;
    }

    /// <summary>Gameplay trigger volume (TRIG_*): reports the explorer entering it.</summary>
    public class TriggerVolume : MonoBehaviour
    {
        public string id;
        public static Action<string> Entered;
        bool inside;

        void OnTriggerEnter(Collider c)
        {
            if (c.GetComponent<Explorer>() == null || inside) return;
            inside = true;
            if (Entered != null) Entered(id);
        }

        void OnTriggerExit(Collider c)
        {
            if (c.GetComponent<Explorer>() != null) inside = false;
        }
    }

    public class WorldRig : MonoBehaviour
    {
        public Transform Root { get; private set; }
        public WorldManifest Manifest { get; private set; }
        /// <summary>+1 if the import kept Blender's handedness, -1 if it mirrored (normal for FBX › Unity).</summary>
        public float Handedness { get; private set; } = -1f;
        public Vector3 SunDirection { get; private set; } = new Vector3(-0.31f, -0.67f, -0.67f).normalized;

        readonly Dictionary<string, Transform> nodes = new Dictionary<string, Transform>();
        readonly Dictionary<string, Mover> movers = new Dictionary<string, Mover>();
        readonly Dictionary<string, Interactable> interactables = new Dictionary<string, Interactable>();
        readonly Dictionary<string, Collider> switchables = new Dictionary<string, Collider>();
        readonly Dictionary<string, Light> lights = new Dictionary<string, Light>();
        public readonly List<string> Problems = new List<string>();
        public readonly Dictionary<string, Bounds> Zones = new Dictionary<string, Bounds>();
        Texture2D surfaceMap;

        static readonly string[] Required =
        {
            "AX_O", "AX_X", "AX_Y", "AX_Z", "P_Spawn", "P_SpawnLook", "P_Menu", "P_MenuLook", "P_EndCam", "P_EndLook",
            "P_CP1", "P_CP2", "P_CP3", "P_CP4", "P_CP5", "P_CP6", "P_CP7", "P_CP8", "P_CP9", "P_CP10", "P_CP11", "P_ForestStart",
            "I_Journal", "I_Flashlight", "I_RubKit", "I_Disc", "I_Dial0", "I_Dial1", "I_Dial2", "I_GateLever", "A_GateDoorL", "A_GateDoorR",
            "I_ShutterLever", "A_Shutter", "I_Mirror0", "I_Mirror1", "I_Mirror2", "I_Amber", "A_AmberFrame", "A_Receiver", "P_ReceiverTarget",
            "I_Handle", "I_Valve", "A_ValveWheel", "A_Sluice", "I_Turn0", "I_Turn4", "I_Weir0", "I_Weir1", "A_Bucket", "A_WorkshopDoor",
            "A_Wheel", "I_Socket0", "I_Socket1", "I_Socket2", "I_Socket3", "A_Banjo", "A_BanjoCarriage", "I_MachineLever", "A_LineShaft",
            "A_LockBar", "A_SanctDoorL", "A_SanctDoorR", "I_Diorama", "I_FinalValve0", "I_FinalValve2", "A_Regulator0", "W_Pool",
            "I_Drawer", "A_Drawer", "I_Lumen0", "I_Lumen4", "A_Postern", "TRIG_J0_19", "COLX_ForestMist", "I_Backpack", "I_FallGate",
            "W_Fall", "COLX_FallCurtain", "I_Eye0", "A_ObsDoor", "A_AlcoveGrate", "I_Armillary0", "A_MoonMirror", "I_Ring0", "I_Ring7", "A_PoolHatchL",
            "I_Sluice0", "I_Sluice1", "COLX_CorridorA", "TRIG_Camp", "I_TabletDoor", "A_TabletDoor", "TRIG_SteleRoom", "I_Stele",
            "A_SteleRestored", "I_DigSite", "I_Bedroll", "I_AltarPassage", "A_Altar", "I_DawnMirror0", "A_SunDrum", "I_StarSluice",
            "W_StarBasin", "I_ForestSluice", "DESK_Set", "P_DeskCam",
        };

        public static Transform FindWorldRoot()
        {
            var go = GameObject.Find("World");
            if (go != null) return go.transform;
            var prefab = Resources.Load<GameObject>("Art/World");
            if (prefab == null) return null;
            var inst = Instantiate(prefab);
            inst.name = "World";
            Debug.Log("ASTER: World was not in the scene - instantiated Resources/Art/World.fbx at runtime.");
            return inst.transform;
        }

        public void Bind(Transform root)
        {
            Root = root;
            Manifest = WorldManifest.Load();
            if (Manifest.Version < 3) Problems.Add("WorldManifest version " + Manifest.Version + " (expected 3): re-import World.fbx from SourceArt.");
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
                if (!nodes.ContainsKey(t.name)) nodes.Add(t.name, t);
            foreach (string n in Required)
                if (!nodes.ContainsKey(n)) Problems.Add("Missing world node: " + n);
            ComputeAxes();
            SetupColliders();
            SetupInteractables();
            SetupMovers();
            SetupLights();
            SetupFx();
            HideHelperRenderers();
            EnsureLods();
            surfaceMap = Resources.Load<Texture2D>("Art/SurfaceMap");
            foreach (var p in Problems) Debug.LogError("ASTER world binding: " + p);
        }

        public bool Has(string name) { return nodes.ContainsKey(name); }

        public Transform Node(string name)
        {
            Transform t;
            if (name != null && nodes.TryGetValue(name, out t) && t != null) return t;
            return null;
        }

        public Vector3 Pos(string name, Vector3 fallback = default(Vector3))
        {
            var t = Node(name);
            return t != null ? t.position : fallback;
        }

        public Mover GetMover(string name)
        {
            Mover m;
            return name != null && movers.TryGetValue(name, out m) ? m : null;
        }

        public Interactable GetInteractable(string name)
        {
            Interactable i;
            return interactables.TryGetValue(name, out i) ? i : null;
        }

        public IEnumerable<Interactable> AllInteractables() { return interactables.Values; }

        // ------------------------------------------------------------------ axes
        Vector3 o0, ex = Vector3.left, ey = Vector3.back, ez = Vector3.up;   // AX_ anchors (Unity world)

        void ComputeAxes()
        {
            var o = Node("AX_O");
            var x = Node("AX_X");
            var y = Node("AX_Y");
            var z = Node("AX_Z");
            if (o != null && x != null && y != null && z != null)
            {
                o0 = o.position;
                ex = x.position - o.position;
                ey = y.position - o.position;
                ez = z.position - o.position;
                Handedness = Vector3.Dot(Vector3.Cross(ex.normalized, ey.normalized), ez.normalized) >= 0 ? 1f : -1f;
            }
            else
            {
                o0 = Vector3.zero;
                ex = new Vector3(-1, 0, 0); ey = new Vector3(0, 0, -1); ez = Vector3.up;
                Problems.Add("Axis calibration anchors AX_O/AX_X/AX_Y/AX_Z missing - assuming mirrored import.");
            }
            var f = Node("P_SunFrom");
            var to = Node("P_SunTo");
            if (f != null && to != null) SunDirection = (to.position - f.position).normalized;
        }

        /// <summary>World position of a point given in SourceArt (Blender) site coordinates: x east, y north, z up, metres.</summary>
        public Vector3 FromBlender(float x, float y, float z) { return o0 + ex * x + ey * y + ez * z; }
        public Vector3 FromBlender(Vector3 b) { return FromBlender(b.x, b.y, b.z); }

        /// <summary>World direction of a Blender-space direction (not normalised if the input is not).</summary>
        public Vector3 BlenderDir(float x, float y, float z) { return ex * x + ey * y + ez * z; }

        /// <summary>Converts a rotation authored in Blender (right-handed degrees) into a Unity AngleAxis angle.</summary>
        public float ToUnityAngle(float blenderDegrees) { return blenderDegrees * Handedness; }

        public Vector3 AxisOf(Transform t)
        {
            var a = Node(t.name + "_Axis");
            if (a == null) return Vector3.up;
            Vector3 d = a.position - t.position;
            return d.sqrMagnitude > 1e-6f ? d.normalized : Vector3.up;
        }

        /// <summary>Blender-space position of a Unity world point (x east, y north, z up).</summary>
        public Vector3 BlenderPoint(Vector3 unityPos)
        {
            Vector3 d = unityPos - o0;
            return new Vector3(Vector3.Dot(d, ex) / Mathf.Max(1e-6f, ex.sqrMagnitude), Vector3.Dot(d, ey) / Mathf.Max(1e-6f, ey.sqrMagnitude),
                               Vector3.Dot(d, ez) / Mathf.Max(1e-6f, ez.sqrMagnitude));
        }

        /// <summary>Compass heading (degrees clockwise from layout north) of a Unity world direction.</summary>
        public float Heading(Vector3 worldDir)
        {
            Vector3 b = new Vector3(Vector3.Dot(worldDir, ex.normalized), Vector3.Dot(worldDir, ey.normalized), 0f);
            return Mathf.Repeat(Mathf.Atan2(b.x, b.y) * Mathf.Rad2Deg, 360f);
        }

        // ------------------------------------------------------------------ glyph anchors
        /// <summary>The G_ panel frame (G_x, G_x_N, G_x_R, G_x_U). False when the anchor is not in the world.</summary>
        public bool Glyph(string anchor, out GlyphFrame f)
        {
            f = new GlyphFrame();
            var c = Node(anchor);
            var n = Node(anchor + "_N");
            var r = Node(anchor + "_R");
            var u = Node(anchor + "_U");
            if (c == null || n == null || r == null || u == null) return false;
            f.c = c.position;
            f.n = (n.position - c.position).normalized;
            Vector3 rv = r.position - c.position, uv = u.position - c.position;
            f.halfW = rv.magnitude;
            f.halfH = uv.magnitude;
            f.r = f.halfW > 1e-5f ? rv / f.halfW : Vector3.right;
            f.u = f.halfH > 1e-5f ? uv / f.halfH : Vector3.up;
            f.parent = c.parent;
            return true;
        }

        // ------------------------------------------------------------------ colliders
        void SetupColliders()
        {
            var trig = new HashSet<string>(Manifest.Triggers);
            var sw = new HashSet<string>(Manifest.Switchable);
            foreach (var kv in nodes)
            {
                var t = kv.Value;
                string n = kv.Key;
                if (n.StartsWith("COL_", StringComparison.Ordinal))
                {
                    var r = t.GetComponent<Renderer>();
                    if (r != null) r.enabled = false;
                    if (t.GetComponent<Collider>() != null) continue;
                    var mf = t.GetComponent<MeshFilter>();
                    if (n == "COL_Terrain")
                    {
                        if (mf != null && mf.sharedMesh != null) t.gameObject.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh;
                    }
                    else
                    {
                        var bc = t.gameObject.AddComponent<BoxCollider>();
                        if (mf != null && mf.sharedMesh != null) { bc.center = mf.sharedMesh.bounds.center; bc.size = mf.sharedMesh.bounds.size; }
                    }
                }
                else if (n.StartsWith("COLX_", StringComparison.Ordinal) || sw.Contains(n))
                {
                    var r = t.GetComponent<Renderer>();
                    if (r != null) r.enabled = false;
                    var c = t.GetComponent<Collider>();
                    if (c == null)
                    {
                        var mf = t.GetComponent<MeshFilter>();
                        var bc = t.gameObject.AddComponent<BoxCollider>();
                        if (mf != null && mf.sharedMesh != null) { bc.center = mf.sharedMesh.bounds.center; bc.size = mf.sharedMesh.bounds.size; }
                        c = bc;
                    }
                    switchables[n] = c;
                }
                else if (n.StartsWith("TRIG_", StringComparison.Ordinal) || trig.Contains(n))
                {
                    var r = t.GetComponent<Renderer>();
                    if (r != null) r.enabled = false;
                    if (t.GetComponent<Collider>() == null)
                    {
                        var mf = t.GetComponent<MeshFilter>();
                        var bc = t.gameObject.AddComponent<BoxCollider>();
                        if (mf != null && mf.sharedMesh != null) { bc.center = mf.sharedMesh.bounds.center; bc.size = mf.sharedMesh.bounds.size; }
                        bc.isTrigger = true;
                    }
                    t.gameObject.layer = 2;
                    var tv = t.GetComponent<TriggerVolume>();
                    if (tv == null) tv = t.gameObject.AddComponent<TriggerVolume>();
                    tv.id = n;
                }
                else if (n.StartsWith("ZONE_", StringComparison.Ordinal))
                {
                    var r = t.GetComponent<Renderer>();
                    var mf = t.GetComponent<MeshFilter>();
                    if (mf != null && mf.sharedMesh != null) Zones[n] = WorldBounds(t, mf.sharedMesh.bounds);
                    if (r != null) r.enabled = false;
                }
            }
            foreach (string n in Manifest.Triggers) if (!nodes.ContainsKey(n)) Problems.Add("Trigger volume missing: " + n);
            foreach (string n in Manifest.Switchable) if (!nodes.ContainsKey(n)) Problems.Add("Switchable collider missing: " + n);
            // solid moving parts (doors, hatches, the altar): a bounds box that moves with the part
            var solid = new List<string>(Manifest.SolidMovers);
            foreach (string n in new[] { "A_GateDoorL", "A_GateDoorR", "A_SideGateS", "A_SideGateN", "A_SanctDoorL", "A_SanctDoorR" })
                if (!solid.Contains(n)) solid.Add(n);
            foreach (string n in solid)
            {
                var t = Node(n);
                if (t != null && t.GetComponent<Collider>() == null) AddBoundsCollider(t, false, 0.0f);
            }
        }

        /// <summary>Turns a COLX_ blocker on or off (flooded corridors, the waterfall curtain, the forest mist).</summary>
        public void SetSwitch(string name, bool solid)
        {
            Collider c;
            if (switchables.TryGetValue(name, out c) && c != null) c.enabled = solid;
        }

        public bool SwitchOn(string name)
        {
            Collider c;
            return switchables.TryGetValue(name, out c) && c != null && c.enabled;
        }

        static Bounds WorldBounds(Transform t, Bounds local)
        {
            var b = new Bounds(t.TransformPoint(local.center), Vector3.zero);
            for (int i = 0; i < 8; i++)
            {
                Vector3 c = local.center + Vector3.Scale(local.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                b.Encapsulate(t.TransformPoint(c));
            }
            return b;
        }

        /// <summary>Box collider on t enclosing the meshes of t, its children and the extra nodes (in t's local space).</summary>
        public static BoxCollider AddBoundsCollider(Transform t, bool trigger, float pad, float minSize = 0.0f, params Transform[] extra)
        {
            var rs = new List<Renderer>(t.GetComponentsInChildren<Renderer>(true));
            if (extra != null) foreach (var e in extra) if (e != null) rs.AddRange(e.GetComponentsInChildren<Renderer>(true));
            return BoundsCollider(t, rs, trigger, pad, minSize);
        }

        /// <summary>A box on `t` around `only`'s meshes alone (e.g. the valve: just its handle, not the whole stand).</summary>
        public static BoxCollider AddBoundsColliderOf(Transform t, Transform only, bool trigger, float pad, float minSize = 0.0f)
        {
            return BoundsCollider(t, new List<Renderer>(only.GetComponentsInChildren<Renderer>(true)), trigger, pad, minSize);
        }

        static BoxCollider BoundsCollider(Transform t, List<Renderer> rs, bool trigger, float pad, float minSize)
        {
            bool first = true;
            Bounds b = new Bounds();
            foreach (var r in rs)
            {
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                if (r.name.StartsWith("COL", StringComparison.Ordinal) || r.name.StartsWith("TRIG_", StringComparison.Ordinal)) continue;
                Bounds mb = mf.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 c = mb.center + Vector3.Scale(mb.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    Vector3 p = t.InverseTransformPoint(r.transform.TransformPoint(c));
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; }
                    else b.Encapsulate(p);
                }
            }
            if (first) return null;
            var bc = t.gameObject.AddComponent<BoxCollider>();
            bc.isTrigger = trigger;
            bc.center = b.center;
            Vector3 size = b.size + Vector3.one * pad * 2f;
            bc.size = Vector3.Max(size, Vector3.one * minSize);
            return bc;
        }

        // ------------------------------------------------------------------ interactables
        static bool IsPickup(string n)
        {
            return n.StartsWith("I_Note", StringComparison.Ordinal) || n.StartsWith("I_Story", StringComparison.Ordinal) || n.StartsWith("I_Gear", StringComparison.Ordinal) ||
                   n.StartsWith("I_Artifact", StringComparison.Ordinal) || n.StartsWith("I_SealHalf", StringComparison.Ordinal) || n == "I_Disc" || n == "I_Journal" ||
                   n == "I_Flashlight" || n == "I_Handle" || n == "I_RubKit" || n == "I_Backpack" || n == "I_StarRule" || n == "I_Recorder" || n == "I_DrawerLens";
        }

        void SetupInteractables()
        {
            foreach (var kv in nodes)
            {
                string n = kv.Key;
                if (!n.StartsWith("I_", StringComparison.Ordinal)) continue;
                if (n.EndsWith("_Axis", StringComparison.Ordinal) || n.EndsWith("_Arm", StringComparison.Ordinal)) continue;
                var t = kv.Value;
                var it = t.GetComponent<Interactable>();
                if (it == null) it = t.gameObject.AddComponent<Interactable>();
                it.id = n;
                interactables[n] = it;
                it.Parts = PartsOf(n, t);
                if (n == "I_Valve") it.Pad = 0.12f;
                // a carved panel is one surface to the eye even when it is built of several meshes (frame bars, face,
                // glyph plate): the crosshair anywhere inside its outline reads it, not only on the bars
                if (n.StartsWith("I_Ins_", StringComparison.Ordinal) && it.Parts.Length > 0) it.SetWhole();
                if (t.GetComponent<Collider>() != null) continue;
                if (n.StartsWith("I_Socket", StringComparison.Ordinal))
                {
                    var sc = t.gameObject.AddComponent<SphereCollider>();
                    sc.isTrigger = true;
                    sc.radius = 0.36f;
                }
                else if (n == "I_TabletDoor") AddBoundsCollider(t, true, 0.04f, 0.3f, Node("A_TabletDoor"));
                else if (n == "I_Shortcut") AddBoundsCollider(t, true, 0.04f, 0.3f, Node("A_ShortcutDoor"));
                else if (n == "I_Stele") AddBoundsCollider(t, true, 0.05f, 0.4f);
                // the valve answers only at the bronze gearbox on the pedestal, where its hand wheel sits (or will sit) on
                // the square shaft — never on the sluice frame it drives (the valve is one mesh with that frame)
                else if (n == "I_Valve" && Node("A_ValveWheel") != null) AddBoundsColliderOf(t, Node("A_ValveWheel"), true, 0.06f, 0.4f);
                else if (n.StartsWith("I_Ins_", StringComparison.Ordinal))
                {
                    // panels are read from the front: a slab in front of the glyphs, never thinner than 25 cm
                    var bc = AddBoundsCollider(t, true, 0.03f, 0.25f);
                    if (bc == null)
                    {
                        var sc = t.gameObject.AddComponent<SphereCollider>();
                        sc.isTrigger = true;
                        sc.radius = 0.45f;
                    }
                }
                else
                {
                    float pad = IsPickup(n) ? 0.07f : 0.03f;
                    var bc = AddBoundsCollider(t, true, pad, IsPickup(n) ? 0.32f : 0.3f);
                    if (bc == null)
                    {
                        var sc = t.gameObject.AddComponent<SphereCollider>();
                        sc.isTrigger = true;
                        sc.radius = 0.3f;
                    }
                }
            }
        }

        /// <summary>The meshes the player sees as this object: the crosshair anywhere on them uses it (its search box is
        /// built round the same meshes). Sockets keep their sphere: an empty socket has no mesh of its own.</summary>
        Renderer[] PartsOf(string n, Transform t)
        {
            var list = new List<Renderer>();
            if (n.StartsWith("I_Socket", StringComparison.Ordinal)) return list.ToArray();
            // the valve: only its hand wheel (shown or not yet fitted), i.e. the gearbox at the top of the pedestal
            if (n == "I_Valve" && Node("A_ValveWheel") != null) { list.AddRange(Node("A_ValveWheel").GetComponentsInChildren<Renderer>(true)); return list.ToArray(); }
            list.AddRange(t.GetComponentsInChildren<Renderer>(true));
            Transform extra = n == "I_TabletDoor" ? Node("A_TabletDoor") : n == "I_Shortcut" ? Node("A_ShortcutDoor") : null;
            if (extra != null) list.AddRange(extra.GetComponentsInChildren<Renderer>(true));
            list.RemoveAll(r => r == null || r.GetComponent<MeshFilter>() == null || r.name.StartsWith("COL", StringComparison.Ordinal) ||
                                r.name.StartsWith("TRIG_", StringComparison.Ordinal) || r.name.StartsWith("W_", StringComparison.Ordinal));
            return list.ToArray();
        }

        // ------------------------------------------------------------------ movers
        void SetupMovers()
        {
            foreach (var kv in Manifest.Movers)
            {
                var t = Node(kv.Key);
                if (t == null) { Problems.Add("Mover target missing: " + kv.Key); continue; }
                var m = t.GetComponent<Mover>();
                if (m == null) m = t.gameObject.AddComponent<Mover>();
                var spec = kv.Value;
                MoverKind kind = spec.type == "slide" ? MoverKind.Slide : spec.type == "step" ? MoverKind.Step : spec.type == "spin" ? MoverKind.Spin : MoverKind.Hinge;
                m.Setup(kind, AxisOf(t), kind == MoverKind.Slide ? spec.distance : ToUnityAngle(spec.angle));
                movers[kv.Key] = m;
            }
            // continuous spinners (speed driven by views)
            foreach (string n in new[] { "A_Wheel" })
            {
                var t = Node(n);
                if (t == null) continue;
                var m = t.GetComponent<Mover>();
                if (m == null) m = t.gameObject.AddComponent<Mover>();
                m.Setup(MoverKind.Spin, AxisOf(t), Handedness);
                movers[n] = m;
            }
        }

        // ------------------------------------------------------------------ lights & effects
        public string LightKind(string n)
        {
            string k;
            return Manifest.LightKinds.TryGetValue(n, out k) ? k : "lantern";
        }

        public IEnumerable<KeyValuePair<string, Light>> Lights() { return lights; }

        public Light GetLight(string n)
        {
            Light l;
            return lights.TryGetValue(n, out l) ? l : null;
        }

        void SetupLights()
        {
            foreach (string n in Manifest.Lights)
            {
                var t = Node(n);
                if (t == null) { Problems.Add("Light anchor missing: " + n); continue; }
                string kind = LightKind(n);
                var l = t.GetComponent<Light>();
                if (l == null) l = t.gameObject.AddComponent<Light>();
                l.type = LightType.Point;
                l.shadows = LightShadows.None;
                l.renderMode = LightRenderMode.Auto;
                switch (kind)
                {
                    case "brazier": case "brazier_floor": l.color = new Color(1f, 0.56f, 0.22f); l.range = 7f; l.intensity = 1.6f; break;
                    // bản 8: the pitch torches in the cistern burn lower and less steadily (a dim, unsteady light)
                    case "torch": l.color = new Color(1f, 0.55f, 0.24f); l.range = 5.5f; l.intensity = 1.1f; break;
                    // sky light down the light wells over the flood chambers: faint, cool, steady (Atmosphere scales it with
                    // the hour and the weather)
                    case "grate": l.color = new Color(0.86f, 0.92f, 1f); l.range = 5f; l.intensity = 0.5f; break;
                    case "lantern_wall": l.color = new Color(1f, 0.68f, 0.34f); l.range = 5f; l.intensity = 1.2f; break;
                    case "lantern_hang": l.color = new Color(1f, 0.7f, 0.36f); l.range = 6f; l.intensity = 1.25f; break;
                    default: l.color = new Color(1f, 0.7f, 0.36f); l.range = 4.6f; l.intensity = 1.1f; break;
                }
                var fl = t.GetComponent<LanternFlicker>();
                if (fl == null) fl = t.gameObject.AddComponent<LanternFlicker>();
                fl.Strength = kind == "torch" ? 2.2f : kind == "grate" ? 0f : kind.StartsWith("brazier", StringComparison.Ordinal) ? 1.4f : 1f;
                lights[n] = l;
            }
        }

        void SetupFx()
        {
            foreach (var kv in nodes)
            {
                if (!kv.Key.StartsWith("W_", StringComparison.Ordinal) && !kv.Key.StartsWith("FX_", StringComparison.Ordinal)) continue;
                var r = kv.Value.GetComponent<Renderer>();
                if (r != null) { r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; }
            }
        }

        /// <summary>Hides the helper geometry the importer brought in: collision stand-ins and the flat ink decal quads (the glyphs
        /// on them are drawn by GlyphPlates, UV paint by the paint decals).</summary>
        void HideHelperRenderers()
        {
            foreach (var r in Root.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                bool hide = mats.Length > 0;
                foreach (var m in mats) if (m == null || !(m.name.StartsWith("M_GlyphInk", StringComparison.Ordinal) || m.name.StartsWith("M_Collision", StringComparison.Ordinal))) hide = false;
                if (hide) r.enabled = false;
            }
        }

        /// <summary>Safety net: any material whose shader failed to compile for this GPU falls back to a built-in shader with the
        /// same colour and texture, so the world never renders pink.</summary>
        public int GuardMaterials()
        {
            var swapped = new Dictionary<Material, Material>();
            Shader fallbackOpaque = Shader.Find("Legacy Shaders/Diffuse");
            Shader fallbackCutout = Shader.Find("Legacy Shaders/Transparent/Cutout/Diffuse");
            Shader fallbackTransparent = Shader.Find("Legacy Shaders/Transparent/Diffuse");
            int count = 0;
            foreach (var r in Root.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    var m = mats[i];
                    if (m == null || (m.shader != null && m.shader.isSupported)) continue;
                    Material f;
                    if (!swapped.TryGetValue(m, out f))
                    {
                        bool cut = m.HasProperty("_Cutoff");
                        bool transparent = m.renderQueue >= 2900;
                        var sh = cut ? fallbackCutout : transparent ? fallbackTransparent : fallbackOpaque;
                        if (sh == null) continue;
                        f = new Material(sh) { name = m.name + " (fallback)" };
                        if (m.HasProperty("_MainTex") && f.HasProperty("_MainTex")) f.mainTexture = m.mainTexture;
                        if (m.HasProperty("_Color")) f.color = m.color;
                        else if (m.HasProperty("_Shallow")) f.color = m.GetColor("_Shallow");
                        swapped[m] = f;
                        Debug.LogWarning("ASTER: shader " + (m.shader != null ? m.shader.name : "null") + " unsupported on this device; " + m.name + " uses a fallback.");
                    }
                    mats[i] = f;
                    changed = true;
                    count++;
                }
                if (changed) r.sharedMaterials = mats;
            }
            return count;
        }

        /// <summary>Adds LOD groups to tree instances (VEG_Txxx with _LOD0/1/2 children) when the importer did not.</summary>
        public void EnsureLods()
        {
            if (Root != null)
                foreach (var g in Root.GetComponents<LODGroup>())
                {
                    g.SetLODs(new LOD[0]);
                    g.enabled = false;
                    Destroy(g);
                }
            foreach (var kv in nodes)
            {
                if (!kv.Key.StartsWith("VEG_T", StringComparison.Ordinal) || kv.Key.Contains("_LOD")) continue;
                var t = kv.Value;
                if (t.GetComponent<LODGroup>() != null) continue;
                var lods = new List<LOD>();
                float[] h = { 0.32f, 0.11f, 0.012f };
                for (int i = 0; i < 3; i++)
                {
                    var c = t.Find(kv.Key + "_LOD" + i);
                    if (c == null) break;
                    lods.Add(new LOD(h[i], c.GetComponents<Renderer>()));
                }
                if (lods.Count == 0) continue;
                var g = t.gameObject.AddComponent<LODGroup>();
                g.SetLODs(lods.ToArray());
                g.RecalculateBounds();
            }
        }

        public IEnumerable<KeyValuePair<string, Transform>> All() { return nodes; }

        /// <summary>Footstep surface from the collider below the player: 0 stone, 1 dirt, 2 grass, 3 wood, 4 wet.</summary>
        public int SurfaceAt(Collider c, Vector3 worldPos)
        {
            if (c == null) return 0;
            string n = c.name;
            if (n.StartsWith("COL_Wood", StringComparison.Ordinal)) return 3;
            if (n.StartsWith("COL_Wet", StringComparison.Ordinal)) return 4;
            if (n == "COL_Terrain")
            {
                if (surfaceMap == null || !surfaceMap.isReadable) return 2;
                Vector3 b = BlenderPoint(worldPos);
                float u = Mathf.InverseLerp(-72f, 84f, b.x), v = Mathf.InverseLerp(-90f, 74f, b.y);
                Color px = surfaceMap.GetPixelBilinear(u, v);
                int id = Mathf.RoundToInt(px.r * 255f / 40f);
                return Mathf.Clamp(id, 0, 4);
            }
            return 0;
        }

        /// <summary>True when the point lies in the named audio / lighting zone.</summary>
        public bool InZone(string zone, Vector3 p)
        {
            Bounds b;
            return Zones.TryGetValue(zone, out b) && b.Contains(p);
        }
    }

    /// <summary>Soft flicker for lantern / brazier point lights; Level fades the light in and out (lit at dusk, doused at day).</summary>
    public class LanternFlicker : MonoBehaviour
    {
        public float Strength = 1f;
        public float Level = 1f, Target = 1f;
        /// <summary>Extra brightness factor set from outside (the light wells follow the sky: Atmosphere).</summary>
        public float Scale = 1f;
        public float FadeSeconds = 1.6f;
        Light lamp;
        float seed, baseIntensity;
        Renderer flame;

        void Start()
        {
            lamp = GetComponent<Light>();
            baseIntensity = lamp != null ? lamp.intensity : 1f;
            seed = transform.position.x * 3.1f + transform.position.z * 1.7f;
        }

        public void Bind(Renderer flameRenderer) { flame = flameRenderer; }

        public void Set(bool on, bool instant)
        {
            Target = on ? 1f : 0f;
            if (instant) Level = Target;
        }

        void Update()
        {
            if (lamp == null) return;
            Level = Mathf.MoveTowards(Level, Target, Time.deltaTime / Mathf.Max(0.05f, FadeSeconds));
            float n = Mathf.PerlinNoise(seed, Time.time * 1.7f);
            // a second, quicker flutter: a draught catching the flame (strong for torches, nothing for grate light)
            float q = Mathf.PerlinNoise(seed + 7.3f, Time.time * 6.1f);
            float k = 1f + (n - 0.5f) * 0.24f * Strength + (q - 0.5f) * 0.1f * Mathf.Max(0f, Strength - 1f);
            // a newly lit flame catches: it overshoots a little before it settles
            float catchUp = Level < 1f && Target > 0.5f ? 1f + 0.25f * Mathf.Sin(Level * Mathf.PI) : 1f;
            lamp.intensity = baseIntensity * k * Level * catchUp * Scale;
            lamp.enabled = Level > 0.01f && Scale > 0.01f;
            if (flame != null) flame.enabled = Level > 0.05f;
        }
    }
}
