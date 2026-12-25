// Ruins of Aster — music per chapter, layered ambience by zone and time of day, positional loops tied to world state,
// one-shots and footsteps. Exactly one AudioListener exists for the whole game; it follows whichever camera is rendering.
using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    public enum MusicState { None, Menu, Explore, Dusk, Night, Dawn, Restored, Ending }

    public class AudioDirector : MonoBehaviour
    {
        public float Master = 1f, Music = 0.6f, Effects = 0.8f, Ambience = 0.8f;
        public Transform Follow;
        public AudioListener Listener { get; private set; }

        readonly Dictionary<string, AudioClip> clips = new Dictionary<string, AudioClip>();
        AudioSource musicA, musicB, stingerSrc;
        MusicState music = MusicState.None;
        float musicFade = 1f, duck = 1f, duckUntil;
        readonly List<AudioSource> oneShots = new List<AudioSource>();
        int nextShot;

        class Bed { public AudioSource src; public float target; }
        readonly Dictionary<string, Bed> beds = new Dictionary<string, Bed>();
        class Loop { public AudioSource src; public float target, baseVol, current; }
        readonly Dictionary<string, Loop> loops = new Dictionary<string, Loop>();
        WorldRig rig;
        public bool Restored, Night, Dawn;
        public float Rain = 1f;
        AudioLowPassFilter rainMuffle;
        float lastInterior;
        int lastStep = -1;

        static readonly string[] Surfaces = { "stone", "dirt", "grass", "wood", "wet" };

        /// <summary>New sounds fall back to a related older clip if a build is missing them (never silent, never an error loop).</summary>
        static readonly Dictionary<string, string> Fallback = new Dictionary<string, string>
        {
            { "stone_click", "pins_lock" }, { "hinge_creak", "door_heavy_open" }, { "cloth_rustle", "page_turn" }, { "weir_board", "stone_slide" },
            { "chain_pull", "lever_pull" }, { "door_lift", "stone_slide" }, { "water_drain", "sluice_rush" }, { "banjo_slide", "turntable_rotate" },
            { "gear_jam", "gear_wrong" }, { "brake_clunk", "stone_thud" }, { "drawer_open", "stone_slide" }, { "lumen_charge", "light_receive" },
            { "lumen_chain", "light_receive" }, { "eye_light", "light_receive" }, { "door_iron", "door_heavy_open" }, { "dig_brush", "page_turn" },
            { "water_surge", "sluice_rush" }, { "ritual_segment", "light_receive" }, { "sun_drum", "stone_rotate" }, { "stinger_ritual", "stinger_discovery" },
            { "clock_tick", "pins_lock" }, { "shrine_solved", "success_soft" }, { "chest_open", "door_heavy_open" }, { "sparkle", "success_soft" },
            { "flame_ignite", "flashlight_click" }, { "forest_chime", "success_soft" }, { "forest_wrong", "fail_soft" }, { "torch_lens", "flashlight_click" },
            { "torch_off", "flashlight_click" }, { "torch_dead", "fail_soft" }, { "uv_reveal", "success_soft" }, { "recorder_click", "flashlight_click" },
            { "rubbing", "page_turn" }, { "pickup_cloth", "pickup" }, { "star_chime", "success_soft" }, { "group_confirm", "success_soft" },
            { "stinger_secret", "stinger_discovery" }, { "stinger_mystery", "stinger_discovery" }, { "stinger_dusk", "stinger_discovery" },
            { "drum_turn", "stone_rotate" }, { "mus_night", "mus_explore" }, { "mus_dawn", "mus_restored" }, { "mus_dusk", "mus_explore" },
            { "amb_night_insects", "amb_insects_warm" }, { "amb_night_forest", "amb_forest_day" }, { "amb_cave", "amb_temple_interior" },
            { "amb_wind_high", "amb_forest_day" }, { "amb_dawn_birds", "amb_forest_birds" }, { "loop_surge", "loop_waterfall" },
            { "loop_drip", "loop_stream" }, { "loop_crank", "loop_mechanism" }, { "loop_bridge", "loop_wheel_creak" }, { "loop_wind", "amb_forest_day" },
            { "loop_bucket", "loop_splash" }, { "loop_hum", "loop_mechanism" },
        };

        public void Init(WorldRig worldRig)
        {
            rig = worldRig;
            foreach (var l in FindObjectsByType<AudioListener>(FindObjectsInactive.Include, FindObjectsSortMode.None))
                if (l.gameObject != gameObject) Destroy(l);
            Listener = GetComponent<AudioListener>();
            if (Listener == null) Listener = gameObject.AddComponent<AudioListener>();

            musicA = Make2D("MusicA", true);
            musicB = Make2D("MusicB", true);
            stingerSrc = Make2D("Stinger", false);
            for (int i = 0; i < 18; i++)
            {
                var s = new GameObject("Shot" + i).AddComponent<AudioSource>();
                s.transform.SetParent(transform, false);
                s.playOnAwake = false;
                s.rolloffMode = AudioRolloffMode.Linear;
                s.minDistance = 2.5f;
                s.maxDistance = 32f;
                s.dopplerLevel = 0f;
                oneShots.Add(s);
            }
            foreach (var b in new[] { "amb_forest_day", "amb_forest_birds", "amb_insects_warm", "amb_camp", "amb_temple_interior", "amb_rain_light",
                                      "amb_night_insects", "amb_night_forest", "amb_cave", "amb_wind_high", "amb_dawn_birds" })
            {
                var src = Make2D("Bed_" + b, true);
                src.clip = Clip(b);
                src.volume = 0f;
                if (src.clip != null) { src.time = Random.Range(0f, src.clip.length * 0.9f); src.Play(); }
                beds[b] = new Bed { src = src };
            }
            rainMuffle = beds["amb_rain_light"].src.gameObject.AddComponent<AudioLowPassFilter>();
            rainMuffle.cutoffFrequency = 22000f;
            if (rig != null)
            {
                AddLoop("waterfall", "S_Waterfall", "loop_waterfall", 0.9f, 4f, 42f, true);
                AddLoop("reservoir", "S_Reservoir", "loop_stream", 0.35f, 2f, 16f, true);
                AddLoop("sluice", "S_Sluice", "loop_stream", 0.6f, 2f, 18f, false);
                AddLoop("terrace", "S_StreamTerrace", "loop_stream", 0.7f, 2f, 20f, false);
                AddLoop("wheelSplash", "S_Wheel", "loop_splash", 0.85f, 2.5f, 26f, false);
                AddLoop("wheelCreak", "S_Wheel", "loop_wheel_creak", 0.8f, 2f, 22f, false);
                AddLoop("tail", "S_StreamTail", "loop_stream", 0.6f, 2f, 18f, false);
                AddLoop("regulator", "S_Regulator", "loop_splash", 0.45f, 2f, 16f, false);
                AddLoop("mechanism", "S_Mechanism", "loop_mechanism", 0.75f, 2f, 20f, false);
                AddLoop("rill", "S_StreamRill", "loop_stream", 0.6f, 2f, 18f, false);
                AddLoop("fountain", "S_Fountain", "loop_fountain", 0.8f, 3f, 26f, false);
                AddLoop("bucket", "P_BucketSpout", "loop_bucket", 0.6f, 1.5f, 14f, false);
                AddLoop("surge", "S_Surge", "loop_surge", 1f, 4f, 45f, false);
                AddLoop("drip", "S_CisternDrip", "loop_drip", 0.6f, 2f, 20f, true);
                AddLoop("camp2", "S_Camp2", "loop_hum", 0.25f, 2f, 10f, false);
                AddLoop("obswind", "S_ObsWind", "loop_wind", 0.7f, 3f, 30f, true);
                AddLoop("bridge", "S_BridgeCreak", "loop_bridge", 0.45f, 2f, 16f, false);
                AddReverb("ZONE_Hall", AudioReverbPreset.StoneCorridor);
                AddReverb("ZONE_Sanctuary", AudioReverbPreset.Hallway);
                AddReverb("ZONE_Workshop", AudioReverbPreset.Room);
                AddReverb("ZONE_Cistern", AudioReverbPreset.Cave);
                AddReverb("ZONE_SteleRoom", AudioReverbPreset.Stoneroom);
                AddReverb("ZONE_Alcove", AudioReverbPreset.StoneCorridor);
            }
            var crank = Make2D("Loop2D_crank", true);
            crank.clip = Clip("loop_crank");
            loops["crank"] = new Loop { src = crank, baseVol = 0.55f };
            if (crank.clip != null) crank.Play();
        }

        AudioSource Make2D(string name, bool loop)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            var s = go.AddComponent<AudioSource>();
            s.playOnAwake = false;
            s.loop = loop;
            s.spatialBlend = 0f;
            s.ignoreListenerPause = name.StartsWith("Music");
            return s;
        }

        void AddLoop(string key, string anchor, string clip, float vol, float min, float max, bool on)
        {
            var t = rig.Node(anchor);
            if (t == null) return;
            var go = new GameObject("Loop_" + key);
            go.transform.SetParent(t, false);
            var s = go.AddComponent<AudioSource>();
            s.clip = Clip(clip);
            s.loop = true;
            s.playOnAwake = false;
            s.spatialBlend = 1f;
            s.rolloffMode = AudioRolloffMode.Linear;
            s.minDistance = min;
            s.maxDistance = max;
            s.dopplerLevel = 0f;
            s.spread = 60f;
            s.volume = 0f;
            s.priority = 100;
            if (s.clip != null) { s.time = Random.Range(0f, s.clip.length * 0.9f); s.Play(); }
            loops[key] = new Loop { src = s, baseVol = vol, target = on ? 1f : 0f, current = on ? 1f : 0f };
        }

        void AddReverb(string zone, AudioReverbPreset preset)
        {
            Bounds b;
            if (rig == null || !rig.Zones.TryGetValue(zone, out b)) return;
            var go = new GameObject("Reverb_" + zone);
            go.transform.SetParent(transform, false);
            go.transform.position = b.center;
            var z = go.AddComponent<AudioReverbZone>();
            z.reverbPreset = preset;
            float r = Mathf.Min(b.extents.x, b.extents.z);
            z.minDistance = r * 0.7f;
            z.maxDistance = r * 1.25f;
        }

        public void SetLoop(string key, bool on) { SetLoopLevel(key, on ? 1f : 0f); }

        public void SetLoopLevel(string key, float level)
        {
            Loop l;
            if (loops.TryGetValue(key, out l)) l.target = Mathf.Clamp01(level);
        }

        public void SetLoop2D(string key, bool on) { SetLoopLevel(key, on ? 1f : 0f); }

        public AudioClip Clip(string name)
        {
            AudioClip c;
            if (clips.TryGetValue(name, out c)) return c;
            c = Resources.Load<AudioClip>("Audio/" + name);
            string fb;
            if (c == null && Fallback.TryGetValue(name, out fb)) c = Resources.Load<AudioClip>("Audio/" + fb);
            if (c == null && name.StartsWith("bell_")) c = Resources.Load<AudioClip>("Audio/" + (name.StartsWith("bell_stone") ? "bell_stone" : "bell_bronze"));
            if (c == null) Debug.LogWarning("ASTER audio: missing clip Resources/Audio/" + name);
            clips[name] = c;
            return c;
        }

        public void SetMusic(MusicState state)
        {
            if (state == music) return;
            music = state;
            string clip = null;
            switch (state)
            {
                case MusicState.Menu: clip = "mus_menu"; break;
                case MusicState.Explore: clip = "mus_explore"; break;
                case MusicState.Dusk: clip = "mus_dusk"; break;
                case MusicState.Night: clip = "mus_night"; break;
                case MusicState.Dawn: clip = "mus_dawn"; break;
                case MusicState.Restored: clip = "mus_restored"; break;
                case MusicState.Ending: clip = "mus_ending"; break;
            }
            var tmp = musicA; musicA = musicB; musicB = tmp;
            musicA.clip = clip != null ? Clip(clip) : null;
            musicA.loop = state != MusicState.Ending && state != MusicState.Dusk;
            musicA.volume = 0f;
            if (musicA.clip != null) musicA.Play();
            musicFade = 0f;
        }

        public MusicState CurrentMusic { get { return music; } }

        public void Stinger(string name, float vol = 0.8f)
        {
            var c = Clip(name);
            if (c == null) return;
            stingerSrc.PlayOneShot(c, vol * Music * Master);
            duckUntil = Time.unscaledTime + c.length * 0.8f;
        }

        public void Play(string name, float vol = 1f, float pitch = 1f)
        {
            var c = Clip(name);
            if (c == null) return;
            var s = NextShot();
            s.transform.SetParent(transform, false);
            s.transform.localPosition = Vector3.zero;
            s.spatialBlend = 0f;
            s.pitch = pitch;
            s.clip = c;
            s.volume = vol * Effects;
            s.Play();
        }

        public void PlayAt(string name, Vector3 pos, float vol = 1f, float pitch = 1f, float maxDist = 32f)
        {
            var c = Clip(name);
            if (c == null) return;
            var s = NextShot();
            s.transform.SetParent(null, false);
            s.transform.position = pos;
            s.spatialBlend = 1f;
            s.maxDistance = maxDist;
            s.pitch = pitch;
            s.clip = c;
            s.volume = vol * Effects;
            s.Play();
        }

        AudioSource NextShot()
        {
            for (int i = 0; i < oneShots.Count; i++)
            {
                var s = oneShots[(nextShot + i) % oneShots.Count];
                if (!s.isPlaying) { nextShot = (nextShot + i + 1) % oneShots.Count; return s; }
            }
            var x = oneShots[nextShot];
            nextShot = (nextShot + 1) % oneShots.Count;
            return x;
        }

        public void Footstep(int surface)
        {
            surface = Mathf.Clamp(surface, 0, Surfaces.Length - 1);
            if (Rain > 0.4f && lastInterior < 0.5f && (surface == 0 || surface == 1) && Random.value < 0.4f * Rain) surface = 4;
            int k;
            do { k = Random.Range(1, 5); } while (k == lastStep);
            lastStep = k;
            Play("step_" + Surfaces[surface] + "_" + k, 0.55f, Random.Range(0.92f, 1.08f));
        }

        public void UI(string name) { Play(name, 0.7f); }

        void LateUpdate()
        {
            if (Follow != null)
            {
                transform.position = Follow.position;
                transform.rotation = Follow.rotation;
            }
            AudioListener.volume = Mathf.Clamp01(Master);
            float dt = Time.unscaledDeltaTime;
            musicFade = Mathf.MoveTowards(musicFade, 1f, dt / 2.5f);
            duck = Mathf.MoveTowards(duck, Time.unscaledTime < duckUntil ? 0.35f : 1f, dt * 1.5f);
            float mv = Music * duck;
            if (musicA != null) musicA.volume = musicFade * mv * (music == MusicState.Ending ? 0.9f : 0.75f);
            if (musicB != null)
            {
                musicB.volume = (1f - musicFade) * mv * 0.75f;
                if (musicFade >= 1f && musicB.isPlaying) musicB.Stop();
            }
            Vector3 p = transform.position;
            bool hall = InZone("ZONE_Hall", p), sanct = InZone("ZONE_Sanctuary", p), workshop = InZone("ZONE_Workshop", p);
            bool camp = InZone("ZONE_Camp", p), forest = InZone("ZONE_Forest", p);
            bool cave = InZone("ZONE_Cistern", p) || InZone("ZONE_SteleRoom", p) || (rig != null && rig.BlenderPoint(p).z < -1.6f);
            bool high = InZone("ZONE_Observatory", p) || InZone("ZONE_Alcove", p);
            float interior = cave ? 1f : hall || sanct ? 1f : workshop ? 0.45f : 0f;
            lastInterior = interior;
            float day = Night ? 0f : 1f;
            float open = 1f - interior;
            SetBed("amb_forest_day", 0.8f * open * day * (cave ? 0f : 1f), dt);
            SetBed("amb_forest_birds", (camp ? 0.65f : 0.25f) * (Restored ? 1.6f : 1f) * open * (1f - Rain * 0.4f) * day, dt);
            SetBed("amb_insects_warm", 0.45f * open * (1f - Rain * 0.5f) * day, dt);
            SetBed("amb_rain_light", 0.6f * Rain * (cave ? 0f : 1f - interior * 0.45f), dt);
            if (rainMuffle != null) rainMuffle.cutoffFrequency = Mathf.Lerp(rainMuffle.cutoffFrequency, Mathf.Lerp(22000f, 1100f, interior), dt * 3f);
            SetBed("amb_camp", camp ? 0.7f : 0f, dt);
            SetBed("amb_temple_interior", 0.8f * (hall || sanct || workshop ? interior : 0f), dt);
            SetBed("amb_night_insects", 0.55f * open * (1f - day) * (forest ? 0.6f : 1f), dt);
            SetBed("amb_night_forest", (forest ? 0.75f : 0.25f) * open * (1f - day), dt);
            SetBed("amb_cave", cave ? 0.85f : 0f, dt);
            SetBed("amb_wind_high", high ? 0.6f : 0f, dt);
            SetBed("amb_dawn_birds", Dawn ? 0.6f * open : 0f, dt);
            foreach (var l in loops.Values)
            {
                l.current = Mathf.MoveTowards(l.current, l.target, dt / 1.6f);
                l.src.volume = l.current * l.baseVol * Effects;
            }
        }

        bool InZone(string zone, Vector3 p) { return rig != null && rig.InZone(zone, p); }

        void SetBed(string key, float target, float dt)
        {
            Bed b;
            if (!beds.TryGetValue(key, out b) || b.src == null) return;
            b.target = target * Ambience;
            b.src.volume = Mathf.MoveTowards(b.src.volume, b.target, dt * 0.35f);
        }
    }
}
