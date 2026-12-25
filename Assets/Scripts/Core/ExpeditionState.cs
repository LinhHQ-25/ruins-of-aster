// Ruins of Aster — single source of truth for progress (pure C#, no UnityEngine dependency).
// Everything visible in the world (doors, water, gears, time of day, UI, audio) is derived from this object.
// Only arrays of primitives are used so that UnityEngine.JsonUtility can serialise it.
using System;

namespace Aster.Core
{
    [Serializable]
    public class ExpeditionState
    {
        public const int CurrentVersion = 3;
        public const int AncientMark = 4;   // dial value for the initial carved mark
        public const int MaxCheckpoint = 11;

        public int version = CurrentVersion;

        // ---------------------------------------------------------------- run
        public int chapter = 1;             // 1 Ánh sáng (chiều) · 2 Bóng tối (đêm) · 3 Bình minh · 4 phần kết (tự do)
        public int difficulty = (int)Mode.Archaeologist;
        public int seed;                    // 0 = canonical answers
        public int pickerOrder;             // per journey: shuffles the order the four symbols are offered in (0 = not drawn yet)
        public bool newGamePlus;
        public int ending;                  // 0 none · 1 normal · 2 true
        public bool resultsShown;           // the results card of the ending has been shown (survives a quit mid-ending)
        public bool epilogueNight;          // after the ending the player picks day or night
        public int checkpoint;              // 0..11, see Guide.CheckpointNames
        public float seconds;               // play time (also the clock for every timed mechanism)
        public int hints;                   // hint requests (all tiers)
        public int[] hintsByTier = new int[3];
        public int hintStage = -1, hintTier;
        public float hintReadyAt;           // play time when the next tier may be shown
        public int tutorialMask;
        public int arMask, deskMask;        // AR scenes done on the phone / on the virtual desk (bit = scene 1..5, 6 showcase)
        public string playerNotes = "";     // the player's own notes (journal, Nhiệm vụ tab)

        // ---------------------------------------------------------------- tools
        public bool journal, flashlight, rubKit, disc;
        public bool clue, backSeen, arUsed; // disc back observed (AR or desk)
        public float battery = -1f;         // seconds of light left (-1 = full on first use)
        public int lens;                    // 0 thường · 1 hội tụ · 2 tím
        public bool torchOn;
        public bool focusLens, uvLens, starRule, dioramaCopy;

        // ---------------------------------------------------------------- lexicon
        public int[] lexiconPerm = new int[0];      // empty = identity
        public int[] dict = Filled(Lexicon.Words, -1);
        public bool[] groupDone = new bool[Lexicon.Groups];
        public bool[] wordKnown = new bool[Lexicon.Words + Lexicon.Decoys];
        public bool[] glyphSeen = new bool[Lexicon.Words + Lexicon.Digits];
        public int[] glyphSightings = new int[Lexicon.Words];
        public bool[] rubbed = new bool[Lexicon.All.Count];
        public int[] glyphHints = new int[0];       // glyphs whose meaning a tier-2 hint revealed

        // ---------------------------------------------------------------- I-3 gate
        public int[] dials = { AncientMark, AncientMark, AncientMark };
        public bool gateOpen;
        public int gateFails;
        public float gateLockUntil;

        // ---------------------------------------------------------------- I-4 temple of light
        public bool shutterOpen, amber, lightSolved;
        public int[] mirrors = new int[Puzzle.Mirrors];

        // ---------------------------------------------------------------- I-5 / I-6 waterworks
        public bool handle, handleInstalled;
        public int valveNotch;              // 0..7
        public bool reservoirLow;           // emptied by an overflow, refills once the notch is back to ≤ 4
        public float refillAt;              // play time at which the refill completes (0 = not refilling)
        public int[] turns = (int[])Puzzle.TurnInitial.Clone();
        public int[] weirs = { 0, 0 };
        public bool waterReachedWheel;      // latched with basinFilled: the network locks
        public bool basinFilled;            // the settling basin's counterweight opened the workshop door

        // ---------------------------------------------------------------- I-7 gear train
        public bool[] gearsHave = new bool[Puzzle.GearCount];
        public int[] sockets = { -1, -1, -1, -1 };
        public bool machineRunning;
        public int machineFails;

        // ---------------------------------------------------------------- I-8 / I-9 sanctuary
        public bool dioramaRead;
        public int finalStep;               // main valves opened in the right order so far
        public bool poolFilled;

        // ---------------------------------------------------------------- chapter II
        public int[] drawer = { 0, 0, 0 };
        public bool drawerOpen;
        public float[] lumenAt = FilledF(Puzzle.LumenStones, -1e6f);
        public bool lumenDone;              // the postern in the west wall is open
        public int forestStep;              // correct junctions in a row (0..3)
        public bool forestDone;
        public int maiMarks;                // bit k = Mai's UV paint mark k seen
        public bool bannerLifted;
        public bool fallStopped;            // the gate above the waterfall is shut: the fall stops, the stair shows
        public bool fallReopened;           // bản 8: the gate is open again (the site restored): the fall runs and feeds the
                                            // reservoir; in the epilogue the explorer can shut / open it at will
        public int eyesProgress;
        public bool eyesDone;
        public int[] armillary = { 0, 0 };
        public bool skyRead;                // AR-3: coordinates read with the star rule
        public int constellationsSeen;      // bit mask of the 8 constellations found in AR-3
        public bool moonOnPool;
        public int[] ring = new int[Puzzle.RingStones];
        public bool poolDrained;
        public bool[] cisternLevers = new bool[2];
        public bool shortcutOpen;           // iron door between the survey camp and the court stair
        public bool surveyCamp;
        public bool tablets;                // the six tablets catalogued in the camp crate
        public bool tabletDoorOpen;
        public int tabletTries;
        public bool steleRoom;
        public bool rested;

        // ---------------------------------------------------------------- chapter III
        public float ritualClock0 = -1f;    // play time at which the sun drum started turning
        public bool[] fragments = new bool[Puzzle.Fragments];
        public bool steleRestored;
        public bool[] steleFaces = new bool[4];
        public bool steleBackRead;          // read in full (dictionary ≥ 22 correct)
        public bool altarPassage;           // the stair from the stele room up into the sanctuary
        public int[] dawnMirrors = new int[Puzzle.DawnMirrors];
        public bool[] ritualLit = new bool[Puzzle.RitualStages];
        public float sluiceOpenedAt = -1f;
        public bool ritualDone;
        public bool forestSluice;

        // ---------------------------------------------------------------- optional
        public int[] shrinePos = new int[Puzzle.ShrinePosCount];
        public bool[] shrineDone = new bool[Puzzle.Shrines];
        public float[] shrineStart = FilledF(Puzzle.Shrines, -1f);
        public float[] shrineBest = new float[Puzzle.Shrines];
        public int bellProgress, motifProgress;
        public bool[] artifacts = new bool[Puzzle.Artifacts];
        public bool[] sealHalves = new bool[2];
        public bool[] stories = new bool[Story.Count];
        public bool[] secrets = new bool[Puzzle.Secrets];
        public bool[] mapSeen = new bool[Guide.MapCells];

        // ---------------------------------------------------------------- construction
        public static ExpeditionState NewGame()
        {
            return new ExpeditionState();
        }

        public static ExpeditionState NewGame(Mode mode, int seed, bool newGamePlus)
        {
            var s = new ExpeditionState { difficulty = (int)mode, seed = seed, newGamePlus = newGamePlus };
            if (newGamePlus) s.lexiconPerm = Lexicon.RandomPermutation(seed);
            if (Difficulty.Get(mode).decoyWords) for (int d = 0; d < Lexicon.Decoys; d++) s.wordKnown[Lexicon.Words + d] = true;
            return s;
        }

        static int[] Filled(int n, int v) { var a = new int[n]; for (int i = 0; i < n; i++) a[i] = v; return a; }
        static float[] FilledF(int n, float v) { var a = new float[n]; for (int i = 0; i < n; i++) a[i] = v; return a; }

        // ---------------------------------------------------------------- derived
        public Difficulty Diff { get { return Difficulty.Of(this); } }
        public bool Finished { get { return ending > 0; } }
        public bool Night { get { return chapter == 2 || (chapter >= 4 && epilogueNight); } }
        public bool Dawn { get { return chapter == 3; } }

        public bool Valid()
        {
            return version == CurrentVersion && chapter >= 1 && chapter <= 4 && checkpoint >= 0 && checkpoint <= MaxCheckpoint
                && InRange(dials, 3, 0, 4) && InRange(mirrors, Puzzle.Mirrors, 0, 7) && InRange(turns, Puzzle.Turntables, 0, 3)
                && InRange(weirs, 2, 0, Puzzle.WeirSteps - 1) && InRange(sockets, Puzzle.SocketCount, -1, Puzzle.GearCount - 1)
                && InRange(drawer, 3, 0, 7) && InRange(armillary, 2, 0, 7) && InRange(ring, Puzzle.RingStones, 0, 7)
                && InRange(dawnMirrors, Puzzle.DawnMirrors, 0, 7) && InRange(dict, Lexicon.Words, -1, Lexicon.Words + Lexicon.Decoys - 1)
                && Len(gearsHave, Puzzle.GearCount) && Len(groupDone, Lexicon.Groups) && Len(wordKnown, Lexicon.Words + Lexicon.Decoys)
                && Len(rubbed, Lexicon.All.Count) && Len(stories, Story.Count) && Len(artifacts, Puzzle.Artifacts)
                && Len(secrets, Puzzle.Secrets) && Len(fragments, Puzzle.Fragments) && Len(ritualLit, Puzzle.RitualStages)
                && seconds >= 0 && valveNotch >= 0 && valveNotch <= 7;
        }

        static bool InRange(int[] a, int n, int min, int max)
        {
            if (a == null || a.Length != n) return false;
            foreach (int v in a) if (v < min || v > max) return false;
            return true;
        }

        static bool Len(bool[] a, int n) { return a != null && a.Length == n; }

        public static int Count(bool[] a) { int n = 0; if (a != null) foreach (bool b in a) if (b) n++; return n; }

        public int StoriesFound { get { return Count(stories); } }
        public int ArtifactsFound { get { return Count(artifacts); } }
        public int SecretsFound { get { return Count(secrets); } }
        public int ShrinesDone { get { return Count(shrineDone); } }
        public int GearsCarried { get { int n = 0; for (int g = 0; g < Puzzle.GearCount; g++) if (gearsHave[g] && SocketOf(g) < 0) n++; return n; } }

        public int SocketOf(int gear)
        {
            for (int k = 0; k < sockets.Length; k++) if (sockets[k] == gear) return k;
            return -1;
        }

        /// <summary>Main-path puzzles solved (of 22), for the results screen.</summary>
        public int PuzzlesSolved
        {
            get
            {
                bool[] p =
                {
                    journal && rubKit && rubbed[Lexicon.IndexOf("rub_board")], clue, gateOpen, lightSolved,
                    valveNotch == Puzzle.ValveTarget || waterReachedWheel, waterReachedWheel && basinFilled, machineRunning,
                    dioramaRead, poolFilled,
                    drawerOpen, lumenDone, forestDone && uvLens, Lexicon.UvMainRead(this) >= 6, eyesDone, moonOnPool, poolDrained,
                    surveyCamp, tabletDoorOpen,
                    steleRestored, steleFaces[0] && steleFaces[1] && steleFaces[2], ritualDone, forestSluice,
                };
                return Count(p);
            }
        }

        public ExpeditionState Clone()
        {
            var c = (ExpeditionState)MemberwiseClone();
            foreach (var f in typeof(ExpeditionState).GetFields())
            {
                var v = f.GetValue(this) as Array;
                if (v != null) f.SetValue(c, v.Clone());
            }
            return c;
        }
    }

    // ==================================================================== older save formats (migration only)

    /// <summary>Save format of the first release (version 1).</summary>
    [Serializable]
    public class LegacyStateV1
    {
        public int version = 1, checkpoint, hints;
        public float seconds;
        public bool journal, flashlight, disc, clue, arUsed, gate, shutter, light, handle, valve, water, machine, finished;
        public int[] rings = { 4, 4, 4 }, mirrors = { 0, 0 }, channels = { 0, 0, 0 };
        public bool[] gears = new bool[3], installed = new bool[3], notes = new bool[3];
    }

    /// <summary>Save format of the second release (version 2: one chapter, three gears, three turntables).</summary>
    [Serializable]
    public class LegacyStateV2
    {
        public int version = 2, checkpoint, hints;
        public float seconds;
        public bool journal, flashlight, disc, clue, arUsed, backSeen;
        public int[] dials = { 4, 4, 4 };
        public bool gateOpen, shutterOpen, lightSolved;
        public int[] mirrors = { 0, 0 };
        public bool handle, handleInstalled, valveOpen;
        public int[] turns = { 1, 0, 2 };
        public bool waterReachedWheel;
        public bool[] gears = new bool[3], installed = new bool[3];
        public bool machineRunning, finished;
        public bool[] notes = new bool[3];
        public int hintStage = -1, hintTier, tutorialMask;
    }

    [Serializable]
    public class SaveVersionProbe
    {
        public int version;
    }

    public static class StateMigration
    {
        /// <summary>Version 1 → 2 → 3, keeping every finished step.</summary>
        public static ExpeditionState FromV1(LegacyStateV1 o)
        {
            var v2 = new LegacyStateV2
            {
                checkpoint = o.checkpoint <= 0 ? 0 : o.checkpoint == 1 ? 1 : o.checkpoint == 2 ? 2 : 4,
                hints = Math.Max(0, o.hints), seconds = Math.Max(0f, o.seconds),
                journal = o.journal, flashlight = o.flashlight, disc = o.disc, clue = o.clue, backSeen = o.clue, arUsed = o.arUsed,
                gateOpen = o.gate, shutterOpen = o.shutter || o.light, lightSolved = o.light,
                handle = o.handle || o.valve, handleInstalled = o.valve, valveOpen = o.valve,
                waterReachedWheel = o.water, machineRunning = o.machine, finished = o.finished,
            };
            if (o.rings != null && o.rings.Length == 3) for (int i = 0; i < 3; i++) v2.dials[i] = Clamp(o.rings[i], 0, 4);
            for (int i = 0; i < 3; i++)
            {
                v2.installed[i] = Get(o.installed, i);
                v2.gears[i] = Get(o.gears, i) || v2.installed[i];
                v2.notes[i] = Get(o.notes, i);
            }
            return FromV2(v2);
        }

        /// <summary>Version 2 (single chapter) → 3. Solved mechanisms stay solved; the new steps that sit between them are
        /// marked done so a returning player is never sent back. A finished v2 run starts chapter II at dusk.</summary>
        public static ExpeditionState FromV2(LegacyStateV2 o)
        {
            var s = ExpeditionState.NewGame();
            s.hints = Math.Max(0, o.hints);
            s.seconds = Math.Max(0f, o.seconds);
            s.tutorialMask = o.tutorialMask;
            s.journal = o.journal;
            s.flashlight = o.flashlight;
            s.rubKit = o.journal;                       // the kit lay beside the journal
            s.disc = o.disc;
            s.clue = o.clue || o.backSeen;
            s.backSeen = s.clue;
            s.arUsed = o.arUsed;
            if (o.dials != null && o.dials.Length == 3) for (int i = 0; i < 3; i++) s.dials[i] = Clamp(o.dials[i], 0, 4);
            s.gateOpen = o.gateOpen;
            s.shutterOpen = o.shutterOpen;
            s.lightSolved = o.lightSolved;
            if (o.mirrors != null) for (int i = 0; i < Math.Min(2, o.mirrors.Length); i++) s.mirrors[i] = ((o.mirrors[i] % 8) + 8) % 8;
            s.handle = o.handle;
            s.handleInstalled = o.handleInstalled;
            if (o.valveOpen) s.valveNotch = Puzzle.ValveTarget;
            if (o.turns != null) for (int i = 0; i < Math.Min(3, o.turns.Length); i++) s.turns[i] = ((o.turns[i] % 4) + 4) % 4;
            s.waterReachedWheel = s.basinFilled = o.waterReachedWheel;
            // v2 gears 0/1/2 were the 24/16/12-tooth gears
            int[] map = { 3, 1, 0 };
            for (int i = 0; i < 3; i++) if (Get(o.gears, i) || Get(o.installed, i)) s.gearsHave[map[i]] = true;
            s.machineRunning = o.machineRunning;
            if (o.notes != null) for (int i = 0; i < Math.Min(3, o.notes.Length); i++) s.stories[i] = o.notes[i];
            if (o.finished) { s.poolFilled = true; s.dioramaRead = true; s.finalStep = Puzzle.MainValves; s.chapter = 2; }
            s.checkpoint = Clamp(o.checkpoint, 0, 4);
            if (o.finished) s.checkpoint = 5;
            Repair(s);
            return s;
        }

        /// <summary>Make a state internally consistent (never trust a save blindly). Later steps imply earlier ones.</summary>
        public static void Repair(ExpeditionState s)
        {
            // ---- shapes
            s.hintsByTier = Size(s.hintsByTier, 3, 0);
            s.lexiconPerm = s.lexiconPerm == null ? new int[0] : s.lexiconPerm;
            if (s.lexiconPerm.Length != 0 && !Lexicon.ValidPermutation(s.lexiconPerm)) s.lexiconPerm = new int[0];
            s.dict = Size(s.dict, Lexicon.Words, -1);
            s.groupDone = SizeB(s.groupDone, Lexicon.Groups);
            s.wordKnown = SizeB(s.wordKnown, Lexicon.Words + Lexicon.Decoys);
            s.glyphSeen = SizeB(s.glyphSeen, Lexicon.Words + Lexicon.Digits);
            s.glyphSightings = Size(s.glyphSightings, Lexicon.Words, 0);
            s.rubbed = SizeB(s.rubbed, Lexicon.All.Count);
            s.glyphHints = s.glyphHints ?? new int[0];
            s.dials = Size(s.dials, 3, ExpeditionState.AncientMark);
            s.mirrors = Size(s.mirrors, Puzzle.Mirrors, 0);
            s.turns = s.turns == null || s.turns.Length != Puzzle.Turntables ? Extend(s.turns, Puzzle.TurnInitial) : s.turns;
            s.weirs = Size(s.weirs, 2, 0);
            s.gearsHave = SizeB(s.gearsHave, Puzzle.GearCount);
            s.sockets = Size(s.sockets, Puzzle.SocketCount, -1);
            s.drawer = Size(s.drawer, 3, 0);
            s.lumenAt = SizeF(s.lumenAt, Puzzle.LumenStones, -1e6f);
            s.armillary = Size(s.armillary, 2, 0);
            s.ring = Size(s.ring, Puzzle.RingStones, 0);
            s.cisternLevers = SizeB(s.cisternLevers, 2);
            s.fragments = SizeB(s.fragments, Puzzle.Fragments);
            s.steleFaces = SizeB(s.steleFaces, 4);
            s.dawnMirrors = Size(s.dawnMirrors, Puzzle.DawnMirrors, 0);
            s.ritualLit = SizeB(s.ritualLit, Puzzle.RitualStages);
            s.shrinePos = Size(s.shrinePos, Puzzle.ShrinePosCount, 0);
            s.shrineDone = SizeB(s.shrineDone, Puzzle.Shrines);
            s.shrineStart = SizeF(s.shrineStart, Puzzle.Shrines, -1f);
            s.shrineBest = SizeF(s.shrineBest, Puzzle.Shrines, 0f);
            s.artifacts = SizeB(s.artifacts, Puzzle.Artifacts);
            s.sealHalves = SizeB(s.sealHalves, 2);
            s.stories = SizeB(s.stories, Story.Count);
            s.secrets = SizeB(s.secrets, Puzzle.Secrets);
            s.mapSeen = SizeB(s.mapSeen, Guide.MapCells);
            if (s.playerNotes == null) s.playerNotes = "";

            // ---- ranges
            s.difficulty = Clamp(s.difficulty, 0, 2);
            s.chapter = Clamp(s.chapter, 1, 4);
            s.ending = Clamp(s.ending, 0, 2);
            s.lens = Clamp(s.lens, 0, 2);
            s.valveNotch = Clamp(s.valveNotch, 0, 7);
            s.finalStep = Clamp(s.finalStep, 0, Puzzle.MainValves);
            s.forestStep = Clamp(s.forestStep, 0, 3);
            s.eyesProgress = Clamp(s.eyesProgress, 0, Puzzle.Eyes);
            if (s.seconds < 0 || float.IsNaN(s.seconds)) s.seconds = 0;
            for (int i = 0; i < 3; i++) s.dials[i] = Clamp(s.dials[i], 0, 4);
            for (int i = 0; i < s.mirrors.Length; i++) s.mirrors[i] = Wrap(s.mirrors[i], Puzzle.MirrorSteps);
            for (int i = 0; i < s.turns.Length; i++) s.turns[i] = Wrap(s.turns[i], 4);
            for (int i = 0; i < 2; i++) s.weirs[i] = Clamp(s.weirs[i], 0, Puzzle.WeirSteps - 1);
            for (int i = 0; i < 3; i++) s.drawer[i] = Wrap(s.drawer[i], 8);
            for (int i = 0; i < 2; i++) s.armillary[i] = Wrap(s.armillary[i], 8);
            for (int i = 0; i < s.ring.Length; i++) s.ring[i] = Wrap(s.ring[i], 8);
            for (int i = 0; i < s.dawnMirrors.Length; i++) s.dawnMirrors[i] = Wrap(s.dawnMirrors[i], Puzzle.DawnSteps);
            for (int g = 0; g < Lexicon.Words; g++)
                if (s.dict[g] < -1 || s.dict[g] >= Lexicon.Words + Lexicon.Decoys) s.dict[g] = -1;
            // a gear sits in at most one socket, and only if it was picked up
            for (int k = 0; k < Puzzle.SocketCount; k++)
            {
                int g = s.sockets[k];
                if (g < -1 || g >= Puzzle.GearCount) { s.sockets[k] = -1; continue; }
                if (g < 0) continue;
                for (int j = 0; j < k; j++) if (s.sockets[j] == g) { s.sockets[k] = -1; g = -1; break; }
                if (g >= 0) s.gearsHave[g] = true;
            }
            for (int i = 0; i < Puzzle.ShrinePosCount; i++) s.shrinePos[i] = Math.Max(0, s.shrinePos[i]);

            // ---- story order (later steps imply earlier ones)
            if (s.ending == 2) { s.forestSluice = true; s.steleBackRead = true; }
            if (s.forestSluice) { s.ritualDone = true; s.steleBackRead = true; }
            if (s.ending > 0) s.ritualDone = true;
            if (s.ritualDone) { if (s.ending == 0) s.ending = s.forestSluice ? 2 : 1; for (int i = 0; i < Puzzle.RitualStages; i++) s.ritualLit[i] = true; }
            if (s.ending > 0) s.chapter = 4;
            if (s.steleBackRead) { s.steleFaces[3] = true; }
            if (Any(s.steleFaces)) s.steleRestored = true;
            if (s.steleRestored) for (int i = 0; i < Puzzle.Fragments; i++) s.fragments[i] = true;
            if (Any(s.fragments) || Any(s.ritualLit) || s.altarPassage) s.rested = true;
            if (s.chapter >= 3) s.rested = true;
            if (s.rested) { s.steleRoom = true; if (s.chapter < 3) s.chapter = 3; if (s.ritualClock0 < 0) s.ritualClock0 = s.seconds; }
            if (s.steleRoom) s.tabletDoorOpen = true;
            if (s.tabletDoorOpen) { s.tablets = true; }
            if (s.tablets) s.tabletDoorOpen = true;                 // bản 7: taking the tablets opens the door
            if (s.tablets || s.shortcutOpen) s.surveyCamp = true;
            if (s.eyesDone) s.poolDrained = true;                   // bản 7: the eyes open the way down (moon, ring, drain)
            if (s.surveyCamp) s.poolDrained = true;
            if (s.poolDrained) { s.moonOnPool = true; s.ring = RingSolution(); }
            if (s.moonOnPool) { s.armillary = (int[])Solutions.ArmillaryTarget(s).Clone(); s.eyesDone = true; }
            if (s.eyesDone) { s.eyesProgress = Puzzle.Eyes; s.fallStopped = true; s.focusLens = true; }
            if (s.fallStopped) { s.uvLens = true; s.maiMarks |= 1 << Puzzle.FallMark; }
            if (s.uvLens) { s.forestDone = true; }
            if (s.forestDone) { s.forestStep = 3; s.lumenDone = true; }
            if (s.lumenDone) { s.focusLens = true; s.poolFilled = true; }
            if (s.focusLens) s.drawerOpen = true;
            if (s.drawerOpen) { s.drawer = (int[])Puzzle.DrawerCode.Clone(); s.basinFilled = true; }
            if (s.chapter >= 2) s.poolFilled = true;
            if (s.poolFilled) { s.finalStep = Puzzle.MainValves; if (s.chapter < 2) s.chapter = 2; }
            if (s.finalStep > 0) s.machineRunning = true;
            if (s.dioramaRead) s.machineRunning = true;
            if (s.machineRunning)
            {
                s.waterReachedWheel = s.basinFilled = true;
                // keep the player's own working gear assignment; otherwise put in the canonical one
                if (!Puzzle.SocketsFull(s) || Puzzle.RatioCompare(s) != 0) s.sockets = (int[])Puzzle.GearSolutions(s)[0].Clone();
                for (int k = 0; k < Puzzle.SocketCount; k++) s.gearsHave[s.sockets[k]] = true;
            }
            if (Any(s.sockets) || s.waterReachedWheel || s.basinFilled)
            {
                // the settling basin opens the workshop: the water network was solved
                s.waterReachedWheel = s.basinFilled = true;
            }
            if (s.waterReachedWheel)
            {
                s.handle = s.handleInstalled = true;
                s.valveNotch = Puzzle.ValveTarget;
                s.reservoirLow = false;
                s.refillAt = 0;
                if (!Puzzle.WaterSolved(Puzzle.Flow(s.turns, Puzzle.ValveTarget, s.weirs)))
                {
                    if (!Puzzle.WaterSolved(Puzzle.Flow(s.turns, Puzzle.ValveTarget, new[] { 3, 1 }))) s.turns = Puzzle.TurntableSolutionDefault();
                    s.weirs = new[] { 3, 1 };
                }
                s.lightSolved = true;
            }
            if (s.valveNotch > 0) { s.handleInstalled = true; }
            if (s.handleInstalled) s.handle = true;
            if (s.lightSolved) { s.shutterOpen = true; s.amber = true; s.mirrors = (int[])Puzzle.MirrorSolution.Clone(); s.gateOpen = true; }
            if (s.gateOpen) { s.dials = (int[])Solutions.GateOrder(s).Clone(); s.gateLockUntil = 0; }
            if (s.clue) { s.disc = true; s.backSeen = true; }
            // words the player has read are known (an old save may predate a teaching inscription)
            for (int k = 0; k < Lexicon.All.Count; k++) if (s.rubbed[k]) foreach (int w in Lexicon.All[k].teaches) s.wordKnown[w] = true;
            for (int k = 0; k < Story.Count; k++) if (s.stories[k]) foreach (int w in Story.All[k].teaches) s.wordKnown[w] = true;
            for (int g = 0; g < Lexicon.Words; g++)
                if (s.dict[g] >= 0 && !s.wordKnown[s.dict[g]]) s.dict[g] = -1;
            for (int grp = 0; grp < Lexicon.Groups; grp++)
                if (s.groupDone[grp]) for (int k = 0; k < 4; k++) { int g = grp * 4 + k; s.dict[g] = Lexicon.MeaningOf(s, g); s.wordKnown[s.dict[g]] = true; }
            for (int grp = 0; grp < Lexicon.Groups; grp++)
            {
                bool all = true;
                for (int k = 0; k < 4; k++) if (!Lexicon.GlyphCorrect(s, grp * 4 + k)) all = false;
                s.groupDone[grp] = all;
            }
            if (s.sealHalves[0] && s.sealHalves[1]) { s.artifacts[7] = true; }
            for (int i = 0; i < Puzzle.Shrines; i++) if (s.shrineDone[i] && i < 6) s.artifacts[i] = true;

            // ---- checkpoint never ahead of the story
            int maxCp = Guide.MaxCheckpoint(s);
            if (s.checkpoint < 0 || s.checkpoint > ExpeditionState.MaxCheckpoint) s.checkpoint = 0;
            if (s.checkpoint > maxCp) s.checkpoint = maxCp;
            s.version = ExpeditionState.CurrentVersion;
        }

        public static int[] RingSolution()
        {
            var r = new int[Puzzle.RingStones];
            for (int i = 0; i < r.Length; i++) r[i] = Puzzle.RingTarget(i);
            return r;
        }

        static bool Any(bool[] a) { if (a != null) foreach (bool b in a) if (b) return true; return false; }
        static bool Any(int[] a) { if (a != null) foreach (int v in a) if (v >= 0) return true; return false; }
        static bool Get(bool[] a, int i) { return a != null && i < a.Length && a[i]; }
        static int Clamp(int v, int a, int b) { return v < a ? a : v > b ? b : v; }
        static int Wrap(int v, int n) { return ((v % n) + n) % n; }

        static int[] Size(int[] a, int n, int fill)
        {
            if (a != null && a.Length == n) return a;
            var r = new int[n];
            for (int i = 0; i < n; i++) r[i] = a != null && i < a.Length ? a[i] : fill;
            return r;
        }

        static int[] Extend(int[] a, int[] defaults)
        {
            var r = (int[])defaults.Clone();
            if (a != null) for (int i = 0; i < Math.Min(a.Length, r.Length); i++) r[i] = a[i];
            return r;
        }

        static bool[] SizeB(bool[] a, int n)
        {
            if (a != null && a.Length == n) return a;
            var r = new bool[n];
            if (a != null) for (int i = 0; i < Math.Min(n, a.Length); i++) r[i] = a[i];
            return r;
        }

        static float[] SizeF(float[] a, int n, float fill)
        {
            if (a != null && a.Length == n) return a;
            var r = new float[n];
            for (int i = 0; i < n; i++) r[i] = a != null && i < a.Length ? a[i] : fill;
            return r;
        }
    }
}
