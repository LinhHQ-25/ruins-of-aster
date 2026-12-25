// Ruins of Aster — what every interaction does to the ExpeditionState (pure C#, unit-tested without Unity).
// Expedition (Unity) only asks Rules for the prompt and the outcome, then plays the matching animation / sound / UI.
// Timed mechanisms (light hold, lumen stones, cistern tide, sun drum) are judged here from ExpeditionState.seconds; the
// runtime only reports what the player's beam or body touched.
using System;
using System.Collections.Generic;

namespace Aster.Core
{
    public enum Outcome
    {
        None, Info, Locked,
        // pickups
        PickedJournal, PickedFlashlight, PickedRubKit, PickedDisc, PickedHandle, PickedGear, PickedStory, PickedArtifact,
        PickedSealHalf, PickedStarRule, PickedBackpack, PickedTablets, PickedFocusLens,
        // reading
        ReadInscription, CannotRead, EnterAr, MarkSeen, BannerLifted,
        // gate
        ChooseSymbol, DialTurned, GateOpened, GateRefused, GateLocked,
        // temple of light
        ShutterOpened, MirrorTurned, AmberToggled, LightSolved,
        // waterworks
        HandleMissing, HandleAttached, ChooseValveNotch, ValveSet, ValveOverflow, ReservoirRefilled,
        TurntableTurned, WeirSet, WaterConnected,
        // gear train
        ChooseGear, SocketEmpty, GearInstalled, GearRemoved,
        MachineNoPower, MachineMissingGears, MachineJam, MachineOverspeed, MachineStarted,
        // sanctuary
        FinalValveTurned, FinalValveWrong, PoolFilled,
        // chapter II
        ChooseDrawer, DrawerOpened, DrawerWrong, NeedFocus, LumenCharged, LumenChain,
        ForestRight, ForestWrong, ForestDone, FallGateClosed, FallGateOpened, EyeLit, EyeWrong, EyesDone,
        SkyRead, ConstellationSeen, ArmillaryTurned, MoonOnPool, RingTurned, PoolDrained,
        LeverPulled, CampReached, ShortcutOpened, TabletsMissing, TabletDoorOpened, TabletsWrong,
        SteleRoomEntered, Rested,
        // chapter III
        FragmentFound, SteleRestored, SteleFaceRead, SteleBackPartial, SteleBackRead, AltarPassageOpened,
        DawnMirrorTurned, SluiceEarly, SluiceOpened, RitualSegment, RitualDone, TrueEnding,
        // optional
        ShrinePartMoved, ShrineSolved, ShrineClosed, BellStruck, BellReset, MotifPlayed, SecretFound, DictionaryGroup,
    }

    public struct Result
    {
        public Outcome outcome;
        public int index;              // dial / mirror / turntable / story / gear / socket / shrine … index
        public int value;              // new symbol, notch, rotation, count …
        public bool lightSolved;       // kept for the old views
        public bool waterConnected;
        public string text;            // extra line for the toast (may be null)
        public Result(Outcome o, int index = -1, int value = 0, string text = null)
        { outcome = o; this.index = index; this.value = value; lightSolved = false; waterConnected = false; this.text = text; }
        public static Result Info(string t) { return new Result(Outcome.Info, -1, 0, t); }
        public override string ToString() { return outcome + "[" + index + "," + value + "]" + (text != null ? " " + text : ""); }
    }

    public enum Region { Camp, Gate, Court, Hall, Garden, Terrace, Workshop, Sanctuary, Forest, Canopy, Fall, Observatory, Cistern, SurveyCamp, SteleRoom, DigChamber }

    public static class Rules
    {
        // ================================================================== interactables and regions
        static readonly Dictionary<string, Region> regionOf = new Dictionary<string, Region>();
        static readonly List<string> all = new List<string>();

        static void Add(Region r, params string[] ids) { foreach (var id in ids) { regionOf[id] = r; all.Add(id); } }
        static void AddN(Region r, string prefix, int n) { for (int i = 0; i < n; i++) Add(r, prefix + i); }

        static Rules()
        {
            Add(Region.Camp, "I_Journal", "I_Flashlight", "I_RubKit", "I_Ins_rub_board", "I_Note0", "I_Story12");
            Add(Region.Gate, "I_Disc", "I_Dial0", "I_Dial1", "I_Dial2", "I_GateLever", "I_Ins_uv5");
            Add(Region.Court, "I_Gear5", "I_Story3", "I_Story13", "I_Ins_uv0", "I_Ins_uv3", "I_Ins_pool_ring");
            AddN(Region.Court, "I_Ring", Puzzle.RingStones);
            Add(Region.Hall, "I_ShutterLever", "I_Mirror0", "I_Mirror1", "I_Amber", "I_Ins_hall_stele", "I_Note1", "I_Gear4", "I_Ins_uv1",
                "I_Banner", "I_Ins_uv6", "I_Artifact6", "I_Ins_shrine0");
            Add(Region.Garden, "I_Mirror2", "I_Ins_postern_rose", "I_Ins_forest_route", "I_Story14", "I_ForestSluice", "I_Ins_shrine3");
            AddN(Region.Garden, "I_Lumen", Puzzle.LumenStones);
            Add(Region.Terrace, "I_Handle", "I_Note2", "I_Story7", "I_Valve", "I_Ins_valve_stele", "I_Ins_route_stele", "I_Weir0", "I_Weir1",
                "I_Gear2", "I_Ins_uv4", "I_FallGate", "I_Story8", "I_Ins_shrine1");
            AddN(Region.Terrace, "I_Turn", Puzzle.Turntables);
            Add(Region.Workshop, "I_Gear0", "I_Gear1", "I_Gear3", "I_MachineLever", "I_Ins_gear_dial", "I_Story6", "I_Drawer", "I_DrawerLens", "I_Ins_drawer_plate",
                "I_Ins_uv2", "I_Ins_shrine2");
            AddN(Region.Workshop, "I_Socket", Puzzle.SocketCount);
            Add(Region.Sanctuary, "I_Diorama", "I_Artifact8", "I_StarSluice");
            AddN(Region.Sanctuary, "I_FinalValve", Puzzle.MainValves);
            AddN(Region.Sanctuary, "I_DawnMirror", Puzzle.DawnMirrors);
            Add(Region.Forest, "I_Story15", "I_Artifact9", "I_Ins_shrine4");
            Add(Region.Canopy, "I_Ins_uv7", "I_Backpack", "I_Story16", "I_SealHalf0");
            Add(Region.Fall, "I_Ins_eyes_order", "I_Story9");
            AddN(Region.Fall, "I_Eye", Puzzle.Eyes);
            Add(Region.Observatory, "I_Ins_obs_stele", "I_StarRule", "I_SkyAr", "I_Armillary0", "I_Armillary1", "I_Artifact10", "I_Ins_shrine7");
            Add(Region.Cistern, "I_Sluice0", "I_Sluice1", "I_Story10", "I_SealHalf1", "I_Ins_shrine5");
            Add(Region.SurveyCamp, "I_Recorder", "I_Story4", "I_TabletCrate", "I_TabletDoor", "I_Ins_tablet_door", "I_Shortcut", "I_Ins_shrine6");
            Add(Region.SteleRoom, "I_Stele", "I_Story5", "I_Bedroll", "I_AltarPassage");
            Add(Region.DigChamber, "I_DigSite", "I_Story17", "I_Artifact11");
            // shrine mechanisms: I_Shrine<n>_<part>
            Region[] shrineRegion = { Region.Hall, Region.Terrace, Region.Workshop, Region.Garden, Region.Forest, Region.Cistern, Region.SurveyCamp, Region.Observatory };
            for (int n = 0; n < Puzzle.Shrines; n++)
                for (int p = 0; p < Puzzle.ShrineParts[n]; p++) Add(shrineRegion[n], "I_Shrine" + n + "_" + p);
        }

        public static IList<string> AllInteractables { get { return all; } }

        public static Region RegionOf(string id)
        {
            Region r;
            return regionOf.TryGetValue(id, out r) ? r : Region.Court;
        }

        public static bool Known(string id) { return regionOf.ContainsKey(id); }

        /// <summary>Whether the part of the site that holds this region can be walked into in this state.</summary>
        public static bool RegionOpen(ExpeditionState s, Region r)
        {
            switch (r)
            {
                case Region.Camp: case Region.Gate: return true;
                case Region.Court: case Region.Hall: case Region.Garden: return s.gateOpen;
                case Region.Terrace: return s.lightSolved;
                case Region.Workshop: return s.basinFilled;
                case Region.Sanctuary: return s.machineRunning;
                case Region.Forest: return s.lumenDone;
                case Region.Canopy: return s.forestDone;
                case Region.Fall: return s.fallStopped && !s.fallReopened;       // the passage behind the fall, while it is still
                case Region.Observatory: return s.eyesDone && !s.fallReopened;   // reached through the passage behind the fall
                case Region.Cistern: case Region.SurveyCamp: return s.poolDrained;
                case Region.SteleRoom: return s.tabletDoorOpen;
                case Region.DigChamber: return s.chapter >= 3;
                default: return false;
            }
        }

        public static bool Reachable(ExpeditionState s, string id) { return RegionOpen(s, RegionOf(id)); }

        // ================================================================== helpers
        static int Index(string id)
        {
            int i = id.Length - 1;
            while (i >= 0 && id[i] >= '0' && id[i] <= '9') i--;
            if (i == id.Length - 1) return -1;
            return int.Parse(id.Substring(i + 1));
        }

        static bool Starts(string id, string p) { return id.StartsWith(p, StringComparison.Ordinal); }

        public static bool UvActive(ExpeditionState s) { return s.uvLens && s.lens == 2 && s.torchOn; }
        public static bool FocusActive(ExpeditionState s) { return s.focusLens && s.lens == 1 && s.torchOn; }
        static bool NightOrDawn(ExpeditionState s) { return s.chapter >= 2; }

        public static bool HasLooseGear(ExpeditionState s) { return s.GearsCarried > 0; }

        public static int InstalledCount(ExpeditionState s)
        {
            int n = 0;
            foreach (int g in s.sockets) if (g >= 0) n++;
            return n;
        }

        static void Checkpoint(ExpeditionState s, int cp) { s.checkpoint = Math.Max(s.checkpoint, cp); }

        static bool ParseShrine(string id, out int shrine, out int part)
        {
            shrine = part = -1;
            if (!Starts(id, "I_Shrine")) return false;
            int us = id.IndexOf('_', 8);
            if (us < 0) return false;
            return int.TryParse(id.Substring(8, us - 8), out shrine) && int.TryParse(id.Substring(us + 1), out part)
                   && shrine >= 0 && shrine < Puzzle.Shrines && part >= 0 && part < Puzzle.ShrineParts[shrine];
        }

        // ================================================================== prompts
        /// <summary>Prompt for a focused object, or null when there is nothing to do or see. A leading "·" marks information
        /// only (the object can be looked at, but using it does nothing new).</summary>
        public static string Prompt(ExpeditionState s, string id)
        {
            if (s == null || string.IsNullOrEmpty(id)) return null;
            int k = Index(id);
            switch (id)
            {
                case "I_Journal": return s.journal ? null : "Nhặt nhật ký khảo sát";
                case "I_Flashlight": return s.flashlight ? null : "Lấy đèn pin dynamo";
                case "I_RubKit": return s.rubKit ? null : "Lấy giấy dập và than";
                case "I_Disc": return s.disc ? null : "Nhặt đĩa đá cổ";
                case "I_Handle": return s.handle ? null : "Lấy tay van đồng";
                case "I_GateLever":
                    if (s.gateOpen) return null;
                    if (s.gateLockUntil > s.seconds) return "· Cơ cấu cổng đang kẹt (" + Math.Ceiling(s.gateLockUntil - s.seconds) + " giây)";
                    return "Kéo cần mở cổng";
                case "I_ShutterLever": return s.shutterOpen ? null : "Kéo cần mở khe mái";
                case "I_Amber":
                    if (s.lightSolved) return "· Tấm kính hổ phách đã chốt";
                    return s.amber ? "Gạt tấm kính hổ phách ra" : "Gạt tấm kính hổ phách vào trước khe mái";
                case "I_Valve":
                    if (!s.handle) return "· Trục vuông trống — cần tay van";
                    if (!s.handleInstalled) return "Lắp tay van";
                    if (s.waterReachedWheel) return "· Van đã chốt ở vạch " + s.valveNotch;
                    return "Chỉnh van · đang ở vạch " + s.valveNotch + (s.reservoirLow ? " (bể cạn)" : "");
                case "I_MachineLever": return s.machineRunning ? null : "Kéo cần khởi động";
                case "I_Drawer": return s.drawerOpen ? null : "Mở khóa ngăn kéo (ba vòng số)";
                case "I_DrawerLens": return s.drawerOpen && !s.focusLens ? "Lấy thấu kính hội tụ" : null;
                case "I_Diorama": return s.dioramaRead ? "Xem lại sa bàn (AR)" : "Xem sa bàn (AR)";
                case "I_StarSluice":
                    if (s.chapter != 3 || s.ritualDone) return s.ritualDone ? "· Bể ngôi sao đầy nước" : "· Cửa phai bể ngôi sao, then đồng khóa chặt";
                    return Puzzle.SluiceOpen(s, s.seconds) ? "· Nước đang dâng trong bể ngôi sao" : "Mở cửa phai bể ngôi sao";
                case "I_ForestSluice":
                    if (s.forestSluice) return "· Nước đang chảy về rừng";
                    if (s.ritualDone && s.steleBackRead) return "Mở cửa xả cuối về rừng";
                    return "· Cửa xả cũ của người Aster, then đồng đã rỉ";
                case "I_Banner":
                    if (s.bannerLifted) return null;
                    return s.chapter >= 2 ? "Vén tấm cờ treo" : "· Tấm cờ treo xanh viền vàng đã bạc màu";
                case "I_FallGate":
                    // bản 8: once the site lives again the gate works both ways (the fall feeds the whole water system)
                    if (s.ritualDone) return Puzzle.FallFlowing(s) ? "Đóng cửa xả trên vách (thác ngưng, nước cạn dần)" : "Mở cửa xả trên vách (cho thác chảy lại)";
                    if (s.fallStopped) return "· Cửa xả trên vách đang đóng";
                    if (s.chapter < 2 || (s.maiMarks & (1 << Puzzle.FallMark)) == 0) return null;   // nobody notices the loose slab
                    return "Lật phiến đá, kéo cần xích";
                case "I_Backpack": return s.uvLens ? null : "Mở ba lô của Mai";
                case "I_StarRule": return s.starRule ? null : "Lấy thước sao bằng đồng";
                case "I_SkyAr": return "Quan sát bầu trời Aster (AR)";
                case "I_Recorder": return s.surveyCamp && s.stories[11] ? "Nghe lại ghi âm" : "Nghe máy ghi âm";
                case "I_TabletCrate": return s.tablets ? null : "Lấy sáu phiến đá trong thùng";
                case "I_TabletDoor":
                    if (s.tabletDoorOpen) return null;
                    return s.tablets ? "Xếp sáu phiến chữ vào cửa (AR)" : "· Cửa đá có năm khe trống";
                case "I_Shortcut": return s.shortcutOpen ? null : s.surveyCamp ? "Nhấc thanh chắn cửa sắt" : "· Cửa sắt cài then từ phía bên kia";
                case "I_Bedroll":
                    if (s.chapter != 2) return null;
                    return s.steleRoom ? "Nghỉ chờ bình minh" : null;
                case "I_Stele":
                    if (s.chapter < 3) return "· Bia vỡ, chỉ còn chân bia và vài mảnh vụn";
                    if (s.steleRestored) return "Đọc Bia Lời Hẹn (AR)";
                    // bản 8: with all five pieces in the bag the stele is where you put them back (it used to say the pieces
                    // were still buried, and gave no way to fit them)
                    return ExpeditionState.Count(s.fragments) >= Puzzle.Fragments ? "Ghép năm mảnh vào bia (AR)" : "· Chân bia trống — các mảnh còn vùi ở buồng sập";
                case "I_DigSite":
                    if (s.chapter < 3) return null;
                    return s.steleRestored ? "· Hố đào đã xong" : "Khai quật (AR)";
                case "I_AltarPassage":
                    if (s.chapter < 3) return null;
                    return s.altarPassage ? null : "Kéo cần mở lối lên điện thờ";
            }

            if (Starts(id, "I_Ins_")) return InscriptionPrompt(s, id.Substring(6));
            if (Starts(id, "I_Note") || Starts(id, "I_Story"))
            {
                var e = Story.ByNode(id);
                if (e == null || s.stories[e.index] || Story.Unavailable(s, e) != null) return null;
                return "Đọc " + e.kind.ToLowerInvariant() + " · " + e.title;
            }
            if (Starts(id, "I_Artifact"))
            {
                if (k < 0 || k >= Puzzle.Artifacts || s.artifacts[k]) return null;
                if (k == 9 && !s.secrets[6]) return null;               // buried: only the second star map shows where
                return "Nhặt hiện vật · " + Puzzle.ArtifactNames[k];
            }
            if (Starts(id, "I_SealHalf")) return k < 0 || k > 1 || s.sealHalves[k] ? null : "Nhặt nửa con dấu ngọc";
            if (Starts(id, "I_Gear"))
            {
                if (k < 0 || k >= Puzzle.GearCount || s.gearsHave[k]) return null;
                return "Nhặt bánh răng · khắc " + Lexicon.OctalText(Puzzle.GearTeeth[k]) + " (" + Puzzle.GearTeeth[k] + " răng)";
            }
            if (Starts(id, "I_Socket"))
            {
                if (k < 0 || k >= Puzzle.SocketCount) return null;
                if (s.machineRunning) return "· Bộ truyền đang chạy";
                if (Puzzle.OnStud(k))
                {
                    // one stud, two layers: the same prompt whichever layer's trigger the crosshair found
                    int gb = s.sockets[Puzzle.StudBack], gf = s.sockets[Puzzle.StudFront];
                    string layers = "lớp sau: " + (gb >= 0 ? Puzzle.GearTeeth[gb] + " răng" : "trống") + " · lớp trước: " + (gf >= 0 ? Puzzle.GearTeeth[gf] + " răng" : "trống");
                    return HasLooseGear(s) || gb >= 0 || gf >= 0 ? "Lắp / tháo bánh trên trục kép (" + layers + ")" : "· Trục kép trống (" + layers + ")";
                }
                if (s.sockets[k] >= 0) return "Tháo bánh " + Puzzle.GearTeeth[s.sockets[k]] + " răng khỏi " + Puzzle.SocketNames[k].ToLowerInvariant();
                return HasLooseGear(s) ? "Lắp bánh răng vào " + Puzzle.SocketNames[k].ToLowerInvariant() : "· " + Puzzle.SocketNames[k] + " trống";
            }
            if (Starts(id, "I_Dial"))
            {
                if (k < 0 || k > 2) return null;
                if (s.gateOpen) return "· Cơ cấu cổng đã nhả";
                if (s.gateLockUntil > s.seconds) return "· Cơ cấu cổng đang kẹt";
                return "Chọn ký hiệu · " + Puzzle.DialNames[k].ToLowerInvariant() + " (đang: " + Puzzle.SymbolNames[s.dials[k]] + ")";
            }
            if (Starts(id, "I_Mirror"))
            {
                if (k < 0 || k >= Puzzle.Mirrors) return null;
                return s.lightSolved ? "· Gương đã được chốt" : "Xoay gương · nấc " + Lexicon.OctalText(s.mirrors[k]);
            }
            if (Starts(id, "I_Turn"))
            {
                if (k < 0 || k >= Puzzle.Turntables) return null;
                return s.waterReachedWheel ? "· Đoạn kênh đã được chốt" : "Xoay đoạn kênh " + (k + 1);
            }
            if (Starts(id, "I_Weir"))
            {
                if (k < 0 || k > 1) return null;
                if (s.waterReachedWheel) return "· Tấm phai đã được chốt";
                return "Nâng tấm phai " + (k == 0 ? "về guồng" : "về bể lắng") + " · nấc " + s.weirs[k] + "/3";
            }
            if (Starts(id, "I_FinalValve"))
            {
                if (k < 0 || k >= Puzzle.MainValves) return null;
                if (s.poolFilled) return "· Van đã mở hết";
                if (Array.IndexOf(Solutions.RegulatorOrder(s), k) < s.finalStep) return "· Bánh van này đã mở";
                return "Xoay bánh van " + (k == 0 ? "phía bắc" : k == 1 ? "ở giữa" : "phía nam");
            }
            if (Starts(id, "I_Lumen"))
            {
                if (k < 0 || k >= Puzzle.LumenStones || s.lumenDone) return null;
                if (!NightOrDawn(s)) return "· Đá xanh mờ, chỉ tích sáng trong bóng tối";
                if (!s.focusLens) return "· Đá nhớ sáng — cần một chùm sáng hẹp hơn";
                return FocusActive(s) ? "· Giữ chùm hội tụ vào đá" : "· Gắn thấu kính hội tụ (Q) rồi chiếu vào đá";
            }
            if (Starts(id, "I_Eye"))
            {
                if (k < 0 || k >= Puzzle.Eyes || s.eyesDone) return null;
                return FocusActive(s) ? "· Giữ chùm hội tụ vào mắt đồng" : "· Mắt đồng — cần chùm sáng hội tụ";
            }
            if (Starts(id, "I_Armillary"))
            {
                if (k < 0 || k > 1) return null;
                if (s.moonOnPool) return "· Quả cầu đã chốt";
                return "Xoay vòng " + (k == 0 ? "phương vị" : "độ cao") + " · " + Lexicon.OctalText(s.armillary[k]);
            }
            if (Starts(id, "I_Ring"))
            {
                if (k < 0 || k >= Puzzle.RingStones) return null;
                if (s.poolDrained) return null;
                if (!s.moonOnPool) return s.gateOpen ? "· Viên đá tám mặt, chốt cứng" : null;
                return "Xoay viên đá " + (k + 1);
            }
            if (Starts(id, "I_DawnMirror"))
            {
                if (k < 0 || k >= Puzzle.DawnMirrors) return null;
                if (s.chapter < 3) return "· Gương bình minh phủ vải";
                if (s.ritualDone) return "· Gương bình minh đã chốt";
                return "Xoay gương bình minh " + (k + 1) + " · nấc " + s.dawnMirrors[k];
            }
            if (Starts(id, "I_Sluice"))
            {
                if (k < 0 || k > 1) return null;
                if (!Puzzle.TideOn(s)) return "· Cần phai đã được chèn đá";
                return (s.cisternLevers[k] ? "Nhả" : "Kéo") + " cần phai buồng " + (k + 1);
            }
            int shrine, part;
            if (ParseShrine(id, out shrine, out part))
            {
                if (!Puzzle.ShrineOpen(s, shrine)) return shrine >= Puzzle.BaseShrines ? null : "· " + Puzzle.ShrineNames[shrine] + " — chưa có cách vận hành";
                if (s.shrineDone[shrine]) return "· " + Puzzle.ShrineNames[shrine] + " đã giải";
                switch (Puzzle.ShrineKind[shrine])
                {
                    case 0: return "Xoay gương nhỏ " + (part + 1);
                    case 1: return "Nâng tấm phai " + (part + 1) + " · nấc " + s.shrinePos[Puzzle.ShrineOffset[shrine] + part];
                    case 2: return "Xoay kim " + (part == 0 ? "giờ" : "phút") + " · " + s.shrinePos[Puzzle.ShrineOffset[shrine] + part];
                    case 3: return "Xoay tượng " + (part + 1);
                    case 4: return "Gõ chuông " + (part + 1);
                    default: return FocusActive(s) ? "· Giữ chùm hội tụ vào đá" : "· Đá nhớ sáng — cần chùm hội tụ";
                }
            }
            return null;
        }

        static string InscriptionPrompt(ExpeditionState s, string insId)
        {
            var ins = Lexicon.Find(insId);
            if (ins == null) return null;
            int i = Lexicon.IndexOf(insId);
            if (ins.ink == Ink.Uv && !UvActive(s)) return null;                         // invisible without UV light
            if (ins.ink == Ink.Reflection && !(s.moonOnPool && s.Night && !s.poolDrained)) return null;
            if (insId == "uv6" && !s.bannerLifted) return null;
            if (ins.chapter >= 2 && s.chapter < 2 && ins.ink == Ink.Carved) return "· Dây leo phủ kín mặt đá";
            if (s.rubbed[i]) return "Xem bản dập · " + ins.title;
            string why = Lexicon.CannotRead(s, ins);
            if (why != null) return "· " + why;
            return "Dập câu khắc · " + ins.title;
        }

        // ================================================================== use
        /// <summary>Applies one interaction. Returns Outcome.None when the object is not usable in this state.</summary>
        public static Result Use(ExpeditionState s, string id)
        {
            string prompt = Prompt(s, id);
            if (prompt == null) return new Result(Outcome.None);
            int k = Index(id);
            bool campFirst = false;
            // the iron door is seen from the court stair first: bolted on the camp side, it does not count as reaching the camp
            if (id == "I_Shortcut" && !s.surveyCamp) return Result.Info("Cửa sắt cài then từ phía bên kia.");
            if (RegionOf(id) == Region.SurveyCamp && !s.surveyCamp)
            {
                // whatever the player touches first in the survey team's last camp means they got through the corridors
                s.surveyCamp = true;
                Checkpoint(s, 10);
                campFirst = true;
                prompt = Prompt(s, id);
                if (prompt == null) return new Result(Outcome.CampReached);
            }
            switch (id)
            {
                case "I_Journal": s.journal = true; return new Result(Outcome.PickedJournal);
                case "I_Flashlight":
                    s.flashlight = true;
                    s.battery = BatteryFull(s);
                    return new Result(Outcome.PickedFlashlight);
                case "I_RubKit": s.rubKit = true; return new Result(Outcome.PickedRubKit);
                case "I_Disc": s.disc = true; return new Result(Outcome.PickedDisc);
                case "I_Handle": s.handle = true; return new Result(Outcome.PickedHandle);
                case "I_GateLever": return PullGate(s);
                case "I_ShutterLever": s.shutterOpen = true; return new Result(Outcome.ShutterOpened);
                case "I_Amber":
                    if (s.lightSolved) return new Result(Outcome.Locked);
                    s.amber = !s.amber;
                    return new Result(Outcome.AmberToggled, -1, s.amber ? 1 : 0);
                case "I_Valve":
                    if (!s.handle) return new Result(Outcome.HandleMissing);
                    if (!s.handleInstalled) { s.handleInstalled = true; return new Result(Outcome.HandleAttached); }
                    if (s.waterReachedWheel) return new Result(Outcome.Locked);
                    return new Result(Outcome.ChooseValveNotch, -1, s.valveNotch);
                case "I_MachineLever": return StartMachine(s);
                case "I_Drawer": return new Result(Outcome.ChooseDrawer, -1, s.drawer[0] * 64 + s.drawer[1] * 8 + s.drawer[2]);
                case "I_DrawerLens":
                    if (!s.drawerOpen || s.focusLens) return new Result(Outcome.None);
                    s.focusLens = true;
                    return new Result(Outcome.PickedFocusLens);
                case "I_Diorama": s.dioramaCopy = true; return new Result(Outcome.EnterAr, 2);
                case "I_StarSluice": return OpenStarSluice(s);
                case "I_ForestSluice":
                    if (!(s.ritualDone && s.steleBackRead) || s.forestSluice) return Result.Info(prompt.TrimStart('·', ' '));
                    s.forestSluice = true;
                    s.ending = 2;
                    s.chapter = 4;
                    return new Result(Outcome.TrueEnding);
                case "I_Banner":
                    if (s.chapter < 2) return Result.Info("Tấm cờ treo xanh viền vàng đã bạc màu.");
                    s.bannerLifted = true;
                    return new Result(Outcome.BannerLifted);
                case "I_FallGate":
                    if (s.ritualDone && s.fallStopped)
                    {
                        s.fallReopened = !s.fallReopened;
                        return s.fallReopened ? new Result(Outcome.FallGateOpened) : new Result(Outcome.FallGateClosed, 1);
                    }
                    if (s.fallStopped) return Result.Info("Cửa xả trên vách đang đóng; thác đã ngưng.");
                    s.fallStopped = true;
                    return new Result(Outcome.FallGateClosed);
                case "I_Backpack":
                    s.uvLens = true;
                    Checkpoint(s, 7);
                    return new Result(Outcome.PickedBackpack);
                case "I_StarRule": s.starRule = true; return new Result(Outcome.PickedStarRule);
                case "I_SkyAr": return new Result(Outcome.EnterAr, 3);
                case "I_Recorder":
                    {
                        bool storyFirst = TakeStory(s, 11);
                        return new Result(campFirst ? Outcome.CampReached : Outcome.PickedStory, 11, storyFirst ? 1 : 0);
                    }
                case "I_TabletCrate":
                    // (bản 7) no tablet puzzle: Lê Hạnh numbered the six tablets in her copy, so they go straight back into
                    // the door and it opens
                    s.tablets = true;
                    s.tabletDoorOpen = true;
                    return new Result(Outcome.TabletDoorOpened, -1, 1);
                case "I_TabletDoor":
                    if (!s.tablets) return new Result(Outcome.TabletsMissing);
                    return new Result(Outcome.EnterAr, 4);
                case "I_Shortcut":
                    if (!s.surveyCamp) return Result.Info("Cửa sắt cài then từ phía bên kia.");
                    s.shortcutOpen = true;
                    return new Result(Outcome.ShortcutOpened);
                case "I_Bedroll":
                    s.rested = true;
                    s.chapter = 3;
                    s.ritualClock0 = s.seconds;
                    s.checkpoint = 11;
                    return new Result(Outcome.Rested);
                case "I_Stele":
                    if (s.chapter >= 3 && !s.steleRestored && ExpeditionState.Count(s.fragments) >= Puzzle.Fragments) return new Result(Outcome.EnterAr, 5, 0);
                    if (s.chapter < 3 || !s.steleRestored) return Result.Info(prompt.TrimStart('·', ' '));
                    return new Result(Outcome.EnterAr, 5, 1);
                case "I_DigSite":
                    if (s.steleRestored) return Result.Info("Hố đào đã xong.");
                    return new Result(Outcome.EnterAr, 5, 0);
                case "I_AltarPassage":
                    s.altarPassage = true;
                    return new Result(Outcome.AltarPassageOpened);
            }

            if (Starts(id, "I_Ins_"))
            {
                string insId = id.Substring(6);
                var ins = Lexicon.Find(insId);
                if (prompt.StartsWith("·", StringComparison.Ordinal)) return new Result(Outcome.CannotRead, Lexicon.IndexOf(insId), 0, prompt.TrimStart('·', ' '));
                return ReadInscription(s, insId, false);
            }
            if (Starts(id, "I_Note") || Starts(id, "I_Story"))
            {
                var e = Story.ByNode(id);
                bool first = TakeStory(s, e.index);
                return new Result(Outcome.PickedStory, e.index, first ? 1 : 0);
            }
            if (Starts(id, "I_Artifact")) { s.artifacts[k] = true; return new Result(Outcome.PickedArtifact, k); }
            if (Starts(id, "I_SealHalf"))
            {
                s.sealHalves[k] = true;
                bool both = s.sealHalves[0] && s.sealHalves[1];
                if (both) s.artifacts[7] = true;            // the two halves click together into the jade seal
                return new Result(Outcome.PickedSealHalf, k, both ? 2 : 1);
            }
            if (Starts(id, "I_Gear")) { s.gearsHave[k] = true; return new Result(Outcome.PickedGear, k); }
            if (Starts(id, "I_Socket"))
            {
                if (s.machineRunning) return new Result(Outcome.Locked, k);
                if (Puzzle.OnStud(k))
                {
                    // the stud opens the two-layer chooser (install into either layer, or take a gear off); RemoveGear /
                    // InstallGear then act on the layer the player picked
                    bool any = s.sockets[Puzzle.StudBack] >= 0 || s.sockets[Puzzle.StudFront] >= 0;
                    return HasLooseGear(s) || any ? new Result(Outcome.ChooseGear, k) : new Result(Outcome.SocketEmpty, k);
                }
                if (s.sockets[k] >= 0)
                {
                    int g = s.sockets[k];
                    s.sockets[k] = -1;
                    return new Result(Outcome.GearRemoved, k, g);
                }
                return HasLooseGear(s) ? new Result(Outcome.ChooseGear, k) : new Result(Outcome.SocketEmpty, k);
            }
            if (Starts(id, "I_Dial"))
            {
                if (s.gateOpen) return new Result(Outcome.Locked, k);
                if (s.gateLockUntil > s.seconds) return new Result(Outcome.GateLocked, k, (int)Math.Ceiling(s.gateLockUntil - s.seconds));
                return new Result(Outcome.ChooseSymbol, k, s.dials[k]);
            }
            if (Starts(id, "I_Mirror"))
            {
                if (s.lightSolved) return new Result(Outcome.Locked, k);
                s.mirrors[k] = (s.mirrors[k] + 1) % Puzzle.MirrorSteps;
                return new Result(Outcome.MirrorTurned, k, s.mirrors[k]);
            }
            if (Starts(id, "I_Turn"))
            {
                if (s.waterReachedWheel) return new Result(Outcome.Locked, k);
                s.turns[k] = (s.turns[k] + 1) % 4;
                var r = new Result(Outcome.TurntableTurned, k, s.turns[k]);
                r.waterConnected = CheckWater(s);
                return r;
            }
            if (Starts(id, "I_Weir"))
            {
                if (s.waterReachedWheel) return new Result(Outcome.Locked, k);
                s.weirs[k] = (s.weirs[k] + 1) % Puzzle.WeirSteps;
                var r = new Result(Outcome.WeirSet, k, s.weirs[k]);
                r.waterConnected = CheckWater(s);
                return r;
            }
            if (Starts(id, "I_FinalValve")) return TurnMainValve(s, k);
            if (Starts(id, "I_Lumen") || Starts(id, "I_Eye"))
                return FocusActive(s) ? Result.Info("Giữ chùm sáng hội tụ vào đó một lúc.") : new Result(Outcome.NeedFocus, k);
            if (Starts(id, "I_Armillary"))
            {
                if (s.moonOnPool) return new Result(Outcome.Locked, k);
                s.armillary[k] = (s.armillary[k] + 1) % 8;
                var t = Solutions.ArmillaryTarget(s);
                if (s.armillary[0] == t[0] && s.armillary[1] == t[1])
                {
                    s.moonOnPool = true;
                    Checkpoint(s, 9);
                    return new Result(Outcome.MoonOnPool, k, s.armillary[k]);
                }
                return new Result(Outcome.ArmillaryTurned, k, s.armillary[k]);
            }
            if (Starts(id, "I_Ring"))
            {
                if (!s.moonOnPool) return Result.Info("Viên đá chốt cứng. Có lẽ cần ánh trăng.");
                s.ring[k] = (s.ring[k] + 1) % 8;
                if (Puzzle.RingCorrect(s))
                {
                    s.poolDrained = true;
                    return new Result(Outcome.PoolDrained, k, s.ring[k]);
                }
                return new Result(Outcome.RingTurned, k, s.ring[k]);
            }
            if (Starts(id, "I_DawnMirror"))
            {
                if (s.chapter < 3) return Result.Info("Tấm vải phủ gương được buộc chặt.");
                if (s.ritualDone) return new Result(Outcome.Locked, k);
                s.dawnMirrors[k] = (s.dawnMirrors[k] + 1) % Puzzle.DawnSteps;
                return new Result(Outcome.DawnMirrorTurned, k, s.dawnMirrors[k]);
            }
            if (Starts(id, "I_Sluice"))
            {
                if (!Puzzle.TideOn(s)) return Result.Info("Đinh Vũ đã chèn đá vào cả hai cần phai sau đêm hầm ngập. Từ đó nước không dâng vào các lối trong hầm nữa.");
                bool on = !s.cisternLevers[k];
                s.cisternLevers[k] = on;
                if (on) s.cisternLevers[1 - k] = false;       // one counterweight chain: pulling one lever drops the other
                return new Result(Outcome.LeverPulled, k, on ? 1 : 0);
            }
            int shrine, part;
            if (ParseShrine(id, out shrine, out part)) return UseShrine(s, shrine, part);
            return new Result(Outcome.None);
        }

        static float BatteryFull(ExpeditionState s)
        {
            float b = s.Diff.batterySeconds;
            return b <= 0f ? -1f : b;
        }

        static bool TakeStory(ExpeditionState s, int index)
        {
            bool first = !s.stories[index];
            s.stories[index] = true;
            foreach (int w in Story.All[index].teaches) s.wordKnown[w] = true;
            if (Lexicon.AutoLevel(s) > 1) foreach (int w in Story.All[index].teaches) Lexicon.AutoLearn(s, w);
            if (Story.ByAuthor(s, 2) >= 6) s.secrets[7] = true;
            return first;
        }

        // ================================================================== gate
        static Result PullGate(ExpeditionState s)
        {
            if (s.gateLockUntil > s.seconds) return new Result(Outcome.GateLocked, -1, (int)Math.Ceiling(s.gateLockUntil - s.seconds));
            if (!Puzzle.GateCorrect(s))
            {
                s.gateFails++;
                var r = new Result(Outcome.GateRefused, -1, Puzzle.GateMatches(s));
                if (s.Diff.gateLockout && s.gateFails % 3 == 0)
                {
                    s.gateLockUntil = s.seconds + Puzzle.GateLockSeconds;
                    r.text = "Sai ba lần: cơ cấu kẹt " + (int)Puzzle.GateLockSeconds + " giây.";
                }
                return r;
            }
            s.gateOpen = true;
            s.gateLockUntil = 0f;
            Checkpoint(s, 1);
            return new Result(Outcome.GateOpened);
        }

        /// <summary>Symbol picker on a gate dial: 0 Lá, 1 Nước, 2 Nắng, 3 Đá (the ancient mark 4 cannot be chosen back).</summary>
        public static Result SetDial(ExpeditionState s, int dial, int symbol)
        {
            if (s.gateOpen || dial < 0 || dial > 2 || symbol < 0 || symbol > 3 || s.gateLockUntil > s.seconds) return new Result(Outcome.None);
            if (s.dials[dial] == symbol) return new Result(Outcome.None, dial, symbol);
            s.dials[dial] = symbol;
            return new Result(Outcome.DialTurned, dial, symbol);
        }

        // ================================================================== temple of light
        /// <summary>The runtime calls this when the amber beam has rested on the sun stele, unbroken by cloud, for
        /// Puzzle.LightHoldSeconds. Returns false if the state does not actually allow it.</summary>
        public static bool ConfirmLight(ExpeditionState s)
        {
            if (s.lightSolved || !Puzzle.LightReady(s)) return false;
            s.lightSolved = true;
            Checkpoint(s, 2);
            return true;
        }

        // ================================================================== waterworks
        public static Result SetValve(ExpeditionState s, int notch)
        {
            if (!s.handleInstalled || s.waterReachedWheel || notch < 0 || notch > 7) return new Result(Outcome.None);
            if (notch == s.valveNotch) return new Result(Outcome.None, -1, notch);
            s.valveNotch = notch;
            if (Puzzle.Overflows(notch))
            {
                s.reservoirLow = true;
                s.refillAt = 0f;
                return new Result(Outcome.ValveOverflow, -1, notch, "Nước tràn sang rãnh phụ — bể nguồn đang cạn.");
            }
            var r = new Result(Outcome.ValveSet, -1, notch);
            if (s.reservoirLow)
            {
                if (s.refillAt <= 0f) s.refillAt = s.seconds + s.Diff.refillSeconds;
                r.text = "Bể nguồn đang đầy lại (" + Math.Ceiling(s.refillAt - s.seconds) + " giây).";
                return r;
            }
            r.waterConnected = CheckWater(s);
            return r;
        }

        static bool CheckWater(ExpeditionState s)
        {
            if (s.waterReachedWheel) return false;
            if (!Puzzle.WaterSolved(Puzzle.Network(s))) return false;
            s.waterReachedWheel = s.basinFilled = true;        // latched: the network locks, the workshop door rises
            Checkpoint(s, 3);
            return true;
        }

        // ================================================================== gear train
        /// <summary>Gear chooser: any carried gear fits any empty socket (the board is slotted).</summary>
        public static Result InstallGear(ExpeditionState s, int socket, int gear)
        {
            if (s.machineRunning || !s.basinFilled || socket < 0 || socket >= Puzzle.SocketCount || gear < 0 || gear >= Puzzle.GearCount) return new Result(Outcome.None);
            if (!s.gearsHave[gear] || s.SocketOf(gear) >= 0 || s.sockets[socket] >= 0) return new Result(Outcome.None);
            s.sockets[socket] = gear;
            return new Result(Outcome.GearInstalled, socket, gear);
        }

        /// <summary>Takes the gear off a socket (the stud chooser's "Tháo" button; sockets 0 and 3 do it straight from Use).</summary>
        public static Result RemoveGear(ExpeditionState s, int socket)
        {
            if (s.machineRunning || socket < 0 || socket >= Puzzle.SocketCount || s.sockets[socket] < 0) return new Result(Outcome.None);
            int g = s.sockets[socket];
            s.sockets[socket] = -1;
            return new Result(Outcome.GearRemoved, socket, g);
        }

        static Result StartMachine(ExpeditionState s)
        {
            if (!s.waterReachedWheel) return new Result(Outcome.MachineNoPower);
            if (!Puzzle.SocketsFull(s)) return new Result(Outcome.MachineMissingGears, -1, InstalledCount(s));
            int cmp = Puzzle.RatioCompare(s);
            if (cmp < 0) { s.machineFails++; return new Result(Outcome.MachineJam, -1, 0, "Trục ra quay quá chậm — bộ hãm kẹt lại."); }
            if (cmp > 0) { s.machineFails++; return new Result(Outcome.MachineOverspeed, -1, 0, "Trục ra quay quá nhanh — bộ hãm nhả ra."); }
            s.machineRunning = true;
            Checkpoint(s, 4);
            return new Result(Outcome.MachineStarted);
        }

        // ================================================================== sanctuary
        static Result TurnMainValve(ExpeditionState s, int k)
        {
            if (s.poolFilled) return new Result(Outcome.Locked, k);
            var order = Solutions.RegulatorOrder(s);
            if (order[s.finalStep] != k)
            {
                s.finalStep = 0;
                return new Result(Outcome.FinalValveWrong, k, 0, "Sai thứ tự — ba bánh van xoay về vị trí cũ.");
            }
            s.finalStep++;
            if (s.finalStep < Puzzle.MainValves) return new Result(Outcome.FinalValveTurned, k, s.finalStep);
            s.poolFilled = true;
            s.dioramaRead = true;           // whoever opened them in order knows the sequence
            s.chapter = 2;
            s.checkpoint = 5;
            return new Result(Outcome.PoolFilled, k, s.finalStep);
        }

        // ================================================================== chapter II
        public static Result SetDrawer(ExpeditionState s, int d0, int d1, int d2)
        {
            if (s.drawerOpen || !s.basinFilled) return new Result(Outcome.None);
            s.drawer[0] = ((d0 % 8) + 8) % 8; s.drawer[1] = ((d1 % 8) + 8) % 8; s.drawer[2] = ((d2 % 8) + 8) % 8;
            for (int i = 0; i < 3; i++) if (s.drawer[i] != Puzzle.DrawerCode[i]) return new Result(Outcome.DrawerWrong);
            s.drawerOpen = true;                 // the lens lies inside: taken by hand (I_DrawerLens), not on its own
            return new Result(Outcome.DrawerOpened);
        }

        /// <summary>The focus beam has been held on lumen stone k for the charge time.</summary>
        public static Result ChargeLumen(ExpeditionState s, int k)
        {
            if (k < 0 || k >= Puzzle.LumenStones || s.lumenDone || !NightOrDawn(s) || !FocusActive(s) || !s.gateOpen) return new Result(Outcome.None);
            s.lumenAt[k] = s.seconds;
            int lit = Guide.LumenLit(s);
            if (lit >= Puzzle.LumenStones)
            {
                s.lumenDone = true;
                Checkpoint(s, 6);
                return new Result(Outcome.LumenChain, k, lit);
            }
            return new Result(Outcome.LumenCharged, k, lit);
        }

        /// <summary>The player walked out of forest junction `junction` along the trail marked with direction word `dirWord`.</summary>
        public static Result ForestJunction(ExpeditionState s, int junction, int dirWord)
        {
            if (!s.lumenDone || s.forestDone || junction != s.forestStep) return new Result(Outcome.None);
            if (Solutions.ForestRoute(s)[junction] != dirWord)
            {
                // Khám phá: the trail loops back to the junction just left (value 1); otherwise to the first post
                if (s.Diff.mistakeCost == 0) return new Result(Outcome.ForestWrong, junction, 1, "Lối mòn vòng lại đúng cột đá vừa rời.");
                s.forestStep = 0;
                return new Result(Outcome.ForestWrong, junction, 0, "Lối mòn vòng lại đúng cột đá đầu tiên.");
            }
            s.forestStep++;
            if (s.forestStep < 3) return new Result(Outcome.ForestRight, junction, s.forestStep);
            s.forestDone = true;
            return new Result(Outcome.ForestDone, junction, 3);
        }

        /// <summary>Mai's UV paint mark k came into the UV beam.</summary>
        public static Result SeeMark(ExpeditionState s, int k)
        {
            if (k < 0 || k >= Puzzle.MaiMarks || !UvActive(s) || (s.maiMarks & (1 << k)) != 0) return new Result(Outcome.None);
            s.maiMarks |= 1 << k;
            return new Result(Outcome.MarkSeen, k);
        }

        /// <summary>The focus beam has been held on bronze eye k (k: 0 Bắc, 1 Nam, 2 Đông, 3 Tây).</summary>
        public static Result LightEye(ExpeditionState s, int k)
        {
            if (k < 0 || k >= Puzzle.Eyes || s.eyesDone || !s.fallStopped || !FocusActive(s)) return new Result(Outcome.None);
            var order = Solutions.EyeOrder(s);
            if (order[s.eyesProgress] - 16 != k)
            {
                bool wasLit = false;
                for (int i = 0; i < s.eyesProgress; i++) if (order[i] - 16 == k) wasLit = true;
                if (wasLit) return new Result(Outcome.None);
                // Khám phá: the eyes already lit stay lit (value = progress kept); otherwise they all go out
                if (s.Diff.mistakeCost > 0) s.eyesProgress = 0;
                return new Result(Outcome.EyeWrong, k, s.eyesProgress);
            }
            s.eyesProgress++;
            if (s.eyesProgress < Puzzle.Eyes) return new Result(Outcome.EyeLit, k, s.eyesProgress);
            s.eyesDone = true;
            Checkpoint(s, 8);
            // (bản 7) the observatory and the ring stones are no longer puzzles: the survey team left the armillary set three
            // seasons ago, so the opened bronze door lets the moon onto the pool, the ring stones lock into the moonlit words
            // and the pool drains — one cinematic, then the way down to the cistern is open
            s.armillary = (int[])Solutions.ArmillaryTarget(s).Clone();
            s.moonOnPool = true;
            s.ring = StateMigration.RingSolution();
            s.poolDrained = true;
            return new Result(Outcome.EyesDone, k, s.eyesProgress);
        }

        /// <summary>AR-3: the viewfinder rested on constellation k for two seconds.</summary>
        public static Result SeeConstellation(ExpeditionState s, int k)
        {
            if (k < 0 || k > 7) return new Result(Outcome.None);
            bool newOne = (s.constellationsSeen & (1 << k)) == 0;
            s.constellationsSeen |= 1 << k;
            if (k == Solutions.Constellation(s) && s.starRule && !s.skyRead)
            {
                s.skyRead = true;
                return new Result(Outcome.SkyRead, k, Solutions.ArmillaryTarget(s)[0] * 8 + Solutions.ArmillaryTarget(s)[1]);
            }
            if (s.constellationsSeen == 0xFF && !s.secrets[6]) return Secret(s, 6);
            return newOne ? new Result(Outcome.ConstellationSeen, k) : new Result(Outcome.None, k);
        }

        public static Result PlaceTablets(ExpeditionState s, int[] slots)
        {
            if (!s.tablets || s.tabletDoorOpen || slots == null || slots.Length != Puzzle.TabletSlots) return new Result(Outcome.None);
            s.tabletTries++;
            if (Puzzle.TabletsCorrect(slots))
            {
                s.tabletDoorOpen = true;
                return new Result(Outcome.TabletDoorOpened);
            }
            int right = 0;
            for (int i = 0; i < Puzzle.TabletSlots; i++) if (slots[i] == Puzzle.TabletOrder[i]) right++;
            return new Result(Outcome.TabletsWrong, -1, right);
        }

        /// <summary>Gameplay trigger volumes: TRIG_SteleRoom, and the forest exits TRIG_J&lt;junction&gt;_&lt;dirWord&gt;.</summary>
        public static Result EnterTrigger(ExpeditionState s, string id)
        {
            if (id == "TRIG_Camp" || id == "TRIG_CampSouth")
            {
                if (!s.poolDrained || s.surveyCamp) return new Result(Outcome.None);
                s.surveyCamp = true;
                Checkpoint(s, 10);
                return new Result(Outcome.CampReached);
            }
            if (id == "TRIG_SteleRoom")
            {
                if (!s.tabletDoorOpen || s.steleRoom) return new Result(Outcome.None);
                s.steleRoom = true;
                return new Result(Outcome.SteleRoomEntered);
            }
            if (Starts(id, "TRIG_J") && id.Length >= 9)
            {
                int us = id.IndexOf('_', 6);
                int j, w;
                if (us > 6 && int.TryParse(id.Substring(6, us - 6), out j) && int.TryParse(id.Substring(us + 1), out w)) return ForestJunction(s, j, w);
            }
            return new Result(Outcome.None);
        }

        // ================================================================== chapter III
        public static Result DigFragment(ExpeditionState s, int k)
        {
            if (s.chapter < 3 || k < 0 || k >= Puzzle.Fragments || s.fragments[k]) return new Result(Outcome.None);
            s.fragments[k] = true;
            return new Result(Outcome.FragmentFound, k, ExpeditionState.Count(s.fragments));
        }

        public static Result AssembleStele(ExpeditionState s)
        {
            if (s.steleRestored || ExpeditionState.Count(s.fragments) < Puzzle.Fragments) return new Result(Outcome.None);
            s.steleRestored = true;
            return new Result(Outcome.SteleRestored);
        }

        static readonly string[] SteleFaceIds = { "stele_front", "stele_left", "stele_right", "stele_back" };

        /// <summary>AR-5 (or the desk): face 0 front, 1 left, 2 right, 3 back. The back is copied either way but only read in
        /// full when at least 22 of the 24 glyphs are right in the dictionary.</summary>
        public static Result ReadSteleFace(ExpeditionState s, int face)
        {
            if (!s.steleRestored || face < 0 || face > 3) return new Result(Outcome.None);
            s.steleFaces[face] = true;
            Lexicon.Read(s, SteleFaceIds[face]);
            if (face == 3) return CheckSteleBack(s);
            return new Result(Outcome.SteleFaceRead, face);
        }

        /// <summary>From the journal's rubbing of the back face, once the dictionary is good enough.</summary>
        public static Result ConfirmSteleBack(ExpeditionState s)
        {
            if (!s.steleFaces[3] || s.steleBackRead) return new Result(Outcome.None);
            return CheckSteleBack(s);
        }

        static Result CheckSteleBack(ExpeditionState s)
        {
            int n = Lexicon.CorrectCount(s);
            if (n < Puzzle.TrueEndingWords) return new Result(Outcome.SteleBackPartial, 3, n);
            bool first = !s.steleBackRead;
            s.steleBackRead = true;
            return first ? new Result(Outcome.SteleBackRead, 3, n) : new Result(Outcome.None);
        }

        static Result OpenStarSluice(ExpeditionState s)
        {
            if (s.chapter != 3 || s.ritualDone || Puzzle.SluiceOpen(s, s.seconds)) return new Result(Outcome.None);
            if (!Puzzle.RitualTimed(s) && Puzzle.RitualStage(s, s.seconds) != Puzzle.RitualStages - 1)
                // bản 8, the waiting drum: the gate is only worth opening at the fourth opening; before that the lever
                // lifts it and lets it fall again (no water spent, nothing to undo)
                return new Result(Outcome.SluiceEarly, Puzzle.RitualStage(s, s.seconds), 0,
                    "Cửa phai nhấc lên rồi lại sập xuống — chưa đến lúc. Nước chỉ cần cho cánh sao cuối: mở cửa phai khi trống mặt trời đã quay tới nấc thứ tư.");
            s.sluiceOpenedAt = s.seconds;
            int stage = Puzzle.RitualStage(s, s.seconds);
            if (stage != Puzzle.RitualStages - 1) return new Result(Outcome.SluiceEarly, stage, 0, "Nước dâng vào bể ngôi sao, nhưng sẽ rút khi trống mặt trời quay sang nấc khác — chưa phải nấc cuối.");
            return new Result(Outcome.SluiceOpened, stage);
        }

        /// <summary>The three dawn mirrors have held their beams on the star basin for Puzzle.LightHoldSeconds in this drum
        /// stage (and, for the last stage, with water standing in the basin).</summary>
        public static Result RitualSegment(ExpeditionState s, int stage)
        {
            if (s.chapter != 3 || s.ritualDone || stage < 0 || stage >= Puzzle.RitualStages || s.ritualLit[stage]) return new Result(Outcome.None);
            if (Puzzle.RitualStage(s, s.seconds) != stage || !Puzzle.RitualStageCorrect(s, stage)) return new Result(Outcome.None);
            if (stage == Puzzle.RitualStages - 1 && !Puzzle.SluiceOpen(s, s.seconds)) return new Result(Outcome.None);
            s.ritualLit[stage] = true;
            if (Puzzle.RitualLitCount(s) < Puzzle.RitualStages) return new Result(Outcome.RitualSegment, stage, Puzzle.RitualLitCount(s));
            s.ritualDone = true;
            s.ending = 1;
            s.chapter = 4;
            if (s.fallStopped) s.fallReopened = true;          // bản 8: the restored site opens the gate above the fall again
            return new Result(Outcome.RitualDone, stage, Puzzle.RitualStages);
        }

        // ================================================================== reading and the dictionary
        public static Result ReadInscription(ExpeditionState s, string insId, bool viaAr)
        {
            int i = Lexicon.IndexOf(insId);
            if (i < 0) return new Result(Outcome.None);
            var ins = Lexicon.All[i];
            if (!viaAr)
            {
                string why = Lexicon.CannotRead(s, ins);
                if (why != null) return new Result(Outcome.CannotRead, i, 0, why);
            }
            bool first = Lexicon.Read(s, insId);
            if (insId == "rub_board") { /* tutorial */ }
            if (insId == "diorama_north") s.dioramaRead = true;
            if (insId == "uv6" && !s.secrets[0]) { s.secrets[0] = true; return new Result(Outcome.SecretFound, 0, i); }
            if (insId == "uv7" && !s.secrets[1]) { s.secrets[1] = true; return new Result(Outcome.SecretFound, 1, i); }
            return new Result(Outcome.ReadInscription, i, first ? 1 : 0);
        }

        /// <summary>AR-1 / desk: the grazing light revealed the back of the disc.</summary>
        public static bool RecordClue(ExpeditionState s, bool viaAr)
        {
            bool first = !s.clue;
            s.disc = true;
            s.clue = true;
            s.backSeen = true;
            if (viaAr) s.arUsed = true;
            Lexicon.Read(s, "disc_back");
            return first;
        }

        public static void MarkAr(ExpeditionState s, int scene, bool phone)
        {
            if (scene < 1 || scene > 7) return;
            if (phone) { s.arMask |= 1 << scene; s.arUsed = true; }
            else s.deskMask |= 1 << scene;
        }

        /// <summary>Dictionary: assign a word-bank meaning to a glyph. Confirms the group when all four are right.</summary>
        public static Result AssignGlyph(ExpeditionState s, int glyph, int word)
        {
            int grp = Lexicon.Assign(s, glyph, word);
            if (grp < 0) return new Result(Outcome.None, glyph, word);
            return new Result(Outcome.DictionaryGroup, grp, ExpeditionState.Count(s.groupDone));
        }

        // ================================================================== optional
        static Result UseShrine(ExpeditionState s, int shrine, int part)
        {
            if (!Puzzle.ShrineOpen(s, shrine)) return new Result(Outcome.ShrineClosed, shrine);
            if (s.shrineDone[shrine]) return new Result(Outcome.Locked, shrine);
            if (s.shrineStart[shrine] < 0) s.shrineStart[shrine] = s.seconds;
            int kind = Puzzle.ShrineKind[shrine], off = Puzzle.ShrineOffset[shrine];
            if (kind == 4) return StrikeBell(s, shrine, part);
            if (kind == 5) return FocusActive(s) ? Result.Info("Giữ chùm sáng hội tụ vào đá một lúc.") : new Result(Outcome.NeedFocus, shrine);
            s.shrinePos[off + part] = (s.shrinePos[off + part] + 1) % Puzzle.ShrineSteps(shrine);
            if (Puzzle.ShrineCorrect(s, shrine)) return SolveShrine(s, shrine);
            return new Result(Outcome.ShrinePartMoved, shrine, part * 16 + s.shrinePos[off + part]);
        }

        static Result StrikeBell(ExpeditionState s, int shrine, int bell)
        {
            int off = Puzzle.ShrineOffset[shrine];
            // the Aster motif (forest bells only) is followed independently of the shrine answer
            Result motif = new Result(Outcome.None);
            if (shrine == 4)
            {
                if (Puzzle.AsterMotif[s.motifProgress] == bell) s.motifProgress++;
                else s.motifProgress = Puzzle.AsterMotif[0] == bell ? 1 : 0;
                if (s.motifProgress >= Puzzle.AsterMotif.Length)
                {
                    s.motifProgress = 0;
                    if (!s.secrets[5]) { s.secrets[5] = true; motif = new Result(Outcome.MotifPlayed, 5, bell); }
                }
            }
            var a = Solutions.ShrineAnswer(s, shrine);
            int p = s.shrinePos[off];
            if (a[p] == bell)
            {
                s.shrinePos[off] = p + 1;
                if (s.shrinePos[off] >= a.Length) return SolveShrine(s, shrine);
                return motif.outcome != Outcome.None ? motif : new Result(Outcome.BellStruck, shrine, bell);
            }
            s.shrinePos[off] = a[0] == bell ? 1 : 0;
            if (motif.outcome != Outcome.None) return motif;
            return new Result(p > 0 ? Outcome.BellReset : Outcome.BellStruck, shrine, bell);
        }

        /// <summary>Lumen run (shrine 5): the focus beam charged run stone k.</summary>
        public static Result ChargeRunStone(ExpeditionState s, int k)
        {
            const int shrine = 5;
            if (k < 0 || k >= Puzzle.ShrineParts[shrine] || !Puzzle.ShrineOpen(s, shrine) || s.shrineDone[shrine] || !FocusActive(s)) return new Result(Outcome.None);
            if (s.shrineStart[shrine] < 0) s.shrineStart[shrine] = s.seconds;
            int off = Puzzle.ShrineOffset[shrine];
            s.shrinePos[off + k] = (int)Math.Floor(s.seconds * 10f) + 1;   // tenths of a second (0 = never)
            float window = s.Diff.lumenSeconds * 1.5f;
            int lit = 0;
            for (int i = 0; i < Puzzle.ShrineParts[shrine]; i++)
            {
                int t = s.shrinePos[off + i];
                if (t > 0 && s.seconds - (t - 1) / 10f < window) lit++;
            }
            if (lit >= Solutions.ShrineAnswer(s, shrine)[0]) return SolveShrine(s, shrine);
            return new Result(Outcome.LumenCharged, 100 + k, lit);
        }

        static Result SolveShrine(ExpeditionState s, int shrine)
        {
            s.shrineDone[shrine] = true;
            float t = s.seconds - Math.Max(0f, s.shrineStart[shrine]);
            if (s.shrineBest[shrine] <= 0f || t < s.shrineBest[shrine]) s.shrineBest[shrine] = t;
            int artifact = shrine < Puzzle.BaseShrines ? shrine : -1;
            if (artifact >= 0) s.artifacts[artifact] = true;
            return new Result(Outcome.ShrineSolved, shrine, artifact);
        }

        /// <summary>Secrets found by the runtime (AR showcase, photo mode, sky).</summary>
        public static Result Secret(ExpeditionState s, int k)
        {
            if (k < 0 || k >= Puzzle.Secrets || s.secrets[k]) return new Result(Outcome.None);
            if (k == 2 && !s.artifacts[7]) return new Result(Outcome.None);
            if (k == 3 && !s.artifacts[0]) return new Result(Outcome.None);
            if (k == 4 && !s.artifacts[10]) return new Result(Outcome.None);
            s.secrets[k] = true;
            return new Result(Outcome.SecretFound, k);
        }

        // ================================================================== time
        /// <summary>Advances play time and returns what happened on its own (the reservoir finished refilling, a lock
        /// released). Call once per frame or so from the runtime with the elapsed seconds.</summary>
        public static List<Result> Tick(ExpeditionState s, float dt)
        {
            var events = new List<Result>();
            if (dt > 0f) s.seconds += dt;
            if (s.reservoirLow && s.refillAt > 0f && s.seconds >= s.refillAt && s.valveNotch <= Puzzle.ValveTarget)
            {
                s.reservoirLow = false;
                s.refillAt = 0f;
                var r = new Result(Outcome.ReservoirRefilled);
                r.waterConnected = CheckWater(s);
                events.Add(r);
            }
            if (s.torchOn && s.flashlight && s.battery >= 0f && s.Diff.batterySeconds > 0f && dt > 0f)
            {
                s.battery = Math.Max(0f, s.battery - dt * (s.lens == 2 ? 2f : 1f));
                if (s.battery <= 0f) { s.torchOn = false; events.Add(Result.Info("Đèn pin hết điện — giữ R để quay sạc.")); }
            }
            return events;
        }

        /// <summary>Cranking the dynamo for dt seconds (the torch is off meanwhile).</summary>
        public static void Crank(ExpeditionState s, float dt)
        {
            float full = s.Diff.batterySeconds;
            if (full <= 0f || !s.flashlight) return;
            if (s.battery < 0f) s.battery = full;
            s.battery = Math.Min(full, s.battery + dt * 60f / s.Diff.crankSecondsPerMinute);
        }

        public static float BatteryFraction(ExpeditionState s)
        {
            float full = s.Diff.batterySeconds;
            if (full <= 0f || s.battery < 0f) return 1f;
            return Math.Max(0f, Math.Min(1f, s.battery / full));
        }

        /// <summary>Switch to the next lens the player owns (thường → hội tụ → tím).</summary>
        public static int CycleLens(ExpeditionState s)
        {
            for (int i = 1; i <= 3; i++)
            {
                int l = (s.lens + i) % 3;
                if (l == 0 || (l == 1 && s.focusLens) || (l == 2 && s.uvLens)) { s.lens = l; return l; }
            }
            return s.lens;
        }

        /// <summary>After the ending: switch the epilogue between day and night.</summary>
        public static void SetEpilogueNight(ExpeditionState s, bool night)
        {
            if (s.chapter >= 4) s.epilogueNight = night;
        }
    }
}
