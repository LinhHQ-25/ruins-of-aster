using UnityEngine;

namespace Aster
{
    /// <summary>
    /// The moonbeam from the observatory mirror to the sacred pool (bản 8), drawn as lit air (Aster/MoonShaft) instead of
    /// two crossed glowing quads. Its strength follows the weather: under the chapter-II rain cloud it is only a faint,
    /// cold trace; where the cloud breaks (Atmosphere.CloudBreak, opened by the moon cinematic) it comes through clearly.
    /// It also "breathes" slowly, brighter and dimmer, as thinner and thicker cloud drifts across the moon. Fades in
    /// quickly and out slowly. Falls back to the old BeamStrip if the shader is missing.
    /// </summary>
    public sealed class MoonShaft : MonoBehaviour
    {
        Expedition game;
        MeshRenderer mr;
        Material mat;
        BeamStrip fallback;
        Vector3 from, to;
        float shown, target;
        float seed;

        /// <summary>Full strength with the cloud open; under full overcast it is cut to about 40 %.</summary>
        public float Intensity = 0.34f;
        public Color Color = new Color(0.62f, 0.72f, 0.92f);
        /// <summary>Extra dimming once its work is done (the pool drained): the trace stays, a little fainter.</summary>
        public float Residual = 1f;

        public static MoonShaft Create(Expedition g, Transform parent, Vector3 from, Vector3 to)
        {
            var go = new GameObject("Moon shaft");
            go.transform.SetParent(parent, false);
            var m = go.AddComponent<MoonShaft>();
            m.Build(g, from, to);
            return m;
        }

        void Build(Expedition g, Vector3 a, Vector3 b)
        {
            game = g;
            from = a;
            to = b;
            seed = Random.Range(0f, 100f);
            Shader sh = Shader.Find("Aster/MoonShaft");
            if (sh == null)
            {
                fallback = BeamStrip.Create("Moon beam", transform, Resources.Load<Material>("FX/MoonRay") ?? Resources.Load<Material>("FX/SunRay"));
                fallback.Width0 = 0.5f;
                fallback.Width1 = 1.1f;
                fallback.Color = Color;
                fallback.Intensity = 0.2f;
                fallback.SetPoints(new[] { a, b });
                return;
            }
            mat = new Material(sh) { name = "Moon Shaft" };
            Vector3 d = b - a;
            float len = d.magnitude;
            float r0 = 0.35f, r1 = 0.95f;
            transform.position = a;
            transform.rotation = Quaternion.LookRotation(d / Mathf.Max(len, 1e-3f), Mathf.Abs(d.normalized.y) > 0.95f ? Vector3.forward : Vector3.up);
            var mesh = new Mesh { name = "Moon Shaft" };
            // a cone a little wider than the light so the soft halo is never cut by it; open at both ends is fine, the
            // back faces of the side cover every pixel the beam can light
            const int sides = 18;
            var v = new Vector3[(sides + 1) * 2];
            var tri = new int[sides * 6];
            for (int i = 0; i <= sides; i++)
            {
                float ang = i * Mathf.PI * 2f / sides;
                var c = new Vector3(Mathf.Cos(ang), Mathf.Sin(ang), 0f);
                v[i * 2] = c * (r0 * 2.6f) - Vector3.forward * 0.5f;
                v[i * 2 + 1] = c * (r1 * 2.6f) + Vector3.forward * (len + 0.3f);
            }
            for (int i = 0; i < sides; i++)
            {
                int k = i * 2;
                tri[i * 6] = k; tri[i * 6 + 1] = k + 1; tri[i * 6 + 2] = k + 2;
                tri[i * 6 + 3] = k + 1; tri[i * 6 + 4] = k + 3; tri[i * 6 + 5] = k + 2;
            }
            mesh.vertices = v;
            mesh.triangles = tri;
            mesh.RecalculateBounds();
            gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            mr = gameObject.AddComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            mr.receiveShadows = false;
            mr.enabled = false;
            mat.SetVector("_AxisO", a);
            mat.SetVector("_AxisD", d / Mathf.Max(len, 1e-3f));
            mat.SetVector("_Shape", new Vector4(len, r0, r1, 0f));
        }

        public void Show(bool on, bool instant = false)
        {
            target = on ? 1f : 0f;
            if (instant) shown = target;
            if (fallback != null) fallback.Show(on, instant);
        }

        public bool Visible { get { return shown > 0.01f; } }

        void LateUpdate()
        {
            if (fallback != null || mat == null) return;
            float dt = Time.deltaTime;
            // in quickly (the cloud parts), out slowly (it closes again)
            shown = Mathf.MoveTowards(shown, target, dt * (target > shown ? 0.7f : 0.2f));
            if (shown <= 0.005f) { mr.enabled = false; return; }
            var atm = game != null ? game.Atmos : null;
            float overcast = atm != null ? atm.Overcast : 0f;
            float rain = atm != null ? atm.Rain : 0f;
            // weather: about 40 % of the strength under the full rain deck (a soft trace, still there); thin cloud drifting across
            float weather = Mathf.Lerp(1f, 0.42f, overcast);
            float tm = Time.time * 0.11f + seed;
            float drift = 0.78f + 0.22f * (0.5f + 0.5f * Mathf.Sin(tm * 1.7f) * Mathf.Sin(tm * 0.63f + 1.3f));
            // colder and greyer when the moon is behind cloud
            Color c = Color.Lerp(Color, new Color(0.55f, 0.6f, 0.7f), overcast * 0.6f);
            mr.enabled = true;
            mat.SetColor("_Color", c);
            mat.SetFloat("_Intensity", Intensity * shown * weather * drift * Residual);
            mat.SetFloat("_Rain", rain * (atm != null ? atm.Outdoor : 1f));
        }
    }
}
