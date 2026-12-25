// Ruins of Aster — Core v3 tests: puzzle models, lexicon, migration, a scripted playthrough of all three chapters (every
// difficulty, randomized seeds, New Game+), objectives/hints at every stage, and a guided monkey that interleaves random
// actions with progress while checking that every reachable state is valid and stable under Repair.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Aster.Core;

static partial class T
{
    static int pass, fail;
    static readonly HashSet<string> failed = new HashSet<string>();
    static void Check(bool ok, string name)
    {
        if (ok) { pass++; return; }
        fail++;
        if (failed.Count < 400 && failed.Add(name)) Console.WriteLine("FAIL: " + name);
    }

    static int Main(string[] args)
    {
        string layoutPath = args.Length > 0 ? args[0] : "../../build/layout.json";
        Network(); Gate(); Gears(); LexiconTests(); Ring(); Cistern(); Ritual(); Migration(); Light(layoutPath);
        foreach (Mode m in Enum.GetValues(typeof(Mode)))
            foreach (int seed in new[] { 0, 1, 7, 42, 1234, 99991 })
            {
                Playthrough(m, seed, false, seed == 0 && m == Mode.Archaeologist);
                if (seed != 0) Playthrough(m, seed, true, false);
            }
        LowerDifficulty();
        Coverage();
        Hints();
        Monkey();
        GlyphNetTests();
        FireflyTests();
        StoryPageTests();
        DifficultyTests();
        Console.WriteLine($"passed {pass}, failed {fail}");
        return fail == 0 ? 0 : 1;
    }

    /// <summary>Lowering the difficulty mid-run (Học giả → Khảo cổ → Khám phá) must keep every seeded answer, so clues
    /// the player already read keep matching their puzzles.</summary>
    static void LowerDifficulty()
    {
        foreach (int seed in new[] { 1, 7, 42, 1234, 99991 })
            foreach (bool plus in new[] { false, true })
            {
                var s = ExpeditionState.NewGame(Mode.Scholar, seed, plus);
                string before = string.Join("|", Solutions.GateOrder(s).Concat(Solutions.GearTarget(s)).Concat(Solutions.RegulatorOrder(s))
                    .Concat(Solutions.EyeOrder(s)).Concat(new[] { Solutions.Constellation(s) }).Concat(Solutions.ArmillaryTarget(s)));
                foreach (Mode m in new[] { Mode.Archaeologist, Mode.Explore })
                {
                    Check(Difficulty.CanChange(s, m), "can lower to " + m);
                    s.difficulty = (int)m;
                    string after = string.Join("|", Solutions.GateOrder(s).Concat(Solutions.GearTarget(s)).Concat(Solutions.RegulatorOrder(s))
                        .Concat(Solutions.EyeOrder(s)).Concat(new[] { Solutions.Constellation(s) }).Concat(Solutions.ArmillaryTarget(s)));
                    Check(after == before, $"answers kept after lowering to {m} (seed {seed}, plus {plus}): {before} -> {after}");
                }
                Check(!Difficulty.CanChange(s, Mode.Scholar), "cannot raise back to Học giả");
            }
    }

    /// <summary>bản 7: the story pages (intro, dusk, dawn, endings) fit the window, name existing pictures and follow the
    /// difficulty (Học giả gets no step list) and the save (the stele's back).</summary>
    static void StoryPageTests()
    {
        string dir = "../../../Assets/Resources/UI/Story/";
        foreach (Mode m in Enum.GetValues(typeof(Mode)))
            foreach (bool plus in new[] { false, true })
                foreach (bool back in new[] { false, true })
                {
                    var s = ExpeditionState.NewGame(m, plus ? 7 : 0, plus);
                    s.steleBackRead = back;
                    foreach (var p in StoryPages.All(s))
                    {
                        string plain = System.Text.RegularExpressions.Regex.Replace(p.body, "<[^>]+>", "");
                        Check(plain.Length <= StoryPages.MaxBody, $"story page '{p.title}' ({m}) {plain.Length} chars");
                        Check(p.title.Length <= 34 && p.tag.Length <= 30, $"story page '{p.title}' title/tag short");
                        Check(File.Exists(dir + p.image + ".jpg"), $"story picture {p.image}");
                        Check(!plain.Contains("  ") && plain.Trim() == plain, $"story page '{p.title}' spacing");
                    }
                    Check(StoryPages.Intro(s).Length == 6 && StoryPages.Dusk(s).Length == 2 && StoryPages.Dawn(s).Length == 2, "page counts");
                    bool scholar = m == Mode.Scholar;
                    Check(StoryPages.Dusk(s)[1].body.Contains("ngăn kéo") != scholar, $"dusk step list only outside Học giả ({m})");
                    Check(StoryPages.Ending(s, false)[0].body.Contains("cửa xả cuối") == back, $"normal ending names the last sluice only once the back was read ({m}, {back})");
                }
    }

    /// <summary>bản 7: the three modes differ on the same axes, in a strict order, and their cards list the same rows.</summary>
    static void DifficultyTests()
    {
        var d = Enumerable.Range(0, Difficulty.Count).Select(i => Difficulty.Get((Mode)i)).ToArray();
        for (int i = 1; i < d.Length; i++)
        {
            Check(d[i].stars == d[i - 1].stars + 1, "stars rise " + d[i].name);
            Check(d[i].mistakeCost > d[i - 1].mistakeCost, "mistakes cost more in " + d[i].name);
            Check(d[i].refillSeconds > d[i - 1].refillSeconds, "longer refill in " + d[i].name);
            // ritual stage time: 0 = the drum waits (no clock), so "tighter" means 0 -> 0 -> a clock
            float r0 = d[i - 1].ritualStageSeconds <= 0f ? float.MaxValue : d[i - 1].ritualStageSeconds, r1 = d[i].ritualStageSeconds <= 0f ? float.MaxValue : d[i].ritualStageSeconds;
            Check(d[i].lumenSeconds < d[i - 1].lumenSeconds && r1 <= r0, "tighter windows in " + d[i].name);
            Check(d[i].objectiveDetail > d[i - 1].objectiveDetail && d[i].autoDictionary < d[i - 1].autoDictionary, "less guidance in " + d[i].name);
            Check(d[i].hintCooldown > d[i - 1].hintCooldown, "slower hints in " + d[i].name);
        }
        var labels = d[0].Rows().Select(r => r[0]).ToArray();
        foreach (var x in d)
        {
            var rows = x.Rows();
            Check(rows.Select(r => r[0]).SequenceEqual(labels), "same card rows for " + x.name);
            Check(rows.All(r => !string.IsNullOrEmpty(r[1]) && r[1].Length <= 40), "short card values for " + x.name + ": " + string.Join(" | ", rows.Select(r => r[1])));
            Check(!string.IsNullOrEmpty(x.tagline), "tagline " + x.name);
        }
        for (int r = 0; r < labels.Length; r++)
            Check(d.Select(x => x.Rows()[r][1]).Distinct().Count() >= 2, "row " + labels[r] + " tells the modes apart");
        // the machine names the gear to swap after 1 failed start in Khám phá, 2 in Khảo cổ, never in Học giả
        Check(d[0].gearFixAfter == 1 && d[1].gearFixAfter == 2 && d[2].gearFixAfter == 0, "gear help per mode");
        // valve overflow refills on the mode's clock
        foreach (var x in d)
        {
            var s = ExpeditionState.NewGame(x.mode, 0, false);
            s.handleInstalled = true;
            Rules.SetValve(s, 7);
            Rules.SetValve(s, Puzzle.ValveTarget);
            Check(s.reservoirLow && Math.Abs(s.refillAt - s.seconds - x.refillSeconds) < 1e-3, "refill time " + x.name);
        }
    }

    static string J(ExpeditionState s) => JsonSerializer.Serialize(s, new JsonSerializerOptions { IncludeFields = true });

    // ================================================================ models
    static void Network()
    {
        var w = new[] { 3, 1 };
        Check(Puzzle.Flow(Puzzle.TurnInitial, 0, w).Wet.Count == 0, "valve shut -> dry");
        var init = Puzzle.Flow(Puzzle.TurnInitial, 4, w);
        Check(!init.ReachesSplitter && init.Spills.Count == 1 && init.Spills[0] == "W_SpillF0", "initial spills at F0: " + init.Describe());
        var sol = Puzzle.Flow(Puzzle.TurntableSolutionDefault(), 4, w);
        Check(sol.WheelTurns && sol.BasinFills && Math.Abs(sol.WheelUnits - 3) < 1e-4 && Math.Abs(sol.BasinUnits - 1) < 1e-4, "solution: wheel 3, basin 1: " + sol.Describe());
        Check(sol.Spills.Count == 0, "solution has no spill");
        string order = string.Join(",", sol.Wet.Select(x => x.name));
        Check(order == "W_F0,W_T0,W_F1a,W_Split,W_F1b,W_T1,W_F2,W_T2,W_F3,W_FB0,W_T3,W_FB1,W_T4,W_FB2", "wet order " + order);
        // water distances are monotonic along each branch
        var f3 = sol.Wet.First(x => x.name == "W_F3"); var fb2 = sol.Wet.First(x => x.name == "W_FB2"); var split = sol.Wet.First(x => x.name == "W_Split");
        Check(f3.start > split.start && fb2.start > split.start, "branches start after the splitter");
        int solutions = 0, wheelOnly = 0;
        for (int a = 0; a < 4; a++) for (int b = 0; b < 4; b++) for (int c = 0; c < 4; c++) for (int d = 0; d < 4; d++) for (int e = 0; e < 4; e++)
            for (int wa = 0; wa < 4; wa++) for (int wb = 0; wb < 4; wb++)
            {
                var r = Puzzle.Flow(new[] { a, b, c, d, e }, 4, new[] { wa, wb });
                if (Puzzle.WaterSolved(r))
                {
                    solutions++;
                    Check(a == 3 && (b == 1 || b == 3) && c == 1 && d == 3 && e == 1 && wa == 3 && wb == 1, $"unexpected solution {a}{b}{c}{d}{e} weirs {wa},{wb}");
                }
                if (r.WheelTurns && !r.BasinFills) wheelOnly++;
                if (!r.ReachesWheel) Check(!r.Contains("W_F3"), "F3 dry when wheel not reached");
                if (!r.ReachesSplitter) Check(!r.Contains("W_F1b") && !r.Contains("W_FB0"), "nothing past a dry splitter");
            }
        Check(solutions == 2, "exactly two solutions (straight piece symmetric): " + solutions);
        Check(wheelOnly > 0, "the wheel alone can turn without the basin (partial feedback exists)");
        // fewer units than 4 can never solve
        for (int u = 0; u <= 3; u++) Check(!Puzzle.WaterSolved(Puzzle.Flow(Puzzle.TurntableSolutionDefault(), u, w)), "units " + u + " not enough");
        Check(Puzzle.TurnsNeeded(0, 1) == 2 && Puzzle.TurnsNeeded(2, 2) == 3 && Puzzle.TurnsNeeded(3, 0) == 3 && Puzzle.TurnsNeeded(4, 0) == 1, "turns needed from initial");
        for (int i = 0; i < Puzzle.Turntables; i++) Check(!Puzzle.TurntableSolves(i, Puzzle.TurnInitial[i]) || i == 1, "initial rotation is not already right " + i);
        var p = Puzzle.Ports(0, 3); Check(p.Contains(Side.W) && p.Contains(Side.N), "elbow r3 = W,N");
        p = Puzzle.Ports(1, 1); Check(p.Contains(Side.E) && p.Contains(Side.W), "straight r1 = E,W");
        // weirs fully shut spill at the splitter
        var shut = Puzzle.Flow(Puzzle.TurntableSolutionDefault(), 4, new[] { 0, 0 });
        Check(shut.ReachesSplitter && !shut.ReachesWheel && shut.Spills.Contains("W_SpillSplit"), "weirs shut spill at splitter");
        // overflow
        var s = ExpeditionState.NewGame();
        s.handle = s.handleInstalled = true; s.gateOpen = s.lightSolved = true;
        Check(Puzzle.SourceUnits(s) == 0, "notch 0 -> no water");
        s.valveNotch = 4; Check(Puzzle.SourceUnits(s) == 4, "notch 4 -> 4 units");
        Check(Puzzle.Overflows(5) && !Puzzle.Overflows(4), "overflow above 4");
    }

    static void Gate()
    {
        foreach (int seed in new[] { 0, 3, 5, 11, 77 })
            foreach (Mode m in Enum.GetValues(typeof(Mode)))
            {
                var s = ExpeditionState.NewGame(m, seed, false);
                int ok = 0;
                for (int a = 0; a < 5; a++) for (int b = 0; b < 5; b++) for (int c = 0; c < 5; c++)
                { s.dials = new[] { a, b, c }; if (Puzzle.GateCorrect(s)) ok++; }
                Check(ok == 1, "single gate combination " + m + " " + seed);
                var o = Solutions.GateOrder(s);
                Check(o.OrderBy(x => x).SequenceEqual(new[] { 0, 1, 2 }), "gate order is a permutation of Lá Nước Nắng");
                var words = Solutions.GateOrderWords(s);
                for (int i = 0; i < 3; i++) Check(Lexicon.WordNames[words[i]] == Puzzle.SymbolNames[o[i]], "symbol name = word name " + i);
            }
        var c0 = ExpeditionState.NewGame();
        Check(Solutions.GateOrder(c0).SequenceEqual(new[] { 0, 1, 2 }), "canonical gate order Lá Nước Nắng");
        // Học giả lockout
        var sc = ExpeditionState.NewGame(Mode.Scholar, 5, false);
        for (int i = 0; i < 2; i++) Check(Rules.Use(sc, "I_GateLever").outcome == Outcome.GateRefused, "scholar wrong pull " + i);
        var third = Rules.Use(sc, "I_GateLever");
        Check(third.outcome == Outcome.GateRefused && sc.gateLockUntil > sc.seconds && third.text != null, "third wrong pull locks");
        Check(Rules.Use(sc, "I_GateLever").outcome == Outcome.None || Rules.Prompt(sc, "I_GateLever").StartsWith("·"), "locked lever is info only");
        Check(Rules.SetDial(sc, 0, 1).outcome == Outcome.None, "dials frozen while locked");
        Rules.Tick(sc, 31f);
        Check(Rules.SetDial(sc, 0, 1).outcome != Outcome.None || sc.dials[0] == 1, "dials free after 30 s");
        var ex = ExpeditionState.NewGame(Mode.Explore, 0, false);
        for (int i = 0; i < 6; i++) Rules.Use(ex, "I_GateLever");
        Check(ex.gateLockUntil == 0, "no lockout in Khám phá");
    }

    static void Gears()
    {
        foreach (int seed in new[] { 0, 2, 3, 9, 15, 21, 33, 64 })
        {
            var s = ExpeditionState.NewGame(Mode.Scholar, seed, false);
            var t = Solutions.GearTarget(s);
            var sols = Puzzle.GearSolutions(s);
            Check(sols.Count > 0, "gear target " + t[0] + ":" + t[1] + " solvable");
            var sets = sols.Select(x => string.Join(",", x.OrderBy(g => g))).Distinct().ToList();
            Check(sets.Count == 1, "gear target has one gear set (2 decoys stay unused): " + string.Join(" | ", sets));
            foreach (var sol in sols)
            {
                s.sockets = sol;
                Check(Puzzle.RatioCompare(s) == 0, "solution ratio exact");
                Check(Math.Abs(Puzzle.SocketSpeed(s, 3) - (float)t[0] / t[1]) < 1e-4, "output speed = ratio");
                Check(Math.Sign(Puzzle.SocketSpeed(s, 1)) == -1 && Math.Abs(Puzzle.SocketSpeed(s, 1) - Puzzle.SocketSpeed(s, 2)) < 1e-6, "compound shaft turns backwards");
            }
        }
        var c = ExpeditionState.NewGame();
        Check(Solutions.GearTarget(c).SequenceEqual(new[] { 4, 1 }), "canonical target 4:1");
        // the easing hints: the two largest needed gears on the driving sockets and the two smallest on the driven ones is
        // always right, and following "đặt bánh N vào ổ X" from any arrangement reaches a solution in at most 4 swaps
        var need = Puzzle.NeededGears(c);
        Check(need.SequenceEqual(new[] { 0, 1, 3, 5 }), "needed gears 12,16,24,32");
        foreach (var arr in new[] { new[] { need[3], need[0], need[2], need[1] }, new[] { need[2], need[1], need[3], need[0] } })
        { c.sockets = arr; Check(Puzzle.RatioCompare(c) == 0, "big drive / small driven solves 4:1"); }
        var rnd = new Random(7);
        for (int trial = 0; trial < 300; trial++)
        {
            var pick = Enumerable.Range(0, 6).OrderBy(_ => rnd.Next()).Take(4).ToArray();
            c.sockets = pick;
            int steps = 0;
            while (Puzzle.RatioCompare(c) != 0 && steps < 6)
            {
                var sol = Puzzle.NearestSolution(c, out int k);
                Check(sol != null && k >= 0, "nearest fix names a socket");
                int g = sol[k];
                int other = Array.IndexOf(c.sockets, g);
                if (other >= 0) c.sockets[other] = c.sockets[k];      // swap within the board
                c.sockets[k] = g;
                steps++;
            }
            Check(Puzzle.RatioCompare(c) == 0 && steps <= 4, "fix hints converge (" + steps + " steps)");
        }
        Puzzle.NearestSolution(c, out int none);
        Check(none == -1, "no fix once solved");
        c.sockets = new[] { 5, 1, 2, 0 };   // 32/16 * 20/12 = 3.33
        Check(Puzzle.RatioCompare(c) < 0, "3.33 < 4 jams");
        c.sockets = new[] { 5, 0, 4, 1 };   // 32/12 * 28/16 = 4.67
        Check(Puzzle.RatioCompare(c) > 0, "4.67 > 4 overspeeds");
        c.sockets = new[] { 5, -1, 4, 1 };
        Check(!Puzzle.SocketsFull(c) && Puzzle.RatioValue(c) == 0, "empty socket -> no ratio");
        Check(Puzzle.GearTeeth.Distinct().Count() == 6, "six distinct gears");
    }

    static void LexiconTests()
    {
        var ids = Lexicon.All.Select(i => i.id).ToList();
        Check(ids.Distinct().Count() == ids.Count, "inscription ids unique");
        Check(Lexicon.All.Select(i => i.anchor).Distinct().Count() == ids.Count, "inscription anchors unique");
        var s = ExpeditionState.NewGame();
        foreach (var ins in Lexicon.All)
        {
            var text = ins.text(s);
            Check(text.Count > 0, "inscription has text " + ins.id);
            foreach (var y in text)
            {
                if (y.kind == SymKind.Word) Check(y.value >= 0 && y.value < Lexicon.Words, "word in range " + ins.id);
                if (y.kind == SymKind.Digit) Check(y.value >= 0 && y.value < 8, "digit in range " + ins.id);
                if (y.kind == SymKind.Pict) Check(y.value >= 0 && y.value < Lexicon.Picts, "pict in range " + ins.id);
                int cell = Lexicon.Cell(s, y);
                Check(y.kind == SymKind.Sep ? cell == -1 : cell >= 0 && cell < 64, "atlas cell " + ins.id);
            }
            foreach (int w in ins.teaches) Check(text.Any(y => y.kind == SymKind.Word && y.value == w) || ins.id == "rub_board", "inscription shows the words it teaches " + ins.id + " " + w);
            if (ins.ink == Ink.Uv) Check(ins.id.StartsWith("uv"), "uv naming");
        }
        // which words can be learned on the main path (not optional inscriptions, plus Lê Hạnh's camp letter)
        var main = new HashSet<int>();
        foreach (var ins in Lexicon.All.Where(i => !i.optional)) foreach (int w in ins.teaches) main.Add(w);
        foreach (var e in Story.All) foreach (int w in e.teaches) main.Add(w);
        var opt = new HashSet<int>();
        foreach (var ins in Lexicon.All.Where(i => i.optional)) foreach (int w in ins.teaches) opt.Add(w);
        Check(main.Count == 22 && !main.Contains(14) && !main.Contains(15), "main path teaches exactly 22 words (not Ngày/Đêm): " + main.Count);
        Check(opt.SetEquals(new[] { 14, 15 }), "Ngày and Đêm only in optional lines");
        Check(main.Union(opt).Count() == 24, "all 24 words learnable");
        // the true-ending threshold is reachable on the main path only with every one of those words right
        Check(Puzzle.TrueEndingWords == main.Count, "threshold 22 = main-path words");
        // permutations
        for (int seed = 1; seed < 200; seed++)
        {
            var p = Lexicon.RandomPermutation(seed);
            Check(Lexicon.ValidPermutation(p), "valid permutation " + seed);
            for (int g = 0; g < 24; g++) Check(p[g] != g, "derangement " + seed);
        }
        Check(!Lexicon.ValidPermutation(new int[24]), "zeros are not a permutation");
        // easier modes note the taught words by themselves; Học giả (and New Game+) leave every meaning to the player
        var auto1 = ExpeditionState.NewGame(Mode.Archaeologist, 0, false);
        auto1.journal = auto1.rubKit = true;
        Lexicon.Read(auto1, "rub_board");
        Check(auto1.groupDone[0] && Lexicon.CorrectCount(auto1) == 4, "Khảo cổ: the rub board fills and locks Nguyên tố");
        Lexicon.Read(auto1, "hall_stele");
        Check(Lexicon.GlyphCorrect(auto1, 6) && auto1.dict[11] == -1, "Khảo cổ: hall stele notes Xoay only");
        var auto2 = ExpeditionState.NewGame(Mode.Explore, 0, false);
        auto2.journal = auto2.rubKit = true;
        Lexicon.Read(auto2, "rub_board");
        Check(auto2.groupDone[0], "Khám phá: rub board locks Nguyên tố");
        var ngAuto = ExpeditionState.NewGame(Mode.Explore, 5, true);
        ngAuto.journal = ngAuto.rubKit = true;
        Lexicon.Read(ngAuto, "rub_board");
        Check(Lexicon.CorrectCount(ngAuto) == 0, "New Game+: nothing filled in by itself");
        // dictionary assignment and group confirmation (manual: Học giả)
        var d = ExpeditionState.NewGame(Mode.Scholar, 0, false);
        d.journal = d.rubKit = true;
        Check(Lexicon.Read(d, "rub_board"), "first read");
        Check(!Lexicon.Read(d, "rub_board"), "second read not first");
        Check(d.wordKnown.Take(4).All(x => x) && !d.wordKnown[4], "rub board teaches 0..3 only");
        Check(d.glyphSeen.Skip(24).All(x => x), "rub board shows the eight digits");
        Check(Rules.AssignGlyph(d, 0, 4).outcome == Outcome.None && d.dict[0] == -1, "unknown word cannot be assigned");
        Rules.AssignGlyph(d, 0, 1); Rules.AssignGlyph(d, 1, 0); Rules.AssignGlyph(d, 2, 2);
        Check(!d.groupDone[0], "group not done with a swap");
        Check(Rules.AssignGlyph(d, 1, 1).outcome == Outcome.None && d.dict[0] == -1 && d.dict[1] == 1, "word moves to its new glyph");
        Rules.AssignGlyph(d, 0, 0);
        var done = Rules.AssignGlyph(d, 3, 3);
        Check(done.outcome == Outcome.DictionaryGroup && d.groupDone[0] && done.index == 0, "group confirmed");
        Check(Rules.AssignGlyph(d, 0, -1).outcome == Outcome.None && d.dict[0] == 0, "confirmed group locked");
        string tr = Lexicon.Translate(d, Lexicon.Find("hall_stele").text(d), out int unknown);
        Check(tr.Contains("Nắng") && unknown > 0 && tr.Contains("▢"), "provisional translation: " + tr);
        // NG+: shapes keep their group, meanings move
        var ng = ExpeditionState.NewGame(Mode.Archaeologist, 77, true);
        Check(ng.lexiconPerm.Length == 24, "NG+ has a permutation");
        for (int w = 0; w < 24; w++) Check(Lexicon.MeaningOf(ng, Lexicon.GlyphFor(ng, w)) == w, "GlyphFor/MeaningOf inverse " + w);
        // decoys
        var sch = ExpeditionState.NewGame(Mode.Scholar, 3, false);
        Check(sch.wordKnown.Skip(24).All(x => x), "Học giả word bank has 4 decoys");
        // reading rules
        var r = ExpeditionState.NewGame();
        Check(Lexicon.CannotRead(r, Lexicon.Find("rub_board")) != null, "no journal -> cannot read");
        r.journal = true;
        Check(Lexicon.CannotRead(r, Lexicon.Find("rub_board")).Contains("giấy dập"), "needs the rubbing kit");
        r.rubKit = true;
        Check(Lexicon.CannotRead(r, Lexicon.Find("rub_board")) == null, "kit + journal -> can read");
        Check(Lexicon.CannotRead(r, Lexicon.Find("uv0")) != null, "uv needs the uv lens");
        Check(Lexicon.Octal(32, 3).SequenceEqual(new[] { 0, 4, 0 }) && Lexicon.OctalText(24) == "3·0" && Lexicon.OctalText(4) == "4", "octal");
    }

    static void Ring()
    {
        for (int i = 0; i < Puzzle.RingStones; i++)
        {
            Check(Puzzle.RingFaces[i].Distinct().Count() == 8, "rim stone faces distinct " + i);
            int t = Puzzle.RingTarget(i);
            Check(t > 0 && t < 8, "rim stone target is not the initial face " + i);
            Check(Puzzle.RingFaces[i][t] == Puzzle.RingWords[i], "target face shows the reflected word " + i);
        }
        var s = ExpeditionState.NewGame();
        Check(!Puzzle.RingCorrect(s), "initial ring not solved");
        s.ring = StateMigration.RingSolution();
        Check(Puzzle.RingCorrect(s), "ring solution");
        Check(Puzzle.TabletWords.Length == Puzzle.Tablets && Puzzle.TabletsCorrect(Puzzle.TabletOrder) && !Puzzle.TabletsCorrect(new[] { 0, 1, 2, 3, 5 }), "tablets");
        Check(Puzzle.TabletWords.Take(5).SequenceEqual(new[] { 22, 4, 12, 10, 1 }) && Puzzle.TabletWords[5] == 5, "tablet sentence Người đến sau Mở Trăng Gặp Nước + decoy Đóng");
    }

    static void Cistern()
    {
        float cyc = 90f;
        Check(Puzzle.CisternLevel(0, cyc) == 0 && Puzzle.CisternLevel(0.7f * cyc, cyc) == 1, "tide low then high");
        float prev = 0; bool mono = true;
        for (float t = 0.45f * cyc; t < 0.58f * cyc; t += 0.5f) { float l = Puzzle.CisternLevel(t, cyc); if (l + 1e-5 < prev) mono = false; prev = l; }
        Check(mono, "rise is monotonic");
        Check(Math.Abs(Puzzle.CisternLevel(10, cyc) - Puzzle.CisternLevel(10 + cyc, cyc)) < 1e-5, "periodic");
        Check(Math.Abs(Puzzle.SecondsToSurge(0, cyc) - 0.45f * cyc) < 1e-3, "seconds to surge");
        var s = ExpeditionState.NewGame();
        Check(Puzzle.CorridorFlooded(s, 0, 1f) && !Puzzle.CorridorFlooded(s, 0, 0f), "corridor A follows the tide");
        Check(Puzzle.CorridorFlooded(s, 1, 0f), "flood channel wet without lever");
        s.cisternLevers[0] = true;
        Check(!Puzzle.CorridorFlooded(s, 1, 1f), "lever 0 dries the flood channel even at high tide");
        Check(Puzzle.CorridorFlooded(s, 2, 1f), "camp corridor wet at high tide without lever 1");
        s.poolDrained = true; s.gateOpen = true; s.chapter = 2; s.cisternLevers[0] = false;
        Check(!Puzzle.TideOn(s), "bản 7: no tide in any mode");
        var r = Rules.Use(s, "I_Sluice1");
        Check(r.outcome == Outcome.Info && !s.cisternLevers[0] && !s.cisternLevers[1], "levers are wedged, no tide puzzle");
        Check(Rules.Prompt(s, "I_Sluice1") != null && Rules.Prompt(s, "I_Sluice1").StartsWith("·"), "lever prompt is a remark");
        // bản 8: the dawn ritual has no clock in Khám phá and Khảo cổ; Học giả keeps a (longer) one
        Check(Difficulty.Get(Mode.Explore).ritualStageSeconds <= 0f && Difficulty.Get(Mode.Archaeologist).ritualStageSeconds <= 0f
              && Difficulty.Get(Mode.Scholar).ritualStageSeconds >= 90f, "ritual timing per mode");
    }

    static void Ritual()
    {
        var s = ExpeditionState.NewGame();
        s.chapter = 3; s.rested = true; s.ritualClock0 = 100f; s.seconds = 100f;
        // the waiting drum (default mode): stays on an opening until its petal is lit, never on the clock
        Check(!Puzzle.RitualTimed(s) && Puzzle.RitualStage(s, 100f) == 0 && Puzzle.RitualStage(s, 100000f) == 0, "drum waits for the explorer");
        Check(float.IsPositiveInfinity(Puzzle.RitualStageLeft(s, 500f)), "no stage clock");
        s.ritualLit[0] = true;
        Check(Puzzle.RitualStage(s, 100f) == 1 && Puzzle.RitualPass(s, 100f) == 1, "drum moves on once the petal is lit");
        s.ritualLit[0] = false;
        var sch = ExpeditionState.NewGame(Mode.Scholar, 7, false);
        sch.chapter = 3; sch.rested = true; sch.ritualClock0 = 100f; sch.seconds = 100f;
        float sec = sch.Diff.ritualStageSeconds;
        Check(Puzzle.RitualStage(sch, 100f) == 0 && Puzzle.RitualStage(sch, 100f + sec) == 1 && Puzzle.RitualStage(sch, 100f + 4 * sec) == 0, "drum stages cycle (Học giả)");
        Check(Math.Abs(Puzzle.RitualStageLeft(sch, 100f + 10f) - (sec - 10f)) < 1e-3, "stage time left (Học giả)");
        for (int st = 0; st < 4; st++)
        {
            var n = Solutions.RitualNotches(s, st);
            Check(n.Length == 3 && n.All(v => v >= 0 && v < Puzzle.DawnSteps), "ritual notches " + st);
        }
        for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++)
            Check(!Solutions.RitualNotches(s, a).SequenceEqual(Solutions.RitualNotches(s, b)), "stages differ " + a + b);
        // a seed never changes the ritual (its notches are fixed by the sanctuary geometry)
        var r = ExpeditionState.NewGame(Mode.Scholar, 999, true);
        for (int st = 0; st < 4; st++) Check(Solutions.RitualNotches(r, st).SequenceEqual(Solutions.RitualNotches(s, st)), "ritual fixed " + st);
    }

    // ================================================================ migration
    static void Migration()
    {
        var v1 = new LegacyStateV1 { checkpoint = 2, gate = true, shutter = true, light = true, handle = true, clue = true, disc = true, journal = true, hints = 3, seconds = 120 };
        var s = StateMigration.FromV1(v1);
        Check(s.Valid(), "v1 migrated valid");
        Check(s.gateOpen && s.lightSolved && s.handle && !s.handleInstalled && !s.waterReachedWheel, "v1 progress kept");
        Check(s.mirrors.SequenceEqual(Puzzle.MirrorSolution) && s.amber, "mirrors and amber set for a solved hall");
        Check(s.turns.SequenceEqual(Puzzle.TurnInitial), "turntables at initial");
        Check(s.checkpoint == 2 && s.hints == 3 && Math.Abs(s.seconds - 120) < 1e-3 && s.chapter == 1, "checkpoint/hints/time kept");
        var f = StateMigration.FromV1(new LegacyStateV1 { checkpoint = 3, finished = true });
        Check(f.chapter == 2 && f.poolFilled && f.machineRunning && f.waterReachedWheel && f.basinFilled && f.lightSolved && f.gateOpen, "finished v1 -> chapter II");
        Check(Puzzle.WaterSolved(Puzzle.Network(f)) && Puzzle.RatioCompare(f) == 0, "finished save has working water and gears");
        Check(f.checkpoint == 5 && Guide.CurrentStage(f) == Stage.Torch, "finished save without a torch starts at dusk: fetch the torch");
        f.flashlight = true;
        Check(Guide.CurrentStage(f) == Stage.Drawer, "then the drawer");
        var v2 = new LegacyStateV2 { checkpoint = 3, gateOpen = true, shutterOpen = true, lightSolved = true, handle = true, handleInstalled = true, valveOpen = true,
            waterReachedWheel = true, journal = true, flashlight = true, disc = true, clue = true };
        v2.gears = new[] { true, true, false }; v2.installed = new[] { true, false, false }; v2.notes = new[] { true, false, true };
        var m = StateMigration.FromV2(v2);
        Check(m.Valid() && m.waterReachedWheel && m.basinFilled && m.valveNotch == 4 && m.weirs.SequenceEqual(new[] { 3, 1 }), "v2 water solved -> splitter set");
        Check(m.gearsHave[3] && m.gearsHave[1] && !m.gearsHave[0] && !m.machineRunning, "v2 gears mapped to 24/16");
        Check(m.stories[0] && !m.stories[1] && m.stories[2] && m.rubKit, "v2 notes -> stories, kit beside the journal");
        var bad = ExpeditionState.NewGame(); bad.checkpoint = 9; StateMigration.Repair(bad);
        Check(bad.checkpoint == 0, "repair clamps checkpoint to progress");
        var short1 = ExpeditionState.NewGame(); short1.mirrors = new[] { 1, 2 }; short1.turns = new[] { 0, 1, 2 }; short1.dict = new[] { 1 }; StateMigration.Repair(short1);
        Check(short1.Valid() && short1.mirrors.Length == 3 && short1.turns.Length == 5 && short1.turns[3] == Puzzle.TurnInitial[3], "repair resizes old arrays");
        // JSON round trip keeps everything
        var g = ExpeditionState.NewGame(Mode.Scholar, 12, true);
        g.dict[3] = 2; g.lumenAt[2] = 33f;
        var back = JsonSerializer.Deserialize<ExpeditionState>(J(g), new JsonSerializerOptions { IncludeFields = true });
        Check(J(back) == J(g), "json round trip");
    }

    // ================================================================ light geometry (Blender frame, from layout.json)
    static double[] V(JsonElement e) => e.EnumerateArray().Select(x => x.GetDouble()).ToArray();
    static double Dot(double[] a, double[] b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    static double[] Sub(double[] a, double[] b) => new[] { a[0] - b[0], a[1] - b[1], a[2] - b[2] };
    static double[] Add(double[] a, double[] b, double k = 1) => new[] { a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k };
    static double Len(double[] a) => Math.Sqrt(Dot(a, a));
    static double[] RotZ(double[] v, double a) => new[] { v[0] * Math.Cos(a) - v[1] * Math.Sin(a), v[0] * Math.Sin(a) + v[1] * Math.Cos(a), v[2] };

    /// <summary>Traces a ray through a set of mirrors (disc of radius r) to a receiver; returns true on a hit.</summary>
    static bool Trace(double[] o, double[] d, List<double[]> mc, List<double[]> normals, List<double> mr, double[] rec, double[] recN, double recR, double floor, out int bounces)
    {
        bounces = 0;
        for (int bounce = 0; bounce < 6; bounce++)
        {
            double best = 1e9; int what = -1; double[] nrm = null;
            for (int i = 0; i < mc.Count; i++)
            {
                double den = Dot(d, normals[i]); if (Math.Abs(den) < 1e-9) continue;
                double t = Dot(Sub(mc[i], o), normals[i]) / den;
                if (t > 1e-4 && t < best && Len(Sub(Add(o, d, t), mc[i])) <= mr[i]) { best = t; what = i; nrm = normals[i]; }
            }
            double dr = Dot(d, recN);
            if (Math.Abs(dr) > 1e-9) { double t = Dot(Sub(rec, o), recN) / dr; if (t > 1e-4 && t < best && Len(Sub(Add(o, d, t), rec)) <= recR) { best = t; what = 99; } }
            double tf = (floor - o[2]) / d[2];
            if (d[2] < 0 && tf > 1e-4 && tf < best) { best = tf; what = -2; }
            if (what == 99) return dr < 0;
            if (what < 0) return false;
            if (Dot(d, nrm) > 0) return false;      // back of the mirror
            var p = Add(o, d, best);
            d = Add(d, nrm, -2 * Dot(d, nrm)); o = p; bounces++;
        }
        return false;
    }

    static void Light(string path)
    {
        if (!File.Exists(path)) { Check(false, "layout.json missing: " + path); return; }
        var doc = JsonDocument.Parse(File.ReadAllText(path)).RootElement;
        if (!doc.TryGetProperty("mirrors", out var mirrorsEl) || mirrorsEl.GetArrayLength() != Puzzle.Mirrors) { Check(false, "layout.json has " + Puzzle.Mirrors + " hall mirrors"); return; }
        var sun = V(doc.GetProperty("sun_dir"));
        var sky = V(doc.GetProperty("skylight"));
        var mirrors = mirrorsEl.EnumerateArray().ToArray();
        var rec = V(doc.GetProperty("receiver"));
        var recN = doc.TryGetProperty("receiver_n", out var rn) ? V(rn) : new double[] { 0, -1, 0 };
        double recR = doc.GetProperty("receiver_r").GetDouble();
        double floor = doc.GetProperty("hall_floor").GetDouble() - 5;
        var mc = new List<double[]>(); var n0 = new List<double[]>(); var mr = new List<double>();
        foreach (var m in mirrors)
        {
            var c = V(m.GetProperty("c")); var ns = V(m.GetProperty("normal_solved"));
            int sol = m.GetProperty("solution").GetInt32();
            mc.Add(c); n0.Add(RotZ(ns, -sol * Math.PI / 4)); mr.Add(m.GetProperty("r").GetDouble());
        }
        var solutions = new List<string>();
        for (int a = 0; a < 8; a++) for (int b = 0; b < 8; b++) for (int c = 0; c < 8; c++)
        {
            var normals = new List<double[]> { RotZ(n0[0], a * Math.PI / 4), RotZ(n0[1], b * Math.PI / 4), RotZ(n0[2], c * Math.PI / 4) };
            if (Trace(sky, sun, mc, normals, mr, rec, recN, recR, floor, out int bounces) && bounces == 3) solutions.Add(a + "," + b + "," + c);
        }
        string want = string.Join(",", Puzzle.MirrorSolution);
        Check(solutions.Count == 1 && solutions[0] == want, "light puzzle has exactly one solution (" + want + "): " + string.Join(" ", solutions));
        // dawn ritual geometry: each drum opening lights all three dawn mirrors; each must throw its beam onto the star basin
        if (!doc.TryGetProperty("dawn", out var dawn)) { Check(false, "layout.json has the dawn ritual geometry"); return; }
        var star2 = V(dawn.GetProperty("star")); var star = new[] { star2[0], star2[1], 0.0 }; double starR = dawn.GetProperty("star_r").GetDouble();
        var dm = dawn.GetProperty("mirrors").EnumerateArray().ToArray();
        var openings = dawn.GetProperty("openings").EnumerateArray().Select(V).Select(o => new[] { o[0], o[1], 0.0 }).ToArray();
        Check(openings.Length == 4 && dm.Length == 3, "4 drum openings, 3 dawn mirrors");
        for (int st = 0; st < openings.Length; st++)
            for (int m = 0; m < dm.Length; m++)
            {
                var c2 = V(dm[m].GetProperty("c")); var c = new[] { c2[0], c2[1], 0.0 };
                var nInit = V(dm[m].GetProperty("normal0")); double r = dm[m].GetProperty("r").GetDouble();
                int hits = 0, hitNotch = -1;
                for (int k = 0; k < Puzzle.DawnSteps; k++)
                {
                    var n = RotZ(nInit, k * 2 * Math.PI / Puzzle.DawnSteps);
                    var d = Sub(c, openings[st]); double L = Len(d); d = new[] { d[0] / L, d[1] / L, d[2] / L };
                    if (Dot(d, n) >= 0) continue;
                    var refl = Add(d, n, -2 * Dot(d, n));
                    // closest approach of the reflected ray to the star centre
                    var w = Sub(star, c); double tt = Dot(w, refl);
                    if (tt <= 0) continue;
                    if (Len(Sub(Add(c, refl, tt), star)) <= starR) { hits++; hitNotch = k; }
                }
                Check(hits == 1 && hitNotch == Solutions.RitualTable[st][m], $"dawn stage {st} mirror {m}: notch {hitNotch} ({hits} hits) vs table {Solutions.RitualTable[st][m]}");
            }
        var tableJson = dawn.GetProperty("table").EnumerateArray().Select(r => string.Join(",", r.EnumerateArray().Select(x => x.GetInt32()))).ToArray();
        for (int st = 0; st < 4; st++) Check(tableJson[st] == string.Join(",", Solutions.RitualTable[st]), "ritual table in C# matches layout.json, stage " + st);
        // mirror maze answer (shrine 0) comes from the room geometry
        var maze = doc.GetProperty("maze").GetProperty("answer").EnumerateArray().Select(x => x.GetInt32()).ToArray();
        Check(maze.SequenceEqual(Solutions.ShrineAnswer(ExpeditionState.NewGame(), 0)), "mirror maze answer matches layout.json");
    }

    // ================================================================ scripted playthrough
    static readonly HashSet<string> prompted = new HashSet<string>();
    static ExpeditionState cur;
    static string tag;

    static readonly List<ExpeditionState> snapshots = new List<ExpeditionState>();
    static int stableCalls;

    static void Stable(string where)
    {
        if (++stableCalls % 3 == 0 && snapshots.Count < 4000) snapshots.Add(cur.Clone());
        Check(cur.Valid(), tag + " valid after " + where);
        var c = cur.Clone();
        StateMigration.Repair(c);
        string a = J(cur), b = J(c);
        if (a != b)
        {
            var da = JsonDocument.Parse(a).RootElement; var db = JsonDocument.Parse(b).RootElement;
            var diffs = da.EnumerateObject().Where(p => p.Value.GetRawText() != db.GetProperty(p.Name).GetRawText()).Select(p => p.Name + ": " + p.Value.GetRawText() + " -> " + db.GetProperty(p.Name).GetRawText());
            Check(false, tag + " repair-stable after " + where + " | " + string.Join("; ", diffs));
        }
        Check(cur.checkpoint <= Guide.MaxCheckpoint(cur), tag + " checkpoint within progress after " + where);
        foreach (var id in Rules.AllInteractables) if (Rules.Prompt(cur, id) != null && Rules.Reachable(cur, id)) prompted.Add(id);
        Check(!string.IsNullOrEmpty(Guide.Objective(cur, 0)) && !string.IsNullOrEmpty(Guide.Objective(cur, 1)) && Guide.Objective(cur, 2) == null, tag + " objectives at " + Guide.CurrentStage(cur));
        for (int t = 0; t < 3; t++) Check(!string.IsNullOrEmpty(Guide.Hint(cur.Clone(), t)), tag + " hint " + Guide.CurrentStage(cur) + " " + t);
    }

    static Result U(string id, Outcome expect, string why = "")
    {
        Check(Rules.Reachable(cur, id), tag + " reachable " + id + " " + why);
        Check(Rules.Prompt(cur, id) != null, tag + " prompt " + id + " " + why);
        prompted.Add(id);
        var r = Rules.Use(cur, id);
        Check(r.outcome == expect, tag + " " + why + ": " + id + " -> " + r + " (expected " + expect + ")");
        Stable(id);
        return r;
    }

    static void Expect(Result r, Outcome o, string why) { Check(r.outcome == o, tag + " " + why + " -> " + r + " (expected " + o + ")"); Stable(why); }
    static void StageIs(Stage st) { Check(Guide.CurrentStage(cur) == st, tag + " stage " + Guide.CurrentStage(cur) + " expected " + st); }

    static void Read(string ins, Outcome o = Outcome.ReadInscription)
    {
        var r = Rules.Use(cur, "I_Ins_" + ins);
        Check(r.outcome == o || r.outcome == Outcome.SecretFound, tag + " read " + ins + " -> " + r + " prompt " + Rules.Prompt(cur, "I_Ins_" + ins));
        Stable("read " + ins);
    }

    static void AssignAllKnown()
    {
        for (int g = 0; g < Lexicon.Words; g++)
        {
            int w = Lexicon.MeaningOf(cur, g);
            if (cur.wordKnown[w] && !Lexicon.GlyphCorrect(cur, g)) Rules.AssignGlyph(cur, g, w);
        }
        Stable("dictionary");
    }

    static void Wait(float sec) { foreach (var e in Rules.Tick(cur, sec)) { } Stable("wait " + sec); }

    static void UseTimes(string id, int times, Outcome last, Outcome mid)
    {
        for (int i = 0; i < times; i++) U(id, i == times - 1 ? last : mid, "x" + (i + 1));
    }

    static int Turns(int from, int to, int n) { return ((to - from) % n + n) % n; }

    static void Playthrough(Mode mode, int seed, bool ngp, bool optional)
    {
        tag = mode + "/" + seed + (ngp ? "/NG+" : "");
        cur = ExpeditionState.NewGame(mode, seed, ngp);
        Stable("new game");
        // ---------------------------------------------------------------- Chapter I
        StageIs(Stage.Camp);
        Check(Rules.Use(cur, "I_Ins_rub_board").outcome == Outcome.CannotRead, tag + " board needs journal");
        U("I_Journal", Outcome.PickedJournal); U("I_Flashlight", Outcome.PickedFlashlight); StageIs(Stage.Camp);
        U("I_RubKit", Outcome.PickedRubKit); StageIs(Stage.RubBoard);
        Read("rub_board"); StageIs(Stage.Disc);
        AssignAllKnown();
        Check(cur.groupDone[0], tag + " group 0 confirmed");
        U("I_Note0", Outcome.PickedStory); U("I_Story12", Outcome.PickedStory);
        U("I_Disc", Outcome.PickedDisc); StageIs(Stage.Clue);
        Check(Rules.RecordClue(cur, true) && cur.wordKnown[8] && cur.wordKnown[9], tag + " AR-1 teaches Trước/Sau"); Rules.MarkAr(cur, 1, true); Stable("clue");
        StageIs(Stage.Gate);
        Check(!Rules.Reachable(cur, "I_Mirror0") && !Rules.Reachable(cur, "I_Valve"), tag + " inner areas closed");
        U("I_GateLever", Outcome.GateRefused, "wrong symbols");
        var o = Solutions.GateOrder(cur);
        var pick = U("I_Dial0", Outcome.ChooseSymbol);
        Check(pick.value == ExpeditionState.AncientMark, tag + " dial picker shows the ancient mark");
        for (int i = 0; i < 3; i++) Expect(Rules.SetDial(cur, i, o[i]), Outcome.DialTurned, "set dial " + i);
        U("I_GateLever", Outcome.GateOpened); StageIs(Stage.Light);
        Check(cur.checkpoint == 1, tag + " checkpoint 1");
        U("I_Dial0", Outcome.Locked);
        // temple of light
        U("I_ShutterLever", Outcome.ShutterOpened);
        Read("hall_stele"); U("I_Note1", Outcome.PickedStory); U("I_Gear4", Outcome.PickedGear); U("I_Gear5", Outcome.PickedGear); U("I_Story3", Outcome.PickedStory); U("I_Story13", Outcome.PickedStory);
        for (int m = 0; m < Puzzle.Mirrors; m++) for (int i = 0; i < Puzzle.MirrorSolution[m]; i++) U("I_Mirror" + m, Outcome.MirrorTurned);
        Check(!Rules.ConfirmLight(cur), tag + " no answer without amber glass");
        U("I_Amber", Outcome.AmberToggled);
        Check(Rules.ConfirmLight(cur) && cur.lightSolved && cur.checkpoint == 2, tag + " sun stele answers"); Stable("light");
        U("I_Mirror0", Outcome.Locked); U("I_Amber", Outcome.Locked);
        if (optional) { U("I_Artifact6", Outcome.PickedArtifact); }
        // waterworks
        StageIs(Stage.Handle);
        U("I_Valve", Outcome.HandleMissing); U("I_Handle", Outcome.PickedHandle); StageIs(Stage.Valve);
        U("I_Note2", Outcome.PickedStory); U("I_Story7", Outcome.PickedStory); U("I_Gear2", Outcome.PickedGear);
        U("I_Valve", Outcome.HandleAttached); U("I_Valve", Outcome.ChooseValveNotch);
        Read("valve_stele"); Read("route_stele");
        Expect(Rules.SetValve(cur, 6), Outcome.ValveOverflow, "valve 6 overflows");
        Check(cur.reservoirLow && Puzzle.SourceUnits(cur) == 0, tag + " reservoir empties");
        Wait(70f); Check(cur.reservoirLow, tag + " no refill while the valve is still too open");
        var v4 = Rules.SetValve(cur, 4); Expect(v4, Outcome.ValveSet, "valve 4 while low");
        Check(v4.text != null && cur.reservoirLow, tag + " refill message");
        float refillT = cur.Diff.refillSeconds;                   // bản 7: 20 / 60 / 90 s by mode
        Wait(refillT - 1f); Check(cur.reservoirLow, tag + " still refilling just before " + refillT + " s");
        var refill = Rules.Tick(cur, 1.5f); Stable("refill");
        Check(refill.Any(e => e.outcome == Outcome.ReservoirRefilled) && !cur.reservoirLow, tag + " refilled after " + refillT + " s");
        StageIs(Stage.Network);
        var targetTurns = Puzzle.TurntableSolutionDefault();
        bool connected = false;
        for (int i = 0; i < Puzzle.Turntables; i++)
            for (int k = Turns(cur.turns[i], targetTurns[i], 4); k > 0; k--) { var r = U("I_Turn" + i, Outcome.TurntableTurned); connected |= r.waterConnected; }
        Check(!connected && !cur.waterReachedWheel, tag + " turntables alone do not solve (weirs shut)");
        U("I_Weir0", Outcome.WeirSet); U("I_Weir0", Outcome.WeirSet); U("I_Weir0", Outcome.WeirSet);
        Check(!cur.waterReachedWheel && Puzzle.Network(cur).WheelTurns && !Puzzle.Network(cur).BasinFills, tag + " wheel turns, basin dry");
        var wr = U("I_Weir1", Outcome.WeirSet);
        Check(wr.waterConnected && cur.waterReachedWheel && cur.basinFilled && cur.checkpoint == 3, tag + " last weir solves the network");
        U("I_Turn1", Outcome.Locked); U("I_Weir1", Outcome.Locked);
        Check(Rules.SetValve(cur, 2).outcome == Outcome.None, tag + " valve pinned");
        if (optional) { SolveSimpleShrine(1); }
        // workshop
        StageIs(Stage.Gears);
        U("I_Gear0", Outcome.PickedGear); U("I_Gear1", Outcome.PickedGear); U("I_Gear3", Outcome.PickedGear);
        U("I_Story6", Outcome.PickedStory); Read("gear_dial"); Read("drawer_plate");
        U("I_MachineLever", Outcome.MachineMissingGears);
        var sol = Puzzle.GearSolutions(cur)[0];
        // a wrong set first
        int[] wrong = Enumerable.Range(0, 6).Where(g => !sol.Contains(g)).Concat(sol).Take(4).ToArray();
        for (int k = 0; k < 4; k++) { U("I_Socket" + k, Outcome.ChooseGear); Expect(Rules.InstallGear(cur, k, wrong[k]), Outcome.GearInstalled, "install " + k); }
        StageIs(Stage.Machine);
        var mr = Rules.Use(cur, "I_MachineLever");
        Check(mr.outcome == Outcome.MachineJam || mr.outcome == Outcome.MachineOverspeed, tag + " wrong ratio refused: " + mr); Stable("wrong ratio");
        // sockets 0 and 3 give their gear back on use; the two-layer stud (1, 2) opens the chooser, whose "Tháo" button
        // calls RemoveGear for the layer picked
        foreach (int k in new[] { 0, 3 }) U("I_Socket" + k, Outcome.GearRemoved);
        foreach (int k in new[] { 1, 2 }) { U("I_Socket" + k, Outcome.ChooseGear); Expect(Rules.RemoveGear(cur, k), Outcome.GearRemoved, "take off layer " + k); }
        Check(Rules.InstallGear(cur, 0, 99).outcome == Outcome.None, tag + " bad gear id");
        for (int k = 0; k < 4; k++) { U("I_Socket" + k, Outcome.ChooseGear); Expect(Rules.InstallGear(cur, k, sol[k]), Outcome.GearInstalled, "install right " + k); }
        Check(Rules.InstallGear(cur, 0, sol[1]).outcome == Outcome.None, tag + " gear cannot be in two sockets");
        U("I_MachineLever", Outcome.MachineStarted); Check(cur.checkpoint == 4, tag + " checkpoint 4");
        U("I_Socket0", Outcome.Locked);
        if (optional) { SolveSimpleShrine(2); }
        // sanctuary
        StageIs(Stage.Diorama);
        var ar2 = U("I_Diorama", Outcome.EnterAr); Check(ar2.index == 2, tag + " AR-2");
        Expect(Rules.ReadInscription(cur, "diorama_north", true), Outcome.ReadInscription, "diorama north face");
        Check(cur.dioramaRead, tag + " regulator order known"); StageIs(Stage.MainValves);
        var q = Solutions.RegulatorOrder(cur);
        U("I_FinalValve" + q[0], Outcome.FinalValveTurned);
        U("I_FinalValve" + q[2], Outcome.FinalValveWrong, "wrong second valve resets");
        Check(cur.finalStep == 0, tag + " reset");
        U("I_FinalValve" + q[0], Outcome.FinalValveTurned); U("I_FinalValve" + q[1], Outcome.FinalValveTurned);
        if (optional) U("I_Artifact8", Outcome.PickedArtifact);
        U("I_FinalValve" + q[2], Outcome.PoolFilled);
        Check(cur.chapter == 2 && cur.poolFilled && cur.checkpoint == 5 && cur.Night, tag + " dusk -> chapter II");
        // ---------------------------------------------------------------- Chapter II
        StageIs(Stage.Drawer);
        U("I_Drawer", Outcome.ChooseDrawer);
        Expect(Rules.SetDrawer(cur, 0, 3, 0), Outcome.DrawerWrong, "drawer 0-3-0");
        Check(Rules.Prompt(cur, "I_DrawerLens") == null, tag + " lens not reachable while the drawer is shut");
        Expect(Rules.SetDrawer(cur, 0, 4, 0), Outcome.DrawerOpened, "drawer 0-4-0");
        Check(!cur.focusLens, tag + " opening the drawer does not take the lens"); StageIs(Stage.Drawer);
        Check(Rules.Prompt(cur, "I_DrawerLens") != null, tag + " lens prompt once open");
        U("I_DrawerLens", Outcome.PickedFocusLens);
        Check(cur.focusLens && Rules.Prompt(cur, "I_DrawerLens") == null, tag + " focus lens taken"); StageIs(Stage.Lumen);
        Check(Rules.ChargeLumen(cur, 0).outcome == Outcome.None, tag + " lumen needs the focus beam on");
        Check(Rules.CycleLens(cur) == 1, tag + " lens cycle to focus"); cur.torchOn = true; Stable("torch on");
        Check(Rules.Prompt(cur, "I_Story14") == null, tag + " uv story invisible without UV");
        float win = cur.Diff.lumenSeconds;
        Expect(Rules.ChargeLumen(cur, 0), Outcome.LumenCharged, "lumen 0");
        Wait(win + 1);
        for (int i = 1; i < 5; i++) Expect(Rules.ChargeLumen(cur, i), i < 4 ? Outcome.LumenCharged : Outcome.LumenCharged, "lumen " + i);
        Check(!cur.lumenDone && Guide.LumenLit(cur) == 4, tag + " first stone faded");
        Expect(Rules.ChargeLumen(cur, 0), Outcome.LumenChain, "relight 0");
        Check(cur.lumenDone && cur.checkpoint == 6, tag + " postern open");
        StageIs(Stage.Forest);
        Read("postern_rose"); Read("forest_route");
        var route = Solutions.ForestRoute(cur);
        Expect(Rules.EnterTrigger(cur, "TRIG_J0_" + route[0]), Outcome.ForestRight, "junction 0");
        int wrongDir = route[1] == 18 ? 17 : 18;
        var fw = Rules.EnterTrigger(cur, "TRIG_J1_" + wrongDir);
        Expect(fw, Outcome.ForestWrong, "junction 1 wrong");
        if (cur.Diff.mistakeCost == 0)
            Check(cur.forestStep == 1 && fw.value == 1, tag + " Khám phá: back to the junction just left");
        else
        {
            Check(cur.forestStep == 0 && fw.value == 0, tag + " looped back");
            Expect(Rules.EnterTrigger(cur, "TRIG_J1_" + route[1]), Outcome.None, "junction 1 before 0 ignored");
            Expect(Rules.EnterTrigger(cur, "TRIG_J0_" + route[0]), Outcome.ForestRight, "junction 0 again");
        }
        Expect(Rules.EnterTrigger(cur, "TRIG_J1_" + route[1]), Outcome.ForestRight, "junction 1");
        Expect(Rules.EnterTrigger(cur, "TRIG_J2_" + route[2]), Outcome.ForestDone, "junction 2");
        StageIs(Stage.UvLens);
        U("I_Backpack", Outcome.PickedBackpack); U("I_Story16", Outcome.PickedStory);
        Check(cur.checkpoint == 7, tag + " checkpoint 7");
        StageIs(Stage.UvLines);
        Check(Rules.CycleLens(cur) == 2, tag + " lens cycle to UV"); Stable("uv lens");
        for (int k = 0; k < 6; k++) Read("uv" + k);
        Check(Lexicon.UvMainRead(cur) == 6, tag + " six UV lines");
        if (optional)
        {
            U("I_Story14", Outcome.PickedStory); U("I_Story15", Outcome.PickedStory);
            U("I_Banner", Outcome.BannerLifted);
            Read("uv6"); Read("uv7");
            Check(cur.secrets[0] && cur.secrets[1], tag + " Ngày/Đêm secrets");
            U("I_SealHalf0", Outcome.PickedSealHalf);
        }
        StageIs(Stage.UvLines);
        Check(Rules.Prompt(cur, "I_FallGate") == null, tag + " fall gate hidden before Mai's mark");
        Expect(Rules.SeeMark(cur, Puzzle.FallMark), Outcome.MarkSeen, "Mai's mark at the fall");
        StageIs(Stage.FallGate);
        U("I_Story8", Outcome.PickedStory);
        U("I_FallGate", Outcome.FallGateClosed);
        StageIs(Stage.Eyes);
        U("I_Story9", Outcome.PickedStory);
        Read("eyes_order");
        Rules.CycleLens(cur); Rules.CycleLens(cur); Check(cur.lens == 1, tag + " back to focus lens"); Stable("focus again");
        var eo = Solutions.EyeOrder(cur);
        Expect(Rules.LightEye(cur, eo[0] - 16), Outcome.EyeLit, "eye 1");
        Expect(Rules.LightEye(cur, eo[0] - 16), Outcome.None, "relighting a lit eye does nothing");
        var ew = Rules.LightEye(cur, eo[2] - 16);
        Expect(ew, Outcome.EyeWrong, "wrong eye");
        bool keep = cur.Diff.mistakeCost == 0;
        Check(cur.eyesProgress == (keep ? 1 : 0) && ew.value == cur.eyesProgress, tag + (keep ? " Khám phá keeps the lit eye" : " wrong eye resets"));
        for (int i = keep ? 1 : 0; i < 4; i++) Expect(Rules.LightEye(cur, eo[i] - 16), i < 3 ? Outcome.EyeLit : Outcome.EyesDone, "eye " + i);
        Check(cur.checkpoint == 8, tag + " checkpoint 8");
        // bản 7: the bronze door, the armillary the survey team left set, the ring stones and the drain are one cinematic
        Check(cur.moonOnPool && cur.poolDrained && Puzzle.RingCorrect(cur), tag + " the eyes open the observatory and drain the pool");
        StageIs(Stage.Cistern);
        Check(Rules.Prompt(cur, "I_Ring0") == null, tag + " ring stones are no longer a puzzle");
        U("I_Armillary0", Outcome.Locked, "armillary stays as the team left it");
        Read("obs_stele");
        if (optional)
        {
            U("I_StarRule", Outcome.PickedStarRule);
            var ar3 = U("I_SkyAr", Outcome.EnterAr); Check(ar3.index == 3, tag + " AR-3");
            int target = Solutions.Constellation(cur);
            Expect(Rules.SeeConstellation(cur, (target + 1) % 8), Outcome.ConstellationSeen, "other constellation");
            Expect(Rules.SeeConstellation(cur, target), Outcome.SkyRead, "the stele's constellation");
            for (int k = 0; k < 8; k++) Rules.SeeConstellation(cur, k);
            Stable("all constellations");
            Check(cur.secrets[6], tag + " second star map");
            U("I_Artifact10", Outcome.PickedArtifact);
        }
        U("I_Story10", Outcome.PickedStory);
        U("I_Sluice0", Outcome.Info, "levers wedged by Đinh Vũ");
        Check(!cur.cisternLevers[0] && !cur.cisternLevers[1] && !Puzzle.TideOn(cur), tag + " no tide in the cistern");
        if (optional) { U("I_SealHalf1", Outcome.PickedSealHalf); Check(cur.artifacts[7], tag + " seal assembled"); Expect(Rules.Secret(cur, 2), Outcome.SecretFound, "seal secret"); SolveRun(); }
        Expect(Rules.EnterTrigger(cur, "TRIG_Camp"), Outcome.CampReached, "camp trigger");
        Check(cur.checkpoint == 10, tag + " camp checkpoint");
        U("I_TabletDoor", Outcome.TabletsMissing);
        U("I_Recorder", Outcome.PickedStory); Check(cur.stories[11], tag + " recorder");
        StageIs(Stage.Tablets);
        U("I_Story4", Outcome.PickedStory); Check(cur.wordKnown[22], tag + " camp letter teaches Người đến sau");
        Read("tablet_door");
        var tc = U("I_TabletCrate", Outcome.TabletDoorOpened);
        Check(cur.tablets && cur.tabletDoorOpen && tc.value == 1, tag + " the crate's numbered slabs open the door");
        Check(Rules.Prompt(cur, "I_TabletDoor") == null, tag + " open tablet door has no prompt");
        U("I_Shortcut", Outcome.ShortcutOpened);
        StageIs(Stage.Rest);
        Check(Rules.Prompt(cur, "I_Bedroll") == null, tag + " bedroll needs the room");
        Expect(Rules.EnterTrigger(cur, "TRIG_SteleRoom"), Outcome.SteleRoomEntered, "stele room");
        U("I_Story5", Outcome.PickedStory);
        U("I_Bedroll", Outcome.Rested);
        Check(cur.chapter == 3 && cur.checkpoint == 11 && cur.Dawn, tag + " dawn");
        // ---------------------------------------------------------------- Chapter III
        StageIs(Stage.Dig);
        var ar5 = U("I_DigSite", Outcome.EnterAr); Check(ar5.index == 5 && ar5.value == 0, tag + " AR-5 dig");
        Check(Rules.AssembleStele(cur).outcome == Outcome.None, tag + " cannot assemble without fragments");
        for (int k = 0; k < Puzzle.Fragments; k++) Expect(Rules.DigFragment(cur, k), Outcome.FragmentFound, "fragment " + k);
        // bản 8: with all five pieces the stele itself offers the assembly (it used to say they were still buried)
        Check(Rules.Prompt(cur, "I_Stele") != null && !Rules.Prompt(cur, "I_Stele").StartsWith("·"), tag + " stele offers the assembly");
        var ar5a = U("I_Stele", Outcome.EnterAr); Check(ar5a.index == 5 && ar5a.value == 0, tag + " AR-5 assembly from the stele");
        Check(FireflyPlan.Targets(cur)[0] == "I_Stele", tag + " firefly leads back to the stele");
        Expect(Rules.AssembleStele(cur), Outcome.SteleRestored, "assemble");
        if (optional) { while (cur.lens != 2) Rules.CycleLens(cur); U("I_Story17", Outcome.PickedStory); U("I_Artifact11", Outcome.PickedArtifact); while (cur.lens != 1) Rules.CycleLens(cur); Stable("lens"); }
        StageIs(Stage.Stele);
        var ar5b = U("I_Stele", Outcome.EnterAr); Check(ar5b.value == 1, tag + " AR-5 stele");
        for (int f = 0; f < 3; f++) Expect(Rules.ReadSteleFace(cur, f), Outcome.SteleFaceRead, "face " + f);
        Check(cur.wordKnown[23], tag + " front teaches Lời hẹn");
        // dictionary one short of the threshold, then complete
        AssignAllKnown();
        int correct = Lexicon.CorrectCount(cur);
        Check(correct == (optional ? 24 : 22), tag + " dictionary " + correct);
        if (!optional)
        {
            int g0 = Lexicon.GlyphFor(cur, 20);
            // undo one group's confirmation is impossible (locked): test the threshold with a fresh clone instead
            var low = cur.Clone(); low.groupDone[5] = false; low.dict[g0] = -1;
            Check(Rules.ReadSteleFace(low, 3).outcome == Outcome.SteleBackPartial, tag + " back partial below 22");
        }
        Expect(Rules.ReadSteleFace(cur, 3), Outcome.SteleBackRead, "back read");
        StageIs(Stage.Ritual);
        U("I_AltarPassage", Outcome.AltarPassageOpened);
        if (Puzzle.RitualTimed(cur))
        {
            // the dawn ritual on the clock (Học giả): start of a drum cycle
            WaitToStage(0);
            var early = U("I_StarSluice", Outcome.SluiceEarly);
            SetDawn(0); Expect(Rules.RitualSegment(cur, 0), Outcome.RitualSegment, "stage 0");
            Expect(Rules.RitualSegment(cur, 0), Outcome.None, "stage 0 again");
            // miss stage 1 on purpose
            WaitToStage(2); SetDawn(2);
            Expect(Rules.RitualSegment(cur, 1), Outcome.None, "stage 1 is not current");
            Expect(Rules.RitualSegment(cur, 2), Outcome.RitualSegment, "stage 2");
            WaitToStage(3); SetDawn(3);
            Expect(Rules.RitualSegment(cur, 3), Outcome.None, "stage 3 needs water");
            U("I_StarSluice", Outcome.SluiceOpened);
            Expect(Rules.RitualSegment(cur, 3), Outcome.RitualSegment, "stage 3 with water");
            WaitToStage(1); SetDawn(1);
            Expect(Rules.RitualSegment(cur, 1), Outcome.RitualDone, "missed stage comes round again");
        }
        else
        {
            // the waiting drum: no clock; each lit petal turns it to the next opening
            Check(Puzzle.RitualStage(cur, cur.seconds) == 0, tag + " drum starts at opening 1");
            U("I_StarSluice", Outcome.SluiceEarly);
            Check(!Puzzle.SluiceOpen(cur, cur.seconds), tag + " an early sluice does not stay open");
            Wait(600f);
            Check(Puzzle.RitualStage(cur, cur.seconds) == 0, tag + " the drum waits however long it takes");
            SetDawn(0); Expect(Rules.RitualSegment(cur, 0), Outcome.RitualSegment, "stage 0");
            Check(Puzzle.RitualStage(cur, cur.seconds) == 1, tag + " drum moved to opening 2");
            Expect(Rules.RitualSegment(cur, 0), Outcome.None, "stage 0 again");
            SetDawn(1); Expect(Rules.RitualSegment(cur, 1), Outcome.RitualSegment, "stage 1");
            SetDawn(2); Expect(Rules.RitualSegment(cur, 2), Outcome.RitualSegment, "stage 2");
            SetDawn(3);
            Expect(Rules.RitualSegment(cur, 3), Outcome.None, "stage 3 needs water");
            U("I_StarSluice", Outcome.SluiceOpened);
            Expect(Rules.RitualSegment(cur, 3), Outcome.RitualDone, "last petal with water");
        }
        Check(cur.ending == 1 && cur.chapter == 4 && cur.ritualDone, tag + " normal ending");
        // bản 8: the restored site opens the gate above the fall again; the explorer can shut / open it from then on
        Check(cur.fallStopped && cur.fallReopened && Puzzle.FallFlowing(cur), tag + " the fall runs again after the ritual");
        Check(!Rules.Reachable(cur, "I_Eye0"), tag + " the passage behind the running fall is closed");
        var fg = U("I_FallGate", Outcome.FallGateClosed); Check(fg.index == 1 && !Puzzle.FallFlowing(cur), tag + " fall gate shut again by hand");
        Check(Rules.Reachable(cur, "I_Eye0"), tag + " behind the fall again");
        U("I_FallGate", Outcome.FallGateOpened); Check(Puzzle.FallFlowing(cur), tag + " fall gate opened again");
        // ---------------------------------------------------------------- Ending
        StageIs(Stage.Sluice);
        U("I_ForestSluice", Outcome.TrueEnding);
        Check(cur.ending == 2, tag + " true ending");
        StageIs(Stage.Epilogue);
        if (optional)
        {
            foreach (int sh in new[] { 0, 3, 4 }) { cur.epilogueNight = sh != 4; Stable("night " + sh); if (Puzzle.ShrineKind[sh] == 4) SolveBells(sh); else SolveSimpleShrine(sh); }
            U("I_Artifact9", Outcome.PickedArtifact);
            Expect(Rules.Secret(cur, 3), Outcome.SecretFound, "mask secret");
            Expect(Rules.Secret(cur, 4), Outcome.SecretFound, "photo secret");
            Rules.SetEpilogueNight(cur, true); Rules.CycleLens(cur); if (cur.lens != 2) Rules.CycleLens(cur);
            foreach (var e in Story.All) if (!cur.stories[e.index]) U(e.node, Outcome.PickedStory, "story " + e.index);
            Check(cur.StoriesFound == 18 && cur.secrets[7], tag + " all stories, Mai secret");
            Check(cur.SecretsFound == 8, tag + " all secrets " + cur.SecretsFound);
            Check(cur.ArtifactsFound == 12, tag + " all artifacts " + cur.ArtifactsFound);
            var sc = Score.Compute(cur);
            Check(sc.reunion && sc.trueEnding && sc.dictionary == 24 && sc.secrets == 8, tag + " score card");
        }
        Check(cur.PuzzlesSolved == 22, tag + " 22 main puzzles: " + cur.PuzzlesSolved);
        if (ngp)
        {
            for (int sh = 6; sh < 8; sh++) { if (Puzzle.ShrineKind[sh] == 4) SolveBells(sh); else SolveSimpleShrine(sh); }
            Check(cur.shrineDone[6] && cur.shrineDone[7], tag + " NG+ shrines");
        }
        var card = Score.Compute(cur);
        Check(card.rank != null && card.points >= 0 && card.points <= 100, tag + " score " + card.points + " " + card.rank);
    }

    /// <summary>Turns each part the needed number of times; every move but the very last reports `mid`, the last `last`.</summary>
    static void TurnUntil(string[] ids, Func<int, int> needed, Outcome mid, Outcome last)
    {
        int total = 0;
        for (int i = 0; i < ids.Length; i++) total += needed(i);
        int done = 0;
        for (int i = 0; i < ids.Length; i++)
            for (int k = needed(i); k > 0; k--) { done++; U(ids[i], done == total ? last : mid, "turn " + ids[i]); }
        Check(total > 0, tag + " something to turn for " + ids[0]);
    }

    static void WaitToStage(int st)
    {
        for (int guard = 0; guard < 8 && Puzzle.RitualStage(cur, cur.seconds) != st; guard++)
            Wait(Puzzle.RitualStageLeft(cur, cur.seconds) + 0.01f);
        Check(Puzzle.RitualStage(cur, cur.seconds) == st, tag + " reached drum stage " + st);
    }

    static void SetDawn(int st)
    {
        var n = Solutions.RitualNotches(cur, st);
        for (int m = 0; m < 3; m++) for (int k = Turns(cur.dawnMirrors[m], n[m], Puzzle.DawnSteps); k > 0; k--) U("I_DawnMirror" + m, Outcome.DawnMirrorTurned);
    }

    static void SolveSimpleShrine(int sh)
    {
        Read("shrine" + sh);
        var a = Solutions.ShrineAnswer(cur, sh);
        int off = Puzzle.ShrineOffset[sh];
        TurnUntil(Enumerable.Range(0, a.Length).Select(p => "I_Shrine" + sh + "_" + p).ToArray(), p => Turns(cur.shrinePos[off + p], a[p], Puzzle.ShrineSteps(sh)), Outcome.ShrinePartMoved, Outcome.ShrineSolved);
        Check(cur.shrineDone[sh], tag + " shrine " + sh + " solved");
        if (sh < Puzzle.BaseShrines) Check(cur.artifacts[sh], tag + " shrine reward " + sh);
    }

    static void SolveBells(int sh)
    {
        Read("shrine" + sh);
        var a = Solutions.ShrineAnswer(cur, sh);
        if (sh == 4) foreach (int b in Puzzle.AsterMotif) Rules.Use(cur, "I_Shrine4_" + b);
        Stable("motif");
        if (sh == 4) Check(cur.secrets[5], tag + " Aster motif secret");
        if (cur.shrineDone[sh]) return;   // the motif happened to contain the answer
        cur.shrinePos[Puzzle.ShrineOffset[sh]] = 0; Stable("reset bells");
        for (int i = 0; i < a.Length; i++) Rules.Use(cur, "I_Shrine" + sh + "_" + a[i]);
        Stable("bells");
        Check(cur.shrineDone[sh], tag + " bell shrine " + sh);
    }

    static void SolveRun()
    {
        Read("shrine5");
        for (int k = 0; k < 8; k++) Rules.ChargeRunStone(cur, k);
        Stable("run");
        Check(cur.shrineDone[5] && cur.artifacts[5], tag + " lumen run");
    }

    // ================================================================ coverage
    static void Coverage()
    {
        // bản 7: the moonlit reflection of the ring words is gone with the old ring-stone puzzle (the pool drains with the eyes)
        var retired = new HashSet<string> { "I_Ins_pool_ring" };
        var never = Rules.AllInteractables.Where(id => !prompted.Contains(id) && !retired.Contains(id)).ToList();
        Check(never.Count == 0, "every interactable had a prompt in some playthrough: missing " + string.Join(",", never));
        foreach (var e in Story.All) Check(Rules.Known(e.node), "story node registered " + e.node);
        foreach (var ins in Lexicon.All.Where(i => i.ink != Ink.Ar)) Check(Rules.Known("I_Ins_" + ins.id), "inscription node registered " + ins.id);
        Check(Rules.AllInteractables.Distinct().Count() == Rules.AllInteractables.Count, "no duplicate interactables");
    }

    // ================================================================ hints
    static void Hints()
    {
        foreach (Mode m in Enum.GetValues(typeof(Mode)))
        {
            var s = ExpeditionState.NewGame(m, 0, false);
            var d = Difficulty.Get(m);
            var h0 = Guide.RequestHint(s);
            Check(h0.tier == 0 && h0.isNew && s.hints == 1 && s.hintsByTier[0] == 1, m + " first hint tier 0");
            var h1 = Guide.RequestHint(s);
            if (d.hintTiers == 1) Check(h1.tier == 0 && h1.nextIn < 0, m + " only tier 0");
            else if (d.hintCooldown <= 0) Check(h1.tier == 1 && h1.isNew, m + " no cooldown -> tier 1 at once");
            else
            {
                Check(h1.tier == 0 && h1.nextIn > 0, m + " cooldown blocks tier 1");
                Rules.Tick(s, d.hintCooldown + 1);
                var h2 = Guide.RequestHint(s);
                Check(h2.tier == 1 && h2.isNew, m + " tier 1 after cooldown");
            }
            s.journal = s.flashlight = s.rubKit = true;    // stage change resets the tiers
            var h3 = Guide.RequestHint(s);
            Check(h3.tier == 0, m + " new stage restarts at tier 0");
        }
        // decoding hints give one glyph, then the whole sentence (manual dictionary: Học giả, canonical answers)
        var g = ExpeditionState.NewGame(Mode.Scholar, 0, false);
        g.journal = g.rubKit = g.flashlight = g.disc = g.clue = true; Lexicon.Read(g, "rub_board"); Lexicon.Read(g, "disc_back");
        Check(Guide.CurrentStage(g) == Stage.Gate, "gate stage");
        Check(!Guide.Hint(g, 0).Contains("Trái"), "tier 0 does not reveal");
        string one = Guide.Hint(g, 1);
        Check(one.Contains("nghĩa là") && g.glyphHints.Length == 1, "tier 1 gives one glyph: " + one);
        string all = Guide.Hint(g, 2);
        Check(all.Contains("Lá") && all.Contains("Nắng") && all.Contains("Trước"), "tier 2 translates: " + all);
    }

    // ================================================================ monkey
    static void Monkey()
    {
        var rng = new Random(4321);
        int runs = 0, chapter3 = 0, violations = 0, steps = 0;
        var ids = Rules.AllInteractables.ToList();
        for (int run = 0; run < 1200; run++)
        {
            var mode = (Mode)(run % 3);
            var s = run % 4 == 0 || snapshots.Count == 0 ? ExpeditionState.NewGame(mode, run % 5 == 0 ? 0 : run, run % 7 == 0) : snapshots[rng.Next(snapshots.Count)].Clone();
            for (int step = 0; step < 600; step++)
            {
                steps++;
                int pick = rng.Next(30);
                try
                {
                    switch (pick)
                    {
                        case 0: Rules.SetDial(s, rng.Next(4), rng.Next(6) - 1); break;
                        case 1: Rules.SetValve(s, rng.Next(9) - 1); break;
                        case 2: Rules.InstallGear(s, rng.Next(5) - 1, rng.Next(7) - 1); break;
                        case 3: Rules.SetDrawer(s, rng.Next(8), rng.Next(8), rng.Next(8)); break;
                        case 4: if (Rules.Reachable(s, "I_Lumen0")) Rules.ChargeLumen(s, rng.Next(6)); break;
                        case 5: if (Rules.Reachable(s, "I_Story15")) Rules.EnterTrigger(s, "TRIG_J" + rng.Next(3) + "_" + (16 + rng.Next(4))); break;
                        case 6: Rules.SeeMark(s, rng.Next(5)); break;
                        case 7: if (Rules.Reachable(s, "I_Eye0")) Rules.LightEye(s, rng.Next(5)); break;
                        case 8: if (Rules.Reachable(s, "I_SkyAr")) Rules.SeeConstellation(s, rng.Next(9)); break;
                        case 9: if (Rules.Reachable(s, "I_TabletDoor")) Rules.PlaceTablets(s, Enumerable.Range(0, 5).Select(_ => rng.Next(6)).ToArray()); break;
                        case 10: if (Rules.Reachable(s, "I_DigSite")) Rules.DigFragment(s, rng.Next(6)); break;
                        case 11: Rules.AssembleStele(s); break;
                        case 12: Rules.ReadSteleFace(s, rng.Next(5)); break;
                        case 13: Rules.ConfirmSteleBack(s); break;
                        case 14: Rules.RitualSegment(s, rng.Next(4)); break;
                        case 15: if (Rules.Reachable(s, "I_Shrine5_0")) Rules.ChargeRunStone(s, rng.Next(9)); break;
                        case 16: Rules.Secret(s, rng.Next(9)); break;
                        case 17: { int g = rng.Next(24); int w = rng.Next(3) == 0 ? -1 : rng.Next(3) == 0 ? Lexicon.MeaningOf(s, g) : rng.Next(28); Rules.AssignGlyph(s, g, w); break; }
                        case 18: if (s.disc) Rules.RecordClue(s, rng.Next(2) == 0); break;
                        case 19: Rules.Tick(s, (float)rng.NextDouble() * 40f); break;
                        case 20: Rules.CycleLens(s); break;
                        case 21: s.torchOn = s.flashlight && !s.torchOn; break;
                        case 22: Rules.ConfirmLight(s); break;
                        case 23: Guide.RequestHint(s); break;
                        case 24: if (Rules.Reachable(s, "I_Ring0") || Rules.Reachable(s, "I_TabletDoor")) Rules.EnterTrigger(s, "TRIG_SteleRoom"); break;
                        case 25: Rules.Crank(s, (float)rng.NextDouble() * 5f); break;
                        default:
                            {
                                // guided: take the action the playthrough would take next, often enough to make progress
                                string id = ids[rng.Next(ids.Count)];
                                if (!Rules.Reachable(s, id)) break;
                                var r = Rules.Use(s, id);
                                if (r.outcome == Outcome.ChooseSymbol) Rules.SetDial(s, r.index, Solutions.GateOrder(s)[r.index]);
                                if (r.outcome == Outcome.ChooseValveNotch) Rules.SetValve(s, rng.Next(2) == 0 ? 4 : rng.Next(8));
                                if (r.outcome == Outcome.ChooseGear) Rules.InstallGear(s, r.index, rng.Next(6));
                                if (r.outcome == Outcome.ChooseDrawer) Rules.SetDrawer(s, 0, rng.Next(2) == 0 ? 4 : rng.Next(8), 0);
                                if (r.outcome == Outcome.EnterAr && r.index == 2) Rules.ReadInscription(s, "diorama_north", true);
                                break;
                            }
                    }
                }
                catch (Exception e) { violations++; Console.WriteLine("exception run " + run + " pick " + pick + ": " + e); break; }
                if (!s.Valid()) { violations++; Console.WriteLine("invalid at run " + run + " pick " + pick); break; }
                var c = s.Clone();
                StateMigration.Repair(c);
                string a = J(s), b = J(c);
                if (a != b)
                {
                    violations++;
                    var da = JsonDocument.Parse(a).RootElement; var db = JsonDocument.Parse(b).RootElement;
                    var diffs = da.EnumerateObject().Where(p => p.Value.GetRawText() != db.GetProperty(p.Name).GetRawText()).Select(p => p.Name + ": " + p.Value.GetRawText() + " -> " + db.GetProperty(p.Name).GetRawText());
                    Console.WriteLine("repair changed state at run " + run + " pick " + pick + ": " + string.Join("; ", diffs));
                    break;
                }
                if (s.checkpoint > Guide.MaxCheckpoint(s)) { violations++; Console.WriteLine("checkpoint ahead at run " + run); break; }
                Guide.Objective(s, 0); Guide.Hint(s.Clone(), rng.Next(3));
                if (s.chapter >= 3) chapter3++;
                if (s.ending == 2) break;
            }
            runs++;
        }
        Check(violations == 0, "guided monkey: every state valid and repair-stable (" + runs + " runs, " + steps + " steps, " + chapter3 + " reached dawn)");
    }
}
