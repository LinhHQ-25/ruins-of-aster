// Ruins of Aster — the water on the surface: the source valve and reservoir, the split network (I-5/I-6: five turntables, the
// splitter with its two weir boards, the wheel branch and the settling-basin branch with the counterweight bucket that lifts
// the workshop door), the water wheel, the tailrace, the regulator release into the courtyard pool (I-9), the waterfall that
// stops in chapter II, the pool draining into the cistern (II-7), the star basin of the dawn ritual and the forest stream.
// The route comes from Core.Puzzle.Flow; this view only moves the water fronts along it, branch by branch.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class WaterView : View
    {
        class El
        {
            public string name;
            public Renderer r;
            public float fill, drain, fade = 1f, length = 2f, age;
            public bool reverse, present;
        }

        struct RouteEl { public string name; public string pred; public float length; }

        const float FlowSpeed = 1.7f;
        readonly Dictionary<string, El> els = new Dictionary<string, El>();
        readonly List<RouteEl> route = new List<RouteEl>();
        readonly HashSet<string> wanted = new HashSet<string>();
        MaterialPropertyBlock block;
        static readonly int FillId = Shader.PropertyToID("_Fill"), FadeId = Shader.PropertyToID("_Fade"), RevId = Shader.PropertyToID("_Reverse"),
            DrainId = Shader.PropertyToID("_Drain");
        static readonly string[] AfterWheel = { "W_Chute", "W_Pit", "W_Tail", "W_Regulator", "W_Overflow" };
        static readonly string[] Release = { "W_Release", "W_Cascade", "W_Rill", "W_Spout" };
        static readonly Side[] TurntableInlet = { Side.N, Side.E, Side.E, Side.N, Side.E };

        // levels (world y offsets are applied to the surfaces' rest positions)
        class Level { public Transform t; public Vector3 rest; public float k, target, speed = 0.1f, low, high; }
        readonly Dictionary<string, Level> levels = new Dictionary<string, Level>();
        readonly float[] lilyGrow = new float[4];
        readonly Vector3[] lilyBase = new Vector3[4];
        readonly Quaternion[] lilyRot = new Quaternion[4];
        float wheelSpeed, wheelVel, fallK = 1f, fallTarget = 1f;
        bool wheelFed, poolFullSent, releaseOn, basinPour;
        int lastNotch;
        public System.Action OnWaterAtWheel, OnPoolFull, OnBasinFull;
        public bool WheelFed { get { return wheelFed; } }
        ExpeditionState last;
        // bản 8: the waterfall is the reservoir's only supply. With the gate above it shut the reservoir runs down to its
        // sluice sill (about 80 s) and then nothing more leaves it: the network, the wheel, the tailrace and the release
        // run dry from upstream, while the basins that have no low outlet (the wheel pit, the regulator, the settling
        // basin) keep their standing water. When the fall runs again the reservoir fills (about 40 s) and the water sets
        // off down the route once more.
        bool sourceDry;
        const float DrainSeconds = 80f, RefillSeconds = 40f;
        static readonly string[] StandingWhenDry = { "W_Pit", "W_Regulator" };

        public override void Init(Expedition g)
        {
            base.Init(g);
            block = new MaterialPropertyBlock();
            foreach (var kv in rig.All())
            {
                if (!kv.Key.StartsWith("W_")) continue;
                var r = kv.Value.GetComponent<Renderer>();
                if (r == null) continue;
                var b = r.bounds;
                els[kv.Key] = new El { name = kv.Key, r = r, present = true, length = Mathf.Max(0.6f, Mathf.Max(b.size.x, b.size.z, b.size.y)) };
            }
            var man = rig.Manifest;
            AddLevel("W_Pool", man.PoolFloor, man.PoolFull, 1f / 16f);
            AddLevel("W_Basin", man.BasinFloor, man.BasinFull, 1f / 7f);
            AddLevel("W_Reservoir", -0.45f, 0f, 1f / 6f);          // relative: drops 45 cm when it overflows
            AddLevel("W_StarBasin", -0.24f, 0f, 1f / 5f);
            for (int i = 0; i < 4; i++)
            {
                var lily = rig.Node("A_Lily" + i);
                if (lily == null) continue;
                lilyBase[i] = lily.localPosition;
                lilyRot[i] = lily.localRotation;
            }
        }

        /// <summary>low/high are absolute Blender z for the pool and basin, relative offsets for the others.</summary>
        void AddLevel(string n, float low, float high, float speed)
        {
            var t = rig.Node(n);
            if (t == null) return;
            var lv = new Level { t = t, rest = t.position, speed = speed };
            float restZ = rig.BlenderPoint(t.position).z;
            bool absolute = n == "W_Pool" || n == "W_Basin";
            lv.low = absolute ? low - restZ : low;
            lv.high = absolute ? high - restZ : high;
            levels[n] = lv;
        }

        void SetLevel(string n, float k, bool instant)
        {
            Level lv;
            if (!levels.TryGetValue(n, out lv)) return;
            lv.target = Mathf.Clamp01(k);
            if (instant) lv.k = lv.target;
        }

        public float LevelOf(string n) { Level lv; return levels.TryGetValue(n, out lv) ? lv.k : 0f; }

        // ================================================================== state
        public override void Sync(ExpeditionState s, bool instant)
        {
            last = s;
            if (instant) sourceDry = !Puzzle.FallFlowing(s);    // loading: the reservoir is already where it would be
            SetVisible("A_ValveWheel", s.handleInstalled);
            var sl = M("A_Sluice");
            if (sl != null) sl.SetLevel(s.valveNotch / 7f, instant);
            lastNotch = s.valveNotch;
            for (int i = 0; i < Puzzle.Turntables; i++)
            {
                Step("A_TurnRotor" + i, s.turns[i], instant);
                Open("A_TurnPin" + i, s.waterReachedWheel, instant);
            }
            for (int k = 0; k < 2; k++)
            {
                var w = M("A_Weir" + k);
                if (w != null) w.SetLevel(s.weirs[k], instant);
            }
            // regulators: open as the main valves are turned in order; all open once the pool filled
            var order = Solutions.RegulatorOrder(s);
            for (int i = 0; i < Puzzle.MainValves; i++)
            {
                bool open = s.poolFilled || System.Array.IndexOf(order, i) < s.finalStep;
                Open("A_Regulator" + i, open, instant);
            }
            releaseOn = s.poolFilled;
            BuildRoute(s);
            // the counterweight: the bucket sinks and the workshop door rises once the basin pours
            if (instant || !s.basinFilled)
            {
                basinPour = s.basinFilled;
                Open("A_Bucket", s.basinFilled, instant);
                Open("A_WorkshopDoor", s.basinFilled, instant);
            }
            bool flowing = Puzzle.FallFlowing(s);
            fallTarget = flowing ? 1f : 0f;
            Open("A_FallGateTop", !flowing, instant);
            rig.SetSwitch("COLX_FallCurtain", flowing);
            if (instant)
            {
                foreach (var e in els.Values)
                {
                    if (levels.ContainsKey(e.name) && e.name != "W_Basin" && e.name != "W_StarBasin") { e.fill = 1.05f; continue; }
                    e.fill = wanted.Contains(e.name) ? 1.05f : 0f;
                    e.drain = 0f;
                    e.fade = 1f;
                }
                wheelFed = s.waterReachedWheel && !sourceDry;
                wheelSpeed = wheelFed ? 60f : 0f;
                fallK = fallTarget;
                poolFullSent = s.poolFilled;
                for (int i = 0; i < 4; i++) lilyGrow[i] = s.poolFilled && !s.poolDrained ? 1f : 0f;
            }
            SetLevel("W_Pool", s.poolFilled && !s.poolDrained ? 1f : 0f, instant);
            SetLevel("W_Reservoir", ReservoirTarget(s), instant);
            SetLevel("W_Basin", s.basinFilled ? 1f : 0f, instant);
            SetLevel("W_StarBasin", s.ritualDone || (s.chapter == 3 && Puzzle.SluiceOpen(s, s.seconds)) ? 1f : 0f, instant);
            UpdateLoops();
        }

        void BuildRoute(ExpeditionState s)
        {
            route.Clear();
            if (sourceDry)
            {
                // nothing leaves the reservoir: only standing water stays where it has no low outlet
                if (s.waterReachedWheel) foreach (var n in StandingWhenDry) route.Add(new RouteEl { name = n, pred = null, length = 0f });
                if (s.basinFilled) route.Add(new RouteEl { name = "W_Basin", pred = null, length = 0f });
                if (s.forestSluice) route.Add(new RouteEl { name = "W_ForestStream", pred = null, length = 0f });
                wanted.Clear();
                foreach (var w in route) wanted.Add(w.name);
                return;
            }
            var flow = Puzzle.Network(s);
            if (s.waterReachedWheel && !flow.WheelTurns)
            {
                // after the network locked the source keeps its notch: rebuild the solved route for display
                flow = Puzzle.Flow(s.turns, Puzzle.ValveTarget, s.weirs);
            }
            // predecessor: the element whose end meets this element's start (branches restart from the splitter's end)
            var ends = new List<KeyValuePair<string, float>>();
            foreach (var w in flow.Wet)
            {
                string pred = null;
                for (int i = ends.Count - 1; i >= 0; i--) if (Mathf.Abs(ends[i].Value - w.start) < 0.01f) { pred = ends[i].Key; break; }
                route.Add(new RouteEl { name = w.name, pred = pred, length = w.length });
                ends.Add(new KeyValuePair<string, float>(w.name, w.start + w.length));
            }
            foreach (var sp in flow.Spills)
            {
                // a spill hangs off the channel it overflows from: W_SpillF0 › W_F0, W_SpillD0 › W_D0
                string src = "W_" + sp.Substring("W_Spill".Length);
                if (!els.ContainsKey(sp)) continue;
                route.Add(new RouteEl { name = sp, pred = src, length = 0.8f });
            }
            for (int i = 0; i < Puzzle.Turntables; i++)
            {
                El e;
                if (!els.TryGetValue("W_T" + i, out e)) continue;
                var ports = Puzzle.Ports(i, s.turns[i]);
                e.reverse = ports[0] != TurntableInlet[i];
            }
            bool wheel = flow.ReachesWheel || s.waterReachedWheel;
            if (wheel)
            {
                string pred = "W_F3";
                foreach (var n in AfterWheel)
                {
                    if (n == "W_Overflow" && releaseOn) continue;
                    route.Add(new RouteEl { name = n, pred = pred, length = 0f });
                    pred = n;
                }
                if (releaseOn)
                {
                    pred = "W_Regulator";
                    foreach (var n in Release) { route.Add(new RouteEl { name = n, pred = pred, length = 0f }); pred = n; }
                }
            }
            if (flow.ReachesBasin || s.basinFilled)
            {
                // FB2 pours over the lip in the basin's north coping, then the basin starts to rise
                bool pour = els.ContainsKey("W_BasinPour");
                if (pour) route.Add(new RouteEl { name = "W_BasinPour", pred = "W_FB2", length = 0f });
                route.Add(new RouteEl { name = "W_Basin", pred = pour ? "W_BasinPour" : "W_FB2", length = 0f });
            }
            if (s.basinFilled) route.Add(new RouteEl { name = "W_BucketPour", pred = "W_Basin", length = 0f });
            if (s.forestSluice) route.Add(new RouteEl { name = "W_ForestStream", pred = null, length = 0f });
            wanted.Clear();
            foreach (var w in route) wanted.Add(w.name);
        }

        /// <summary>After any change to valve, turntables, weirs or the release.</summary>
        public void Refresh(ExpeditionState s)
        {
            last = s;
            releaseOn = s.poolFilled;
            BuildRoute(s);
            SetLevel("W_Reservoir", ReservoirTarget(s), false);
            fallTarget = Puzzle.FallFlowing(s) ? 1f : 0f;
            Open("A_FallGateTop", fallTarget < 0.5f, false, 2.6f);
            UpdateLoops();
        }

        /// <summary>Reservoir level: down to the sluice sill while the fall does not feed it, else the overflow/refill state.</summary>
        static float ReservoirTarget(ExpeditionState s) { return Puzzle.FallFlowing(s) ? ReservoirLevel(s) : 0f; }

        /// <summary>The source reservoir: empty after an overflow, then filling back over the mode's refill time.</summary>
        static float ReservoirLevel(ExpeditionState s)
        {
            if (!s.reservoirLow) return 1f;
            if (s.refillAt <= 0f) return 0f;
            return Mathf.Clamp01(1f - (s.refillAt - s.seconds) / Mathf.Max(1f, s.Diff.refillSeconds));
        }

        // ================================================================== animations for outcomes
        public void AttachHandle()
        {
            SetVisible("A_ValveWheel", true);
            sound.PlayAt("valve_attach", P("A_ValveWheel"), 0.9f);
            StartCoroutine(SlideOn(rig.Node("A_ValveWheel")));
        }

        System.Collections.IEnumerator SlideOn(Transform t)
        {
            if (t == null) yield break;
            Vector3 home = t.localPosition;
            Vector3 axis = rig.AxisOf(t);
            Vector3 axisLocal = t.parent != null ? t.parent.InverseTransformDirection(axis) : axis;
            for (float k = 1f; k > 0f; k -= Time.deltaTime * 2.4f)
            {
                t.localPosition = home + axisLocal * (0.22f * k * k);
                yield return null;
            }
            t.localPosition = home;
        }

        /// <summary>The handwheel turns by the notches moved; the sluice gate follows proportionally.</summary>
        public void SetValve(int notch, bool overflow)
        {
            var w = M("A_ValveWheel");
            int delta = notch - lastNotch;
            lastNotch = notch;
            if (w != null && delta != 0) w.Turn(delta * 540f / 7f * Mathf.Sign(w.Amount), 0.5f + Mathf.Abs(delta) * 0.28f);
            sound.PlayAt("valve_turn", P("A_ValveWheel"), 0.9f, delta > 0 ? 1f : 0.92f);
            var sl = M("A_Sluice");
            if (sl != null) { sl.Duration = 1.6f; sl.SetLevel(notch / 7f); }
            sound.PlayAt("stone_slide", P("A_Sluice"), 0.6f);
            if (overflow)
            {
                Later(0.8f, () => sound.PlayAt("sluice_rush", P("A_Sluice"), 1f, 0.85f));
                SetLevel("W_Reservoir", 0f, false);
            }
            else if (notch > 0) Later(0.6f, () => sound.PlayAt("sluice_rush", P("A_Sluice"), 0.7f));
        }

        public void Refilled() { SetLevel("W_Reservoir", 1f, false); sound.PlayAt("water_arrive", P("W_Reservoir"), 0.6f, 0.9f); }

        public void RotateTurntable(int i, int rotation)
        {
            Step("A_TurnRotor" + i, rotation, false);
            sound.PlayAt("turntable_rotate", P("I_Turn" + i), 0.9f, Random.Range(0.95f, 1.05f));
            El e;
            if (els.TryGetValue("W_T" + i, out e) && e.fill > 0.01f && e.drain <= 0f) e.drain = 0.001f;
        }

        public void SetWeir(int k, int notch)
        {
            var w = M("A_Weir" + k);
            if (w != null) { w.Duration = 0.6f; w.SetLevel(notch); }
            sound.PlayAt("weir_board", P("I_Weir" + k), 0.85f, 1f + notch * 0.03f);
        }

        public void LockNetwork()
        {
            for (int i = 0; i < Puzzle.Turntables; i++) Open("A_TurnPin" + i, true, false);
            sound.PlayAt("pins_lock", P("I_Turn1"), 0.8f);
            Later(0.3f, () => sound.PlayAt("pins_lock", P("I_Turn3"), 0.7f, 1.1f));
        }

        public bool TurntablesBusy
        {
            get
            {
                for (int i = 0; i < Puzzle.Turntables; i++) { var m = M("A_TurnRotor" + i); if (m != null && m.Busy) return true; }
                return false;
            }
        }

        /// <summary>One main valve turned in the right order: its regulator gate lifts.</summary>
        public void OpenRegulator(int k)
        {
            Open("A_Regulator" + k, true, false, 2.4f);
            sound.PlayAt("stone_slide", P("A_Regulator" + k), 0.9f);
            sound.PlayAt("sluice_rush", P("A_Regulator" + k), 0.6f, 1.1f);
        }

        public void CloseRegulators()
        {
            for (int i = 0; i < Puzzle.MainValves; i++)
            {
                var m = M("A_Regulator" + i);
                if (m != null && m.IsOpen) { m.Duration = 0.9f; m.Open(false); }
            }
            sound.PlayAt("stone_thud", P("A_Regulator1"), 1f, 0.8f);
        }

        /// <summary>The settling basin pours into the bucket: it sinks on its chain and the workshop door rises with it.</summary>
        public void BucketDrop()
        {
            if (basinPour) return;
            basinPour = true;
            Open("A_Bucket", true, false, 5.5f);
            Open("A_WorkshopDoor", true, false, 6f);
            sound.PlayAt("chain_pull", P("A_Bucket"), 0.9f);
            sound.PlayAt("door_lift", P("A_WorkshopDoor"), 1f);
        }

        public void StartRelease()
        {
            releaseOn = true;
            if (last != null) BuildRoute(last);
        }

        public void FillPool() { SetLevel("W_Pool", 1f, false); }

        public void DrainPool()
        {
            SetLevel("W_Pool", 0f, false);
            Level lv;
            if (levels.TryGetValue("W_Pool", out lv)) lv.speed = 1f / 12f;
            sound.PlayAt("water_drain", P("W_Pool"), 1f);
        }

        public void StopFall()
        {
            fallTarget = 0f;
            sound.PlayAt("chain_pull", P("I_FallGate"), 0.9f);
            Later(0.6f, () => { Open("A_FallGateTop", true, false, 2.6f); sound.PlayAt("stone_slide", P("A_FallGateTop"), 1f, 0.8f, 60f); });
            Later(3.5f, () => rig.SetSwitch("COLX_FallCurtain", false));
        }

        public void StarBasin(bool full) { SetLevel("W_StarBasin", full ? 1f : 0f, false); if (full) sound.PlayAt("water_arrive", P("W_StarBasin"), 0.8f); }

        public void ForestStream()
        {
            if (last != null) BuildRoute(last);
            sound.PlayAt("sluice_rush", P("I_ForestSluice"), 1f, 0.9f);
        }

        // ================================================================== frame
        void Update()
        {
            if (rig == null || last == null) return;
            float dt = Time.deltaTime;
            if (last.reservoirLow && last.refillAt > 0f) SetLevel("W_Reservoir", ReservoirTarget(last), false);
            bool flowingNow = Puzzle.FallFlowing(last);
            Level resLv;
            if (levels.TryGetValue("W_Reservoir", out resLv))
            {
                // drains slowly with the fall shut, refills from the fall; the overflow (chapter I) drops at its own pace
                resLv.speed = !flowingNow ? 1f / DrainSeconds : resLv.target > resLv.k ? Mathf.Max(1f / RefillSeconds, last.reservoirLow ? 1f / Mathf.Max(1f, last.Diff.refillSeconds) : 0f) : 1f / 6f;
                bool dry = sourceDry ? !(flowingNow && resLv.k > 0.5f) : (!flowingNow && resLv.k < 0.08f);
                if (dry != sourceDry) { sourceDry = dry; BuildRoute(last); }
            }
            bool rotorsBusy = TurntablesBusy;
            bool basinReached = false;
            var fills = new Dictionary<string, float>();
            foreach (var w in route)
            {
                El e;
                bool present = els.TryGetValue(w.name, out e);
                float predFill = 1.05f;
                if (w.pred != null)
                {
                    float pf;
                    El pe;
                    if (fills.TryGetValue(w.pred, out pf)) predFill = pf;
                    else if (els.TryGetValue(w.pred, out pe)) predFill = pe.fill;
                }
                if (!present)
                {
                    // virtual element (the splitter box): full as soon as its predecessor is
                    fills[w.name] = predFill >= 1f ? 1.05f : 0f;
                    continue;
                }
                if (w.name.StartsWith("W_T") && w.name.Length == 4)
                {
                    var rot = M("A_TurnRotor" + w.name.Substring(3));
                    if (rot != null && rotorsBusy && rot.Busy) { fills[w.name] = 0f; continue; }
                }
                if (w.name == "W_Basin") { basinReached = predFill >= 1f; fills[w.name] = basinReached ? 1.05f : 0f; continue; }
                if (levels.ContainsKey(w.name)) { fills[w.name] = e.fill; continue; }
                if (e.drain > 0f || e.fade < 1f) { e.fill = 0f; e.drain = 0f; e.fade = 1f; e.age = 0f; }
                if (predFill >= 1f && e.fill < 1.05f)
                {
                    e.age += dt;
                    float speed = System.Array.IndexOf(Release, w.name) >= 0 || w.name.StartsWith("W_Spill") || w.name == "W_BucketPour" || w.name == "W_BasinPour" ? FlowSpeed * 2.2f : FlowSpeed;
                    speed *= Mathf.Lerp(0.35f, 1f, Smooth(e.age / 0.6f));
                    e.fill = Mathf.Min(1.05f, e.fill + dt * speed / e.length);
                    if (e.fill >= 1.05f) Arrived(w.name);
                }
                fills[w.name] = e.fill;
            }
            // what is no longer on the route empties from its upstream end, the last water running out downstream
            foreach (var e in els.Values)
            {
                if (levels.ContainsKey(e.name) || e.name == "W_Fall" || e.name.StartsWith("W_Cistern") || e.name.StartsWith("W_Lock")) continue;
                if (e.name == "W_Puddles") { e.fill = 1.05f; e.fade = Mathf.Clamp01(1f - LevelOf("W_Pool") * 3f) * (last.chapter == 1 ? 1f : 0.4f); continue; }
                bool rotorTurning = e.name.StartsWith("W_T") && e.name.Length == 4 && e.drain > 0f;
                if (wanted.Contains(e.name) && !rotorTurning) continue;
                if (e.fill > 0f)
                {
                    if (e.drain <= 0f) e.drain = 0.001f;
                    float k = rotorTurning ? 3.2f : 1.4f;
                    e.drain = Mathf.Min(1.06f, e.drain + dt * FlowSpeed * k / e.length);
                    if (e.drain >= 1.05f) { e.fill = 0f; e.drain = 0f; e.age = 0f; }
                }
            }
            // basin: water reaching it raises the level toward the pipe; it only pours once the network is solved
            Level basinLv;
            if (levels.TryGetValue("W_Basin", out basinLv)) basinLv.target = last.basinFilled ? 1f : basinReached ? 0.78f : 0f;
            // levels
            foreach (var kv in levels)
            {
                var lv = kv.Value;
                lv.k = Mathf.MoveTowards(lv.k, lv.target, dt * lv.speed);
                float e = Smooth(lv.k);
                float off = Mathf.Lerp(lv.low, lv.high, e);
                lv.t.position = lv.rest + rig.BlenderDir(0, 0, 1) * off;
                El el;
                if (els.TryGetValue(kv.Key, out el))
                {
                    float vis = kv.Key == "W_Reservoir" ? 1f : Mathf.Clamp01(lv.k * 8f);
                    el.fill = 1.05f;
                    el.fade = vis;
                }
            }
            // pool full callback, lily pads
            float pool = LevelOf("W_Pool");
            if (last.poolFilled && pool >= 0.999f && !poolFullSent)
            {
                poolFullSent = true;
                if (OnPoolFull != null) OnPoolFull();
            }
            // the waterfall thins out from the top when the gate closes
            fallK = Mathf.MoveTowards(fallK, fallTarget, dt / 4f);
            El fall;
            if (els.TryGetValue("W_Fall", out fall)) { fall.fill = 1.05f; fall.drain = fallTarget < 0.5f ? (1f - fallK) * 1.05f : 0f; fall.fade = 1f; }
            // the stream into the counterweight bucket is modelled down to the bucket's lowest position: show it only down
            // to the bucket's rim wherever the bucket hangs now
            float pourCut = 1.05f;
            El pourEl;
            if (els.TryGetValue("W_BucketPour", out pourEl))
            {
                var bk = rig.Node("A_Bucket");
                var pb = pourEl.r.bounds;
                if (bk != null && pb.size.y > 0.01f) pourCut = Mathf.Clamp01((pb.max.y - (bk.position.y - 0.08f)) / pb.size.y);
            }
            foreach (var e in els.Values)
            {
                if (e.name.StartsWith("W_Cistern") || e.name.StartsWith("W_Lock")) continue;
                e.r.GetPropertyBlock(block);
                block.SetFloat(FillId, e.name == "W_BucketPour" ? Mathf.Min(e.fill, pourCut) : e.fill);
                block.SetFloat(DrainId, e.drain);
                block.SetFloat(FadeId, e.fade);
                block.SetFloat(RevId, e.reverse ? 1f : 0f);
                e.r.SetPropertyBlock(block);
                e.r.enabled = e.fill > 0.001f && e.fade > 0.001f && (e.name != "W_Fall" || fallK > 0.001f);
            }
            // the wheel spins up and coasts down; only a full share (3 units) turns it against the load
            var flow = Puzzle.Network(last);
            // the wheel only turns while water reaches it (also after the network was solved: with the source dry it stops)
            bool turning = !sourceDry && (last.waterReachedWheel ? Wet("W_F3") || Wet("W_Chute") : flow.WheelTurns && Wet("W_F3"));
            if (!Wet("W_F3") && (!last.waterReachedWheel || sourceDry)) wheelFed = false;
            float target2 = turning ? 60f : 0f;
            wheelSpeed = Mathf.SmoothDamp(wheelSpeed, target2, ref wheelVel, 2.2f, 40f, dt);
            var wheel = M("A_Wheel");
            if (wheel != null) wheel.Speed = wheelSpeed * wheel.Amount;
            AnimateLilies(dt, pool);
            UpdateLoops();
        }

        public float WheelDegreesPerSecond { get { return wheelSpeed; } }

        void Arrived(string n)
        {
            if (n == "W_F3" && !wheelFed)
            {
                wheelFed = true;
                sound.PlayAt("water_arrive", P("A_Wheel"), 0.9f);
                if (OnWaterAtWheel != null) OnWaterAtWheel();
            }
            else if (n.StartsWith("W_Spill")) sound.PlayAt("water_arrive", els[n].r.bounds.center, 0.4f, 1.25f);
            else if (n == "W_BasinPour") sound.PlayAt("water_arrive", els[n].r.bounds.center, 0.5f, 1.1f);
            // (the drained pool stays empty: its hatch is open and the spout falls through the grate into the sump)
            else if (n == "W_Spout") { sound.PlayAt("water_arrive", P("W_Pool"), 0.9f); if (last != null && last.poolFilled && !last.poolDrained) FillPool(); }
            else if (n == "W_BucketPour" && OnBasinFull != null && !basinPour) OnBasinFull();     // only the first time it pours
        }

        void AnimateLilies(float dt, float pool)
        {
            for (int i = 0; i < 4; i++)
            {
                var lily = rig.Node("A_Lily" + i);
                if (lily == null) continue;
                float target = pool > 0.35f + i * 0.08f ? 1f : 0f;
                lilyGrow[i] = Mathf.MoveTowards(lilyGrow[i], target, dt / 1.4f);
                float g = lilyGrow[i];
                var lr = lily.GetComponent<Renderer>();
                if (lr != null) lr.enabled = g > 0.001f;
                if (g <= 0.001f) continue;
                float s = 1f + 2.2f * Mathf.Pow(g - 1f, 3f) + 1.2f * Mathf.Pow(g - 1f, 2f);
                lily.localScale = Vector3.one * Mathf.Max(0.001f, s);
                float t = Time.time * 0.35f + i * 1.7f;
                lily.localPosition = lilyBase[i] + Vector3.up * (Mathf.Sin(t * 2.1f) * 0.006f);
                lily.localRotation = Quaternion.AngleAxis(Mathf.Sin(t) * 6f, Vector3.up) * lilyRot[i];
            }
        }

        void UpdateLoops()
        {
            if (last == null) return;
            sound.SetLoop("sluice", last.valveNotch > 0 && !last.reservoirLow && !sourceDry);
            sound.SetLoop("terrace", Wet("W_F0"));
            sound.SetLoop("wheelSplash", wheelFed && wheelSpeed > 5f);
            sound.SetLoop("wheelCreak", wheelSpeed > 5f);
            sound.SetLoop("tail", Wet("W_Tail"));
            sound.SetLoop("regulator", Wet("W_Overflow") || Wet("W_Release"));
            sound.SetLoop("rill", Wet("W_Rill"));
            sound.SetLoop("fountain", Wet("W_Spout"));
            sound.SetLoop("waterfall", fallK > 0.2f);
            sound.SetLoop("bucket", Wet("W_BucketPour"));
            var atmo = game.Atmos;
            if (atmo != null)
            {
                atmo.SetMist("W_Chute", Wet("W_Chute"));
                atmo.SetMist("W_Spout", Wet("W_Spout"));
                atmo.SetMist("W_Cascade", Wet("W_Cascade"));
                atmo.SetMist("W_Fall", fallK > 0.3f);
                atmo.SetMist("W_BucketPour", Wet("W_BucketPour"));
            }
        }

        public bool Wet(string n)
        {
            El e;
            return els.TryGetValue(n, out e) && e.fill > 0.3f && e.fade > 0.5f && e.drain < 0.5f;
        }
    }
}
