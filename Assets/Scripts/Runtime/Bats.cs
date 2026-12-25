using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    /// <summary>
    /// Bats at night (bản 8). As the light goes they come out of the roofs of the ruined halls and hunt over the site:
    /// each one flits in quick, jinking loops round a roof or a courtyard, now and then crosses to another, and every so
    /// often one swoops past a few metres over the explorer's head. Wings flap fast with a glide now and then; bodies
    /// bank into their turns and veer off walls (a short ray ahead against the level's collision boxes). By day they are
    /// gone (they fade in with the night and out at dawn). Each bat is one tiny mesh whose wing vertices are moved on the
    /// CPU (14 bats on PC, 7 on phones: a few dozen vertices a frame).
    /// </summary>
    public sealed class Bats : MonoBehaviour
    {
        sealed class Bat
        {
            public Transform t;
            public MeshRenderer r;
            public Mesh mesh;
            public Vector3 pos, vel;
            public int home;
            public float phase, rate, radius, height, speed, flap, flapRate, glide, retarget, seed;
            public bool swoop;
        }

        readonly List<Bat> bats = new List<Bat>();
        readonly List<Vector3> homes = new List<Vector3>();
        Transform cam;
        Material mat;
        Vector3[] baseV;
        float shown;
        System.Random rng = new System.Random(4242);
        static readonly int NightId = Shader.PropertyToID("_AsterNight");

        float R(float a, float b) { return a + (float)rng.NextDouble() * (b - a); }

        public void Init(WorldRig rig, Transform camera, bool mobile)
        {
            cam = camera;
            // hunting grounds: over the roofs of the old buildings (and the open courts beside them)
            foreach (var kv in rig.All())
            {
                if (!kv.Key.StartsWith("ENV_", System.StringComparison.Ordinal) || !kv.Key.Contains("Roof")) continue;
                var rr = kv.Value.GetComponentsInChildren<Renderer>(true);
                if (rr.Length == 0) continue;
                Bounds b = rr[0].bounds;
                foreach (var x in rr) b.Encapsulate(x.bounds);
                homes.Add(new Vector3(b.center.x, b.max.y + 1.5f, b.center.z));
            }
            if (homes.Count == 0)
            {
                var c = rig.Node("ENV_Court");
                homes.Add((c != null ? c.position : Vector3.zero) + Vector3.up * 6f);
            }
            Shader sh = Shader.Find("Aster/Decal");
            if (sh == null) sh = Shader.Find("Legacy Shaders/Transparent/Diffuse");
            if (sh == null) return;
            mat = new Material(sh) { name = "Bat", color = new Color(0.09f, 0.07f, 0.065f, 1f) };
            if (mat.HasProperty("_Wrap")) mat.SetFloat("_Wrap", 0.3f);
            mat.renderQueue = 2995;
            BuildBase();
            int n = mobile ? 7 : 14;
            for (int i = 0; i < n; i++) bats.Add(MakeBat(i));
        }

        // body along +z (head forward), wings in the x–z plane; wing vertices 0..4 left, 5..9 right are animated
        void BuildBase()
        {
            baseV = new[]
            {
                // left wing: root front, root back, elbow, tip, two trailing scallops (membrane between finger bones)
                new Vector3(-0.02f, 0f, 0.03f), new Vector3(-0.02f, 0f, -0.05f), new Vector3(-0.1f, 0.01f, 0.04f),
                new Vector3(-0.19f, 0f, -0.01f), new Vector3(-0.12f, 0f, -0.07f),
                // right wing (mirrored)
                new Vector3(0.02f, 0f, 0.03f), new Vector3(0.02f, 0f, -0.05f), new Vector3(0.1f, 0.01f, 0.04f),
                new Vector3(0.19f, 0f, -0.01f), new Vector3(0.12f, 0f, -0.07f),
                // body: nose, back, belly sides, ears
                new Vector3(0f, 0f, 0.07f), new Vector3(0f, 0f, -0.07f), new Vector3(-0.022f, -0.01f, 0f), new Vector3(0.022f, -0.01f, 0f),
                new Vector3(0f, 0.02f, 0.01f), new Vector3(-0.012f, 0.03f, 0.06f), new Vector3(0.012f, 0.03f, 0.06f),
            };
        }

        static readonly int[] Tris =
        {
            // left wing membrane
            0, 2, 1,  2, 3, 4,  2, 4, 1,
            // right wing membrane
            5, 6, 7,  7, 9, 8,  7, 6, 9,
            // body
            10, 12, 14,  10, 14, 13,  11, 14, 12,  11, 13, 14,  10, 13, 12,  11, 12, 13,
            // ears
            10, 15, 14,  10, 14, 16,
        };

        Bat MakeBat(int i)
        {
            var go = new GameObject("Bat " + i);
            go.transform.SetParent(transform, false);
            var b = new Bat { t = go.transform };
            b.mesh = new Mesh { name = "Bat" };
            b.mesh.MarkDynamic();
            b.mesh.vertices = baseV;
            b.mesh.triangles = Tris;
            b.mesh.RecalculateNormals();
            b.mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 0.6f);
            go.AddComponent<MeshFilter>().sharedMesh = b.mesh;
            b.r = go.AddComponent<MeshRenderer>();
            b.r.sharedMaterial = mat;
            b.r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            b.r.receiveShadows = false;
            b.home = rng.Next(homes.Count);
            b.radius = R(3f, 7f);
            b.height = R(-1f, 3f);
            b.rate = R(0.5f, 0.9f) * (rng.NextDouble() < 0.5 ? 1f : -1f);
            b.phase = R(0f, 100f);
            b.speed = R(5f, 7.5f);
            b.flapRate = R(9f, 13f);
            b.seed = R(0f, 50f);
            b.retarget = R(6f, 18f);
            b.pos = homes[b.home] + new Vector3(R(-4f, 4f), R(0f, 3f), R(-4f, 4f));
            b.vel = Random.onUnitSphere * b.speed;
            float s = R(1.05f, 1.45f);                     // a little larger than life, so they read at night
            go.transform.localScale = Vector3.one * s;
            go.SetActive(false);
            return b;
        }

        void Update()
        {
            if (mat == null) return;
            float night = Shader.GetGlobalFloat(NightId);
            float want = night > 0.55f ? 1f : 0f;
            shown = Mathf.MoveTowards(shown, want, Time.deltaTime * 0.25f);
            int active = Mathf.RoundToInt(bats.Count * shown);
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            float tm = Time.time;
            for (int i = 0; i < bats.Count; i++)
            {
                var b = bats[i];
                bool on = i < active;
                if (b.t.gameObject.activeSelf != on) b.t.gameObject.SetActive(on);
                if (!on) continue;
                Step(b, dt, tm);
            }
        }

        void Step(Bat b, float dt, float tm)
        {
            // where it wants to be: a wobbling loop round its hunting ground, or a pass over the explorer
            b.retarget -= dt;
            if (b.retarget <= 0f)
            {
                b.retarget = R(7f, 20f);
                b.swoop = cam != null && rng.NextDouble() < 0.18;
                if (!b.swoop && rng.NextDouble() < 0.4) b.home = rng.Next(homes.Count);
                b.radius = R(3f, 7f);
                b.rate = -b.rate;
            }
            b.phase += dt * b.rate * b.speed / Mathf.Max(2f, b.radius);
            Vector3 centre;
            float radius = b.radius;
            if (b.swoop && cam != null)
            {
                centre = cam.position + Vector3.up * 3.2f;
                radius = 5f;
            }
            else centre = homes[b.home] + Vector3.up * b.height;
            float jx = Mathf.PerlinNoise(b.seed, tm * 0.9f) - 0.5f, jy = Mathf.PerlinNoise(b.seed + 7f, tm * 1.3f) - 0.5f;
            Vector3 goal = centre + new Vector3(Mathf.Cos(b.phase) * radius, jy * 2.5f + Mathf.Sin(b.phase * 2.3f) * 0.8f, Mathf.Sin(b.phase) * radius)
                         + new Vector3(jx, 0f, -jx) * 3f;
            Vector3 desired = (goal - b.pos);
            desired = desired.sqrMagnitude > 0.01f ? desired.normalized * b.speed : b.vel;
            // quick jinks (insects)
            if (rng.NextDouble() < dt * 1.5) b.vel += Random.insideUnitSphere * b.speed * 0.8f;
            b.vel = Vector3.Lerp(b.vel, desired, 1f - Mathf.Exp(-dt * 3.2f));
            // veer off walls, roofs and the ground
            RaycastHit h;
            float sp = b.vel.magnitude;
            if (sp > 0.01f && Physics.Raycast(b.pos, b.vel / sp, out h, 2.2f, ~((1 << 2) | (1 << 4)), QueryTriggerInteraction.Ignore))
                b.vel = Vector3.Reflect(b.vel, h.normal) * 0.8f + h.normal * b.speed * 0.6f + Vector3.up * 1.5f;
            if (b.vel.sqrMagnitude > b.speed * b.speed * 2.2f) b.vel = b.vel.normalized * b.speed * 1.48f;
            Vector3 prevVel = b.vel;
            b.pos += b.vel * dt;
            // pose: along its flight, banked into the turn
            Vector3 fwd = b.vel.sqrMagnitude > 0.01f ? b.vel.normalized : b.t.forward;
            float turn = Vector3.SignedAngle(Vector3.ProjectOnPlane(b.t.forward, Vector3.up), Vector3.ProjectOnPlane(fwd, Vector3.up), Vector3.up) / Mathf.Max(dt, 1e-3f);
            Quaternion look = Quaternion.LookRotation(fwd, Vector3.up) * Quaternion.Euler(0f, 0f, Mathf.Clamp(-turn * 0.12f, -60f, 60f));
            b.t.SetPositionAndRotation(b.pos, Quaternion.Slerp(b.t.rotation, look, 1f - Mathf.Exp(-dt * 12f)));
            // wings: fast flaps, a short glide now and then
            b.glide = Mathf.MoveTowards(b.glide, Mathf.PerlinNoise(b.seed + 3f, tm * 0.4f) > 0.68f ? 1f : 0f, dt * 4f);
            b.flap += dt * b.flapRate * Mathf.PI * 2f * (1f - 0.85f * b.glide);
            float ang = Mathf.Lerp(Mathf.Sin(b.flap) * 62f, 8f, b.glide);
            Animate(b, ang);
        }

        readonly Vector3[] work = new Vector3[17];

        void Animate(Bat b, float ang)
        {
            // fold each wing up/down about the body axis; the outer vertices swing further (the wing bends at the elbow)
            Quaternion qL = Quaternion.AngleAxis(-ang, Vector3.forward), qR = Quaternion.AngleAxis(ang, Vector3.forward);
            Quaternion qL2 = Quaternion.AngleAxis(-ang * 1.35f, Vector3.forward), qR2 = Quaternion.AngleAxis(ang * 1.35f, Vector3.forward);
            for (int i = 0; i < baseV.Length; i++) work[i] = baseV[i];
            work[2] = qL * baseV[2]; work[3] = qL2 * baseV[3]; work[4] = qL * baseV[4];
            work[7] = qR * baseV[7]; work[8] = qR2 * baseV[8]; work[9] = qR * baseV[9];
            b.mesh.vertices = work;
            b.mesh.RecalculateNormals();
        }
    }
}
