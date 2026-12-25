// Ruins of Aster — the old forest (II-3): the mist wall that hides the stair tree until the keepers' route is walked, the
// three junctions (a wrong trail loops back to the first post, the right one draws the fireflies on ahead), and the
// creaking rope bridge between the stair tree and the canopy shrine.
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class ForestView : View
    {
        ParticleSystem guide;

        public override void Init(Expedition g)
        {
            base.Init(g);
            var mat = Resources.Load<Material>("FX/Firefly") ?? Resources.Load<Material>("FX/Dust");
            var go = new GameObject("Firefly guide");
            go.transform.SetParent(transform, false);
            guide = go.AddComponent<ParticleSystem>();
            guide.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = guide.main;
            main.loop = false;
            main.playOnAwake = false;
            main.duration = 1f;
            main.startLifetime = new ParticleSystem.MinMaxCurve(2.5f, 4f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.6f, 1.4f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.04f, 0.07f);
            main.startColor = new Color(0.85f, 1f, 0.45f, 1f);
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 60;
            var sh = guide.shape;
            sh.shapeType = ParticleSystemShapeType.Cone;
            sh.angle = 20f;
            sh.radius = 0.4f;
            var em = guide.emission;
            em.rateOverTime = 0f;
            em.SetBursts(new[] { new ParticleSystem.Burst(0f, 40) });
            var noise = guide.noise;
            noise.enabled = true;
            noise.strength = 0.4f;
            noise.frequency = 0.5f;
            var col = guide.colorOverLifetime;
            col.enabled = true;
            var gr = new Gradient();
            gr.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                       new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.15f), new GradientAlphaKey(0.8f, 0.7f), new GradientAlphaKey(0f, 1f) });
            col.color = gr;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        public override void Sync(ExpeditionState s, bool instant)
        {
            rig.SetSwitch("COLX_ForestMist", !s.forestDone);
            game.Atmos.SetForestMist(!s.forestDone, instant);
            sound.SetLoop("bridge", s.forestDone);
        }

        /// <summary>A right turn: the fireflies stream off down the trail toward the next junction (or the stair tree).</summary>
        public void RightTurn(int junction, int step)
        {
            Vector3 from = game.Player.Feet + Vector3.up * 1.2f;
            string next = step < 3 ? "PROP_JunctionPost" + step : "FX_ForestMist";
            Vector3 to = rig.Pos(next, from + game.Player.transform.forward * 6f);
            guide.transform.position = from;
            guide.transform.rotation = Quaternion.LookRotation((to - from).normalized + Vector3.up * 0.15f);
            guide.Play();
            sound.PlayAt("forest_chime", from, 0.8f, 1f + step * 0.12f);
        }

        public System.Collections.Generic.List<Shot> MistLifts()
        {
            var shots = new System.Collections.Generic.List<Shot>();
            game.Atmos.SetForestMist(false, false);
            rig.SetSwitch("COLX_ForestMist", false);
            shots.Add(new Shot(B(-40.4f, 25.6f, 2.0f), B(-47.5f, 25.0f, 5.5f), 1.6f, 4.6f, () =>
            {
                sound.PlayAt("forest_chime", P("FX_ForestMist"), 1f, 0.8f);
                sound.Stinger("stinger_discovery", 0.7f);
            }));
            return shots;
        }
    }
}
