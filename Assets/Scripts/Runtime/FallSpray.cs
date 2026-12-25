// Ruins of Aster — white water where a fall lands (bản 8). Every falling sheet of water (material M_WaterFall) gets, at
// the line where it meets the water or stone below, a soft mist that billows up and drifts and a burst of fine droplets
// thrown out and falling back. They run only while that sheet is showing water (its _Fill / _Drain / _Fade and renderer
// state, as WaterView drives them), and fade in and out with it.
// Second pass: the landing spot is worked out from the sheet's pivot (at its lip) and its bounds (the world meshes are
// not readable at run time in a build): a jet travels as far again past the middle of its bounds as the middle lies
// past the lip. Where it lands in a pool or basin (whose level may rise and fall) the spray rides on that water's
// surface and adds froth and spreading rings; on stone it only splashes.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Aster
{
    public class FallSpray : MonoBehaviour
    {
        class Fall
        {
            public Renderer r;
            public ParticleSystem mist, drops, froth, rings, splash;
            public float mistRate, dropRate, frothRate, ringRate, splashRate, k;
            public Vector3 land;           // landing point (y = foot of the sheet)
            public Renderer pool;          // the water it lands in, if any
        }

        readonly List<Fall> falls = new List<Fall>();
        MaterialPropertyBlock block;
        static readonly int FillId = Shader.PropertyToID("_Fill"), DrainId = Shader.PropertyToID("_Drain"), FadeId = Shader.PropertyToID("_Fade");

        public void Init(WorldRig rig, bool mobile)
        {
            block = new MaterialPropertyBlock();
            var mistMat = Resources.Load<Material>("FX/Mist");
            var dropMat = Resources.Load<Material>("FX/Splash");
            if (mistMat == null || dropMat == null || rig.Root == null) return;
            var ringMat = new Material(mistMat) { name = "Fall Rings" };
            ringMat.mainTexture = RingTexture(128);
            var all = rig.Root.GetComponentsInChildren<MeshRenderer>(true);
            var waters = new List<Renderer>();
            foreach (var r in all)
            {
                var m = r.sharedMaterial;
                if (m != null && m.name.StartsWith("M_Water", System.StringComparison.Ordinal) && !m.name.StartsWith("M_WaterFall", System.StringComparison.Ordinal))
                    waters.Add(r);
            }
            foreach (var r in all)
            {
                var m = r.sharedMaterial;
                if (m == null || !m.name.StartsWith("M_WaterFall", System.StringComparison.Ordinal)) continue;
                Bounds bb = r.bounds;
                if (bb.size.y < 0.15f) continue;                      // a flat film over a sill, not a fall
                Vector3 c = bb.center, piv = r.transform.position;
                Vector3 off = c - piv; off.y = 0f;
                Vector3 land = new Vector3(c.x, bb.min.y, c.z);
                Vector3 across;
                if (off.magnitude > 0.06f && off.magnitude < Mathf.Max(bb.extents.x, bb.extents.z) * 1.2f)
                {
                    land += off * 0.85f;
                    across = Vector3.Cross(Vector3.up, off.normalized);
                }
                else across = bb.size.x >= bb.size.z ? Vector3.right : Vector3.forward;
                float width = Mathf.Clamp((Mathf.Abs(across.x) * bb.size.x + Mathf.Abs(across.z) * bb.size.z) * 0.8f, 0.25f, 3f);
                var f = new Fall { r = r, land = land };
                // the water it lands in: a pool whose plan covers the landing point and lies between the foot and the lip
                float best = float.NegativeInfinity;
                foreach (var w in waters)
                {
                    Bounds wb = w.bounds;
                    if (land.x < wb.min.x - 0.05f || land.x > wb.max.x + 0.05f || land.z < wb.min.z - 0.05f || land.z > wb.max.z + 0.05f) continue;
                    if (wb.size.y > 0.5f || wb.center.y > piv.y || wb.center.y < bb.min.y - 1.5f) continue;
                    if (wb.center.y > best) { best = wb.center.y; f.pool = w; }
                }
                float scale = mobile ? 0.5f : 1f;
                float sz = Mathf.Clamp(width, 0.4f, 1.2f);
                f.mistRate = 7f * width * scale;
                f.dropRate = 26f * width * scale;
                f.frothRate = 16f * width * scale;
                f.ringRate = 5f * width * scale;
                f.splashRate = 14f * width * scale;
                f.mist = Mist(land, across, width, sz, mistMat, mobile ? 30 : 70);
                f.drops = Drops(land, across, width, dropMat, mobile ? 50 : 140);
                f.froth = Froth(land, across, width, sz, mistMat, mobile ? 30 : 70);
                f.rings = Rings(land, across, width, sz, ringMat, mobile ? 12 : 26);
                f.splash = Splash(land, across, width, sz, mistMat, mobile ? 24 : 60);
                falls.Add(f);
            }
        }

        static Texture2D RingTexture(int size)
        {
            var px = new Color32[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float dx = (x + 0.5f) / size * 2f - 1f, dy = (y + 0.5f) / size * 2f - 1f;
                    float d = Mathf.Sqrt(dx * dx + dy * dy);
                    float ring = Mathf.Exp(-Mathf.Pow((d - 0.82f) / 0.07f, 2f)) + 0.35f * Mathf.Exp(-Mathf.Pow((d - 0.66f) / 0.05f, 2f));
                    px[y * size + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(ring) * 255f));
                }
            var t = new Texture2D(size, size, TextureFormat.RGBA32, true) { name = "Fall Ring", wrapMode = TextureWrapMode.Clamp };
            t.SetPixels32(px);
            t.Apply(true, true);
            return t;
        }

        // froth: soft white patches lying on the water where the jet goes in, spreading out and thinning
        ParticleSystem Froth(Vector3 at, Vector3 along, float width, float sz, Material mat, int max)
        {
            var ps = Make("Fall Froth", at, along, mat, max);
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(1.0f, 1.8f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.08f, 0.3f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.18f * sz, 0.42f * sz);
            main.startColor = new Color(0.95f, 0.98f, 0.97f, 0.75f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, Mathf.PI * 2f);
            var sh = ps.shape;
            sh.shapeType = ParticleSystemShapeType.Circle;
            sh.radius = Mathf.Max(0.08f, width * 0.3f);
            sh.radiusThickness = 0.6f;
            sh.rotation = new Vector3(90f, 0f, 0f);              // the disc lies on the water, particles spread outward
            var szl = ps.sizeOverLifetime;
            szl.enabled = true;
            szl.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.7f, 1f, 1.7f));
            var rot = ps.rotationOverLifetime;
            rot.enabled = true;
            rot.z = new ParticleSystem.MinMaxCurve(-0.4f, 0.4f);
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.15f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.HorizontalBillboard;
            return ps;
        }

        // rings spreading on the water round the landing point
        ParticleSystem Rings(Vector3 at, Vector3 along, float width, float sz, Material mat, int max)
        {
            var ps = Make("Fall Rings", at, along, mat, max);
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(0.9f, 1.5f);
            main.startSpeed = 0f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.12f * sz, 0.25f * sz);
            main.startColor = new Color(0.9f, 0.97f, 0.97f, 0.45f);
            var sh = ps.shape;
            sh.shapeType = ParticleSystemShapeType.Box;
            sh.scale = new Vector3(width * 0.7f, 0.01f, 0.15f);
            var szl = ps.sizeOverLifetime;
            szl.enabled = true;
            szl.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.EaseInOut(0f, 1f, 1f, 5f));
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0.9f, 0f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.HorizontalBillboard;
            return ps;
        }

        // (bản 9b) the white burst where the water hits: puffs of churned water thrown up and falling back at once, on water
        // and on stone alike (the landing used to show only a faint mist, so a jet seemed to vanish into the floor)
        ParticleSystem Splash(Vector3 at, Vector3 along, float width, float sz, Material mat, int max)
        {
            var ps = Make("Fall Splash", at, along, mat, max);
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(0.35f, 0.7f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.35f, 0.9f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.1f * sz, 0.28f * sz);
            main.startColor = new Color(0.96f, 0.99f, 1f, 0.6f);
            main.gravityModifier = 0.55f;
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, Mathf.PI * 2f);
            var sh = ps.shape;
            sh.shapeType = ParticleSystemShapeType.Cone;
            sh.angle = 24f;
            sh.radius = 0.04f;
            sh.scale = new Vector3(width * 5f, 1f, 1.2f);
            sh.rotation = new Vector3(-90f, 0f, 0f);
            var szl = ps.sizeOverLifetime;
            szl.enabled = true;
            szl.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.6f, 1f, 1.5f));
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0.9f, 0f), new GradientAlphaKey(0.6f, 0.4f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            return ps;
        }

        ParticleSystem Mist(Vector3 at, Vector3 along, float width, float sz, Material mat, int max)
        {
            var ps = Make("Fall Mist", at, along, mat, max);
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(1.2f, 2.2f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.15f, 0.45f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.3f * sz, 0.7f * sz);
            main.startColor = new Color(1f, 1f, 1f, 0.22f);
            main.gravityModifier = -0.03f;
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, Mathf.PI * 2f);
            var sh = ps.shape;
            sh.shapeType = ParticleSystemShapeType.Box;
            sh.scale = new Vector3(width * 0.8f, 0.05f, 0.25f);
            sh.rotation = new Vector3(0f, 0f, 0f);
            var szl = ps.sizeOverLifetime;
            szl.enabled = true;
            szl.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.6f, 1f, 1.6f));
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.2f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            var vel = ps.velocityOverLifetime;
            vel.enabled = true;
            vel.space = ParticleSystemSimulationSpace.World;
            vel.x = new ParticleSystem.MinMaxCurve(-0.12f, 0.12f);
            vel.y = new ParticleSystem.MinMaxCurve(0.05f, 0.25f);
            vel.z = new ParticleSystem.MinMaxCurve(-0.12f, 0.12f);
            return ps;
        }

        ParticleSystem Drops(Vector3 at, Vector3 along, float width, Material mat, int max)
        {
            var ps = Make("Fall Droplets", at, along, mat, max);
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(0.35f, 0.7f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.9f, 1.9f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.025f, 0.06f);
            main.startColor = new Color(0.95f, 0.98f, 1f, 0.75f);
            main.gravityModifier = 0.9f;
            var sh = ps.shape;
            sh.shapeType = ParticleSystemShapeType.Cone;
            sh.angle = 38f;
            sh.radius = 0.05f;
            sh.radiusThickness = 1f;
            sh.scale = new Vector3(width * 6f, 1f, 1.5f);   // the cone's disc stretched along the landing line
            sh.rotation = new Vector3(-90f, 0f, 0f);         // throw upward
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            return ps;
        }

        ParticleSystem Make(string name, Vector3 at, Vector3 along, Material mat, int max)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.position = at + Vector3.up * 0.03f;
            Vector3 fwd = Vector3.Cross(along, Vector3.up);
            if (fwd.sqrMagnitude < 1e-4f) fwd = Vector3.forward;
            go.transform.rotation = Quaternion.LookRotation(fwd.normalized, Vector3.up);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.maxParticles = max;
            main.playOnAwake = false;
            main.loop = true;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission;
            em.rateOverTime = 0f;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
            r.sortingFudge = 3f;
            ps.Play();
            return ps;
        }

        void Update()
        {
            float dt = Time.deltaTime;
            foreach (var f in falls)
            {
                float target = 0f;
                if (f.r != null && f.r.enabled && f.r.gameObject.activeInHierarchy)
                {
                    var m = f.r.sharedMaterial;
                    f.r.GetPropertyBlock(block);
                    float fill = block.HasFloat(FillId) ? block.GetFloat(FillId) : (m != null && m.HasProperty(FillId) ? m.GetFloat(FillId) : 1f);
                    float drain = block.HasFloat(DrainId) ? block.GetFloat(DrainId) : 0f;
                    float fade = block.HasFloat(FadeId) ? block.GetFloat(FadeId) : 1f;
                    target = Mathf.Clamp01((fill - 0.85f) / 0.15f) * (1f - Mathf.Clamp01(drain / 0.2f)) * Mathf.Clamp01(fade);
                }
                f.k = Mathf.MoveTowards(f.k, target, dt * 0.8f);
                // ride on the water it lands in (its level rises and falls); froth and rings only on water
                float y = f.land.y;
                bool wet = false;
                if (f.pool != null && f.pool.enabled && f.pool.gameObject.activeInHierarchy)
                {
                    f.pool.GetPropertyBlock(block);
                    float pf = block.HasFloat(FadeId) ? block.GetFloat(FadeId) : 1f;
                    float wy = f.pool.bounds.center.y;
                    if (pf > 0.3f && wy > f.land.y - 0.05f) { y = wy; wet = true; }
                }
                Vector3 at = new Vector3(f.land.x, y + 0.03f, f.land.z);
                f.mist.transform.position = at;
                f.drops.transform.position = at;
                f.froth.transform.position = at + Vector3.up * 0.005f;
                f.rings.transform.position = at;
                f.splash.transform.position = at;
                var em1 = f.mist.emission;
                em1.rateOverTime = f.mistRate * f.k;
                var em2 = f.drops.emission;
                em2.rateOverTime = f.dropRate * f.k;
                var em3 = f.froth.emission;
                em3.rateOverTime = (wet ? 1f : 0.45f) * f.frothRate * f.k;     // on stone: a little white froth running off
                var em5 = f.splash.emission;
                em5.rateOverTime = f.splashRate * f.k;
                var em4 = f.rings.emission;
                em4.rateOverTime = wet ? f.ringRate * f.k : 0f;
            }
        }
    }
}
