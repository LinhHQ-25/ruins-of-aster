// Ruins of Aster — marks a world object the explorer can use. What it does is decided by Expedition (single source of truth).
using UnityEngine;

namespace Aster
{
    public class Interactable : MonoBehaviour
    {
        public string id;
        /// <summary>Set by Expedition every frame the object is focused; hidden objects are never focusable.</summary>
        public bool Available = true;
        Renderer[] renderers;
        MaterialPropertyBlock block;
        float glow, glowTarget;
        static readonly int GlowId = Shader.PropertyToID("_Glow");

        void Awake()
        {
            renderers = GetComponentsInChildren<Renderer>(true);
            block = new MaterialPropertyBlock();
        }

        public void SetFocused(bool on) { glowTarget = on ? 1f : 0f; }

        /// <summary>The meshes that ARE the object (set by WorldRig): what the crosshair must be on. Empty = the collider.</summary>
        public Renderer[] Parts;
        /// <summary>How far outside a part the centre of the screen may still count (metres): a hair, for thin edges.</summary>
        public const float Tolerance = 0.02f;
        public float Pad;                            // extra margin round the parts, metres (the valve: its gearbox below the wheel)
        public const float MinSize = 0.12f;          // metres: the smallest target any part makes
        /// <summary>Test the box round all parts together (in this object's space) as well as each part.</summary>
        public bool Whole;
        Bounds wholeLocal;

        public void SetWhole()
        {
            bool first = true;
            foreach (var r in Parts)
            {
                if (r == null) continue;
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                Bounds b = mf.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 c = new Vector3((i & 1) == 0 ? b.min.x : b.max.x, (i & 2) == 0 ? b.min.y : b.max.y, (i & 4) == 0 ? b.min.z : b.max.z);
                    Vector3 p = transform.InverseTransformPoint(r.transform.TransformPoint(c));
                    if (first) { wholeLocal = new Bounds(p, Vector3.zero); first = false; } else wholeLocal.Encapsulate(p);
                }
            }
            Whole = !first;
        }

        /// <summary>Does the ray (the centre of the screen) go through one of the object's own meshes? Each mesh is tested
        /// as its own oriented box (mesh bounds in the mesh's space), not the padded trigger box used to find it.</summary>
        public bool HitPrecise(Ray ray, float maxDist, out float dist)
        {
            dist = float.MaxValue;
            bool any = false;
            float dw;
            if (Whole && RayObb(ray, transform, wholeLocal, maxDist, Pad, out dw)) { dist = dw; any = true; }
            if (Parts != null)
                foreach (var r in Parts)
                {
                    // a disabled renderer still counts: the flat ink quads of UV lines and Mai's paint are hidden helper
                    // meshes (the glyphs are drawn by separate plates), yet they are exactly where the text is. Hidden
                    // objects are kept out by Available (View.SetVisible) and by their switched-off colliders.
                    if (r == null || !r.gameObject.activeInHierarchy) continue;
                    var mf = r.GetComponent<MeshFilter>();
                    Bounds b;
                    if (mf != null && mf.sharedMesh != null) b = mf.sharedMesh.bounds;
                    else continue;
                    float d;
                    if (RayObb(ray, r.transform, b, maxDist, Pad, out d) && d < dist) { dist = d; any = true; }
                }
            if (any || (Parts != null && Parts.Length > 0)) return any;
            // no meshes of its own (sockets, inscription markers): the collider is the object
            var c = GetComponent<Collider>();
            RaycastHit hit;
            if (c != null && c.Raycast(ray, out hit, maxDist)) { dist = hit.distance; return true; }
            return false;
        }

        /// <summary>Is this world point part of the object: inside its search box or right on one of its meshes? Used
        /// to tell the level's coarse collision boxes round a mechanism (which belong to it) from a wall in front of it.</summary>
        public bool Owns(Vector3 p)
        {
            foreach (var c in GetComponents<Collider>())
            {
                if (c == null || !c.enabled || !c.isTrigger) continue;
                if (!(c is BoxCollider || c is SphereCollider || c is CapsuleCollider)) continue;
                if ((c.ClosestPoint(p) - p).sqrMagnitude < 0.05f * 0.05f) return true;
            }
            if (Whole)
            {
                var wb = wholeLocal;
                wb.Expand(0.16f / Mathf.Max(1e-4f, transform.lossyScale.magnitude / 1.732f));
                if (wb.Contains(transform.InverseTransformPoint(p))) return true;
            }
            if (Parts != null)
                foreach (var r in Parts)
                {
                    if (r == null || !r.gameObject.activeInHierarchy) continue;
                    var mf = r.GetComponent<MeshFilter>();
                    if (mf == null || mf.sharedMesh == null) continue;
                    var b = mf.sharedMesh.bounds;
                    b.Expand(0.16f / Mathf.Max(1e-4f, r.transform.lossyScale.magnitude / 1.732f));
                    if (b.Contains(r.transform.InverseTransformPoint(p))) return true;
                }
            return false;
        }

        static bool RayObb(Ray ray, Transform t, Bounds local, float maxDist, float pad, out float dist)
        {
            dist = 0f;
            // the ray in the mesh's space (scale included); the tolerance is grown in that space per axis
            Vector3 o = t.InverseTransformPoint(ray.origin);
            Vector3 dl = t.InverseTransformVector(ray.direction);
            float k = dl.magnitude;
            if (k < 1e-6f) return false;
            Vector3 dir = dl / k;                                         // local unit direction; local distance = world / k
            Vector3 ls = t.lossyScale;
            Vector3 tol = Vector3.zero;
            for (int i = 0; i < 3; i++)
            {
                // a small margin round every part, and no part thinner than MinSize: a note flat on a table or a seal half
                // a few centimetres long is found as easily as a lever
                float sc = Mathf.Max(1e-4f, Mathf.Abs(ls[i]));
                float half = local.extents[i] * sc;
                tol[i] = Mathf.Max(Tolerance + pad, MinSize * 0.5f - half) / sc;
            }
            Vector3 mn = local.min - tol, mx = local.max + tol;
            float t0 = 0f, t1 = maxDist * k;
            for (int i = 0; i < 3; i++)
            {
                float oi = o[i], di = dir[i];
                if (Mathf.Abs(di) < 1e-7f) { if (oi < mn[i] || oi > mx[i]) return false; continue; }
                float a = (mn[i] - oi) / di, b = (mx[i] - oi) / di;
                if (a > b) { float tmp = a; a = b; b = tmp; }
                if (a > t0) t0 = a;
                if (b < t1) t1 = b;
                if (t0 > t1) return false;
            }
            dist = t0 / k;
            return true;
        }

        public Bounds WorldBounds()
        {
            var c = GetComponent<Collider>();
            if (c != null) return c.bounds;
            var r = GetComponentInChildren<Renderer>();
            return r != null ? r.bounds : new Bounds(transform.position, Vector3.one * 0.3f);
        }

        void Update()
        {
            if (Mathf.Approximately(glow, glowTarget)) return;
            glow = Mathf.MoveTowards(glow, glowTarget, Time.unscaledDeltaTime * 4f);
            float pulse = glow * (0.75f + 0.25f * Mathf.Sin(Time.unscaledTime * 5f));
            if (renderers == null) return;
            foreach (var r in renderers)
            {
                if (r == null || !r.enabled) continue;
                // only tint the object's own materials, not water children
                if (r.name.StartsWith("W_")) continue;
                r.GetPropertyBlock(block);
                block.SetFloat(GlowId, pulse * 0.45f);
                r.SetPropertyBlock(block);
            }
        }
    }
}
