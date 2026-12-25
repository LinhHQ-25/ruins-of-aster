// Ruins of Aster — shared base of the AR / desk scenes and small helpers to build their content from world meshes.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public abstract class ArScene
    {
        protected ArHost host;
        protected Expedition game;
        protected Transform root;
        public int Variant;

        public abstract string Title { get; }
        public virtual string PlaceHint { get { return "Soi camera chậm rãi xuống mặt bàn hoặc mặt sàn trước mặt."; } }
        public virtual string PlacedName { get { return "hiện vật"; } }
        public virtual bool PhoneOk { get { return true; } }
        public virtual bool SkyMode { get { return false; } }
        public virtual bool LockOrbit { get { return false; } }
        public virtual float PhoneScale { get { return 1f; } }
        public virtual float DeskScale { get { return 1f; } }
        public virtual string DeskAnchor { get { return "P_DeskCenter"; } }
        public virtual float DeskDistance { get { return 1.2f; } }
        public virtual float DeskMinDistance { get { return 0.45f; } }
        public virtual float DeskMaxDistance { get { return 3.5f; } }
        public virtual float DeskPitch { get { return 38f; } }
        public virtual float DeskPivotHeight { get { return 0.1f; } }
        public abstract string StartHint(ArMode mode);

        public static ArScene Create(int id, int variant)
        {
            ArScene s;
            switch (id)
            {
                case 1: s = new DiscScene(); break;
                case 2: s = new DioramaScene(); break;
                case 3: s = new SkyScene(); break;
                case 4: s = new TabletScene(); break;
                case 5: s = variant == 0 ? (ArScene)new DigScene() : new SteleScene(); break;
                case 6: s = new ShowcaseScene(); break;
                case 7: s = new SiteScene(); break;
                default: return null;
            }
            s.Variant = variant;
            return s;
        }

        /// <summary>Lets the scene read the game state before it begins (its title is shown first).</summary>
        public void Prepare(Expedition g) { if (game == null) game = g; }

        public void Begin(ArHost h, Transform stage)
        {
            host = h;
            game = h.Game;
            root = new GameObject(GetType().Name).transform;
            root.SetParent(stage, false);
            Build();
            SetLayer(root, ArHost.Layer);
        }

        protected abstract void Build();
        public virtual void Tick(float dt) { }
        public virtual bool OnTap(Ray ray) { return false; }
        public virtual bool OnDrag(Vector2 delta, Ray ray) { return false; }
        public virtual void Dispose() { }

        protected ExpeditionState S { get { return game.State; } }
        protected Vector3 CamPos { get { return host.Cam != null ? host.Cam.transform.position : Vector3.zero; } }

        // ------------------------------------------------------------------ helpers
        public static void SetLayer(Transform t, int layer)
        {
            t.gameObject.layer = layer;
            for (int i = 0; i < t.childCount; i++) SetLayer(t.GetChild(i), layer);
        }

        /// <summary>Copies the meshes of a world node (pose relative to the node's pivot) under `parent`.</summary>
        public static Transform CloneMeshes(Transform src, Transform parent, string name, bool shadows = true)
        {
            var holder = new GameObject(name).transform;
            holder.SetParent(parent, false);
            if (src == null) return holder;
            foreach (var r in src.GetComponentsInChildren<MeshRenderer>(true))
            {
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                if (r.name.StartsWith("COL") || r.name.StartsWith("TRIG_")) continue;
                var go = new GameObject(r.name);
                go.transform.SetParent(holder, false);
                go.transform.localPosition = Quaternion.Inverse(src.rotation) * (r.transform.position - src.position);
                go.transform.localRotation = Quaternion.Inverse(src.rotation) * r.transform.rotation;
                go.transform.localScale = r.transform.lossyScale;
                go.AddComponent<MeshFilter>().sharedMesh = mf.sharedMesh;
                var mr = go.AddComponent<MeshRenderer>();
                mr.sharedMaterials = r.sharedMaterials;
                mr.shadowCastingMode = shadows ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            return holder;
        }

        static readonly Dictionary<string, Material> mats = new Dictionary<string, Material>();

        /// <summary>A world material by name (M_Sandstone, M_Bronze …), found on any renderer of the imported world.</summary>
        public static Material WorldMat(WorldRig rig, string name)
        {
            Material m;
            if (mats.TryGetValue(name, out m) && m != null) return m;
            foreach (var r in rig.Root.GetComponentsInChildren<Renderer>(true))
                foreach (var sm in r.sharedMaterials)
                    if (sm != null && (sm.name == name || sm.name.StartsWith(name + " "))) { mats[name] = sm; return sm; }
            return null;
        }

        protected GameObject Box(string name, Transform parent, Vector3 localPos, Vector3 size, Material mat, bool collider = true)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localScale = size;
            if (!collider) Object.Destroy(go.GetComponent<Collider>());
            var r = go.GetComponent<Renderer>();
            if (mat != null) r.sharedMaterial = mat;
            return go;
        }

        protected GameObject Cyl(string name, Transform parent, Vector3 localPos, float radius, float height, Material mat, bool collider = true)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localScale = new Vector3(radius * 2f, height * 0.5f, radius * 2f);
            if (!collider) Object.Destroy(go.GetComponent<Collider>());
            if (mat != null) go.GetComponent<Renderer>().sharedMaterial = mat;
            return go;
        }

        /// <summary>A glyph block on an arbitrary local frame of `parent` (centre, outward normal, writing right, half sizes).</summary>
        protected GlyphPlate Write(string id, Transform parent, Vector3 c, Vector3 n, Vector3 r, float halfW, float halfH, List<int> cells, GlyphInk ink, int maxRows = 3)
        {
            var f = new GlyphFrame { c = parent.TransformPoint(c), n = parent.TransformDirection(n).normalized, r = parent.TransformDirection(r).normalized,
                                     halfW = halfW * parent.lossyScale.x, halfH = halfH * parent.lossyScale.x, parent = parent };
            f.u = Vector3.Cross(f.n, f.r);
            var p = GlyphPlate.Create(id, parent, f.n, f.r, GlyphPlate.Layout(f, cells, 0.92f, maxRows), ink, 0.002f * parent.lossyScale.x);
            p.gameObject.layer = ArHost.Layer;
            return p;
        }

        protected List<int> Cells(string insId)
        {
            var ins = Lexicon.Find(insId);
            return ins == null ? new List<int>() : GlyphAtlas.Cells(S, ins.text(S));
        }

        protected Collider Hit(Ray ray)
        {
            RaycastHit h;
            if (Physics.Raycast(ray, out h, 40f, 1 << ArHost.Layer, QueryTriggerInteraction.Collide)) return h.collider;
            return null;
        }

        protected bool HitPoint(Ray ray, out RaycastHit h)
        {
            return Physics.Raycast(ray, out h, 40f, 1 << ArHost.Layer, QueryTriggerInteraction.Collide);
        }

        protected static float Smooth(float k) { k = Mathf.Clamp01(k); return k * k * (3f - 2f * k); }

        /// <summary>Viewing test used by look-to-read: the camera stands in front of a face (normal toward it) and close enough.</summary>
        protected bool Facing(Vector3 centre, Vector3 normal, float minDot, float maxDist)
        {
            Vector3 d = CamPos - centre;
            float dist = d.magnitude;
            if (dist > maxDist || dist < 0.05f) return false;
            return Vector3.Dot(d / dist, normal.normalized) >= minDot;
        }
    }
}
