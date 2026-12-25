// Ruins of Aster — game director. Owns the single ExpeditionState, routes every interaction, trigger, beam and AR result
// through Core.Rules, saves after each change and tells the views / UI / audio what happened. Everything visible is derived
// from the state. Chapter changes (dusk, the night, rest until dawn, the endings) are played here as short cinematics.
using System.Collections;
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    [DefaultExecutionOrder(-100)]   // polls input before the explorer and views read it
    public class Expedition : MonoBehaviour
    {
        [Tooltip("Root of the imported World.fbx instance. Found by name when empty.")]
        public Transform world;
        [Tooltip("Directional light used as the sun. Created when empty.")]
        public Light sun;

        public ExpeditionState State { get; private set; }
        public GameSettings Settings { get; private set; }
        public WorldRig Rig { get; private set; }
        public AudioDirector Sound { get; private set; }
        public Atmosphere Atmos { get; private set; }
        public CameraDirector Cameras { get; private set; }
        public ExpeditionUI UI { get; private set; }
        public ArHost Ar { get; private set; }
        public Explorer Player { get; private set; }
        public Torch Torch { get; private set; }
        public GlyphSystem Glyphs { get; private set; }
        public WaterView Water { get; private set; }
        /// <summary>(AI) the guiding firefly of chapter I.</summary>
        public FireflyGuide Firefly { get; private set; }
        public bool Playing { get; private set; }
        /// <summary>The world is live: in play, no cinematic, no panel, no AR view, no teleport fade. Timed holds count only now.</summary>
        public bool WorldRunning { get { return Playing && !InSequence && !teleporting && Cameras != null && !Cameras.Busy && UI != null && !UI.BlocksGameplay && Ar != null && !Ar.IsOpen; } }
        /// <summary>A chapter change or ending is running (input and the clock wait for it).</summary>
        public bool InSequence { get; private set; }

        GateView gate;
        LightView lightView;
        MachineView machine;
        SanctuaryView sanct;
        NightView night;
        CisternView cistern;
        ForestView forest;
        ShrineView shrines;
        LampView lamps;
        readonly List<View> views = new List<View>();
        float saveTimer, mapTimer, stageTimer;
        Stage lastStage = Stage.Epilogue;
        int lastChapter;
        bool resultsPending, networkShotPending, teleporting;
        /// <summary>Cinematics asked for while AR is open or another cinematic plays: they run, in order, when the view is free.</summary>
        readonly List<KeyValuePair<List<Shot>, System.Action>> deferredShots = new List<KeyValuePair<List<Shot>, System.Action>>();
        readonly List<Renderer> paintDecals = new List<Renderer>();

        // ================================================================== boot
        void Awake()
        {
            Application.targetFrameRate = Application.isMobilePlatform ? 60 : -1;   // PC paces frames with vsync (see Atmosphere)
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            Settings = GameSettings.Load();
            if (world == null) world = WorldRig.FindWorldRoot();
            if (world == null)
            {
                Debug.LogError("ASTER: World.fbx is not in the scene and Resources/Art/World could not be loaded.");
                enabled = false;
                return;
            }
            Rig = gameObject.AddComponent<WorldRig>();
            Rig.Bind(world);
            Rig.GuardMaterials();

            var listenerGo = new GameObject("Audio Listener");
            listenerGo.transform.SetParent(transform, false);
            Sound = listenerGo.AddComponent<AudioDirector>();
            Sound.Init(Rig);

            Player = Explorer.Create(Rig, null);
            Player.OnFootstep = s => Sound.Footstep(s);
            Player.OnFellOut = () => ReturnToCheckpoint();
            Player.CanFocus = it => Prompt(it) != null;
            Player.SurfaceFilter = FootSurface;
            Sound.Follow = Player.Cam.transform;

            var sys = new GameObject("Systems");
            sys.transform.SetParent(transform, false);
            Atmos = sys.AddComponent<Atmosphere>();
            Atmos.Init(Rig, sun);
            Atmos.SetFollow(Player.Cam.transform);
            Cameras = sys.AddComponent<CameraDirector>();
            Cameras.Init(Player.Cam, Player.Head, Rig.Pos("P_Menu", new Vector3(0, 2, -30)), Rig.Pos("P_MenuLook", Vector3.zero));
            Glyphs = sys.AddComponent<GlyphSystem>();
            Glyphs.Init(Rig);
            UI = new GameObject("UI").AddComponent<ExpeditionUI>();
            UI.transform.SetParent(transform, false);
            UI.Build(this);
            Torch = sys.AddComponent<Torch>();
            Torch.Init(this);
            Torch.OnCharged = BeamCharged;
            Torch.OnMarkSeen = MarkSeen;
            Ar = sys.AddComponent<ArHost>();
            Ar.Init(this);
            Firefly = sys.AddComponent<FireflyGuide>();
            Firefly.Init(this);

            gate = AddView<GateView>(sys);
            lightView = AddView<LightView>(sys);
            Water = AddView<WaterView>(sys);
            machine = AddView<MachineView>(sys);
            sanct = AddView<SanctuaryView>(sys);
            night = AddView<NightView>(sys);
            cistern = AddView<CisternView>(sys);
            forest = AddView<ForestView>(sys);
            shrines = AddView<ShrineView>(sys);
            lamps = AddView<LampView>(sys);
            Water.OnWaterAtWheel = WaterArrivedAtWheel;
            Water.OnBasinFull = BasinPours;
            Water.OnPoolFull = PoolFull;
            TriggerVolume.Entered = OnTrigger;
            BuildPaintDecals();
            // bản 8: the look of a site left alone (cobwebs, spiders, dead leaves) and white water where the falls land
            bool lowEnd = Application.isMobilePlatform;
            sys.AddComponent<RuinDressing>().Init(Rig, lowEnd);
            sys.AddComponent<FallSpray>().Init(Rig, lowEnd);
            sys.AddComponent<BucketFix>().Init(Rig);
            sys.AddComponent<Bats>().Init(Rig, Player.Cam != null ? Player.Cam.transform : null, lowEnd);
            sys.AddComponent<Crows>().Init(this);

            ApplySettings();
            if (Rig.Problems.Count > 0) Debug.LogWarning("ASTER: " + Rig.Problems.Count + " world binding problem(s); see errors above.");
        }

        T AddView<T>(GameObject sys) where T : View
        {
            var v = sys.AddComponent<T>();
            v.Init(this);
            views.Add(v);
            return v;
        }

        void Start()
        {
            if (!enabled) return;
            var saved = SaveSystem.Load();
            State = saved ?? ExpeditionState.NewGame();
            SyncAll(true);
            Player.Teleport(Rig.Pos("P_Spawn"), Rig.Pos("P_SpawnLook"));
            Atmos.RefreshReflections();
            EnterMenu();
            if (SaveSystem.LastMessage != null) UI.Toast(SaveSystem.LastMessage, 6f);
        }

#if UNITY_EDITOR
        /// <summary>Editor review tool (Aster › Kiểm thử): re-applies a state that was edited from the menu.</summary>
        public void DebugResync()
        {
            StateMigration.Repair(State);
            SyncAll(true);
        }
#endif

        /// <summary>Every view, glyph, item, lamp, the sky and the HUD from the state (instant on load).</summary>
        void SyncAll(bool instant)
        {
            Glyphs.Build(State);
            Glyphs.Sync(State, instant);
            foreach (var v in views) v.Sync(State, instant);
            SyncItems();
            Atmos.Follow(State, instant);
            Atmos.SetClock(State.seconds);
            Sound.Restored = State.chapter >= 4;
            Sound.Night = State.Night;
            Sound.Dawn = State.chapter == 3 || (State.chapter >= 4 && !State.epilogueNight);
            lastChapter = State.chapter;
            UI.UpdateHUD(State);
        }

        // ================================================================== items
        static readonly string[] Tools = { "I_Journal", "I_Flashlight", "I_RubKit", "I_Disc", "I_Handle", "I_Backpack", "I_StarRule", "I_DrawerLens" };
        static readonly HashSet<string> PaintStories = new HashSet<string> { "I_Story14", "I_Story15", "I_Story17" };

        bool Taken(string n)
        {
            var s = State;
            switch (n)
            {
                case "I_Journal": return s.journal;
                case "I_Flashlight": return s.flashlight;
                case "I_RubKit": return s.rubKit;
                case "I_Disc": return s.disc;
                case "I_Handle": return s.handle;
                case "I_Backpack": return s.uvLens;
                case "I_StarRule": return s.starRule;
                case "I_DrawerLens": return s.focusLens;
            }
            if (n.StartsWith("I_Gear")) { int g = Index(n); return g >= 0 && g < Puzzle.GearCount && s.gearsHave[g]; }
            if (n.StartsWith("I_Artifact")) { int k = Index(n); return k < 0 || k >= Puzzle.Artifacts || s.artifacts[k] || (k == 9 && !s.secrets[6]); }
            if (n.StartsWith("I_SealHalf")) { int k = Index(n); return k >= 0 && k < 2 && s.sealHalves[k]; }
            if ((n.StartsWith("I_Note") || n.StartsWith("I_Story")) && !PaintStories.Contains(n))
            {
                var e = Story.ByNode(n);
                return e != null && s.stories[e.index];
            }
            return false;
        }

        void SyncItems()
        {
            foreach (string n in Tools) SetItemVisible(n, !Taken(n));
            for (int g = 0; g < Puzzle.GearCount; g++) SetItemVisible("I_Gear" + g, !Taken("I_Gear" + g));
            for (int k = 0; k < Puzzle.Artifacts; k++) SetItemVisible("I_Artifact" + k, !Taken("I_Artifact" + k));
            for (int k = 0; k < 2; k++) SetItemVisible("I_SealHalf" + k, !Taken("I_SealHalf" + k));
            foreach (var e in Story.All) if (e.node != "I_Recorder" && !PaintStories.Contains(e.node)) SetItemVisible(e.node, !Taken(e.node));
        }

        static int Index(string id)
        {
            int i = id.Length - 1;
            while (i >= 0 && id[i] >= '0' && id[i] <= '9') i--;
            if (i == id.Length - 1) return -1;
            return int.Parse(id.Substring(i + 1));
        }

        void SetItemVisible(string n, bool on)
        {
            var t = Rig.Node(n);
            if (t == null) return;
            foreach (var r in t.GetComponentsInChildren<Renderer>(true))
            {
                var plate = r.GetComponent<GlyphPlate>();
                if (plate != null) { plate.SetHidden(!on); continue; }
                r.enabled = on;
            }
            foreach (var c in t.GetComponentsInChildren<Collider>(true)) c.enabled = on;
            var it = t.GetComponent<Interactable>();
            if (it != null) it.Available = on;
        }

        /// <summary>A copy of the picked-up item lifts off its spot and glides into the satchel (the real one hides at once,
        /// so the game state never waits for the animation).</summary>
        void PickupFx(string node)
        {
            var t = Rig.Node(node);
            if (t == null || Player == null || Player.Cam == null) return;
            var clone = Instantiate(t.gameObject, t.position, t.rotation);
            clone.name = node + " (pickup)";
            flying.Add(clone);
            clone.transform.localScale = t.lossyScale;
            foreach (var c in clone.GetComponentsInChildren<Collider>(true)) Destroy(c);
            foreach (var c in clone.GetComponentsInChildren<Interactable>(true)) Destroy(c);
            foreach (var c in clone.GetComponentsInChildren<Mover>(true)) Destroy(c);
            foreach (var r in clone.GetComponentsInChildren<Renderer>(true))
            {
                r.enabled = r.GetComponent<GlyphPlate>() == null || true;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            StartCoroutine(PickupFly(clone.transform));
        }

        IEnumerator PickupFly(Transform c)
        {
            Vector3 p0 = c.position;
            Quaternion r0 = c.rotation;
            Vector3 s0 = c.localScale;
            const float T = 0.65f;
            for (float t = 0f; t < T && c != null; t += Time.unscaledDeltaTime)
            {
                float k = t / T;
                var cam = Player.Cam.transform;
                Vector3 target = cam.position + cam.forward * 0.4f - cam.up * 0.3f + cam.right * 0.14f;
                float a = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(k / 0.35f));
                float b = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((k - 0.2f) / 0.8f));
                c.position = Vector3.Lerp(p0 + Vector3.up * 0.16f * a, target, b);
                c.rotation = Quaternion.AngleAxis(120f * b, Vector3.up) * r0;
                c.localScale = s0 * Mathf.Lerp(1f, 0.12f, b * b);
                yield return null;
            }
            if (c != null) { flying.Remove(c.gameObject); Destroy(c.gameObject); }
        }

        readonly List<GameObject> flying = new List<GameObject>();

        void Take(string node, string sfx)
        {
            PickupFx(node);
            SetItemVisible(node, false);
            Sound.PlayAt(sfx, Rig.Pos(node), 0.9f);
        }

        /// <summary>Mai's UV paint (three story marks and the circle around the loose slab), revealed only by the violet lens.</summary>
        void BuildPaintDecals()
        {
            var mat = Resources.Load<Material>("FX/Paint");
            if (mat == null) return;
            string[] nodes = { "I_Story14", "P_MaiMark1", "I_Story15", "I_Story17" };
            for (int k = 0; k < nodes.Length; k++)
            {
                var t = Rig.Node(nodes[k]);
                if (t == null) continue;
                GameObject go;
                var src = t.GetComponent<MeshFilter>();
                if (src != null && src.sharedMesh != null)
                {
                    go = new GameObject("Paint " + nodes[k]);
                    go.transform.SetParent(t, false);
                    go.AddComponent<MeshFilter>().sharedMesh = src.sharedMesh;
                    go.AddComponent<MeshRenderer>();
                }
                else
                {
                    go = GameObject.CreatePrimitive(PrimitiveType.Quad);
                    Destroy(go.GetComponent<Collider>());
                    go.name = "Paint " + nodes[k];
                    go.transform.SetParent(t, false);
                    go.transform.position = t.position + Vector3.up * 0.012f;
                    go.transform.rotation = Quaternion.LookRotation(Vector3.down);
                    go.transform.localScale = Vector3.one * 0.95f;
                }
                var r = go.GetComponent<MeshRenderer>();
                r.sharedMaterial = mat;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                var b = new MaterialPropertyBlock();
                r.GetPropertyBlock(b);
                b.SetVector("_MainTex_ST", new Vector4(0.5f, 0.5f, (k % 2) * 0.5f, k < 2 ? 0.5f : 0f));
                r.SetPropertyBlock(b);
                paintDecals.Add(r);
            }
        }

        // ================================================================== menu / flow
        void EnterMenu()
        {
            Playing = false;
            networkShotPending = false;
            resultsPending = false;
            teleporting = false;
            deferredShots.Clear();
            foreach (var f in flying) if (f != null) Destroy(f);       // pickup copies cut short by the quit
            flying.Clear();
            Time.timeScale = 1f;
            Player.ControlsEnabled = false;
            Player.ClearFocus();
            Cameras.EnterMenu();
            Sound.SetMusic(MusicState.Menu);
            UI.ShowMenu(SaveSystem.HasSave() && State != null && (State.journal || State.seconds > 5f), NewGamePlusUnlocked());
            UI.FadeInstant(1f);
            UI.Fade(0f, 1.6f);
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
        }

        public static bool NewGamePlusUnlocked() { return PlayerPrefs.GetInt("aster_ending", 0) > 0; }

        public void AskNewGame(bool plus)
        {
            if (SaveSystem.HasSave() && State != null && State.journal)
                UI.Confirm("Bắt đầu hành trình mới? Tiến trình đã lưu sẽ bị thay thế.", () => UI.AskDifficulty(plus, m => NewGame(m, plus)));
            else UI.AskDifficulty(plus, m => NewGame(m, plus));
        }

        void NewGame(Mode mode, bool plus)
        {
            SaveSystem.Delete();
            int seed = mode == Mode.Scholar || plus ? Random.Range(1, int.MaxValue) : 0;
            State = ExpeditionState.NewGame(mode, seed, plus);
            SyncAll(true);
            UI.PlayStory(() =>
            {
                BeginPlay(true);
                UI.ChapterCard(1);
                UI.Toast("Nắng chiều trải trên rìa rừng. Khu trại của đoàn khảo sát nằm ngay trước cổng khu di tích Aster.", 7f);
                Tip(1, Application.isMobilePlatform ? "Kéo nửa trái màn hình để đi, vuốt nửa phải để nhìn quanh." : "W A S D để đi, chuột để nhìn. Nhấn E khi vật phẩm sáng lên.");
            });
        }

        public void ContinueGame()
        {
            var saved = SaveSystem.Load();
            if (saved != null) State = saved;
            SyncAll(true);
            BeginPlay(false);
            // quit during the ending before the results card: it comes back once the world is visible
            resultsPending = State.ending > 0 && !State.resultsShown;
            UI.Toast(Guide.ChapterNames[Mathf.Clamp(State.chapter, 1, 4)] + " · " + (Guide.Objective(State, 1) ?? Guide.ZoneTitle(Guide.CurrentStage(State))), 6f);
        }

        void BeginPlay(bool fromSpawn)
        {
            UI.HideMenu();
            Playing = true;
            Cameras.EnterPlayer(false);
            if (fromSpawn) Player.Teleport(Rig.Pos("P_Spawn"), Rig.Pos("P_SpawnLook"));
            else TeleportToCheckpoint();
            Player.ControlsEnabled = true;
            UI.SetHUDVisible(true);
            UI.UpdateHUD(State);
            UI.FadeInstant(1f);
            UI.Fade(0f, 1.2f);
            Sound.SetMusic(MusicFor(State));
            lastStage = Guide.CurrentStage(State);
            stageTimer = 0f;
            Commit();
        }

        static MusicState MusicFor(ExpeditionState s)
        {
            if (s.chapter >= 4) return MusicState.Restored;
            if (s.chapter == 3) return MusicState.Dawn;
            if (s.chapter == 2) return MusicState.Night;
            return MusicState.Explore;
        }

        public void QuitToMenu()
        {
            // a chapter change or ending still running stops here; its state is already committed and SyncAll restores it
            StopAllCoroutines();
            InSequence = false;
            Ar.Close();
            UI.CloseAll();
            Commit();
            EnterMenu();
        }

        Vector3 CheckpointPos(int c, out Vector3 look)
        {
            c = Mathf.Clamp(c, 0, ExpeditionState.MaxCheckpoint);
            string p = c == 0 ? "P_Spawn" : "P_CP" + c;
            string l = c == 0 ? "P_SpawnLook" : "P_CP" + c + "Look";
            look = Rig.Pos(l);
            return Rig.Pos(p);
        }

        void TeleportToCheckpoint()
        {
            Vector3 look;
            Vector3 p = CheckpointPos(State.checkpoint, out look);
            Player.Teleport(p, look);
        }

        public void ReturnToCheckpoint()
        {
            if (teleporting) return;
            StartCoroutine(FadeTeleport(() => TeleportToCheckpoint()));
        }

        /// <summary>Fade out, move, fade in. One at a time: a fall, a flood or the pause menu cannot start a second one, and
        /// the explorer stands still (and the clock waits) until the picture is back.</summary>
        IEnumerator FadeTeleport(System.Action move, string toast = null)
        {
            if (teleporting) yield break;
            teleporting = true;
            Player.ControlsEnabled = false;
            UI.Fade(1f, 0.35f);
            yield return new WaitForSecondsRealtime(0.4f);
            move();
            yield return new WaitForSecondsRealtime(0.15f);
            UI.Fade(0f, 0.6f);
            if (toast != null) UI.Toast(toast, 4.5f);
            yield return new WaitForSecondsRealtime(0.25f);
            teleporting = false;
        }

        /// <summary>A flooding corridor pushes the explorer back to its nearer end.</summary>
        public void WashBack(Vector3 to, Vector3 from)
        {
            if (teleporting) return;
            Sound.Play("water_surge", 1f);
            StartCoroutine(FadeTeleport(() => Player.Teleport(to, from + Vector3.up * 0.5f), "Nước dâng ập qua lối đi — bạn bị đẩy lùi về buồng. Canh lúc nước rút."));
        }

        public void OnPanelsClosed()
        {
            if (Playing && !UI.MenuOpen) UI.SetHUDVisible(!Cameras.Busy && !InSequence);
        }

        int FootSurface(Vector3 feet, int surf)
        {
            // wading through the cistern water
            if (State != null && State.poolDrained && Rig.BlenderPoint(feet).z < -4.3f && Atmos.Outdoor < 0.5f) return 4;
            return surf;
        }

        // ================================================================== frame
        void Update()
        {
            if (State == null) return;
            var s = State;
            Sound.Rain = Atmos.Rain;
            bool cinematic = Cameras.Busy || InSequence;
            bool panels = UI.BlocksGameplay || Ar.IsOpen;
            // a cinematic that waited for AR (or for another cinematic) to finish
            if (Playing && deferredShots.Count > 0 && !Ar.IsOpen && !cinematic && !teleporting && !UI.BlocksGameplay && Time.frameCount != arClosedFrame)
            {
                var next = deferredShots[0];
                deferredShots.RemoveAt(0);
                PlayShots(next.Key, next.Value);
                cinematic = true;
            }
            bool gameplay = Playing && !cinematic && !panels && !teleporting;
            InputHub.Poll(gameplay);
            Time.timeScale = Playing && panels && !Ar.IsOpen && !UI.MenuOpen ? 0f : 1f;

            bool wantLock = gameplay && !Application.isMobilePlatform && !InputHub.TouchActive;
            if (wantLock != (Cursor.lockState == CursorLockMode.Locked))
            {
                Cursor.lockState = wantLock ? CursorLockMode.Locked : CursorLockMode.None;
                Cursor.visible = !wantLock;
            }

            if (cinematic)
            {
                if ((InputHub.Skip || InputHub.Back) && !InSequence) Cameras.Skip();
                Player.ControlsEnabled = false;
                UI.Prompt(null);
                return;
            }
            if (!Playing)
            {
                if (InputHub.Back && !UI.StoryRunning) UI.Back();
                return;
            }
            Player.ControlsEnabled = gameplay;
            if (panels)
            {
                // Backspace / P while typing notes in the journal are text, not "close"
                if ((InputHub.Back || InputHub.Pause) && !Ar.IsOpen && !UI.Typing && !UI.StoryRunning && Time.frameCount != arClosedFrame) UI.Pop();
            }
            else if (InputHub.Pause && !teleporting && Time.frameCount != arClosedFrame) UI.OpenPause();
            if (!panels && !teleporting)
            {
                if (InputHub.Inventory) UI.OpenJournal(-1);
                else if (InputHub.Journal) UI.OpenJournal(0);
                else if (InputHub.Dictionary) UI.OpenJournal(1);
                else if (InputHub.Map) UI.OpenJournal(4);
                else if (InputHub.Hint) RequestHint();
                if (InputHub.Flashlight) ToggleTorch();
                if (InputHub.Lens) CycleLens();
            }

            // interaction
            var focus = gameplay ? Player.Focus : null;
            string prompt = focus != null ? Prompt(focus) : null;
            UI.Prompt(gameplay ? prompt : null, prompt != null && !prompt.StartsWith("·"));
            if (gameplay && InputHub.Interact && focus != null) Use(focus);
            if (focus != null) Tip(2, null);

            // time: the clock only runs while the world does (panels pause it; AR and the teleport fades hold it)
            float dt = Ar.IsOpen || teleporting ? 0f : Time.deltaTime;
            foreach (var r in Rules.Tick(s, dt)) PresentTick(r);
            Atmos.SetClock(s.seconds);
            UI.UpdateDynamic(s);

            // map, stage, tips, autosave
            mapTimer += dt;
            if (mapTimer > 0.5f)
            {
                mapTimer = 0f;
                Vector3 b = Rig.BlenderPoint(Player.Feet);
                if (Guide.Reveal(s, b.x, b.y, b.z < -1.6f)) UI.MapChanged();
            }
            var st = Guide.CurrentStage(s);
            if (st != lastStage)
            {
                lastStage = st;
                stageTimer = 0f;
                UI.UpdateHUD(s);
            }
            stageTimer += dt;
            if (stageTimer > 360f && (s.tutorialMask & 64) == 0 && st != Stage.Epilogue)
            {
                s.tutorialMask |= 64;
                UI.Tip("Cần trợ giúp? Gợi ý có ba mức: quan sát › nguyên lý › lời giải. Nhấn H hoặc nút bóng đèn.", 8f);
            }
            // (round 5) first time at the gear board / at the clock shrine: say how they are used
            if ((s.tutorialMask & (1024 | 2048)) != (1024 | 2048) && Player != null)
            {
                var sock = Rig.Node("I_Socket0");
                if ((st == Stage.Gears || st == Stage.Machine) && sock != null && Vector3.Distance(Player.transform.position, sock.position) < 4.5f)
                    Tip(1024, "Bảng truyền: nhìn vào một ổ trục và nhấn E để lắp bánh răng đang mang, nhấn lại để tháo. Đủ 4 ổ thì kéo cần khởi động bên trái bảng.");
                var clock = Rig.Node("I_Ins_shrine2");
                if (clock != null && Puzzle.ShrineOpen(s, 2) && !s.shrineDone[2] && Vector3.Distance(Player.transform.position, clock.position) < 4f)
                    Tip(2048, "Đồng hồ bánh răng: hai núm hai bên xoay kim giờ và kim phút, mỗi lần một vạch. Bia phía trên ghi hai số Aster: số trước cho kim giờ, số sau cho kim phút (0 ở đỉnh, đếm theo chiều kim đồng hồ).");
            }
            if (s.flashlight && s.Diff.batterySeconds > 0f && Rules.BatteryFraction(s) < 0.2f) Tip(128, Application.isMobilePlatform ? "Pin yếu: giữ nút tay quay để sạc dynamo." : "Pin yếu: giữ R (hoặc chuột phải) để quay sạc dynamo.");
            saveTimer += Time.unscaledDeltaTime;
            if (saveTimer > 20f) { saveTimer = 0f; SaveSystem.Save(s); }
            if (resultsPending && !Cameras.Busy && !UI.BlocksGameplay && !InSequence)
            {
                resultsPending = false;
                UI.SetHUDVisible(false);
                UI.ShowResults(Score.Compute(s), s);
                s.resultsShown = true;
                SaveSystem.Save(s);
            }
        }

        void OnApplicationPause(bool paused) { if (paused && State != null && Playing) SaveSystem.Save(State); }
        void OnApplicationFocus(bool focus) { if (!focus) { InputHub.TouchMove = Vector2.zero; InputHub.TouchLookPixels = Vector2.zero; InputHub.TouchCrank = false; } }
        void OnApplicationQuit() { if (State != null && Playing) SaveSystem.Save(State); }

        void Commit()
        {
            StateMigration.Repair(State);
            SaveSystem.Save(State);
            saveTimer = 0f;
            UI.UpdateHUD(State);
        }

        public void Tip(int bit, string text)
        {
            if ((State.tutorialMask & bit) != 0) return;
            if (text == null)
            {
                if (bit == 2) text = Application.isMobilePlatform ? "Vật có thể tương tác sẽ sáng lên — chạm nút bàn tay để dùng." : "Vật có thể tương tác sẽ sáng lên — nhấn E (hoặc A trên tay cầm).";
                else return;
            }
            State.tutorialMask |= bit;
            UI.Tip(text);
        }

        // ================================================================== interaction (rules live in Core/Rules.cs)
        /// <summary>Text for a focused object, or null when it cannot be used now. Texts starting with "·" are information only.</summary>
        public string Prompt(Interactable it)
        {
            if (it == null || State == null || !Rules.Reachable(State, it.id)) return null;
            return Rules.Prompt(State, it.id);
        }

        void Use(Interactable it)
        {
            if (!Rules.Reachable(State, it.id)) return;
            if (Firefly != null) Firefly.NoteActivity();
            bool campBefore = State.surveyCamp;
            var r = Rules.Use(State, it.id);
            Present(r, it.id);
            CampArrival(campBefore, r);
            Commit();
        }

        void OnTrigger(string id)
        {
            if (!Playing || State == null || InSequence) return;
            bool campBefore = State.surveyCamp;
            var r = Rules.EnterTrigger(State, id);
            if (r.outcome == Outcome.None) return;
            Present(r, id);
            CampArrival(campBefore, r);
            Commit();
        }

        /// <summary>The first thing touched in the survey team's last camp also means "you made it": the lanterns are lit
        /// even when the rules answered with that item's own outcome.</summary>
        void CampArrival(bool before, Result r)
        {
            if (before || !State.surveyCamp || r.outcome == Outcome.CampReached) return;
            lamps.LightSurveyCamp();
            Later(0.8f, () => UI.Toast("Trại cuối của đoàn khảo sát. Bạn thắp lại hai chiếc đèn bão họ bỏ lại.", 5.5f));
        }

        void BeamCharged(string id)
        {
            if (!Playing) return;
            int k = Index(id);
            Result r;
            if (id.StartsWith("I_Lumen")) r = Rules.ChargeLumen(State, k);
            else if (id.StartsWith("I_Eye")) r = Rules.LightEye(State, k);
            else if (id.StartsWith("I_Shrine5_")) r = Rules.ChargeRunStone(State, k);
            else return;
            Present(r, id);
            Commit();
        }

        void MarkSeen(int k)
        {
            var r = Rules.SeeMark(State, k);
            if (r.outcome == Outcome.None) return;
            Present(r, null);
            Commit();
        }

        void PresentTick(Result r)
        {
            switch (r.outcome)
            {
                case Outcome.Info: UI.Toast(r.text, 4f); if (r.text != null && r.text.Contains("hết điện")) Sound.Play("torch_off", 0.8f); break;
                case Outcome.ReservoirRefilled:
                    Water.Refilled();
                    Water.Refresh(State);
                    UI.Toast("Bể nguồn đã đầy lại.", 3.5f);
                    if (r.waterConnected) NetworkSolved();
                    break;
            }
        }

        static string GearLabel(int g) { return Lexicon.OctalText(Puzzle.GearTeeth[g]) + " (" + Puzzle.GearTeeth[g] + " răng)"; }

        /// <summary>Plays the animation / sound / text for an outcome the rules already applied to the state.</summary>
        void Present(Result r, string id)
        {
            var s = State;
            Vector3 at = id != null ? Rig.Pos(id, Player.Cam.transform.position) : Player.Cam.transform.position;
            int k = r.index;
            switch (r.outcome)
            {
                case Outcome.None: break;
                case Outcome.Info: if (!string.IsNullOrEmpty(r.text)) UI.Toast(r.text, 4.5f); break;
                case Outcome.Locked:
                    Sound.PlayAt("pins_lock", at, 0.4f, 1.2f);
                    UI.Toast(LockedText(id), 3.5f);
                    break;

                // ---------------------------------------------------------- pickups
                case Outcome.PickedJournal:
                    Take("I_Journal", "pickup_paper");
                    UI.Toast("Đã nhặt nhật ký khảo sát. Mục tiêu, từ điển chữ Aster, ghi chép và bản đồ đều ở trong đó.", 5.5f);
                    Tip(4, Application.isMobilePlatform ? "Mở nhật ký bằng nút sổ ở góc phải." : "J mở nhật ký · K từ điển · M bản đồ · Tab túi đồ.");
                    break;
                case Outcome.PickedFlashlight:
                    Take("I_Flashlight", "pickup_metal");
                    UI.Toast("Đã lấy đèn pin dynamo của đoàn khảo sát.", 5f);
                    Tip(8, Application.isMobilePlatform ? "Nút đèn pin ở góc phải dưới; giữ nút tay quay để sạc." : "L hoặc F bật/tắt đèn pin · giữ R để quay sạc.");
                    break;
                case Outcome.PickedRubKit:
                    Take("I_RubKit", "pickup_paper");
                    UI.Toast("Đã lấy giấy dập và than: có thể chép lại mọi dòng chữ khắc.", 5f);
                    break;
                case Outcome.PickedDisc:
                    Take("I_Disc", "pickup");
                    UI.Toast("Đĩa đá cổ! Mặt trước khắc ngôi sao Aster; mặt sau quá mòn để đọc dưới ánh sáng thường.", 6f);
                    break;
                case Outcome.PickedHandle:
                    Take("I_Handle", "pickup_metal");
                    UI.Toast("Đã lấy tay van đồng. Bệ van cạnh bể nguồn có một trục vuông trống.", 5f);
                    break;
                case Outcome.PickedGear:
                    PickupFx("I_Gear" + k);
                    machine.PickGear(k);
                    UI.Toast("Đã nhặt bánh răng khắc " + GearLabel(k) + ".", 4.5f);
                    break;
                case Outcome.PickedStory:
                    {
                        var e = Story.All[k];
                        if (e.node != "I_Recorder" && !PaintStories.Contains(e.node)) Take(e.node, e.kind == "Ghi âm" ? "pickup_metal" : "pickup_paper");
                        if (e.node == "I_Recorder") Sound.PlayAt("recorder_click", at, 0.9f);
                        UI.OpenStory(k, r.value == 1);
                        if (s.secrets[7] && Story.ByAuthor(s, 2) >= 6 && r.value == 1 && e.author == 2) Later(1.2f, () => SecretToast(7));
                        break;
                    }
                case Outcome.PickedArtifact:
                    Take("I_Artifact" + k, "pickup");
                    UI.Toast("Hiện vật mới: " + Puzzle.ArtifactNames[k] + ". Xem trong nhật ký › Hiện vật.", 5f);
                    break;
                case Outcome.PickedSealHalf:
                    Take("I_SealHalf" + k, "pickup");
                    UI.Toast(r.value == 2 ? "Hai nửa khớp vào nhau: Con dấu ngọc của người giữ đền." : "Một nửa con dấu ngọc. Nửa kia ở đâu đó trong khu di tích.", 5f);
                    break;
                case Outcome.PickedFocusLens:
                    Take("I_DrawerLens", "pickup_metal");
                    UI.Toast("Thấu kính hội tụ của Đinh Vũ. Nhấn Q để đổi thấu kính.", 6f);
                    Tip(32, "Thấu kính hội tụ cho chùm sáng hẹp và mạnh: giữ chùm sáng vào vật vài giây để nó \"nhớ\" ánh sáng.");
                    break;
                case Outcome.PickedStarRule:
                    Take("I_StarRule", "pickup_metal");
                    UI.Toast("Thước sao bằng đồng: tám vạch chia, để đọc phương vị và độ cao của một ngôi sao.", 5f);
                    break;
                case Outcome.PickedBackpack:
                    Take("I_Backpack", "pickup_cloth");
                    UI.Toast("Ba lô của Mai — bên trong có thấu kính tím. Nhấn Q để đổi thấu kính.", 6f);
                    Tip(512, "Thấu kính tím làm lộ mực huỳnh quang của người Aster và dấu sơn của Mai.");
                    break;
                case Outcome.PickedTablets:
                    Sound.PlayAt("stone_click", at, 0.9f);
                    UI.Toast("Sáu phiến đá có khắc chữ — đoàn khảo sát đã tháo chúng khỏi cánh cửa bên cạnh để chép.", 5.5f);
                    break;

                // ---------------------------------------------------------- reading
                case Outcome.ReadInscription:
                    Sound.PlayAt("rubbing", at, 0.8f);
                    UI.OpenRubbing(k, r.value == 1);
                    if (r.value == 1) Tip(16, "Mở Nhật ký › Từ điển để gán nghĩa cho từng ký tự. Đúng trọn một nhóm bốn chữ thì nhóm ấy khóa lại.");
                    break;
                case Outcome.CannotRead:
                    Sound.PlayAt("fail_soft", at, 0.4f, 1.2f);
                    UI.Toast(r.text, 4f);
                    break;
                case Outcome.EnterAr:
                    Ar.Open(k, r.value);
                    break;
                case Outcome.MarkSeen:
                    Sound.Play("uv_reveal", 0.8f);
                    UI.Toast(k == Puzzle.FallMark ? "Dấu sơn của Mai khoanh một phiến đá lỏng ở bờ bắc bể nguồn." : "Dấu sơn huỳnh quang của Mai hiện ra dưới đèn tím.", 5f);
                    break;
                case Outcome.BannerLifted:
                    lightView.LiftBanner();
                    UI.Toast("Sau tấm cờ, mặt tường còn vệt mực mờ.", 4f);
                    break;

                // ---------------------------------------------------------- gate
                case Outcome.ChooseSymbol: UI.OpenSymbolPicker(k, r.value); break;
                case Outcome.DialTurned: gate.TurnDial(k, r.value); break;
                case Outcome.GateRefused:
                    gate.WrongPull(r.value, r.text != null);
                    UI.Toast(r.text ?? (!s.clue ? "Cơ cấu không nhả. Có lẽ hiện vật gần cổng chứa manh mối." :
                        r.value == 0 ? "Cơ cấu không nhả. Không vòng nào vào khớp." : "Cơ cấu rung lên, " + r.value + " vòng kêu tách rồi khóa lại."), 4.5f);
                    break;
                case Outcome.GateLocked:
                    gate.Jammed();
                    UI.Toast("Cơ cấu cổng đang kẹt, còn " + r.value + " giây.", 3f);
                    break;
                case Outcome.GateOpened:
                    PlayShots(gate.OpenSequence(), () => UI.Toast("Cổng đã mở. Phía trong là sân di tích.", 5f));
                    break;

                // ---------------------------------------------------------- temple of light
                case Outcome.ShutterOpened:
                    lightView.OpenShutter();
                    UI.Toast("Khe mái mở. Một vệt nắng rơi xuống chiếc gương lớn.", 5f);
                    break;
                case Outcome.MirrorTurned: lightView.TurnMirror(k, r.value); break;
                case Outcome.AmberToggled:
                    lightView.SwingAmber(r.value == 1);
                    if (r.value == 1 && s.shutterOpen) UI.Toast("Tia nắng qua tấm kính nhuộm màu hổ phách.", 3.5f);
                    break;

                // ---------------------------------------------------------- waterworks
                case Outcome.HandleMissing:
                    Sound.PlayAt("fail_soft", at, 0.6f);
                    UI.Toast("Trục vuông còn trống. Cần tìm tay van.", 4f);
                    break;
                case Outcome.HandleAttached:
                    Water.AttachHandle();
                    UI.Toast("Tay van đã lắp vào trục. Van có tám vạch.", 3.5f);
                    break;
                case Outcome.ChooseValveNotch: UI.OpenValvePicker(r.value); break;
                case Outcome.TurntableTurned:
                    Water.RotateTurntable(k, r.value);
                    Water.Refresh(s);
                    if (s.valveNotch == 0 && (s.tutorialMask & 32) == 0) { s.tutorialMask |= 32; UI.Toast("Kênh còn khô. Mở van bể nguồn để thấy dòng nước đi đâu.", 4.5f); }
                    break;
                case Outcome.WeirSet:
                    Water.SetWeir(k, r.value);
                    Water.Refresh(s);
                    break;

                // ---------------------------------------------------------- gear train
                case Outcome.ChooseGear: UI.OpenGearChooser(k); break;
                case Outcome.SocketEmpty:
                    machine.EmptySocket(k);
                    UI.Toast((Puzzle.OnStud(k) ? "Trục kép còn trống cả hai lớp." : Puzzle.SocketNames[k] + " còn trống.") + " Cần thêm bánh răng — có sáu chiếc rải rác quanh khu đền.", 4f);
                    break;
                case Outcome.GearRemoved:
                    machine.RemoveGear(k);
                    UI.Toast("Đã tháo bánh " + GearLabel(r.value) + " khỏi " + Puzzle.SocketNames[k].ToLowerInvariant() + ", cất vào túi.", 3.5f);
                    break;
                case Outcome.MachineNoPower:
                    machine.LeverWithoutPower();
                    UI.Toast("Cần gạt kẹt cứng — guồng nước chưa quay nên chưa có lực kéo.", 4.5f);
                    break;
                case Outcome.MachineMissingGears:
                    machine.LeverWithoutPower();
                    UI.Toast("Bảng truyền còn thiếu bánh răng (" + r.value + "/4 ổ).", 4f);
                    break;
                case Outcome.MachineJam:
                case Outcome.MachineOverspeed:
                    machine.WrongRatio(r.outcome == Outcome.MachineOverspeed);
                    Later(0.9f, () => UI.Toast(r.text, 4.5f));
                    break;
                case Outcome.MachineStarted:
                    PlayShots(machine.StartSequence(), () => UI.Toast("Thanh khóa nâng lên — cửa điện thờ đã mở.", 5f));
                    break;

                // ---------------------------------------------------------- sanctuary
                case Outcome.FinalValveTurned:
                    sanct.TurnValve(k);
                    Water.OpenRegulator(k);
                    UI.Toast("Bánh van xoay nặng nề; một cửa phai ngầm nâng lên (" + r.value + "/3).", 3.5f);
                    break;
                case Outcome.FinalValveWrong:
                    sanct.WrongValve(k);
                    UI.Toast(r.text, 4f);
                    break;
                case Outcome.PoolFilled:
                    sanct.TurnValve(k);
                    Water.OpenRegulator(k);
                    StartCoroutine(DuskSequence());
                    break;

                // ---------------------------------------------------------- chapter II
                case Outcome.ChooseDrawer: UI.OpenDrawerPicker(new[] { s.drawer[0], s.drawer[1], s.drawer[2] }); break;
                case Outcome.NeedFocus:
                    UI.Toast(s.focusLens ? "Cần chùm hội tụ: nhấn Q để gắn thấu kính hội tụ rồi giữ đèn vào đó." : "Cần một chùm sáng hẹp và mạnh hơn đèn pin thường.", 4f);
                    break;
                case Outcome.LumenCharged:
                    if (k >= 100)
                    {
                        Sound.PlayAt("lumen_charge", Rig.Pos("I_Shrine5_" + (k - 100)), 0.8f, 1.2f);
                        int need = Solutions.ShrineAnswer(s, 5)[0];
                        UI.Toast("Viên đá bừng sáng — " + r.value + "/" + need + " viên đang cùng sáng. Đá tắt dần, phải thắp nhanh.", 3f);
                        break;
                    }
                    night.LumenCharged(k);
                    UI.Toast("Đá nhớ sáng bừng lên (" + r.value + "/5 đang sáng).", 3f);
                    break;
                case Outcome.LumenChain:
                    night.LumenCharged(k);
                    PlayShots(night.PosternSequence(), () => UI.Toast("Năm viên đá cùng sáng — cửa ngách tường tây đã mở ra rừng cổ thụ.", 5.5f));
                    break;
                case Outcome.ForestRight:
                    forest.RightTurn(k, r.value);
                    break;
                case Outcome.ForestWrong:
                    Sound.Play("forest_wrong", 0.8f);
                    if (r.value == 1 && Rig.Node("PROP_JunctionPost" + k) != null)
                    {
                        // Khám phá: back to the junction just left, a step down the trail it was reached by (the exit
                        // triggers sit 3 m out on the other sides, so this spot never fires one)
                        Vector3 post = Rig.Pos("PROP_JunctionPost" + k);
                        Vector3 from = k == 0 ? Rig.Pos("P_ForestStart") : Rig.Pos("PROP_JunctionPost" + (k - 1));
                        Vector3 d = from - post;
                        d.y = 0f;
                        d = d.sqrMagnitude < 0.01f ? Vector3.forward : d.normalized;
                        StartCoroutine(FadeTeleport(() => Player.Teleport(post + d * 1.6f + Vector3.up * 0.5f, post + Vector3.up * 1.1f),
                            "Lối mòn vòng vèo rồi đưa bạn trở lại cột đá vừa rời. Thử một hướng khác."));
                    }
                    else
                        StartCoroutine(FadeTeleport(() => Player.Teleport(Rig.Pos("P_ForestStart"), Rig.Pos("P_ForestStartLook")),
                            "Lối mòn vòng vèo rồi đưa bạn trở lại cột đá đầu tiên."));
                    break;
                case Outcome.ForestDone:
                    forest.RightTurn(k, 3);
                    PlayShots(forest.MistLifts(), () => UI.Toast("Màn sương tan dần — cây cổ thụ có cầu thang xoắn hiện ra.", 5f));
                    break;
                case Outcome.FallGateClosed:
                    if (r.index == 1)
                    {
                        // bản 8, epilogue: shut again by hand — the fall stops, the reservoir runs down, the water system dries
                        night.FallGateAgain(false);
                        UI.Toast("Cửa xả trên vách đóng lại. Thác ngưng; bể nguồn cạn dần tới ngưỡng cửa cống, rồi kênh, guồng và rạch cạn theo. Lối sau thác lại đi được.", 7f);
                        break;
                    }
                    night.FallGate();
                    PlayShots(new List<Shot> { new Shot(Rig.FromBlender(29.0f, 18.4f, 5.2f), Rig.FromBlender(30.2f, 24.6f, 6.4f), 1.6f, 5.2f) },
                        () => UI.Toast("Thác ngưng chảy. Sau màn nước có bậc đá dẫn lên hốc đá. Bể nguồn không còn nước đổ vào: nó sẽ cạn dần, và nước trong kênh, guồng, rạch cạn theo.", 7f));
                    break;
                case Outcome.FallGateOpened:
                    night.FallGateAgain(true);
                    UI.Toast("Cửa xả trên vách mở. Thác đổ xuống bể nguồn; khi bể đầy lại, nước chảy về khắp khu đền.", 6f);
                    break;
                case Outcome.EyeLit:
                    night.EyeLit(k);
                    UI.Toast("Mắt đồng sáng lên (" + r.value + "/4).", 2.5f);
                    break;
                case Outcome.EyeWrong:
                    night.EyeWrong(k);
                    UI.Toast(s.Diff.mistakeCost == 0 ? "Chưa đến lượt mắt này — các mắt đã sáng vẫn giữ nguyên." : "Sai hướng — các mắt đồng tắt hết.", 3f);
                    break;
                case Outcome.EyesDone:
                    {
                        // bản 7: the door, the moon on the pool and the drain play as one sequence (the observatory and the
                        // ring stones are no longer puzzles; Rules already set their state)
                        night.EyeLit(k);
                        lamps.LightObservatory();
                        PlayShots(night.EyesDoneSequence(s), () =>
                        {
                            night.HideEyeBeams();
                            lamps.LightUnderground();
                            UI.Toast("Tiếp theo: xuống hầm bể chứa qua nắp hầm dưới đáy hồ thiêng (hồ đã cạn).", 8f);
                        });
                        break;
                    }
                case Outcome.SkyRead:
                    Sound.Play("success_soft", 0.9f);
                    UI.Toast("Đã đọc tọa độ chòm sao bằng thước sao: phương vị " + (r.value / 8) + ", độ cao " + (r.value % 8) + ". Ghi vào nhật ký.", 7f);
                    break;
                case Outcome.ConstellationSeen:
                    Sound.Play("star_chime", 0.6f, 1f + k * 0.04f);
                    UI.Toast("Chòm sao: " + Lexicon.PictName(Lexicon.PConst0 + k), 3f);
                    break;
                case Outcome.ArmillaryTurned: night.TurnArmillary(k, r.value); break;
                case Outcome.MoonOnPool:
                    night.TurnArmillary(k, r.value);
                    PlayShots(night.MoonSequence(), () => UI.Toast("Gương trăng quay xuống. Ánh trăng phủ lên mặt hồ — có chữ phản chiếu trên nước.", 6f));
                    break;
                case Outcome.RingTurned: night.TurnRing(k, r.value); break;
                case Outcome.PoolDrained:
                    night.TurnRing(k, r.value);
                    PlayShots(night.DrainSequence(), () => { lamps.LightUnderground(); UI.Toast("Hồ cạn dần. Nắp hầm dưới đáy hồ mở ra bậc thang xuống bể chứa.", 6f); });
                    break;
                case Outcome.LeverPulled:
                    cistern.PullLever(k, r.value == 1);
                    break;
                case Outcome.CampReached:
                    lamps.LightSurveyCamp();
                    UI.Toast("Trại cuối của đoàn khảo sát. Bạn thắp lại hai chiếc đèn bão họ bỏ lại.", 5.5f);
                    if (id == "I_Recorder") { Sound.PlayAt("recorder_click", at, 0.9f); UI.OpenStory(11, r.value == 1); }
                    break;
                case Outcome.ShortcutOpened:
                    cistern.ShortcutOpens();
                    UI.Toast("Thanh chắn nhấc lên. Cửa sắt mở ra cầu thang lên sân — một lối tắt.", 5f);
                    break;
                case Outcome.TabletsMissing: UI.Toast("Cửa đá có năm khe trống. Các phiến đá đã bị tháo ra.", 4f); break;
                case Outcome.TabletsWrong:
                    Sound.Play("fail_soft", 0.8f);
                    UI.Toast("Cửa không nhúc nhích. " + r.value + "/5 phiến nằm đúng chỗ.", 4f);
                    break;
                case Outcome.TabletDoorOpened:
                    if (r.value == 1) Sound.PlayAt("stone_click", at, 0.9f);
                    PlayShots(cistern.TabletDoorSequence(), () => UI.Toast(r.value == 1
                        ? "Mỗi phiến đá có số Lê Hạnh viết bằng phấn. Bạn lắp lại đúng thứ tự — cửa sáu phiến trượt vào vách. Phía sau là phòng bia."
                        : "Cửa sáu phiến trượt vào vách. Phía sau là phòng bia.", 6f));
                    break;
                case Outcome.SteleRoomEntered:
                    Sound.Stinger("stinger_mystery", 0.6f);
                    UI.Toast("Phòng bia: chân bia vỡ, thư của Lê Hạnh và tấm chăn của đoàn.", 5f);
                    break;
                case Outcome.Rested:
                    StartCoroutine(DawnSequence());
                    break;

                // ---------------------------------------------------------- chapter III
                case Outcome.FragmentFound:
                    cistern.DigProgress(r.value);
                    UI.Toast("Mảnh bia " + r.value + "/5.", 3f);
                    break;
                case Outcome.SteleRestored:
                    PlayShots(cistern.SteleRestoredSequence(), () => UI.Toast("Năm mảnh khớp lại. Bia Lời Hẹn đứng lên trên chân bia.", 5f));
                    break;
                case Outcome.SteleFaceRead:
                    Sound.Play("rubbing", 0.8f);
                    UI.Toast("Đã dập mặt bia: " + (k == 0 ? "mặt trước (nghi thức)" : k == 1 ? "mặt trái (bảng nấc gương)" : "mặt phải (bảng nấc gương)") + ".", 4f);
                    break;
                case Outcome.SteleBackPartial:
                    Sound.Play("rubbing", 0.8f);
                    UI.Toast("Đã chép mặt sau, nhưng mới hiểu " + r.value + "/24 chữ. Cần từ " + Puzzle.TrueEndingWords + " chữ đúng để đọc trọn — xem lại Từ điển.", 7f);
                    break;
                case Outcome.SteleBackRead:
                    Sound.Stinger("stinger_discovery", 0.9f);
                    UI.Toast("Mặt sau bia: \"Người đến sau · không đóng nước · mở · nước chảy về rừng phía Tây · lời hẹn\".", 9f);
                    break;
                case Outcome.AltarPassageOpened:
                    sanct.AltarOpens();
                    UI.Toast("Xích kéo bệ thờ dựng lên — cầu thang dẫn thẳng lên điện thờ.", 5f);
                    break;
                case Outcome.DawnMirrorTurned: sanct.TurnDawnMirror(k, r.value); break;
                case Outcome.SluiceEarly:
                    sanct.PullSluice(true);
                    UI.Toast(r.text, 4.5f);
                    break;
                case Outcome.SluiceOpened:
                    sanct.PullSluice(false);
                    // bản 8: the reservoir is dry since the fall was stopped — the star basin is fed from the sanctuary roof's
                    // rain cistern, full after last night's rain
                    UI.Toast(Puzzle.FallFlowing(s) ? "Nước dâng vào bể ngôi sao." : "Nước mưa đêm qua tích trong bể hứng trên mái điện thờ chảy xuống, dâng vào bể ngôi sao.", 5f);
                    break;
                case Outcome.RitualSegment:
                    sanct.SegmentLit(k);
                    Atmos.Follow(s, false);
                    UI.Toast("Một cánh sao bừng sáng (" + r.value + "/4). Trời sáng thêm.", 4f);
                    break;
                case Outcome.RitualDone:
                    sanct.SegmentLit(k);
                    sanct.BeginClimax();
                    StartCoroutine(EndingSequence(false));
                    break;
                case Outcome.TrueEnding:
                    StartCoroutine(EndingSequence(true));
                    break;

                // ---------------------------------------------------------- optional
                case Outcome.ShrinePartMoved: shrines.PartMoved(k, r.value / 16, r.value % 16); break;
                case Outcome.ShrineClosed: UI.Toast("Cơ quan chưa vận hành được lúc này.", 3f); break;
                case Outcome.BellStruck: shrines.Bell(k, r.value, false); break;
                case Outcome.BellReset: shrines.Bell(k, r.value, true); break;
                case Outcome.ShrineSolved:
                    {
                        int shrine = k;
                        if (id != null && id.StartsWith("I_Shrine4_")) shrines.Bell(4, Index(id), false);
                        if (id != null && id.StartsWith("I_Shrine7_")) shrines.Bell(7, Index(id), false);
                        if (id != null && id.StartsWith("I_Shrine") && Puzzle.ShrineKind[shrine] < 4) shrines.PartMoved(shrine, Index(id), s.shrinePos[Puzzle.ShrineOffset[shrine] + Index(id)]);
                        shrines.Solved(shrine);
                        Later(1.2f, () => UI.Toast("Đã giải " + Puzzle.ShrineNames[shrine] + (r.value >= 0 ? " · hiện vật: " + Puzzle.ArtifactNames[r.value] : "") + ".", 5f));
                        break;
                    }
                case Outcome.MotifPlayed:
                    shrines.Bell(4, r.value, false);
                    SecretToast(5);
                    break;
                case Outcome.SecretFound:
                    SecretToast(k);
                    SyncItems();                                   // a secret can uncover an artefact (the buried mask)
                    if (id != null && id.StartsWith("I_Ins_"))
                    {
                        // an optional line read for the first time (uv6, uv7): show the rubbing too
                        int ins = Lexicon.IndexOf(id.Substring(6));
                        if (ins >= 0) { Sound.PlayAt("rubbing", at, 0.8f); UI.OpenRubbing(ins, true); }
                    }
                    break;
                case Outcome.DictionaryGroup:
                    Sound.Play("group_confirm", 0.9f);
                    UI.Toast("Nhóm " + Lexicon.GroupNames[k] + " đã khóa: bốn chữ đều đúng (" + r.value + "/6 nhóm).", 4.5f);
                    break;
            }
            if (r.waterConnected) NetworkSolved();
            if (s.chapter != lastChapter) lastChapter = s.chapter;
        }

        string LockedText(string id)
        {
            if (id == null) return "Đã cố định.";
            if (id.StartsWith("I_Dial")) return "Cổng đã mở — các vòng đá được giữ nguyên.";
            if (id.StartsWith("I_Mirror")) return "Gương đã được chốt bằng chốt đồng; tia nắng đang tới bia mặt trời.";
            if (id.StartsWith("I_Turn") || id.StartsWith("I_Weir") || id == "I_Valve") return "Mạng kênh đã được chốt để giữ dòng nước tới guồng.";
            if (id.StartsWith("I_Socket")) return "Bộ truyền đang chạy — không tháo được bánh răng.";
            if (id.StartsWith("I_FinalValve")) return "Ba bánh van đã mở hết.";
            if (id.StartsWith("I_Armillary")) return "Quả cầu thiên văn đã chốt.";
            if (id.StartsWith("I_DawnMirror")) return "Gương bình minh đã chốt.";
            if (id.StartsWith("I_Shrine")) return "Điện thử thách này đã giải.";
            if (id == "I_Amber") return "Tấm kính hổ phách đã chốt.";
            return "Đã cố định.";
        }

        void SecretToast(int k)
        {
            Sound.Stinger("stinger_secret", 0.7f);
            UI.Toast("Bí mật: " + Puzzle.SecretNames[k] + " (" + State.SecretsFound + "/8).", 5.5f);
        }

        public void Sparkle(Vector3 at) { Sound.PlayAt("sparkle", at, 0.7f); UI.WorldSparkle(at); }

        // ================================================================== picker callbacks (UI)
        public void SetDial(int dial, int symbol)
        {
            var r = Rules.SetDial(State, dial, symbol);
            Present(r, "I_Dial" + dial);
            Commit();
        }

        public void SetValve(int notch)
        {
            var r = Rules.SetValve(State, notch);
            if (r.outcome == Outcome.ValveSet || r.outcome == Outcome.ValveOverflow)
            {
                Water.SetValve(notch, r.outcome == Outcome.ValveOverflow);
                Water.Refresh(State);
                if (r.text != null) UI.Toast(r.text, 4.5f);
                else if (notch < Puzzle.ValveTarget && notch > 0) UI.Toast("Nước chảy vào kênh, nhưng còn yếu.", 3f);
            }
            if (r.waterConnected) NetworkSolved();
            Commit();
        }

        public void InstallGear(int socket, int gear)
        {
            var r = Rules.InstallGear(State, socket, gear);
            if (r.outcome == Outcome.GearInstalled)
            {
                machine.InstallGear(socket, gear);
                int placed = Rules.InstalledCount(State);
                UI.Toast(placed < Puzzle.SocketCount ? "Bánh " + GearLabel(gear) + " vào " + Puzzle.SocketNames[socket].ToLowerInvariant() + " (" + placed + "/4)." : "Đủ bốn ổ. Kéo cần khởi động cạnh bảng truyền.", 4f);
            }
            Commit();
        }

        /// <summary>The stud chooser's "Tháo" button: takes the gear off one layer of the compound stud.</summary>
        public void RemoveGear(int socket)
        {
            var r = Rules.RemoveGear(State, socket);
            if (r.outcome == Outcome.GearRemoved)
            {
                machine.RemoveGear(socket);
                UI.Toast("Đã tháo bánh " + GearLabel(r.value) + " khỏi " + Puzzle.SocketNames[socket].ToLowerInvariant() + ", cất vào túi.", 3.5f);
            }
            Commit();
        }

        public void SetDrawer(int d0, int d1, int d2)
        {
            var r = Rules.SetDrawer(State, d0, d1, d2);
            machine.SetDrawer(new[] { d0, d1, d2 });
            if (r.outcome == Outcome.DrawerWrong) { Later(0.5f, () => machine.DrawerWrong()); UI.Toast("Ngăn kéo vẫn khóa.", 3f); }
            else if (r.outcome == Outcome.DrawerOpened)
            {
                machine.DrawerOpen();
                Later(1.4f, () => UI.Toast("Ngăn kéo trượt ra. Trong lòng ngăn kéo có một thấu kính bọc đồng.", 5f));
            }
            Commit();
        }

        public void AssignGlyph(int glyph, int word)
        {
            var r = Rules.AssignGlyph(State, glyph, word);
            if (r.outcome == Outcome.DictionaryGroup) Present(r, null);
            if (State.steleFaces[3] && !State.steleBackRead && Lexicon.CorrectCount(State) >= Puzzle.TrueEndingWords)
            {
                var b = Rules.ConfirmSteleBack(State);
                if (b.outcome != Outcome.None) Present(b, null);
            }
            Commit();
        }

        // ================================================================== AR / desk results
        public void ArRecordClue(bool phone)
        {
            if (Rules.RecordClue(State, phone))
            {
                Sound.Play("success_soft", 0.8f);
                UI.Toast("Đã chép mặt sau đĩa đá vào nhật ký. Mở Từ điển để dịch.", 6f);
            }
            Commit();
        }

        public void ArRead(string insId)
        {
            var r = Rules.ReadInscription(State, insId, true);
            if (r.outcome == Outcome.ReadInscription && r.value == 1) UI.Toast("Đã chép \"" + Lexicon.All[r.index].title + "\" vào nhật ký.", 4f);
            else if (r.outcome == Outcome.SecretFound) Present(r, null);
            Commit();
        }

        public void ArResult(Result r)
        {
            Present(r, null);
            Commit();
        }

        int arClosedFrame = -1;

        /// <summary>The AR / desk view closed. `used` = the scene was really placed (leaving the plane search does not count).</summary>
        public void ArFinished(int scene, bool phone, bool used)
        {
            arClosedFrame = Time.frameCount;
            if (used) Rules.MarkAr(State, scene, phone);
            Commit();
            OnPanelsClosed();
        }

        public void SetWorldCameraEnabled(bool on) { Player.Cam.enabled = on; }

        // ================================================================== timed mechanisms reported by views
        public void ConfirmLight()
        {
            if (!Rules.ConfirmLight(State)) return;
            Commit();
            PlayShots(lightView.SolvedSequence(), () => UI.Toast("Bia mặt trời bừng sáng. Cổng phía đông sân đã mở lối lên khu thủy công.", 6f));
        }

        public void RitualHeld(int stage)
        {
            var r = Rules.RitualSegment(State, stage);
            if (r.outcome == Outcome.None) return;
            Present(r, null);
            Commit();
        }

        public void RitualStageChanged(int stage)
        {
            if (State.chapter != 3 || State.ritualDone) return;
            Sound.Play("drum_turn", 0.5f);
            if (State.Diff.stageMarkers)
                UI.Toast(Puzzle.RitualTimed(State)
                    ? "Trống mặt trời quay tới nấc " + (stage + 1) + "."
                    : "Cánh sao đã sáng. Trống mặt trời quay tới nấc " + (stage + 1) + " — ánh sáng vào theo góc mới; chỉnh lại ba gương theo bảng nấc " + (stage + 1) + " trên bia." + (stage == Puzzle.RitualStages - 1 ? " Nấc cuối cần cả nước: mở cửa phai bể ngôi sao." : ""), 6f);
        }

        // ================================================================== network (I-6)
        void NetworkSolved()
        {
            Water.LockNetwork();
            Water.Refresh(State);
            networkShotPending = true;
            UI.Toast("Các đoạn kênh và tấm phai được chốt. Nước chia về guồng và bể lắng…", 5f);
        }

        void WaterArrivedAtWheel()
        {
            if (!networkShotPending) return;
            if (!Playing) return;                               // back at the title menu: no cinematic over it
            PlayShots(new List<Shot> { new Shot(Rig.FromBlender(22.2f, 9.6f, 4.4f), Rig.FromBlender(18.4f, 13.0f, 1.8f), 1.6f, 3.4f, () => Sound.Stinger("stinger_discovery", 0.7f)) },
                () => UI.Toast("Guồng nước quay! Trục guồng dẫn vào bảng truyền trong xưởng.", 5f));
        }

        void BasinPours()
        {
            if (!State.basinFilled) return;
            networkShotPending = false;
            Water.BucketDrop();
            if (!Playing) return;
            PlayShots(new List<Shot> { new Shot(Rig.FromBlender(19.6f, 6.0f, 3.8f), Rig.Pos("A_WorkshopDoor") + Vector3.up * 1.2f, 1.4f, 5.4f) },
                () => UI.Toast("Bể lắng tràn sang gàu đối trọng — cửa xưởng cơ khí nâng lên.", 5f));
        }

        void PoolFull()
        {
            Atmos.RefreshReflections();
        }

        // ================================================================== chapter changes
        IEnumerator DuskSequence()
        {
            InSequence = true;
            UI.SetHUDVisible(false);
            Player.ControlsEnabled = false;
            Player.ClearFocus();
            bool done = false;
            Cameras.PlayShots(sanct.ReleaseSequence(), () => done = true, false);
            float t = 0f;
            // the sun sets while the water travels; the flames catch when it reaches the pool
            Atmos.GoTo(SkyPhase.Sunset, 9f);
            Sound.SetMusic(MusicState.Dusk);
            while (!done && t < 30f) { t += Time.deltaTime; yield return null; }
            Atmos.GoTo(SkyPhase.Night, 9f);
            lamps.IgniteCascade(5f);
            Sound.Stinger("stinger_dusk", 0.8f);
            done = false;
            Cameras.PlayShots(new List<Shot> { new Shot(Rig.FromBlender(-6.0f, -14.5f, 4.2f), Rig.FromBlender(0f, 8f, 3.0f), 2.6f, 8.5f) }, () => done = true, false);
            yield return WaitDone(() => done, 40f);
            UI.Fade(1f, 1.2f);
            yield return new WaitForSecondsRealtime(1.3f);
            SyncAll(true);
            Sound.Night = true;
            Sound.SetMusic(MusicState.Night);
            // bản 7: what chapter I achieved and what the night is for, told on two story pages over the night court
            yield return StoryPagesOnBlack(StoryPages.Dusk(State), "Vào chương II");
            UI.ChapterCard(2);
            yield return new WaitForSecondsRealtime(0.4f);
            Cameras.EnterPlayer(false);
            UI.Fade(0f, 1.4f);
            InSequence = false;
            Player.ControlsEnabled = true;
            UI.SetHUDVisible(true);
            Commit();
            UI.Toast(State.flashlight ? "Đêm đã xuống khu di tích. Theo nhật ký, thấu kính hội tụ của Đinh Vũ nằm trong ngăn kéo khóa số ở xưởng cơ khí."
                                      : "Đêm đã xuống. Quay về trại lấy đèn pin.", 7f);
        }

        IEnumerator DawnSequence()
        {
            InSequence = true;
            UI.SetHUDVisible(false);
            Player.ControlsEnabled = false;
            Player.ClearFocus();
            UI.Fade(1f, 1.6f);
            Sound.SetMusic(MusicState.None);
            yield return new WaitForSecondsRealtime(1.8f);
            UI.Caption("Bạn nằm xuống tấm chăn của đoàn khảo sát. Tiếng nước dưới hầm xa dần…", 4.5f);
            yield return new WaitForSecondsRealtime(4.6f);
            SyncAll(true);
            TeleportToCheckpoint();
            Sound.Night = false;
            Sound.Dawn = true;
            Sound.SetMusic(MusicState.Dawn);
            // first light in the sanctuary: the restored machine turns the sun drum, and its cords lift the cloths that
            // covered the three dawn mirrors since the keepers left
            sanct.CoverMirrors();
            // bản 7: what the night under the court revealed, and what the dawn asks for
            yield return StoryPagesOnBlack(StoryPages.Dawn(State), "Tiếp tục");
            Vector3 star = Rig.Pos("P_StarCentre");
            Vector3 mid = Rig.Pos("I_DawnMirror1", star + Vector3.forward);
            Vector3 up = Rig.BlenderDir(0, 0, 1).normalized;
            Vector3 away = star - mid;
            away.y = 0f;
            if (away.sqrMagnitude < 1e-4f) away = Vector3.forward;
            away.Normalize();
            var shots = new List<Shot>
            {
                new Shot(star + away * 3.2f + up * 1.7f, mid + up * 0.6f, 0.01f, 3.2f, () => { UI.Fade(0f, 1.6f); UI.ChapterCard(3); }),
                new Shot(star + away * 2.4f + up * 1.4f, mid + up * 0.5f, 3.0f, 3.6f, () => sanct.UncoverMirrors()),
                new Shot(star + up * 1.5f, Rig.Pos("A_SunDrum", star + up * 6f), 2.4f, 2.6f, () =>
                {
                    Sound.PlayAt("sun_drum", Rig.Pos("A_SunDrum", star), 0.9f, 1f, 50f);
                    UI.Fade(1f, 1.4f);
                }),
            };
            bool done = false;
            Cameras.PlayShots(shots, () => done = true, false);
            yield return WaitDone(() => done, 30f);
            sanct.UncoverMirrors();                      // safe twice; a cut-short cinematic still leaves the mirrors free
            Cameras.EnterPlayer(false);
            yield return new WaitForSecondsRealtime(0.2f);
            UI.Fade(0f, 1.6f);
            InSequence = false;
            Player.ControlsEnabled = true;
            UI.SetHUDVisible(true);
            Commit();
            UI.Toast("Rạng sáng. Theo sơ đồ của Lê Hạnh, các mảnh bia vùi ở buồng sập phía đông.", 7f);
        }

        /// <summary>Story pages over a black screen inside a sequence; the screen is black again when they close.</summary>
        IEnumerator StoryPagesOnBlack(StoryPage[] pages, string finalLabel)
        {
            bool read = false;
            UI.PlayPages(pages, finalLabel, () => read = true);
            yield return null;
            while (!read && UI.StoryRunning) yield return null;
            UI.FadeInstant(1f);
        }

        /// <summary>Waits for a cinematic's end, at most `limit` real seconds (a lost callback can never hang the game).</summary>
        static IEnumerator WaitDone(System.Func<bool> done, float limit)
        {
            float t0 = Time.realtimeSinceStartup;
            while (!done() && Time.realtimeSinceStartup - t0 < limit) yield return null;
        }

        IEnumerator EndingSequence(bool trueEnding)
        {
            InSequence = true;
            State.resultsShown = false;                  // this ending's card is still to come (also after a quit)
            UI.SetHUDVisible(false);
            Player.ControlsEnabled = false;
            Player.ClearFocus();
            PlayerPrefs.SetInt("aster_ending", Mathf.Max(PlayerPrefs.GetInt("aster_ending", 0), trueEnding ? 2 : 1));
            PlayerPrefs.Save();
            bool done = false;
            var shots = trueEnding ? night.ForestSluiceSequence() : sanct.RitualDoneSequence();
            if (!trueEnding) Atmos.GoTo(SkyPhase.Morning, 18f);
            Sound.SetMusic(MusicState.Ending);
            shots.Add(new Shot(Rig.Pos("P_EndCam"), Rig.Pos("P_EndLook"), 3.2f, trueEnding ? 7f : 9f));
            Cameras.PlayShots(shots, () => done = true, false);
            yield return WaitDone(() => done, 90f);
            UI.Fade(1f, 1.5f);
            yield return new WaitForSecondsRealtime(1.6f);
            SyncAll(true);
            UI.Caption(trueEnding ? "Nước trở về rừng phía Tây. Ở bìa rừng, ba bóng người vẫy tay — lời hẹn đã được giữ."
                                  : "Ánh bình minh gặp nước trong bể ngôi sao. Khu đền Aster thức dậy sau nhiều trăm năm.", 6f);
            yield return new WaitForSecondsRealtime(6.2f);
            yield return StoryPagesOnBlack(StoryPages.Ending(State, trueEnding), "Tiếp tục");
            Cameras.EnterPlayer(false);
            UI.Fade(0f, 1.6f);
            InSequence = false;
            Player.ControlsEnabled = true;
            Sound.SetMusic(MusicState.Restored);
            Commit();
            resultsPending = true;
            if (!trueEnding && State.steleBackRead) Later(12f, () => UI.Toast("Mặt sau bia nhờ người đến sau trả nước về rừng. Cửa xả cuối ở vườn tây vẫn còn đóng.", 7f));
        }

        public void SetEpilogueNight(bool nightOn)
        {
            Rules.SetEpilogueNight(State, nightOn);
            Atmos.Follow(State, false);
            Sound.Night = State.Night;
            Sound.Dawn = State.chapter >= 4 && !State.epilogueNight;
            lamps.Sync(State, false);
            Glyphs.Sync(State, false);
            Commit();
        }

        // ================================================================== torch
        public void ToggleTorch()
        {
            if (!State.flashlight) return;
            if (!State.torchOn && State.Diff.batterySeconds > 0f && State.battery == 0f)
            {
                UI.Toast("Đèn pin hết điện — giữ R (hoặc nút tay quay) để sạc.", 3.5f);
                Sound.Play("torch_dead", 0.7f);
                return;
            }
            State.torchOn = !State.torchOn;
            if (State.torchOn && State.battery < 0f) State.battery = State.Diff.batterySeconds > 0f ? State.Diff.batterySeconds : -1f;
            Sound.Play("flashlight_click", 0.6f);
            UI.UpdateHUD(State);
        }

        public void CycleLens()
        {
            if (!State.flashlight) return;
            int before = State.lens;
            int l = Rules.CycleLens(State);
            if (l == before) { if (!State.focusLens) UI.Toast("Chưa có thấu kính nào khác.", 2.5f); return; }
            Torch.LensChanged();
            UI.Toast(l == 0 ? "Thấu kính thường" : l == 1 ? "Thấu kính hội tụ" : "Thấu kính tím", 1.8f);
            UI.UpdateHUD(State);
        }

        /// <summary>Puts a lens the player owns on the torch (0 thường, 1 hội tụ, 2 tím) — from the satchel.</summary>
        public void SetLens(int l)
        {
            if (!State.flashlight || l == State.lens) return;
            if ((l == 1 && !State.focusLens) || (l == 2 && !State.uvLens)) return;
            State.lens = Mathf.Clamp(l, 0, 2);
            Torch.LensChanged();
            Sound.Play("flashlight_click", 0.5f, 1.2f);
            UI.UpdateHUD(State);
            Commit();
        }

        // ================================================================== timed holds shown on the HUD
        /// <summary>0..1: how long the amber beam has rested on the sun stele (temple of light).</summary>
        public float LightSteady { get { return lightView != null && State != null && !State.lightSolved ? Mathf.Clamp01(lightView.Steady / Puzzle.LightHoldSeconds) : 0f; } }
        /// <summary>0..1: how long the dawn light has rested on the star basin in the current drum stage.</summary>
        public float RitualHold { get { return sanct != null ? Mathf.Clamp01(sanct.Hold / Puzzle.LightHoldSeconds) : 0f; } }
        public int RitualMirrorsOnTarget { get { return sanct != null ? sanct.OnTarget : 0; } }

        // ================================================================== cinematics
        void PlayShots(List<Shot> shots, System.Action done)
        {
            // never on top of the AR view or another cinematic: wait for the view to be free (Update starts it)
            if (Ar.IsOpen || Cameras.Busy || InSequence)
            {
                deferredShots.Add(new KeyValuePair<List<Shot>, System.Action>(shots, done));
                return;
            }
            UI.SetHUDVisible(false);
            Player.ControlsEnabled = false;
            Player.ClearFocus();
            Commit();
            Cameras.PlayShots(shots, () =>
            {
                Player.ControlsEnabled = true;
                UI.SetHUDVisible(true);
                UI.UpdateHUD(State);
                if (done != null) done();
            });
        }

        void Later(float seconds, System.Action a) { StartCoroutine(LaterCo(seconds, a)); }

        IEnumerator LaterCo(float seconds, System.Action a)
        {
            yield return new WaitForSeconds(seconds);
            if (a != null) a();
        }

        // ================================================================== hints & settings
        public void RequestHint()
        {
            if (!Playing || State == null) return;
            var h = Guide.RequestHint(State);
            UI.ShowHint(h);
            Commit();
        }

        public void ChangeDifficulty(Mode m)
        {
            if (!Difficulty.CanChange(State, m)) return;
            State.difficulty = (int)m;
            Atmos.Follow(State, false);
            Commit();
            UI.Toast("Đã chuyển sang chế độ " + Difficulty.Get(m).name + ".", 3f);
        }

        public void ApplySettings()
        {
            var g = Settings;
            if (Sound != null)
            {
                Sound.Master = g.master;
                Sound.Music = g.music;
                Sound.Effects = g.effects;
                Sound.Ambience = g.ambience;
            }
            InputHub.Sensitivity = g.look;
            InputHub.InvertY = g.invertY;
            if (Player != null)
            {
                Player.HeadBob = g.headBob;
                Player.Cam.fieldOfView = g.fov;
            }
            if (Atmos != null) Atmos.ApplyQuality(g.quality, Player != null ? Player.Cam : null);
        }
    }
}
