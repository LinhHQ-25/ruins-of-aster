// Ruins of Aster — temple of light (I-4): roof shutter, three bronze mirrors (the third stands outside in the west garden and
// answers through the north window), the amber glass on its swing frame, a sunbeam traced every frame from the real mirror
// poses, passing clouds, and the sun stele that answers only to steady amber light. The faded banner (uv6 behind it) too.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class LightView : View
    {
        const float MirrorRadius = 0.46f, ReceiverRadius = 0.34f;
        readonly List<Vector3> points = new List<Vector3>();
        MeshRenderer beamRenderer;
        Mesh beamMesh;
        MaterialPropertyBlock block;
        float beamIntensity, receiverGlow, steady;
        bool shutterOpen, solved;
        float lastClock;
        bool shownShaft;
        public bool TraceHitsReceiver { get; private set; }
        public float Steady { get { return steady; } }
        Vector3 skylight;
        Color beamColor = new Color(1f, 0.92f, 0.75f);

        public override void Init(Expedition g)
        {
            base.Init(g);
            block = new MaterialPropertyBlock();
            var go = new GameObject("Sunbeam (traced)");
            go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            beamRenderer = go.AddComponent<MeshRenderer>();
            beamRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            beamRenderer.receiveShadows = false;
            beamRenderer.sharedMaterial = Resources.Load<Material>("FX/SunRay");
            beamMesh = new Mesh { name = "Sunbeam" };
            beamMesh.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = beamMesh;
            skylight = P("P_Skylight");
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            shutterOpen = s.shutterOpen;
            solved = s.lightSolved;
            Open("A_Shutter", s.shutterOpen, instant);
            Open("I_ShutterLever_Arm", s.shutterOpen, instant);
            for (int i = 0; i < Puzzle.Mirrors; i++)
            {
                Step("A_MirrorYoke" + i, s.mirrors[i], instant);
                Open("A_MirrorPin" + i, s.lightSolved, instant);
            }
            Open("A_AmberFrame", !s.amber, instant);        // at rest the pane hangs in the skylight beam
            if (instant) { receiverGlow = s.lightSolved ? 1f : 0f; steady = 0f; }
            lastClock = s.seconds;
            Open("A_SideGateS", s.lightSolved, instant);
            Open("A_SideGateN", s.lightSolved, instant);
            Open("A_Banner", s.bannerLifted, instant);
            shownShaft = s.shutterOpen && s.chapter == 1;
            SetSkylightBeam(shownShaft);
        }

        void SetSkylightBeam(bool on)
        {
            var t = rig.Node("FX_BeamSkylight");
            if (t == null) return;
            var r = t.GetComponent<Renderer>();
            if (r != null) r.enabled = on;
        }

        public void OpenShutter()
        {
            Throw("I_ShutterLever_Arm", "I_ShutterLever");
            Later(0.35f, () =>
            {
                Open("A_Shutter", true, false, 2.4f);
                sound.PlayAt("shutter_open", P("A_Shutter"), 0.9f);
            });
            shutterOpen = true;
        }

        public void TurnMirror(int i, int notch)
        {
            Step("A_MirrorYoke" + i, notch, false);
            sound.PlayAt("mirror_rotate", P("I_Mirror" + i), 0.9f, Random.Range(0.96f, 1.04f));
        }

        public void SwingAmber(bool inBeam)
        {
            Open("A_AmberFrame", !inBeam, false, 1.4f);
            sound.PlayAt("hinge_creak", P("I_Amber"), 0.8f, inBeam ? 1.05f : 0.95f);
            Later(1.3f, () => sound.PlayAt("stone_click", P("I_Amber"), 0.5f, 1.4f));
        }

        public void LiftBanner()
        {
            Open("A_Banner", true, false, 2.2f);
            sound.PlayAt("cloth_rustle", P("I_Banner"), 0.9f);
        }

        public bool MirrorsBusy
        {
            get
            {
                for (int i = 0; i < Puzzle.Mirrors; i++) { var m = M("A_MirrorYoke" + i); if (m != null && m.Busy) return true; }
                var a = M("A_AmberFrame");
                return a != null && a.Busy;
            }
        }

        public List<Shot> SolvedSequence()
        {
            var shots = new List<Shot>();
            Vector3 rc = P("P_ReceiverTarget");
            shots.Add(new Shot(B(-12.6f, -4.8f, 2.6f), rc + Vector3.up * 0.2f, 1.3f, 2.6f, () =>
            {
                for (int i = 0; i < Puzzle.Mirrors; i++) Open("A_MirrorPin" + i, true, false);
                sound.PlayAt("pins_lock", P("I_Mirror1"), 0.8f);
                sound.PlayAt("light_receive", rc, 1f);
                sound.Stinger("stinger_discovery", 0.7f);
            }));
            Vector3 gate = (P("A_SideGateS") + P("A_SideGateN")) * 0.5f;
            shots.Add(new Shot(B(9.8f, -7.6f, 2.4f), B(16.2f, -4.3f, 1.7f), 1.8f, 3.0f, () =>
            {
                Open("A_SideGateS", true, false, 2.6f);
                Open("A_SideGateN", true, false, 2.8f);
                sound.PlayAt("gate_open", gate, 0.85f, 1.08f);
            }));
            return shots;
        }

        void LateUpdate()
        {
            if (rig == null || game.State == null) return;
            var s = game.State;
            float dt = Time.deltaTime;
            // the hold counts on the game clock: it stands still while panels, cinematics or AR pause the world
            float sdt = s.seconds - lastClock;
            lastClock = s.seconds;
            if (sdt < 0f || sdt > 0.25f) sdt = 0f;
            float sun = game.Atmos.SunFactor * (s.chapter == 1 ? 1f : 0f);
            // the light follows the shutter leaves as they part
            var sh = M("A_Shutter");
            float parted = sh == null || Mathf.Abs(sh.Amount) < 1e-4f ? (shutterOpen ? 1f : 0f) : Mathf.Clamp01(sh.Value / sh.Amount);
            beamIntensity = Mathf.MoveTowards(beamIntensity, shutterOpen ? sun * parted : 0f, dt * 0.9f);
            // the dusty shaft under the skylight appears once the leaves are almost open
            bool shaft = shutterOpen && s.chapter == 1 && parted > 0.85f;
            if (shaft != shownShaft) { shownShaft = shaft; SetSkylightBeam(shaft); }
            // steady amber light on the stele: counted only while the sun is out and the beam really arrives
            bool ready = !s.lightSolved && Puzzle.LightReady(s) && !MirrorsBusy && game.WorldRunning;
            if (ready && TraceHitsReceiver && game.Atmos.SunClear && sdt > 0f)
            {
                steady += sdt;
                if (steady >= Puzzle.LightHoldSeconds) { steady = 0f; game.ConfirmLight(); }
            }
            else if (sdt > 0f || !ready)
            {
                steady = Mathf.MoveTowards(steady, 0f, dt * 2.5f);
            }
            float glowTarget = s.lightSolved ? 1f : steady / Puzzle.LightHoldSeconds * 0.7f + (TraceHitsReceiver ? 0.12f * beamIntensity : 0f);
            receiverGlow = Mathf.MoveTowards(receiverGlow, glowTarget, dt * (s.lightSolved ? 0.6f : 2f));
            SetGlow("A_ReceiverGlow", receiverGlow * 2.2f);
            if (beamIntensity <= 0.001f)
            {
                beamRenderer.enabled = false;
                TraceHitsReceiver = false;
                return;
            }
            Trace();
            BuildBeamMesh();
            beamRenderer.enabled = true;
            var amber = M("A_AmberFrame");
            bool paneIn = s.amber && (amber == null || !amber.Busy);
            Color target = paneIn ? new Color(1f, 0.62f, 0.2f) : new Color(1f, 0.93f, 0.78f);
            beamColor = Color.Lerp(beamColor, target, dt * 4f);
            beamRenderer.GetPropertyBlock(block);
            block.SetFloat("_Intensity", 0.55f * beamIntensity);
            block.SetColor("_Color", beamColor);
            beamRenderer.SetPropertyBlock(block);
        }

        /// <summary>Skylight › mirror 0 › mirror 1 › (north window) › mirror 2 › sun stele, using the current transforms.</summary>
        void Trace()
        {
            points.Clear();
            TraceHitsReceiver = false;
            Vector3 o = skylight;
            Vector3 d = rig.SunDirection;
            points.Add(o);
            for (int i = 0; i < Puzzle.Mirrors; i++)
            {
                var yoke = rig.Node("A_MirrorYoke" + i);
                var nrm = rig.Node("A_MirrorYoke" + i + "_N");
                if (yoke == null || nrm == null) break;
                Vector3 c = yoke.position;
                Vector3 n = (nrm.position - c).normalized;
                float denom = Vector3.Dot(d, n);
                if (Mathf.Abs(denom) < 1e-4f) break;
                float t = Vector3.Dot(c - o, n) / denom;
                if (t <= 0.05f) break;
                Vector3 hit = o + d * t;
                if ((hit - c).magnitude > MirrorRadius || denom > 0f) break;
                points.Add(hit);
                o = hit;
                d = Vector3.Reflect(d, n).normalized;
                if (i == Puzzle.Mirrors - 1)
                {
                    Vector3 rc = P("P_ReceiverTarget");
                    Vector3 toR = rc - o;
                    float along = Vector3.Dot(toR, d);
                    if (along > 0f && (toR - d * along).magnitude <= ReceiverRadius)
                    {
                        TraceHitsReceiver = true;
                        points.Add(o + d * along);
                        return;
                    }
                }
            }
            RaycastHit hitInfo;
            if (Physics.Raycast(o + d * 0.05f, d, out hitInfo, 30f, ~((1 << 2) | (1 << 4)), QueryTriggerInteraction.Ignore))
                points.Add(hitInfo.point);
            else
                points.Add(o + d * 30f);
        }

        void BuildBeamMesh()
        {
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var tris = new List<int>();
            for (int i = 0; i + 1 < points.Count; i++)
            {
                Vector3 a = points[i], b = points[i + 1];
                Vector3 d = b - a;
                if (d.sqrMagnitude < 1e-4f) continue;
                Vector3 dn = d.normalized;
                float w0 = i == 0 ? 0.62f : 0.42f, w1 = 0.40f;
                Vector3 s1 = Vector3.Cross(dn, Vector3.up);
                if (s1.sqrMagnitude < 1e-4f) s1 = Vector3.right;
                s1.Normalize();
                Vector3 s2 = Vector3.Cross(dn, s1).normalized;
                foreach (var sd in new[] { s1, s2 })
                {
                    int k = v.Count;
                    v.Add(a - sd * w0); v.Add(a + sd * w0); v.Add(b + sd * w1); v.Add(b - sd * w1);
                    uv.Add(new Vector2(0, 1)); uv.Add(new Vector2(1, 1)); uv.Add(new Vector2(1, 0)); uv.Add(new Vector2(0, 0));
                    tris.Add(k); tris.Add(k + 1); tris.Add(k + 2);
                    tris.Add(k); tris.Add(k + 2); tris.Add(k + 3);
                }
            }
            beamMesh.Clear();
            beamMesh.SetVertices(v);
            beamMesh.SetUVs(0, uv);
            beamMesh.SetTriangles(tris, 0);
            beamMesh.RecalculateBounds();
        }
    }
}
