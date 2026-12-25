// Ruins of Aster — workshop (I-7, II-1): the two-stage change-gear board. Gears picked up in the world are mounted on the
// four sockets; the banjo arm swings and its carriage slides so that every installed pair really meshes (circle
// intersection of the pitch radii), each gear turns at its true ratio with its teeth in phase with its neighbour, the
// clutch takes up the load when the lever is pulled (or jams / races and brakes when the ratio is wrong), and the line
// shaft carries the motion to the lock bar of the sanctuary doors. Also the drawer with the three Aster digit wheels.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class MachineView : View
    {
        const float Module = 0.04f;
        static readonly float[] ItemYaw = { 70f, 40f, 50f, 15f, 25f, 10f };     // pickup yaw (exp_mechs), sets the tooth phase

        class Mounted
        {
            public int gear = -1;
            public Transform holder;
            public Quaternion baseRot;
            public float tau;          // world angle of a tooth centre at spin 0
            public float slide;        // 1 → 0 while it slides onto its stud
            public float delay;        // seconds before the slide starts (hidden until then)
            public float lift;         // 0..1 progress of a lift-off-and-back (front layer making room for the back one)
            public bool leaving;
        }

        readonly Mounted[] sockets = { new Mounted(), new Mounted(), new Mounted(), new Mounted() };
        Transform[] socketT = new Transform[4];
        Vector3 axis, e1, e2;
        Vector3 studRest;               // stud position (in plane) at the banjo's rest pose, captured at start
        float carriageRest;
        float theta0, engage, engageTarget, engageVel, lastTheta3;
        int mode;                       // 0 idle · 1 running · 2 jam · 3 overspeed
        float modeTime;
        bool basesKnown;

        public override void Init(Expedition g)
        {
            base.Init(g);
            for (int k = 0; k < 4; k++) socketT[k] = rig.Node("I_Socket" + k);
            axis = rig.BlenderDir(1, 0, 0).normalized;
            e1 = rig.BlenderDir(0, 1, 0).normalized;
            e2 = Vector3.Cross(axis, e1).normalized;
            if (socketT[0] != null && socketT[1] != null)
            {
                studRest = InPlane(socketT[1].position - socketT[0].position);
                carriageRest = studRest.magnitude;
                basesKnown = true;
            }
            BuildLabels();
            var bj = M("A_Banjo");
            if (bj != null) { bj.Duration = 1.4f; }
            var car = M("A_BanjoCarriage");
            if (car != null) car.Duration = 1.2f;
        }

        // ================================================================== labels (round 5)
        // Testers could not tell which ring on the board was "trục guồng", "lớp sau"... nor what the dial asked for: small
        // plates name each socket with its role and the gear on it, state the target under the dial and mark the lever.
        // They show only while the board is being solved, and only from close by.
        WorldLabel lblWheel, lblStud, lblOut, lblDial, lblLever;
        static readonly Color LabelGold = new Color(0.96f, 0.84f, 0.55f);

        void BuildLabels()
        {
            // bản 8: no floating text in the world at all; the HUD objective and the prompts carry the target and names
        }

        string GearOn(ExpeditionState s, int k) { return s.sockets[k] >= 0 ? Puzzle.GearTeeth[s.sockets[k]] + " răng" : "trống"; }

        void UpdateLabels(ExpeditionState s)
        {
            bool on = s.basinFilled && !s.machineRunning;
            if (lblWheel != null)
            {
                lblWheel.Wanted = on;
                lblWheel.transform.position = socketT[0].position - axis * 0.24f;
                lblWheel.SetText("TRỤC GUỒNG (dẫn)\n" + GearOn(s, 0));
            }
            if (lblStud != null)
            {
                lblStud.Wanted = on;
                lblStud.transform.position = socketT[2].position - axis * 0.24f;
                lblStud.SetText("TRỤC KÉP\nlớp sau (bị dẫn): " + GearOn(s, Puzzle.StudBack) + "\nlớp trước (dẫn): " + GearOn(s, Puzzle.StudFront));
            }
            if (lblOut != null)
            {
                lblOut.Wanted = on;
                lblOut.transform.position = socketT[3].position - axis * 0.24f;
                lblOut.SetText("TRỤC RA (bị dẫn)\n" + GearOn(s, 3));
            }
            if (lblDial != null)
            {
                lblDial.Wanted = on && s.Diff.objectiveDetail < 2;       // Học giả reads the dial's Aster numerals itself
                var tg = Solutions.GearTarget(s);
                string now = Puzzle.SocketsFull(s) ? "\nbánh đang lắp: trục ra quay " + (Puzzle.RatioValue(s) * tg[1]).ToString("0.##") + " vòng" : "\nlắp đủ 4 ổ rồi kéo cần";
                lblDial.SetText("ĐÍCH: guồng quay " + tg[1] + " vòng → trục ra quay " + tg[0] + " vòng" + now);
            }
            if (lblLever != null) lblLever.Wanted = on;
        }

        Vector3 InPlane(Vector3 v) { return v - axis * Vector3.Dot(v, axis); }
        float Angle(Vector3 v) { return Mathf.Atan2(Vector3.Dot(v, e2), Vector3.Dot(v, e1)) * Mathf.Rad2Deg; }
        static float Radius(int gear) { return Puzzle.GearTeeth[gear] * Module * 0.5f; }
        static float Pitch(int gear) { return 360f / Puzzle.GearTeeth[gear]; }

        // ================================================================== state
        public override void Sync(ExpeditionState s, bool instant)
        {
            for (int g = 0; g < Puzzle.GearCount; g++) SetVisible("I_Gear" + g, !s.gearsHave[g]);
            for (int k = 0; k < Puzzle.SocketCount; k++)
            {
                if (sockets[k].gear != s.sockets[k])
                {
                    Unmount(k, true);
                    if (s.sockets[k] >= 0) Mount(k, s.sockets[k], true);
                }
            }
            SolveBanjo(instant);
            mode = s.machineRunning ? 1 : 0;
            engageTarget = s.machineRunning ? 1f : 0f;
            if (instant) { engage = engageTarget; engageVel = 0f; }
            Open("I_MachineLever_Arm", s.machineRunning, instant);
            Open("A_LockBar", s.machineRunning, instant);
            Open("A_SanctDoorL", s.machineRunning, instant);
            Open("A_SanctDoorR", s.machineRunning, instant);
            sound.SetLoop("mechanism", s.machineRunning);
            // drawer: three digit wheels and the drawer itself
            for (int i = 0; i < 3; i++) Step("A_DrawerWheel" + i, s.drawer[i], instant);
            Open("A_Drawer", s.drawerOpen, instant);
        }

        // ================================================================== gears
        void Mount(int socket, int gear, bool instant)
        {
            var src = rig.Node("I_Gear" + gear);
            var at = socketT[socket];
            if (src == null || at == null) return;
            var holder = new GameObject("Gear " + Puzzle.GearTeeth[gear] + " @ socket " + socket).transform;
            holder.SetParent(at, false);
            holder.position = at.position;
            Quaternion R = Quaternion.FromToRotation(Vector3.up, axis);
            Quaternion baseRot = R * src.rotation;
            holder.rotation = baseRot;
            foreach (var r in src.GetComponentsInChildren<MeshRenderer>(true))
            {
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                var go = new GameObject(r.name);
                go.transform.SetParent(holder, false);
                go.transform.localPosition = Quaternion.Inverse(src.rotation) * (r.transform.position - src.position);
                go.transform.localRotation = Quaternion.Inverse(src.rotation) * r.transform.rotation;
                go.transform.localScale = r.transform.lossyScale;
                go.AddComponent<MeshFilter>().sharedMesh = mf.sharedMesh;
                var mr = go.AddComponent<MeshRenderer>();
                mr.sharedMaterials = r.sharedMaterials;
                var plate = r.GetComponent<GlyphPlate>();
                if (plate != null) { var p2 = go.AddComponent<GlyphPlate>(); p2.Id = plate.Id; p2.Ink = plate.Ink; }
            }
            // tooth 0 of the pickup sits at yaw + half a pitch (Blender, counter-clockwise from +x)
            float a = (ItemYaw[gear] + 0.5f * Pitch(gear)) * Mathf.Deg2Rad;
            Vector3 refDir = R * rig.BlenderDir(Mathf.Cos(a), Mathf.Sin(a), 0f).normalized;
            sockets[socket] = new Mounted { gear = gear, holder = holder, baseRot = baseRot, tau = Angle(InPlane(refDir)), slide = instant ? 0f : 1f };
        }

        void Unmount(int socket, bool instant, float delay = 0f)
        {
            var m = sockets[socket];
            if (m.holder != null)
            {
                if (instant || !m.holder.gameObject.activeSelf) Destroy(m.holder.gameObject);
                else { m.leaving = true; StartCoroutine(SlideOff(m.holder, delay)); }
            }
            sockets[socket] = new Mounted();
        }

        /// <summary>The back layer of the compound stud sits behind the front gear: when it changes, the front gear first
        /// slides out along the stud, waits while the back gear goes on or off, then slides home. Returns the delay the back
        /// gear's own slide should wait (0 when the front layer is empty).</summary>
        float MakeRoomOnStud(int socket)
        {
            if (socket != Puzzle.StudBack) return 0f;
            var f = sockets[Puzzle.StudFront];
            if (f.holder == null || f.gear < 0) return 0f;
            if (f.lift <= 0f) f.lift = 0.0001f;
            return 0.3f;
        }

        System.Collections.IEnumerator SlideOff(Transform h, float delay = 0f)
        {
            for (float w = 0f; w < delay && h != null; w += Time.deltaTime) yield return null;
            if (h == null) yield break;
            Vector3 p0 = h.localPosition;
            Vector3 outLocal = h.parent != null ? h.parent.InverseTransformDirection(-axis) : -axis;
            for (float t = 0f; t < 0.5f && h != null; t += Time.deltaTime)
            {
                float k = Smooth(t / 0.5f);
                h.localPosition = p0 + outLocal * 0.3f * k;
                h.localScale = Vector3.one * Mathf.Lerp(1f, 0.85f, k);
                yield return null;
            }
            if (h != null) Destroy(h.gameObject);
        }

        public void PickGear(int g)
        {
            SetVisible("I_Gear" + g, false);
            sound.PlayAt("pickup_metal", P("I_Gear" + g), 0.9f);
        }

        public void InstallGear(int socket, int gear)
        {
            float wait = MakeRoomOnStud(socket);
            Mount(socket, gear, false);
            if (wait > 0f && sockets[socket].holder != null)
            {
                sockets[socket].delay = wait;
                sockets[socket].holder.gameObject.SetActive(false);
            }
            sound.PlayAt("gear_install", P("I_Socket" + socket), 0.95f);
            SolveBanjo(false);
        }

        public void RemoveGear(int socket)
        {
            Unmount(socket, false, MakeRoomOnStud(socket));
            sound.PlayAt("gear_wrong", P("I_Socket" + socket), 0.6f, 1.2f);
            SolveBanjo(false);
        }

        public void EmptySocket(int socket) { sound.PlayAt("gear_wrong", P("I_Socket" + socket), 0.7f); }

        /// <summary>Swings the banjo and slides its carriage so the installed pairs mesh at their pitch radii.</summary>
        void SolveBanjo(bool instant)
        {
            if (!basesKnown || socketT[3] == null) return;
            var bj = M("A_Banjo");
            var car = M("A_BanjoCarriage");
            if (bj == null || car == null) return;
            Vector3 s0 = socketT[0].position;
            Vector3 s3p = InPlane(socketT[3].position - s0);
            int g0 = sockets[0].gear, g1 = sockets[1].gear, g2 = sockets[2].gear, g3 = sockets[3].gear;
            // current stud (in plane, relative to socket 0) in the banjo's present target pose
            Vector3 cur = Quaternion.AngleAxis(bj.Target, axisOfBanjo()) * studRest.normalized * (carriageRest + car.Target);
            Vector3 stud = cur;
            bool haveA = g0 >= 0 && g1 >= 0, haveB = g2 >= 0 && g3 >= 0;
            float A = haveA ? Radius(g0) + Radius(g1) : cur.magnitude;
            if (haveB)
            {
                float B = Radius(g2) + Radius(g3);
                float d = s3p.magnitude;
                if (A + B >= d && Mathf.Abs(A - B) <= d && d > 1e-4f)
                {
                    float x = (A * A - B * B + d * d) / (2f * d);
                    float h = Mathf.Sqrt(Mathf.Max(0f, A * A - x * x));
                    Vector3 ux = s3p / d;
                    Vector3 uy = Vector3.Cross(axis, ux).normalized;
                    Vector3 p1 = ux * x + uy * h, p2 = ux * x - uy * h;
                    stud = (p1 - studRest).sqrMagnitude <= (p2 - studRest).sqrMagnitude ? p1 : p2;
                }
                else stud = cur.normalized * A;
            }
            else stud = cur.normalized * A;
            if (!haveA && !haveB) stud = studRest;
            float ang = Vector3.SignedAngle(studRest, stud, axisOfBanjo());
            float slide = stud.magnitude - carriageRest;
            if (Mathf.Abs(ang - bj.Target) > 0.05f || Mathf.Abs(slide - car.Target) > 0.001f)
            {
                bj.GoTo(ang, instant);
                car.GoTo(slide, instant);
                if (!instant) sound.PlayAt("banjo_slide", P("A_Banjo"), 0.7f);
            }
        }

        Vector3 axisOfBanjo()
        {
            var bj = M("A_Banjo");
            if (bj == null) return axis;
            Vector3 a = bj.transform.parent != null ? bj.transform.parent.TransformDirection(bj.AxisLocal) : bj.AxisLocal;
            return a.normalized;
        }

        /// <summary>Spin angle of a driven gear so that its gap meets the driver's tooth on the line of centres.</summary>
        float Mesh(Mounted A, float thetaA, Mounted B, Vector3 centreA, Vector3 centreB)
        {
            float ac = Angle(InPlane(centreB - centreA));
            float daA = Pitch(A.gear), daB = Pitch(B.gear);
            float u = (ac - A.tau - thetaA) / daA;
            return ac + 180f - B.tau - daB * (0.5f - u);
        }

        // ================================================================== lever outcomes
        public void LeverWithoutPower()
        {
            Throw("I_MachineLever_Arm", "I_MachineLever", 0.6f);
            sound.PlayAt("fail_soft", P("I_MachineLever"), 0.7f);
        }

        /// <summary>Wrong ratio: the clutch bites, the train turns a moment, then the brake jams it (too slow) or the governor
        /// throws it off (too fast). The lever springs back either way.</summary>
        public void WrongRatio(bool tooFast)
        {
            Throw("I_MachineLever_Arm", "I_MachineLever", tooFast ? 2.6f : 2.2f);
            mode = tooFast ? 3 : 2;
            modeTime = 0f;
            sound.PlayAt("mechanism_start", P("I_Socket0"), 0.8f, tooFast ? 1.25f : 0.8f);
        }

        public List<Shot> StartSequence()
        {
            var shots = new List<Shot>();
            Throw("I_MachineLever_Arm", "I_MachineLever");
            Vector3 board = P("I_Socket1");
            shots.Add(new Shot(B(13.4f, 12.6f, 2.4f), board, 1.2f, 2.8f, () =>
            {
                mode = 1;
                engageTarget = 1f;
                sound.PlayAt("mechanism_start", board, 1f);
                sound.SetLoop("mechanism", true);
            }));
            Vector3 lockBar = P("A_LockBar");
            Vector3 doors = (P("A_SanctDoorL") + P("A_SanctDoorR")) * 0.5f;
            shots.Add(new Shot(B(2.6f, 4.4f, 3.0f), lockBar, 1.8f, 1.5f, () =>
            {
                Open("A_LockBar", true, false, 1.6f);
                sound.PlayAt("bolt_release", lockBar, 1f, 0.85f);
            }));
            shots.Add(new Shot(B(0f, 3.6f, 2.7f), B(0f, 12.5f, 3.1f), 1.0f, 4.4f, () =>
            {
                Open("A_SanctDoorL", true, false, 4.2f);
                Open("A_SanctDoorR", true, false, 4.4f);
                sound.PlayAt("door_heavy_open", doors, 1f);
                sound.PlayAt("stone_thud", lockBar, 0.7f);
                sound.Stinger("stinger_discovery", 0.75f);
            }));
            return shots;
        }

        // ================================================================== drawer
        public void SetDrawer(int[] code)
        {
            for (int i = 0; i < 3; i++)
            {
                int k = i;
                Later(0.12f * i, () =>
                {
                    Step("A_DrawerWheel" + k, code[k], false);
                    sound.PlayAt("stone_click", P("I_Drawer"), 0.5f, 1.3f + 0.05f * k);
                });
            }
        }

        public void DrawerWrong()
        {
            var d = M("A_Drawer");
            if (d != null) d.Jiggle(0.012f, 0.35f, 16f);
            sound.PlayAt("pins_lock", P("I_Drawer"), 0.6f, 1.3f);
        }

        public void DrawerOpen()
        {
            Later(0.5f, () =>
            {
                sound.PlayAt("stone_click", P("I_Drawer"), 0.8f, 1.1f);
                Open("A_Drawer", true, false, 1.3f);
                sound.PlayAt("drawer_open", P("I_Drawer"), 0.9f);
            });
        }

        // ================================================================== frame
        void Update()
        {
            if (rig == null || game.State == null) return;
            UpdateLabels(game.State);
            float dt = Time.deltaTime;
            var water = game.Water;
            float wheelDeg = water != null ? water.WheelDegreesPerSecond : 0f;
            // the clutch: running eases in over ~3 s; a jam bites then stops with a judder; overspeed races then brakes
            if (mode == 2 || mode == 3)
            {
                modeTime += dt;
                float peak = mode == 2 ? 0.25f : 1.7f;
                engageTarget = modeTime < 0.9f ? peak : 0f;
                if (modeTime > 0.9f && modeTime - dt <= 0.9f)
                {
                    for (int k = 0; k < 4; k++) if (sockets[k].holder != null) StartCoroutine(Judder(sockets[k].holder, mode == 2 ? 0.006f : 0.003f));
                    sound.PlayAt(mode == 2 ? "gear_jam" : "brake_clunk", P("I_Socket1"), 1f);
                }
                if (modeTime > 2.4f) mode = game.State.machineRunning ? 1 : 0;
            }
            else engageTarget = mode == 1 ? 1f : 0f;
            engage = Mathf.SmoothDamp(engage, engageTarget, ref engageVel, mode >= 2 ? 0.25f : 1.1f, 4f, dt);
            if (engage < 0.0005f && engageTarget == 0f) engage = 0f;
            theta0 += wheelDeg * engage * dt;
            // pose every mounted gear
            Vector3[] centre = new Vector3[4];
            for (int k = 0; k < 4; k++) centre[k] = socketT[k] != null ? socketT[k].position : Vector3.zero;
            float[] theta = new float[4];
            theta[0] = theta0;
            bool m01 = sockets[0].gear >= 0 && sockets[1].gear >= 0;
            theta[1] = m01 ? Mesh(sockets[0], theta[0], sockets[1], centre[0], centre[1]) : 0f;
            theta[2] = theta[1];
            bool m23 = sockets[2].gear >= 0 && sockets[3].gear >= 0;
            theta[3] = m23 ? Mesh(sockets[2], theta[2], sockets[3], centre[2], centre[3]) : 0f;
            for (int k = 0; k < 4; k++)
            {
                var m = sockets[k];
                if (m.holder == null) continue;
                m.holder.rotation = Quaternion.AngleAxis(theta[k], axis) * m.baseRot;
                if (m.delay > 0f)
                {
                    m.delay -= dt;
                    if (m.delay > 0f) continue;
                    m.holder.gameObject.SetActive(true);
                }
                float off = 0f;
                if (m.slide > 0f)
                {
                    m.slide = Mathf.MoveTowards(m.slide, 0f, dt * 2.4f);
                    off += 0.3f * m.slide * m.slide;
                }
                if (m.lift > 0f)
                {
                    // out along the stud and back: clear of the back layer between ~0.2 s and ~1 s
                    m.lift += dt / 1.2f;
                    if (m.lift >= 1f) m.lift = 0f;
                    else off += 0.36f * Mathf.Sin(Mathf.PI * m.lift);
                }
                m.holder.position = centre[k] - axis * off;
            }
            // line shaft turns with the output gear
            var shaft = M("A_LineShaft");
            if (shaft != null)
            {
                float d3 = Mathf.DeltaAngle(lastTheta3, theta[3]);
                Vector3 sa = shaft.transform.parent != null ? shaft.transform.parent.TransformDirection(shaft.AxisLocal) : shaft.AxisLocal;
                shaft.Speed = dt > 0f && m23 && m01 ? d3 / dt * Mathf.Sign(Vector3.Dot(sa, axis)) : 0f;
            }
            lastTheta3 = theta[3];
        }

        System.Collections.IEnumerator Judder(Transform t, float amp)
        {
            if (t == null) yield break;
            Vector3 home = t.localPosition;
            for (float k = 0f; k < 0.35f && t != null; k += Time.deltaTime)
            {
                t.localPosition = home + Random.insideUnitSphere * amp * (1f - k / 0.35f);
                yield return null;
            }
            if (t != null) t.localPosition = home;
        }
    }
}
