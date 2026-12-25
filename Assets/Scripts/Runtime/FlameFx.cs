// Ruins of Aster — live fire for the braziers, torches and lamps (bản 9).
//
// The flames used to be solid emissive cones from the world file: a bright, motionless spike on every brazier. Each one is
// now a few small particle systems built at run time where the cone was (the cone itself is hidden):
//   · tongues  — upright soft sprites that rise, narrow and redden as they go (additive), swayed by a little noise;
//   · glow     — a faint halo round the fire (the light scattering in the smoky air);
//   · embers   — a spark now and then off coals and pitch (braziers and torches);
//   · smoke    — thin grey-brown smoke above open fire, still drifting a few seconds after it is doused.
// Lamps behind glass only get small tongues and the glow. Everything follows the lamp's LanternFlicker (lit / doused, the
// catch when it is lit) and sleeps when far from the camera, so a phone pays only for the fires nearby.
using UnityEngine;
using UnityEngine.Rendering;

namespace Aster
{
    public class FlameFx : MonoBehaviour
    {
        enum Kind { Brazier, Torch, Lamp }

        LanternFlicker flick;
        Renderer source;
        Kind kind;
        ParticleSystem tongues, glow, embers, smoke;
        float rTongues, rGlow, rEmbers, rSmoke, sizeTongues;
        float smoulder, wakeT, seed;
        bool awake = true;
        Transform cam;

        static Material flameMat, sparkMat, smokeMat, hideMat;
        static Transform root;
        static Texture2D flameTex, softTex;

        /// <summary>Replaces the cone flame of this renderer with live fire. Returns null when the renderer has no flame.</summary>
        public static FlameFx Attach(Renderer flameRenderer, LanternFlicker flicker, string lightKind)
        {
            if (flameRenderer == null) return null;
            if (root != null)
                foreach (var old in root.GetComponentsInChildren<FlameFx>())
                    if (old.source == flameRenderer) Destroy(old.gameObject);   // attached again (a new expedition)
            var mf = flameRenderer.GetComponent<MeshFilter>();
            var mesh = mf != null ? mf.sharedMesh : null;
            if (mesh == null) return null;
            Materials();
            // the flame part of the mesh: the submesh drawn with the flame material (lamps also hold their wick / candle)
            var mats = flameRenderer.sharedMaterials;
            Bounds local = mesh.bounds;
            bool found = false;
            for (int i = 0; i < mats.Length && i < mesh.subMeshCount; i++)
            {
                if (mats[i] == null || mats[i].name.IndexOf("Flame", System.StringComparison.OrdinalIgnoreCase) < 0) continue;
                local = mesh.GetSubMesh(i).bounds;
                mats[i] = hideMat;
                found = true;
            }
            if (!found && mats.Length > 1) return null;
            if (!found) for (int i = 0; i < mats.Length; i++) mats[i] = hideMat;
            flameRenderer.sharedMaterials = mats;
            // world box of the old cone: where the fire sits and how big it is
            var m = flameRenderer.transform.localToWorldMatrix;
            Bounds w = new Bounds(m.MultiplyPoint3x4(local.center), Vector3.zero);
            for (int c = 0; c < 8; c++)
            {
                Vector3 p = local.center + Vector3.Scale(local.extents, new Vector3((c & 1) == 0 ? -1 : 1, (c & 2) == 0 ? -1 : 1, (c & 4) == 0 ? -1 : 1));
                w.Encapsulate(m.MultiplyPoint3x4(p));
            }
            // (bản 9b) a plain world-space object: under the imported flame node (mirrored / rotated by the Blender → Unity
            // axis change) some fires were drawn flipped, the lamp tongues streaming down out of the glass
            if (root == null) root = new GameObject("Live fires").transform;
            var go = new GameObject("Fire " + flameRenderer.name);
            go.transform.SetParent(root, false);
            go.transform.position = new Vector3(w.center.x, w.min.y, w.center.z);
            go.transform.rotation = Quaternion.identity;
            go.transform.localScale = Vector3.one;
            var fx = go.AddComponent<FlameFx>();
            fx.source = flameRenderer;
            Kind k = lightKind != null && lightKind.StartsWith("brazier") ? Kind.Brazier : lightKind == "torch" ? Kind.Torch : Kind.Lamp;
            fx.Build(flicker, k, Mathf.Max(w.size.x, w.size.z), w.size.y);
            return fx;
        }

        void Build(LanternFlicker f, Kind k, float width, float height)
        {
            flick = f;
            kind = k;
            seed = transform.position.x * 1.3f + transform.position.z * 0.7f;
            width = Mathf.Clamp(width, 0.012f, 0.6f);
            height = Mathf.Clamp(height, 0.03f, 0.8f);
            bool open = k != Kind.Lamp;
            // ---- tongues
            tongues = MakePs("Tongues", flameMat, k == Kind.Lamp ? 10 : 36);
            {
                var main = tongues.main;
                main.startLifetime = k == Kind.Lamp ? new ParticleSystem.MinMaxCurve(0.35f, 0.55f) : new ParticleSystem.MinMaxCurve(0.35f, 0.6f);
                main.startSpeed = new ParticleSystem.MinMaxCurve(height * 0.6f, height * 1.1f);
                main.startSize3D = true;
                sizeTongues = k == Kind.Lamp ? width * 1.15f : width * 0.72f;
                main.startSizeX = new ParticleSystem.MinMaxCurve(sizeTongues * 0.8f, sizeTongues * 1.1f);
                main.startSizeY = new ParticleSystem.MinMaxCurve(sizeTongues * 1.2f, sizeTongues * 1.7f);
                main.startSizeZ = 1f;
                main.startRotation = new ParticleSystem.MinMaxCurve(-0.12f, 0.12f);
                main.startColor = Color.white;
                var sh = tongues.shape;
                sh.enabled = true;
                sh.shapeType = ParticleSystemShapeType.Cone;
                sh.angle = k == Kind.Lamp ? 2f : 6f;
                sh.radius = k == Kind.Lamp ? width * 0.08f : width * 0.26f;
                sh.rotation = new Vector3(-90f, 0f, 0f);                      // the cone opens upward
                // born a little above the old cone's base: the fire sits on the coals / wick, never below the bowl's rim
                sh.position = new Vector3(0f, k == Kind.Lamp ? height * 0.1f : height * 0.18f, 0f);
                var sz = tongues.sizeOverLifetime;
                sz.enabled = true;
                sz.size = new ParticleSystem.MinMaxCurve(1f, new AnimationCurve(new Keyframe(0f, 0.65f), new Keyframe(0.18f, 1f), new Keyframe(1f, 0.22f)));
                var col = tongues.colorOverLifetime;
                col.enabled = true;
                var g = new Gradient();
                g.SetKeys(new[] { new GradientColorKey(new Color(1f, 0.86f, 0.58f), 0f), new GradientColorKey(new Color(1f, 0.72f, 0.32f), 0.2f),
                                  new GradientColorKey(new Color(1f, 0.46f, 0.12f), 0.6f), new GradientColorKey(new Color(0.75f, 0.2f, 0.05f), 1f) },
                          new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(0.7f, 0.18f), new GradientAlphaKey(0.45f, 0.6f), new GradientAlphaKey(0f, 1f) });
                col.color = g;
                var nz = tongues.noise;
                nz.enabled = true;
                nz.quality = ParticleSystemNoiseQuality.Low;
                nz.strength = k == Kind.Lamp ? width * 0.4f : width * 0.9f;
                nz.frequency = 2.2f;
                nz.scrollSpeed = 1.4f;
                rTongues = k == Kind.Brazier ? 44f : k == Kind.Torch ? 32f : 18f;
                var r = tongues.GetComponent<ParticleSystemRenderer>();
                r.renderMode = ParticleSystemRenderMode.VerticalBillboard;
            }
            // ---- glow
            glow = MakePs("Glow", sparkMat, 5);
            {
                var main = glow.main;
                main.startLifetime = 0.6f;
                main.startSpeed = 0f;
                float gs = k == Kind.Lamp ? Mathf.Max(0.08f, width * 4f) : width * 1.7f;
                main.startSize = new ParticleSystem.MinMaxCurve(gs * 0.9f, gs * 1.1f);
                main.startColor = new Color(1f, 0.55f, 0.2f, k == Kind.Lamp ? 0.12f : 0.09f);
                var sh = glow.shape;
                sh.enabled = true;
                sh.shapeType = ParticleSystemShapeType.Sphere;
                sh.radius = 0.001f;
                sh.position = new Vector3(0f, 0f, 0f);
                // centred well above the base: the halo never shows under the bowl or out of the bottom of a lamp
                glow.transform.localPosition = Vector3.up * (k == Kind.Lamp ? height * 0.55f : height * 0.75f);
                var col = glow.colorOverLifetime;
                col.enabled = true;
                var g = new Gradient();
                g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                          new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.4f), new GradientAlphaKey(0f, 1f) });
                col.color = g;
                rGlow = 7f;
            }
            if (open)
            {
                // ---- embers
                embers = MakePs("Embers", sparkMat, 10);
                {
                    var main = embers.main;
                    main.startLifetime = new ParticleSystem.MinMaxCurve(0.8f, 1.9f);
                    main.startSpeed = new ParticleSystem.MinMaxCurve(0.35f, 0.9f);
                    main.startSize = new ParticleSystem.MinMaxCurve(0.012f, 0.026f);
                    main.startColor = new Color(1f, 0.62f, 0.22f, 1f);
                    main.gravityModifier = -0.02f;
                    var sh = embers.shape;
                    sh.enabled = true;
                    sh.shapeType = ParticleSystemShapeType.Cone;
                    sh.angle = 14f;
                    sh.radius = width * 0.3f;
                    sh.rotation = new Vector3(-90f, 0f, 0f);
                    var col = embers.colorOverLifetime;
                    col.enabled = true;
                    var g = new Gradient();
                    g.SetKeys(new[] { new GradientColorKey(new Color(1f, 0.75f, 0.35f), 0f), new GradientColorKey(new Color(1f, 0.3f, 0.06f), 1f) },
                              new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(0.8f, 0.6f), new GradientAlphaKey(0f, 1f) });
                    col.color = g;
                    var nz = embers.noise;
                    nz.enabled = true;
                    nz.quality = ParticleSystemNoiseQuality.Low;
                    nz.strength = 0.35f;
                    nz.frequency = 1.6f;
                    rEmbers = k == Kind.Brazier ? 2.6f : 1.2f;
                }
                // ---- smoke
                smoke = MakePs("Smoke", smokeMat, 16);
                {
                    var main = smoke.main;
                    main.startLifetime = new ParticleSystem.MinMaxCurve(2.6f, 4.2f);
                    main.startSpeed = new ParticleSystem.MinMaxCurve(0.22f, 0.38f);
                    main.startSize = new ParticleSystem.MinMaxCurve(width * 0.7f, width * 1.1f);
                    main.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f);
                    main.startColor = new Color(0.16f, 0.145f, 0.13f, 1f);
                    var sh = smoke.shape;
                    sh.enabled = true;
                    sh.shapeType = ParticleSystemShapeType.Cone;
                    sh.angle = 8f;
                    sh.radius = width * 0.2f;
                    sh.rotation = new Vector3(-90f, 0f, 0f);
                    smoke.transform.localPosition = Vector3.up * height * 0.75f;
                    var sz = smoke.sizeOverLifetime;
                    sz.enabled = true;
                    sz.size = new ParticleSystem.MinMaxCurve(1f, new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(1f, 3.4f)));
                    var rot = smoke.rotationOverLifetime;
                    rot.enabled = true;
                    rot.z = new ParticleSystem.MinMaxCurve(-0.4f, 0.4f);
                    var col = smoke.colorOverLifetime;
                    col.enabled = true;
                    var g = new Gradient();
                    g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                              new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(0.2f, 0.18f), new GradientAlphaKey(0.08f, 0.6f), new GradientAlphaKey(0f, 1f) });
                    col.color = g;
                    var nz = smoke.noise;
                    nz.enabled = true;
                    nz.quality = ParticleSystemNoiseQuality.Low;
                    nz.strength = 0.18f;
                    nz.frequency = 0.5f;
                    nz.scrollSpeed = 0.2f;
                    rSmoke = k == Kind.Brazier ? 2.4f : 1.3f;
                }
            }
            float lv = flick != null ? flick.Level : 1f;
            smoulder = 0f;
            Rates(lv, 0f);
            if (lv > 0.05f) PlayAll(true);
        }

        ParticleSystem MakePs(string name, Material mat, int max)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.maxParticles = max;
            main.playOnAwake = false;
            main.loop = true;
            main.prewarm = true;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.scalingMode = ParticleSystemScalingMode.Shape;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
            r.lightProbeUsage = LightProbeUsage.Off;
            r.reflectionProbeUsage = ReflectionProbeUsage.Off;
            return ps;
        }

        void PlayAll(bool on)
        {
            foreach (var ps in new[] { tongues, glow, embers, smoke })
            {
                if (ps == null) continue;
                if (on && !ps.isPlaying) ps.Play(true);
                else if (!on && ps.isPlaying) ps.Stop(true, ParticleSystemStopBehavior.StopEmitting);
            }
        }

        void Rates(float lv, float smokeLv)
        {
            float jit = 0.85f + 0.3f * Mathf.PerlinNoise(seed, Time.time * 2.3f);
            SetRate(tongues, rTongues * lv * jit);
            SetRate(glow, rGlow * lv);
            if (embers != null) SetRate(embers, rEmbers * lv);
            if (smoke != null) SetRate(smoke, rSmoke * smokeLv);
            if (tongues != null)
            {
                // the fire breathes: a little taller / shorter with the draught (the same slow noise as the light)
                var main = tongues.main;
                main.startSizeYMultiplier = 0.85f + 0.3f * Mathf.PerlinNoise(seed + 3.1f, Time.time * 1.7f);
            }
        }

        static void SetRate(ParticleSystem ps, float r)
        {
            if (ps == null) return;
            var em = ps.emission;
            em.rateOverTimeMultiplier = Mathf.Max(0f, r);
        }

        void Update()
        {
            if (source == null) { Destroy(gameObject); return; }               // the world it burned in is gone
            float dt = Time.deltaTime;
            // far from the camera: stop simulating (a phone pays only for the fires nearby)
            wakeT -= dt;
            if (wakeT <= 0f)
            {
                wakeT = 0.5f + Random.value * 0.2f;
                if (cam == null && Camera.main != null) cam = Camera.main.transform;
                bool near = cam == null || (cam.position - transform.position).sqrMagnitude < 55f * 55f;
                if (near != awake)
                {
                    awake = near;
                    foreach (var ps in new[] { tongues, glow, embers, smoke })
                    {
                        if (ps == null) continue;
                        var r = ps.GetComponent<ParticleSystemRenderer>();
                        r.enabled = near;
                        if (near) ps.Play(true); else ps.Pause(true);
                    }
                }
            }
            if (!awake) return;
            float lv = flick != null ? flick.Level : 1f;
            bool lit = lv > 0.05f;
            // after it is doused the coals smoke on for a few seconds
            if (lit) smoulder = 1f;
            else smoulder = Mathf.MoveTowards(smoulder, 0f, dt / 6f);
            Rates(lit ? lv : 0f, lit ? lv : smoulder * 0.8f);
            bool any = lit || smoulder > 0f;
            foreach (var ps in new[] { tongues, glow, embers, smoke })
                if (ps != null && any && !ps.isPlaying) ps.Play(true);
        }

        // ================================================================== materials and textures (made once)
        static void Materials()
        {
            if (flameMat != null) return;
            flameTex = MakeFlameTexture();
            softTex = MakeSoftTexture();
            var add = Resources.Load<Material>("FX/Firefly");             // Aster/ParticleAdd: additive, vertex colour × texture alpha
            var blend = Resources.Load<Material>("FX/Mist");              // Aster/Particle: alpha blended
            flameMat = new Material(add) { name = "Flame (live)", mainTexture = flameTex };
            flameMat.SetFloat("_Blink", 0f);
            flameMat.SetFloat("_Boost", 1.45f);
            sparkMat = new Material(add) { name = "Spark (live)", mainTexture = softTex };
            sparkMat.SetFloat("_Blink", 0f);
            sparkMat.SetFloat("_Boost", 1.6f);
            smokeMat = new Material(blend) { name = "Smoke (live)", mainTexture = softTex };
            smokeMat.SetFloat("_Boost", 1f);
            if (smokeMat.HasProperty("_NearFade")) { smokeMat.SetFloat("_NearFade", 0.4f); smokeMat.SetFloat("_NearFadeRange", 0.8f); }
            // the old cone keeps its slot but draws nothing (additive, zero)
            hideMat = new Material(add) { name = "Flame cone (hidden)", mainTexture = softTex };
            hideMat.SetFloat("_Boost", 0f);
            hideMat.SetFloat("_Blink", 0f);
        }

        /// <summary>One tongue of flame: a soft teardrop, round at the root, drawn up to a wavering tip.</summary>
        static Texture2D MakeFlameTexture()
        {
            const int W = 32, H = 64;
            var t = new Texture2D(W, H, TextureFormat.RGBA32, false) { name = "Flame tongue", wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[W * H];
            for (int y = 0; y < H; y++)
            {
                float v = (y + 0.5f) / H;                                     // 0 root .. 1 tip
                // half width along the tongue: swells quickly, tapers to a point
                float hw = 0.92f * Mathf.Pow(Mathf.Sin(Mathf.PI * Mathf.Pow(v, 0.55f)), 0.9f) * (1f - 0.35f * v);
                for (int x = 0; x < W; x++)
                {
                    float u = Mathf.Abs((x + 0.5f) / W * 2f - 1f);
                    // gaussian across the tongue: no hard outline anywhere, a hot middle fading into the air
                    float a = hw <= 1e-3f ? 0f : Mathf.Exp(-(u * u) / Mathf.Max(1e-4f, hw * hw) * 2.6f);
                    a *= Mathf.SmoothStep(0f, 1f, v / 0.22f);                 // soft root
                    a *= 1f - Mathf.SmoothStep(0f, 1f, (v - 0.55f) / 0.45f);  // the tip melts away
                    byte b = (byte)Mathf.RoundToInt(255f * Mathf.Clamp01(a));
                    px[y * W + x] = new Color32(255, 255, 255, b);
                }
            }
            t.SetPixels32(px);
            t.Apply(false, true);
            return t;
        }

        static Texture2D MakeSoftTexture()
        {
            const int N = 32;
            var t = new Texture2D(N, N, TextureFormat.RGBA32, false) { name = "Soft dot", wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[N * N];
            for (int y = 0; y < N; y++)
                for (int x = 0; x < N; x++)
                {
                    float dx = (x + 0.5f) / N * 2f - 1f, dy = (y + 0.5f) / N * 2f - 1f;
                    float a = Mathf.Exp(-(dx * dx + dy * dy) * 3.2f) * Mathf.Clamp01(1f - (dx * dx + dy * dy));
                    px[y * N + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(255f * a));
                }
            t.SetPixels32(px);
            t.Apply(false, true);
            return t;
        }
    }
}
