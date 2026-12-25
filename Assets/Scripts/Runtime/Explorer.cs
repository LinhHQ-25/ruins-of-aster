// Ruins of Aster — first-person explorer: walking, looking, footsteps, flashlight and the interaction probe.
using UnityEngine;

namespace Aster
{
    [RequireComponent(typeof(CharacterController))]
    public class Explorer : MonoBehaviour
    {
        public Camera Cam { get; private set; }
        public Transform Head { get; private set; }
        public CharacterController Body { get; private set; }
        public Light Flashlight { get; private set; }
        public Interactable Focus { get; private set; }
        public bool ControlsEnabled = true;
        public bool HeadBob = true;
        public float WalkSpeed = 2.7f, SprintSpeed = 4.4f, ReachDistance = 2.7f;

        public System.Action<int> OnFootstep;      // surface id
        public System.Func<Interactable, bool> CanFocus;
        /// <summary>Lets the director change the footstep surface (wading through a flooded corridor sounds wet).</summary>
        public System.Func<Vector3, int, int> SurfaceFilter;
        /// <summary>Parent for the held flashlight model (follows the camera, below and to the right).</summary>
        public Transform Hand { get; private set; }

        float pitch, yaw, vy, stepDist, bobPhase, bobAmount, groundedTime;
        float eyeY, eyeVel;             // smoothed eye height (world): steps, kerbs and ramps never jerk the view
        bool eyeInit;
        Vector3 lastPos;
        WorldRig rig;
        const float EyeHeight = 1.62f;

        public static Explorer Create(WorldRig rig, Transform parent)
        {
            var go = new GameObject("Explorer");
            go.transform.SetParent(parent, false);
            go.layer = 2; // Ignore Raycast: the probe never hits the player
            var cc = go.AddComponent<CharacterController>();
            cc.height = 1.75f;
            cc.radius = 0.3f;
            cc.center = new Vector3(0, 0.875f, 0);
            cc.stepOffset = 0.38f;
            cc.slopeLimit = 50f;
            cc.skinWidth = 0.03f;
            cc.minMoveDistance = 0f;
            var ex = go.AddComponent<Explorer>();
            ex.rig = rig;
            ex.Body = cc;
            var head = new GameObject("Head");
            head.transform.SetParent(go.transform, false);
            head.transform.localPosition = new Vector3(0, EyeHeight, 0);
            ex.Head = head.transform;
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            camGo.transform.SetParent(head.transform, false);
            var cam = camGo.AddComponent<Camera>();
            cam.nearClipPlane = 0.06f;
            cam.farClipPlane = 260f;
            cam.fieldOfView = 66f;
            cam.allowHDR = false;
            cam.allowMSAA = true;
            ex.Cam = cam;
            var fl = new GameObject("Flashlight");
            fl.transform.SetParent(camGo.transform, false);
            fl.transform.localPosition = new Vector3(0.18f, -0.16f, 0.1f);
            fl.transform.localRotation = Quaternion.Euler(2f, -2f, 0);
            var l = fl.AddComponent<Light>();
            l.type = LightType.Spot;
            l.spotAngle = 52f;
            l.innerSpotAngle = 22f;
            l.range = 16f;
            l.intensity = 1.6f;
            l.color = new Color(1f, 0.93f, 0.8f);
            l.shadows = LightShadows.None;
            l.renderMode = LightRenderMode.ForcePixel;
            l.enabled = false;
            ex.Flashlight = l;
            var hand = new GameObject("Hand");
            hand.transform.SetParent(camGo.transform, false);
            hand.transform.localPosition = new Vector3(0.2f, -0.2f, 0.36f);
            ex.Hand = hand.transform;
            return ex;
        }

        public void Teleport(Vector3 feet, Vector3 lookAt)
        {
            bool was = Body.enabled;
            Body.enabled = false;
            transform.position = feet + Vector3.up * 0.05f;
            Vector3 d = lookAt - (feet + Vector3.up * EyeHeight);
            yaw = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
            pitch = -Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * Mathf.Rad2Deg;
            pitch = Mathf.Clamp(pitch, -60f, 60f);
            ApplyLook();
            Body.enabled = was;
            vy = 0;
            lastPos = transform.position;
            eyeInit = false;
        }

        public Vector3 Feet { get { return transform.position; } }

        void ApplyLook()
        {
            transform.rotation = Quaternion.Euler(0, yaw, 0);
            Head.localRotation = Quaternion.Euler(pitch, 0, 0);
        }

        void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;
            if (ControlsEnabled)
            {
                yaw += InputHub.Look.x;
                pitch = Mathf.Clamp(pitch - InputHub.Look.y, -82f, 82f);
                ApplyLook();
            }
            Vector2 mv = ControlsEnabled ? InputHub.Move : Vector2.zero;
            float speed = (InputHub.Sprint && mv.y > 0.3f ? SprintSpeed : WalkSpeed);
            Vector3 wish = (transform.forward * mv.y + transform.right * mv.x) * speed;
            if (Body.isGrounded)
            {
                groundedTime += dt;
                vy = -5f;          // keeps the controller glued to ramps and stairs when walking down them
            }
            else
            {
                groundedTime = 0f;
                vy = Mathf.Max(vy - 18f * dt, -30f);
            }
            if (Body.enabled) Body.Move((wish + Vector3.up * vy) * dt);

            // footsteps from horizontal travel
            Vector3 p = transform.position;
            Vector3 delta = p - lastPos;
            delta.y = 0f;
            lastPos = p;
            float moved = delta.magnitude;
            if (Body.isGrounded && moved > 0.0005f && moved < 1f)
            {
                stepDist += moved;
                float stride = InputHub.Sprint ? 0.95f : 0.72f;
                if (stepDist >= stride)
                {
                    stepDist = 0f;
                    int surf = SurfaceBelow();
                    if (SurfaceFilter != null) surf = SurfaceFilter(transform.position, surf);
                    if (OnFootstep != null) OnFootstep(surf);
                }
                bobPhase += moved / stride * Mathf.PI;
                bobAmount = Mathf.MoveTowards(bobAmount, 1f, dt * 4f);
            }
            else bobAmount = Mathf.MoveTowards(bobAmount, 0f, dt * 3f);
            float bob = HeadBob ? Mathf.Abs(Mathf.Sin(bobPhase)) * 0.035f * bobAmount : 0f;
            float sway = HeadBob ? Mathf.Sin(bobPhase * 0.5f) * 0.012f * bobAmount : 0f;
            // the body may pop up a step edge in one frame; the eye follows with a short critically damped lag
            float eyeTarget = transform.position.y + EyeHeight;
            if (!eyeInit || Mathf.Abs(eyeTarget - eyeY) > 0.7f || (!Body.isGrounded && vy < -9f))
            {
                eyeY = eyeTarget;
                eyeVel = 0f;
                eyeInit = true;
            }
            else eyeY = Mathf.SmoothDamp(eyeY, eyeTarget, ref eyeVel, 0.085f, 6f, dt);
            Head.localPosition = new Vector3(sway, EyeHeight - 0.02f + bob + (eyeY - eyeTarget), 0);

            if (transform.position.y < -12f && OnFellOut != null) OnFellOut();
            UpdateFocus();
        }

        public System.Action OnFellOut;

        int SurfaceBelow()
        {
            RaycastHit hit;
            if (Physics.Raycast(transform.position + Vector3.up * 0.3f, Vector3.down, out hit, 1.2f, ~(1 << 2), QueryTriggerInteraction.Ignore))
                return rig != null ? rig.SurfaceAt(hit.collider, hit.point) : 0;
            return 0;
        }

        void UpdateFocus()
        {
            Interactable best = null;
            if (ControlsEnabled && Cam != null && Cam.isActiveAndEnabled)
            {
                const int mask = ~((1 << 2) | (1 << 4));
                // the centre of the screen, exactly where the crosshair is drawn (ExpeditionUI puts it on the full-screen
                // centre, not the safe area's)
                Ray ray = Cam.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
                var line = Physics.RaycastAll(ray, ReachDistance, mask, QueryTriggerInteraction.Collide);
                System.Array.Sort(line, (a, b) => a.distance.CompareTo(b.distance));
                // an object is chosen when the centre ray goes through its own shape (Interactable.Parts, the meshes the
                // player sees as that object), anywhere on it, and nothing solid stands in front of it. The level's
                // collision is made of coarse boxes that often swallow a mechanism whole (the valve stand, the gear
                // board, the desk round the drawer): a solid hit inside the object's own volume is the object itself,
                // never a wall in front of it. With several objects on the ray, the nearest one wins. No aim assist.
                float bestD = float.MaxValue;
                foreach (var h in line)
                    Consider(h.collider.GetComponentInParent<Interactable>(), ray, line, ref best, ref bestD);
                // a ray never reports a collider it starts inside: standing right against an object puts the camera in
                // its trigger box, so those are added here and still need the shape test
                int n = Physics.OverlapSphereNonAlloc(ray.origin, 0.02f, inside, mask, QueryTriggerInteraction.Collide);
                for (int i = 0; i < n; i++) Consider(inside[i].GetComponentInParent<Interactable>(), ray, line, ref best, ref bestD);
            }
            if (best != Focus)
            {
                if (Focus != null) Focus.SetFocused(false);
                Focus = best;
                if (Focus != null) Focus.SetFocused(true);
            }
        }

        readonly Collider[] inside = new Collider[8];

        void Consider(Interactable it, Ray ray, RaycastHit[] line, ref Interactable best, ref float bestD)
        {
            if (it == null || it == best || !it.Available) return;
            if (CanFocus != null && !CanFocus(it)) return;
            float d;
            if (!it.HitPrecise(ray, ReachDistance, out d)) return;
            if (d >= bestD) return;
            // the first solid surface on the ray that is not part of this object hides it if it comes first. A collision
            // hull that WRAPS the object (the coarse box of a pedestal round the valve's gearbox) is not in front of it.
            Vector3 onTarget = ray.GetPoint(d + 0.02f);
            foreach (var h in line)
            {
                if (h.distance >= d - 0.05f) break;
                if (h.collider.isTrigger) continue;
                var other = h.collider.GetComponentInParent<Interactable>();
                if (other == it) continue;
                if (other == null && (it.Owns(h.point) || Wraps(h.collider, onTarget))) continue;
                if (other != null && other.Owns(h.point) && it.Owns(h.point)) continue;   // two parts of one mechanism
                return;
            }
            bestD = d;
            best = it;
        }

        /// <summary>Does this solid collider contain the point (a hull round the object, not a wall before it)?</summary>
        static bool Wraps(Collider c, Vector3 p)
        {
            var mc = c as MeshCollider;
            if (mc != null && !mc.convex)
            {
                var b = c.bounds;                      // only small hulls: the terrain's bounds hold everything
                return b.size.x < 4f && b.size.y < 4f && b.size.z < 4f && b.Contains(p);
            }
            return (c.ClosestPoint(p) - p).sqrMagnitude < 0.03f * 0.03f;
        }

        public void ClearFocus()
        {
            if (Focus != null) Focus.SetFocused(false);
            Focus = null;
        }

        public float Yaw { get { return yaw; } }
        public float Pitch { get { return pitch; } }
    }
}
