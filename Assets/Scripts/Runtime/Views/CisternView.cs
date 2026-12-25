// Ruins of Aster — the cistern under the court (II-8, II-9, III-1): the tide that rises with every surge of the pool's drain,
// the three corridors (A floods with every surge, B — the old flood channel — is dry only while sluice lever 1 alone is
// pulled, C floods with the surges unless lever 2 holds it), the shared counterweight of the two levers and their flood
// gates, the rumble that warns ~10 s ahead, the survey team's last camp with the shortcut door and the court hatch, the
// tablet door, the stele (broken, then restored), the dig and the lumen-run gallery.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class CisternView : View
    {
        static readonly string[] CorridorWater = { "W_CisternA", "W_CisternB", "W_CisternC" };
        static readonly string[] CorridorCol = { "COLX_CorridorA", "COLX_CorridorB", "COLX_CorridorC" };
        static readonly string[][] CorridorEnds = { new[] { "P_CorridorA_E", "P_CorridorA_W" }, new[] { "P_CorridorB_S", "P_CorridorB_N" }, new[] { "P_CorridorC_E", "P_CorridorC_W" } };
        readonly Transform[] water = new Transform[3];
        readonly Vector3[] waterRest = new Vector3[3];
        readonly float[] waterZ = new float[3];
        readonly bool[] flooded = new bool[3];
        readonly Transform[] pools = new Transform[3];
        readonly Vector3[] poolRest = new Vector3[3];
        readonly Renderer[] waterR = new Renderer[3];
        float low, surge;
        readonly float[] restZ = new float[3];
        float level, rumble;
        bool warnedThisCycle;
        readonly List<GameObject> tablets = new List<GameObject>();
        readonly float[] runShown = new float[8];
        readonly Light[] runLights = new Light[8];
        Vector3 up;

        public override void Init(Expedition g)
        {
            base.Init(g);
            up = rig.BlenderDir(0, 0, 1).normalized;
            low = rig.Manifest.CisternLow;
            surge = rig.Manifest.CisternSurge;
            for (int i = 0; i < 3; i++)
            {
                water[i] = rig.Node(CorridorWater[i]);
                if (water[i] == null) continue;
                waterRest[i] = water[i].position;
                waterR[i] = water[i].GetComponent<Renderer>();
                restZ[i] = rig.BlenderPoint(waterRest[i]).z;
                pools[i] = rig.Node("W_CisternPoolC" + i);
                if (pools[i] != null) poolRest[i] = pools[i].position;
            }
            // bản 8: each lumen-run stone also lights the gallery around it when it glows (the glow alone was a small
            // stone in a dark hall, and before this round it sat inside a rock block, so a charged stone hardly showed)
            for (int k = 0; k < Puzzle.ShrineParts[5] && k < runLights.Length; k++)
            {
                var t = rig.Node("I_Shrine5_" + k);
                if (t == null) continue;
                var go = new GameObject("Run light " + k);
                go.transform.SetParent(t, false);
                go.transform.position = t.position + up * 0.05f;
                var l = go.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(0.45f, 1f, 0.72f);
                l.range = 2.8f;
                l.intensity = 0f;
                l.shadows = LightShadows.None;
                l.enabled = false;
                runLights[k] = l;
            }
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            for (int k = 0; k < 2; k++) Open("I_Sluice" + k + "_Arm", s.cisternLevers[k], instant);
            Open("A_FloodGate0", !(s.cisternLevers[0] && !s.cisternLevers[1]), instant);
            Open("A_FloodGate1", !s.cisternLevers[1], instant);
            Open("A_ShortcutBar", s.shortcutOpen, instant);
            Open("A_ShortcutDoor", s.shortcutOpen, instant);
            Open("A_ShortcutHatch", s.shortcutOpen, instant);
            Open("A_TabletDoor", s.tabletDoorOpen, instant);
            SetVisible("A_SteleRestored", s.steleRestored);
            var soil = M("A_DigSoil");
            if (soil != null) soil.SetLevel(s.steleRestored ? 1f : ExpeditionState.Count(s.fragments) / (float)Puzzle.Fragments, instant);
            BuildTablets(s);
            if (instant)
            {
                bool tide = Puzzle.TideOn(s);
                level = tide ? Puzzle.CisternLevel(s.seconds, s.Diff.cisternCycle) : 0f;
                for (int i = 0; i < 3; i++) { flooded[i] = tide && Puzzle.CorridorFlooded(s, i, level); waterZ[i] = TargetZ(s, i); }
                ApplyWater(s);
            }
        }

        // ================================================================== tide
        float TargetZ(ExpeditionState s, int i)
        {
            float tide = low + (surge - low) * level;
            switch (i)
            {
                case 0: return tide;
                case 1: return Puzzle.TideOn(s) && Puzzle.CorridorFlooded(s, 1, level) ? surge - 0.1f : low;
                default: return s.cisternLevers[1] ? low : tide;
            }
        }

        void ApplyWater(ExpeditionState s)
        {
            for (int i = 0; i < 3; i++)
            {
                if (water[i] == null) continue;
                water[i].position = waterRest[i] + up * (waterZ[i] - restZ[i]);
                if (waterR[i] != null) waterR[i].enabled = s.poolDrained;
                if (pools[i] != null) pools[i].position = poolRest[i] + up * (0.22f * level);
                rig.SetSwitch(CorridorCol[i], s.poolDrained && flooded[i]);
            }
        }

        void Update()
        {
            if (rig == null || game.State == null) return;
            var s = game.State;
            if (!s.poolDrained) { ApplyWater(s); return; }
            float dt = Time.deltaTime;
            float cycle = s.Diff.cisternCycle;
            bool tide = Puzzle.TideOn(s);                       // bản 7: off — the corridors stay dry
            level = tide ? Puzzle.CisternLevel(s.seconds, cycle) : 0f;
            float toSurge = tide ? Puzzle.SecondsToSurge(s.seconds, cycle) : 1e6f;
            for (int i = 0; i < 3; i++)
            {
                // the B channel and the lever-held C move with the gates (a few seconds), the open corridors with the tide
                waterZ[i] = Mathf.MoveTowards(waterZ[i], TargetZ(s, i), dt * (i == 0 ? 0.8f : 0.35f));
                // a corridor counts as flooded (blocks, washes back) once the water has actually risen in it
                // and stays so until the water has fallen back below wading depth
                bool deep = waterZ[i] > low + (surge - low) * Puzzle.CorridorDeep;
                bool wet = tide && Puzzle.CorridorFlooded(s, i, level);
                bool now = flooded[i] ? (wet || deep) : wet && waterZ[i] >= TargetZ(s, i) - 0.2f;
                if (now && !flooded[i]) WashBack(i);
                flooded[i] = now;
            }
            ApplyWater(s);
            // the rumble grows over the last ten seconds before a surge, and the HUD is told once per cycle
            bool near = toSurge < 10f && Underground();
            rumble = Mathf.MoveTowards(rumble, near ? 1f - toSurge / 10f : 0f, dt * 0.8f);
            sound.SetLoopLevel("surge", rumble);
            if (near && !warnedThisCycle && s.chapter >= 2)
            {
                warnedThisCycle = true;
                game.UI.Toast("Tiếng ì ầm dưới hầm — nước sắp dâng.", 4f);
            }
            if (toSurge > 12f) warnedThisCycle = false;
            // lumen-run stones
            int off = Puzzle.ShrineOffset[5];
            float win = s.Diff.lumenSeconds * 1.5f;
            var torch = game.Torch;
            for (int k = 0; k < Puzzle.ShrineParts[5]; k++)
            {
                int t = s.shrinePos[off + k];
                float since = t > 0 ? s.seconds - (t - 1) / 10f : 1e6f;
                float target = s.shrineDone[5] ? 1f : since < win ? 1f - since / win * 0.8f : 0f;
                if (torch != null && torch.HoldId == "I_Shrine5_" + k) target = Mathf.Max(target, torch.HoldProgress * 0.6f);
                runShown[k] = Mathf.MoveTowards(runShown[k], target, dt * 2.5f);
                float pulse = 0.9f + 0.1f * Mathf.Sin(Time.time * 2.6f + k * 1.3f);
                SetGlow("A_RunGlow" + k, runShown[k] * 1.8f * pulse);
                var rl = k < runLights.Length ? runLights[k] : null;
                if (rl != null) { rl.intensity = runShown[k] * 1.1f * pulse; rl.enabled = runShown[k] > 0.02f; }
            }
        }

        bool Underground() { return game.Player != null && rig.BlenderPoint(game.Player.Feet).z < -2f; }

        /// <summary>A corridor floods with the explorer inside: the water pushes them back to the nearer end.</summary>
        void WashBack(int i)
        {
            var col = rig.Node(CorridorCol[i]);
            if (col == null || game.Player == null) return;
            var c = col.GetComponent<Collider>();
            Vector3 feet = game.Player.Feet;
            bool inside = false;
            if (c != null)
            {
                bool was = c.enabled;
                c.enabled = true;
                Vector3 cp = c.ClosestPoint(feet + up * 0.9f);
                inside = (cp - (feet + up * 0.9f)).sqrMagnitude < 0.04f;
                c.enabled = was;
            }
            sound.PlayAt("water_surge", col.position, 0.9f);
            if (!inside) return;
            string best = null;
            float bd = float.MaxValue;
            foreach (var e in CorridorEnds[i])
            {
                var t = rig.Node(e);
                if (t == null) continue;
                float d = (t.position - feet).sqrMagnitude;
                if (d < bd) { bd = d; best = e; }
            }
            if (best != null) game.WashBack(rig.Pos(best), col.position);
        }

        // ================================================================== levers, camp, door, stele
        public void PullLever(int k, bool on)
        {
            var arm = M("I_Sluice" + k + "_Arm");
            if (arm != null) { arm.Duration = 0.7f; arm.Open(on); }
            sound.PlayAt("lever_pull", P("I_Sluice" + k), 0.9f);
            sound.PlayAt("chain_pull", P("I_Sluice" + k), 0.8f, on ? 1f : 0.9f);
            // the other lever drops with the shared counterweight
            var other = M("I_Sluice" + (1 - k) + "_Arm");
            if (other != null && on && other.IsOpen) { other.Duration = 1.1f; other.Open(false); Later(0.4f, () => sound.PlayAt("lever_pull", P("I_Sluice" + (1 - k)), 0.6f, 0.85f)); }
            var s = game.State;
            Later(0.5f, () =>
            {
                Open("A_FloodGate0", !(s.cisternLevers[0] && !s.cisternLevers[1]), false, 2f);
                Open("A_FloodGate1", !s.cisternLevers[1], false, 2f);
                sound.PlayAt("stone_slide", P("A_FloodGate0"), 0.6f);
                sound.PlayAt("stone_slide", P("A_FloodGate1"), 0.6f, 1.1f);
            });
        }

        public void ShortcutOpens()
        {
            Open("A_ShortcutBar", true, false, 0.9f);
            sound.PlayAt("bolt_release", P("I_Shortcut"), 0.9f);
            Later(0.9f, () => { Open("A_ShortcutDoor", true, false, 2.4f); sound.PlayAt("door_iron", P("A_ShortcutDoor"), 1f); });
            Later(1.6f, () => { Open("A_ShortcutHatch", true, false, 3f); sound.PlayAt("door_iron", P("A_ShortcutHatch"), 0.8f, 0.8f, 50f); });
        }

        public List<Shot> TabletDoorSequence()
        {
            var shots = new List<Shot>();
            Vector3 door = P("A_TabletDoor");
            shots.Add(new Shot(B(-1.6f, 16.0f, -3.3f), door, 1.0f, 4.2f, () =>
            {
                BuildTablets(game.State);
                sound.PlayAt("stone_click", door, 1f);
                Later(0.8f, () => { Open("A_TabletDoor", true, false, 3.6f); sound.PlayAt("stone_slide", door, 1f, 0.8f); });
                sound.Stinger("stinger_discovery", 0.7f);
            }));
            return shots;
        }

        /// <summary>The five placed tablets, each carrying its word, in the slots of the door (they slide away with it).</summary>
        void BuildTablets(ExpeditionState s)
        {
            if (!s.tabletDoorOpen) { foreach (var t in tablets) if (t != null) Destroy(t); tablets.Clear(); return; }
            if (tablets.Count > 0) return;
            var door = rig.Node("A_TabletDoor");
            if (door == null) return;
            Material stone = null;
            var dr = door.GetComponentInChildren<Renderer>();
            if (dr != null) stone = dr.sharedMaterial;
            Vector3 n = -rig.BlenderDir(1, 0, 0).normalized;          // the slots face west, into the camp
            Vector3 r = -rig.BlenderDir(0, 1, 0).normalized;
            for (int k = 0; k < Puzzle.TabletSlots; k++)
            {
                var slot = rig.Node("P_TabletSlot" + k);
                if (slot == null) continue;
                var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Destroy(go.GetComponent<Collider>());
                go.name = "Tablet " + k;
                go.transform.SetParent(door, true);
                go.transform.position = slot.position + n * 0.01f;
                go.transform.rotation = Quaternion.LookRotation(-n, up);
                go.transform.localScale = new Vector3(0.38f, 0.24f, 0.05f);
                if (stone != null) go.GetComponent<Renderer>().sharedMaterial = stone;
                tablets.Add(go);
                var f = new GlyphFrame { c = slot.position + n * 0.037f, n = n, r = r, u = up, halfW = 0.17f, halfH = 0.1f, parent = door };
                var cells = new List<int> { Lexicon.GlyphFor(s, Puzzle.TabletWords[Puzzle.TabletOrder[k]]) };
                var plate = GlyphPlate.Create("tablet" + k, door, n, r, GlyphPlate.Layout(f, cells, 0.9f, 1), GlyphInk.Carved, 0.002f);
                tablets.Add(plate.gameObject);
            }
        }

        public void DigProgress(int found)
        {
            var soil = M("A_DigSoil");
            if (soil != null) { soil.Duration = 1.5f; soil.SetLevel(found / (float)Puzzle.Fragments); }
            sound.PlayAt("dig_brush", P("I_DigSite"), 0.8f);
        }

        public List<Shot> SteleRestoredSequence()
        {
            var shots = new List<Shot>();
            Vector3 stele = P("I_Stele");
            shots.Add(new Shot(B(3.9f, 14.6f, -3.0f), stele + up * 0.6f, 1.2f, 3.6f, () =>
            {
                SetVisible("A_SteleRestored", true);
                StartCoroutine(Rise(rig.Node("A_SteleRestored")));
                sound.PlayAt("stone_slide", stele, 1f, 0.75f);
                sound.Stinger("stinger_discovery", 0.75f);
                game.Glyphs.Sync(game.State, false);
            }));
            return shots;
        }

        /// <summary>The restored stele settles onto its base (the five fragments fitted together, lowered into place).</summary>
        System.Collections.IEnumerator Rise(Transform t)
        {
            if (t == null) yield break;
            Vector3 home = t.localPosition;
            Vector3 upL = t.parent != null ? t.parent.InverseTransformDirection(up) : up;
            for (float k = 0f; k < 2.2f && t != null; k += Time.deltaTime)
            {
                float e = Smooth(k / 2.2f);
                t.localPosition = home + upL * 0.35f * (1f - e);
                yield return null;
            }
            if (t != null) t.localPosition = home;
            sound.PlayAt("stone_thud", P("I_Stele"), 0.9f, 0.8f);
        }
    }
}
