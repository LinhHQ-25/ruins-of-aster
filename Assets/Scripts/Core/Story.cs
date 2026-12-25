// Ruins of Aster — the survey team's 18 story fragments (6 each for Lê Hạnh, Đinh Vũ and Mai), where they lie and when
// they can be picked up (pure C#).
//
// Backstory (what the fragments reveal, in order): the team camped at the south gate three rainy seasons ago and never got
// the gate open. They climbed the precinct wall with a bamboo ladder, studied the temple of light and the waterworks, and
// Lê Hạnh worked out four glyphs. Mai found the old forest trail and painted it with UV paint; Đinh Vũ found the dry outlet
// tunnel of the forest stream that leads into the cistern under the court, where they set a second camp. There they
// catalogued six loose tablets of a stone door; Lê Hạnh worked out their order and numbered them in chalk, setting the
// decoy "Đóng" aside. She squeezed through a crack of the collapsed east chamber into the stele room, found the Stele of the
// Promise broken in five and drew a dig map; on the one clear night she also climbed to the observatory by a rope ladder and
// set the armillary (the mirror stays pinned to the bronze door of the four eyes until that door opens). On a stormy night
// Đinh Vũ, trying to drain the west chambers for the dig, opened the pool's INLET instead of its drain. The cistern flooded;
// the three escaped through the outlet tunnel to the forest, spent the night in the canopy shrine and left the site at dawn.
// Afterwards Vũ wedged both sluice levers so the cistern can never flood again. Nobody died. What they misread: the front
// of the stele speaks of light meeting water, but the back asks the one who comes after to give the water to the forest.
using System;

namespace Aster.Core
{
    public sealed class StoryEntry
    {
        public int index, author;           // 0 Lê Hạnh · 1 Đinh Vũ · 2 Mai
        public string node, title, kind, where, text;
        public bool night, uv;              // only at night / only visible under the UV lens
        public int[] teaches = new int[0];
        public Func<ExpeditionState, bool> reachable;
    }

    public static class Story
    {
        public const int Count = 18;
        public static readonly string[] Authors = { "Lê Hạnh", "Đinh Vũ", "Mai" };
        public static readonly string[] AuthorRoles = { "trưởng đoàn, nhà khảo cổ", "kỹ sư thủy lợi", "họa sĩ" };

        public static readonly StoryEntry[] All = Build();

        static StoryEntry E(int i, int author, string node, string kind, string title, string where, bool night, bool uv,
            Func<ExpeditionState, bool> reach, string text, int[] teaches = null)
        {
            return new StoryEntry { index = i, author = author, node = node, kind = kind, title = title, where = where, night = night, uv = uv,
                reachable = reach, text = text, teaches = teaches ?? new int[0] };
        }

        static StoryEntry[] Build()
        {
            return new[]
            {
                // ---------------------------------------------------------- Lê Hạnh
                E(0, 0, "I_Note0", "Nhật ký", "Ngày thứ ba", "Trại khảo sát, thùng gỗ cạnh cột đèn", false, false, s => true,
                    "Cổng ngoài vẫn khóa. Ba vòng đá xoay được nhưng cơ cấu không nhả.\n\n" +
                    "Chiếc đĩa đá đặt trên bệ cạnh cổng không chỉ để trang trí. Người xưa hay khắc lời dặn ở mặt khuất của vật thờ, " +
                    "và nét khắc mòn chỉ hiện ra dưới ánh sáng thật nghiêng, lướt sát mặt đá. Tôi đã thử đèn bão lúc trời tối nhưng tay run quá."),
                E(1, 0, "I_Note1", "Nhật ký", "Gian ánh sáng", "Đền ánh sáng, bục đọc góc tây nam", false, false, s => s.gateOpen,
                    "Chúng tôi bắc thang tre qua tường để vào sân. Gian phía tây có hai gương đồng trong nhà và một gương thứ ba đứng ngoài vườn, " +
                    "nhìn vào qua ô cửa. Tấm kính hổ phách trên giá xoay được ra trước khe mái.\n\n" +
                    "Bia mặt trời ở tường nam chỉ đáp lại nắng đã nhuộm vàng, và phải giữ được vài nhịp thở. " +
                    "Dòng khắc trên bệ gương có hai con số Aster, cho hai gương trong nhà. Gương ngoài vườn thì không ai ghi lại."),
                E(2, 0, "I_Note2", "Nhật ký", "Bể nguồn", "Thềm thủy công, bàn dưới mái che", false, false, s => s.lightSolved,
                    "Vũ đo được bể nguồn vẫn còn gần đầy. Van có tám vạch, và bia cạnh van ghi đúng một con số.\n\n" +
                    "Vũ dặn: mở quá vạch ấy thì nước tràn sang rãnh phụ, bể cạn trắng và phải chờ cả phút mới đầy lại. " +
                    "Người Aster chia nước như chia cơm: phần cho guồng, phần cho bể lắng."),
                E(3, 0, "I_Story3", "Nhật ký", "Đếm theo tám", "Sân trong, bậc đá phía nam hồ thiêng", false, false, s => s.gateOpen,
                    "Người Aster đếm theo ngôi sao tám cánh. Vòng tròn rỗng là không, mỗi chấm là một, vạch ngang là bốn; " +
                    "năm, sáu, bảy là vạch kèm chấm. Số lớn viết thành nhiều ô từ trái sang phải: 3·0 là hai mươi tư, 4·0 là ba mươi hai.\n\n" +
                    "Qua ô cửa điện thờ tôi thấy một sa bàn cả khu đền. Dưới lớp đá của sa bàn có lẽ còn một bể ngầm, nhưng ở ngoài này thì không nhìn xuyên được."),
                E(4, 0, "I_Story4", "Thư nháp", "Gửi người đến sau", "Trại cuối trong hầm, hộp thiếc trên bàn gấp", true, false, s => s.poolDrained,
                    "Mai soi đèn tím lên trụ cổng nam và thấy một dòng chữ ẩn mở đầu bằng ký tự hình người bước qua cửa. " +
                    "Tôi gần như chắc nó nghĩa là \"người đến sau\": chính chữ ấy nằm trên một trong sáu phiến đá của cánh cửa này.\n\n" +
                    "Tôi đã xếp được thứ tự và đánh số các phiến bằng phấn: Người đến sau · Mở · Trăng · Gặp · Nước. Phiến khắc chữ " +
                    "\"Đóng\" tôi để riêng — một cánh cửa sẽ không bảo người ta đóng nó lại. Cứ lắp theo số là cửa mở; nhưng xin " +
                    "người đến sau hãy đọc câu ấy cho kỹ, vì đó là lời của người giữ đền chứ không phải của tôi.",
                    new[] { 22 }),
                E(5, 0, "I_Story5", "Thư", "Thư cuối của Lê Hạnh", "Phòng bia, dưới chân bia vỡ", true, false, s => s.tabletDoorOpen,
                    "Tôi đã lách qua kẽ nứt ở buồng sập phía đông và tìm thấy nó: Bia Lời Hẹn, vỡ làm năm mảnh. " +
                    "Người giữ đền đã tự tay đập nó và vùi các mảnh dưới ba lớp đất, để không ai làm nghi thức khi chưa hiểu hết.\n\n" +
                    "Tôi để lại sơ đồ hố đào bên cạnh. Đêm nay mưa rất to; Vũ định tháo cạn hai buồng phía tây để chúng tôi đào cho kịp. " +
                    "Mặt trước bia nói về ánh sáng gặp nước. Mặt sau tôi chưa đọc được. Người đến sau, xin đừng vội như chúng tôi."),
                // ---------------------------------------------------------- Đinh Vũ
                E(6, 1, "I_Story6", "Bản vẽ", "Bộ truyền hai cấp", "Xưởng cơ khí, bản vẽ ghim trên tường tây", false, false, s => s.basinFilled,
                    "Bảng truyền có bốn ổ, đọc từ dưới lên. (1) Trục guồng: bánh quay cùng guồng nước. (2) Lớp sau của trục kép: ăn khớp với bánh (1). " +
                    "(3) Lớp trước của trục kép: gắn liền với (2) nên quay cùng nhịp. (4) Trục ra: ăn khớp với (3), nối trục truyền sang điện thờ.\n\n" +
                    "Quy tắc: bánh dẫn A răng ăn khớp với bánh bị dẫn B răng thì mỗi vòng bánh dẫn, bánh bị dẫn quay A ÷ B vòng. " +
                    "Ví dụ bánh 30 răng đẩy bánh 10 răng thì bánh 10 quay 3 vòng; bánh 10 đẩy bánh 30 thì chỉ quay một phần ba vòng. " +
                    "Hai tầng thì nhân lại: mỗi vòng guồng, trục ra quay (răng ổ 1 ÷ răng ổ 2) × (răng ổ 3 ÷ răng ổ 4) vòng.\n\n" +
                    "Đồng hồ đích khắc hai số Aster: số đầu là số vòng trục ra, số sau là số vòng guồng; chia số đầu cho số sau là tỉ số phải đạt. " +
                    "Cách tôi làm: tách tỉ số thành hai thừa số, cho mỗi tầng gánh một thừa số, rồi tìm trong sáu bánh (12, 16, 20, 24, 28, 32 răng) " +
                    "một cặp dẫn/bị dẫn cho từng thừa số. Bánh nào có số răng gấp đôi bánh nào thì cặp ấy cho thừa số 2.\n\n" +
                    "Chậm hơn đích thì máy kẹt, nhanh hơn thì bộ hãm nhả ra. Sáu bánh răng, chỉ bốn bánh đúng."),
                E(7, 1, "I_Story7", "Sổ tay", "Ngã ba chia dòng", "Thềm thủy công, móc treo trong mái che bảo trì", false, false, s => s.lightSolved,
                    "Sau đoạn kênh đầu tiên có một ngã ba với hai tấm phai. Nước chia theo độ mở của hai tấm: " +
                    "mở ba nấc bên này, một nấc bên kia thì bên này nhận ba phần tư.\n\n" +
                    "Guồng cần đủ ba phần mới quay khỏe. Bể lắng ở thềm nam chỉ cần một phần, nhưng phải chảy cùng lúc với guồng: " +
                    "gàu đối trọng của cửa xưởng chỉ giữ được khi máng đầy."),
                E(8, 1, "I_Story8", "Sổ tay", "Thác và cửa xả trên vách", "Thềm thủy công, bờ bắc bể nguồn", true, false, s => s.lightSolved && s.Night,
                    "Thác đổ vào bể nguồn qua một cửa xả trên vách. Cần xích của cửa ấy nằm dưới một phiến đá lỏng ở bờ bể; Mai đã khoanh chỗ đó bằng sơn.\n\n" +
                    "Đóng cửa xả thì thác ngưng chừng một giờ mà bể vẫn đủ nước cho guồng. Sau màn nước có bậc đá và một cánh cửa đồng với bốn con mắt."),
                E(9, 1, "I_Story9", "Ghi âm", "Gương trên vách đá", "Bậc đá sau thác, chỗ nghỉ chân", true, false, s => s.fallStopped,
                    "Ghi âm, giọng Đinh Vũ: \"Trên đài có một gương lớn chĩa xuống hồ thiêng, nối với quả cầu đồng bằng hệ cần. " +
                    "Quả cầu có hai vòng: vòng ngang chỉ phương, vòng đứng chỉ độ cao. Đêm trời quang duy nhất, chị Hạnh leo thang dây " +
                    "lên đài từ phía vách núi và chỉnh nó theo chòm sao khắc trên bia.\n\n" +
                    "Nhưng gương không quay: hệ cần còn chốt vào cánh cửa đồng bốn mắt ngay sau lưng tôi. Cửa ấy mở rồi thì ánh trăng " +
                    "mới xuống được hồ, và hồ mới chịu rút.\""),
                E(10, 1, "I_Story10", "Sổ tay", "Hai cần phai", "Hầm bể chứa, buồng thứ nhất", true, false, s => s.poolDrained,
                    "Hai cần phai dùng chung một dây xích đối trọng; chúng giữ cửa nạp và cửa xả giữa bốn buồng hầm. Sau đêm lũ tôi " +
                    "đã chèn đá vào cả hai cần, khóa cửa nạp vĩnh viễn: từ nay nước hồ thiêng chỉ rút ra suối, không dâng vào các lối " +
                    "trong hầm nữa.\n\n" +
                    "Đừng ai rút những hòn đá ấy ra. Một lần là quá đủ."),
                E(11, 1, "I_Recorder", "Ghi âm", "Đêm lũ", "Trại cuối trong hầm, máy ghi âm trên thùng gỗ", true, false, s => s.poolDrained,
                    "Ghi âm, giọng Đinh Vũ, run: \"Tôi đã mở nhầm cửa. Tôi tưởng đó là cửa xả cạn của hồ thiêng, nhưng nó là cửa nạp. " +
                    "Nước ập xuống cả bốn buồng. Chúng tôi chạy theo đường hầm thoát ra suối rừng, không ai bị thương. Đường hầm đã sập sau lưng.\n\n" +
                    "Sáu phiến đá trong thùng là của cánh cửa bên cạnh, chị Hạnh đã đánh số cả rồi. Cửa sắt phía bắc trại dẫn lên " +
                    "sân, chỉ cần nhấc thanh chắn.\""),
                // ---------------------------------------------------------- Mai
                E(12, 2, "I_Story12", "Phác họa", "Khu di tích nhìn từ đồi", "Trại khảo sát, giá vẽ cạnh lều", false, false, s => true,
                    "Bức phác họa khu đền từ đồi phía nam: cổng, sân và hồ, đền ánh sáng bên trái, điện thờ ở giữa phía sau, thềm thủy công bên phải.\n\n" +
                    "Mai ghi bên lề: \"Bản đồ của mình sẽ tự điền dần trong nhật ký — cứ đi đến đâu thì vẽ đến đó.\""),
                E(13, 2, "I_Story13", "Phác họa", "Quầy đá ở sân", "Sân trong, quầy đá cạnh cột cờ", false, false, s => s.gateOpen,
                    "Một quầy đá như quầy chợ, trên đó có chiếc bánh răng rất lớn. Mai đếm được 4·0 răng và vẽ nó thật kỹ.\n\n" +
                    "\"Bác Vũ gọi nó là 'bánh cha'. Ở xưởng còn mấy bánh nhỏ hơn, có cái nằm tận dưới mái che bảo trì.\""),
                E(14, 2, "I_Story14", "Dấu sơn", "Năm viên đá trong vườn", "Vườn tây, chân tường đền ánh sáng", true, true, s => s.gateOpen && s.Night,
                    "Chữ sơn huỳnh quang trên tường: \"Đá nhớ sáng: chiếu chùm hẹp chừng hai nhịp thở là nó sáng. " +
                    "Năm viên phải cùng sáng thì cửa ngách mới mở. Năm trụ đứng quanh chậu cây lớn — đứng trên bậc chậu là thấy hết.\""),
                E(15, 2, "I_Story15", "Dấu sơn", "Ở ngã ba thứ hai", "Rừng cổ thụ, cột đá ngã ba thứ hai", true, true, s => s.lumenDone && s.Night,
                    "Mũi tên sơn huỳnh quang và một dòng chữ nhỏ: \"Rẽ sai là quay về cột đá cũ. Trăng mọc phía Đông — " +
                    "nhìn trăng là biết đâu là Bắc. Lời người giữ ở cửa ngách ghi đủ ba lần rẽ.\""),
                E(16, 2, "I_Story16", "Sổ phác họa", "Đêm trên tán cây", "Miếu trên cây, cạnh ba lô", true, false, s => s.forestDone,
                    "Bức vẽ bằng than: ba người ngồi co ro trong miếu, mưa trắng ngoài khung cửa.\n\n" +
                    "\"Chúng mình trú ở đây sau đêm lũ. Mình để ba lô lại cho nhẹ, cả thấu kính tím trong đó. Ai tìm thấy thì cứ dùng: " +
                    "mực ẩn của người Aster còn khắp khu đền, và dấu sơn của mình chỉ đường quay lại.\""),
                E(17, 2, "I_Story17", "Phác họa cuối", "Ba người lúc rạng sáng", "Buồng sập phía đông, trên vách đá", false, true, s => s.rested,
                    "Bức vẽ cuối, sơn huỳnh quang trên vách: ba người đứng ở bìa rừng lúc rạng sáng, quay lưng về phía khu đền.\n\n" +
                    "\"Rồi sẽ có người đọc được hết. Khi đó, hẹn gặp lại ở bìa rừng.\""),
            };
        }

        public static StoryEntry ByNode(string node)
        {
            foreach (var e in All) if (e.node == node) return e;
            return null;
        }

        /// <summary>Why a story cannot be picked up right now (null = it can).</summary>
        public static string Unavailable(ExpeditionState s, StoryEntry e)
        {
            if (!e.reachable(s)) return "";
            if (e.night && !(s.Night || s.Dawn || s.chapter >= 4)) return "";
            if (e.uv && !(s.uvLens && s.lens == 2 && s.torchOn)) return "";
            return null;
        }

        public static int ByAuthor(ExpeditionState s, int author)
        {
            int n = 0;
            foreach (var e in All) if (e.author == author && s.stories[e.index]) n++;
            return n;
        }
    }
}
