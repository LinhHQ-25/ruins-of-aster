// Ruins of Aster — the survey team's dynamo flashlight: held model, three lenses (white, focus, UV), battery and crank, the
// visible focus beam, and the beam probe that reports what the focus beam is held on (lumen stones, bronze eyes, the lumen
// run) and which of Mai's UV paint marks the violet cone has uncovered. The rules (charge times, battery) live in Core.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class Torch : MonoBehaviour
    {
        Expedition game;
        Explorer player;
        WorldRig rig;
        Light spot;
        Transform model, modelPivot;
        Renderer lensGlow;
        MaterialPropertyBlock block;
        float on;                   // eased 0..1 light level
        float crankAngle, crankBlend, flicker;
        bool cranking, wasOnBeforeCrank;
        float lastLensSwitch = -10f;

        // beam probe
        public struct Target { public string id; public Vector3 pos; public float seconds; public float radius; }
        readonly List<Target> targets = new List<Target>();
        string holdId;
        float holdTime;
        public string HoldId { get { return holdId; } }
        public float HoldProgress { get; private set; }     // 0..1 for the HUD ring and the stone glows
        public System.Action<string> OnCharged;             // focus beam held long enough on target id
        public System.Action<int> OnMarkSeen;               // Mai's UV mark k uncovered
        readonly string[] markNodes = { "I_Story14", "P_MaiMark1", "I_Story15", "I_Story17" };

        // visible beam (focus lens)
        MeshRenderer beamRenderer;
        Mesh beamMesh;
        float beamAlpha;
        float beamLength = 8f;
        // aiming: the torch, its light and the focus beam all point at what the crosshair is on
        Vector3 aimPoint;
        float lensDist = 0.13f;                  // lens distance from the pivot, in pivot space
        Vector3 lensOffset;                      // the lens centre off the pivot's axis, in pivot space (metres after scaling)
        const int AimMask = ~((1 << 2) | (1 << 4));

        static readonly int UvPosId = Shader.PropertyToID("_AsterUvPos"), UvDirId = Shader.PropertyToID("_AsterUvDir"),
            UvParamId = Shader.PropertyToID("_AsterUvParams"), GlowId = Shader.PropertyToID("_Glow");

        public void Init(Expedition g)
        {
            game = g;
            player = g.Player;
            rig = g.Rig;
            spot = player.Flashlight;
            block = new MaterialPropertyBlock();
            BuildModel();
            BuildBeam();
            BuildShaft();
            for (int k = 0; k < Puzzle.LumenStones; k++) AddTarget("I_Lumen" + k, 2.0f, 0.3f);
            for (int k = 0; k < Puzzle.Eyes; k++) AddTarget("I_Eye" + k, 1.6f, 0.28f);
            for (int k = 0; k < Puzzle.ShrineParts[5]; k++) AddTarget("I_Shrine5_" + k, 1.2f, 0.26f);
            Shader.SetGlobalVector(UvParamId, new Vector4(0.95f, 0.98f, 9f, 0f));
        }

        void AddTarget(string id, float seconds, float radius)
        {
            var t = rig.Node(id);
            if (t == null) return;
            targets.Add(new Target { id = id, pos = t.position, seconds = seconds, radius = radius });
        }

        void BuildModel()
        {
            var src = rig.Node("I_Flashlight");
            modelPivot = new GameObject("Held Torch").transform;
            modelPivot.SetParent(player.Hand, false);
            if (src == null) return;
            model = new GameObject("Model").transform;
            model.SetParent(modelPivot, false);
            foreach (var r in src.GetComponentsInChildren<MeshRenderer>(true))
            {
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                var go = new GameObject(r.name);
                go.transform.SetParent(model, false);
                // keep the part's pose relative to the item's pivot
                go.transform.localPosition = src.InverseTransformPoint(r.transform.position);
                go.transform.localRotation = Quaternion.Inverse(src.rotation) * r.transform.rotation;
                go.transform.localScale = r.transform.lossyScale;
                go.AddComponent<MeshFilter>().sharedMesh = mf.sharedMesh;
                var mr = go.AddComponent<MeshRenderer>();
                mr.sharedMaterials = r.sharedMaterials;
                mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                mr.receiveShadows = false;
            }
            // the torch lies on its side in the world, at an angle (it was put down skewed on the table and settled): its
            // barrel axis is neither the x nor the z axis of its node, so aligning the bounding box's long side left the
            // held torch skewed against the beam. The barrel is a solid of revolution, so the middle of its iron body's
            // bounds lies on the axis whatever the angle, and so does the middle of the glass: the axis runs from one to
            // the other. Stand the torch on that axis (lens forward, the switch kept up) and hold it by the body's middle.
            var b = Bounds(model);
            Vector3 lensLocal, bodyLocal;
            float glassSize = 0f;
            bool hasLens = LensCentre(model, out lensLocal, out glassSize);
            bool hasBody = PartCentre(model, "Iron", out bodyLocal);
            float len;
            if (hasLens && hasBody && (lensLocal - bodyLocal).sqrMagnitude > 1e-6f)
            {
                Vector3 axis = (lensLocal - bodyLocal).normalized;
                Vector3 upHint = Mathf.Abs(Vector3.Dot(axis, Vector3.up)) > 0.95f ? Vector3.right : Vector3.up;
                model.localRotation = Quaternion.Inverse(Quaternion.LookRotation(axis, upHint));
                model.localPosition = -(model.localRotation * bodyLocal);
                len = (lensLocal - bodyLocal).magnitude * 2f;
            }
            else
            {
                Vector3 longAxis = b.size.x >= b.size.z ? Vector3.right : Vector3.forward;
                model.localRotation = Quaternion.FromToRotation(longAxis, Vector3.forward);
                if (hasLens)
                {
                    Vector3 l = model.localRotation * lensLocal - model.localRotation * b.center;
                    if (l.z < 0f) model.localRotation = Quaternion.AngleAxis(180f, Vector3.up) * model.localRotation;
                }
                model.localPosition = -(model.localRotation * b.center);
                len = Mathf.Max(b.size.x, b.size.z);
            }
            float scale = len > 0.01f ? 0.24f / len : 1f;
            modelPivot.localScale = Vector3.one * scale;
            // bản 8: the glow sits on the glass itself (the torch's bounding box is off-centre because of the crank, so
            // "the middle of the front end" was beside the lens) and faces out of the lens, as a lit bulb does
            Vector3 lensPivot = hasLens ? model.localRotation * lensLocal + model.localPosition : Vector3.forward * (len * 0.5f);
            lensOffset = new Vector3(lensPivot.x, lensPivot.y, 0f);
            lensDist = lensPivot.z;
            var lens = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Destroy(lens.GetComponent<Collider>());
            lens.name = "Lens Glow";
            lens.transform.SetParent(modelPivot, false);
            lens.transform.localPosition = lensPivot + Vector3.forward * (len * 0.004f);
            lens.transform.localScale = Vector3.one * (glassSize > 0.0001f ? glassSize * 0.95f : 0.05f / scale);
            lens.transform.localRotation = Quaternion.LookRotation(Vector3.forward);
            lensGlow = lens.GetComponent<Renderer>();
            var glowMat = Resources.Load<Material>("FX/TorchLens");
            if (glowMat != null) lensGlow.sharedMaterial = glowMat;
            lensGlow.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            modelPivot.gameObject.SetActive(false);
        }

        /// <summary>Centre (in <paramref name="root"/> space) of the glass sub-mesh of the torch, i.e. its lens.</summary>
        static bool LensCentre(Transform root, out Vector3 centre, out float size)
        {
            centre = Vector3.zero;
            size = 0f;
            foreach (var mr in root.GetComponentsInChildren<MeshRenderer>())
            {
                var mf = mr.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                var mats = mr.sharedMaterials;
                for (int i = 0; i < mats.Length && i < mf.sharedMesh.subMeshCount; i++)
                {
                    if (mats[i] == null || mats[i].name.IndexOf("Glass", System.StringComparison.OrdinalIgnoreCase) < 0) continue;
                    var sb = mf.sharedMesh.GetSubMesh(i).bounds;
                    centre = root.InverseTransformPoint(mf.transform.TransformPoint(sb.center));
                    // the glass diameter: the larger cross size of its bounds in root space (the thin one is its depth)
                    Vector3 sz = root.InverseTransformVector(mf.transform.TransformVector(sb.size));
                    sz = new Vector3(Mathf.Abs(sz.x), Mathf.Abs(sz.y), Mathf.Abs(sz.z));
                    float lo = Mathf.Min(sz.x, Mathf.Min(sz.y, sz.z)), hi = Mathf.Max(sz.x, Mathf.Max(sz.y, sz.z));
                    size = sz.x + sz.y + sz.z - lo - hi;          // the middle value: a disc's diameter
                    return true;
                }
            }
            return false;
        }

        /// <summary>Centre (in <paramref name="root"/> space) of the sub-mesh whose material name contains <paramref name="mat"/>.</summary>
        static bool PartCentre(Transform root, string mat, out Vector3 centre)
        {
            centre = Vector3.zero;
            foreach (var mr in root.GetComponentsInChildren<MeshRenderer>())
            {
                var mf = mr.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                var mats = mr.sharedMaterials;
                for (int i = 0; i < mats.Length && i < mf.sharedMesh.subMeshCount; i++)
                {
                    if (mats[i] == null || mats[i].name.IndexOf(mat, System.StringComparison.OrdinalIgnoreCase) < 0) continue;
                    centre = root.InverseTransformPoint(mf.transform.TransformPoint(mf.sharedMesh.GetSubMesh(i).bounds.center));
                    return true;
                }
            }
            return false;
        }

        static Bounds Bounds(Transform root)
        {
            bool first = true;
            var b = new Bounds();
            foreach (var mf in root.GetComponentsInChildren<MeshFilter>())
            {
                var mb = mf.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    Vector3 c = mb.center + Vector3.Scale(mb.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    Vector3 p = root.InverseTransformPoint(mf.transform.TransformPoint(c));
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; } else b.Encapsulate(p);
                }
            }
            return b;
        }

        void BuildBeam()
        {
            var go = new GameObject("Focus Beam");
            go.transform.SetParent(player.Cam.transform, false);
            beamRenderer = go.AddComponent<MeshRenderer>();
            beamRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            beamRenderer.receiveShadows = false;
            var mat = Resources.Load<Material>("FX/TorchBeam");
            if (mat == null) mat = Resources.Load<Material>("FX/SunRay");
            beamRenderer.sharedMaterial = mat;
            beamMesh = new Mesh { name = "Focus Beam" };
            beamMesh.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = beamMesh;
            beamRenderer.enabled = false;
        }

        void RebuildBeam(float length, float r0, float r1) { RebuildMesh(beamMesh, length, r0, r1, 10); }

        // the night shaft: a wider cone whose glow fades out along its length
        MeshRenderer shaftRenderer;
        Mesh shaftMesh;
        float shaftAlpha, shaftLength = 6f;

        void BuildShaft()
        {
            // bản 8: a volumetric-looking shaft (Aster/TorchShaft traces the view ray against the beam axis); the old
            // glowing-cone material is the fallback
            Shader sh = Shader.Find("Aster/TorchShaft");
            Material mat;
            if (sh != null) { mat = new Material(sh) { name = "Torch Shaft" }; shaftVolumetric = true; }
            else
            {
                var src = Resources.Load<Material>("FX/TorchBeam");
                if (src == null) return;
                mat = new Material(src) { name = "Torch Shaft" };
                mat.SetFloat("_NearFade", 0.5f);
            }
            var go = new GameObject("Torch Shaft");
            go.layer = 2;
            shaftRenderer = go.AddComponent<MeshRenderer>();
            shaftRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            shaftRenderer.receiveShadows = false;
            shaftRenderer.sharedMaterial = mat;
            shaftMesh = new Mesh { name = "Torch Shaft" };
            shaftMesh.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = shaftMesh;
            shaftRenderer.enabled = false;
        }

        bool shaftVolumetric;

        static void RebuildMesh(Mesh mesh, float length, float r0, float r1, int sides)
        {
            var v = new List<Vector3>();
            var uv = new List<Vector2>();
            var tri = new List<int>();
            for (int i = 0; i <= sides; i++)
            {
                float a = i * Mathf.PI * 2f / sides;
                Vector3 d = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0f);
                v.Add(d * r0); uv.Add(new Vector2(i / (float)sides, 1f));
                v.Add(d * r1 + Vector3.forward * length); uv.Add(new Vector2(i / (float)sides, 0f));
            }
            for (int i = 0; i < sides; i++)
            {
                int k = i * 2;
                tri.Add(k); tri.Add(k + 1); tri.Add(k + 2);
                tri.Add(k + 1); tri.Add(k + 3); tri.Add(k + 2);
            }
            mesh.Clear();
            mesh.SetVertices(v);
            mesh.SetUVs(0, uv);
            mesh.SetTriangles(tri, 0);
            mesh.RecalculateBounds();
        }

        /// <summary>Lens change: a short flicker while the filter swings in front of the bulb.</summary>
        public void LensChanged()
        {
            lastLensSwitch = Time.time;
            game.Sound.Play("torch_lens", 0.7f, 1f + game.State.lens * 0.04f);
        }

        void LateUpdate()
        {
            var s = game.State;
            if (s == null || spot == null) return;
            float dt = Time.deltaTime;
            // the torch is only in hand while the explorer is: in a cut-scene (the camera off on its own) neither the held
            // torch nor its light, beam or shaft show
            bool cine = game.Cameras != null && game.Cameras.Busy;
            bool owned = s.flashlight && !cine;
            if (modelPivot != null && modelPivot.gameObject.activeSelf != owned) modelPivot.gameObject.SetActive(owned);
            bool gameplay = game.Playing && player.ControlsEnabled;
            // ---- crank
            bool wantCrank = owned && gameplay && InputHub.Crank && s.Diff.batterySeconds > 0f;
            if (wantCrank && !cranking)
            {
                cranking = true;
                wasOnBeforeCrank = s.torchOn;
                s.torchOn = false;
                game.Sound.SetLoop2D("crank", true);
            }
            else if (!wantCrank && cranking)
            {
                cranking = false;
                game.Sound.SetLoop2D("crank", false);
                if (wasOnBeforeCrank && s.battery != 0f) s.torchOn = true;
            }
            if (cranking)
            {
                Rules.Crank(s, dt);
                crankAngle += dt * 540f;
            }
            crankBlend = Mathf.MoveTowards(crankBlend, cranking ? 1f : 0f, dt * 5f);
            // ---- light
            bool lit = owned && s.torchOn;
            on = cine ? 0f : Mathf.MoveTowards(on, lit ? 1f : 0f, dt * (lit ? 9f : 6f));
            float frac = Rules.BatteryFraction(s);
            float low = s.Diff.batterySeconds > 0f && frac < 0.15f ? 1f : 0f;
            if (low > 0f && Random.value < dt * 1.5f) flicker = 1f;
            flicker = Mathf.MoveTowards(flicker, 0f, dt * 6f);
            float lensSwap = Mathf.Clamp01(1f - (Time.time - lastLensSwitch) / 0.25f);
            float dim = (1f - flicker * 0.75f) * (1f - lensSwap * 0.85f) * Mathf.Lerp(0.55f, 1f, Mathf.Clamp01(frac / 0.15f));
            int lens = s.lens;
            Color c;
            float angle, inner, range, intensity;
            if (lens == 1 && s.focusLens) { c = new Color(1f, 0.95f, 0.84f); angle = 14f; inner = 6f; range = 26f; intensity = 3.4f; }
            else if (lens == 2 && s.uvLens) { c = new Color(0.52f, 0.34f, 1f); angle = 40f; inner = 20f; range = 10f; intensity = 1.25f; }
            else { c = new Color(1f, 0.93f, 0.8f); angle = 52f; inner = 22f; range = 16f; intensity = 1.6f; }
            spot.color = Color.Lerp(spot.color, c, dt * 10f);
            spot.spotAngle = Mathf.Lerp(spot.spotAngle, angle, dt * 10f);
            spot.innerSpotAngle = Mathf.Min(spot.spotAngle - 1f, Mathf.Lerp(spot.innerSpotAngle, inner, dt * 10f));
            spot.range = Mathf.Lerp(spot.range, range, dt * 10f);
            spot.intensity = intensity * on * dim;
            spot.enabled = on > 0.01f;
            if (lensGlow != null)
            {
                lensGlow.GetPropertyBlock(block);
                block.SetFloat(GlowId, on * dim);
                block.SetColor("_Color", c * 1.6f);
                lensGlow.SetPropertyBlock(block);
            }
            // ---- aim: the point under the crosshair (the centre of the screen)
            Transform cam = player.Cam.transform;
            RaycastHit aimHit;
            Vector3 wantAim = Physics.Raycast(cam.position, cam.forward, out aimHit, 40f, AimMask, QueryTriggerInteraction.Ignore)
                ? aimHit.point : cam.position + cam.forward * 20f;
            if ((wantAim - cam.position).sqrMagnitude < 0.6f * 0.6f) wantAim = cam.position + cam.forward * 0.6f;   // very close: keep a sane angle
            aimPoint = aimPoint == Vector3.zero ? wantAim : Vector3.Lerp(aimPoint, wantAim, 1f - Mathf.Exp(-dt * 18f));
            // ---- held model: points at the aim point, sways a little with the walk, dips while cranking
            if (modelPivot != null && owned)
            {
                float bob = Mathf.Sin(Time.time * 1.3f) * 0.004f;
                modelPivot.localPosition = new Vector3(0f, bob - crankBlend * 0.06f, -crankBlend * 0.04f);
                Vector3 toAim = cam.InverseTransformDirection(aimPoint - modelPivot.parent.position);
                Quaternion aimRot = Quaternion.LookRotation(toAim.sqrMagnitude > 1e-4f ? toAim : Vector3.forward, Vector3.up);
                Quaternion crankRot = Quaternion.Euler(crankBlend * 35f, crankBlend * 10f, Mathf.Sin(crankAngle * Mathf.Deg2Rad) * 6f * crankBlend);
                modelPivot.localRotation = Quaternion.Slerp(modelPivot.localRotation, aimRot * crankRot, 1f - Mathf.Exp(-dt * 20f));
            }
            // ---- the light leaves the lens of the torch and is aimed at the crosshair point
            Vector3 lensPos = modelPivot != null && owned ? modelPivot.TransformPoint(lensOffset + Vector3.forward * lensDist)
                                                          : cam.position + cam.forward * 0.3f;
            // the visible beam runs straight out of the barrel (along the held torch's own axis, which is aimed at the
            // crosshair point), so beam and torch make one straight line — no bend where they meet
            Vector3 lightDir = modelPivot != null && owned ? modelPivot.forward
                             : (aimPoint - lensPos).sqrMagnitude > 1e-4f ? (aimPoint - lensPos).normalized : cam.forward;
            // bản 8: the pool of light is cast from the eye, straight along the crosshair, so its centre is always the
            // crosshair whatever the depth (cast from the lens at the bottom right, it slid off-centre whenever the aim
            // ray met a collision box in front of the visible surface). The visible beam still leaves the lens.
            Vector3 eyePos = cam.position - cam.forward * 0.05f;
            spot.transform.position = eyePos;
            spot.transform.rotation = Quaternion.LookRotation(cam.forward, cam.up);
            // ---- UV cone for the ink shaders (the same cone as the light)
            bool uv = Rules.UvActive(s) && on > 0.2f;
            Shader.SetGlobalVector(UvPosId, eyePos);
            Shader.SetGlobalVector(UvDirId, cam.forward);
            Shader.SetGlobalVector(UvParamId, new Vector4(Mathf.Cos(20f * Mathf.Deg2Rad), Mathf.Cos(11f * Mathf.Deg2Rad), 9.5f, uv ? on * dim : 0f));
            if (uv && gameplay) ProbeMarks(s, cam);
            // ---- focus beam probe and the visible beam
            bool focus = Rules.FocusActive(s) && on > 0.5f;
            ProbeFocus(s, cam, focus && gameplay, dt);
            beamAlpha = Mathf.MoveTowards(beamAlpha, focus ? 1f : 0f, dt * 4f);
            if (beamAlpha > 0.01f)
            {
                RaycastHit hit;
                float len = 24f;
                if (Physics.Raycast(lensPos, lightDir, out hit, 26f, AimMask, QueryTriggerInteraction.Ignore)) len = Mathf.Max(0.3f, hit.distance - 0.1f);
                beamRenderer.transform.position = lensPos;
                beamRenderer.transform.rotation = Quaternion.LookRotation(lightDir, cam.up);
                beamLength = Mathf.Lerp(beamLength, len, dt * 12f);
                RebuildBeam(beamLength, 0.025f, 0.025f + beamLength * Mathf.Tan(5f * Mathf.Deg2Rad));
                beamRenderer.enabled = true;
                beamRenderer.GetPropertyBlock(block);
                block.SetFloat("_Intensity", 0.22f * beamAlpha * dim);
                beamRenderer.SetPropertyBlock(block);
            }
            else beamRenderer.enabled = false;
            // ---- night: the white and UV lenses show a soft shaft of light from the lens in the dark (mist, dust), not
            // only the lit circle where it lands
            float dark = game.Atmos != null ? Mathf.Max(game.Atmos.NightAmount, 1f - game.Atmos.Outdoor) : 0f;
            float shaft = (lens == 1 && s.focusLens) ? 0f : on * dim * Mathf.Clamp01((dark - 0.15f) / 0.5f);
            shaftAlpha = Mathf.MoveTowards(shaftAlpha, shaft, dt * 5f);
            if (shaftAlpha > 0.01f && shaftRenderer != null)
            {
                RaycastHit hit;
                float maxLen = lens == 2 ? 6f : 8.5f;
                float len = maxLen;
                if (Physics.Raycast(lensPos, lightDir, out hit, maxLen, AimMask, QueryTriggerInteraction.Ignore)) len = Mathf.Max(0.3f, hit.distance);
                shaftLength = Mathf.Lerp(shaftLength, len, dt * 12f);
                float half = (lens == 2 ? 12f : 15f) * Mathf.Deg2Rad;
                float r0 = 0.025f, r1 = 0.025f + shaftLength * Mathf.Tan(half);
                shaftRenderer.transform.position = lensPos;
                shaftRenderer.transform.rotation = Quaternion.LookRotation(lightDir, cam.up);
                // the mesh is a little wider than the light so the soft edge is never cut by it
                RebuildMesh(shaftMesh, shaftLength, shaftVolumetric ? r0 * 3f : r0, shaftVolumetric ? r1 * 1.6f : r1, 16);
                shaftRenderer.enabled = true;
                shaftRenderer.GetPropertyBlock(block);
                Color sc = lens == 2 ? new Color(0.55f, 0.42f, 1f) : new Color(1f, 0.93f, 0.8f);
                if (shaftVolumetric)
                {
                    block.SetFloat("_Intensity", 0.22f * shaftAlpha);
                    block.SetVector("_AxisO", lensPos);
                    block.SetVector("_AxisD", lightDir);
                    block.SetVector("_Shape", new Vector4(shaftLength, r0, r1, 0f));
                }
                else block.SetFloat("_Intensity", 0.075f * shaftAlpha);
                block.SetColor("_Color", sc);
                shaftRenderer.SetPropertyBlock(block);
            }
            else if (shaftRenderer != null) shaftRenderer.enabled = false;
        }

        void ProbeFocus(ExpeditionState s, Transform cam, bool active, float dt)
        {
            string best = null;
            float bestScore = float.MaxValue;
            if (active)
            {
                Vector3 o = cam.position;
                Vector3 f = cam.forward;
                foreach (var t in targets)
                {
                    Vector3 d = t.pos - o;
                    float dist = d.magnitude;
                    if (dist > 25f || dist < 0.3f) continue;
                    float along = Vector3.Dot(d, f);
                    if (along <= 0f) continue;
                    float off = (d - f * along).magnitude;
                    // the beam is ~5° wide: generous enough to hold steady at 15 m, strict enough to pick one stone
                    float allowed = t.radius + along * Mathf.Tan(2.4f * Mathf.Deg2Rad);
                    if (off > allowed) continue;
                    if (!Targetable(s, t.id)) continue;
                    if (Physics.Raycast(o, d / dist, dist - t.radius - 0.15f, ~((1 << 2) | (1 << 4)), QueryTriggerInteraction.Ignore)) continue;
                    float score = off / allowed + dist * 0.01f;
                    if (score < bestScore) { bestScore = score; best = t.id; }
                }
            }
            if (best != holdId)
            {
                holdId = best;
                holdTime = 0f;
            }
            if (holdId != null)
            {
                float need = 2f;
                foreach (var t in targets) if (t.id == holdId) need = t.seconds;
                holdTime += dt;
                HoldProgress = Mathf.Clamp01(holdTime / need);
                if (holdTime >= need)
                {
                    string id = holdId;
                    holdTime = -1.5f;            // a short pause before the same target can fire again
                    if (OnCharged != null) OnCharged(id);
                }
            }
            else HoldProgress = 0f;
        }

        static bool Targetable(ExpeditionState s, string id)
        {
            if (id.StartsWith("I_Lumen")) return !s.lumenDone && s.chapter >= 2;
            if (id.StartsWith("I_Eye")) return !s.eyesDone && s.fallStopped;
            if (id.StartsWith("I_Shrine5_")) return !s.shrineDone[5] && Puzzle.ShrineOpen(s, 5);
            return false;
        }

        void ProbeMarks(ExpeditionState s, Transform cam)
        {
            for (int k = 0; k < markNodes.Length; k++)
            {
                if ((s.maiMarks & (1 << k)) != 0) continue;
                var t = rig.Node(markNodes[k]);
                if (t == null) continue;
                Vector3 d = t.position - cam.position;
                float dist = d.magnitude;
                if (dist > 9f) continue;
                if (Vector3.Dot(d / dist, cam.forward) < Mathf.Cos(16f * Mathf.Deg2Rad)) continue;
                if (Physics.Raycast(cam.position, d / dist, dist - 0.3f, ~((1 << 2) | (1 << 4)), QueryTriggerInteraction.Ignore)) continue;
                if (OnMarkSeen != null) OnMarkSeen(k);
            }
        }
    }
}
