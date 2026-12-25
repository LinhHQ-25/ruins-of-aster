// Ruins of Aster — the illustrated story pages (pure C#): the six pages before a new journey, the two interludes that
// close each half of the night (dusk after chapter I, dawn in the middle of chapter II) and the epilogue page of each
// ending. StoryIntro shows them in its framed window; the texts depend on the save (difficulty, what was read).
//
// The story, in order: the Aster keepers and their belief (light must meet water, so the forest stays green); the long
// drought, the quarrel of the keepers and the buried Stele of the Promise; the survey team (Lê Hạnh, Đinh Vũ, Mai) three
// rainy seasons ago; the night of the flood that drove them out; the temple today; the player — the "one who comes after".
// The front of the stele speaks of light meeting water; its back asks the one who comes after to give the water back to
// the forest. The survey team read only the front and took the ritual for a way to wake the temple.
using System.Collections.Generic;

namespace Aster.Core
{
    public sealed class StoryPage
    {
        public string image, tag, title, body;
        public float fromX, fromY, toX, toY;            // Ken Burns drift of the picture (UI units)

        public StoryPage(string image, string tag, string title, string body, float fromX, float fromY, float toX, float toY)
        {
            this.image = image; this.tag = tag; this.title = title; this.body = body;
            this.fromX = fromX; this.fromY = fromY; this.toX = toX; this.toY = toY;
        }
    }

    public static class StoryPages
    {
        /// <summary>Longest body the story window shows at full size (it shrinks the text a little beyond that).</summary>
        public const int MaxBody = 640;

        static bool Scholar(ExpeditionState s) { return s != null && s.Diff.objectiveDetail >= 2; }

        // ------------------------------------------------------------------ before a new journey
        public static StoryPage[] Intro(ExpeditionState s)
        {
            string last;
            if (s != null && s.newGamePlus)
                last = "Lời hẹn thứ hai: lần này mọi lời giải đều đổi khác, và hai điện thử thách mới đang chờ bạn.";
            else if (Scholar(s))
                last = "Chế độ Học giả: không ai chỉ đường cho bạn. Chỉ có nhật ký, bản dập và đôi mắt của bạn.";
            else if (s != null && s.Diff.objectiveDetail == 0)
                last = "Chế độ Khám phá: nhật ký luôn ghi rõ việc tiếp theo, cứ thong thả mà đi.";
            else
                last = "Học chữ Aster dọc đường đi — ý nghĩa thật của lời hẹn nằm ở mặt sau tấm bia.";
            return new[]
            {
                new StoryPage("Story0", "I · Ngày xưa", "Những người giữ nắng và nước",
                    "Người Aster dựng ngôi đền này giữa rừng già. Gương đồng hứng nắng đưa vào gian thờ; kênh đá dẫn nước từ bể nguồn " +
                    "trên thềm cao chảy qua guồng nước, về hồ thiêng giữa sân, rồi thoát ra con suối nuôi khu rừng phía tây. Họ ghi mọi " +
                    "điều bằng hai mươi bốn ký tự riêng và đếm theo ngôi sao tám cánh. Mỗi sáng, người giữ đền làm lễ ở bể ngôi sao: " +
                    "nắng đầu ngày phải gặp được nước. Họ tin rằng chừng nào ánh sáng còn gặp nước, rừng còn xanh.",
                    -26f, 8f, 26f, -10f),
                new StoryPage("Story1", "II · Biến cố xưa", "Mùa khô và lời hẹn bị chôn",
                    "Rồi một mùa khô kéo dài nhiều năm. Người giữ đền chia làm hai phe: một phe muốn giữ nước trong đền cho nghi lễ, phe " +
                    "kia muốn mở hết cửa xả cho rừng. Cuối cùng họ dừng tất cả: tháo bánh răng, khóa cổng ba vòng đá, đập Bia Lời Hẹn làm " +
                    "năm mảnh và vùi xuống hầm dưới điện thờ, để không ai làm nghi lễ khi chưa đọc hiểu trọn tấm bia. Trước khi rời đi, " +
                    "họ để lại chữ khắc khắp khu đền, nhắn cho một \"người đến sau\".",
                    22f, -8f, -24f, 9f),
                new StoryPage("Story2", "III · Đoàn khảo sát", "Ba người đến trước bạn",
                    "Ba mùa mưa trước, nhà khảo cổ Lê Hạnh, kỹ sư thủy lợi Đinh Vũ và họa sĩ Mai dựng trại trước cổng nam. Không mở " +
                    "được cổng, họ bắc thang tre qua tường. Lê Hạnh giải được vài chữ Aster; Mai tìm ra lối mòn xuyên rừng cổ thụ và " +
                    "đánh dấu nó bằng sơn huỳnh quang; Đinh Vũ lần theo đường hầm thoát nước khô của con suối rừng và vào được hầm bể " +
                    "chứa dưới sân. Họ dựng trại thứ hai dưới hầm, sát cạnh phòng giữ bia.",
                    -18f, -9f, 20f, 10f),
                new StoryPage("Story6", "IV · Đêm lũ", "Vì sao họ bỏ đi",
                    "Lê Hạnh lách qua một kẽ nứt và tìm thấy Bia Lời Hẹn vỡ. Để kịp đào các mảnh bia, một đêm mưa bão Đinh Vũ định tháo " +
                    "cạn hai buồng phía tây — nhưng ông mở nhầm cửa nạp của hồ thiêng thay vì cửa xả. Nước ập xuống cả bốn buồng hầm. " +
                    "Ba người chạy theo đường hầm ra suối rừng, trú trong miếu trên cây đến sáng; không ai bị thương, nhưng đường hầm " +
                    "sập sau lưng họ. Lều, nhật ký, máy ghi âm, những trang ghi chép — tất cả bị bỏ lại.",
                    16f, 8f, -18f, -8f),
                new StoryPage("Story3", "V · Hôm nay", "Ngôi đền ngủ quên",
                    "Cổng vẫn khóa. Hồ thiêng cạn khô, guồng nước và bánh răng đứng im; nước không còn về hồ, cũng không chảy ra rừng, " +
                    "và khu rừng phía tây đang khô dần. Đoàn khảo sát chỉ đọc được mặt trước của tấm bia — \"ánh sáng gặp nước\" — và " +
                    "tin rằng nghi lễ chỉ để đánh thức ngôi đền. Họ đã hiểu một nửa, và hiểu sai. Trên bức vẽ cuối, Mai viết: \"Rồi sẽ " +
                    "có người đọc được hết. Khi đó, hẹn gặp lại ở bìa rừng.\"",
                    18f, 10f, -20f, -8f),
                new StoryPage("Story1", "VI · Người đến sau", "Hành trình hai chương",
                    "Bạn nhận được thư của Lê Hạnh: \"Trại vẫn ở trước cổng, nhật ký để trong lều. Hãy đọc chậm hơn chúng tôi.\"\n" +
                    "<b>Chương I · Ánh sáng</b> — chiều nay: mở cổng ba vòng đá, đưa nắng vào đền ánh sáng, đưa nước qua guồng và " +
                    "bánh răng về lại hồ thiêng.\n" +
                    "<b>Chương II · Bóng tối và rạng đông</b> — đêm nay: theo dấu đoàn khảo sát qua rừng và xuống hầm; sáng mai: ghép " +
                    "Bia Lời Hẹn và làm nghi lễ.\n" + last,
                    24f, -6f, -22f, 8f),
            };
        }

        // ------------------------------------------------------------------ dusk: chapter I is over
        public static StoryPage[] Dusk(ExpeditionState s)
        {
            string road = Scholar(s)
                ? "Đường tới cánh cửa ấy, nhật ký của đoàn khảo sát và những dòng mực ẩn sẽ chỉ cho bạn — nếu bạn đọc đủ kỹ."
                : "Đường tới đó: thấu kính hội tụ trong ngăn kéo khóa số ở xưởng → năm viên đá nhớ sáng ở vườn tây → rừng cổ thụ và " +
                  "miếu trên cây, nơi Mai để lại thấu kính tím → mực ẩn và dấu sơn dẫn tới thác.";
            return new[]
            {
                new StoryPage("Story4", "Hết chương I", "Nước đã về hồ thiêng",
                    "Cổng ba vòng đá đã mở, nắng đã chạm bia mặt trời trong đền ánh sáng, và nước từ bể nguồn đã chảy qua guồng, qua " +
                    "bộ bánh răng, về lại hồ thiêng. Khi nước chạm hồ, những ngọn đèn quanh sân tự bén lửa — người Aster dựng chúng để " +
                    "báo rằng ánh sáng đã gặp nước. Sa bàn trong điện thờ cho bạn thấy điều đoàn khảo sát chỉ đoán được: dưới sân là " +
                    "một hầm bể chứa bốn buồng, phòng giữ bia nằm ngay dưới điện thờ, và lối xuống hầm nằm dưới đáy hồ.",
                    -20f, 6f, 22f, -8f),
                new StoryPage("Story5", "Chương II · Bóng tối", "Đêm nay",
                    "Người giữ đền khóa lối xuống hầm bằng chính hồ thiêng: chỉ khi ánh trăng rọi xuống mặt hồ, các viên đá vành hồ mới " +
                    "chốt lại và nước mới rút. Lê Hạnh đã chỉnh sẵn quả cầu đồng trên đài thiên văn, nhưng gương của đài còn chốt vào " +
                    "cánh cửa đồng sau màn thác — cửa ấy khóa bằng bốn mắt đồng, chỉ mở với một chùm sáng hội tụ. " + road,
                    20f, -8f, -22f, 8f),
            };
        }

        // ------------------------------------------------------------------ dawn: the night under the court is over
        public static StoryPage[] Dawn(ExpeditionState s)
        {
            string back = Scholar(s)
                ? "Mặt sau chỉ đọc được khi bạn đã hiểu đủ chữ Aster."
                : "Mặt sau chỉ đọc được khi từ điển của bạn đúng ít nhất " + Puzzle.TrueEndingWords + " chữ.";
            return new[]
            {
                new StoryPage("Story6", "Chương II · Đêm dưới hầm", "Điều đoàn khảo sát để lại",
                    "Máy ghi âm ở trại cuối kể lại đêm lũ bằng giọng run run của Đinh Vũ; sau đêm ấy ông chèn đá vào hai cần phai để " +
                    "nước không bao giờ dâng vào hầm nữa. Lê Hạnh đã xếp và đánh số sáu phiến đá của cửa phòng bia, để riêng phiến " +
                    "khắc chữ \"Đóng\". Thư cuối của bà, dưới chân bia vỡ, cho biết các mảnh bia bị vùi ở buồng sập phía đông, kèm " +
                    "sơ đồ hố đào. Bà chỉ đọc được mặt trước, và nhắn lại: \"Người đến sau, xin đừng vội như chúng tôi.\"",
                    -16f, 8f, 18f, -8f),
                new StoryPage("Story7", "Chương II · Rạng đông", "Ghép lại lời hẹn",
                    "Trời đã rạng. Theo sơ đồ của Lê Hạnh, đào đủ năm mảnh bia ở buồng sập phía đông — ống kính AR cho thấy chúng nằm " +
                    "dưới lớp đất nào — rồi ghép lại Bia Lời Hẹn và đọc các mặt khắc. Hai mặt bên ghi nghi lễ bình minh: ba tấm gương " +
                    "phải đón nắng theo từng nhịp trống mặt trời để thắp bốn cánh sao trong bể ngôi sao. " + back +
                    " Hãy đọc nó trước khi làm lễ.",
                    18f, -6f, -20f, 8f),
            };
        }

        // ------------------------------------------------------------------ endings
        public static StoryPage[] Ending(ExpeditionState s, bool trueEnding)
        {
            if (trueEnding)
                return new[]
                {
                    new StoryPage("Story8", "Phần kết", "Lời hẹn được giữ",
                        "Cửa xả cuối mở ra, và nước từ hồ thiêng chảy về rừng phía tây như ngày người Aster còn ở đây. Mặt sau tấm bia đã " +
                        "nói rõ điều đoàn khảo sát hiểu sai: \"Người đến sau — đừng khóa nước. Hãy mở, cho nước chảy về rừng.\" Ánh sáng " +
                        "gặp nước không phải để đánh thức một ngôi đền, mà để khu rừng còn xanh. Ở bìa rừng, ba bóng người vẫy tay: " +
                        "Lê Hạnh, Đinh Vũ và Mai đã quay lại, đúng như lời hẹn trên bức vẽ cuối.",
                        -20f, 6f, 22f, -8f),
                };
            string tail = s != null && s.steleBackRead
                ? "Nhưng mặt sau tấm bia còn một lời nhờ: \"Người đến sau — đừng khóa nước. Hãy mở, cho nước chảy về rừng phía tây.\" " +
                  "Nước vẫn quẩn trong khu đền, và cửa xả cuối ở vườn tây vẫn còn đóng."
                : "Nhưng nước vẫn quẩn trong khu đền, con suối phía tây chưa chảy lại, và mặt sau tấm bia vẫn chưa ai đọc trọn. Bạn " +
                  "vẫn có thể ở lại khu di tích, học thêm chữ Aster và đọc lại tấm bia.";
            return new[]
            {
                new StoryPage("Story0", "Phần kết", "Ngôi đền thức dậy",
                    "Nắng sớm gặp nước trong bể ngôi sao, và lần đầu sau nhiều trăm năm, gương đồng, guồng nước và những ngọn đèn của " +
                    "Aster cùng sống lại. Bạn đã làm trọn điều đoàn khảo sát định làm.\n" + tail,
                    22f, -8f, -24f, 9f),
            };
        }

        /// <summary>Every page set, for checks (lengths, pictures).</summary>
        public static IEnumerable<StoryPage> All(ExpeditionState s)
        {
            foreach (var p in Intro(s)) yield return p;
            foreach (var p in Dusk(s)) yield return p;
            foreach (var p in Dawn(s)) yield return p;
            foreach (var p in Ending(s, false)) yield return p;
            foreach (var p in Ending(s, true)) yield return p;
        }
    }
}
