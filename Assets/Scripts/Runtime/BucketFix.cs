using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    /// <summary>
    /// Water inside the counterweight bucket by the workshop (bản 8). The bucket is an open pail (SourceArt
    /// exp_mechs.py, A_Bucket: pivot at the rim centre, inner floor 0.41 m below it); the basin's stream pours into it.
    /// The water appears once the stream reaches it and rises as the bucket fills and sinks (read from how far the bucket
    /// has dropped, so a loaded save shows it full).
    /// </summary>
    public sealed class BucketFix : MonoBehaviour
    {
        const float Drop = 1.35f;           // layout BUCKET drop
        const int N = 20;
        Transform bucket;
        Transform water;
        Renderer waterR, pour;
        Mover mover;
        Vector3 up, start;
        MaterialPropertyBlock block;
        static readonly int FillId = Shader.PropertyToID("_Fill");

        public void Init(WorldRig rig)
        {
            bucket = rig.Node("A_Bucket");
            if (bucket == null) return;
            up = rig.BlenderDir(0, 0, 1);
            start = bucket.position;
            mover = bucket.GetComponent<Mover>();
            Shader decal = Shader.Find("Aster/Decal");
            if (decal == null) return;
            var wv = new List<Vector3>();
            var wuv = new List<Vector2>();
            var wt = new List<int>();
            wv.Add(Vector3.zero); wuv.Add(new Vector2(0.5f, 0.5f));
            for (int i = 0; i <= N; i++)
            {
                float a = i * Mathf.PI * 2f / N;
                wv.Add(new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)));
                wuv.Add(new Vector2(0.5f + Mathf.Cos(a) * 0.5f, 0.5f + Mathf.Sin(a) * 0.5f));
                if (i > 0) { wt.Add(0); wt.Add(i + 1); wt.Add(i); }
            }
            var wm = new Mesh { name = "Bucket Water" };
            wm.SetVertices(wv); wm.SetUVs(0, wuv); wm.SetTriangles(wt, 0); wm.RecalculateNormals(); wm.RecalculateBounds();
            var wgo = new GameObject("Bucket Water");
            water = wgo.transform;
            water.SetParent(bucket, false);
            water.rotation = Quaternion.FromToRotation(Vector3.up, up.normalized);
            wgo.AddComponent<MeshFilter>().sharedMesh = wm;
            waterR = wgo.AddComponent<MeshRenderer>();
            waterR.sharedMaterial = new Material(decal) { name = "Bucket Water", color = new Color(0.16f, 0.25f, 0.23f, 0.88f) };
            waterR.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            waterR.enabled = false;
            var pt = rig.Node("W_BucketPour");
            if (pt != null) pour = pt.GetComponent<Renderer>();
            block = new MaterialPropertyBlock();
        }

        void Update()
        {
            if (bucket == null || water == null) return;
            float f = mover != null && Mathf.Abs(mover.Amount) > 1e-4f ? Mathf.Clamp01(mover.Value / mover.Amount)
                                                                : Mathf.Clamp01(Vector3.Dot(start - bucket.position, up.normalized) / Drop);
            bool flowing = false;
            if (pour != null && pour.enabled && pour.gameObject.activeInHierarchy)
            {
                pour.GetPropertyBlock(block);
                flowing = block.HasFloat(FillId) && block.GetFloat(FillId) > 0.2f;
            }
            bool show = flowing || f > 0.02f;
            waterR.enabled = show;
            if (!show) return;
            float h = Mathf.Lerp(-0.36f, -0.08f, Mathf.Clamp01(f * 1.4f));
            float r = Mathf.Lerp(0.2f, 0.235f, Mathf.InverseLerp(-0.41f, -0.05f, h)) + 0.004f;
            water.position = bucket.position + up * h;
            water.localScale = new Vector3(r, 1f, r) * (1f / Mathf.Max(1e-4f, up.magnitude));
        }

    }
}
