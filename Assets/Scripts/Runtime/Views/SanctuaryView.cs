// Ruins of Aster — the sanctuary: the three bronze main valves (I-9) and their regulator gates, the cloth-covered dawn
// mirrors, the louvred sun drum on the ridge that lets the dawn in through one ceiling opening after another, the beams it
// throws onto the mirrors and from there onto the star basin, the four glowing segments of the basin, its sluice lever
// (III-3), and the altar slab that tips up over the stair from the stele room.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class SanctuaryView : View
    {
        readonly BeamStrip[] inBeams = new BeamStrip[Puzzle.DawnMirrors];
        readonly BeamStrip[] outBeams = new BeamStrip[Puzzle.DawnMirrors];
        readonly Renderer[] segments = new Renderer[Puzzle.RitualStages];
        readonly float[] segGlow = new float[Puzzle.RitualStages];
        MaterialPropertyBlock block;
        float hold, dawnLight, lastClock;
        int shownStage = -1, shownPass = -1;
        bool clothsOff, shownSluice, uncovering, climax;
        public float Hold { get { return hold; } }
        public int OnTarget { get; private set; }

        public override void Init(Expedition g)
        {
            base.Init(g);
            block = new MaterialPropertyBlock();
            var mat = Resources.Load<Material>("FX/SunRay");
            for (int k = 0; k < Puzzle.DawnMirrors; k++)
            {
                inBeams[k] = BeamStrip.Create("Dawn beam in " + k, transform, mat);
                inBeams[k].Width0 = 0.22f; inBeams[k].Width1 = 0.36f;
                inBeams[k].Color = new Color(1f, 0.72f, 0.45f);
                outBeams[k] = BeamStrip.Create("Dawn beam out " + k, transform, mat);
                outBeams[k].Width0 = 0.34f; outBeams[k].Width1 = 0.3f;
                outBeams[k].Color = new Color(1f, 0.8f, 0.55f);
            }
            var glowMat = Resources.Load<Material>("FX/StarGlow");
            for (int s = 0; s < Puzzle.RitualStages; s++)
            {
                var at = rig.Node("P_StarSegment" + s);
                if (at == null) continue;
                var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
                Destroy(q.GetComponent<Collider>());
                q.name = "Star segment " + s;
                q.transform.SetParent(at, false);
                q.transform.position = at.position + Vector3.up * 0.01f;
                q.transform.rotation = Quaternion.LookRotation(Vector3.down);
                q.transform.localScale = Vector3.one * 0.9f / Mathf.Max(0.001f, at.lossyScale.x);
                var r = q.GetComponent<Renderer>();
                if (glowMat != null) r.sharedMaterial = glowMat;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                r.enabled = false;
                segments[s] = r;
            }
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            for (int k = 0; k < Puzzle.DawnMirrors; k++) Step("A_DawnYoke" + k, s.dawnMirrors[k], instant);
            bool uncovered = s.chapter >= 3;
            if (instant || !uncovered)
            {
                for (int k = 0; k < Puzzle.DawnMirrors; k++)
                {
                    Open("A_DawnCloth" + k, uncovered, true);
                    SetVisible("A_DawnCloth" + k, !uncovered);
                }
                clothsOff = uncovered;
            }
            climax = false;
            shownSluice = s.ritualDone || (s.chapter == 3 && Puzzle.SluiceOpen(s, s.seconds));
            Open("I_StarSluice_Arm", shownSluice, instant);
            lastClock = s.seconds;
            Open("A_Altar", s.altarPassage, instant);
            Open("I_AltarPassage_Arm", s.altarPassage, instant);
            for (int i = 0; i < Puzzle.RitualStages; i++) if (instant) segGlow[i] = s.ritualLit[i] ? 1f : 0f;
            if (instant)
            {
                var drum = M("A_SunDrum");
                int st = s.chapter == 3 ? Puzzle.RitualPass(s, s.seconds) : 0;
                if (drum != null) drum.GoTo(st * drum.Amount, true);
                shownPass = st;
                shownStage = s.chapter == 3 ? Puzzle.RitualStage(s, s.seconds) : -1;
            }
        }

        // ================================================================== I-9 main valves
        public void TurnValve(int k)
        {
            var w = M("A_FinalWheel" + k);
            if (w != null) w.Turn(w.Amount, 2.4f);
            sound.PlayAt("valve_turn", P("I_FinalValve" + k), 1f, 0.95f + 0.04f * k);
        }

        public void WrongValve(int k)
        {
            TurnValve(k);
            Later(1.6f, () =>
            {
                for (int i = 0; i < Puzzle.MainValves; i++)
                {
                    var w = M("A_FinalWheel" + i);
                    if (w != null) w.Turn(-w.Amount * 0.5f, 0.9f);
                }
                sound.PlayAt("stone_thud", P("I_FinalValve1"), 1f, 0.8f);
                game.Water.CloseRegulators();
            });
        }

        /// <summary>The last valve: the release runs from the regulator basin to the pool, the shot lingers on the courtyard.</summary>
        public List<Shot> ReleaseSequence()
        {
            var shots = new List<Shot>();
            shots.Add(new Shot(B(5.6f, 4.2f, 3.1f), B(9.0f, 10.0f, 0.7f), 1.6f, 3.4f, () => game.Water.StartRelease()));
            shots.Add(new Shot(B(8.4f, -0.6f, 2.5f), B(5.4f, -5.0f, 0.4f), 2.2f, 4.2f));
            shots.Add(new Shot(P("P_EndCam"), P("P_EndLook"), 3.0f, 7.0f));
            return shots;
        }

        // ================================================================== dawn ritual
        /// <summary>Puts the cloth covers back on the dawn mirrors at once (the dawn cinematic then lifts them).</summary>
        public void CoverMirrors()
        {
            clothsOff = false;
            uncovering = false;
            for (int k = 0; k < Puzzle.DawnMirrors; k++)
            {
                SetVisible("A_DawnCloth" + k, true);
                Open("A_DawnCloth" + k, false, true);
            }
        }

        /// <summary>The cloths slide off one after another; the ritual (and its beams) starts once the last is clear.</summary>
        public void UncoverMirrors()
        {
            if (clothsOff || uncovering) return;
            uncovering = true;
            for (int k = 0; k < Puzzle.DawnMirrors; k++)
            {
                int kk = k;
                Later(0.4f * k, () =>
                {
                    Open("A_DawnCloth" + kk, true, false, 2.2f);
                    sound.PlayAt("cloth_rustle", P("I_DawnMirror" + kk), 0.8f, 0.95f + 0.05f * kk);
                    Later(2.3f, () =>
                    {
                        SetVisible("A_DawnCloth" + kk, false);
                        if (kk == Puzzle.DawnMirrors - 1) { clothsOff = true; uncovering = false; }
                    });
                });
            }
        }

        /// <summary>The fourth segment just lit: the beams stay on through the ending's first shots.</summary>
        public void BeginClimax() { climax = true; }

        public void TurnDawnMirror(int k, int notch)
        {
            Step("A_DawnYoke" + k, notch, false);
            sound.PlayAt("mirror_rotate", P("I_DawnMirror" + k), 0.9f, Random.Range(0.96f, 1.04f));
        }

        /// <summary>The lever is thrown; the water then follows the rules' clock (LateUpdate): it stands in the basin until the
        /// sun drum moves on, and the lever rises again as the basin drains.</summary>
        public void PullSluice(bool early)
        {
            Throw("I_StarSluice_Arm", "I_StarSluice", -1f);
        }

        public void SegmentLit(int stage)
        {
            sound.PlayAt("ritual_segment", P("P_StarSegment" + stage), 1f, 1f + stage * 0.06f);
        }

        public void AltarOpens()
        {
            Throw("I_AltarPassage_Arm", "I_AltarPassage");
            Later(0.8f, () =>
            {
                sound.PlayAt("chain_pull", P("A_Altar"), 1f, 0.85f);
                Open("A_Altar", true, false, 4.5f);
                sound.PlayAt("stone_slide", P("A_Altar"), 1f, 0.7f, 40f);
            });
        }

        public List<Shot> RitualDoneSequence()
        {
            var shots = new List<Shot>();
            Vector3 star = P("P_StarCentre");
            shots.Add(new Shot(B(3.2f, 19.0f, 3.6f), star, 1.6f, 4.2f, () =>
            {
                sound.Stinger("stinger_ritual", 0.9f);
                for (int s = 0; s < Puzzle.RitualStages; s++) segGlow[s] = 1.6f;
            }));
            shots.Add(new Shot(B(0f, 9.0f, 4.0f), B(0f, 19.4f, 5.6f), 3.0f, 4.0f));
            // bản 8: the gate above the fall opens again — the water comes back to the whole site
            if (game.State != null && game.State.fallStopped)
                shots.Add(new Shot(B(29.0f, 18.4f, 5.2f), B(30.2f, 24.6f, 6.4f), 2.0f, 5.0f, () =>
                {
                    game.Water.Refresh(game.State);
                    sound.PlayAt("chain_pull", P("I_FallGate"), 0.9f, 1f, 60f);
                    game.UI.Caption("Cửa xả trên vách mở lại. Thác đổ xuống bể nguồn, và nước lại chảy về khắp khu đền.", 4.6f);
                }));
            return shots;
        }

        // ================================================================== frame
        void LateUpdate()
        {
            if (rig == null || game.State == null) return;
            var s = game.State;
            float dt = Time.deltaTime;
            // holds count on the game clock (frozen under panels, cinematics and AR)
            float sdt = s.seconds - lastClock;
            lastClock = s.seconds;
            if (sdt < 0f || sdt > 0.25f) sdt = 0f;
            bool ritual = s.chapter == 3 && !s.ritualDone && clothsOff;
            // the climax keeps the last stage's beams on while the ending plays
            // (the clock stops as the ending starts, so after the ritual this is the stage that was just lit)
            int stage = s.chapter == 3 || climax ? Puzzle.RitualStage(s, s.seconds) : -1;
            // the star-basin sluice follows the rules: water stands in the basin for the drum pass in which it was opened
            bool sOpen = s.ritualDone || (s.chapter == 3 && Puzzle.SluiceOpen(s, s.seconds));
            if (sOpen != shownSluice)
            {
                shownSluice = sOpen;
                Open("I_StarSluice_Arm", sOpen, false, sOpen ? 0.55f : 1.2f);
                game.Water.StarBasin(sOpen);
                if (!sOpen) sound.PlayAt("water_drain", P("W_StarBasin"), 0.45f, 1.3f);
            }
            int pass = s.chapter == 3 ? Puzzle.RitualPass(s, s.seconds) : 0;
            // the sun drum turns a quarter at every stage change
            if (s.chapter == 3 && !s.ritualDone && pass != shownPass)
            {
                var drum = M("A_SunDrum");
                if (drum != null) drum.Turn(drum.Amount * (pass - Mathf.Max(0, shownPass)), 4f);
                shownPass = pass;
                if (shownStage >= 0) sound.PlayAt("sun_drum", P("A_SunDrum"), 0.9f, 0.9f + stage * 0.05f, 50f);
                shownStage = stage;
                if (game.Playing) game.RitualStageChanged(stage);
            }
            dawnLight = Mathf.MoveTowards(dawnLight, ritual || climax ? 1f : 0f, dt * 0.5f);
            // beams: aperture of this stage › each dawn mirror › reflected toward the basin
            OnTarget = 0;
            Vector3 star = P("P_StarCentre");
            Vector3 ap = stage >= 0 ? P("P_DawnAperture" + stage) : Vector3.zero;
            for (int k = 0; k < Puzzle.DawnMirrors; k++)
            {
                var yoke = rig.Node("A_DawnYoke" + k);
                var nrm = rig.Node("A_DawnYoke" + k + "_N");
                bool show = (ritual || (climax && dawnLight > 0.01f)) && yoke != null && nrm != null && stage >= 0;
                inBeams[k].Show(show);
                outBeams[k].Show(show);
                if (!show) continue;
                Vector3 c = yoke.position;
                Vector3 n = (nrm.position - c).normalized;
                Vector3 d = (c - ap).normalized;
                Vector3 r = Vector3.Reflect(d, n).normalized;
                // where the reflected ray crosses the basin's level
                Vector3 up = rig.BlenderDir(0, 0, 1).normalized;
                float den = Vector3.Dot(r, up);
                float t = Mathf.Abs(den) > 1e-3f ? Vector3.Dot(star - c, up) / den : 6f;
                if (t <= 0f || t > 9f) t = 6f;
                Vector3 hit = c + r * t;
                bool aim = s.dawnMirrors[k] == Solutions.RitualNotches(s, stage)[k] && !(M("A_DawnYoke" + k) != null && M("A_DawnYoke" + k).Busy);
                if (aim) { OnTarget++; hit = star + (hit - star) * 0.15f; }
                inBeams[k].SetPoints(new[] { ap, c });
                outBeams[k].SetPoints(new[] { c, hit });
                inBeams[k].Intensity = 0.32f * dawnLight;
                outBeams[k].Intensity = (aim ? 0.42f : 0.22f) * dawnLight;
            }
            // holding the light: all three on the basin (and water standing in it at the last stage) for the hold time
            bool water = Puzzle.SluiceOpen(s, s.seconds);
            bool ready = ritual && stage >= 0 && !s.ritualLit[stage] && OnTarget == Puzzle.DawnMirrors && (stage < Puzzle.RitualStages - 1 || water) && !MirrorsBusy();
            if (ready && game.WorldRunning)
            {
                hold += sdt;
                if (hold >= Puzzle.LightHoldSeconds) { hold = 0f; game.RitualHeld(stage); }
            }
            else if (!ready) hold = Mathf.MoveTowards(hold, 0f, dt * 2f);
            // segments glow: lit ones steady, the current one brightening while it is held
            for (int i = 0; i < Puzzle.RitualStages; i++)
            {
                float target = s.ritualLit[i] ? 1f : i == stage && ritual ? hold / Puzzle.LightHoldSeconds * 0.6f : 0f;
                if (segGlow[i] > 1f) target = 1f;
                segGlow[i] = Mathf.MoveTowards(segGlow[i], Mathf.Max(target, segGlow[i] > 1f ? segGlow[i] - dt * 0.3f : target), dt * 1.5f);
                var r = segments[i];
                if (r == null) continue;
                r.enabled = segGlow[i] > 0.01f;
                r.GetPropertyBlock(block);
                block.SetFloat("_Glow", segGlow[i] * (0.85f + 0.15f * Mathf.Sin(Time.time * 2.2f + i)));
                r.SetPropertyBlock(block);
            }
        }

        bool MirrorsBusy()
        {
            for (int k = 0; k < Puzzle.DawnMirrors; k++) { var m = M("A_DawnYoke" + k); if (m != null && m.Busy) return true; }
            return false;
        }
    }
}
