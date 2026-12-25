// Ruins of Aster — time of day and weather. Chapter I is a drizzly afternoon with sun breaks (clouds pass on a fixed rhythm,
// which the light puzzle has to wait out), dusk falls after the pool fills, chapter II is a clear moonlit night with the
// Aster sky, chapter III is the dawn (the sky brightens with every lit segment of the star basin) and the epilogue is a clear
// day or night. Underground the sky lights fade out. Also: fog, ambient, sky material, reflection probe, rain, mist banks,
// dust in light shafts, pollen by day, fireflies and glowing fungus by night, the forest mist wall, and quality tiers.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Aster
{
    public enum SkyPhase { Afternoon, Sunset, Night, Predawn, Dawn, Morning }

    public class Atmosphere : MonoBehaviour
    {
        public Light Sun { get; private set; }
        public Light Moon { get; private set; }
        WorldRig rig;
        Transform follow;
        ReflectionProbe probe;
        readonly List<ReflectionProbe> roomProbes = new List<ReflectionProbe>();
        int quality = 1;
        Material sky;

        // ------------------------------------------------------------------ sky states
        struct SkyState
        {
            public Vector3 sunDir, moonDir;
            public Color sunCol, moonCol, ambSky, ambEq, ambGnd, fog, skyTint, horizon;
            public float sunInt, moonInt, fogDensity, night, exposure, rain, mist, shadow, stars;
        }

        SkyState cur, from, to;
        float blend = 1f, blendSeconds = 1f;
        SkyPhase phase = SkyPhase.Afternoon;
        public SkyPhase Phase { get { return phase; } }
        public bool Transitioning { get { return blend < 1f; } }

        // weather and clouds
        float rainNow, wet, chapterRain;
        float cloudFactor = 1f, cloudClock;
        float cloud;                       // 0 clear .. 1 a cloud covers the sun
        public float Rain { get { return rainNow; } }
        /// <summary>bản 8: 0..1, a gap in the rain cloud over the ruins (set by the moon cinematic: the moon breaks through
        /// for the moonbeam, then the cloud closes again). Thins the cloud deck, lets the moon and stars through and eases
        /// the drizzle while it is open.</summary>
        public float CloudBreak { get; set; }
        float breakNow;
        /// <summary>How much the rain cloud covers the sky now (0 clear .. 1 full deck), after any cloud break.</summary>
        public float Overcast { get { return Mathf.Clamp01(rainNow * 1.1f) * (1f - 0.8f * breakNow); } }
        /// <summary>0..1: how much direct sunlight reaches the ground now (clouds and time of day).</summary>
        public float SunFactor { get; private set; }
        /// <summary>The sun is fully out (no cloud in front of it) — the light puzzle only counts these seconds.</summary>
        public bool SunClear { get { return cloud < 0.12f && cur.sunInt > 0.6f; } }
        public float SecondsToCloud { get; private set; }
        public float NightAmount { get { return cur.night; } }

        // underground / indoors
        float outdoor = 1f, outdoorTarget = 1f;
        public float Outdoor { get { return outdoor; } }

        ParticleSystem pollen, rain, splash, wisps, fireflies, forestMist;
        readonly List<ParticleSystem> fireflyPatches = new List<ParticleSystem>();
        readonly List<ParticleSystem> waterMists = new List<ParticleSystem>();
        readonly List<ParticleSystem> fungus = new List<ParticleSystem>();
        // bản 9: the two light wells over the flood chambers carry the sky down into the cistern — pale daylight by day, a faint
        // cold trace of moonlight at night, almost nothing under rain cloud (they used to be a warm beam at every hour)
        readonly List<Renderer> wellBeams = new List<Renderer>();
        readonly List<ParticleSystem> wellMotes = new List<ParticleSystem>();
        MaterialPropertyBlock wellBlock;
        float restored;
        float ruinNow = 1f;
        bool forestMistOn = true;
        float forestMistK = 1f;

        static readonly int WetId = Shader.PropertyToID("_AsterWet"), RainId = Shader.PropertyToID("_AsterRain"),
            NightId = Shader.PropertyToID("_AsterNight"), AgeId = Shader.PropertyToID("_AsterAge"),
            RuinId = Shader.PropertyToID("_AsterRuin");

        public void Init(WorldRig worldRig, Light sceneSun)
        {
            rig = worldRig;
            Sun = sceneSun;
            if (Sun == null)
            {
                var go = new GameObject("Sun");
                Sun = go.AddComponent<Light>();
            }
            Sun.type = LightType.Directional;
            Sun.shadows = LightShadows.Soft;
            Sun.shadowBias = 0.04f;
            Sun.shadowNormalBias = 0.35f;
            RenderSettings.sun = Sun;
            var mg = new GameObject("Moon");
            mg.transform.SetParent(transform, false);
            Moon = mg.AddComponent<Light>();
            Moon.type = LightType.Directional;
            Moon.shadows = LightShadows.Soft;
            Moon.shadowStrength = 0.75f;
            Moon.shadowBias = 0.05f;
            Moon.shadowNormalBias = 0.4f;
            Moon.intensity = 0f;
            Moon.enabled = false;

            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;
            RenderSettings.reflectionIntensity = 0.9f;
            sky = RenderSettings.skybox;
            if (sky == null) Debug.LogWarning("ASTER: scene has no skybox (expected Materials/AsterSky.mat).");
            ConfigureNightSky();

            BuildProbe();
            BuildFx();
            BuildWeather();
            BuildNightFx();
            DryZones();
            cur = from = to = State(SkyPhase.Afternoon);
            Apply();
        }

        // ================================================================== key states
        Vector3 Dir(float headingDeg, float elevationDeg)
        {
            // direction the light travels: from the sky point toward the ground
            float h = headingDeg * Mathf.Deg2Rad, e = elevationDeg * Mathf.Deg2Rad;
            Vector3 toSky = rig.BlenderDir(Mathf.Sin(h) * Mathf.Cos(e), Mathf.Cos(h) * Mathf.Cos(e), Mathf.Sin(e)).normalized;
            return -toSky;
        }

        static Color C(float r, float g, float b) { return new Color(r, g, b); }

        SkyState State(SkyPhase p)
        {
            var s = new SkyState();
            Vector3 moonEast = Dir(108f, 30f);
            switch (p)
            {
                case SkyPhase.Afternoon:
                    // chapter I: an afternoon deep in the jungle (bản 8: darker and greener, the canopy keeps the light down).
                    // The sun itself stays strong and warm: the mirrors of the hall of light still catch a clear beam
                    // (their beams follow SunFactor, a ratio, so the puzzle does not change).
                    s.sunDir = rig.SunDirection; s.sunCol = C(1f, 0.88f, 0.7f); s.sunInt = 1.08f; s.shadow = 0.9f;
                    s.moonDir = moonEast; s.moonCol = C(0.6f, 0.7f, 0.95f); s.moonInt = 0f;
                    s.ambSky = C(0.4f, 0.48f, 0.5f); s.ambEq = C(0.3f, 0.36f, 0.3f); s.ambGnd = C(0.13f, 0.14f, 0.1f);
                    s.fog = C(0.46f, 0.55f, 0.5f); s.fogDensity = 0.011f; s.night = 0f; s.exposure = 0.88f; s.rain = 0f; s.mist = 0.55f;
                    s.skyTint = C(0.85f, 0.92f, 0.9f); s.horizon = C(0.82f, 0.92f, 0.86f); s.stars = 0f;
                    break;
                case SkyPhase.Sunset:
                    s.sunDir = Dir(255f, 3.5f); s.sunCol = C(1f, 0.52f, 0.26f); s.sunInt = 0.62f; s.shadow = 0.7f;
                    s.moonDir = Dir(100f, 4f); s.moonCol = C(0.62f, 0.68f, 0.9f); s.moonInt = 0.04f;
                    s.ambSky = C(0.38f, 0.33f, 0.42f); s.ambEq = C(0.42f, 0.29f, 0.22f); s.ambGnd = C(0.14f, 0.11f, 0.1f);
                    s.fog = C(0.56f, 0.4f, 0.36f); s.fogDensity = 0.0105f; s.night = 0.3f; s.exposure = 0.85f; s.rain = 0f; s.mist = 0.7f;
                    s.skyTint = C(1.1f, 0.78f, 0.62f); s.horizon = C(1.4f, 0.75f, 0.45f); s.stars = 0.1f;
                    break;
                case SkyPhase.Night:
                    s.sunDir = Dir(270f, -20f); s.sunCol = C(0.2f, 0.25f, 0.4f); s.sunInt = 0f; s.shadow = 0.7f;
                    s.moonDir = moonEast; s.moonCol = C(0.58f, 0.68f, 0.95f); s.moonInt = 0.3f;
                    s.ambSky = C(0.075f, 0.095f, 0.17f); s.ambEq = C(0.05f, 0.062f, 0.095f); s.ambGnd = C(0.024f, 0.024f, 0.03f);
                    s.fog = C(0.05f, 0.07f, 0.11f); s.fogDensity = 0.011f; s.night = 1f; s.exposure = 1f; s.rain = 0f; s.mist = 0.6f;
                    s.skyTint = Color.white; s.horizon = C(0.9f, 0.95f, 1.1f); s.stars = 1f;
                    break;
                case SkyPhase.Predawn:
                    s.sunDir = Dir(80f, -6f); s.sunCol = C(0.9f, 0.5f, 0.4f); s.sunInt = 0.05f; s.shadow = 0.6f;
                    s.moonDir = Dir(250f, 14f); s.moonCol = C(0.62f, 0.7f, 0.92f); s.moonInt = 0.16f;
                    s.ambSky = C(0.2f, 0.2f, 0.3f); s.ambEq = C(0.2f, 0.16f, 0.18f); s.ambGnd = C(0.06f, 0.055f, 0.06f);
                    s.fog = C(0.3f, 0.27f, 0.33f); s.fogDensity = 0.0135f; s.night = 0.72f; s.exposure = 0.9f; s.rain = 0f; s.mist = 1f;
                    s.skyTint = C(0.95f, 0.85f, 0.95f); s.horizon = C(1.3f, 0.8f, 0.75f); s.stars = 0.55f;
                    break;
                case SkyPhase.Dawn:
                    s.sunDir = Dir(78f, 7f); s.sunCol = C(1f, 0.64f, 0.42f); s.sunInt = 0.72f; s.shadow = 0.75f;
                    s.moonDir = Dir(255f, 8f); s.moonCol = C(0.62f, 0.7f, 0.92f); s.moonInt = 0.02f;
                    s.ambSky = C(0.46f, 0.44f, 0.54f); s.ambEq = C(0.5f, 0.38f, 0.32f); s.ambGnd = C(0.16f, 0.13f, 0.12f);
                    s.fog = C(0.66f, 0.55f, 0.55f); s.fogDensity = 0.012f; s.night = 0.22f; s.exposure = 0.95f; s.rain = 0f; s.mist = 1f;
                    s.skyTint = C(1.08f, 0.9f, 0.86f); s.horizon = C(1.5f, 0.9f, 0.6f); s.stars = 0.08f;
                    break;
                default:      // Morning: the restored site under a clear sky
                    s.sunDir = Dir(118f, 34f); s.sunCol = C(1f, 0.93f, 0.8f); s.sunInt = 1.22f; s.shadow = 0.82f;
                    s.moonDir = Dir(250f, -10f); s.moonCol = C(0.6f, 0.7f, 0.95f); s.moonInt = 0f;
                    s.ambSky = C(0.58f, 0.69f, 0.8f); s.ambEq = C(0.47f, 0.53f, 0.47f); s.ambGnd = C(0.26f, 0.24f, 0.19f);
                    s.fog = C(0.68f, 0.78f, 0.78f); s.fogDensity = 0.0082f; s.night = 0f; s.exposure = 1.05f; s.rain = 0f; s.mist = 0.45f;
                    s.skyTint = Color.white; s.horizon = Color.white; s.stars = 0f;
                    break;
            }
            return s;
        }

        static SkyState Lerp(SkyState a, SkyState b, float t)
        {
            var s = new SkyState();
            s.sunDir = Vector3.Slerp(a.sunDir, b.sunDir, t).normalized;
            s.moonDir = Vector3.Slerp(a.moonDir, b.moonDir, t).normalized;
            s.sunCol = Color.Lerp(a.sunCol, b.sunCol, t); s.moonCol = Color.Lerp(a.moonCol, b.moonCol, t);
            s.ambSky = Color.Lerp(a.ambSky, b.ambSky, t); s.ambEq = Color.Lerp(a.ambEq, b.ambEq, t); s.ambGnd = Color.Lerp(a.ambGnd, b.ambGnd, t);
            s.fog = Color.Lerp(a.fog, b.fog, t); s.skyTint = Color.Lerp(a.skyTint, b.skyTint, t); s.horizon = Color.Lerp(a.horizon, b.horizon, t);
            s.sunInt = Mathf.Lerp(a.sunInt, b.sunInt, t); s.moonInt = Mathf.Lerp(a.moonInt, b.moonInt, t);
            s.fogDensity = Mathf.Lerp(a.fogDensity, b.fogDensity, t); s.night = Mathf.Lerp(a.night, b.night, t);
            s.exposure = Mathf.Lerp(a.exposure, b.exposure, t); s.rain = Mathf.Lerp(a.rain, b.rain, t); s.mist = Mathf.Lerp(a.mist, b.mist, t);
            s.shadow = Mathf.Lerp(a.shadow, b.shadow, t); s.stars = Mathf.Lerp(a.stars, b.stars, t);
            return s;
        }

        /// <summary>Moves the sky toward a phase over `seconds` (0 = at once). A blend toward a partial dawn uses `amount`.</summary>
        public void GoTo(SkyPhase p, float seconds, float amount = 1f)
        {
            var target = State(p);
            if (p == SkyPhase.Dawn && amount < 1f) target = Lerp(State(SkyPhase.Predawn), target, amount);
            phase = p;
            from = cur;
            to = target;
            blendSeconds = Mathf.Max(0.0001f, seconds);
            blend = seconds <= 0f ? 1f : 0f;
            if (seconds <= 0f) { cur = to; Apply(); RefreshReflections(); }
        }

        /// <summary>The sky for the state at load time and for the slow drifts inside a chapter.</summary>
        public void Follow(Aster.Core.ExpeditionState s, bool instant)
        {
            SkyPhase p;
            float amount = 1f;
            if (s.chapter <= 1) p = SkyPhase.Afternoon;
            else if (s.chapter == 2) p = SkyPhase.Night;
            else if (s.chapter == 3) { p = SkyPhase.Dawn; amount = 0.2f + 0.8f * Aster.Core.Puzzle.RitualLitCount(s) / 4f; }
            else p = s.epilogueNight ? SkyPhase.Night : SkyPhase.Morning;
            cloudFactor = s.Diff.cloudFactor;
            restored = s.chapter >= 4 ? 1f : 0f;
            // bản 8: the night of chapter II is a wet one — a light, steady drizzle (the epilogue's night stays clear)
            chapterRain = s.chapter == 2 ? 1f : 0f;
            if (instant) GoTo(p, 0f, amount);
            else if (p != phase || (p == SkyPhase.Dawn && Mathf.Abs(DawnAmount - amount) > 0.01f)) GoTo(p, p == SkyPhase.Dawn ? 14f : 6f, amount);
            if (p == SkyPhase.Dawn) DawnAmount = amount;
        }

        float DawnAmount = -1f;

        // ================================================================== night sky
        void ConfigureNightSky()
        {
            if (sky == null) return;
            // T_NightSky_A: u = 0.5 + azimuth / 360 with the azimuth clockwise from layout north. The sky shader takes the Unity
            // heading atan2(d.x, d.z); the AX_ anchors tell where north is and whether the import kept the clockwise sense.
            Vector3 n = rig.BlenderDir(0, 1, 0), e = rig.BlenderDir(1, 0, 0);
            float hN = Mathf.Atan2(n.x, n.z) * Mathf.Rad2Deg, hE = Mathf.Atan2(e.x, e.z) * Mathf.Rad2Deg;
            float sense = Mathf.DeltaAngle(hN, hE) > 0f ? 1f : -1f;
            if (sky.HasProperty("_SkyMirror")) sky.SetFloat("_SkyMirror", sense);
            if (sky.HasProperty("_NightRotation")) sky.SetFloat("_NightRotation", Mathf.Repeat(-hN * sense, 360f));
        }

        // ================================================================== apply
        void Apply()
        {
            var s = cur;
            // clouds dim the sun in the afternoon only (and a little at dawn)
            float cloudDim = phase == SkyPhase.Afternoon || (phase == SkyPhase.Sunset && blend < 0.5f) ? cloud : 0f;
            float sunI = s.sunInt * Mathf.Lerp(1f, 0.32f, cloudDim) * outdoor;
            SunFactor = s.sunInt <= 0.01f ? 0f : sunI / Mathf.Max(0.01f, s.sunInt);
            Sun.transform.rotation = Quaternion.LookRotation(s.sunDir, Vector3.up);
            Sun.color = Color.Lerp(s.sunCol, new Color(1f, 0.84f, 0.6f), restored * 0.25f);
            Sun.intensity = sunI;
            Sun.enabled = sunI > 0.005f;
            Sun.shadowStrength = s.shadow * Mathf.Lerp(1f, 0.55f, cloudDim);
            float veil = rainNow * (1f - 0.85f * breakNow);                     // the cloud in front of the moon
            float moonI = s.moonInt * outdoor * (1f - 0.35f * veil);            // behind rain cloud
            Moon.transform.rotation = Quaternion.LookRotation(s.moonDir, Vector3.up);
            Moon.color = s.moonCol;
            Moon.intensity = moonI;
            Moon.enabled = moonI > 0.005f && quality > 0;
            if (quality > 0) Moon.shadows = quality == 2 ? LightShadows.Soft : LightShadows.Hard;
            // when only the moon is up it carries the shadows and RenderSettings.sun points at it for the sky glow
            RenderSettings.sun = s.sunInt >= s.moonInt ? Sun : Moon;
            float amb = Mathf.Lerp(0.1f, 1f, outdoor);
            Color under = new Color(0.035f, 0.04f, 0.045f);
            RenderSettings.ambientSkyColor = Color.Lerp(under, s.ambSky * Mathf.Lerp(1f, 0.85f, cloudDim), outdoor);
            RenderSettings.ambientEquatorColor = Color.Lerp(under, s.ambEq, outdoor);
            RenderSettings.ambientGroundColor = Color.Lerp(under * 0.6f, s.ambGnd, outdoor);
            RenderSettings.fogColor = Color.Lerp(new Color(0.02f, 0.025f, 0.03f), s.fog, Mathf.Lerp(0.15f, 1f, outdoor));
            float baseFog = quality == 0 ? 1.3f : 1f;
            RenderSettings.fogDensity = s.fogDensity * baseFog * Mathf.Lerp(1f, 1.12f, rainNow) * Mathf.Lerp(1.6f, 1f, outdoor);
            RenderSettings.reflectionIntensity = Mathf.Lerp(0.25f, 0.9f, outdoor) * Mathf.Lerp(1f, 0.35f, s.night);
            if (sky != null)
            {
                if (sky.HasProperty("_Night")) sky.SetFloat("_Night", s.night);
                if (sky.HasProperty("_Stars")) sky.SetFloat("_Stars", s.stars * (1f - 0.45f * veil));
                if (sky.HasProperty("_Overcast")) sky.SetFloat("_Overcast", Overcast);   // rain cloud deck (thinned where the cloud breaks)
                if (sky.HasProperty("_Exposure")) sky.SetFloat("_Exposure", s.exposure * Mathf.Lerp(1f, 0.9f, cloudDim));
                if (sky.HasProperty("_Tint")) sky.SetColor("_Tint", s.skyTint);
                if (sky.HasProperty("_Horizon")) sky.SetColor("_Horizon", s.horizon);
                if (sky.HasProperty("_SunColor")) sky.SetColor("_SunColor", s.sunCol * Mathf.Clamp01(s.sunInt * 1.2f));
                if (sky.HasProperty("_MoonDir")) sky.SetVector("_MoonDir", -s.moonDir);
                if (sky.HasProperty("_MoonColor")) sky.SetColor("_MoonColor", s.moonCol * Mathf.Clamp01(s.moonInt * 4f + s.night * 0.5f));
                if (sky.HasProperty("_SunDirSky")) sky.SetVector("_SunDirSky", -s.sunDir);
            }
            Shader.SetGlobalFloat(NightId, s.night);
            Shader.SetGlobalFloat(WetId, wet * 0.8f);
            Shader.SetGlobalFloat(RainId, rainNow * 0.6f);
            Shader.SetGlobalFloat(AgeId, 1f - restored * 0.25f);
            // bản 8: abandoned until the dawn ritual — faded, yellowed, grimy stone, wood and bronze, dusty greens;
            // once the site lives again most of that lifts
            ruinNow = Mathf.MoveTowards(ruinNow, restored > 0.5f ? 0.25f : 1f, Time.deltaTime * 0.15f);
            Shader.SetGlobalFloat(RuinId, ruinNow);
            ApplyParticles();
        }

        void ApplyParticles()
        {
            if (rain != null)
            {
                var em = rain.emission;
                float rate = quality == 0 ? 90f : quality == 1 ? 170f : 260f;    // a light, steady drizzle, not a shower
                em.rateOverTime = rate * rainNow * outdoor * (1f - 0.6f * breakNow);
                var col = rain.collision;
                col.quality = quality == 0 ? ParticleSystemCollisionQuality.Low : ParticleSystemCollisionQuality.Medium;
                var sub = rain.subEmitters;
                sub.enabled = quality > 0;
            }
            if (wisps != null)
            {
                var em = wisps.emission;
                em.rateOverTime = (quality == 0 ? 0.3f : 0.6f) * cur.mist * outdoor;
                var main = wisps.main;
                Color c = Color.Lerp(new Color(0.8f, 0.86f, 0.86f), cur.fog * 1.4f, 0.6f);
                c.a = 0.07f;
                main.startColor = c;
            }
            if (pollen != null)
            {
                var em = pollen.emission;
                em.rateOverTime = (quality == 0 ? 2f : 5f) * (1f - cur.night) * outdoor;
            }
            if (fireflies != null)
            {
                var em = fireflies.emission;
                em.rateOverTime = (quality == 0 ? 0.6f : 1.6f) * Mathf.Clamp01(cur.night * 1.4f - 0.3f) * outdoor * (1f + restored);
            }
            float nightFx = Mathf.Clamp01(cur.night * 1.5f - 0.4f);
            // spray over falling water is lit by the scene, not self-lit: at night it used to glow as white balls (round 5)
            float sprayLight = Mathf.Lerp(1f, 0.12f, cur.night) * Mathf.Lerp(0.35f, 1f, outdoor);
            foreach (var ps in waterMists)
            {
                if (ps == null) continue;
                var main = ps.main;
                main.startColor = new Color(0.9f * sprayLight, 0.97f * sprayLight, 1f * sprayLight, Mathf.Lerp(0.22f, 0.1f, cur.night));
            }
            foreach (var ps in fireflyPatches)
            {
                var em = ps.emission;
                em.rateOverTime = 2.4f * nightFx * (1f + restored);
            }
            foreach (var ps in fungus)
            {
                var main = ps.main;
                main.startColor = new Color(0.45f, 1f, 0.7f, 0.85f * nightFx);
            }
            ApplyWells();
            ApplyPhoneAr();
        }

        /// <summary>(bản 9b) A phone AR scene is drawn over the camera image of the player's real room: the game world's
        /// hour, fog and underground darkness must not tint it (the stele, opened in the dark stele room at night, came out
        /// almost black on the phone). Neutral room light scaled by ARCore's estimate; the world's sun and moon leave the AR
        /// layer to the scene's own key light. The desk view (PC) keeps the world's light.</summary>
        void ApplyPhoneAr()
        {
            var ar = ArHost.Current;
            bool phone = ar != null && ar.PhoneLive;
            int arBit = 1 << ArHost.Layer;
            if (phone)
            {
                float b = Mathf.Clamp(ar.LightEstimate * 1.7f, 0.4f, 1.1f);
                RenderSettings.ambientSkyColor = new Color(0.64f, 0.64f, 0.62f) * b;
                RenderSettings.ambientEquatorColor = new Color(0.54f, 0.53f, 0.5f) * b;
                RenderSettings.ambientGroundColor = new Color(0.36f, 0.34f, 0.31f) * b;
                RenderSettings.fog = false;
                if (Sun != null) Sun.cullingMask &= ~arBit;
                if (Moon != null) Moon.cullingMask &= ~arBit;
            }
            else
            {
                RenderSettings.fog = true;
                if (Sun != null) Sun.cullingMask |= arBit;
                if (Moon != null) Moon.cullingMask |= arBit;
            }
        }

        /// <summary>Sky light down the two light wells: what the open sky above the grille gives at this hour and weather.
        /// The shafts are too deep and narrow for the sun to shine straight down them, so it is always soft sky light.</summary>
        void ApplyWells()
        {
            if (wellBeams.Count == 0 && rig == null) return;
            float night = cur.night;
            float veil = Overcast;
            // day: open sky (dimmer under cloud); night: the moon's glow, gone behind rain cloud
            float day = (1f - night) * Mathf.Lerp(1f, 0.5f, veil);
            float moon = night * 0.2f * (1f - 0.85f * veil);
            float k = day + moon;
            Color sky = Color.Lerp(new Color(0.86f, 0.92f, 1f), new Color(0.55f, 0.66f, 0.95f), night);
            if (wellBlock == null) wellBlock = new MaterialPropertyBlock();
            foreach (var r in wellBeams)
            {
                if (r == null) continue;
                r.GetPropertyBlock(wellBlock);
                wellBlock.SetColor("_Color", sky);
                wellBlock.SetFloat("_Intensity", 0.2f * k);
                r.SetPropertyBlock(wellBlock);
                r.enabled = k > 0.02f;
            }
            foreach (var ps in wellMotes)
            {
                if (ps == null) continue;
                var main = ps.main;
                main.startColor = new Color(sky.r, sky.g, sky.b, 0.5f * Mathf.Clamp01(k * 1.4f));
            }
            if (rig == null) return;
            foreach (var n in WellLights)
            {
                var l = rig.GetLight(n);
                if (l == null) continue;
                l.color = sky;
                var f = l.GetComponent<LanternFlicker>();
                if (f != null) f.Scale = k;
            }
        }

        static readonly string[] WellLights = { "L_CisternGrate1", "L_CisternGrate2" };

        // ================================================================== weather build (drizzle, mist, pollen)
        void BuildWeather()
        {
            var rainMat = Resources.Load<Material>("FX/Rain");
            var splashMat = Resources.Load<Material>("FX/Splash");
            var mist = Resources.Load<Material>("FX/Mist");
            rain = MakeSystem("Drizzle", transform, rainMat, 900);
            {
                var main = rain.main;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.prewarm = false;
                main.startLifetime = 2.2f;
                main.startSpeed = new ParticleSystem.MinMaxCurve(6.0f, 7.5f);
                main.startSize = new ParticleSystem.MinMaxCurve(0.0045f, 0.007f);       // fine drops: a hair-thin streak
                main.startColor = new Color(0.82f, 0.88f, 0.92f, 0.26f);
                main.gravityModifier = 0.25f;
                var sh = rain.shape;
                sh.shapeType = ParticleSystemShapeType.Box;
                sh.scale = new Vector3(26f, 26f, 0.1f);
                sh.rotation = new Vector3(90f, 0f, 0f);
                var vel = rain.velocityOverLifetime;
                vel.enabled = true;
                vel.space = ParticleSystemSimulationSpace.World;
                vel.x = new ParticleSystem.MinMaxCurve(0.45f, 0.75f);
                vel.y = new ParticleSystem.MinMaxCurve(0f, 0f);
                vel.z = new ParticleSystem.MinMaxCurve(0.15f, 0.35f);
                var col = rain.collision;
                col.enabled = true;
                col.type = ParticleSystemCollisionType.World;
                col.mode = ParticleSystemCollisionMode.Collision3D;
                col.quality = ParticleSystemCollisionQuality.Medium;
                col.voxelSize = 0.5f;
                col.lifetimeLoss = 1f;
                col.bounce = 0f;
                col.dampen = 1f;
                col.radiusScale = 0.5f;
                col.enableDynamicColliders = false;
                col.collidesWith = 1;
                var r = rain.GetComponent<ParticleSystemRenderer>();
                r.renderMode = ParticleSystemRenderMode.Stretch;
                r.lengthScale = 1f;
                r.velocityScale = 0.022f;                                              // short: ~15 cm at drizzle speed
                r.sortingFudge = 2f;
                splash = MakeSystem("Splash", rain.transform, splashMat, 160);
                var sm = splash.main;
                sm.simulationSpace = ParticleSystemSimulationSpace.World;
                sm.prewarm = false;
                sm.loop = false;
                sm.startLifetime = 0.28f;
                sm.startSpeed = 0f;
                sm.startSize = new ParticleSystem.MinMaxCurve(0.05f, 0.11f);
                sm.startColor = new Color(0.86f, 0.9f, 0.92f, 0.35f);
                var se = splash.emission;
                se.rateOverTime = 0f;
                se.SetBursts(new[] { new ParticleSystem.Burst(0f, 1) });
                var ssh = splash.shape;
                ssh.enabled = false;
                var sz = splash.sizeOverLifetime;
                sz.enabled = true;
                sz.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.EaseInOut(0f, 0.35f, 1f, 1.25f));
                var sc = splash.colorOverLifetime;
                sc.enabled = true;
                sc.color = FadeOut(Color.white);
                var sr = splash.GetComponent<ParticleSystemRenderer>();
                sr.renderMode = ParticleSystemRenderMode.HorizontalBillboard;
                var sub = rain.subEmitters;
                sub.enabled = true;
                sub.AddSubEmitter(splash, ParticleSystemSubEmitterType.Collision, ParticleSystemSubEmitterProperties.InheritNothing, 0.35f);
                rain.Play();
            }
            wisps = MakeSystem("Mist Banks", transform, mist, 14);
            {
                var main = wisps.main;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.startLifetime = new ParticleSystem.MinMaxCurve(18f, 28f);
                main.startSpeed = new ParticleSystem.MinMaxCurve(0.1f, 0.3f);
                main.startSize = new ParticleSystem.MinMaxCurve(7f, 12f);
                main.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f);
                main.startColor = new Color(0.8f, 0.86f, 0.86f, 0.07f);
                var sh = wisps.shape;
                sh.shapeType = ParticleSystemShapeType.Donut;
                sh.radius = 20f;
                sh.donutRadius = 7f;
                sh.rotation = new Vector3(90f, 0f, 0f);
                var em = wisps.emission;
                em.rateOverTime = 0.6f;
                var noise = wisps.noise;
                noise.enabled = true;
                noise.strength = 0.25f;
                noise.frequency = 0.05f;
                noise.scrollSpeed = 0.02f;
                var col = wisps.colorOverLifetime;
                col.enabled = true;
                col.color = FadeInOut(Color.white);
                var rot = wisps.rotationOverLifetime;
                rot.enabled = true;
                rot.z = new ParticleSystem.MinMaxCurve(-0.05f, 0.05f);
                wisps.Play();
            }
        }

        /// <summary>Roofed interiors stay dry in the stone shader (world xz boxes from the Blender layout).</summary>
        void DryZones()
        {
            SetDryBox("_AsterDryA", -19.1f, -9.5f, -8.6f, 4.6f);       // hall of light
            SetDryBox("_AsterDryB", -6.0f, 6.0f, 12.5f, 25.8f);        // sanctuary
            SetDryBox("_AsterDryC", 9.4f, 16.9f, 9.2f, 20.0f);         // workshop
        }

        void SetDryBox(string name, float x0, float x1, float y0, float y1)
        {
            Vector3 a = rig.FromBlender(x0, y0, 0f), b = rig.FromBlender(x1, y1, 0f);
            Shader.SetGlobalVector(name, new Vector4(Mathf.Min(a.x, b.x), Mathf.Min(a.z, b.z), Mathf.Max(a.x, b.x), Mathf.Max(a.z, b.z)));
        }

        void BuildProbe()
        {
            var pool = rig.Node("W_Pool");
            var go = new GameObject("Courtyard Reflection");
            go.transform.SetParent(transform, false);
            go.transform.position = pool != null ? pool.position + Vector3.up * 1.6f : Vector3.up * 2f;
            probe = go.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.AllFacesAtOnce;
            probe.resolution = 128;
            probe.size = new Vector3(44f, 24f, 40f);
            probe.boxProjection = false;
            probe.importance = 1;
            probe.intensity = 1f;
            probe.hdr = false;
            probe.shadowDistance = 25f;
            probe.farClipPlane = 140f;
            probe.clearFlags = ReflectionProbeClearFlags.Skybox;
            // bản 8: the mirrors indoors (the three dawn mirrors in the sanctuary, the two in the mirror hall) reflected
            // only the sky probe — a flat grey disc. A box-projected probe per room gives them the room itself.
            RoomProbe("Sanctuary Reflection", -6.0f, 6.0f, 12.9f, 25.8f, 1.65f, 7.6f);
            RoomProbe("Mirror Hall Reflection", -19.1f, -9.8f, -8.6f, 4.6f, 0.75f, 5.0f);
        }

        /// <summary>A box-projected realtime probe filling a room (Blender coordinates of its inner faces).</summary>
        void RoomProbe(string name, float x0, float x1, float y0, float y1, float z0, float z1)
        {
            Vector3 a = rig.FromBlender(x0, y0, z0), b = rig.FromBlender(x1, y1, z1);
            Vector3 lo = Vector3.Min(a, b), hi = Vector3.Max(a, b);
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            // eye height, so a mirror at chest height reflects the room much as a person standing there would see it
            Vector3 c = (lo + hi) * 0.5f;
            go.transform.position = new Vector3(c.x, Mathf.Min(hi.y - 0.3f, lo.y + 1.6f), c.z);
            var p = go.AddComponent<ReflectionProbe>();
            p.mode = ReflectionProbeMode.Realtime;
            p.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            p.timeSlicingMode = ReflectionProbeTimeSlicingMode.AllFacesAtOnce;
            p.resolution = 256;
            p.size = hi - lo + new Vector3(0.2f, 0.2f, 0.2f);
            p.center = (lo + hi) * 0.5f - go.transform.position;
            p.boxProjection = true;
            p.blendDistance = 0.4f;
            p.importance = 2;
            p.intensity = 1f;
            p.hdr = false;
            p.shadowDistance = 20f;
            p.nearClipPlane = 0.1f;
            p.farClipPlane = 40f;
            p.clearFlags = ReflectionProbeClearFlags.Skybox;
            roomProbes.Add(p);
        }

        /// <summary>Re-renders the courtyard reflection once (start, after a time-of-day change, after the pool fills).</summary>
        public void RefreshReflections()
        {
            if (probe != null && quality > 0) probe.RenderProbe();
            if (quality > 0) foreach (var p in roomProbes) if (p != null) p.RenderProbe();
        }

        void BuildFx()
        {
            var dust = Resources.Load<Material>("FX/Dust");
            var mist = Resources.Load<Material>("FX/Mist");
            foreach (var kv in rig.All())
            {
                if (!kv.Key.StartsWith("FX_Beam")) continue;
                var r = kv.Value.GetComponent<Renderer>();
                if (r == null) continue;
                var b = r.bounds;
                var ps = MakeSystem("Motes_" + kv.Key, kv.Value, dust, 24);
                if (kv.Key.StartsWith("FX_BeamGrate")) { wellBeams.Add(r); wellMotes.Add(ps); }
                var main = ps.main;
                main.startLifetime = new ParticleSystem.MinMaxCurve(6f, 10f);
                main.startSpeed = 0.02f;
                main.startSize = new ParticleSystem.MinMaxCurve(0.025f, 0.06f);
                main.startColor = new Color(1f, 0.92f, 0.72f, 0.55f);
                var sh = ps.shape;
                sh.shapeType = ParticleSystemShapeType.Box;
                sh.position = kv.Value.InverseTransformPoint(b.center);
                sh.scale = new Vector3(Mathf.Max(0.6f, b.size.x * 0.5f), Mathf.Max(0.6f, b.size.y * 0.8f), Mathf.Max(0.6f, b.size.z * 0.5f));
                var em = ps.emission;
                em.rateOverTime = 3f;
                var noise = ps.noise;
                noise.enabled = true;
                noise.strength = 0.05f;
                noise.frequency = 0.25f;
                var col = ps.colorOverLifetime;
                col.enabled = true;
                col.color = FadeInOut(new Color(1f, 0.92f, 0.72f));
                ps.Play();
            }
            pollen = MakeSystem("Pollen", transform, dust, 60);
            {
                var main = pollen.main;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.startLifetime = new ParticleSystem.MinMaxCurve(8f, 14f);
                main.startSpeed = 0.05f;
                main.startSize = new ParticleSystem.MinMaxCurve(0.02f, 0.045f);
                main.startColor = new Color(1f, 0.95f, 0.8f, 0.6f);
                main.gravityModifier = -0.002f;
                var sh = pollen.shape;
                sh.shapeType = ParticleSystemShapeType.Box;
                sh.scale = new Vector3(18f, 6f, 18f);
                var em = pollen.emission;
                em.rateOverTime = 5f;
                var noise = pollen.noise;
                noise.enabled = true;
                noise.strength = 0.18f;
                noise.frequency = 0.15f;
                noise.scrollSpeed = 0.05f;
                var col = pollen.colorOverLifetime;
                col.enabled = true;
                col.color = FadeInOut(new Color(1f, 0.95f, 0.8f));
                pollen.Play();
            }
            foreach (string n in new[] { "W_Fall", "W_Chute", "W_Spout", "W_Cascade" })      // (round 5) no spray cloud on the thin bucket stream
            {
                var t = rig.Node(n);
                var r = t != null ? t.GetComponent<Renderer>() : null;
                if (r == null) continue;
                var b = r.bounds;
                var ps = MakeSystem("Mist_" + n, t, mist, 40);
                var main = ps.main;
                main.startLifetime = new ParticleSystem.MinMaxCurve(1.5f, 3f);
                main.startSpeed = new ParticleSystem.MinMaxCurve(0.2f, 0.6f);
                main.startSize = new ParticleSystem.MinMaxCurve(n == "W_Fall" ? 0.8f : 0.35f, n == "W_Fall" ? 1.8f : 0.8f);
                main.startColor = new Color(0.9f, 0.97f, 1f, 0.22f);
                main.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f);
                var sh = ps.shape;
                sh.shapeType = ParticleSystemShapeType.Hemisphere;
                sh.radius = Mathf.Max(0.3f, Mathf.Min(b.extents.x, b.extents.z));
                // the fall arcs out from its spout: its spray rises where it lands, not under the middle of the arc
                Vector3 foot = new Vector3(b.center.x, b.min.y + 0.1f, b.center.z);
                if (n == "W_Fall") foot = rig.Pos("P_FallLanding", foot) + Vector3.up * 0.1f;
                sh.position = t.InverseTransformPoint(foot);
                if (n == "W_Fall") sh.radius = 0.9f;
                sh.rotation = new Vector3(-90f, 0, 0);
                var em = ps.emission;
                em.rateOverTime = n == "W_Fall" ? 14f : 5f;
                var col = ps.colorOverLifetime;
                col.enabled = true;
                col.color = FadeInOut(new Color(0.9f, 0.97f, 1f));
                var size = ps.sizeOverLifetime;
                size.enabled = true;
                size.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0, 0.6f, 1, 1.4f));
                if (n != "W_Fall") ps.Stop(); else ps.Play();
                waterMists.Add(ps);
            }
        }

        /// <summary>Fireflies (around the explorer and in patches along the forest trail), glowing fungus at the forest
        /// junction stubs and the mist wall that hides the stair tree until the trail is solved.</summary>
        void BuildNightFx()
        {
            var glow = Resources.Load<Material>("FX/Firefly");
            if (glow == null) glow = Resources.Load<Material>("FX/Dust");
            var mist = Resources.Load<Material>("FX/Mist");
            fireflies = MakeSystem("Fireflies", transform, glow, 40);
            {
                var main = fireflies.main;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.startLifetime = new ParticleSystem.MinMaxCurve(5f, 9f);
                main.startSpeed = 0.1f;
                main.startSize = new ParticleSystem.MinMaxCurve(0.035f, 0.06f);
                main.startColor = new Color(0.85f, 1f, 0.45f, 1f);
                var sh = fireflies.shape;
                sh.shapeType = ParticleSystemShapeType.Box;
                sh.scale = new Vector3(16f, 3f, 16f);
                var em = fireflies.emission;
                em.rateOverTime = 0f;
                var noise = fireflies.noise;
                noise.enabled = true;
                noise.strength = 0.5f;
                noise.frequency = 0.35f;
                noise.scrollSpeed = 0.2f;
                var col = fireflies.colorOverLifetime;
                col.enabled = true;
                col.color = Blink(new Color(0.85f, 1f, 0.45f));
                fireflies.Play();
            }
            foreach (var kv in rig.All())
            {
                if (kv.Key.StartsWith("FX_Fireflies", System.StringComparison.Ordinal))
                {
                    var ps = MakeSystem("Patch_" + kv.Key, kv.Value, glow, 24);
                    var main = ps.main;
                    main.simulationSpace = ParticleSystemSimulationSpace.World;
                    main.startLifetime = new ParticleSystem.MinMaxCurve(5f, 8f);
                    main.startSpeed = 0.06f;
                    main.startSize = new ParticleSystem.MinMaxCurve(0.035f, 0.055f);
                    main.startColor = new Color(0.85f, 1f, 0.45f, 1f);
                    var sh = ps.shape;
                    sh.shapeType = ParticleSystemShapeType.Sphere;
                    sh.radius = 2.2f;
                    var em = ps.emission;
                    em.rateOverTime = 0f;
                    var noise = ps.noise;
                    noise.enabled = true;
                    noise.strength = 0.4f;
                    noise.frequency = 0.4f;
                    var col = ps.colorOverLifetime;
                    col.enabled = true;
                    col.color = Blink(new Color(0.85f, 1f, 0.45f));
                    ps.Play();
                    fireflyPatches.Add(ps);
                }
                else if (kv.Key.StartsWith("FX_Fungus", System.StringComparison.Ordinal))
                {
                    var ps = MakeSystem("Fungus_" + kv.Key, kv.Value, glow, 14);
                    var main = ps.main;
                    main.simulationSpace = ParticleSystemSimulationSpace.Local;
                    main.loop = true;
                    main.startLifetime = 1000f;
                    main.startSpeed = 0f;
                    main.startSize = new ParticleSystem.MinMaxCurve(0.06f, 0.14f);
                    main.startColor = new Color(0.45f, 1f, 0.7f, 0f);
                    main.maxParticles = 14;
                    var sh = ps.shape;
                    sh.shapeType = ParticleSystemShapeType.Circle;
                    sh.radius = 0.6f;
                    sh.rotation = new Vector3(-90f, 0f, 0f);
                    var em = ps.emission;
                    em.rateOverTime = 0f;
                    em.SetBursts(new[] { new ParticleSystem.Burst(0f, 14) });
                    ps.Play();
                    fungus.Add(ps);
                }
                else if (kv.Key == "FX_ForestMist")
                {
                    // a veil of many faint, slowly turning and swelling wisps (instead of a few big hard cards); they fade
                    // as the camera walks into them, so the mist never cuts across the view with a straight edge
                    Material soft = mist;
                    if (mist != null)
                    {
                        soft = new Material(mist) { name = "Forest Mist (soft)" };
                        soft.SetFloat("_NearFade", 0.6f);
                        soft.SetFloat("_NearFadeRange", 2.4f);
                    }
                    forestMist = MakeSystem("Forest Mist Wall", kv.Value, soft, 90);
                    var main = forestMist.main;
                    main.simulationSpace = ParticleSystemSimulationSpace.World;
                    main.startLifetime = new ParticleSystem.MinMaxCurve(10f, 16f);
                    main.startSpeed = new ParticleSystem.MinMaxCurve(0.03f, 0.1f);
                    main.startSize = new ParticleSystem.MinMaxCurve(1.8f, 3.4f);
                    main.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f);
                    main.startColor = new Color(0.8f, 0.86f, 0.88f, 0.17f);
                    var sh = forestMist.shape;
                    sh.shapeType = ParticleSystemShapeType.Box;
                    sh.scale = new Vector3(3.4f, 1.4f, 7.5f);
                    var em = forestMist.emission;
                    em.rateOverTime = 8f;
                    var rot = forestMist.rotationOverLifetime;
                    rot.enabled = true;
                    rot.z = new ParticleSystem.MinMaxCurve(-0.12f, 0.12f);
                    var size = forestMist.sizeOverLifetime;
                    size.enabled = true;
                    size.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.EaseInOut(0f, 0.75f, 1f, 1.25f));
                    var noise = forestMist.noise;
                    noise.enabled = true;
                    noise.strength = 0.35f;
                    noise.frequency = 0.12f;
                    noise.scrollSpeed = 0.06f;
                    noise.damping = true;
                    noise.quality = ParticleSystemNoiseQuality.Medium;
                    var col = forestMist.colorOverLifetime;
                    col.enabled = true;
                    col.color = FadeInOut(Color.white);
                    forestMist.Play();
                }
            }
        }

        /// <summary>The mist wall in front of the stair tree thins out once the trail is solved.</summary>
        public void SetForestMist(bool on, bool instant)
        {
            forestMistOn = on;
            if (instant) forestMistK = on ? 1f : 0f;
        }

        public void SetMist(string waterName, bool on)
        {
            var t = rig.Node(waterName);
            if (t == null) return;
            var m = t.Find("Mist_" + waterName);
            if (m == null) return;
            var ps = m.GetComponent<ParticleSystem>();
            if (on && !ps.isPlaying) ps.Play();
            else if (!on && ps.isPlaying) ps.Stop();
        }

        static Gradient FadeInOut(Color c)
        {
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(c, 0f), new GradientColorKey(c, 1f) },
                new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.25f), new GradientAlphaKey(1f, 0.7f), new GradientAlphaKey(0f, 1f) });
            return g;
        }

        static Gradient FadeOut(Color c)
        {
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(c, 0f), new GradientColorKey(c, 1f) }, new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(0f, 1f) });
            return g;
        }

        static Gradient Blink(Color c)
        {
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(c, 0f), new GradientColorKey(c, 1f) },
                new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.12f), new GradientAlphaKey(0.15f, 0.3f), new GradientAlphaKey(1f, 0.45f),
                        new GradientAlphaKey(0.1f, 0.62f), new GradientAlphaKey(0.9f, 0.8f), new GradientAlphaKey(0f, 1f) });
            return g;
        }

        static ParticleSystem MakeSystem(string name, Transform parent, Material mat, int max)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.maxParticles = max;
            main.playOnAwake = false;
            main.loop = true;
            main.prewarm = true;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
            r.sortingFudge = 5f;
            return ps;
        }

        public void SetFollow(Transform t) { follow = t; }

        /// <summary>0 low, 1 medium, 2 high. Only runtime values are changed; ProjectSettings stay untouched.</summary>
        public void ApplyQuality(int q, Camera cam)
        {
            quality = Mathf.Clamp(q, 0, 2);
            bool mobile = Application.isMobilePlatform;
            // Budget per level. The scene is lit by the sun / moon plus a few lanterns: every extra per-pixel light
            // re-draws every object it touches, so the count stays small; the rest are lit per vertex (barely visible).
            QualitySettings.shadowDistance = quality == 0 ? 0f : quality == 1 ? 26f : 40f;
            QualitySettings.shadowCascades = quality == 2 && !mobile ? 2 : 1;
            QualitySettings.shadows = quality == 0 ? ShadowQuality.Disable : ShadowQuality.All;
            QualitySettings.shadowResolution = quality == 2 && !mobile ? ShadowResolution.High : ShadowResolution.Medium;
            QualitySettings.lodBias = quality == 0 ? 0.55f : quality == 1 ? 0.85f : 1.2f;
            QualitySettings.pixelLightCount = quality == 0 ? 1 : quality == 1 ? 2 : 4;
            QualitySettings.antiAliasing = quality == 0 ? 0 : quality == 1 ? 2 : (mobile ? 2 : 4);
            QualitySettings.anisotropicFiltering = quality == 0 ? AnisotropicFiltering.Disable : AnisotropicFiltering.Enable;
            QualitySettings.softParticles = false;
            QualitySettings.realtimeReflectionProbes = quality > 0;
            // PC: frames follow the monitor's refresh (vsync). A bare 60 fps cap without vsync spaced frames unevenly, so
            // turning the camera felt slightly uneven even at a steady 60 fps. Phones ignore vsync: they keep the 60 cap.
            QualitySettings.vSyncCount = mobile ? 0 : 1;
            Application.targetFrameRate = mobile ? 60 : -1;
            if (Sun != null) Sun.shadows = quality == 0 ? LightShadows.None : quality == 1 ? LightShadows.Hard : LightShadows.Soft;
            if (cam != null) cam.farClipPlane = quality == 0 ? 150f : 230f;
            if (mobile) ApplyRenderScale();
            Apply();
        }

        public int Quality { get { return quality; } }

        /// <summary>Phones: render at most ~1080 lines (1280 on High). A 1440p+ phone screen rendered at native
        /// resolution costs twice the pixels for no visible gain at that pixel density; the UI keeps full sharpness
        /// because the canvas scales with the screen.</summary>
        void ApplyRenderScale()
        {
            int nativeW = Display.main != null ? Display.main.systemWidth : Screen.currentResolution.width;
            int nativeH = Display.main != null ? Display.main.systemHeight : Screen.currentResolution.height;
            if (nativeW <= 0 || nativeH <= 0) return;
            int shortSide = Mathf.Min(nativeW, nativeH);
            int maxShort = quality == 0 ? 720 : quality == 1 ? 1080 : 1280;
            float k = Mathf.Min(1f, maxShort / (float)shortSide);
            int w = Mathf.RoundToInt(nativeW * k), h = Mathf.RoundToInt(nativeH * k);
            if (Screen.width != w || Screen.height != h) Screen.SetResolution(w, h, FullScreenMode.FullScreenWindow);
        }

        /// <summary>Play-time clock for the cloud rhythm (the director passes the save's seconds so it survives loads).</summary>
        public void SetClock(float seconds) { cloudClock = seconds; }

        // stair tunnels (Blender x0, x1, y0, y1 and the floor level they go down from)
        static readonly float[][] StairTunnels =
        {
            new[] { -1.3f, 1.3f, -6.6f, 0.7f, -0.3f },      // pool hatch → entry hall
            new[] { -9.4f, -1.2f, 8.5f, 10.3f, 0.45f },     // the shortcut: court lid → survey camp
            new[] { 3.1f, 5.95f, 21.0f, 27.45f, 1.65f },    // altar stair: sanctuary → stele room
        };

        static float StairDepth(Vector3 bp)
        {
            float k = 0f;
            foreach (var t in StairTunnels)
                if (bp.x > t[0] && bp.x < t[1] && bp.y > t[2] && bp.y < t[3]) k = Mathf.Max(k, Mathf.Clamp01((t[4] - 0.4f - bp.z) / 1.6f));
            return k;
        }

        void LateUpdate()
        {
            float dt = Time.deltaTime;
            Vector3 p = follow != null ? follow.position : Vector3.zero;
            if (follow != null)
            {
                if (pollen != null) pollen.transform.position = p;
                if (rain != null) rain.transform.position = p + Vector3.up * 9f;
                if (wisps != null) wisps.transform.position = new Vector3(p.x, p.y + 1.5f, p.z);
                if (fireflies != null) fireflies.transform.position = p + Vector3.up * 0.6f;
                // underground (the cistern level, the stele room, the dig) and inside the covered alcove behind the fall
                Vector3 bp = rig.BlenderPoint(p);
                bool under = bp.z < -1.6f || rig.InZone("ZONE_Cistern", p) || rig.InZone("ZONE_SteleRoom", p);
                // bản 8: the stair tunnels into the cistern darken with depth below the floor they leave (they stayed in full
                // daylight down to 1.6 m below the court, so their walls glowed with no lamp anywhere)
                float tunnel = under ? 1f : StairDepth(bp);
                outdoorTarget = 1f - tunnel;
            }
            outdoor = Mathf.MoveTowards(outdoor, outdoorTarget, dt / 1.4f);
            // cloud rhythm: clear for a while, then a cloud drifts over the sun (edges eased over ~1.5 s)
            float period = 40f;
            float cloudLen = 8f / Mathf.Max(0.3f, cloudFactor);
            float clear = period - cloudLen;
            float ph = Mathf.Repeat(cloudClock, period);
            // chapter I is sunny now: no cloud ever covers the sun (the rhythm is kept for a possible weather option)
            float target = 0f;
            SecondsToCloud = 999f;
            cloud = Mathf.MoveTowards(cloud, target, dt / 1.5f);
            // sky transition
            if (blend < 1f)
            {
                blend = Mathf.Min(1f, blend + dt / blendSeconds);
                float e = blend * blend * (3f - 2f * blend);
                cur = Lerp(from, to, e);
                if (blend >= 1f) RefreshReflections();
            }
            // rain eases toward the sky's amount; surfaces dry more slowly than the rain stops
            float rainWant = Mathf.Max(cur.rain, chapterRain * cur.night);
            rainNow = Mathf.MoveTowards(rainNow, rainWant, dt / 12f);
            breakNow = Mathf.MoveTowards(breakNow, Mathf.Clamp01(CloudBreak), dt / (CloudBreak > breakNow ? 2.5f : 6f));
            wet = Mathf.MoveTowards(wet, Mathf.Max(rainNow, rainWant > 0f ? 0.7f : 0f), dt / (rainNow < wet ? 60f : 8f));
            forestMistK = Mathf.MoveTowards(forestMistK, forestMistOn ? 1f : 0f, dt / 6f);
            if (forestMist != null)
            {
                var em = forestMist.emission;
                em.rateOverTime = 5f * forestMistK;
                // (round 5) a low, thin, moonlit veil: it was a bright white cloud at night (self-lit sprites) that filled
                // the whole trail; now tinted by the night and much fainter
                var main = forestMist.main;
                float lit = Mathf.Lerp(1f, 0.32f, cur.night);
                main.startColor = new Color(0.72f * lit, 0.8f * lit, 0.86f * lit, Mathf.Lerp(0.12f, 0.07f, cur.night));
            }
            Apply();
        }
    }
}
