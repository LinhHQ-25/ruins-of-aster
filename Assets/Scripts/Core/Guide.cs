// Ruins of Aster — where the player is in the story: stages, objectives (by difficulty), three-tier hints, checkpoints and
// the journal map grid (pure C#).
using System;
using System.Collections.Generic;
using System.Text;

namespace Aster.Core
{
    public enum Stage
    {
        Camp, RubBoard, Disc, Clue, Gate, Light, Handle, Valve, Network, Gears, Machine, Diorama, MainValves,
        Torch, Drawer, Lumen, Forest, UvLens, UvLines, FallGate, Eyes, Observatory, Ring, Cistern, Tablets, Rest,
        Dig, Stele, Ritual, Sluice, Epilogue
    }

    public struct HintResult
    {
        public string text;
        public int tier;            // 0 observe · 1 principle (or one glyph) · 2 solution (or full translation)
        public float nextIn;        // seconds until the next tier unlocks (0 = now, -1 = no further tier in this mode)
        public bool isNew;          // this tier was shown for the first time
    }

    public static class Guide
    {
        // ------------------------------------------------------------------ stage
        public static Stage CurrentStage(ExpeditionState s)
        {
            switch (s.chapter)
            {
                case 1:
                    if (!s.journal || !s.rubKit || !s.flashlight) return Stage.Camp;
                    if (!s.rubbed[Lexicon.IndexOf("rub_board")]) return Stage.RubBoard;
                    if (!s.gateOpen) return !s.disc ? Stage.Disc : !s.clue ? Stage.Clue : Stage.Gate;
                    if (!s.lightSolved) return Stage.Light;
                    if (!s.waterReachedWheel)
                    {
                        if (!s.handle) return Stage.Handle;
                        if (!s.handleInstalled || s.valveNotch != Puzzle.ValveTarget || s.reservoirLow) return Stage.Valve;
                        return Stage.Network;
                    }
                    if (!s.machineRunning) return Puzzle.SocketsFull(s) ? Stage.Machine : Stage.Gears;
                    if (!s.dioramaRead) return Stage.Diorama;
                    return Stage.MainValves;
                case 2:
                    if (!s.flashlight) return Stage.Torch;
                    if (!s.focusLens) return Stage.Drawer;
                    if (!s.lumenDone) return Stage.Lumen;
                    if (!s.forestDone) return Stage.Forest;
                    if (!s.uvLens) return Stage.UvLens;
                    if (!s.fallStopped) return (s.maiMarks & (1 << Puzzle.FallMark)) == 0 ? Stage.UvLines : Stage.FallGate;
                    if (!s.eyesDone) return Stage.Eyes;
                    if (!s.moonOnPool) return Stage.Observatory;
                    if (!s.poolDrained) return Stage.Ring;
                    if (!s.surveyCamp) return Stage.Cistern;
                    if (!s.tabletDoorOpen) return Stage.Tablets;
                    return Stage.Rest;
                case 3:
                    if (!s.steleRestored) return Stage.Dig;
                    if (!(s.steleFaces[0] && s.steleFaces[1] && s.steleFaces[2])) return Stage.Stele;
                    return Stage.Ritual;
                default:
                    return s.ending == 1 && s.steleBackRead && !s.forestSluice ? Stage.Sluice : Stage.Epilogue;
            }
        }

        public static string PuzzleId(Stage st)
        {
            switch (st)
            {
                case Stage.Camp: case Stage.RubBoard: return "I-1";
                case Stage.Disc: case Stage.Clue: return "I-2";
                case Stage.Gate: return "I-3";
                case Stage.Light: return "I-4";
                case Stage.Handle: case Stage.Valve: return "I-5";
                case Stage.Network: return "I-6";
                case Stage.Gears: case Stage.Machine: return "I-7";
                case Stage.Diorama: return "I-8";
                case Stage.MainValves: return "I-9";
                case Stage.Torch: case Stage.Drawer: return "II-1";
                case Stage.Lumen: return "II-2";
                case Stage.Forest: case Stage.UvLens: return "II-3";
                case Stage.UvLines: case Stage.FallGate: return "II-4";
                // bản 7: two chapters. The old II-6..II-9 (observatory, ring stones, cistern tide, tablets) are no longer
                // puzzles — they open on their own after the eyes and are walked; the dawn of the old chapter III closes chapter II
                case Stage.Eyes: case Stage.Observatory: case Stage.Ring: return "II-5";
                case Stage.Cistern: case Stage.Tablets: case Stage.Rest: return "II-5";
                case Stage.Dig: case Stage.Stele: return "II-6";
                case Stage.Ritual: return "II-7";
                case Stage.Sluice: return "II-7";
                default: return "";
            }
        }

        public static string ZoneTitle(Stage st)
        {
            switch (st)
            {
                case Stage.Camp: case Stage.RubBoard: return "Trại khảo sát";
                case Stage.Disc: return "Cổng nam";
                case Stage.Clue: return "Đĩa đá cổ";
                case Stage.Gate: return "Cổng ba vòng đá";
                case Stage.Light: return "Đền ánh sáng";
                case Stage.Handle: case Stage.Valve: case Stage.Network: return "Khu thủy công";
                case Stage.Gears: case Stage.Machine: return "Xưởng cơ khí";
                case Stage.Diorama: case Stage.MainValves: return "Điện thờ";
                case Stage.Torch: return "Trại khảo sát";
                case Stage.Drawer: return "Xưởng cơ khí";
                case Stage.Lumen: return "Vườn tây";
                case Stage.Forest: case Stage.UvLens: return "Rừng cổ thụ";
                case Stage.UvLines: return "Chữ ẩn";
                case Stage.FallGate: case Stage.Eyes: return "Lối sau thác";
                case Stage.Observatory: return "Đài thiên văn";
                case Stage.Ring: return "Hồ thiêng";
                case Stage.Cistern: return "Hầm bể chứa";
                case Stage.Tablets: return "Cửa sáu phiến";
                case Stage.Rest: return "Phòng bia";
                case Stage.Dig: return "Hố khai quật";
                case Stage.Stele: return "Bia Lời Hẹn";
                case Stage.Ritual: return "Nghi thức bình minh";
                case Stage.Sluice: return "Lựa chọn cuối";
                default: return "Khu di tích hồi sinh";
            }
        }

        /// <summary>Two chapters (bản 7). The state still counts the dawn as chapter 3 (saves, music, light), but it is the
        /// second half of chapter II for the player.</summary>
        public static readonly string[] ChapterNames = { "", "Chương I · Ánh sáng", "Chương II · Bóng tối", "Chương II · Rạng đông", "Phần kết" };

        /// <summary>The chapter number the player sees (1 or 2; 3 for the epilogue).</summary>
        public static int ShownChapter(int chapter) { return chapter <= 1 ? 1 : chapter <= 3 ? 2 : 3; }

        // ------------------------------------------------------------------ objectives
        /// <summary>Objective at the given detail: 0 full sentence, 1 zone + short task, 2 none (Học giả: journal only).</summary>
        public static string Objective(ExpeditionState s, int detail)
        {
            if (detail >= 2) return null;
            var st = CurrentStage(s);
            string full, brief;
            Texts(s, st, out full, out brief);
            return detail == 0 ? full : ZoneTitle(st) + " · " + brief;
        }

        /// <summary>The journal's Nhiệm vụ tab: full objective, except in Học giả where it stays brief.</summary>
        public static string JournalObjective(ExpeditionState s)
        {
            return Objective(s, Math.Min(1, s.Diff.objectiveDetail));
        }

        static void Texts(ExpeditionState s, Stage st, out string full, out string brief)
        {
            switch (st)
            {
                case Stage.Camp:
                    {
                        var miss = new List<string>();
                        if (!s.journal) miss.Add("nhật ký");
                        if (!s.flashlight) miss.Add("đèn pin");
                        if (!s.rubKit) miss.Add("giấy dập");
                        full = "Khảo sát khu trại: lấy " + string.Join(", ", miss.ToArray()) + " dưới mái bạt và cạnh lều.";
                        brief = "lấy " + string.Join(", ", miss.ToArray());
                        return;
                    }
                case Stage.RubBoard:
                    full = "Dập bảng chữ của Lê Hạnh cạnh lều, rồi mở Từ điển trong nhật ký để gán nghĩa cho bốn ký tự đầu.";
                    brief = "dập bảng chữ của Lê Hạnh";
                    return;
                case Stage.Disc:
                    full = "Đi lên cổng đá phía bắc trại và tìm hiện vật cổ quanh bậc thềm.";
                    brief = "tìm hiện vật quanh cổng";
                    return;
                case Stage.Clue:
                    full = "Mặt sau đĩa đá chỉ hiện ra dưới ánh sáng nghiêng: mở Túi đồ › Đĩa đá › Soi ánh sáng nghiêng (AR).";
                    brief = "soi mặt sau đĩa đá";
                    return;
                case Stage.Gate:
                    full = s.gateLockUntil > s.seconds
                        ? "Cơ cấu cổng đang kẹt. Chờ " + Math.Ceiling(s.gateLockUntil - s.seconds) + " giây rồi thử lại theo bản dịch mặt sau đĩa."
                        : "Dịch câu khắc mặt sau đĩa, xếp ba vòng đá theo đúng thứ tự rồi kéo cần.";
                    brief = "xếp ba vòng theo câu khắc";
                    return;
                case Stage.Light:
                    if (!s.shutterOpen) { full = "Vào đền ánh sáng phía tây sân và mở khe mái lấy nắng."; brief = "mở khe mái"; return; }
                    full = "Dẫn tia nắng qua ba gương tới bia mặt trời. Bia chỉ nhận tia màu hổ phách, giữ liền ba giây.";
                    brief = "ba gương, kính hổ phách";
                    return;
                case Stage.Handle:
                    full = "Qua cổng phụ phía đông lên khu thủy công. Van bể nguồn thiếu tay van — tìm quanh mái che bảo trì.";
                    brief = "tìm tay van";
                    return;
                case Stage.Valve:
                    if (!s.handleInstalled) { full = "Lắp tay van vào trục vuông trên bệ van cạnh bể nguồn."; brief = "lắp tay van"; return; }
                    if (s.reservoirLow) { full = "Bể nguồn đã tràn cạn. Hạ van về đúng vạch trên bia rồi chờ bể đầy lại."; brief = "chờ bể đầy lại"; return; }
                    full = "Đọc bia cạnh van rồi mở van đúng số vạch. Mở quá tay thì nước tràn và bể cạn.";
                    brief = "mở van đúng vạch";
                    return;
                case Stage.Network:
                    {
                        var f = Puzzle.Network(s);
                        full = "Xoay năm đoạn kênh và chỉnh hai tấm phai ở ngã ba để guồng nhận đủ nước và bể lắng cùng đầy (guồng " +
                               Units(f.WheelUnits) + "/" + Puzzle.WheelUnits + " · bể lắng " + Units(f.BasinUnits) + "/" + Puzzle.BasinUnits + ").";
                        brief = "guồng " + Units(f.WheelUnits) + "/3 · bể lắng " + Units(f.BasinUnits) + "/1";
                        return;
                    }
                case Stage.Gears:
                    {
                        int have = 0, placed = 0;
                        for (int g = 0; g < Puzzle.GearCount; g++) if (s.gearsHave[g]) have++;
                        for (int k = 0; k < Puzzle.SocketCount; k++) if (s.sockets[k] >= 0) placed++;
                        // the target is stated in plain numbers (reading the dial's Aster numerals is optional): the workshop
                        // puzzle is the gear arithmetic, not a second decoding step
                        var tg = Solutions.GearTarget(s);
                        full = "Cửa xưởng đã mở. Đồng hồ đích: trục ra phải quay " + tg[0] + " vòng khi guồng quay " + tg[1] + " vòng. Tìm bánh răng (đã có " + have +
                               "/6) và lắp bốn ổ (" + placed + "/4). Tỉ số = (răng trục guồng ÷ răng lớp sau) × (răng lớp trước ÷ răng trục ra)" +
                               (placed == 4 ? " — hiện là " + Puzzle.RatioValue(s).ToString("0.##") + ", cần " + ((float)tg[0] / tg[1]).ToString("0.##") + "." :
                                ". Mẹo: bánh to ở trục guồng và lớp trước làm trục ra quay nhanh; bánh nhỏ ở lớp sau và trục ra cũng vậy.");
                        brief = "bánh răng " + have + "/6 · ổ " + placed + "/4 · cần tỉ số " + tg[0] + ":" + tg[1];
                        return;
                    }
                case Stage.Machine:
                    {
                        var tg = Solutions.GearTarget(s);
                        string now = "tỉ số hiện là " + Puzzle.RatioValue(s).ToString("0.##") + ", cần " + ((float)tg[0] / tg[1]).ToString("0.##");
                        // from the second failed pull on, say exactly which gear to swap (the workshop was the hardest
                        // stretch of chapter I for testers)
                        int after = s.Diff.gearFixAfter;
                        string fix = after > 0 && s.machineFails >= after ? FixText(s) : "";
                        full = s.machineFails > 0 ? "Máy chưa chạy đúng tốc độ: " + now + ". " + (Puzzle.RatioCompare(s) > 0 ? "Quá nhanh — dùng bánh nhỏ hơn ở trục guồng/lớp trước hoặc lớn hơn ở lớp sau/trục ra." :
                                                    "Quá chậm — dùng bánh lớn hơn ở trục guồng/lớp trước hoặc nhỏ hơn ở lớp sau/trục ra.") + (fix.Length > 0 ? " " + fix : "") + " Đổi bánh rồi kéo cần." :
                            "Bốn ổ đã có bánh (" + now + "). Kéo cần khởi động trên tường, bên trái bảng truyền.";
                        brief = s.machineFails > 0 ? (fix.Length > 0 ? fix : now) : "kéo cần khởi động";
                        return;
                    }
                case Stage.Diorama:
                    full = "Cửa điện thờ đã mở. Tìm thứ tự mở ba cửa phai của bể điều tiết ngầm trên sa bàn (AR).";
                    brief = "xem sa bàn";
                    return;
                case Stage.MainValves:
                    full = "Xoay ba bánh van đồng trong điện thờ theo thứ tự đã ghi (" + s.finalStep + "/3).";
                    brief = "ba van chính " + s.finalStep + "/3";
                    return;
                case Stage.Torch:
                    full = "Đêm đã xuống. Quay về trại lấy đèn pin.";
                    brief = "lấy đèn pin";
                    return;
                case Stage.Drawer:
                    if (s.drawerOpen)
                    {
                        full = "Ngăn kéo dưới bàn thợ đã mở. Thấu kính hội tụ của Đinh Vũ nằm bên trong: nhìn vào nó và nhấn E để lấy.";
                        brief = "lấy thấu kính trong ngăn kéo";
                        return;
                    }
                    full = "Theo nhật ký của Lê Hạnh, Đinh Vũ cất thấu kính hội tụ trong ngăn kéo khóa số dưới bàn thợ ở xưởng cơ khí. Mã là \"số răng của bánh cha\" — bánh lớn nhất — viết bằng số Aster (đếm theo 8).";
                    brief = "mở ngăn kéo khóa số";
                    return;
                case Stage.Lumen:
                    {
                        int lit = LumenLit(s);
                        full = "Gắn thấu kính hội tụ (phím Q) và thắp đủ năm viên đá nhớ sáng ở vườn tây trước khi viên đầu tắt (" + lit + "/5 đang sáng).";
                        brief = "đá nhớ sáng " + lit + "/5";
                        return;
                    }
                case Stage.Forest:
                    full = "Qua cửa ngách vào rừng cổ thụ. Đọc lời chỉ đường ở mặt trong cửa ngách và rẽ đúng ở ba ngã ba (" + s.forestStep + "/3).";
                    brief = "ngã ba " + s.forestStep + "/3";
                    return;
                case Stage.UvLens:
                    full = "Leo cầu thang xoắn lên miếu trên cây. Mai đã để lại ba lô ở đó.";
                    brief = "lên miếu trên cây";
                    return;
                case Stage.UvLines:
                    {
                        int n = Lexicon.UvMainRead(s);
                        full = "Gắn thấu kính tím và soi khắp khu cũ: dòng mực ẩn (" + n + "/6) và dấu sơn của Mai. Một dấu sơn ở bể nguồn chỉ tới cửa xả trên vách.";
                        brief = "mực ẩn " + n + "/6, dấu sơn của Mai";
                        return;
                    }
                case Stage.FallGate:
                    full = "Lật phiến đá Mai đã khoanh ở bờ bể nguồn và kéo cần xích để đóng tạm cửa xả trên vách — thác sẽ ngưng.";
                    brief = "đóng cửa xả trên vách";
                    return;
                case Stage.Eyes:
                    full = "Sau màn thác có cánh cửa đồng bốn mắt. Dịch câu khắc trên cửa rồi chiếu chùm hội tụ vào các mắt theo đúng thứ tự phương hướng (" + s.eyesProgress + "/4). Cửa mở sẽ nhả chiếc gương trăng Lê Hạnh đã chỉnh sẵn trên đài.";
                    brief = "bốn mắt đồng " + s.eyesProgress + "/4";
                    return;
                case Stage.Observatory:
                    if (!s.starRule) { full = "Lên đài thiên văn. Đọc bia cạnh quả cầu đồng và tìm thước sao của người giữ đền."; brief = "bia và thước sao"; return; }
                    if (!s.skyRead) { full = "Tìm chòm sao bia nhắc tới trên vòm trời Aster (AR) để đọc hai tọa độ."; brief = "đọc tọa độ chòm sao"; return; }
                    full = "Chỉnh hai vòng của quả cầu thiên văn theo hai tọa độ vừa đọc để gương trăng quay xuống hồ.";
                    brief = "chỉnh quả cầu thiên văn";
                    return;
                case Stage.Ring:
                    full = "Ánh trăng đã chiếu xuống hồ. Đọc dòng chữ phản chiếu trên mặt nước rồi xoay tám viên đá ở bờ nam cho khớp — bóng nước lật ngược từng chữ.";
                    brief = "tám viên đá quanh hồ";
                    return;
                case Stage.Cistern:
                    full = "Hồ thiêng đã cạn, nắp hầm dưới đáy hồ mở ra bậc thang. Xuống hầm bể chứa và đi theo dấu sơn của Mai tới trại cuối của đoàn khảo sát.";
                    brief = "xuống hầm, tới trại cuối";
                    return;
                case Stage.Tablets:
                    full = "Trại cuối của đoàn khảo sát. Thùng gỗ cạnh máy ghi âm đựng sáu phiến đá Lê Hạnh đã tháo khỏi cánh cửa bên cạnh và đánh số. Lắp chúng lại để mở cửa.";
                    brief = "lắp lại sáu phiến đá";
                    return;
                case Stage.Rest:
                    full = "Phòng bia đã mở. Đọc thư của Lê Hạnh, xem chân bia vỡ, rồi nghỉ trên tấm chăn của đoàn để chờ rạng đông.";
                    brief = "nghỉ chờ rạng đông";
                    return;
                case Stage.Dig:
                    {
                        int n = ExpeditionState.Count(s.fragments);
                        if (n >= Puzzle.Fragments)
                        {
                            full = "Đủ năm mảnh bia. Mang về chân bia trong phòng bia (hoặc mở lại hố đào) và ghép chúng vào (AR): mỗi mảnh có một vết in cùng hình, xoay cho nét chữ trùng vết in.";
                            brief = "ghép năm mảnh vào bia";
                            return;
                        }
                        full = "Theo sơ đồ của Lê Hạnh, đào ở buồng sập phía đông để tìm năm mảnh bia (" + n + "/5) rồi ghép lại (AR).";
                        brief = "mảnh bia " + n + "/5";
                        return;
                    }
                case Stage.Stele:
                    full = "Đi quanh Bia Lời Hẹn để dập mặt trước và hai mặt bên. Mặt sau chỉ đọc trọn khi từ điển đúng từ 22/24 chữ.";
                    brief = "đọc bốn mặt bia";
                    return;
                case Stage.Ritual:
                    {
                        int lit = Puzzle.RitualLitCount(s);
                        full = "Lên điện thờ qua lối dưới bệ thờ. Ở mỗi nấc trống mặt trời, chỉnh ba gương bình minh theo bảng trên hai mặt bên bia; ở nấc cuối, mở cửa phai cho nước dâng vào bể ngôi sao (" + lit + "/4 cánh sáng).";
                        brief = "bể ngôi sao " + lit + "/4";
                        return;
                    }
                case Stage.Sluice:
                    full = "Mặt sau bia nhờ người đến sau trả nước về rừng. Mở cửa xả cuối ở vườn tây để nước chảy ra rừng cổ thụ.";
                    brief = "mở cửa xả về rừng";
                    return;
                default:
                    full = "Khu di tích đã hồi sinh. Tự do khám phá: ghi chép " + s.StoriesFound + "/18 · hiện vật " + s.ArtifactsFound + "/12 · bí mật " + s.SecretsFound + "/8 · điện thử thách " + Math.Min(s.ShrinesDone, Puzzle.BaseShrines) + "/6.";
                    brief = "ghi chép " + s.StoriesFound + "/18 · bí mật " + s.SecretsFound + "/8";
                    return;
            }
        }

        static string Units(float u) { return u.ToString("0.#"); }

        public static int LumenLit(ExpeditionState s)
        {
            int n = 0;
            float win = s.Diff.lumenSeconds;
            for (int i = 0; i < Puzzle.LumenStones; i++) if (s.seconds - s.lumenAt[i] < win) n++;
            return n;
        }

        /// <summary>"Đặt bánh N răng vào ổ X" for the closest correct arrangement ("" when already right).</summary>
        static string FixText(ExpeditionState s)
        {
            var sol = Puzzle.NearestSolution(s, out int k);
            if (sol == null || k < 0) return "";
            return "Thử đặt bánh " + Puzzle.GearTeeth[sol[k]] + " răng vào ổ " + Puzzle.SocketNames[k].ToLowerInvariant() +
                   (s.gearsHave[sol[k]] ? "." : " (bánh này chưa nhặt).");
        }

        // ------------------------------------------------------------------ hints
        /// <summary>Hint request: the first request on a stage shows tier 0; later requests move one tier up once the mode's
        /// wait has passed, up to the mode's highest tier. Counts every tier the first time it is shown.</summary>
        public static HintResult RequestHint(ExpeditionState s)
        {
            var st = CurrentStage(s);
            var d = s.Diff;
            int maxTier = Math.Max(0, d.hintTiers - 1);
            var r = new HintResult();
            if (s.hintStage != (int)st) { s.hintStage = (int)st; s.hintTier = -1; s.hintReadyAt = 0f; }
            int tier = s.hintTier;
            if (tier < 0) tier = 0;
            else if (tier < maxTier && s.seconds >= s.hintReadyAt) tier++;
            if (tier > s.hintTier)
            {
                s.hintTier = tier;
                s.hints++;
                s.hintsByTier[tier]++;
                s.hintReadyAt = s.seconds + d.hintCooldown;
                r.isNew = true;
            }
            r.tier = tier;
            r.text = Hint(s, tier);
            r.nextIn = tier >= maxTier ? -1f : Math.Max(0f, s.hintReadyAt - s.seconds);
            return r;
        }

        /// <summary>Hint text for the current stage. Decoding stages give the meaning of ONE glyph at tier 1 and the whole
        /// translation at tier 2.</summary>
        public static string Hint(ExpeditionState s, int tier)
        {
            tier = Math.Max(0, Math.Min(2, tier));
            switch (CurrentStage(s))
            {
                case Stage.Camp:
                    return Pick(tier, "Đến gần mái bạt bên trái lối vào trại và chiếc lều cạnh đó. Nhật ký › Bản đồ › Mô hình khu di tích (AR) cho thấy cả khu và nơi cần đến.",
                        "Nhìn vào vật trên bàn hay trên thùng rồi nhấn E (hoặc nút bàn tay) để nhặt.",
                        "Nhật ký và đèn pin nằm trên bàn gỗ dưới mái bạt · giấy dập và than nằm trên thùng gỗ nhỏ cạnh giá bảng chữ.");
                case Stage.RubBoard:
                    return Pick(tier, "Bảng gỗ cạnh lều có bốn ký tự kèm hình vẽ.",
                        "Đứng trước bảng và nhấn E để dập. Bốn chữ trên bảng tự ghi vào Nhật ký › Từ điển (mỗi chữ đứng cạnh hình của nó). Ở chế độ Học giả bạn tự gán nghĩa.",
                        "Ký tự cạnh hình mặt trời là Nắng, cạnh sóng nước là Nước, cạnh chiếc lá là Lá, cạnh hình núi là Đá.");
                case Stage.Disc:
                    return Pick(tier, "Đi theo lối đá lên phía cổng.", "Hiện vật đặt trên một bệ đá thấp cạnh bậc lên cổng.", "Đĩa đá nằm trên bệ đá ngay bên trái bậc lên cổng.");
                case Stage.Clue:
                    return Pick(tier, "Mặt trước đĩa chỉ có hoa văn; nét khắc mặt sau quá mòn để thấy dưới ánh sáng thường.",
                        "Ánh sáng phải lướt gần như song song với mặt đĩa thì nét khắc mới đổ bóng.",
                        "Túi đồ › Đĩa đá › Soi ánh sáng nghiêng. Ánh sáng phải lướt thật thấp, gần song song mặt đĩa: hạ camera (hoặc đèn bão) sát mặt bàn rồi đi vòng quanh đĩa.");
                case Stage.Gate:
                    return GlyphHint(s, "disc_back", tier,
                        "So các ký hiệu mặt sau đĩa với năm ký hiệu trên mỗi vòng đá.",
                        () => { var o = Solutions.GateOrder(s); return "Trái: " + Puzzle.SymbolNames[o[0]] + " · Giữa: " + Puzzle.SymbolNames[o[1]] + " · Phải: " + Puzzle.SymbolNames[o[2]] + ". Rồi kéo cần."; });
                case Stage.Light:
                    if (!s.shutterOpen)
                        return Pick(tier, "Đền ánh sáng là gian có hàng cột ở phía tây sân.", "Khe mái đang đóng; cần gạt nằm trên cột đá gần lối vào.", "Kéo cần trên cột đá ngay bên trong đền để mở khe mái.");
                    {
                        if (tier == 2)
                        {
                            var sb = new StringBuilder();
                            for (int i = 0; i < Puzzle.Mirrors; i++)
                                sb.Append(i > 0 ? " · " : "").Append(MirrorName(i)).Append(": thêm ").Append(((Puzzle.MirrorSolution[i] - s.mirrors[i]) % 8 + 8) % 8).Append(" nấc");
                            return sb + ". Gạt tấm kính hổ phách vào trước khe mái, rồi đứng chờ ba giây.";
                        }
                        return Pick(tier, "Theo dõi vệt nắng: gương dưới khe mái → gương góc tây nam → gương ngoài vườn → bia mặt trời.",
                            "Bia trên bệ gương ghi số nấc của hai gương trong nhà. Gương ngoài vườn phải hắt tia ngược vào qua ô cửa. Bia chỉ đáp lại tia hổ phách giữ liền ba giây.", "");
                    }
                case Stage.Handle:
                    return Pick(tier, "Người bảo trì thường để dụng cụ gần bể nguồn.", "Tìm dưới mái che có kệ dụng cụ ở góc đông của khu thủy công.", "Tay van nằm trên tầng giữa của kệ dưới mái che, phía đông bể nguồn.");
                case Stage.Valve:
                    if (!s.handleInstalled) return Pick(tier, "Bệ van cạnh bể nguồn có một trục vuông trống.", "Đứng trước trục vuông và tương tác để lắp tay van.", "Tương tác với trục vuông trên bệ van.");
                    return GlyphHint(s, "valve_stele", tier, "Bia cạnh van ghi một hành động và một con số Aster.",
                        () => "Mở van đúng " + Puzzle.ValveTarget + " vạch (một vạch ngang = 4). Nếu bể đã cạn, hạ về 4 rồi chờ một phút.");
                case Stage.Network:
                    {
                        if (tier == 2)
                        {
                            var sb = new StringBuilder();
                            for (int i = 0; i < Puzzle.Turntables; i++) sb.Append(i > 0 ? " · " : "").Append("Kênh ").Append(i + 1).Append(": thêm ").Append(Puzzle.TurnsNeeded(i, s.turns[i])).Append(" lần");
                            sb.Append(" · Tấm phai về guồng: nấc 3, về bể lắng: nấc 1.");
                            return sb.ToString();
                        }
                        if (tier == 1) return "Nguồn có 4 phần nước. Phiến đá tuyến nước ghi: guồng cần 3, bể lắng cần 1. Hai tấm phai chia nước theo tỉ lệ độ mở, nên phải là 3 và 1.";
                        var f = Puzzle.Network(s);
                        if (!f.ReachesSplitter) return "Nước chưa tới ngã ba chia dòng: đoạn kênh đầu tiên phải rẽ nước sang tây.";
                        if (!f.ReachesWheel) return "Nhánh về guồng còn hở: xem nước tràn ở đoạn kênh nào.";
                        if (!f.ReachesBasin) return "Nhánh về bể lắng ở thềm nam chưa thông.";
                        return "Đếm phần nước mỗi nhánh nhận được theo độ mở hai tấm phai.";
                    }
                case Stage.Gears:
                    {
                        if (tier == 2)
                        {
                            var sol = Puzzle.GearSolutions(s)[0];
                            return "Trục guồng: " + Puzzle.GearTeeth[sol[0]] + " răng · trục kép lớp sau: " + Puzzle.GearTeeth[sol[1]] + " · lớp trước: " + Puzzle.GearTeeth[sol[2]] +
                                   " · trục ra: " + Puzzle.GearTeeth[sol[3]] + ". Bánh 12, 16, 24 ở xưởng (thùng rơm, kệ, bàn thợ); 32 ở quầy đá trong sân; 20 ở mái che bảo trì; 28 trong đền ánh sáng.";
                        }
                        {
                            var need = Puzzle.NeededGears(s);
                            var ns = new StringBuilder();
                            for (int i = 0; i < need.Count; i++) ns.Append(i > 0 ? ", " : "").Append(Puzzle.GearTeeth[need[i]]);
                            return Pick(tier, "Có sáu bánh răng (12, 16, 20, 24, 28, 32 răng), chỉ cần bốn. Trục kép giữa bảng mang hai bánh: lớp sau và lớp trước. Đồng hồ đích: trục ra quay " +
                                              Solutions.GearTarget(s)[0] + " vòng khi guồng quay " + Solutions.GearTarget(s)[1] + ". Bánh to ở ổ dẫn (trục guồng, lớp trước), bánh nhỏ ở ổ bị dẫn (lớp sau, trục ra).",
                                "Chỉ dùng các bánh " + ns + " răng (hai bánh còn lại là thừa). Hai bánh lớn nhất trong số đó vào trục guồng và lớp trước, hai bánh nhỏ vào lớp sau và trục ra.", "");
                        }
                    }
                case Stage.Machine:
                    {
                        int cmp = Puzzle.RatioCompare(s);
                        if (cmp != 0 && tier >= 1) return "Tỉ số hiện tại là " + Puzzle.RatioValue(s).ToString("0.##") + ", cần " + ((float)Solutions.GearTarget(s)[0] / Solutions.GearTarget(s)[1]).ToString("0.##") + ". " + FixText(s);
                        return Pick(tier, "Mọi ổ đã có bánh.", "Cần khởi động gắn trên tường cạnh bảng truyền.", "Tương tác với cần gạt trên tường, bên trái bảng bánh răng.");
                    }
                case Stage.Diorama:
                    return Pick(tier, "Sa bàn giữa điện thờ là mô hình cả khu đền.",
                        "Kéo thanh \"xuyên đất\" để thấy bể điều tiết ngầm. Thứ tự khắc ở mặt phía bắc của bể — phải đi vòng ra sau.",
                        "Thứ tự mở: " + RegulatorText(s) + ".");
                case Stage.MainValves:
                    return Pick(tier, "Ba bánh van đồng đứng cạnh tường đông, nhìn ra bể điều tiết qua ô cửa.",
                        "Mở theo đúng thứ tự đã đọc trên sa bàn; sai một bánh là cả ba trở về.",
                        "Thứ tự: " + RegulatorText(s) + " (đếm từ bắc xuống nam).");
                case Stage.Torch:
                    return Pick(tier, "Đèn pin dynamo vẫn ở trại.", "Trên bàn gỗ dưới mái bạt, cạnh chỗ để nhật ký.", "Quay về trại qua cổng nam; đèn pin nằm trên bàn gỗ dưới mái bạt.");
                case Stage.Drawer:
                    if (s.drawerOpen) return "Ngăn kéo đã mở ra: thấu kính nằm trong lòng ngăn kéo, nhìn vào nó và nhấn E.";
                    return Pick(tier, "Ngăn kéo khóa ba vòng số nằm dưới bàn thợ ở tường bắc xưởng.",
                        "Mảnh giấy của Đinh Vũ: \"số răng của bánh cha\" — bánh lớn nhất có 32 răng; viết bằng số Aster (đếm theo 8): 32 = 4 tám + 0.",
                        "Bánh cha có 32 răng = 4·0. Ba vòng: 0 · 4 · 0.");
                case Stage.Lumen:
                    return Pick(tier, "Đá nhớ sáng phát quang xanh khi được chiếu chùm hội tụ khoảng hai giây.",
                        "Năm viên phải cùng sáng; mỗi viên chỉ giữ sáng " + (int)s.Diff.lumenSeconds + " giây. Đứng ở chỗ nhìn được nhiều viên, thắp viên xa trước.",
                        "Năm trụ đá đứng quanh chậu cây lớn giữa vườn. Đứng trên bậc chậu cây (phía đông) là thấy cả năm; thắp lần lượt theo một vòng, không bỏ sót viên nào."); 
                case Stage.Forest:
                    return GlyphHint(s, "forest_route", tier, "Mặt trong cửa ngách khắc lời chỉ đường gồm ba chữ phương hướng; la bàn trên cửa cho biết chữ nào là hướng nào.",
                        () => { var r = Solutions.ForestRoute(s); return "Ngã ba 1: " + Lexicon.WordNames[r[0]] + " · ngã ba 2: " + Lexicon.WordNames[r[1]] + " · ngã ba 3: " + Lexicon.WordNames[r[2]] + ". Trăng mọc ở phía Đông."; });
                case Stage.UvLens:
                    return Pick(tier, "Cây cổ thụ lớn nhất có cầu thang xoắn quanh thân.", "Leo hết cầu thang và cầu treo tới miếu trên tán.", "Ba lô của Mai nằm trong miếu, cạnh bàn thờ nhỏ.");
                case Stage.UvLines:
                    return Pick(tier, "Thấu kính tím làm lộ mực huỳnh quang; ban ngày không thấy được.",
                        "Mực ẩn ở bờ nam hồ, tường bắc đền ánh sáng, xưởng, bậc điện thờ, thành bể nguồn và trụ cổng nam. Dấu sơn của Mai ở bể nguồn là quan trọng nhất.",
                        "Đứng ở bờ bắc bể nguồn, soi đèn tím xuống chân bờ: dấu sơn khoanh một phiến đá lỏng.");
                case Stage.FallGate:
                    return Pick(tier, "Thác đổ từ cửa xả trên vách vào bể nguồn.", "Cần xích cắm cạnh phiến đá Mai đã khoanh bằng sơn.", "Tương tác với phiến đá lỏng trên thành bắc bể nguồn rồi kéo cần xích cạnh nó.");
                case Stage.Eyes:
                    return GlyphHint(s, "eyes_order", tier, "Bốn mắt đồng đặt ở bốn hướng của hốc đá; câu khắc trên cửa là bốn chữ phương hướng.",
                        () => { var e = Solutions.EyeOrder(s); var sb = new StringBuilder("Thứ tự: "); for (int i = 0; i < 4; i++) sb.Append(i > 0 ? " → " : "").Append(Lexicon.WordNames[e[i]]); return sb + ". Mắt phía Bắc quay lưng vào vách."; });
                case Stage.Observatory:
                    if (!s.starRule) return Pick(tier, "Đài thiên văn ở đỉnh bậc sau thác.", "Thước sao bằng đồng treo trong nhà vòm.", "Thước sao treo trên giá cạnh cửa nhà vòm.");
                    return GlyphHint(s, "obs_stele", tier, "Bia tả một chòm sao và hướng của nó; bầu trời Aster có tám chòm.",
                        () => { var t = Solutions.ArmillaryTarget(s); return "Chòm " + Lexicon.PictName(Lexicon.PConst0 + Solutions.Constellation(s)).Replace("chòm ", "") + ": vòng phương vị " + t[0] + ", vòng độ cao " + t[1] + "."; });
                case Stage.Ring:
                    return GlyphHint(s, "pool_ring", tier, "Dưới trăng, mặt hồ phản chiếu một vòng chữ khắc dưới mái đá quanh hồ.",
                        () => "Mỗi chữ trong bóng nước nằm ngay trước một viên đá và bị lật ngược (đầu quay xuống). Xoay viên đá cho mặt trên mang đúng chữ ấy khi dựng thẳng lại.");
                case Stage.Cistern:
                    return Pick(tier, "Bậc thang xuống hầm nằm dưới đáy hồ thiêng, giữa hai cánh nắp vừa mở.",
                        "Trong hầm có ba buồng nối nhau. Dấu sơn trắng của Mai trên vách chỉ lối tới trại.",
                        "Xuống hầm · qua buồng một và kênh lũ cũ · buồng hai · lối hẹp phía nam vào trại (có hai chiếc đèn bão).");
                case Stage.Tablets:
                    return Pick(tier, "Đoàn khảo sát đã tháo các phiến đá ra để chép.", "Thùng gỗ lớn ở trại cuối.", "Tương tác với thùng gỗ cạnh máy ghi âm.");
                case Stage.Rest:
                    return Pick(tier, "Phòng bia có thư của Lê Hạnh và sơ đồ hố đào.", "Tấm chăn của đoàn trải ở góc phòng.", "Tương tác với tấm chăn để nghỉ tới bình minh.");
                case Stage.Dig:
                    return Pick(tier, "Sơ đồ hố đào của Lê Hạnh chỉ buồng sập phía đông.",
                        "Chải từng lớp đất; mảnh bia màu xám xanh, mảnh gốm màu đỏ nâu. Ghép: xoay mảnh cho mép khớp và nét chữ nối liền.",
                        "Hai mảnh ở lớp một, hai ở lớp hai, một ở lớp ba (góc tây bắc hố).");
                case Stage.Stele:
                    return Pick(tier, "Bia có bốn mặt; phải đi vòng quanh để đọc.", "Mặt trước là nghi thức, hai mặt bên là bảng nấc gương.", "Đi vòng quanh bia (AR) hoặc xoay bia trên bàn khảo cổ, dừng ở mỗi mặt để dập.");
                case Stage.Ritual:
                    {
                        int stage = Puzzle.RitualStage(s, s.seconds);
                        if (tier == 2)
                        {
                            var n = Solutions.RitualNotches(s, stage);
                            return "Nấc " + (stage + 1) + ": gương 1 → " + n[0] + " · gương 2 → " + n[1] + " · gương 3 → " + n[2] + (stage == 3 ? " · rồi mở cửa phai bể ngôi sao." : ".");
                        }
                        return Pick(tier, "Trống mặt trời trên cửa sổ phía đông quay tới nấc " + (stage + 1) + "; ánh sáng vào theo góc khác ở mỗi nấc.",
                            Puzzle.RitualTimed(s)
                                ? "Hai mặt bên bia ghi: [mặt trời] số nấc, rồi ba con số cho ba gương. Ở nấc thứ tư cần cả nước: mở cửa phai trong lúc nấc ấy còn sáng."
                                : "Hai mặt bên bia ghi: [mặt trời] số nấc, rồi ba con số cho ba gương. Trống chờ bạn: chỉnh đủ ba gương là cánh sao sáng và trống quay sang nấc sau. Ở nấc thứ tư cần cả nước: mở cửa phai rồi chỉnh gương.", "");
                    }
                case Stage.Sluice:
                    return Pick(tier, "Rừng cổ thụ đã khô từ lâu.", "Cửa xả cuối nằm ở vườn tây, cạnh cửa ngách.", "Tương tác với bánh xe cửa xả bên trong cửa ngách vườn tây.");
                default:
                    {
                        for (int k = 0; k < Story.Count; k++)
                            if (!s.stories[k]) return Pick(tier, "Còn " + (Story.Count - s.StoriesFound) + " mẩu chuyện của đoàn khảo sát.", Story.All[k].night || Story.All[k].uv ? "Có mẩu chỉ thấy ban đêm hoặc dưới đèn tím." : "Hãy đi lại các khu đã qua.", "Một mẩu ở: " + Story.All[k].where + ".");
                        for (int k = 0; k < Puzzle.Secrets; k++)
                            if (!s.secrets[k]) return Pick(tier, "Còn " + (Puzzle.Secrets - s.SecretsFound) + " bí mật.", "Bí mật: " + Puzzle.SecretNames[k] + ".", Puzzle.SecretHow[k]);
                        return "Bạn đã tìm thấy mọi thứ.";
                    }
            }
        }

        static string Pick(int tier, string a, string b, string c) { return tier == 0 ? a : tier == 1 ? b : (c == "" ? b : c); }

        static string MirrorName(int i) { return i == 0 ? "Gương dưới khe mái" : i == 1 ? "Gương góc tây nam" : "Gương ngoài vườn"; }

        static string RegulatorText(ExpeditionState s)
        {
            var q = Solutions.RegulatorOrder(s);
            string[] names = { "bánh bắc", "bánh giữa", "bánh nam" };
            return names[q[0]] + " → " + names[q[1]] + " → " + names[q[2]];
        }

        /// <summary>Decoding hint: tier 0 general, tier 1 the meaning of the first glyph the player has not got right (and it
        /// is remembered so the dictionary can show it), tier 2 the full translation plus the practical answer.</summary>
        static string GlyphHint(ExpeditionState s, string inscription, int tier, string observe, Func<string> solve)
        {
            var ins = Lexicon.Find(inscription);
            if (tier == 0 || ins == null) return observe;
            var text = ins.text(s);
            if (tier == 1)
            {
                int pos = 0;
                foreach (var y in text)
                {
                    if (y.kind == SymKind.Word)
                    {
                        pos++;
                        int g = Lexicon.GlyphFor(s, y.value);
                        if (!Lexicon.GlyphCorrect(s, g))
                        {
                            RememberGlyphHint(s, g);
                            return "Chữ thứ " + pos + " trong \"" + ins.title + "\" nghĩa là \"" + Lexicon.WordNames[y.value] + "\".";
                        }
                    }
                }
                return "Bạn đã dịch đúng mọi chữ trong \"" + ins.title + "\". " + observe;
            }
            return "Bản dịch: " + Lexicon.TrueText(text) + ". " + solve();
        }

        static void RememberGlyphHint(ExpeditionState s, int glyph)
        {
            foreach (int g in s.glyphHints) if (g == glyph) return;
            var a = new int[s.glyphHints.Length + 1];
            s.glyphHints.CopyTo(a, 0);
            a[a.Length - 1] = glyph;
            s.glyphHints = a;
        }

        // ------------------------------------------------------------------ checkpoints
        public static readonly string[] CheckpointNames =
        {
            "Trại khảo sát", "Sân trong", "Thềm thủy công", "Xưởng cơ khí", "Bậc điện thờ", "Bậc điện thờ lúc chạng vạng",
            "Vườn tây", "Miếu trên cây", "Đài thiên văn", "Bờ hồ thiêng", "Trại cuối trong hầm", "Phòng bia",
        };

        /// <summary>Furthest checkpoint the story allows (a save is never ahead of it).</summary>
        public static int MaxCheckpoint(ExpeditionState s)
        {
            if (s.rested) return 11;
            if (s.surveyCamp) return 10;
            if (s.moonOnPool) return 9;
            if (s.eyesDone) return 8;
            if (s.forestDone) return 7;
            if (s.lumenDone) return 6;
            if (s.chapter >= 2 || s.poolFilled) return 5;
            if (s.machineRunning) return 4;
            if (s.waterReachedWheel) return 3;
            if (s.lightSolved) return 2;
            if (s.gateOpen) return 1;
            return 0;
        }

        /// <summary>Checkpoint to restart from when the chapter changes (the epilogue restarts at the sanctuary steps).</summary>
        public static int ChapterStart(int chapter) { return chapter <= 1 ? 0 : chapter == 2 ? 5 : chapter == 3 ? 11 : 4; }

        // ------------------------------------------------------------------ map
        // Mai's hand-drawn map fills in as the player walks: a 20 × 14 grid of 7 m cells over the surface
        // (x -90..50, y -50..48) and a 7 × 7 grid of 5 m cells for the cistern level (x -20..15, y -12..23).
        public const int MapW = 20, MapH = 14, CisternW = 7, CisternH = 7;
        public const float MapX0 = -90f, MapY0 = -50f, MapCell = 7f, CisternX0 = -20f, CisternY0 = -12f, CisternCell = 5f;
        public const int MapCells = MapW * MapH + CisternW * CisternH;

        /// <summary>Map cell for a world position (Blender x/y, z up); underground = below the court floor.</summary>
        public static int MapIndex(float x, float y, bool underground)
        {
            if (underground)
            {
                int cx = (int)Math.Floor((x - CisternX0) / CisternCell), cy = (int)Math.Floor((y - CisternY0) / CisternCell);
                if (cx < 0 || cy < 0 || cx >= CisternW || cy >= CisternH) return -1;
                return MapW * MapH + cy * CisternW + cx;
            }
            int ix = (int)Math.Floor((x - MapX0) / MapCell), iy = (int)Math.Floor((y - MapY0) / MapCell);
            if (ix < 0 || iy < 0 || ix >= MapW || iy >= MapH) return -1;
            return iy * MapW + ix;
        }

        /// <summary>Marks the cell under the player (and its 8 neighbours) as drawn. Returns true when something new appeared.</summary>
        public static bool Reveal(ExpeditionState s, float x, float y, bool underground)
        {
            bool changed = false;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    float cell = underground ? CisternCell : MapCell;
                    int i = MapIndex(x + dx * cell, y + dy * cell, underground);
                    if (i >= 0 && !s.mapSeen[i]) { s.mapSeen[i] = true; changed = true; }
                }
            return changed;
        }

        public static float MapExplored(ExpeditionState s)
        {
            return (float)ExpeditionState.Count(s.mapSeen) / MapCells;
        }
    }
}
