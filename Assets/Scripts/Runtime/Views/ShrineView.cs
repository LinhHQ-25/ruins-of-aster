// Ruins of Aster — the optional keepers' shrines: 0 mirror maze (the focus-lit crystal's beam through three small mirrors),
// 1 the three-step water lock and its stone boat, 2 the gear clock, 3 the shadow room (three statues before a plastered
// wall lit by one lamp), 4 the stone bells, 5 the lumen run (glows in CisternView), and the New Game+ water clock (6) and
// star bells (7). Each has a reward chest that opens when it is solved.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class ShrineView : View
    {
        BeamStrip mazeBeam;
        readonly Vector3[] mazeRestNormalLocal = new Vector3[3];
        float mazeOn, eyeGlow;
        Light shadowLamp;
        readonly List<Vector3> pts = new List<Vector3>();
        readonly Transform[] lockWater = new Transform[3];
        readonly Transform[] lockFlow = new Transform[3];
        readonly Vector3[] lockRest = new Vector3[3];
        Vector3 up;

        public override void Init(Expedition g)
        {
            base.Init(g);
            up = rig.BlenderDir(0, 0, 1).normalized;
            mazeBeam = BeamStrip.Create("Maze beam", transform, Resources.Load<Material>("FX/SunRay"));
            mazeBeam.Width0 = 0.06f;
            mazeBeam.Width1 = 0.08f;
            mazeBeam.Color = new Color(1f, 0.9f, 0.7f);
            mazeBeam.Intensity = 0.7f;
            for (int k = 0; k < 3; k++)
            {
                var m = rig.Node("A_Shrine0Mirror" + k);
                if (m != null) mazeRestNormalLocal[k] = m.InverseTransformDirection(rig.BlenderDir(0, 1, 0).normalized);
            }
            // the shadow room's lamp: a spot on the plastered wall that casts the statues' shadows
            var lampAt = rig.Node("P_Shrine3Lamp");
            var wall = rig.Node("G_Shrine3Wall");
            if (lampAt != null)
            {
                var go = new GameObject("Shadow lamp");
                go.transform.SetParent(lampAt, false);
                shadowLamp = go.AddComponent<Light>();
                shadowLamp.type = LightType.Spot;
                shadowLamp.spotAngle = 70f;
                shadowLamp.innerSpotAngle = 40f;
                shadowLamp.range = 7f;
                shadowLamp.intensity = 2.2f;
                shadowLamp.color = new Color(1f, 0.72f, 0.42f);
                shadowLamp.shadows = LightShadows.Hard;
                shadowLamp.shadowStrength = 0.95f;
                go.transform.rotation = Quaternion.LookRotation((wall != null ? wall.position : lampAt.position - Vector3.right) - lampAt.position);
                shadowLamp.enabled = false;
            }
            for (int k = 0; k < 3; k++)
            {
                lockWater[k] = rig.Node("W_Lock" + k);
                lockFlow[k] = rig.Node("W_LockFlow" + k);
                if (lockWater[k] != null) lockRest[k] = lockWater[k].position;
            }
            BuildClockLabels();
        }

        // (round 5) the two clocks: name the knobs and say how the plaque reads (testers could not tell which knob moved
        // which hand, nor what the two numbers on the plaque meant)
        readonly List<KeyValuePair<int, WorldLabel>> clockLabels = new List<KeyValuePair<int, WorldLabel>>();

        void BuildClockLabels()
        {
            // bản 8: no floating text in the world; the first-visit tip explains how the plaque reads
        }

        void UpdateClockLabels(ExpeditionState s)
        {
            foreach (var kv in clockLabels)
            {
                int n = Mathf.Abs(kv.Key);
                bool on = Puzzle.ShrineOpen(s, n) && !s.shrineDone[n];
                if (kv.Key < 0) on &= s.Diff.objectiveDetail < 2;
                kv.Value.Wanted = on;
            }
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            for (int n = 0; n < Puzzle.Shrines; n++)
            {
                int off = Puzzle.ShrineOffset[n];
                switch (n)
                {
                    case 0: for (int k = 0; k < 3; k++) Step("A_Shrine0Mirror" + k, s.shrinePos[off + k], instant); break;
                    case 1: for (int k = 0; k < 3; k++) { var m = M("A_Shrine1Board" + k); if (m != null) m.SetLevel(s.shrinePos[off + k], instant); } break;
                    case 2: for (int k = 0; k < 2; k++) Step("A_Shrine2Hand" + k, s.shrinePos[off + k], instant); break;
                    case 3: for (int k = 0; k < 3; k++) Step("A_Shrine3Statue" + k, s.shrinePos[off + k], instant); break;
                    case 6: for (int k = 0; k < 2; k++) Step("A_Shrine6Hand" + k, s.shrinePos[off + k], instant); break;
                }
                Open("A_ShrineChest" + n, s.shrineDone[n], instant);
            }
            Open("A_Shrine2Panel", s.shrineDone[2], instant);
            Open("A_Shrine1Boat", s.shrineDone[1], instant);
            if (instant)
            {
                mazeOn = Puzzle.ShrineOpen(s, 0) ? 1f : 0f;
                eyeGlow = s.shrineDone[0] ? 1f : 0f;
                // loaded saves: the lock basins and the shadow lamp start where the state puts them
                int off1 = Puzzle.ShrineOffset[1];
                for (int k = 0; k < 3; k++)
                {
                    if (lockWater[k] != null) lockWater[k].position = lockRest[k] + up * LockLevel(s, k);
                    if (lockFlow[k] != null) lockFlow[k].gameObject.SetActive(LockLevel(s, k) > 0f && !s.shrineDone[1]);
                }
                if (shadowLamp != null) shadowLamp.intensity = s.Night && s.gateOpen ? 2.2f : 0f;
            }
        }

        public void PartMoved(int shrine, int part, int pos)
        {
            switch (Puzzle.ShrineKind[shrine])
            {
                case 0: Step("A_Shrine0Mirror" + part, pos, false); sound.PlayAt("mirror_rotate", P("I_Shrine0_" + part), 0.7f, 1.25f); break;
                case 1:
                    { var m = M("A_Shrine1Board" + part); if (m != null) { m.Duration = 0.7f; m.SetLevel(pos); } }
                    sound.PlayAt("weir_board", P("I_Shrine1_" + part), 0.8f, 1f + pos * 0.05f);
                    break;
                case 2: Step((shrine == 2 ? "A_Shrine2Hand" : "A_Shrine6Hand") + part, pos, false); sound.PlayAt("clock_tick", P("I_Shrine" + shrine + "_" + part), 0.8f, 1f + part * 0.1f); break;
                case 3: Step("A_Shrine3Statue" + part, pos, false); sound.PlayAt("stone_rotate", P("I_Shrine3_" + part), 0.8f, 0.9f); break;
            }
        }

        /// <summary>A stone (forest) or bronze (observatory) bell struck: it swings out and rings at its pitch.</summary>
        public void Bell(int shrine, int bell, bool reset)
        {
            string n = (shrine == 4 ? "A_Shrine4Bell" : "A_Shrine7Bell") + bell;
            var m = M(n);
            if (m != null) { m.Duration = 0.18f; m.Open(true); Later(0.2f, () => { m.Duration = 0.9f; m.Open(false); }); Later(1.1f, () => m.Jiggle(m.Amount * 0.12f, 1.2f, 1.6f)); }
            string clip = (shrine == 4 ? "bell_stone_" : "bell_bronze_") + bell;
            sound.PlayAt(clip, P("I_Shrine" + shrine + "_" + bell), 1f, 1f, 40f);
            if (reset) Later(0.7f, () => sound.PlayAt("fail_soft", P("I_Shrine" + shrine + "_0"), 0.5f, 1.2f));
        }

        public void Solved(int shrine)
        {
            Vector3 at = rig.Pos("P_ShrineReward" + shrine, P("I_Shrine" + shrine + "_0"));
            sound.PlayAt("shrine_solved", at, 1f);
            Later(0.6f, () =>
            {
                Open("A_ShrineChest" + shrine, true, false, 1.6f);
                if (shrine == 2) Open("A_Shrine2Panel", true, false, 1.4f);
                if (shrine == 1) { Open("A_Shrine1Boat", true, false, 6f); sound.PlayAt("water_arrive", P("A_Shrine1Boat"), 0.7f); }
                sound.PlayAt("chest_open", at, 0.9f);
                game.Sparkle(at);
            });
            game.Glyphs.Sync(game.State, false);
        }

        void LateUpdate()
        {
            if (game != null && game.State != null) UpdateClockLabels(game.State);
            if (rig == null || game.State == null) return;
            var s = game.State;
            float dt = Time.deltaTime;
            // mirror maze: the crystal glows at night once the focus lens is known; its beam follows the small mirrors
            bool open = Puzzle.ShrineOpen(s, 0);
            mazeOn = Mathf.MoveTowards(mazeOn, open ? 1f : 0f, dt * 0.6f);
            mazeBeam.Show(mazeOn > 0.05f);
            if (mazeOn > 0.01f) TraceMaze(s);
            eyeGlow = Mathf.MoveTowards(eyeGlow, s.shrineDone[0] ? 1f : 0f, dt);
            SetGlow("A_Shrine0Eye", eyeGlow * 2f);
            SetGlow("ENV_Shrine0Source", mazeOn * 1.4f);
            // shadow room lamp: lit at night (it is the only light that makes the shadows)
            if (shadowLamp != null)
            {
                bool lamp = s.Night && s.gateOpen;
                shadowLamp.enabled = lamp && game.Atmos.Quality > 0;
                shadowLamp.intensity = Mathf.MoveTowards(shadowLamp.intensity, lamp ? 2.2f : 0f, dt);
            }
            // water lock levels follow their gates; when solved the three chambers fill for the boat
            for (int k = 0; k < 3; k++)
            {
                if (lockWater[k] == null) continue;
                Vector3 target = lockRest[k] + up * LockLevel(s, k);
                lockWater[k].position = Vector3.MoveTowards(lockWater[k].position, target, dt * 0.2f);
                // water pours under a raised gate while the chamber above has water; once the levels meet (solved) it stops
                if (lockFlow[k] != null) lockFlow[k].gameObject.SetActive(LockLevel(s, k) > 0f && !s.shrineDone[1]);
            }
        }

        const float LockRise = 0.1f, LockFull = 0.3f;

        /// <summary>Height of chamber k's water above its notch-0 level. Gate k (at the chamber's upstream end) lets water in;
        /// a chamber can only fill from a chamber above it that holds water (chamber 2 is fed by the always-full head pool).</summary>
        static float LockLevel(ExpeditionState s, int k)
        {
            if (s.shrineDone[1]) return LockFull;
            int off = Puzzle.ShrineOffset[1];
            for (int j = 2; j > k; j--)
                if (s.shrinePos[off + j] <= 0) return 0f;
            return s.shrinePos[off + k] * LockRise;
        }

        void TraceMaze(ExpeditionState s)
        {
            pts.Clear();
            var src = rig.Node("P_Shrine0Source");
            if (src == null) return;
            Vector3 o = src.position;
            var ans = Solutions.ShrineAnswer(s, 0);
            int off = Puzzle.ShrineOffset[0];
            pts.Add(o);
            // the crystal shines west along the room toward the first mirror
            Vector3 d = (P("A_Shrine0Mirror0") - o).normalized;
            for (int k = 0; k < 3; k++)
            {
                var m = rig.Node("A_Shrine0Mirror" + k);
                if (m == null) break;
                Vector3 c = m.position;
                Vector3 n = m.TransformDirection(mazeRestNormalLocal[k]).normalized;
                Vector3 hit = c;
                pts.Add(hit);
                var mv = M("A_Shrine0Mirror" + k);
                bool right = s.shrinePos[off + k] == ans[k] && (mv == null || !mv.Busy);
                if (right)
                {
                    Vector3 next = k < 2 ? P("A_Shrine0Mirror" + (k + 1)) : P("A_Shrine0Eye");
                    d = (next - hit).normalized;
                    if (k == 2) { pts.Add(next); mazeBeam.SetPoints(pts); return; }
                    continue;
                }
                // a wrong pose: reflect off the double-sided glass and stop on the nearest wall
                if (Vector3.Dot(d, n) > 0f) n = -n;
                d = Vector3.Reflect(d, n);
                d = Vector3.ProjectOnPlane(d, up).normalized;
                RaycastHit h;
                if (Physics.Raycast(hit + d * 0.05f, d, out h, 6f, ~((1 << 2) | (1 << 4)), QueryTriggerInteraction.Ignore)) pts.Add(h.point);
                else pts.Add(hit + d * 3f);
                mazeBeam.SetPoints(pts);
                return;
            }
            mazeBeam.SetPoints(pts);
        }
    }
}
