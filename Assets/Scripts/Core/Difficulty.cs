// Ruins of Aster — difficulty modes and the seeded per-save solutions (pure C#).
using System;

namespace Aster.Core
{
    public enum Mode { Explore = 0, Archaeologist = 1, Scholar = 2 }

    /// <summary>Everything that changes between Khám phá, Khảo cổ (default) and Học giả. bản 7: the three modes differ on
    /// five clear axes, shown as the same rows on every card of the difficulty screen (Rows): guidance (objectives, hints,
    /// the firefly), the dictionary, the cost of a mistake, time windows and fixed or per-save answers.</summary>
    public sealed class Difficulty
    {
        public Mode mode;
        public string name, blurb;
        public int stars;               // 1..3 on the difficulty card
        public string tagline;          // who the mode is for
        public int mistakeCost;         // 0 a wrong step keeps the progress (forest: back to that junction; eyes: the lit ones
                                        // stay) · 1 the puzzle starts over · 2 it starts over and the gate dials jam
        public float refillSeconds;     // the source reservoir refills this long after an overflow
        public int gearFixAfter;        // failed machine starts before the objective names the gear to swap (0 = never)
        public int objectiveDetail;     // 0 full sentence, 1 zone + short task, 2 none (journal only)
        public int hintTiers;           // highest tier offered: 3 = observe › principle › solution, 1 = observe only
        public float hintCooldown;      // seconds between tiers
        public bool perGlyphHelp;       // dictionary marks single glyphs right / wrong after 2 sightings
        public int autoDictionary;      // 0 the player fills every meaning · 1 a teaching inscription writes the meanings it
                                        // shows in context into the dictionary · 2 so do the survey team's pages
        public bool decoyWords;         // word bank gets 4 decoy meanings
        public bool randomized;         // solutions come from the save seed
        public float batterySeconds;    // 0 = unlimited
        public float crankSecondsPerMinute;   // seconds of cranking for one minute of light
        public float lumenSeconds;      // how long a lumen stone keeps glowing
        public float ritualStageSeconds;   // 0 = the sun drum waits for the explorer (bản 8: Khám phá, Khảo cổ)
        public float cloudFactor;       // longer (1.3) or shorter (0.7) sun windows between clouds
        public bool gateLockout;        // 3 wrong pulls lock the gate dials for 30 s
        public bool stageMarkers;       // dawn ritual shows the sun notches on the dial
        public float cisternCycle;      // seconds for one flood cycle in the cistern (0 = no tide: the two-chapter cut walks the cistern)

        static readonly Difficulty[] Table =
        {
            new Difficulty { mode = Mode.Explore, name = "Khám phá", blurb = "Mục tiêu đầy đủ, gợi ý tức thì, từ điển tự điền mọi chữ đã học, đèn pin không hết pin.",
                stars = 1, tagline = "Thong thả theo câu chuyện", mistakeCost = 0, refillSeconds = 20f, gearFixAfter = 1,
                objectiveDetail = 0, hintTiers = 3, hintCooldown = 0f, perGlyphHelp = true, autoDictionary = 2, decoyWords = false, randomized = false,
                batterySeconds = 0f, crankSecondsPerMinute = 3f, lumenSeconds = 45f, ritualStageSeconds = 0f, cloudFactor = 1.3f,
                gateLockout = false, stageMarkers = true, cisternCycle = 0f },
            new Difficulty { mode = Mode.Archaeologist, name = "Khảo cổ", blurb = "Cách chơi chuẩn: mục tiêu ngắn, gợi ý ba mức, từ điển tự ghi các chữ đã được dạy kèm hình, đèn pin 6 phút.",
                stars = 2, tagline = "Cách chơi chuẩn, cân bằng", mistakeCost = 1, refillSeconds = 60f, gearFixAfter = 2,
                objectiveDetail = 1, hintTiers = 3, hintCooldown = 90f, perGlyphHelp = true, autoDictionary = 1, decoyWords = false, randomized = false,
                batterySeconds = 360f, crankSecondsPerMinute = 5f, lumenSeconds = 32f, ritualStageSeconds = 0f, cloudFactor = 1f,
                gateLockout = false, stageMarkers = true, cisternCycle = 0f },
            new Difficulty { mode = Mode.Scholar, name = "Học giả", blurb = "Không mục tiêu trên màn hình, chỉ gợi ý mức 1, lời giải đổi theo lượt chơi, từ điển có từ nhiễu.",
                stars = 3, tagline = "Tự giải mã, không ai chỉ đường", mistakeCost = 2, refillSeconds = 90f, gearFixAfter = 0,
                objectiveDetail = 2, hintTiers = 1, hintCooldown = 300f, perGlyphHelp = false, autoDictionary = 0, decoyWords = true, randomized = true,
                batterySeconds = 180f, crankSecondsPerMinute = 8f, lumenSeconds = 20f, ritualStageSeconds = 90f, cloudFactor = 0.7f,
                gateLockout = true, stageMarkers = false, cisternCycle = 0f },
        };

        /// <summary>The comparison rows of the difficulty card (label, value) — the same labels in the same order for
        /// every mode, so the three cards read side by side.</summary>
        public string[][] Rows()
        {
            return new[]
            {
                new[] { "Mục tiêu", objectiveDetail == 0 ? "đầy đủ, ghi rõ việc tiếp theo" : objectiveDetail == 1 ? "ngắn gọn: nơi đến + việc chính" : "không có — chỉ có nhật ký" },
                new[] { "Gợi ý", hintTiers >= 3 ? (hintCooldown <= 0f ? "3 mức, mở ngay" : "3 mức, mỗi mức chờ " + Minutes(hintCooldown)) : "chỉ mức 1, chờ " + Minutes(hintCooldown) },
                new[] { "Đom đóm", mode == Mode.Explore ? "tự bay đến khi bạn lạc" : mode == Mode.Archaeologist ? "tự đến khi lạc lâu" : "chỉ đến khi gọi" },
                new[] { "Từ điển", autoDictionary >= 2 ? "tự điền mọi chữ đã học" : autoDictionary == 1 ? "tự ghi chữ được dạy kèm hình" : "tự điền tay, có từ nhiễu" },
                new[] { "Khi làm sai", mistakeCost == 0 ? "giữ phần đã làm đúng" : mistakeCost == 1 ? "câu đố làm lại từ đầu" : "làm lại từ đầu, cổng đá kẹt 30 giây" },
                new[] { "Thời gian", "đá sáng " + (int)lumenSeconds + " giây · " + (ritualStageSeconds > 0f ? "lễ " + (int)ritualStageSeconds + " giây/nấc" : "lễ không giới hạn") },
                new[] { "Đèn pin", batterySeconds <= 0f ? "không bao giờ hết" : Minutes(batterySeconds) + " mỗi lần sạc" },
                new[] { "Lời giải", randomized ? "đổi theo từng lượt chơi" : "cố định như bản đồ gốc" },
            };
        }

        static string Minutes(float seconds)
        {
            if (seconds < 60f) return (int)seconds + " giây";
            float m = seconds / 60f;
            return (Math.Abs(m - Math.Round(m)) < 0.01f ? ((int)Math.Round(m)).ToString() : m.ToString("0.#").Replace('.', ',')) + " phút";
        }

        public static Difficulty Get(Mode m) { return Table[Math.Max(0, Math.Min(2, (int)m))]; }
        public static Difficulty Of(ExpeditionState s) { return Get(s == null ? Mode.Archaeologist : (Mode)s.difficulty); }
        public static int Count { get { return Table.Length; } }

        /// <summary>The player may lower the difficulty during a run, never raise it.</summary>
        public static bool CanChange(ExpeditionState s, Mode to)
        {
            return (int)to <= s.difficulty;
        }
    }

    /// <summary>Per-save puzzle answers. A normal game (seed 0, not randomized) uses the canonical answers the art was built
    /// around; Học giả and New Game+ derive every answer that is not fixed by geometry from the save seed.</summary>
    public static class Solutions
    {
        // A seed is only drawn for Học giả and New Game+; the answers stay tied to it even if the player later lowers the
        // difficulty, so clues already read (gate order, regulator, eyes, constellation…) never stop matching their puzzles.
        static bool Rand(ExpeditionState s) { return s != null && s.seed != 0; }

        static Rng R(ExpeditionState s, int salt) { return new Rng(s.seed * 31 + salt); }

        // gate symbols: 0 Lá, 1 Nước, 2 Mặt trời
        public static int[] GateOrder(ExpeditionState s)
        {
            if (!Rand(s)) return new[] { 0, 1, 2 };
            return R(s, 1).Shuffle(new[] { 0, 1, 2 });
        }

        /// <summary>Gate symbol (0 Lá, 1 Nước, 2 Mặt trời, 3 Núi) → word id.</summary>
        public static int SymbolWord(int symbol)
        {
            switch (symbol) { case 0: return 2; case 1: return 1; case 2: return 0; case 3: return 3; default: return -1; }
        }

        public static int[] GateOrderWords(ExpeditionState s)
        {
            var o = GateOrder(s);
            return new[] { SymbolWord(o[0]), SymbolWord(o[1]), SymbolWord(o[2]) };
        }

        /// <summary>Two-stage gear target as (turns of the output, turns of the wheel): 4:1 normally, else 5:2 or 7:2.</summary>
        public static int[] GearTarget(ExpeditionState s)
        {
            if (!Rand(s)) return new[] { 4, 1 };
            var opts = new[] { new[] { 4, 1 }, new[] { 5, 2 }, new[] { 7, 2 } };
            return opts[R(s, 2).Range(0, 3)];
        }

        /// <summary>Order (0-based gate indices) in which the three regulator gates must be opened.</summary>
        public static int[] RegulatorOrder(ExpeditionState s)
        {
            if (!Rand(s)) return new[] { 1, 2, 0 };
            return R(s, 3).Shuffle(new[] { 0, 1, 2 });
        }

        /// <summary>Directions (word ids 16 Bắc .. 19 Tây) to take at the three forest junctions. The forest is built for the
        /// canonical route; randomized games mirror it by relabelling which way the posts point (handled by the art: each
        /// junction has an exit in every direction it names).</summary>
        public static int[] ForestRoute(ExpeditionState s)
        {
            return new[] { 19, 16, 19 };        // Tây, Bắc, Tây — fixed by the trail geometry
        }

        /// <summary>Order in which the four bronze eyes (word ids of their directions) must be lit.</summary>
        public static int[] EyeOrder(ExpeditionState s)
        {
            if (!Rand(s)) return new[] { 18, 17, 19, 16 };     // Đông, Nam, Tây, Bắc
            return R(s, 5).Shuffle(new[] { 16, 17, 18, 19 });
        }

        /// <summary>Which of the 8 constellations the observatory stele names (0..7).</summary>
        public static int Constellation(ExpeditionState s)
        {
            if (!Rand(s)) return 2;
            return R(s, 6).Range(0, 8);
        }

        /// <summary>Direction word in which that constellation stands in the AR sky (constellation k sits at azimuth k*45°,
        /// 0 = Bắc, 2 = Đông, 4 = Nam, 6 = Tây).</summary>
        public static int ConstellationDirWord(ExpeditionState s)
        {
            int k = Constellation(s);
            int quarter = ((k + 1) / 2) % 4;          // nearest cardinal direction
            return new[] { 16, 18, 17, 19 }[quarter];
        }

        /// <summary>Armillary ring settings (azimuth notch, altitude notch) that the constellation's coordinates give.</summary>
        public static int[] ArmillaryTarget(ExpeditionState s)
        {
            int k = Constellation(s);
            return new[] { k, Puzzle.ConstellationAltitude[k] };
        }

        /// <summary>Dawn ritual: notches (0..7) of the three dawn mirrors for drum stage 0..3. Fixed by the sanctuary's geometry
        /// (each opening of the sun drum sends the light in from its own direction), so never randomized; the LightModel test
        /// checks these against layout.json.</summary>
        public static readonly int[][] RitualTable = { new[] { 2, 3, 2 }, new[] { 3, 1, 3 }, new[] { 2, 3, 3 }, new[] { 1, 2, 4 } };

        public static int[] RitualNotches(ExpeditionState s, int stage)
        {
            return (int[])RitualTable[Math.Max(0, Math.Min(3, stage))].Clone();
        }

        /// <summary>Shrine answers. Mirror maze, shadow room and the lumen run are fixed by their rooms; the lock boards, the
        /// clocks and the bells take their answer from the carved plaque, so they change with the seed.</summary>
        public static int[] ShrineAnswer(ExpeditionState s, int shrine)
        {
            int[][] canonical =
            {
                new[] { 3, 3, 1 },          // 0 mirror maze: three small mirrors (0..3), fixed by layout.MAZE
                new[] { 2, 0, 1 },          // 1 lock boards (0..2)
                new[] { 5, 2 },             // 2 gear clock: hour hand, minute hand (0..7)
                new[] { 3, 1, 2 },          // 3 shadow room: three statues (0..3)
                new[] { 0, 4, 2, 6, 7 },    // 4 bell stones: strike order (pitches 0..7)
                new[] { 8 },                // 5 lumen run: stones to light before the first fades
                new[] { 3, 6 },             // 6 water clock (New Game+)
                new[] { 7, 1, 5, 3, 0, 6 }, // 7 star bells (New Game+)
            };
            var c = (int[])canonical[shrine].Clone();
            int kind = Puzzle.ShrineKind[shrine];
            if (!Rand(s) || kind == 0 || kind == 3 || kind == 5) return c;
            var r = R(s, 40 + shrine);
            int steps = Puzzle.ShrineSteps(shrine);
            for (int i = 0; i < c.Length; i++) c[i] = r.Range(0, steps);
            if (kind == 4) for (int i = 1; i < c.Length; i++) if (c[i] == c[i - 1]) c[i] = (c[i] + 3) % steps;   // no repeated strike
            return c;
        }
    }
}
