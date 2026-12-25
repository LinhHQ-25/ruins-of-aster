// Ruins of Aster — puzzle mechanics and data (pure C#): gate, mirrors, source valve and the split water network, the
// two-stage gear train, regulator, night puzzles, dawn ritual and the six optional shrines.
using System;
using System.Collections.Generic;

namespace Aster.Core
{
    public enum Side { N = 0, E = 1, S = 2, W = 3 }

    public static class Puzzle
    {
        // ------------------------------------------------------------------ gate
        public static readonly string[] SymbolNames = { "Lá", "Nước", "Nắng", "Đá", "Ấn cổ" };
        public static readonly string[] DialNames = { "Vòng trái", "Vòng giữa", "Vòng phải" };

        public static bool GateCorrect(ExpeditionState s)
        {
            var o = Solutions.GateOrder(s);
            for (int i = 0; i < 3; i++) if (s.dials[i] != o[i]) return false;
            return true;
        }

        public static int GateMatches(ExpeditionState s)
        {
            var o = Solutions.GateOrder(s);
            int n = 0;
            for (int i = 0; i < 3; i++) if (s.dials[i] == o[i]) n++;
            return n;
        }

        public const float GateLockSeconds = 30f;

        // ------------------------------------------------------------------ mirrors (temple of light)
        public const int MirrorSteps = 8, Mirrors = 3;
        /// <summary>Notches from the initial pose (validated against layout.json by the LightModel test).</summary>
        public static readonly int[] MirrorSolution = { 5, 3, 6 };
        /// <summary>Seconds of steady amber light the sun stele needs before it answers.</summary>
        public const float LightHoldSeconds = 3f;

        public static bool MirrorsCorrect(ExpeditionState s)
        {
            for (int i = 0; i < Mirrors; i++) if (s.mirrors[i] != MirrorSolution[i]) return false;
            return true;
        }

        /// <summary>The beam reaches the stele with the right colour (the runtime then counts the steady seconds).</summary>
        public static bool LightReady(ExpeditionState s)
        {
            return s.shutterOpen && MirrorsCorrect(s) && s.amber;
        }

        // ------------------------------------------------------------------ source valve
        public const int ValveTarget = 4, WheelUnits = 3, BasinUnits = 1, WeirSteps = 4;
        public const float RefillSeconds = 60f;

        /// <summary>Water units leaving the reservoir: the valve notch, unless the reservoir is still refilling after an overflow.</summary>
        public static int SourceUnits(ExpeditionState s)
        {
            if (s.reservoirLow || s.valveNotch <= 0) return 0;
            return Math.Min(s.valveNotch, ValveTarget);
        }

        public static bool Overflows(int notch) { return notch > ValveTarget; }

        // ------------------------------------------------------------------ water network
        public static readonly string[] PieceNames = { "elbow", "straight", "elbow", "elbow", "elbow" };
        public static readonly int[] TurnInitial = { 1, 0, 2, 0, 0 };
        public const int Turntables = 5;

        public static int[] TurntableSolutionDefault() { return new[] { 3, 1, 1, 3, 1 }; }

        public static Side[] Ports(int turntable, int rotation)
        {
            Side a, b;
            if (PieceNames[turntable] == "elbow") { a = Side.N; b = Side.E; }
            else { a = Side.N; b = Side.S; }
            int r = ((rotation % 4) + 4) % 4;
            return new[] { (Side)(((int)a + r) % 4), (Side)(((int)b + r) % 4) };
        }

        struct Channel
        {
            public string id, from, to;
            public float length;
            public Channel(string id, string from, string to, float length) { this.id = id; this.from = from; this.to = to; this.length = length; }
        }

        // From layout.py CHANNELS (lengths in metres, for timing only). SPL = the fixed splitter with weir gates A (west, to
        // the wheel) and B (south, to the settling basin).
        static readonly Channel[] Channels =
        {
            new Channel("F0", "SRC", "T0.N", 3.2f),
            new Channel("F1a", "T0.W", "SPL", 1.3f),
            new Channel("F1b", "SPL.A", "T1.E", 1.4f),
            new Channel("F2", "T1.W", "T2.E", 1.1f),
            new Channel("F3", "T2.S", "WHEEL", 4.3f),
            new Channel("D0", "T0.E", "DRAIN0", 1.9f),
            new Channel("D2", "T2.N", "DRAIN2", 1.7f),
            new Channel("FB0", "SPL.B", "T3.N", 2.0f),
            new Channel("FB1", "T3.W", "T4.E", 2.0f),
            new Channel("FB2", "T4.S", "BASIN", 1.6f),
            new Channel("D3", "T3.E", "DRAIN3", 1.3f),
            new Channel("D4", "T4.N", "DRAIN4", 1.1f),
        };

        public const float TurntableLength = 1.4f, SplitterLength = 0.6f;

        public struct Wet
        {
            public string name;
            public float start, length;   // metres from the source along its branch, and own length
            public Wet(string n, float s, float l) { name = n; start = s; length = l; }
        }

        public sealed class FlowResult
        {
            public readonly List<Wet> Wet = new List<Wet>();
            public readonly List<string> Spills = new List<string>();
            public int Units;                   // leaving the reservoir
            public float WheelUnits, BasinUnits;
            public bool ReachesWheel, ReachesBasin, ReachesSplitter;
            public bool WheelTurns { get { return ReachesWheel && WheelUnits >= Puzzle.WheelUnits - 1e-4f; } }
            public bool BasinFills { get { return ReachesBasin && BasinUnits >= Puzzle.BasinUnits - 1e-4f; } }
            /// <summary>First turntable that blocks or diverts water (-1 if none).</summary>
            public int BlockingTurntable = -1;
            public bool Contains(string n) { foreach (var w in Wet) if (w.name == n) return true; return false; }
            public string Describe()
            {
                var names = new List<string>();
                foreach (var w in Wet) names.Add(w.name);
                return string.Join(" > ", names) + " | wheel " + WheelUnits.ToString("0.##") + (ReachesWheel ? "" : " (dry)") +
                       " | basin " + BasinUnits.ToString("0.##") + (ReachesBasin ? "" : " (dry)") + (Spills.Count > 0 ? " | spill " + string.Join(",", Spills) : "");
            }
        }

        public static FlowResult Network(ExpeditionState s)
        {
            return Flow(s.turns, SourceUnits(s), s.weirs);
        }

        public static FlowResult Flow(int[] turns, int units, int[] weirs)
        {
            var r = new FlowResult { Units = units };
            if (units <= 0) return r;
            float dist = 0f;
            // trunk: source -> T0 -> splitter
            var end = Follow(r, turns, "F0", ref dist, out string stop);
            if (stop != "SPL") return r;
            r.ReachesSplitter = true;
            r.Wet.Add(new Wet("W_Split", dist, SplitterLength));
            dist += SplitterLength;
            int a = weirs != null && weirs.Length > 0 ? weirs[0] : 0, b = weirs != null && weirs.Length > 1 ? weirs[1] : 0;
            if (a + b == 0) { r.Spills.Add("W_SpillSplit"); return r; }
            float wheelShare = units * (float)a / (a + b), basinShare = units * (float)b / (a + b);
            if (a > 0)
            {
                float d = dist;
                Follow(r, turns, "F1b", ref d, out string s1);
                if (s1 == "WHEEL") { r.ReachesWheel = true; r.WheelUnits = wheelShare; }
            }
            if (b > 0)
            {
                float d = dist;
                Follow(r, turns, "FB0", ref d, out string s2);
                if (s2 == "BASIN") { r.ReachesBasin = true; r.BasinUnits = basinShare; }
            }
            return r;
        }

        /// <summary>Walks the network from channel `first`, adding wet elements; returns where the water stopped
        /// (WHEEL, BASIN, SPL, DRAIN…, or SPILL).</summary>
        static Channel Follow(FlowResult r, int[] turns, string first, ref float dist, out string stop)
        {
            Channel ch = Find(first);
            for (int guard = 0; guard < 24; guard++)
            {
                r.Wet.Add(new Wet("W_" + ch.id, dist, ch.length));
                dist += ch.length;
                if (ch.to == "WHEEL" || ch.to == "BASIN" || ch.to == "SPL") { stop = ch.to; return ch; }
                if (ch.to.StartsWith("DRAIN", StringComparison.Ordinal)) { r.Spills.Add("W_Spill" + ch.id); stop = ch.to; return ch; }
                int t = ch.to[1] - '0';
                Side inlet = (Side)Enum.Parse(typeof(Side), ch.to.Substring(3));
                Side[] ports = Ports(t, turns[t]);
                if (ports[0] != inlet && ports[1] != inlet)
                {
                    r.Spills.Add("W_Spill" + ch.id);
                    if (r.BlockingTurntable < 0) r.BlockingTurntable = t;
                    stop = "SPILL";
                    return ch;
                }
                Side exit = ports[0] == inlet ? ports[1] : ports[0];
                r.Wet.Add(new Wet("W_T" + t, dist, TurntableLength));
                dist += TurntableLength;
                string from = "T" + t + "." + exit;
                bool found = false;
                foreach (var c in Channels) if (c.from == from) { ch = c; found = true; break; }
                if (!found)
                {
                    r.Spills.Add("W_SpillT" + t + exit);
                    if (r.BlockingTurntable < 0) r.BlockingTurntable = t;
                    stop = "SPILL";
                    return ch;
                }
                if (ch.id.StartsWith("D", StringComparison.Ordinal) && r.BlockingTurntable < 0) r.BlockingTurntable = t;
            }
            stop = "SPILL";
            return ch;
        }

        static Channel Find(string id)
        {
            foreach (var c in Channels) if (c.id == id) return c;
            throw new ArgumentException(id);
        }

        /// <summary>Clockwise quarter turns still needed for turntable i to reach its nearest working rotation.</summary>
        public static int TurnsNeeded(int i, int current)
        {
            int best = 4;
            for (int r = 0; r < 4; r++)
            {
                if (!TurntableSolves(i, r)) continue;
                int d = ((r - current) % 4 + 4) % 4;
                if (d < best) best = d;
            }
            return best;
        }

        public static bool TurntableSolves(int i, int rotation)
        {
            var t = TurntableSolutionDefault();
            t[i] = rotation;
            var f = Flow(t, ValveTarget, new[] { 3, 1 });
            return f.WheelTurns && f.BasinFills;
        }

        public static bool WaterSolved(FlowResult f) { return f.WheelTurns && f.BasinFills; }

        // ------------------------------------------------------------------ two-stage gear train
        public const int GearCount = 6, SocketCount = 4;
        public static readonly int[] GearTeeth = { 12, 16, 20, 24, 28, 32 };
        public static string GearName(int g) { return "Bánh răng " + GearTeeth[g] + " răng"; }
        /// <summary>Where each socket is on the board. Sockets 1 and 2 are the two layers of ONE compound stud on the banjo
        /// carriage (1 behind, meshing with the wheel-axle gear; 2 in front, meshing with the output gear), so the game treats
        /// them as one place with two layers.</summary>
        public static readonly string[] SocketNames = { "Trục guồng", "Trục kép · lớp sau", "Trục kép · lớp trước", "Trục ra" };
        public static readonly string[] SocketRoles =
        {
            "bánh dẫn tầng 1, quay cùng guồng nước (bên trái bảng)",
            "bánh bị dẫn tầng 1, ăn khớp với bánh trên trục guồng",
            "bánh dẫn tầng 2, gắn liền lớp sau, ăn khớp với bánh trên trục ra",
            "bánh bị dẫn tầng 2, nối trục truyền sang điện thờ (góc trên phải bảng)",
        };
        public const int StudBack = 1, StudFront = 2;
        public static bool OnStud(int socket) { return socket == StudBack || socket == StudFront; }

        public static bool SocketsFull(ExpeditionState s)
        {
            for (int k = 0; k < SocketCount; k++) if (s.sockets[k] < 0) return false;
            return true;
        }

        /// <summary>Output turns per wheel turn as a fraction (num, den), or (0,1) when sockets are empty.</summary>
        public static void Ratio(ExpeditionState s, out int num, out int den)
        {
            if (!SocketsFull(s)) { num = 0; den = 1; return; }
            num = GearTeeth[s.sockets[0]] * GearTeeth[s.sockets[2]];
            den = GearTeeth[s.sockets[1]] * GearTeeth[s.sockets[3]];
            int g = Gcd(num, den);
            num /= g; den /= g;
        }

        public static float RatioValue(ExpeditionState s)
        {
            Ratio(s, out int n, out int d);
            return d == 0 ? 0f : (float)n / d;
        }

        /// <summary>-1 too slow (jams), 0 correct, +1 too fast (overspeed).</summary>
        public static int RatioCompare(ExpeditionState s)
        {
            Ratio(s, out int n, out int d);
            var t = Solutions.GearTarget(s);
            long lhs = (long)n * t[1], rhs = (long)t[0] * d;
            return lhs == rhs ? 0 : lhs < rhs ? -1 : 1;
        }

        static int Gcd(int a, int b) { while (b != 0) { int t = a % b; a = b; b = t; } return Math.Max(1, Math.Abs(a)); }

        /// <summary>Angular speed of the gear in socket k relative to the water wheel (sign = direction).</summary>
        public static float SocketSpeed(ExpeditionState s, int k)
        {
            if (s.sockets[k] < 0) return 0f;
            if (k == 0) return 1f;
            if (s.sockets[0] < 0) return 0f;
            float t0 = GearTeeth[s.sockets[0]];
            if (k == 1 || k == 2) return s.sockets[1] < 0 ? 0f : -t0 / GearTeeth[s.sockets[1]];
            if (s.sockets[1] < 0 || s.sockets[2] < 0) return 0f;
            return t0 / GearTeeth[s.sockets[1]] * GearTeeth[s.sockets[2]] / GearTeeth[s.sockets[3]];
        }

        /// <summary>All assignments (gear index per socket) that give the target ratio — used by hints and tests.</summary>
        public static List<int[]> GearSolutions(ExpeditionState s)
        {
            var list = new List<int[]>();
            var t = Solutions.GearTarget(s);
            for (int a = 0; a < 6; a++) for (int b = 0; b < 6; b++) for (int c = 0; c < 6; c++) for (int d = 0; d < 6; d++)
            {
                if (a == b || a == c || a == d || b == c || b == d || c == d) continue;
                long n = (long)GearTeeth[a] * GearTeeth[c], den = (long)GearTeeth[b] * GearTeeth[d];
                if (n * t[1] == t[0] * den) list.Add(new[] { a, b, c, d });
            }
            return list;
        }

        /// <summary>The correct assignment closest to the sockets as they are now (fewest sockets to change), and the first
        /// socket that differs from it (-1 when the sockets already hold a solution). Used to say exactly which gear to swap.</summary>
        public static int[] NearestSolution(ExpeditionState s, out int socket)
        {
            socket = -1;
            var sols = GearSolutions(s);
            if (sols.Count == 0) return null;
            int[] best = sols[0];
            int bestDiff = int.MaxValue;
            foreach (var sol in sols)
            {
                int diff = 0;
                for (int k = 0; k < SocketCount; k++) if (s.sockets[k] != sol[k]) diff++;
                if (diff < bestDiff) { bestDiff = diff; best = sol; }
            }
            for (int k = 0; k < SocketCount; k++) if (s.sockets[k] != best[k]) { socket = k; break; }
            return best;
        }

        /// <summary>The four gears every solution uses (the other two are spares), smallest first.</summary>
        public static List<int> NeededGears(ExpeditionState s)
        {
            var set = new SortedSet<int>();
            foreach (var sol in GearSolutions(s)) foreach (int g in sol) set.Add(g);
            return new List<int>(set);
        }

        // ------------------------------------------------------------------ sanctuary main valves
        public const int MainValves = 3;

        // ------------------------------------------------------------------ chapter II
        public static readonly int[] DrawerCode = { 0, 4, 0 };      // 32 teeth in base 8: the largest ("father") gear
        public const int LumenStones = 5;
        public const int Eyes = 4;                                  // eye i faces direction word 16 + i (Bắc, Nam, Đông, Tây)
        /// <summary>Altitude notch (0..7) of each of the 8 constellations in the observatory sky.</summary>
        public static readonly int[] ConstellationAltitude = { 3, 5, 2, 6, 4, 1, 5, 3 };
        public const int RingStones = 8;
        /// <summary>The sentence carved under the north lintel of the pool. Nobody can see that face directly: under the moon
        /// its reflection lies on the water in front of the eight rim stones, each glyph upside down.</summary>
        public static readonly int[] RingWords = { 15, 12, 10, 1, 20, 4, 7, 16 };   // Đêm Trăng Gặp Nước · Người giữ Mở Chảy Bắc
        /// <summary>Glyph words carved on the 8 faces of each rim stone (rim stones 0..7 run west → east along the south rim).</summary>
        public static readonly int[][] RingFaces =
        {
            new[] { 4, 9, 13, 16, 15, 6, 18, 2 },      // stone 0: Đêm on face 4
            new[] { 0, 12, 5, 21, 3, 7, 17, 11 },      // stone 1: Trăng (face 1)
            new[] { 19, 4, 2, 8, 14, 10, 15, 6 },      // stone 2: Gặp (face 5)
            new[] { 13, 5, 0, 9, 20, 1, 3, 22 },       // stone 3: Nước (face 5)
            new[] { 11, 6, 1, 18, 12, 2, 20, 23 },     // stone 4: Người giữ (face 6)
            new[] { 3, 15, 21, 7, 10, 19, 4, 8 },      // stone 5: Mở (face 6)
            new[] { 14, 5, 9, 12, 7, 4, 20, 13 },      // stone 6: Chảy (face 4)
            new[] { 2, 18, 11, 6, 0, 22, 15, 16 },     // stone 7: Bắc (face 7)
        };

        /// <summary>Correct face of rim stone i: the glyph whose upside-down reflection lies in front of it.</summary>
        public static int RingTarget(int stone)
        {
            return Array.IndexOf(RingFaces[stone], RingWords[stone]);
        }

        public static bool RingCorrect(ExpeditionState s)
        {
            for (int i = 0; i < RingStones; i++) if (s.ring[i] != RingTarget(i)) return false;
            return true;
        }

        /// <summary>Tablet door: five slots read left to right; six tablets exist (one decoy).</summary>
        public static readonly int[] TabletWords = { 22, 4, 12, 10, 1, 5 };     // index = tablet id; tablet 5 (Đóng) is the decoy
        public static readonly int[] TabletOrder = { 0, 1, 2, 3, 4 };           // tablet ids per slot
        public const int TabletSlots = 5, Tablets = 6;

        public static bool TabletsCorrect(int[] placed)
        {
            if (placed == null || placed.Length != TabletSlots) return false;
            for (int i = 0; i < TabletSlots; i++) if (placed[i] != TabletOrder[i]) return false;
            return true;
        }

        // ------------------------------------------------------------------ chapter II: cistern
        /// <summary>Water level in the cistern (0 low .. 1 surge) at play time t. One cycle lasts `cycle` seconds: a long
        /// low phase, a 10 s rise (the rumble that warns the player), the surge, then the fall.</summary>
        public static float CisternLevel(float t, float cycle)
        {
            if (cycle <= 0f) return 0f;
            float p = (t % cycle + cycle) % cycle / cycle;      // 0..1
            const float lowEnd = 0.45f, riseEnd = 0.58f, highEnd = 0.86f;
            if (p < lowEnd) return 0f;
            if (p < riseEnd) return Smooth((p - lowEnd) / (riseEnd - lowEnd));
            if (p < highEnd) return 1f;
            return 1f - Smooth((p - highEnd) / (1f - highEnd));
        }

        /// <summary>Seconds until the next surge starts rising (for the HUD warning and the audio rumble).</summary>
        public static float SecondsToSurge(float t, float cycle)
        {
            if (cycle <= 0f) return 0f;
            float p = (t % cycle + cycle) % cycle;
            float start = 0.45f * cycle;
            return p < start ? start - p : cycle - p + start;
        }

        static float Smooth(float x) { x = Math.Max(0f, Math.Min(1f, x)); return x * x * (3f - 2f * x); }

        public const float CorridorDeep = 0.55f;   // above this level a corridor cannot be walked

        /// <summary>Is the cistern tide on? Since the two-chapter cut (bản 7) it is not: the survey team wedged both sluice
        /// levers and the corridors stay dry; the model below is kept for a mode that wants it back (cisternCycle &gt; 0).</summary>
        public static bool TideOn(ExpeditionState s) { return s.Diff.cisternCycle > 0f; }

        /// <summary>Corridors: 0 = A (entry hall → chamber 1, floods with every surge), 1 = B (chamber 1 → 2, the old
        /// flood channel: dry only while sluice lever 0 is pulled and lever 1 is not), 2 = C (chamber 2 → survey camp,
        /// floods with the surges unless lever 1 is pulled). Lever 1 sends its water back into B — the two levers share one
        /// counterweight chain, so one corridor is always given up. Once the shortcut door is open, the camp can be reached
        /// from the court without the corridors.</summary>
        public static bool CorridorFlooded(ExpeditionState s, int corridor, float level)
        {
            switch (corridor)
            {
                case 0: return level > CorridorDeep;
                case 1: return !(s.cisternLevers[0] && !s.cisternLevers[1]);
                case 2: return !s.cisternLevers[1] && level > CorridorDeep * 0.6f;
                default: return false;
            }
        }

        // ------------------------------------------------------------------ chapter III
        public const int Fragments = 5, RitualStages = 4, DawnMirrors = 3, DawnSteps = 8;
        public const int TrueEndingWords = 22;

        /// <summary>Sun-drum stage (0..3) at play time t: the restored machine turns a louvred drum in the sanctuary's east
        /// clerestory; each of its four openings lets the dawn light in at its own angle for `stageSeconds`, then the next
        /// opening comes round. The drum keeps turning, so a missed stage simply comes back.
        /// bản 8: with ritualStageSeconds 0 (Khám phá, Khảo cổ) the drum waits for the explorer — it stays on an opening
        /// until that petal of the star is lit, then turns to the next one; no clock.</summary>
        /// <summary>bản 8: the waterfall is the reservoir's only supply. It runs until the gate above it is shut (chapter II)
        /// and again once the site is restored (or the explorer opens the gate again in the epilogue). While it does not
        /// run, the reservoir falls to its sluice sill and everything downstream of it runs dry.</summary>
        public static bool FallFlowing(ExpeditionState s) { return !s.fallStopped || s.fallReopened; }

        public static bool RitualTimed(ExpeditionState s) { return Difficulty.Of(s).ritualStageSeconds > 0f; }

        static int FirstUnlit(ExpeditionState s)
        {
            for (int i = 0; i < RitualStages; i++) if (!s.ritualLit[i]) return i;
            return RitualStages - 1;
        }

        public static int RitualStage(ExpeditionState s, float t)
        {
            if (!RitualTimed(s)) return FirstUnlit(s);
            float sec = Difficulty.Of(s).ritualStageSeconds;
            float since = Math.Max(0f, t - Math.Max(0f, s.ritualClock0));
            return (int)(since / sec) % RitualStages;
        }

        /// <summary>Seconds left in the current drum stage (infinity when the drum waits for the explorer).</summary>
        public static float RitualStageLeft(ExpeditionState s, float t)
        {
            if (!RitualTimed(s)) return float.PositiveInfinity;
            float sec = Difficulty.Of(s).ritualStageSeconds;
            float since = Math.Max(0f, t - Math.Max(0f, s.ritualClock0));
            return sec - since % sec;
        }

        /// <summary>Index of the drum stage counted from the start (never wraps) — used to tell "this pass of stage 3"
        /// from the previous one.</summary>
        public static int RitualPass(ExpeditionState s, float t)
        {
            if (!RitualTimed(s)) return FirstUnlit(s);         // the drum only ever moves on, one opening per lit petal
            float sec = Difficulty.Of(s).ritualStageSeconds;
            return (int)(Math.Max(0f, t - Math.Max(0f, s.ritualClock0)) / sec);
        }

        public static bool RitualStageCorrect(ExpeditionState s, int stage)
        {
            var n = Solutions.RitualNotches(s, stage);
            for (int m = 0; m < DawnMirrors; m++) if (s.dawnMirrors[m] != n[m]) return false;
            return true;
        }

        /// <summary>How many of the three dawn mirrors throw their beam onto the star basin in this stage.</summary>
        public static int RitualMirrorsOnTarget(ExpeditionState s, int stage)
        {
            var n = Solutions.RitualNotches(s, stage);
            int c = 0;
            for (int m = 0; m < DawnMirrors; m++) if (s.dawnMirrors[m] == n[m]) c++;
            return c;
        }

        /// <summary>The star-basin sluice stays open (water standing in the basin) until the drum moves on.</summary>
        public static bool SluiceOpen(ExpeditionState s, float t)
        {
            if (!RitualTimed(s)) return s.sluiceOpenedAt >= 0f;   // only ever opened at the last opening (see Rules)
            return s.sluiceOpenedAt >= 0f && RitualPass(s, s.sluiceOpenedAt) == RitualPass(s, t);
        }

        public static int RitualLitCount(ExpeditionState s)
        {
            int n = 0;
            foreach (bool b in s.ritualLit) if (b) n++;
            return n;
        }

        // ------------------------------------------------------------------ optional shrines
        /// <summary>Six keepers' shrines, plus two that only open in New Game+ ("Lời hẹn thứ hai").</summary>
        public const int Shrines = 8, BaseShrines = 6;
        public static readonly string[] ShrineNames = { "Mê cung gương", "Khóa nước ba bậc", "Đồng hồ bánh răng", "Phòng bóng", "Chuông đá", "Đường đá nhớ sáng",
            "Đồng hồ nước", "Chuông sao" };
        public static readonly string[] ShrineWhere = { "Đền ánh sáng, hốc tường nam (ban đêm)", "Thềm thủy công, góc đông nam", "Xưởng cơ khí, gian trong",
            "Vườn tây (ban đêm)", "Rừng cổ thụ, khoảng trống ven suối", "Hầm bể chứa, buồng tây", "Trại cuối của đoàn khảo sát", "Đài thiên văn" };
        /// <summary>Kind of mechanism: 0 mirrors (4 poses), 1 lock boards (3 heights), 2 clock hands (8), 3 statues (4),
        /// 4 bells (8, sequence), 5 lumen run (timed).</summary>
        public static readonly int[] ShrineKind = { 0, 1, 2, 3, 4, 5, 2, 4 };
        public static readonly int[] ShrineParts = { 3, 3, 2, 3, 8, 8, 2, 8 };
        public static readonly int[] ShrineOffset = { 0, 3, 6, 8, 11, 19, 27, 29 };
        public const int ShrinePosCount = 37;
        public static int ShrineSteps(int shrine)
        {
            switch (ShrineKind[shrine]) { case 0: return 4; case 1: return 3; case 2: return 8; case 3: return 4; default: return 8; }
        }

        public static bool ShrineOpen(ExpeditionState s, int shrine)
        {
            if (shrine >= BaseShrines && !s.newGamePlus) return false;
            switch (shrine)
            {
                case 0: return s.Night && s.focusLens;          // the beam of the focus lens replaces the sun
                case 1: return s.lightSolved;                    // terrace
                case 2: return s.basinFilled;                    // workshop
                case 3: return s.Night && s.gateOpen;            // shadows need darkness
                case 4: return s.lumenDone;                      // forest
                case 5: return s.poolDrained && s.focusLens;     // cistern
                case 6: return s.surveyCamp;
                case 7: return s.eyesDone;
                default: return false;
            }
        }

        public static bool ShrineCorrect(ExpeditionState s, int shrine)
        {
            var a = Solutions.ShrineAnswer(s, shrine);
            int kind = ShrineKind[shrine];
            if (kind == 4 || kind == 5) return false;           // sequences and timed runs are judged as they happen
            for (int k = 0; k < a.Length; k++) if (s.shrinePos[ShrineOffset[shrine] + k] != a[k]) return false;
            return true;
        }

        /// <summary>The eight-note Aster motif (bell pitches 0..7). Played on the forest bells it reveals a secret.</summary>
        public static readonly int[] AsterMotif = { 0, 2, 4, 7, 5, 4, 2, 0 };

        public const int Artifacts = 12, Secrets = 8, MaiMarks = 4;
        /// <summary>Mai's UV paint marks: 0 camp edge (to the forest), 1 the waterfall lever, 2 forest junction, 3 cistern.</summary>
        public const int FallMark = 1;
        public static readonly string[] ArtifactNames =
        {
            "Mặt nạ ngôi sao", "Bình gốm vẽ sóng", "Thẻ tre khắc số", "Thước đo bóng nắng", "Chuông đá nhỏ", "Đèn dầu sứ",
            "Mảnh gương đồng", "Con dấu ngọc", "Hộp hương gỗ", "Vòng tay hạt đá", "Tượng người giữ bằng đồng", "Hạt giống cổ trong lọ",
        };
        public static readonly string[] SecretNames =
        {
            "Chữ Ngày sau tấm cờ", "Chữ Đêm dưới gốc cổ thụ", "Hai mảnh ghép một", "Mặt nạ trong bóng tối",
            "Chụp ảnh cùng người giữ đền", "Giai điệu Aster", "Bản đồ sao thứ hai", "Phác họa cuối của Mai",
        };
        public static readonly string[] SecretHow =
        {
            "Soi đèn tím sau tấm cờ treo trong đền ánh sáng.",
            "Soi đèn tím vào rễ cây miếu trong rừng cổ thụ.",
            "Tìm đủ hai nửa con dấu ngọc rồi ghép trong tủ trưng bày.",
            "Đặt mặt nạ ngôi sao trong tủ trưng bày ở phòng tối.",
            "Đứng chụp ảnh cạnh tượng người giữ đền trong tủ trưng bày.",
            "Gõ trọn giai điệu Aster trên chùm chuông đá.",
            "Tìm đủ tám chòm sao trên vòm trời Aster.",
            "Đọc đủ sáu phác họa của Mai.",
        };
    }
}