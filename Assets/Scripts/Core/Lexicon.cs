// Ruins of Aster — the Aster script: 24 ideograms in 6 groups of 4, 8 octal digits, pictograms, every inscription in the
// world and the player's dictionary (pure C#). A glyph is a SHAPE (index 0..23, drawn from the glyph atlas); its MEANING is
// a word (index 0..23). In a normal game shape i means word i; New Game+ shuffles meanings inside each group.
using System;
using System.Collections.Generic;
using System.Text;

namespace Aster.Core
{
    public enum Ink { Carved, Uv, Paper, Reflection, Ar }

    public enum SymKind { Word, Digit, Pict, Sep }

    /// <summary>One sign in an inscription: a word (rendered with the glyph that carries that meaning), an octal digit,
    /// a pictogram (a small carved picture that gives context) or a separator dot.</summary>
    public struct Sym
    {
        public SymKind kind;
        public int value;
        public Sym(SymKind k, int v) { kind = k; value = v; }
        public static Sym W(int word) { return new Sym(SymKind.Word, word); }
        public static Sym D(int digit) { return new Sym(SymKind.Digit, digit); }
        public static Sym P(int pict) { return new Sym(SymKind.Pict, pict); }
        public static readonly Sym Dot = new Sym(SymKind.Sep, 0);
    }

    public sealed class Inscription
    {
        public string id, anchor, title, where;
        public Ink ink;
        public int chapter;                 // first chapter in which it can be read
        public Func<ExpeditionState, List<Sym>> text;
        public int[] teaches;               // word ids added to the word bank when read
        public bool optional;
        /// <summary>How the line is read (shown under the rubbing): what each part of it stands for. Null = nothing.</summary>
        public Func<ExpeditionState, string> note;
    }

    public static class Lexicon
    {
        public const int Words = 24, Groups = 6, Digits = 8, Decoys = 4;

        public static readonly string[] GroupNames = { "Nguyên tố", "Hành động", "Liên kết", "Bầu trời", "Phương hướng", "Con người" };

        /// <summary>Word bank: 0..23 real meanings, 24..27 decoys (only offered in Học giả mode).</summary>
        public static readonly string[] WordNames =
        {
            "Nắng", "Nước", "Lá", "Đá",
            "Mở", "Đóng", "Xoay", "Chảy",
            "Trước", "Sau", "Gặp", "Không",
            "Trăng", "Sao", "Ngày", "Đêm",
            "Bắc", "Nam", "Đông", "Tây",
            "Người giữ", "Rừng", "Người đến sau", "Lời hẹn",
            "Lửa", "Gió", "Đất", "Vua",
        };

        // pictograms (cells of the pict atlas, after the 32 glyph cells)
        public const int PSun = 0, PWater = 1, PLeaf = 2, PMountain = 3, PWalkFront = 4, PWalkBack = 5, PAmber = 6, PWheel = 7,
            PBasin = 8, PGear = 9, PGate = 10, PMoonWater = 11, PStars = 12, PKeeper = 13, PTree = 14, PArrow = 15,
            PCompass = 16, PArrival = 17, POpenDoor = 18, PMeet = 19, PValveOpen = 20, PValveShut = 21, PMirror = 22, PStarBasin = 23,
            PConst0 = 24;                                       // 8 constellation shapes 24..31
        public const int Picts = 32;

        public static int GroupOf(int word) { return word / 4; }

        // ------------------------------------------------------------------ meaning permutation (New Game+)
        /// <summary>Meaning carried by glyph shape g in this save.</summary>
        public static int MeaningOf(ExpeditionState s, int glyph)
        {
            if (s == null || s.lexiconPerm == null || s.lexiconPerm.Length != Words) return glyph;
            return s.lexiconPerm[glyph];
        }

        /// <summary>Glyph shape that carries word w in this save.</summary>
        public static int GlyphFor(ExpeditionState s, int word)
        {
            if (s == null || s.lexiconPerm == null || s.lexiconPerm.Length != Words) return word;
            for (int g = 0; g < Words; g++) if (s.lexiconPerm[g] == word) return g;
            return word;
        }

        /// <summary>Shuffle meanings inside each group of four (shapes keep their group so pictograms still help).</summary>
        public static int[] RandomPermutation(int seed)
        {
            var rng = new Rng(seed ^ 0x51ED27);
            var p = new int[Words];
            for (int grp = 0; grp < Groups; grp++)
            {
                var w = new List<int> { grp * 4, grp * 4 + 1, grp * 4 + 2, grp * 4 + 3 };
                // a derangement inside the group so every meaning really moves
                int[] order;
                do { order = rng.Shuffle(w.ToArray()); } while (!Deranged(order, grp * 4));
                for (int k = 0; k < 4; k++) p[grp * 4 + k] = order[k];
            }
            return p;
        }

        static bool Deranged(int[] o, int base_)
        {
            for (int k = 0; k < o.Length; k++) if (o[k] == base_ + k) return false;
            return true;
        }

        // ------------------------------------------------------------------ dictionary
        public static bool GlyphCorrect(ExpeditionState s, int glyph)
        {
            return s.dict[glyph] == MeaningOf(s, glyph);
        }

        public static int CorrectCount(ExpeditionState s)
        {
            int n = 0;
            for (int g = 0; g < Words; g++) if (GlyphCorrect(s, g)) n++;
            return n;
        }

        public static int ConfirmedWords(ExpeditionState s)
        {
            int n = 0;
            for (int grp = 0; grp < Groups; grp++) if (s.groupDone[grp]) n += 4;
            return n;
        }

        /// <summary>Assign a meaning (word bank index, or -1 to clear) to a glyph. Returns the group index that just became
        /// confirmed (all four correct), or -1.</summary>
        public static int Assign(ExpeditionState s, int glyph, int word)
        {
            if (glyph < 0 || glyph >= Words) return -1;
            int grp = GroupOf(glyph);
            if (s.groupDone[grp]) return -1;                    // confirmed groups are locked
            if (word >= 0 && (word >= Words + Decoys || !s.wordKnown[word])) return -1;
            // a word sits on one glyph only: move it
            if (word >= 0)
                for (int g = 0; g < Words; g++) if (g != glyph && s.dict[g] == word && !s.groupDone[GroupOf(g)]) s.dict[g] = -1;
            s.dict[glyph] = word;
            for (int k = 0; k < 4; k++) if (!GlyphCorrect(s, grp * 4 + k)) return -1;
            s.groupDone[grp] = true;
            return grp;
        }

        /// <summary>Khám phá and Khảo cổ: after a glyph has been seen twice the dictionary marks it right or wrong.</summary>
        public static bool ShowsPerGlyphCheck(ExpeditionState s, int glyph)
        {
            return Difficulty.Of(s).perGlyphHelp && s.glyphSightings[glyph] >= 2 && s.dict[glyph] >= 0;
        }

        /// <summary>How much the dictionary fills itself in this save (0 none). New Game+ ("Lời hẹn thứ hai") is about decoding
        /// a shuffled script again, so there the player always fills it.</summary>
        public static int AutoLevel(ExpeditionState s)
        {
            if (s == null || s.newGamePlus) return 0;
            return Difficulty.Of(s).autoDictionary;
        }

        /// <summary>Writes word w into the dictionary on its glyph once that glyph has been seen (the way a careful reader
        /// would note it down). Never touches a locked group. Returns the group that became complete, or -1.</summary>
        public static int AutoLearn(ExpeditionState s, int word)
        {
            if (word < 0 || word >= Words) return -1;
            int g = GlyphFor(s, word);
            if (!s.glyphSeen[g] || s.groupDone[GroupOf(g)] || s.dict[g] == word || !s.wordKnown[word]) return -1;
            return Assign(s, g, word);
        }

        // ------------------------------------------------------------------ inscriptions
        static List<Sym> L(params Sym[] a) { return new List<Sym>(a); }
        static Sym W(int w) { return Sym.W(w); }
        static Sym D(int d) { return Sym.D(d); }
        static Sym P(int p) { return Sym.P(p); }

        /// <summary>Digits of a number in base 8, most significant first (at least `minDigits`).</summary>
        public static List<int> Octal(int value, int minDigits = 1)
        {
            var d = new List<int>();
            int v = Math.Max(0, value);
            do { d.Insert(0, v % 8); v /= 8; } while (v > 0);
            while (d.Count < minDigits) d.Insert(0, 0);
            return d;
        }

        public static string OctalText(int value, int minDigits = 1)
        {
            var sb = new StringBuilder();
            foreach (int k in Octal(value, minDigits)) { if (sb.Length > 0) sb.Append('·'); sb.Append(k); }
            return sb.ToString();
        }

        public static readonly List<Inscription> All = Build();

        static List<Inscription> Build()
        {
            var a = new List<Inscription>();
            // ---------------------------------------------------------- chapter I
            a.Add(new Inscription { id = "rub_board", anchor = "G_RubBoard", title = "Bảng dập của Lê Hạnh", where = "Trại khảo sát, cạnh bàn", ink = Ink.Paper, chapter = 1,
                text = s => L(W(0), P(PSun), Sym.Dot, W(1), P(PWater), Sym.Dot, W(2), P(PLeaf), Sym.Dot, W(3), P(PMountain), Sym.Dot,
                    D(0), D(1), D(2), D(3), D(4), D(5), D(6), D(7)), teaches = new[] { 0, 1, 2, 3 } });
            a.Add(new Inscription { id = "disc_back", anchor = "G_DiscBack", title = "Mặt sau đĩa đá", where = "Đĩa đá cổ (soi bằng ánh sáng nghiêng)", ink = Ink.Ar, chapter = 1,
                text = s => { var o = Solutions.GateOrderWords(s); return L(W(o[0]), W(8), W(o[1]), Sym.Dot, W(o[2]), W(9), P(PWalkFront), P(PWalkBack)); }, teaches = new[] { 8, 9 } });
            a.Add(new Inscription { id = "hall_stele", anchor = "G_HallStele", title = "Bia gương", where = "Đền ánh sáng, bệ cạnh lối vào", ink = Ink.Carved, chapter = 1,
                text = s => L(W(0), P(PMirror), W(6), D(Puzzle.MirrorSolution[0]), Sym.Dot, W(6), D(Puzzle.MirrorSolution[1]), Sym.Dot, P(PAmber)), teaches = new[] { 6 } });
            a.Add(new Inscription { id = "valve_stele", anchor = "G_ValveStele", title = "Bia van nguồn", where = "Khu thủy công, cạnh bệ van", ink = Ink.Carved, chapter = 1,
                text = s => L(P(PValveOpen), W(4), D(Puzzle.ValveTarget), Sym.Dot, P(PValveShut), W(5), D(0)), teaches = new[] { 4, 5 } });
            a.Add(new Inscription { id = "route_stele", anchor = "G_RouteStele", title = "Phiến đá tuyến nước", where = "Khu thủy công, giữa các đoạn kênh", ink = Ink.Carved, chapter = 1,
                text = s => L(W(7), D(Puzzle.WheelUnits), P(PWheel), Sym.Dot, W(7), D(Puzzle.BasinUnits), P(PBasin)), teaches = new[] { 7 } });
            a.Add(new Inscription { id = "gear_dial", anchor = "G_GearDial", title = "Mặt đồng hồ bộ truyền", where = "Xưởng cơ khí, trên bảng truyền động", ink = Ink.Carved, chapter = 1,
                text = s => { var t = Solutions.GearTarget(s); return L(W(6), D(t[0]), P(PGear), Sym.Dot, W(6), D(t[1]), P(PWheel)); }, teaches = new int[0],
                note = s => "Cách đọc: vế đầu \"Xoay [số] [bánh răng]\" là số vòng trục ra (bánh trên cùng, nối sang điện thờ); vế sau \"Xoay [số] [guồng]\" là số vòng của guồng nước. " +
                            "Chia vế đầu cho vế sau là tỉ số bộ truyền phải đạt. Cách tính tỉ số có trong bản vẽ của Đinh Vũ ghim trên tường tây." });
            a.Add(new Inscription { id = "diorama_north", anchor = "G_DioramaNorth", title = "Mặt bắc bể điều tiết (sa bàn)", where = "Sa bàn trong điện thờ (xem bằng AR)", ink = Ink.Ar, chapter = 1,
                text = s => { var q = Solutions.RegulatorOrder(s); return L(P(PGate), D(q[0] + 1), D(q[1] + 1), D(q[2] + 1)); }, teaches = new int[0] });
            // ---------------------------------------------------------- chapter II (UV ink and night carvings)
            a.Add(new Inscription { id = "uv0", anchor = "G_Uv0", title = "Mực ẩn bên hồ", where = "Sân, bờ nam hồ thiêng", ink = Ink.Uv, chapter = 2,
                text = s => L(P(PMoonWater), W(12), W(10), W(1)), teaches = new[] { 12, 10 } });
            a.Add(new Inscription { id = "uv1", anchor = "G_Uv1", title = "Mực ẩn trong đền ánh sáng", where = "Đền ánh sáng, tường bắc", ink = Ink.Uv, chapter = 2,
                text = s => L(P(PStars), W(13), W(13), W(12)), teaches = new[] { 13 } });
            a.Add(new Inscription { id = "uv2", anchor = "G_Uv2", title = "Mực ẩn trong xưởng", where = "Xưởng cơ khí, cạnh bảng truyền động", ink = Ink.Uv, chapter = 2,
                text = s => L(P(PGear), W(11), W(6), Sym.Dot, W(5)), teaches = new[] { 11 } });
            a.Add(new Inscription { id = "uv3", anchor = "G_Uv3", title = "Mực ẩn trên bậc điện thờ", where = "Bậc thềm trước điện thờ", ink = Ink.Uv, chapter = 2,
                text = s => L(P(PKeeper), W(20), W(4), P(PGate)), teaches = new[] { 20 } });
            a.Add(new Inscription { id = "uv4", anchor = "G_Uv4", title = "Mực ẩn ở bể nguồn", where = "Khu thủy công, thành bể nguồn", ink = Ink.Uv, chapter = 2,
                text = s => L(P(PTree), W(21), W(7), W(1)), teaches = new[] { 21 } });
            a.Add(new Inscription { id = "uv5", anchor = "G_Uv5", title = "Mực ẩn trên trụ cổng", where = "Cổng nam, trụ đá bên phải", ink = Ink.Uv, chapter = 2,
                text = s => L(P(PArrival), W(22), W(4), P(PGate), Sym.Dot, W(23)), teaches = new int[0] });
            a.Add(new Inscription { id = "uv6", anchor = "G_Uv6", title = "Mực ẩn sau tấm cờ treo", where = "Đền ánh sáng, sau tấm cờ ở tường đông", ink = Ink.Uv, chapter = 2, optional = true,
                text = s => L(P(PSun), W(14), Sym.Dot, W(14), W(8), W(15)), teaches = new[] { 14 } });
            a.Add(new Inscription { id = "uv7", anchor = "G_Uv7", title = "Mực ẩn dưới gốc cổ thụ", where = "Rừng cổ thụ, rễ cây miếu", ink = Ink.Uv, chapter = 2, optional = true,
                text = s => L(P(PMoonWater), W(15), Sym.Dot, W(15), W(8), W(14)), teaches = new[] { 15 } });
            a.Add(new Inscription { id = "postern_rose", anchor = "G_PosternRose", title = "La bàn trên cửa ngách", where = "Vườn tây, cửa ngách tường tây", ink = Ink.Carved, chapter = 2,
                text = s => L(P(PCompass), W(16), W(18), W(17), W(19)), teaches = new[] { 16, 17, 18, 19 } });
            a.Add(new Inscription { id = "forest_route", anchor = "G_ForestRoute", title = "Lời chỉ đường của người giữ", where = "Vườn tây, mặt trong cửa ngách", ink = Ink.Carved, chapter = 2,
                text = s => { var r = Solutions.ForestRoute(s); return L(P(PTree), W(r[0]), W(r[1]), W(r[2])); }, teaches = new int[0],
                note = s => "Cách đọc: ba chữ sau hình cây là ba hướng la bàn (Bắc, Nam, Đông, Tây) cho ba ngã ba, lần lượt từ cửa ngách vào — " +
                            "không phải \"rẽ trái / rẽ phải\". Đi theo hướng, không theo lối rẽ: cùng một hướng có thể là đi thẳng ở ngã ba này nhưng là rẽ ở ngã ba khác. " +
                            "La bàn khắc trên khung cửa ngách cho biết chữ nào là hướng nào; trăng mọc ở phía Đông." });
            a.Add(new Inscription { id = "eyes_order", anchor = "G_EyesOrder", title = "Cửa sau thác", where = "Sau màn thác, cửa đá lên đài", ink = Ink.Carved, chapter = 2,
                text = s => { var e = Solutions.EyeOrder(s); return L(P(PArrow), W(e[0]), W(e[1]), W(e[2]), W(e[3])); }, teaches = new int[0] });
            a.Add(new Inscription { id = "obs_stele", anchor = "G_ObsStele", title = "Bia đài thiên văn", where = "Đài thiên văn, cạnh quả cầu đồng", ink = Ink.Carved, chapter = 2,
                text = s => { int c = Solutions.Constellation(s); return L(W(13), P(PConst0 + c), W(Solutions.ConstellationDirWord(s)), Sym.Dot, P(PMirror), W(12), W(10), W(1)); }, teaches = new int[0] });
            a.Add(new Inscription { id = "pool_ring", anchor = "G_PoolRing", title = "Vòng chữ quanh hồ (bóng phản chiếu)", where = "Hồ thiêng, dưới ánh trăng", ink = Ink.Reflection, chapter = 2, optional = true,
                text = s => { var r = new List<Sym>(); foreach (int w in Puzzle.RingWords) r.Add(W(w)); return r; }, teaches = new int[0] });
            a.Add(new Inscription { id = "tablet_door", anchor = "G_TabletDoor", title = "Cửa sáu phiến", where = "Hầm bể chứa, cửa phòng bia", ink = Ink.Carved, chapter = 2,
                text = s => L(P(PArrival), P(POpenDoor), P(PMoonWater), P(PMeet), P(PWater)), teaches = new int[0] });
            a.Add(new Inscription { id = "drawer_plate", anchor = "G_DrawerPlate", title = "Khóa ngăn kéo của người giữ", where = "Xưởng cơ khí, bàn thợ cạnh tường bắc", ink = Ink.Carved, chapter = 1,
                text = s => L(P(PGear), W(4), Sym.Dot, P(PKeeper), P(PGear)), teaches = new int[0],
                note = s => "Cách đọc: \"bánh răng · mở\", rồi hình người giữ bên một bánh răng — \"bánh cha\", bánh răng lớn nhất của xưởng. " +
                            "Ba vòng số là số răng của bánh ấy viết bằng số Aster (đếm theo 8, đủ ba chữ số). Mai đã đếm và ghi số răng của chiếc bánh lớn ở quầy đá trong sổ của cô." });
            // ---------------------------------------------------------- shrine plaques (optional)
            a.Add(new Inscription { id = "shrine0", anchor = "G_Shrine0", title = "Bia mê cung gương", where = "Đền ánh sáng, hốc tường nam", ink = Ink.Carved, chapter = 2, optional = true,
                text = s => L(P(PMirror), W(6), Sym.Dot, P(PArrow), W(10), P(PStars)), teaches = new int[0] });
            a.Add(new Inscription { id = "shrine1", anchor = "G_Shrine1", title = "Bia khóa nước", where = "Thềm thủy công, góc đông nam", ink = Ink.Carved, chapter = 1, optional = true,
                text = s => { var v = Solutions.ShrineAnswer(s, 1); return L(P(PWater), W(7), D(v[0]), W(8), D(v[1]), W(8), D(v[2])); }, teaches = new int[0] });
            a.Add(new Inscription { id = "shrine2", anchor = "G_Shrine2", title = "Bia đồng hồ bánh răng", where = "Xưởng cơ khí, gian trong", ink = Ink.Carved, chapter = 1, optional = true,
                text = s => { var v = Solutions.ShrineAnswer(s, 2); return L(P(PSun), W(14), Sym.Dot, P(PGear), D(v[0]), Sym.Dot, P(PGear), D(v[1])); }, teaches = new int[0],
                note = s => "Cách đọc: số sau hình bánh răng thứ nhất là vị trí kim giờ (núm bên trái), số sau hình bánh răng thứ hai là vị trí kim phút (núm bên phải). " +
                            "Mặt đồng hồ có 8 vạch, 0 ở đỉnh, đếm theo chiều kim đồng hồ." });
            a.Add(new Inscription { id = "shrine3", anchor = "G_Shrine3", title = "Bia phòng bóng", where = "Vườn tây, sau hàng chậu cây", ink = Ink.Carved, chapter = 2, optional = true,
                text = s => L(P(PKeeper), P(PKeeper), P(PKeeper), Sym.Dot, W(15), W(10), W(21)), teaches = new int[0] });
            a.Add(new Inscription { id = "shrine4", anchor = "G_Shrine4", title = "Bia chuông đá", where = "Rừng cổ thụ, khoảng trống ven suối", ink = Ink.Carved, chapter = 2, optional = true,
                text = s => { var v = Solutions.ShrineAnswer(s, 4); var r = L(P(PArrow)); foreach (int d in v) r.Add(D(d)); return r; }, teaches = new int[0] });
            a.Add(new Inscription { id = "shrine5", anchor = "G_Shrine5", title = "Bia đường đá nhớ sáng", where = "Hầm bể chứa, buồng tây", ink = Ink.Carved, chapter = 2, optional = true,
                text = s => L(W(15), W(7), Sym.Dot, D(1), D(0), Sym.Dot, W(11), W(5)), teaches = new int[0] });
            a.Add(new Inscription { id = "shrine6", anchor = "G_Shrine6", title = "Bia đồng hồ nước", where = "Trại cuối của đoàn khảo sát", ink = Ink.Carved, chapter = 2, optional = true,
                text = s => { var v = Solutions.ShrineAnswer(s, 6); return L(P(PWater), W(15), Sym.Dot, P(PGear), D(v[0]), Sym.Dot, P(PGear), D(v[1])); }, teaches = new int[0] });
            a.Add(new Inscription { id = "shrine7", anchor = "G_Shrine7", title = "Bia chuông sao", where = "Đài thiên văn", ink = Ink.Carved, chapter = 2, optional = true,
                text = s => { var v = Solutions.ShrineAnswer(s, 7); var r = L(P(PStars)); foreach (int d in v) r.Add(D(d)); return r; }, teaches = new int[0] });
            // ---------------------------------------------------------- chapter III (the stele)
            a.Add(new Inscription { id = "stele_front", anchor = "G_SteleFront", title = "Bia Lời Hẹn · mặt trước", where = "Phòng bia dưới điện thờ", ink = Ink.Ar, chapter = 3,
                text = s => L(W(23), Sym.Dot, W(0), W(10), W(1), Sym.Dot, P(PStarBasin), W(13)), teaches = new[] { 23 } });
            a.Add(new Inscription { id = "stele_left", anchor = "G_SteleLeft", title = "Bia Lời Hẹn · mặt trái", where = "Phòng bia dưới điện thờ", ink = Ink.Ar, chapter = 3,
                text = s => RitualTable(s, 0, 2), teaches = new int[0] });
            a.Add(new Inscription { id = "stele_right", anchor = "G_SteleRight", title = "Bia Lời Hẹn · mặt phải", where = "Phòng bia dưới điện thờ", ink = Ink.Ar, chapter = 3,
                text = s => RitualTable(s, 2, 4), teaches = new int[0] });
            a.Add(new Inscription { id = "stele_back", anchor = "G_SteleBack", title = "Bia Lời Hẹn · mặt sau", where = "Phòng bia dưới điện thờ", ink = Ink.Ar, chapter = 3,
                text = s => L(W(22), Sym.Dot, W(11), W(5), W(1), Sym.Dot, W(4), Sym.Dot, W(1), W(7), W(19), W(21), Sym.Dot, W(23)), teaches = new int[0] });
            return a;
        }

        /// <summary>Notch table for the dawn ritual: for each sun stage, the notches of the three dawn mirrors.</summary>
        static List<Sym> RitualTable(ExpeditionState s, int stageFrom, int stageTo)
        {
            var r = new List<Sym>();
            for (int st = stageFrom; st < stageTo; st++)
            {
                if (r.Count > 0) r.Add(Sym.Dot);
                r.Add(P(PSun));
                r.Add(D(st + 1));
                var n = Solutions.RitualNotches(s, st);
                for (int m = 0; m < 3; m++) r.Add(D(n[m]));
            }
            return r;
        }


        public static bool ValidPermutation(int[] p)
        {
            if (p == null || p.Length != Words) return false;
            var used = new bool[Words];
            for (int g = 0; g < Words; g++)
            {
                if (p[g] < 0 || p[g] >= Words || used[p[g]] || GroupOf(p[g]) != GroupOf(g)) return false;
                used[p[g]] = true;
            }
            return true;
        }

        /// <summary>The six required UV lines (uv0..uv5) read so far.</summary>
        public static int UvMainRead(ExpeditionState s)
        {
            int n = 0;
            for (int k = 0; k < 6; k++) { int i = IndexOf("uv" + k); if (i >= 0 && s.rubbed[i]) n++; }
            return n;
        }

        public static bool UvOptionalRead(ExpeditionState s, int k)
        {
            int i = IndexOf("uv" + k);
            return i >= 0 && s.rubbed[i];
        }

        /// <summary>Why an inscription cannot be copied right now (null = it can). Carved, paper and reflected text need
        /// the journal and the rubbing kit; UV ink needs the UV lens on a lit torch; the reflection needs the moon on the pool.</summary>
        public static string CannotRead(ExpeditionState s, Inscription ins)
        {
            if (!s.journal) return "Cần nhật ký khảo sát để chép lại";
            if (ins.ink == Ink.Ar) return null;
            if (!s.rubKit && ins.ink != Ink.Reflection) return "Cần bộ giấy dập và than ở trại";
            if (ins.ink == Ink.Uv && !(s.uvLens && s.lens == 2 && s.torchOn)) return s.uvLens ? "Bật đèn pin với thấu kính tím để đọc" : "Chỉ thấy vài vệt mờ — cần một loại ánh sáng khác";
            if (ins.ink == Ink.Reflection && !(s.moonOnPool && s.Night)) return "Mặt nước chưa phản chiếu được gì";
            return null;
        }

        /// <summary>Glyph cells used by an inscription (for the "chưa dập" marker and the rubbing view).</summary>
        public static int UnknownWords(ExpeditionState s, string id)
        {
            var ins = Find(id);
            if (ins == null) return 0;
            int n = 0;
            foreach (var y in ins.text(s)) if (y.kind == SymKind.Word && !GlyphCorrect(s, GlyphFor(s, y.value))) n++;
            return n;
        }

        public static Inscription Find(string id)
        {
            foreach (var i in All) if (i.id == id) return i;
            return null;
        }

        public static int IndexOf(string id)
        {
            for (int i = 0; i < All.Count; i++) if (All[i].id == id) return i;
            return -1;
        }

        /// <summary>Atlas cell for a sign: glyphs 0..23, digits 24..31, pictograms 32..63, separator -1.</summary>
        public static int Cell(ExpeditionState s, Sym y)
        {
            switch (y.kind)
            {
                case SymKind.Word: return GlyphFor(s, y.value);
                case SymKind.Digit: return Words + Math.Max(0, Math.Min(7, y.value));
                case SymKind.Pict: return Words + Digits + y.value;
                default: return -1;
            }
        }

        /// <summary>Records that the player has read (rubbed / looked at) an inscription: unlocks its words in the word bank,
        /// adds the glyphs to the dictionary grid and counts sightings. Returns true the first time.</summary>
        public static bool Read(ExpeditionState s, string id)
        {
            int k = IndexOf(id);
            if (k < 0) return false;
            var ins = All[k];
            bool first = !s.rubbed[k];
            s.rubbed[k] = true;
            foreach (int w in ins.teaches) s.wordKnown[w] = true;
            foreach (var y in ins.text(s))
            {
                if (y.kind == SymKind.Word)
                {
                    int g = GlyphFor(s, y.value);
                    s.glyphSeen[g] = true;
                    if (first) s.glyphSightings[g]++;
                }
                else if (y.kind == SymKind.Digit) s.glyphSeen[Words + y.value] = true;
            }
            if (Difficulty.Of(s).decoyWords) for (int d = 0; d < Decoys; d++) s.wordKnown[Words + d] = true;
            // easier modes: the words this inscription teaches (shown beside their picture or the mechanism they work) are
            // noted in the dictionary at once; in Khám phá any word already known from the team's pages is noted too
            int auto = AutoLevel(s);
            if (auto > 0)
            {
                foreach (int w in ins.teaches) AutoLearn(s, w);
                if (auto > 1) foreach (var y in ins.text(s)) if (y.kind == SymKind.Word) AutoLearn(s, y.value);
            }
            return first;
        }

        /// <summary>Provisional translation: words show the meaning the PLAYER assigned to their glyph (right or wrong),
        /// unknown glyphs show as "▢", digits as numbers, pictograms as [tên].</summary>
        public static string Translate(ExpeditionState s, List<Sym> text, out int unknown)
        {
            unknown = 0;
            var sb = new StringBuilder();
            foreach (var y in text)
            {
                if (sb.Length > 0) sb.Append(' ');
                switch (y.kind)
                {
                    case SymKind.Word:
                        int g = GlyphFor(s, y.value);
                        int m = s.dict[g];
                        if (m < 0) { sb.Append('▢'); unknown++; }
                        else sb.Append(m < WordNames.Length ? WordNames[m] : "?");
                        break;
                    case SymKind.Digit: sb.Append(y.value); break;
                    case SymKind.Pict: sb.Append('[').Append(PictName(y.value)).Append(']'); break;
                    default: sb.Append('·'); break;
                }
            }
            return sb.ToString();
        }

        /// <summary>The real meaning (used by tests and the final reveal).</summary>
        public static string TrueText(List<Sym> text)
        {
            var sb = new StringBuilder();
            foreach (var y in text)
            {
                if (sb.Length > 0) sb.Append(' ');
                if (y.kind == SymKind.Word) sb.Append(WordNames[y.value]);
                else if (y.kind == SymKind.Digit) sb.Append(y.value);
                else if (y.kind == SymKind.Pict) sb.Append('[').Append(PictName(y.value)).Append(']');
                else sb.Append('·');
            }
            return sb.ToString();
        }

        public static readonly string[] PictNames =
        {
            "mặt trời", "sóng nước", "chiếc lá", "núi", "người đi trước", "người đi sau", "kính hổ phách", "guồng nước",
            "bể lắng", "bánh răng", "cửa phai", "trăng trên nước", "chòm sao", "người giữ đền", "cây cổ thụ", "mũi tên",
            "la bàn", "người đến", "cửa mở", "hai tay gặp nhau", "van mở", "van đóng", "gương", "bể ngôi sao",
            "chòm Chim", "chòm Cá", "chòm Cung", "chòm Rắn", "chòm Thuyền", "chòm Hoa", "chòm Nai", "chòm Lửa",
        };

        public static string PictName(int p) { return p >= 0 && p < PictNames.Length ? PictNames[p] : "?"; }
    }

    /// <summary>Small deterministic RNG (xorshift) so seeds give the same puzzles on every platform.</summary>
    public sealed class Rng
    {
        uint x;
        public Rng(int seed) { x = (uint)seed * 2654435761u + 0x9E3779B9u; if (x == 0) x = 1; Next(); Next(); }
        public uint Next() { x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x; }
        public int Range(int lo, int hiExclusive) { return lo + (int)(Next() % (uint)Math.Max(1, hiExclusive - lo)); }
        public int[] Shuffle(int[] a)
        {
            var r = (int[])a.Clone();
            for (int i = r.Length - 1; i > 0; i--) { int j = Range(0, i + 1); int t = r[i]; r[i] = r[j]; r[j] = t; }
            return r;
        }
    }
}
