// Ruins of Aster — a light beam drawn as crossed quads along a polyline (dawn light, moonlight, the mirror maze beam).
using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    public class BeamStrip : MonoBehaviour
    {
        MeshRenderer mr;
        Mesh mesh;
        MaterialPropertyBlock block;
        public float Width0 = 0.3f, Width1 = 0.26f;
        public Color Color = Color.white;
        public float Intensity = 0.5f;
        float shown, target;
        readonly List<Vector3> pts = new List<Vector3>();

        public static BeamStrip Create(string name, Transform parent, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            var b = go.AddComponent<BeamStrip>();
            b.mr = go.AddComponent<MeshRenderer>();
            b.mr.sharedMaterial = mat;
            b.mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            b.mr.receiveShadows = false;
            b.mesh = new Mesh { name = name };
            b.mesh.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = b.mesh;
            b.block = new MaterialPropertyBlock();
            b.mr.enabled = false;
            return b;
        }

        public void Show(bool on, bool instant = false)
        {
            target = on ? 1f : 0f;
            if (instant) shown = target;
        }

        public bool Visible { get { return shown > 0.01f; } }

        public void SetPoints(IList<Vector3> p)
        {
            pts.Clear();
            pts.AddRange(p);
            Rebuild();
        }

        void Rebuild()
        {
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var tris = new List<int>();
            for (int i = 0; i + 1 < pts.Count; i++)
            {
                Vector3 a = pts[i], b = pts[i + 1];
                Vector3 d = b - a;
                if (d.sqrMagnitude < 1e-4f) continue;
                Vector3 dn = d.normalized;
                float w0 = i == 0 ? Width0 : Width1, w1 = Width1;
                Vector3 s1 = Vector3.Cross(dn, Vector3.up);
                if (s1.sqrMagnitude < 1e-4f) s1 = Vector3.right;
                s1.Normalize();
                Vector3 s2 = Vector3.Cross(dn, s1).normalized;
                foreach (var sd in new[] { s1, s2 })
                {
                    int k = v.Count;
                    v.Add(transform.InverseTransformPoint(a - sd * w0)); v.Add(transform.InverseTransformPoint(a + sd * w0));
                    v.Add(transform.InverseTransformPoint(b + sd * w1)); v.Add(transform.InverseTransformPoint(b - sd * w1));
                    uv.Add(new Vector2(0, 1)); uv.Add(new Vector2(1, 1)); uv.Add(new Vector2(1, 0)); uv.Add(new Vector2(0, 0));
                    tris.Add(k); tris.Add(k + 1); tris.Add(k + 2);
                    tris.Add(k); tris.Add(k + 2); tris.Add(k + 3);
                }
            }
            mesh.Clear();
            mesh.SetVertices(v);
            mesh.SetUVs(0, uv);
            mesh.SetTriangles(tris, 0);
            mesh.RecalculateBounds();
        }

        void LateUpdate()
        {
            shown = Mathf.MoveTowards(shown, target, Time.deltaTime * 1.2f);
            mr.enabled = shown > 0.005f && pts.Count > 1;
            if (!mr.enabled) return;
            mr.GetPropertyBlock(block);
            block.SetFloat("_Intensity", Intensity * shown);
            block.SetColor("_Color", Color);
            mr.SetPropertyBlock(block);
        }
    }
}
