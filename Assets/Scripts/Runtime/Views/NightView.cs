// Ruins of Aster — chapter II mechanisms on the surface: the five lumen stones of the west garden and the postern they open
// (II-2), the forest sluice of the true ending (III-4), the fall gate (II-5), the four bronze eyes and the observatory door,
// the armillary sphere and the moon mirror with its beam on the pool (II-6), the eight rim stones and the pool hatch (II-7).
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class NightView : View
    {
        readonly Light[] lumenLights = new Light[Puzzle.LumenStones];
        readonly float[] lumenShown = new float[Puzzle.LumenStones];
        readonly float[] eyeShown = new float[Puzzle.Eyes];
        readonly bool[] eyeFlash = new bool[Puzzle.Eyes];
        MoonShaft moonBeam;
        readonly BeamStrip[] eyeBeams = new BeamStrip[Puzzle.Eyes];
        float eyeWrongFlash;

        public override void Init(Expedition g)
        {
            base.Init(g);
            for (int k = 0; k < Puzzle.LumenStones; k++)
            {
                var t = rig.Node("I_Lumen" + k);
                if (t == null) continue;
                var go = new GameObject("Lumen light " + k);
                go.transform.SetParent(t, false);
                go.transform.localPosition = Vector3.zero;
                var l = go.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(0.45f, 1f, 0.72f);
                l.range = 3.2f;
                l.intensity = 0f;
                l.shadows = LightShadows.None;
                l.enabled = false;
                lumenLights[k] = l;
            }
            // bản 8: the moonbeam is lit air (soft, no edge), dimmed by the rain cloud; it comes through clearly only while
            // the cloud breaks for the moon cinematic, and is gone once the hatch under the pool is open
            var from = rig.Node("P_MoonBeamFrom");
            var to = rig.Node("P_MoonBeamTo");
            moonBeam = MoonShaft.Create(game, transform, from != null ? from.position : Vector3.zero, to != null ? to.position : Vector3.down);
            // bản 8: when the fourth eye lights, a thread of light runs from each eye to the bronze door over the north
            // passage (shown in the opening cinematic, then fading)
            Vector3 doorTop = B(30.2f, 28.38f, 3.7f);            // the middle of the bronze door panel
            for (int k = 0; k < Puzzle.Eyes; k++)
            {
                var e = rig.Node("I_Eye" + k);
                var b = BeamStrip.Create("Eye beam " + k, transform, Resources.Load<Material>("FX/SunRay") ?? Resources.Load<Material>("FX/MoonRay"));
                b.Width0 = 0.07f;
                b.Width1 = 0.12f;
                b.Color = new Color(0.55f, 1f, 0.72f);
                b.Intensity = 0.55f;
                if (e != null) b.SetPoints(new[] { e.position, doorTop });
                eyeBeams[k] = b;
            }
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            Open("A_Postern", s.lumenDone, instant);
            if (instant) for (int k = 0; k < Puzzle.LumenStones; k++) lumenShown[k] = s.lumenDone ? 1f : 0f;
            Open("A_ForestSluiceGate", s.forestSluice, instant);
            Open("A_FallSlab", s.fallStopped, instant);
            Open("A_FallLever", s.fallStopped, instant);
            Open("A_AlcoveGrate", s.fallStopped, instant);      // the passage behind the fall stays barred while the fall runs
            Open("A_ObsDoor", s.eyesDone, instant);
            for (int k = 0; k < 2; k++) Step("A_ArmRing" + k, s.armillary[k], instant);
            Open("A_MoonMirror", s.moonOnPool, instant);
            for (int i = 0; i < Puzzle.RingStones; i++) Step("A_RingStone" + i, s.ring[i], instant);
            Open("A_PoolHatchL", s.poolDrained, instant);
            Open("A_PoolHatchR", s.poolDrained, instant);
            if (instant) for (int k = 0; k < Puzzle.Eyes; k++) eyeShown[k] = s.eyesDone ? 1f : 0f;
            moonBeam.Show(MoonBeamOn(s), instant);
        }

        // the mirror keeps throwing the moon onto the pool all night: once the cloud closes again after the cinematic it is
        // a faint, cold trace (see MoonShaft), a little fainter still after the pool has drained
        static bool MoonBeamOn(ExpeditionState s) { return s.moonOnPool && s.Night; }

        void MoonThroughCloud()
        {
            moonBeam.Show(true);
            if (game.Atmos != null) game.Atmos.CloudBreak = 1f;
        }

        // ================================================================== II-2 lumen stones
        public void LumenCharged(int k) { sound.PlayAt("lumen_charge", P("I_Lumen" + k), 0.9f, 1f + k * 0.04f); }

        public List<Shot> PosternSequence()
        {
            var shots = new List<Shot>();
            Vector3 door = P("A_Postern");
            shots.Add(new Shot(B(-15.2f, 15.2f, 2.2f), door + Vector3.up * 1.2f, 1.4f, 3.6f, () =>
            {
                sound.PlayAt("lumen_chain", door, 1f);
                Later(0.8f, () => { Open("A_Postern", true, false, 3.6f); sound.PlayAt("door_heavy_open", door, 0.9f, 1.1f); });
                sound.Stinger("stinger_discovery", 0.7f);
            }));
            return shots;
        }

        // ================================================================== III-4 forest sluice
        public List<Shot> ForestSluiceSequence()
        {
            var shots = new List<Shot>();
            var w = M("A_ForestSluiceWheel");
            if (w != null) w.Turn(w.Amount, 3.2f);
            sound.PlayAt("valve_turn", P("I_ForestSluice"), 1f, 0.85f);
            shots.Add(new Shot(B(-17.2f, 11.4f, 2.4f), P("I_ForestSluice"), 1.4f, 2.6f, () =>
            {
                Open("A_ForestSluiceGate", true, false, 2.8f);
                sound.PlayAt("stone_slide", P("A_ForestSluiceGate"), 0.9f);
                game.Water.ForestStream();
            }));
            shots.Add(new Shot(B(-24.5f, 14.6f, 2.6f), B(-32.0f, 11.6f, 0.6f), 2.6f, 5.5f));
            return shots;
        }

        // ================================================================== II-5 fall gate and eyes
        public void FallGate()
        {
            Open("A_FallSlab", true, false, 1.2f);
            sound.PlayAt("stone_slide", P("I_FallGate"), 0.9f, 1.2f);
            Later(1.1f, () => { Open("A_FallLever", true, false, 1.0f); game.Water.StopFall(); });
            Later(4.2f, () => { Open("A_AlcoveGrate", true, false, 2.4f); sound.PlayAt("door_iron", P("A_AlcoveGrate"), 0.9f, 0.9f); });
        }

        /// <summary>bản 8, after the restoration: the gate above the fall opened (true) or shut (false) again by hand.</summary>
        public void FallGateAgain(bool open)
        {
            sound.PlayAt("chain_pull", P("I_FallGate"), 0.9f);
            Open("A_FallLever", !open, false, 1.0f);
            Open("A_FallSlab", !open, false, 1.2f);
            game.Water.Refresh(game.State);
        }

        public void EyeLit(int k) { sound.PlayAt("eye_light", P("I_Eye" + k), 1f, 0.9f + 0.08f * game.State.eyesProgress); }

        public void EyeWrong(int k)
        {
            eyeWrongFlash = 1f;
            eyeFlash[k] = true;
            sound.PlayAt("fail_soft", P("I_Eye" + k), 0.9f);
            sound.PlayAt("stone_thud", P("I_Eye" + k), 0.6f, 1.2f);
        }

        public List<Shot> ObsDoorSequence()
        {
            var shots = new List<Shot>();
            Vector3 door = P("A_ObsDoor");
            shots.Add(new Shot(B(30.2f, 25.2f, 4.1f), door + Vector3.up * 1.1f, 1.2f, 3.8f, () =>
            {
                Later(0.4f, () => { Open("A_ObsDoor", true, false, 3.4f); sound.PlayAt("door_lift", door, 1f, 0.8f); });
                sound.Stinger("stinger_discovery", 0.7f);
            }));
            return shots;
        }

        /// <summary>
        /// bản 8: the whole chain after the fourth eye, told shot by shot with a line of narration each, so the player sees
        /// what the eyes set going and ends looking at where to go next: the four eyes send their light to the bronze
        /// door, the door lifts on the stair up to the observatory, the armillary (left set by Lê Hạnh) swings into place
        /// and the moon mirror tips down, the moonlight falls on the pool and the eight rim stones turn into the moonlit
        /// words, the drain lets go, the pool empties and the hatch in its floor opens — the camera stays on the open
        /// hatch, the way down to the cistern.
        /// </summary>
        public List<Shot> EyesDoneSequence(ExpeditionState s)
        {
            var shots = new List<Shot>();
            var ui = game.UI;
            Vector3 door = P("A_ObsDoor");
            // 1. the eyes and their light converging on the door
            shots.Add(new Shot(B(30.2f, 25.35f, 3.7f), B(30.2f, 27.6f, 4.55f), 1.2f, 4.6f, () =>
            {
                for (int k = 0; k < Puzzle.Eyes; k++) { int kk = k; Later(0.15f * k, () => { if (eyeBeams[kk] != null) eyeBeams[kk].Show(true); }); }
                sound.Stinger("stinger_discovery", 0.7f);
                ui.Caption("Bốn mắt đồng cùng sáng. Ánh sáng dồn về cánh cửa đồng phía bắc…", 4.4f);
                Later(1.6f, () =>
                {
                    Open("A_ObsDoor", true, false, 3.4f);
                    sound.PlayAt("door_lift", door, 1f, 0.8f);
                    ui.Caption("…và cửa đồng trượt lên. Sau cửa là cầu thang xoắn lên đài thiên văn.", 3.6f);
                });
            }));
            // 2. up the stair to the observatory: the armillary turns, the moon mirror tips down
            Vector3 mirror = P("A_MoonMirror");
            shots.Add(new Shot(P("P_ObsLook") + Vector3.up * 0.4f, mirror, 2.0f, 4.8f, () =>
            {
                for (int k = 0; k < 2; k++) Step("A_ArmRing" + k, s.armillary[k], false);
                sound.PlayAt("mirror_rotate", mirror, 0.9f, 1.05f, 50f);
                ui.Caption("Trên đài thiên văn, quả cầu đồng xoay về đúng vị trí Lê Hạnh đã chỉnh từ ba mùa trước…", 4.6f);
                Later(1.8f, () =>
                {
                    Open("A_MoonMirror", true, false, 3.0f);
                    sound.PlayAt("mirror_rotate", mirror, 1f, 0.7f, 50f);
                });
            }));
            // 3. the moonlight on the pool; the rim stones turn one by one into the moonlit words
            shots.Add(new Shot(B(4.5f, -12.5f, 3.4f), P("P_MoonBeamTo"), 2.6f, 5.4f, () =>
            {
                MoonThroughCloud();
                sound.Stinger("stinger_discovery", 0.75f);
                game.Glyphs.Sync(game.State, false);
                ui.Caption("…gương trăng ngả xuống, ánh trăng rọi lên mặt hồ. Tám phiến đá quanh hồ lần lượt xoay theo chữ hiện dưới trăng.", 5.2f);
                for (int i = 0; i < Puzzle.RingStones; i++)
                {
                    int ii = i;
                    Later(1.0f + 0.4f * i, () => TurnRing(ii, s.ring[ii]));
                }
            }));
            // 4. the drain lets go
            shots.Add(new Shot(B(0f, -12.4f, 3.2f), B(0f, -4.4f, -0.3f), 1.4f, 4.6f, () =>
            {
                sound.PlayAt("stone_click", P("I_Ring3"), 1f, 0.8f);
                game.Water.DrainPool();
                game.Glyphs.Sync(game.State, false);
                ui.Caption("Chốt đáy hồ nhả ra. Nước rút dần…", 4.4f);
            }));
            // 5. the hatch opens; stay on it — this is where to go next
            shots.Add(new Shot(B(2.6f, -8.0f, 2.4f), B(0f, -4.25f, -0.4f), 1.5f, 4.0f, () =>
            {
                Open("A_PoolHatchL", true, false, 3.0f);
                Open("A_PoolHatchR", true, false, 3.2f);
                sound.PlayAt("door_heavy_open", P("A_PoolHatchL"), 1f, 0.8f);
                sound.Stinger("stinger_discovery", 0.7f);
                ui.Caption("…và nắp hầm dưới đáy hồ mở ra.", 3.8f);
            }));
            shots.Add(new Shot(B(1.0f, -6.6f, 1.0f), B(0f, -4.3f, -1.4f), 2.2f, 3.6f, () =>
            {
                ui.Caption("Bậc thang dẫn xuống hầm bể chứa — nơi trại cuối cùng của đoàn khảo sát. Hãy xuống đó.", 4.2f);
            }));
            return shots;
        }

        /// <summary>The eye beams fade after the cinematic (the eyes keep glowing).</summary>
        public void HideEyeBeams()
        {
            foreach (var b in eyeBeams) if (b != null) b.Show(false);
        }

        // ================================================================== II-6 armillary and moon
        public void TurnArmillary(int k, int notch)
        {
            Step("A_ArmRing" + k, notch, false);
            sound.PlayAt("mirror_rotate", P("I_Armillary" + k), 0.9f, 1.1f);
        }

        public List<Shot> MoonSequence()
        {
            var shots = new List<Shot>();
            Vector3 mirror = P("A_MoonMirror");
            shots.Add(new Shot(P("P_ObsLook") + Vector3.up * 0.4f, mirror, 1.4f, 3.2f, () =>
            {
                Open("A_MoonMirror", true, false, 3.4f);
                sound.PlayAt("mirror_rotate", mirror, 1f, 0.7f, 50f);
            }));
            shots.Add(new Shot(B(4.5f, -12.5f, 3.4f), P("P_MoonBeamTo"), 2.6f, 4.6f, () =>
            {
                MoonThroughCloud();
                sound.Stinger("stinger_discovery", 0.75f);
                game.Glyphs.Sync(game.State, false);
            }));
            return shots;
        }

        // ================================================================== II-7 ring stones and the hatch
        public void TurnRing(int i, int face)
        {
            Step("A_RingStone" + i, face, false);
            sound.PlayAt("stone_rotate", P("I_Ring" + i), 0.8f, 1.08f + i * 0.02f);
        }

        public List<Shot> DrainSequence()
        {
            var shots = new List<Shot>();
            shots.Add(new Shot(B(0f, -12.4f, 3.2f), B(0f, -4.4f, -0.3f), 1.4f, 5.0f, () =>
            {
                sound.PlayAt("stone_click", P("I_Ring3"), 1f, 0.8f);
                game.Water.DrainPool();
                game.Glyphs.Sync(game.State, false);          // the moonlit words fade from the falling water
            }));
            shots.Add(new Shot(B(2.6f, -8.0f, 2.4f), B(0f, -4.25f, -0.4f), 1.5f, 3.4f, () =>
            {
                Open("A_PoolHatchL", true, false, 3.0f);
                Open("A_PoolHatchR", true, false, 3.2f);
                sound.PlayAt("door_heavy_open", P("A_PoolHatchL"), 1f, 0.8f);
                sound.Stinger("stinger_discovery", 0.7f);
            }));
            return shots;
        }

        // ================================================================== frame
        void LateUpdate()
        {
            if (rig == null || game.State == null) return;
            var s = game.State;
            float dt = Time.deltaTime;
            float win = s.Diff.lumenSeconds;
            var torch = game.Torch;
            for (int k = 0; k < Puzzle.LumenStones; k++)
            {
                float since = s.seconds - s.lumenAt[k];
                float target = s.lumenDone ? 1f : since < win ? Mathf.Clamp01(1f - since / win) * 0.85f + 0.15f : 0f;
                if (!s.lumenDone && torch != null && torch.HoldId == "I_Lumen" + k) target = Mathf.Max(target, torch.HoldProgress * 0.6f);
                lumenShown[k] = Mathf.MoveTowards(lumenShown[k], target, dt * 2.5f);
                float pulse = 0.9f + 0.1f * Mathf.Sin(Time.time * 2.6f + k * 1.3f);
                SetGlow("A_LumenGlow" + k, lumenShown[k] * 1.8f * pulse);
                var l = lumenLights[k];
                if (l != null) { l.intensity = lumenShown[k] * 1.1f * pulse; l.enabled = lumenShown[k] > 0.02f; }
            }
            // eyes: lit in order, all glowing once the door opened; a wrong eye flashes and every glow dies
            var order = Solutions.EyeOrder(s);
            eyeWrongFlash = Mathf.MoveTowards(eyeWrongFlash, 0f, dt * 1.5f);
            for (int k = 0; k < Puzzle.Eyes; k++)
            {
                bool lit = s.eyesDone;
                for (int i = 0; i < s.eyesProgress && !lit; i++) if (order[i] - 16 == k) lit = true;
                float target = lit ? 1f : 0f;
                if (torch != null && torch.HoldId == "I_Eye" + k && !lit) target = torch.HoldProgress * 0.5f;
                if (eyeFlash[k] && eyeWrongFlash > 0f) target = eyeWrongFlash;
                if (eyeWrongFlash <= 0f) eyeFlash[k] = false;
                eyeShown[k] = Mathf.MoveTowards(eyeShown[k], target, dt * 3f);
                SetGlow("A_EyeGlow" + k, eyeShown[k] * 2f);
            }
            moonBeam.Residual = s.poolDrained && !Cinematic ? 0.85f : 1f;
            if (!Cinematic)
            {
                moonBeam.Show(MoonBeamOn(s));
                if (game.Atmos != null) game.Atmos.CloudBreak = 0f;
            }
        }

        bool Cinematic { get { return game.Cameras != null && game.Cameras.Busy; } }
    }
}
