// Ruins of Aster — where the guiding firefly leads (every chapter since bản 8), and when it comes by itself (pure C#).
// The firefly is a navigation aid, not a puzzle hint: it leads to the place of the current step (the first missing tool,
// the gate rings, the temple, the valve…), never to the answer.
using System.Collections.Generic;

namespace Aster.Core
{
    public static class FireflyPlan
    {
        /// <summary>The guide flies in every chapter (bản 8; it used to stay in chapter I only).</summary>
        public static bool InChapter(ExpeditionState s) { return s != null && s.chapter >= 1 && s.chapter <= 4; }   // bản 8: every chapter

        /// <summary>Seconds without progress, far from the goal, before the firefly comes by itself (0 = only when called).</summary>
        public static float AutoAfter(ExpeditionState s)
        {
            switch ((Mode)s.difficulty)
            {
                case Mode.Explore: return 100f;
                case Mode.Archaeologist: return 210f;
                default: return 0f;                      // Học giả: only from the hint panel / G
            }
        }

        /// <summary>A walk farther than this from the goal counts as "lost"; closer, the player knows where to look.</summary>
        public const float NearGoal = 7f;

        /// <summary>Interactables the firefly may lead to for the current step (the nearest one present in the world is
        /// used). Null when the step is done somewhere else (in the bag, in AR) or happens on its own.</summary>
        public static string[] Targets(ExpeditionState s)
        {
            if (!InChapter(s)) return null;
            switch (Guide.CurrentStage(s))
            {
                case Stage.Camp:
                    {
                        var l = new List<string>();
                        if (!s.journal) l.Add("I_Journal");
                        if (!s.flashlight) l.Add("I_Flashlight");
                        if (!s.rubKit) l.Add("I_RubKit");
                        return l.Count > 0 ? l.ToArray() : null;
                    }
                case Stage.RubBoard: return new[] { "I_Ins_rub_board" };
                case Stage.Disc: return new[] { "I_Disc" };
                case Stage.Clue: return null;                                    // the disc is read in the bag (AR)
                case Stage.Gate: return new[] { "I_Dial1" };
                case Stage.Light: return new[] { s.shutterOpen ? "I_Mirror0" : "I_ShutterLever" };
                case Stage.Handle: return new[] { "I_Handle" };
                case Stage.Valve: return new[] { "I_Valve" };
                case Stage.Network: return new[] { "I_Turn0" };
                case Stage.Gears:
                    {
                        var l = new List<string>();
                        for (int i = 0; i < Puzzle.GearCount; i++)
                            if (!s.gearsHave[i] && Rules.Reachable(s, "I_Gear" + i)) l.Add("I_Gear" + i);
                        if (l.Count == 0) l.Add("I_Socket0");
                        return l.ToArray();
                    }
                case Stage.Machine: return new[] { "I_MachineLever" };
                case Stage.Diorama: return new[] { "I_Diorama" };
                case Stage.MainValves: return new[] { "I_FinalValve" + (Puzzle.MainValves / 2) };
                // bản 8: chapter II and after — to the place, never to the answer
                case Stage.Torch: return new[] { "I_Flashlight" };
                case Stage.Drawer: return new[] { s.drawerOpen ? "I_DrawerLens" : "I_Drawer" };
                case Stage.Lumen: return new[] { "I_Lumen0" };
                case Stage.Forest: return new[] { "I_Ins_forest_route" };
                case Stage.UvLens: return new[] { "I_Backpack" };
                case Stage.UvLines: case Stage.FallGate: return new[] { "I_FallGate" };
                case Stage.Eyes: return new[] { "I_Ins_eyes_order" };              // the carving on the door, not the next eye
                case Stage.Cistern: return new[] { "I_Recorder" };
                case Stage.Tablets: return new[] { "I_TabletDoor" };
                case Stage.Rest: return new[] { "I_Bedroll" };
                case Stage.Dig: return new[] { ExpeditionState.Count(s.fragments) >= Puzzle.Fragments ? "I_Stele" : "I_DigSite" };
                case Stage.Stele: return new[] { "I_Stele" };
                case Stage.Ritual: return new[] { "I_DawnMirror0" };
                case Stage.Sluice: return new[] { "I_ForestSluice" };
                default: return null;
            }
        }

        /// <summary>Why the firefly cannot lead right now (null = it can).</summary>
        public static string Refusal(ExpeditionState s)
        {
            if (!InChapter(s)) return "Đom đóm chưa thể dẫn đường lúc này.";
            if (Guide.CurrentStage(s) == Stage.Clue) return "Bước này không cần đi đâu: mở Túi đồ › Đĩa đá › Soi ánh sáng nghiêng.";
            if (Targets(s) == null) return "Đom đóm không biết nơi nào để dẫn tới lúc này.";
            return null;
        }
    }
}
