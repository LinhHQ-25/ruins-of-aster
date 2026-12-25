// Ruins of Aster — which flames burn when. The explorers' camp lanterns always; the Aster braziers and lamps of the precinct
// catch from the oil channels when the water reaches the pool at dusk and burn through the night (doused by day); the
// survey team's lanterns in their last camp once the explorer relights them; the cistern sconces once the pool drains;
// the observatory braziers when its door opens.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class LampView : View
    {
        static readonly string[] Camp = { "L_CampLantern", "L_CampPostLantern" };
        static readonly string[] Survey = { "L_CampLanternA", "L_CampLanternB" };
        static readonly string[] Underground = { "L_CisternTorch0", "L_CisternTorch1", "L_SteleRoomTorch", "L_AltarStair" };
        static readonly string[] Observatory = { "L_ObsShaft", "L_ObsBrazier0", "L_ObsBrazier1", "L_ObsDome" };
        // bản 8: daylight / moonlight through the vault grates is not a flame: always there (it used to catch with the braziers)
        static readonly string[] Grates = { "L_CisternGrate1", "L_CisternGrate2" };
        readonly List<string> precinct = new List<string>();
        readonly Dictionary<string, LanternFlicker> flick = new Dictionary<string, LanternFlicker>();

        public override void Init(Expedition g)
        {
            base.Init(g);
            var special = new HashSet<string>(Camp);
            special.UnionWith(Survey);
            special.UnionWith(Underground);
            special.UnionWith(Observatory);
            special.UnionWith(Grates);
            foreach (var kv in rig.Lights())
            {
                var f = kv.Value.GetComponent<LanternFlicker>();
                if (f == null) continue;
                flick[kv.Key] = f;
                var fx = rig.Node("FX_Flame_" + kv.Key.Substring(2));
                if (fx != null)
                {
                    var fr = fx.GetComponent<Renderer>();
                    f.Bind(fr);
                    FlameFx.Attach(fr, f, rig.LightKind(kv.Key));     // bản 9: live fire in place of the solid cone
                }
                if (!special.Contains(kv.Key) && kv.Key != "L_Shrine3") precinct.Add(kv.Key);
            }
            // the shadow room is lit by its own spot lamp (ShrineView)
            if (flick.ContainsKey("L_Shrine3")) flick["L_Shrine3"].Set(false, true);
            // ignite outward from the pool
            Vector3 pool = P("W_Pool");
            precinct.Sort((a, b) => (P(a) - pool).sqrMagnitude.CompareTo((P(b) - pool).sqrMagnitude));
        }

        static bool PrecinctLit(ExpeditionState s)
        {
            if (s.chapter <= 1) return false;
            if (s.chapter == 4) return s.epilogueNight;
            return true;
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            foreach (var n in Camp) Set(n, true, instant);
            foreach (var n in Survey) Set(n, s.surveyCamp, instant);
            foreach (var n in Underground) Set(n, s.poolDrained, instant);
            foreach (var n in Observatory) Set(n, s.eyesDone, instant);
            foreach (var n in Grates) Set(n, true, instant);
            foreach (var n in precinct) Set(n, PrecinctLit(s), instant);
        }

        void Set(string n, bool on, bool instant)
        {
            LanternFlicker f;
            if (flick.TryGetValue(n, out f)) f.Set(on, instant);
        }

        /// <summary>Dusk: the flames catch one after another, spreading out from the pool along the oil channels.</summary>
        public void IgniteCascade(float over = 6f)
        {
            for (int i = 0; i < precinct.Count; i++)
            {
                string n = precinct[i];
                float t = over * i / Mathf.Max(1, precinct.Count - 1);
                Later(t, () =>
                {
                    LanternFlicker f;
                    if (flick.TryGetValue(n, out f)) { f.FadeSeconds = 1.2f; f.Set(true, false); }
                    sound.PlayAt("flame_ignite", P(n), 0.7f, Random.Range(0.92f, 1.08f));
                });
            }
        }

        public void Light(string[] group)
        {
            foreach (var n in group) { Set(n, true, false); sound.PlayAt("flame_ignite", P(n), 0.6f); }
        }

        public void LightSurveyCamp() { Light(Survey); }
        public void LightObservatory() { Light(Observatory); }
        public void LightUnderground() { foreach (var n in Underground) Set(n, true, false); }
    }
}
