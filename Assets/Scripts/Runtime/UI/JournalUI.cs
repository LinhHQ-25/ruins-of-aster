// Ruins of Aster — the survey journal: five tabs on one screen.
//   0 Nhiệm vụ   objective, chapter checklist, what has been learned, statistics, the player's own notes
//   1 Từ điển    the 24 Aster glyphs in six groups, the word bank, Aster digits
//   2 Ghi chép   rubbings of every inscription read, the survey team's 18 pages
//   3 Hành trang tools, gears, lenses, the disc (AR) and the 12 artefacts (AR showcase)
//   4 Bản đồ     Mai's map that fills in as the explorer walks (surface and cistern)
using System;
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace Aster
{
    /// <summary>Chapter checklists (HUD pips and the Nhiệm vụ tab).</summary>
    public static class Milestones
    {
        public struct M
        {
            public string text;
            public Func<ExpeditionState, bool> done;
            public M(string t, Func<ExpeditionState, bool> d) { text = t; done = d; }
        }

        static readonly List<M> One = new List<M>
        {
            new M("Mở cổng ba vòng đá", s => s.gateOpen),
            new M("Đưa nắng hổ phách tới bia mặt trời", s => s.lightSolved),
            new M("Chia nước tới guồng và bể lắng", s => s.basinFilled),
            new M("Khởi động bộ truyền bánh răng", s => s.machineRunning),
            new M("Mở ba van chính, đưa nước về hồ thiêng", s => s.poolFilled),
        };

        // bản 7: chapter II is the night and the dawn (the state's chapters 2 and 3)
        static readonly List<M> Two = new List<M>
        {
            new M("Lấy thấu kính hội tụ trong ngăn kéo khóa số", s => s.drawerOpen),
            new M("Thắp cùng lúc năm viên đá nhớ sáng", s => s.lumenDone),
            new M("Vượt rừng cổ thụ, lấy thấu kính tím của Mai", s => s.uvLens),
            new M("Theo mực ẩn và dấu sơn, ngưng thác nước", s => s.fallStopped),
            new M("Thắp bốn mắt đồng sau thác", s => s.eyesDone),
            new M("Xuống hầm, tới trại cuối của đoàn khảo sát", s => s.surveyCamp),
            new M("Nghỉ trong phòng bia đến rạng đông", s => s.rested),
            new M("Đào năm mảnh và dựng lại Bia Lời Hẹn", s => s.steleRestored),
            new M("Đọc mặt trước và hai mặt bên của bia", s => s.steleFaces[0] && s.steleFaces[1] && s.steleFaces[2]),
            new M("Thắp bốn cánh sao trong nghi lễ bình minh", s => s.ritualDone),
        };

        static readonly List<M> Four = new List<M>
        {
            new M("Đọc trọn mặt sau Bia Lời Hẹn", s => s.steleBackRead),
            new M("Mở cửa xả rừng phía Tây", s => s.forestSluice),
            new M("Giải sáu điện thử thách", s => { int n = 0; for (int i = 0; i < Puzzle.BaseShrines; i++) if (s.shrineDone[i]) n++; return n >= Puzzle.BaseShrines; }),
            new M("Tìm đủ mười hai cổ vật", s => s.ArtifactsFound >= Puzzle.Artifacts),
            new M("Tìm đủ mười tám trang ghi chép", s => s.StoriesFound >= Story.Count),
            new M("Khám phá tám bí mật", s => s.SecretsFound >= Puzzle.Secrets),
        };

        public static List<M> For(int chapter)
        {
            switch (chapter) { case 1: return One; case 2: case 3: return Two; default: return Four; }
        }
    }

    public partial class ExpeditionUI
    {
        GameObject journal;
        RectTransform jBox, jTabs, jBody;
        readonly List<Button> jTabButtons = new List<Button>();
        readonly RectTransform[] jPages = new RectTransform[5];
        int jTab;
        static readonly string[] TabNames = { "Nhiệm vụ", "Từ điển", "Ghi chép", "Hành trang", "Bản đồ" };
        static readonly string[] TabIcons = { "tab_quest", "tab_dict", "tab_notes", "tab_finds", "map" };
        static readonly Color InkBrown = UIKit.Hex("7A4E1E"), InkMuted = UIKit.Hex("8C7B66"), InkSoft = UIKit.Hex("5B4630");

        void BuildJournal()
        {
            journal = MakeScreen("Journal", new Vector2(1720, 930), out jBox);
            CloseButton(jBox, Pop);
            jTabs = UIKit.Rect("Tabs", jBox);
            UIKit.Place(jTabs, new Vector2(0.5f, 1), new Vector2(-30, -30), new Vector2(1420, 80));
            UIKit.HList(jTabs, 10);
            for (int i = 0; i < TabNames.Length; i++)
            {
                int k = i;
                var b = UIKit.Button(jTabs, TabNames[i], Style.Ghost, () => ShowJTab(k), TabIcons[i], "Tab" + i);
                b.GetComponent<Image>().sprite = UIKit.S("ui_tab");
                UIKit.Size(b, 268, 78);
                jTabButtons.Add(b);
            }
            jBody = UIKit.Rect("Body", jBox);
            UIKit.Stretch(jBody, 44, 40, 44, 132);
            for (int i = 0; i < jPages.Length; i++)
            {
                jPages[i] = UIKit.Rect(TabNames[i], jBody);
                UIKit.Stretch(jPages[i]);
                jPages[i].gameObject.SetActive(false);
            }
            BuildMapPage();
        }

        /// <summary>Opens the journal on a tab (-1 = satchel). Without the journal only the satchel exists.</summary>
        public void OpenJournal(int tab)
        {
            if (!game.Playing || S == null) return;
            if (tab < 0) tab = 3;
            if (!S.journal && tab != 3)
            {
                Toast("Chưa có nhật ký khảo sát — nó nằm trên bàn dưới mái bạt ở trại.", 3.5f);
                return;
            }
            if (!Top(journal)) { Push(journal); game.Sound.UI("bag_open"); }
            journalOpenedFrame = Time.frameCount;      // the key that opened it must not also close it this frame
            ShowJTab(tab);
        }

        int journalOpenedFrame = -1;

        void ShowJTab(int k)
        {
            if (!S.journal && k != 3) { game.Sound.UI("fail_soft"); return; }
            bool changed = k != jTab || !jPages[k].gameObject.activeSelf;
            jTab = k;
            for (int i = 0; i < jTabButtons.Count; i++)
            {
                jTabButtons[i].GetComponent<Image>().sprite = UIKit.S(i == k ? "ui_tab_active" : "ui_tab");
                jTabButtons[i].interactable = S.journal || i == 3;
                jPages[i].gameObject.SetActive(i == k);
            }
            switch (k)
            {
                case 0: FillQuest(); break;
                case 1: FillDict(); break;
                case 2: FillNotes(); break;
                case 3: FillSatchel(); break;
                case 4: FillMap(); break;
            }
            if (changed)
            {
                FadeIn.Play(jPages[k], 0.2f, 10f);
                game.Sound.UI("page_turn");
            }
        }

        void JournalClosed()
        {
            dictFilter = -1;
            if (S != null) SaveSystem.Save(S);
        }

        /// <summary>A text field (the player's notes) has the keyboard.</summary>
        public bool Typing { get { return TypingNow() || Time.frameCount == notesEndFrame; } }

        int notesEndFrame = -1;

        bool TypingNow()
        {
            var es = EventSystem.current;
            if (es == null || es.currentSelectedGameObject == null) return false;
            var f = es.currentSelectedGameObject.GetComponent<InputField>();
            return f != null && f.isFocused;
        }

        void JournalUpdate(float dt)
        {
            if (journal == null || !journal.activeSelf) return;
            if (jTab == 4) MapUpdate(dt);
            if (jTab == 1) DictUpdate(dt);
            if (!Top(journal) || TypingNow() || Time.frameCount == journalOpenedFrame) return;
            var kb = Keyboard.current;
            var pad = Gamepad.current;
            int want = -1;
            if (kb != null)
            {
                if (kb.jKey.wasPressedThisFrame) want = 0;
                else if (kb.kKey.wasPressedThisFrame) want = 1;
                else if (kb.mKey.wasPressedThisFrame) want = 4;
                else if (kb.tabKey.wasPressedThisFrame || kb.iKey.wasPressedThisFrame) want = 3;
            }
            if (pad != null)
            {
                if (pad.rightShoulder.wasPressedThisFrame) want = NextTab(1);
                else if (pad.leftShoulder.wasPressedThisFrame) want = NextTab(-1);
                else if (pad.dpad.down.wasPressedThisFrame && !InputHub.LastWasGamepad) want = 4;
            }
            if (want < 0) return;
            if (want == jTab && (kb != null && (kb.jKey.wasPressedThisFrame || kb.kKey.wasPressedThisFrame || kb.mKey.wasPressedThisFrame || kb.tabKey.wasPressedThisFrame || kb.iKey.wasPressedThisFrame))) Pop();
            else ShowJTab(want);
        }

        int NextTab(int dir)
        {
            for (int i = 1; i <= 5; i++)
            {
                int k = ((jTab + dir * i) % 5 + 5) % 5;
                if (S.journal || k == 3) return k;
            }
            return jTab;
        }

        // ------------------------------------------------------------------ shared bits
        static Text Para(Transform col, string text, int size, Color c, Font f)
        {
            return UIKit.Para(col, text, size, c, f);
        }

        RectTransform PaperPage(RectTransform page, out RectTransform left, out RectTransform right, float split)
        {
            UIKit.Clear(page);
            var paper = UIKit.Img(page, "ui_paper", Color.white, "Paper");
            UIKit.Stretch(paper.rectTransform);
            var l = UIKit.Rect("Left", paper.transform);
            l.anchorMin = new Vector2(0f, 0f);
            l.anchorMax = new Vector2(split, 1f);
            l.offsetMin = new Vector2(60f, 40f);
            l.offsetMax = new Vector2(-24f, -40f);
            var r = UIKit.Rect("Right", paper.transform);
            r.anchorMin = new Vector2(split, 0f);
            r.anchorMax = new Vector2(1f, 1f);
            r.offsetMin = new Vector2(24f, 40f);
            r.offsetMax = new Vector2(-50f, -40f);
            // a faint fold down the middle of the page
            var fold = UIKit.Img(paper.transform, null, new Color(0.35f, 0.25f, 0.12f, 0.12f), "Fold");
            fold.rectTransform.anchorMin = new Vector2(split, 0.04f);
            fold.rectTransform.anchorMax = new Vector2(split, 0.96f);
            fold.rectTransform.sizeDelta = new Vector2(2f, 0f);
            left = l;
            right = r;
            return (RectTransform)paper.transform;
        }

        // ================================================================== 0 · Nhiệm vụ
        void FillQuest()
        {
            var s = S;
            RectTransform left, right;
            PaperPage(jPages[0], out left, out right, 0.6f);
            var col = UIKit.Scroll(left, 10, new RectOffset(0, 16, 0, 20));
            var st = Guide.CurrentStage(s);
            Para(col, Guide.ChapterNames[Mathf.Clamp(s.chapter, 1, 4)], 40, UIKit.Ink, UIKit.Title);
            Para(col, Guide.ZoneTitle(st), 28, InkBrown, UIKit.Bold);
            string obj = Guide.JournalObjective(s);
            if (!string.IsNullOrEmpty(obj)) Para(col, obj, 27, UIKit.Ink, UIKit.Body);
            else Para(col, "Chế độ Học giả: không có mục tiêu ghi sẵn. Đọc lại bản dập, ghi chép và bản đồ để tự tìm hướng đi.", 25, InkSoft, UIKit.Body);

            Para(col, "Tiến trình", 30, InkBrown, UIKit.Bold);
            int detail = s.Diff.objectiveDetail;
            for (int ch = 1; ch <= Mathf.Min(4, s.chapter); ch++)
            {
                if (ch == 3) continue;                       // the dawn belongs to chapter II's list
                var list = Milestones.For(ch);
                bool chapterDone = ch == 2 ? s.chapter >= 4 : ch < s.chapter;
                if (chapterDone && ch < 4)
                {
                    Para(col, "✓  " + (ch == 2 ? "Chương II · Bóng tối và rạng đông" : Guide.ChapterNames[ch]) + " — đã hoàn thành", 24, InkMuted, UIKit.Body);
                    continue;
                }
                bool nextShown = false;
                int hidden = 0;
                foreach (var m in list)
                {
                    bool done = m.done(s);
                    if (done) { Para(col, "<color=#7A4E1E>✓  " + m.text + "</color>", 25, UIKit.Ink, UIKit.Body); continue; }
                    if (!nextShown && detail < 2) { nextShown = true; Para(col, "›  <b>" + m.text + "</b>", 25, UIKit.Ink, UIKit.Body); continue; }
                    if (detail == 0) Para(col, "<color=#8C7B66>·  " + m.text + "</color>", 25, UIKit.Ink, UIKit.Body);
                    else hidden++;
                }
                if (hidden > 0) Para(col, "<color=#8C7B66>·  … còn " + hidden + " chặng nữa</color>", 24, UIKit.Ink, UIKit.Body);
            }

            var known = Learned(s);
            if (known.Count > 0)
            {
                Para(col, "Điều đã biết", 30, InkBrown, UIKit.Bold);
                foreach (var k in known) Para(col, "•  " + k, 24, UIKit.Ink, UIKit.Body);
            }
            // bản 7: the story pages seen so far can be read again (intro, dusk, dawn, ending)
            var replay = UIKit.Button(col, "Đọc lại câu chuyện", Style.Secondary, ReplayStory, "scroll", "Replay Story");
            UIKit.Size(replay, -1, 64);

            // right: statistics and the player's notes
            var rv = UIKit.VList(right, 14);
            rv.childForceExpandHeight = false;
            var stats = UIKit.Img(right, "ui_card", Color.white, "Stats");
            UIKit.Size(stats, -1, 380);
            int baseShrines = 0;
            for (int i = 0; i < Puzzle.BaseShrines; i++) if (s.shrineDone[i]) baseShrines++;
            int groups = 0;
            foreach (bool g in s.groupDone) if (g) groups++;
            string body =
                "Thời gian chơi  <color=#F1E3C6>" + Score.Clock(s.seconds) + "</color>\n" +
                "Chế độ  <color=#F1E3C6>" + s.Diff.name + (s.newGamePlus ? " · Lời hẹn thứ hai" : "") + "</color>\n" +
                "Gợi ý đã xem  <color=#F1E3C6>" + s.hints + "</color>\n" +
                "Từ điển  <color=#F1E3C6>" + groups + "/6 nhóm đã khóa</color>\n" +
                "Ghi chép  <color=#F1E3C6>" + s.StoriesFound + "/" + Story.Count + "</color>   Cổ vật  <color=#F1E3C6>" + s.ArtifactsFound + "/" + Puzzle.Artifacts + "</color>\n" +
                "Điện thử thách  <color=#F1E3C6>" + baseShrines + "/" + Puzzle.BaseShrines + (s.newGamePlus ? " (+" + ((s.shrineDone[6] ? 1 : 0) + (s.shrineDone[7] ? 1 : 0)) + "/2)" : "") + "</color>\n" +
                "Bí mật  <color=#F1E3C6>" + s.SecretsFound + "/" + Puzzle.Secrets + "</color>   Bản đồ  <color=#F1E3C6>" + Mathf.RoundToInt(Guide.MapExplored(s) * 100f) + "%</color>";
            var head = UIKit.Label(stats.transform, "Sổ khảo sát", 30, UIKit.GoldText, TextAnchor.UpperLeft, UIKit.Bold, "Head");
            UIKit.Stretch(head.rectTransform, 30, 0, 30, 22);
            var sb = UIKit.Label(stats.transform, body, 23, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Body");
            UIKit.Stretch(sb.rectTransform, 30, 18, 24, 72);
            sb.lineSpacing = 1.35f;
            Para(right, "Ghi chú của bạn", 28, InkBrown, UIKit.Bold);
            var field = NotesField(right);
            UIKit.Size(field, -1, 300);
        }

        /// <summary>Facts the explorer has recorded (never the answers the player still has to work out).</summary>
        /// <summary>The story pages the player has reached, read again from the journal.</summary>
        void ReplayStory()
        {
            var s = S;
            var pages = new List<StoryPage>(StoryPages.Intro(s));
            if (s.chapter >= 2) pages.AddRange(StoryPages.Dusk(s));
            if (s.chapter >= 3) pages.AddRange(StoryPages.Dawn(s));
            if (s.ending > 0) pages.AddRange(StoryPages.Ending(s, s.ending >= 2));
            game.Sound.UI("page_turn");
            story.Play(pages.ToArray(), "Đóng", null, () => FadeInstant(0f));
        }

        static List<string> Learned(ExpeditionState s)
        {
            var l = new List<string>();
            // the story so far, in a line each (bản 7: the plot is told in more detail)
            if (s.stories[9]) l.Add("Lê Hạnh đã chỉnh sẵn quả cầu đồng trên đài thiên văn; gương trăng chỉ quay khi cửa bốn mắt mở.");
            if (s.stories[11]) l.Add("Đêm lũ: Đinh Vũ mở nhầm cửa nạp của hồ thiêng, hầm ngập; cả đoàn thoát ra suối rừng, không ai bị thương.");
            if (s.stories[10]) l.Add("Hai cần phai trong hầm đã bị Đinh Vũ chèn đá — nước không còn dâng vào các lối.");
            if (s.stories[5]) l.Add("Người giữ đền tự đập Bia Lời Hẹn; năm mảnh bị vùi ở buồng sập phía đông.");
            if (s.steleFaces[0]) l.Add("Mặt trước bia: lời hẹn là ánh nắng gặp nước ở bể ngôi sao.");
            if (s.clue) l.Add("Mặt sau đĩa đá đã chép vào nhật ký (Ghi chép › Bản dập).");
            if (s.dioramaRead) l.Add("Mặt bắc bể điều tiết trên sa bàn đã chép: thứ tự mở ba cửa phai.");
            if (s.maiMarks != 0)
            {
                int n = 0;
                for (int k = 0; k < Puzzle.MaiMarks; k++) if ((s.maiMarks & (1 << k)) != 0) n++;
                l.Add("Dấu sơn huỳnh quang của Mai đã thấy: " + n + "/" + Puzzle.MaiMarks + ".");
            }
            if (s.skyRead)
            {
                var a = Solutions.ArmillaryTarget(s);
                l.Add("Tọa độ chòm sao đọc bằng thước sao: phương vị " + a[0] + ", độ cao " + a[1] + " (vạch chia tám).");
            }
            if (s.constellationsSeen != 0)
            {
                int n = 0;
                for (int k = 0; k < 8; k++) if ((s.constellationsSeen & (1 << k)) != 0) n++;
                l.Add("Chòm sao đã nhận ra trên vòm trời: " + n + "/8.");
            }
            if (s.tablets && !s.tabletDoorOpen) l.Add("Sáu phiến đá trong thùng ở trại cuối thuộc về cửa phòng bia; một phiến là phiến thừa.");
            if (s.chapter >= 3 && !s.steleRestored) l.Add("Mảnh bia đã đào: " + ExpeditionState.Count(s.fragments) + "/" + Puzzle.Fragments + ".");
            if (s.steleFaces[3] && !s.steleBackRead)
                l.Add("Mặt sau bia cần ít nhất " + Puzzle.TrueEndingWords + " chữ đúng trong từ điển mới đọc trọn được.");
            if (s.steleBackRead && !s.forestSluice) l.Add("Mặt sau bia: người đến sau đừng đóng nước — hãy mở cho nước chảy về rừng phía Tây.");
            return l;
        }

        RectTransform NotesField(Transform parent)
        {
            var bg = UIKit.Img(parent, "ui_card", new Color(1f, 0.96f, 0.88f, 1f), "Notes Field");
            bg.raycastTarget = true;
            var txt = UIKit.Label(bg.transform, "", 24, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Body, "Text");
            UIKit.Stretch(txt.rectTransform, 26, 18, 26, 18);
            txt.supportRichText = false;
            var ph = UIKit.Label(bg.transform, "Ghi lại suy đoán của bạn: thứ tự, con số, ký tự chưa rõ…", 24, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Placeholder");
            UIKit.Stretch(ph.rectTransform, 26, 18, 26, 18);
            var f = bg.gameObject.AddComponent<InputField>();
            f.textComponent = txt;
            f.placeholder = ph;
            f.lineType = InputField.LineType.MultiLineNewline;
            f.characterLimit = 2000;
            f.caretColor = UIKit.GoldText;
            f.selectionColor = new Color(0.79f, 0.63f, 0.35f, 0.4f);
            f.text = S.playerNotes ?? "";
            notesDraft = f.text;
            // Escape in a legacy InputField restores the text it had when focused; the notes keep what was typed
            f.onValueChanged.AddListener(v => { if (f.wasCanceled || S == null) return; S.playerNotes = v; notesDraft = v; });
            f.onEndEdit.AddListener(v =>
            {
                notesEndFrame = Time.frameCount;          // the Escape that left the field must not also close the journal
                if (f.wasCanceled) { f.SetTextWithoutNotify(notesDraft); if (S != null) S.playerNotes = notesDraft; }
            });
            return bg.rectTransform;
        }

        string notesDraft = "";

        // ================================================================== 1 · Từ điển
        int dictSel = -1, dictFilter = -1;
        readonly RectTransform[] dictSlots = new RectTransform[Lexicon.Words];
        int stampGlyph = -1;
        float stampT = 1f;

        /// <summary>Opens the dictionary with the glyphs of one inscription marked (from a rubbing).</summary>
        public void OpenDictionaryFor(int inscription)
        {
            dictFilter = inscription;
            dictSel = -1;
            var ins = inscription >= 0 && inscription < Lexicon.All.Count ? Lexicon.All[inscription] : null;
            if (ins != null)
                foreach (var y in ins.text(S))
                    if (y.kind == SymKind.Word) { int g = Lexicon.GlyphFor(S, y.value); if (!S.groupDone[Lexicon.GroupOf(g)]) { dictSel = g; break; } }
            OpenJournal(1);
        }

        HashSet<int> FilterGlyphs()
        {
            var set = new HashSet<int>();
            if (dictFilter < 0 || dictFilter >= Lexicon.All.Count) return set;
            foreach (var y in Lexicon.All[dictFilter].text(S)) if (y.kind == SymKind.Word) set.Add(Lexicon.GlyphFor(S, y.value));
            return set;
        }

        void FillDict()
        {
            var s = S;
            var page = jPages[1];
            UIKit.Clear(page);
            if (dictSel < 0) for (int g = 0; g < Lexicon.Words; g++) if (s.glyphSeen[g] && !s.groupDone[Lexicon.GroupOf(g)]) { dictSel = g; break; }
            if (dictSel < 0) dictSel = 0;
            var marked = FilterGlyphs();

            // ---- left: six groups of four
            var left = UIKit.Rect("Glyphs", page);
            left.anchorMin = new Vector2(0f, 0f);
            left.anchorMax = new Vector2(0.62f, 1f);
            left.offsetMin = new Vector2(0f, 96f);
            left.offsetMax = new Vector2(-12f, 0f);
            var lv = UIKit.VList(left, 8);
            lv.childForceExpandHeight = true;
            for (int grp = 0; grp < Lexicon.Groups; grp++)
            {
                var row = UIKit.Rect("Group " + grp, left);
                var rh = UIKit.HList(row, 10);
                rh.childAlignment = TextAnchor.MiddleLeft;
                rh.childForceExpandHeight = true;
                bool locked = s.groupDone[grp];
                var head = UIKit.Img(row, "ui_card", Color.white, "Head");
                UIKit.Size(head, 196, -1);
                var hn = UIKit.Label(head.transform, Lexicon.GroupNames[grp], 23, locked ? UIKit.GoldText : UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Bold, "Name");
                UIKit.Stretch(hn.rectTransform, 18, 30, 44, 8);
                int assigned = 0;
                for (int k = 0; k < 4; k++) if (s.dict[grp * 4 + k] >= 0) assigned++;
                var hc = UIKit.Label(head.transform, locked ? "đã khóa" : assigned + "/4 đã gán", 18, locked ? UIKit.GoldText : UIKit.Muted, TextAnchor.LowerLeft, UIKit.Body, "Count");
                UIKit.Stretch(hc.rectTransform, 18, 10, 10, 40);
                if (locked)
                {
                    var lk = UIKit.Img(head.transform, "lock", UIKit.GoldText, "Lock");
                    UIKit.Place(lk.rectTransform, new Vector2(1, 1), new Vector2(-12, -12), new Vector2(28, 28));
                }
                for (int k = 0; k < 4; k++) dictSlots[grp * 4 + k] = DictSlot(row, grp * 4 + k, marked.Contains(grp * 4 + k));
            }

            // ---- bottom left: Aster digits
            var digits = UIKit.Img(page, "ui_card", Color.white, "Digits");
            digits.rectTransform.anchorMin = new Vector2(0f, 0f);
            digits.rectTransform.anchorMax = new Vector2(0.62f, 0f);
            digits.rectTransform.pivot = new Vector2(0.5f, 0f);
            digits.rectTransform.offsetMin = new Vector2(0f, 0f);
            digits.rectTransform.offsetMax = new Vector2(-12f, 86f);
            var dl = UIKit.Label(digits.transform, "Chữ số (đếm theo tám)", 21, UIKit.Muted, TextAnchor.MiddleLeft, UIKit.Bold, "Label");
            UIKit.Stretch(dl.rectTransform, 22, 0, 0, 0);
            dl.rectTransform.anchorMax = new Vector2(0.27f, 1f);
            var drow = UIKit.Rect("Row", digits.transform);
            drow.anchorMin = new Vector2(0.27f, 0f);
            drow.anchorMax = new Vector2(1f, 1f);
            drow.offsetMin = new Vector2(0f, 6f);
            drow.offsetMax = new Vector2(-14f, -6f);
            UIKit.HList(drow, 6).childForceExpandWidth = true;
            for (int d = 0; d < Lexicon.Digits; d++)
            {
                var cell = UIKit.Rect("D" + d, drow);
                bool seen = s.glyphSeen[Lexicon.Words + d];
                var gimg = GlyphUI.Cell(cell, GlyphUI.Digit(d), seen ? UIKit.Cream : new Color(1, 1, 1, 0.08f), 46f);
                gimg.rectTransform.anchorMin = gimg.rectTransform.anchorMax = new Vector2(0.32f, 0.5f);
                gimg.rectTransform.anchoredPosition = Vector2.zero;
                var n = UIKit.Label(cell, seen ? d.ToString() : "?", 26, seen ? UIKit.GoldText : UIKit.Muted, TextAnchor.MiddleLeft, UIKit.Title, "N");
                n.rectTransform.anchorMin = new Vector2(0.58f, 0f);
                n.rectTransform.anchorMax = new Vector2(1f, 1f);
                n.rectTransform.offsetMin = n.rectTransform.offsetMax = Vector2.zero;
            }

            // ---- right: the selected glyph and the word bank
            var right = UIKit.Img(page, "ui_card", Color.white, "Detail").rectTransform;
            right.anchorMin = new Vector2(0.62f, 0f);
            right.anchorMax = new Vector2(1f, 1f);
            right.offsetMin = new Vector2(12f, 0f);
            right.offsetMax = Vector2.zero;
            var col = UIKit.Scroll(right, 12, new RectOffset(28, 28, 24, 24));
            dictScroll = right.GetComponent<ScrollRect>();
            int sel = dictSel;
            int sgrp = Lexicon.GroupOf(sel);
            bool seenSel = s.glyphSeen[sel];
            var top = UIKit.Rect("Top", col);
            UIKit.Size(top, -1, 168);
            var big = GlyphUI.Cell(top, sel, seenSel ? (s.groupDone[sgrp] ? UIKit.GoldText : UIKit.Cream) : new Color(1, 1, 1, 0.06f), 150f, "Big");
            big.rectTransform.anchorMin = big.rectTransform.anchorMax = new Vector2(0f, 0.5f);
            big.rectTransform.pivot = new Vector2(0f, 0.5f);
            big.rectTransform.anchoredPosition = new Vector2(6f, 0f);
            int m = s.dict[sel];
            string meaning = !seenSel ? "Chưa gặp ký tự này" : m >= 0 ? "Đang hiểu là: <b>" + Lexicon.WordNames[m] + "</b>" : "Chưa gán nghĩa";
            string state = s.groupDone[sgrp] ? "<color=#E3B866>Nhóm " + Lexicon.GroupNames[sgrp] + " đã khóa — bốn chữ đều đúng.</color>"
                         : Lexicon.ShowsPerGlyphCheck(s, sel) ? (Lexicon.GlyphCorrect(s, sel) ? "<color=#7FD39A>Nghĩa này có vẻ đúng.</color>" : "<color=#E07A55>Nghĩa này có vẻ chưa đúng.</color>")
                         : "Nhóm: " + Lexicon.GroupNames[sgrp];
            var info = UIKit.Label(top, meaning + "\n" + state + "\n<color=#9DB3AD>Đã gặp " + s.glyphSightings[sel] + " lần</color>", 24, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Body, "Info");
            info.rectTransform.anchorMin = new Vector2(0f, 0f);
            info.rectTransform.anchorMax = new Vector2(1f, 1f);
            info.rectTransform.offsetMin = new Vector2(180f, 0f);
            info.rectTransform.offsetMax = Vector2.zero;
            info.lineSpacing = 1.3f;

            // where it was seen
            if (seenSel)
            {
                var where = new List<string>();
                for (int i = 0; i < Lexicon.All.Count && where.Count < 4; i++)
                {
                    if (!s.rubbed[i]) continue;
                    foreach (var y in Lexicon.All[i].text(s))
                        if (y.kind == SymKind.Word && Lexicon.GlyphFor(s, y.value) == sel) { where.Add(Lexicon.All[i].title); break; }
                }
                if (where.Count > 0) UIKit.Para(col, "Có trong: " + string.Join(" · ", where.ToArray()), 20, UIKit.Muted, UIKit.Body);
            }

            // word bank
            UIKit.Para(col, "Ngân hàng nghĩa", 26, UIKit.GoldText, UIKit.Bold);
            var bank = UIKit.Rect("Bank", col);
            var grid = bank.gameObject.AddComponent<GridLayoutGroup>();
            grid.cellSize = new Vector2(176, 56);
            grid.spacing = new Vector2(10, 10);
            grid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
            grid.constraintCount = 3;
            var bf = bank.gameObject.AddComponent<ContentSizeFitter>();
            bf.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
            var words = new List<int>();
            for (int w = 0; w < Lexicon.Words + Lexicon.Decoys; w++) if (s.wordKnown[w]) words.Add(w);
            words.Sort((a, b) => string.Compare(Lexicon.WordNames[a], Lexicon.WordNames[b], StringComparison.CurrentCulture));
            bool canAssign = seenSel && !s.groupDone[sgrp];
            foreach (int w in words)
            {
                int word = w;
                int on = -1;
                for (int g = 0; g < Lexicon.Words; g++) if (s.dict[g] == w) { on = g; break; }
                bool here = on == sel;
                bool lockedElsewhere = on >= 0 && on != sel && s.groupDone[Lexicon.GroupOf(on)];
                var b = UIKit.Button(bank, Lexicon.WordNames[w], here ? Style.Primary : on >= 0 ? Style.Ghost : Style.Secondary, () =>
                {
                    if (!canAssign) return;
                    stampGlyph = dictSel;
                    stampT = 0f;
                    game.Sound.Play("stone_click", 0.5f, 1.3f);
                    game.AssignGlyph(dictSel, here ? -1 : word);
                    RefillDictKeeping("Word " + word);
                }, null, "Word " + w);
                b.interactable = canAssign && !lockedElsewhere;
                if (on >= 0 && !here) UIKit.Group(b).alpha = 0.6f;
            }
            if (words.Count == 0) UIKit.Para(col, "Chưa biết nghĩa nào. Dập bảng chữ ở trại để bắt đầu.", 22, UIKit.Muted, UIKit.Body);
            if (canAssign && m >= 0)
                UIKit.Size(UIKit.Button(col, "Bỏ nghĩa đang gán", Style.Ghost, () => { game.AssignGlyph(dictSel, -1); FillDict(); }, "close"), -1, 64);
            string foot = "Đã khóa " + Lexicon.ConfirmedWords(s) + "/24 chữ. " +
                (s.Diff.decoyWords ? "Chế độ Học giả: ngân hàng có bốn nghĩa nhiễu không thuộc chữ nào." : "Một nghĩa chỉ gán cho một ký tự; đủ bốn chữ đúng thì nhóm tự khóa.");
            UIKit.Para(col, foot, 20, UIKit.Muted, UIKit.Body);

        }

        RectTransform DictSlot(RectTransform row, int g, bool marked)
        {
            var s = S;
            bool seen = s.glyphSeen[g];
            bool sel = g == dictSel;
            bool locked = s.groupDone[Lexicon.GroupOf(g)];
            var slot = UIKit.Img(row, sel ? "ui_slot_selected" : "ui_slot", Color.white, "Glyph " + g);
            slot.raycastTarget = true;
            UIKit.Size(slot, 190, -1);
            var b = slot.gameObject.AddComponent<Button>();
            b.targetGraphic = slot;
            b.onClick.AddListener(() => { dictSel = g; game.Sound.UI("ui_select"); RefillDictKeeping("Glyph " + g); });
            var gi = GlyphUI.Cell(slot.transform, g, !seen ? new Color(1, 1, 1, 0.05f) : locked ? UIKit.GoldText : UIKit.Cream, 70f, "Glyph");
            gi.rectTransform.anchorMin = gi.rectTransform.anchorMax = new Vector2(0f, 0.5f);
            gi.rectTransform.pivot = new Vector2(0f, 0.5f);
            gi.rectTransform.anchoredPosition = new Vector2(14f, 0f);
            int m = s.dict[g];
            string w = !seen ? "?" : m >= 0 ? Lexicon.WordNames[m] : "· · ·";
            var t = UIKit.Label(slot.transform, w, 22, locked ? UIKit.GoldText : m >= 0 ? UIKit.Cream : UIKit.Muted, TextAnchor.MiddleLeft, UIKit.Bold, "Word");
            t.rectTransform.anchorMin = new Vector2(0f, 0f);
            t.rectTransform.anchorMax = new Vector2(1f, 1f);
            t.rectTransform.offsetMin = new Vector2(92f, 4f);
            t.rectTransform.offsetMax = new Vector2(-8f, -4f);
            t.resizeTextForBestFit = true;
            t.resizeTextMaxSize = 22;
            t.resizeTextMinSize = 14;
            if (seen && !locked && Lexicon.ShowsPerGlyphCheck(s, g))
            {
                bool ok = Lexicon.GlyphCorrect(s, g);
                var mk = UIKit.Img(slot.transform, ok ? "check" : "close", ok ? UIKit.Hex("7FD39A") : UIKit.Hex("E07A55"), "Check");
                UIKit.Place(mk.rectTransform, new Vector2(1, 1), new Vector2(-8, -8), new Vector2(24, 24));
            }
            if (Array.IndexOf(s.glyphHints, g) >= 0)
            {
                var hk = UIKit.Img(slot.transform, "hint", UIKit.GoldText, "Hinted");
                UIKit.Place(hk.rectTransform, new Vector2(1, 0), new Vector2(-8, 8), new Vector2(22, 22));
            }
            if (marked)
            {
                var ul = UIKit.Img(slot.transform, null, new Color(0.89f, 0.72f, 0.4f, 0.85f), "Marked");
                ul.rectTransform.anchorMin = new Vector2(0.1f, 0f);
                ul.rectTransform.anchorMax = new Vector2(0.9f, 0f);
                ul.rectTransform.pivot = new Vector2(0.5f, 0f);
                ul.rectTransform.sizeDelta = new Vector2(0f, 4f);
                ul.rectTransform.anchoredPosition = new Vector2(0f, 6f);
            }
            return slot.rectTransform;
        }

        ScrollRect dictScroll;

        /// <summary>Rebuilds the dictionary after a click without losing the word-bank scroll or the gamepad selection.</summary>
        void RefillDictKeeping(string selectName)
        {
            float pos = dictScroll != null ? dictScroll.verticalNormalizedPosition : 1f;
            FillDict();
            if (dictScroll != null)
            {
                Canvas.ForceUpdateCanvases();
                dictScroll.verticalNormalizedPosition = pos;
            }
            Reselect(jPages[1], selectName);
        }

        /// <summary>After a screen was rebuilt under a gamepad, put the selection back on the matching new control.</summary>
        void Reselect(Transform within, string name)
        {
            if (!InputHub.LastWasGamepad || EventSystem.current == null) return;
            foreach (var sel in within.GetComponentsInChildren<Selectable>())
                if (sel.name == name && sel.interactable) { EventSystem.current.SetSelectedGameObject(sel.gameObject); return; }
            var any = within.GetComponentInChildren<Selectable>();
            if (any != null) EventSystem.current.SetSelectedGameObject(any.gameObject);
        }

        void DictUpdate(float dt)
        {
            // a meaning just stamped on a glyph: the slot dips and springs back
            if (stampT >= 1f || stampGlyph < 0 || dictSlots[stampGlyph] == null) return;
            stampT = Mathf.Min(1f, stampT + dt / 0.35f);
            float k = stampT < 0.3f ? stampT / 0.3f : 1f - (stampT - 0.3f) / 0.7f;
            dictSlots[stampGlyph].localScale = Vector3.one * (1f - 0.06f * Mathf.Sin(Mathf.PI * Mathf.Clamp01(k)));
        }

        // ================================================================== 2 · Ghi chép
        void FillNotes()
        {
            var s = S;
            var page = jPages[2];
            UIKit.Clear(page);
            // rubbings
            var la = UIKit.Img(page, "ui_card", Color.white, "Rubbings").rectTransform;
            la.anchorMin = new Vector2(0f, 0f);
            la.anchorMax = new Vector2(0.5f, 1f);
            la.offsetMin = Vector2.zero;
            la.offsetMax = new Vector2(-10f, 0f);
            var lc = UIKit.Scroll(la, 10, new RectOffset(26, 26, 22, 22));
            int read = 0, total = 0;
            for (int i = 0; i < Lexicon.All.Count; i++) { if (!Lexicon.All[i].optional) total++; if (s.rubbed[i]) read++; }
            UIKit.Para(lc, "Bản dập chữ khắc · " + read + " dòng", 28, UIKit.GoldText, UIKit.Bold);
            if (read == 0) UIKit.Para(lc, "Chưa có bản dập nào. Dùng giấy dập và than ở trại lên một dòng chữ khắc.", 22, UIKit.Muted, UIKit.Body);
            for (int i = 0; i < Lexicon.All.Count; i++)
            {
                if (!s.rubbed[i]) continue;
                int k = i;
                var ins = Lexicon.All[i];
                var card = UIKit.Img(lc, "ui_slot", Color.white, ins.id);
                card.raycastTarget = true;
                UIKit.Size(card, -1, 132);
                var b = card.gameObject.AddComponent<Button>();
                b.targetGraphic = card;
                b.onClick.AddListener(() => OpenRubbing(k, false));
                var title = UIKit.Label(card.transform, ins.title, 24, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Bold, "Title");
                TopBand(title.rectTransform, 14f, 32f, 22f, 150f);
                var where = UIKit.Label(card.transform, ins.where, 18, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Where");
                TopBand(where.rectTransform, 46f, 26f, 22f, 150f);
                var cells = GlyphUI.Cells(s, ins);
                var line = UIKit.Rect("Preview", card.transform);
                line.anchorMin = new Vector2(0f, 0f);
                line.anchorMax = new Vector2(1f, 0f);
                line.pivot = new Vector2(0f, 0f);
                line.offsetMin = new Vector2(22f, 12f);
                line.offsetMax = new Vector2(-150f, 50f);
                UIKit.HList(line, 4).childAlignment = TextAnchor.MiddleLeft;
                for (int c = 0; c < cells.Count && c < 14; c++)
                {
                    var gimg = GlyphUI.Cell(line, cells[c], new Color(0.95f, 0.89f, 0.78f, 0.85f), 34f);
                    UIKit.Size(gimg, 34, 34);
                }
                int unknown = Lexicon.UnknownWords(s, ins.id);
                var badge = UIKit.Label(card.transform, unknown > 0 ? unknown + " chữ\nchưa chắc" : "✓ đã hiểu", 19, unknown > 0 ? UIKit.Muted : UIKit.GoldText, TextAnchor.MiddleRight, UIKit.Bold, "State");
                badge.rectTransform.anchorMin = new Vector2(1f, 0f);
                badge.rectTransform.anchorMax = new Vector2(1f, 1f);
                badge.rectTransform.pivot = new Vector2(1f, 0.5f);
                badge.rectTransform.sizeDelta = new Vector2(130f, 0f);
                badge.rectTransform.anchoredPosition = new Vector2(-18f, 0f);
            }

            // the survey team's pages
            var ra = UIKit.Img(page, "ui_card", Color.white, "Stories").rectTransform;
            ra.anchorMin = new Vector2(0.5f, 0f);
            ra.anchorMax = new Vector2(1f, 1f);
            ra.offsetMin = new Vector2(10f, 0f);
            ra.offsetMax = Vector2.zero;
            var rc = UIKit.Scroll(ra, 8, new RectOffset(26, 26, 22, 22));
            UIKit.Para(rc, "Đoàn khảo sát · " + s.StoriesFound + "/" + Story.Count + " trang", 28, UIKit.GoldText, UIKit.Bold);
            for (int a = 0; a < Story.Authors.Length; a++)
            {
                UIKit.Para(rc, Story.Authors[a] + " — " + Story.AuthorRoles[a] + " (" + Story.ByAuthor(s, a) + "/6)", 23, UIKit.Cream, UIKit.Bold);
                foreach (var e in Story.All)
                {
                    if (e.author != a) continue;
                    if (s.stories[e.index])
                    {
                        var entry = e;
                        var b = UIKit.Button(rc, entry.kind + " · " + entry.title, Style.Ghost, () => OpenStory(entry.index, false), entry.kind == "Ghi âm" ? "recorder" : "scroll");
                        UIKit.Size(b, -1, 60);
                    }
                    else
                    {
                        string hint = s.Diff.objectiveDetail == 0 ? "   <color=#6F8580>(" + e.where + ")</color>" : "";
                        UIKit.Para(rc, "—  chưa tìm thấy" + hint, 20, UIKit.Muted, UIKit.Body);
                    }
                }
            }
        }

        // ================================================================== 3 · Hành trang
        struct Item { public string id, name, picture, icon, desc; public bool owned, used; public float scale; }
        string selItem;

        List<Item> Items(ExpeditionState s)
        {
            var l = new List<Item>();
            l.Add(new Item { id = "journal", name = "Nhật ký khảo sát", picture = "Journal", owned = s.journal,
                desc = "Sổ tay của Lê Hạnh, giờ là của bạn: mục tiêu, từ điển chữ Aster, bản dập, ghi chép của đoàn và bản đồ Mai vẽ dở." });
            string bat = s.Diff.batterySeconds > 0f ? "Pin còn " + Mathf.RoundToInt(Rules.BatteryFraction(s) * 100f) + "%. Giữ R (chuột phải, LB hoặc nút tay quay) để quay sạc dynamo." : "Ở chế độ Khám phá đèn không hết pin.";
            l.Add(new Item { id = "flashlight", name = "Đèn pin dynamo", picture = "Flashlight", owned = s.flashlight, desc = "Đèn pin của đoàn khảo sát. " + bat });
            l.Add(new Item { id = "rubkit", name = "Giấy dập và than", picture = "RubKit", owned = s.rubKit,
                desc = "Đặt giấy lên dòng chữ khắc rồi xoa than: nét chữ in lên giấy và được chép vào nhật ký (Ghi chép › Bản dập)." });
            l.Add(new Item { id = "disc", name = "Đĩa đá cổ", picture = "Disc", owned = s.disc, used = s.clue,
                desc = s.clue ? "Mặt sau đĩa đã được chép vào nhật ký. Có thể soi lại bất cứ lúc nào."
                              : "Mặt trước khắc ngôi sao Aster tám cánh. Mặt sau mòn gần hết — chỉ ánh sáng thật nghiêng, lướt sát mặt đá, mới làm nét khắc hiện ra." });
            l.Add(new Item { id = "handle", name = "Tay van đồng", picture = "Handle", owned = s.handle, used = s.handleInstalled,
                desc = s.handleInstalled ? "Đã lắp trên trục vuông của bệ van cạnh bể nguồn." : "Tay quay bằng đồng có lỗ vuông ở giữa, vừa với trục trên bệ van cạnh bể nguồn." });
            l.Add(new Item { id = "starrule", name = "Thước sao", picture = "StarRule", owned = s.starRule,
                desc = "Thước đồng chia tám vạch. Trên đài thiên văn, nó đọc được phương vị và độ cao của một chòm sao bằng số Aster." });
            l.Add(new Item { id = "focus", name = "Thấu kính hội tụ", picture = "LensFocus", owned = s.focusLens, used = s.lens == 1,
                desc = "Của Đinh Vũ: gom ánh đèn thành chùm hẹp và mạnh. Giữ chùm vào đá nhớ sáng hay mắt đồng vài giây để nó \"nhớ\" ánh sáng." });
            l.Add(new Item { id = "uv", name = "Thấu kính tím", picture = "LensUV", owned = s.uvLens, used = s.lens == 2,
                desc = "Trong ba lô của Mai: làm lộ mực huỳnh quang của người Aster và những dấu sơn Mai để lại." });
            for (int g = 0; g < Puzzle.GearCount; g++)
            {
                int socket = s.SocketOf(g);
                int teeth = Puzzle.GearTeeth[g];
                l.Add(new Item { id = "gear" + g, name = "Bánh răng " + Lexicon.OctalText(teeth), picture = "GearT" + teeth,
                    owned = s.gearsHave[g], used = socket >= 0, scale = Mathf.Lerp(0.62f, 1f, (teeth - 12f) / 20f),
                    desc = "Mặt bánh khắc số Aster " + Lexicon.OctalText(teeth) + " — tức " + teeth + " răng. " + (socket >= 0 ? "Đang lắp ở " + Puzzle.SocketNames[socket] + "." : "Đang ở trong túi.") });
            }
            int halves = (s.sealHalves[0] ? 1 : 0) + (s.sealHalves[1] ? 1 : 0);
            l.Add(new Item { id = "seal", name = halves == 2 ? "Con dấu ngọc" : "Nửa con dấu ngọc", picture = "SealHalf", owned = halves > 0, used = halves == 2,
                desc = halves == 2 ? "Hai nửa khớp vào nhau: con dấu của người giữ đền." : "Một nửa con dấu ngọc. Nửa kia nằm đâu đó trong khu di tích." });
            if (s.tablets && !s.tabletDoorOpen)
                l.Add(new Item { id = "tablets", name = "Sáu phiến đá", picture = "Tablets", owned = true,
                    desc = "Đoàn khảo sát tháo chúng khỏi cánh cửa cạnh trại cuối để chép. Năm khe trên cửa đợi năm phiến; một phiến là phiến thừa." });
            return l;
        }

        void FillSatchel()
        {
            var s = S;
            var page = jPages[3];
            UIKit.Clear(page);
            var items = Items(s);
            if (selItem == null || !items.Exists(x => x.id == selItem)) selItem = items[0].id;
            // grid
            var gridRt = UIKit.Rect("Items", page);
            gridRt.anchorMin = new Vector2(0f, 0f);
            gridRt.anchorMax = new Vector2(0.56f, 1f);
            gridRt.offsetMin = new Vector2(0f, 190f);
            gridRt.offsetMax = Vector2.zero;
            var grid = gridRt.gameObject.AddComponent<GridLayoutGroup>();
            grid.cellSize = new Vector2(140, 140);
            grid.spacing = new Vector2(14, 14);
            grid.childAlignment = TextAnchor.UpperLeft;
            foreach (var it in items)
            {
                var item = it;
                var slot = UIKit.Img(gridRt, item.id == selItem ? "ui_slot_selected" : "ui_slot", Color.white, "Slot " + it.id);
                slot.raycastTarget = true;
                var b = slot.gameObject.AddComponent<Button>();
                b.targetGraphic = slot;
                b.onClick.AddListener(() => { selItem = item.id; game.Sound.UI("ui_select"); FillSatchel(); Reselect(jPages[3], "Slot " + item.id); });
                var ic = ItemPicture(slot.transform, it, it.owned ? Color.white : new Color(0.13f, 0.1f, 0.07f, 0.9f));
                UIKit.Stretch(ic.rectTransform, 16, 16, 16, 16);
                if (it.scale > 0f) ic.rectTransform.localScale = Vector3.one * it.scale;
                if (it.used && it.owned)
                {
                    var badge = UIKit.Img(slot.transform, "ui_check_badge", Color.white, "Used");
                    UIKit.Place(badge.rectTransform, new Vector2(1, 1), new Vector2(-6, -6), new Vector2(38, 38));
                }
            }
            // detail card
            var det = UIKit.Img(page, "ui_card", Color.white, "Detail").rectTransform;
            det.anchorMin = new Vector2(0.58f, 0f);
            det.anchorMax = new Vector2(1f, 1f);
            det.offsetMin = new Vector2(0f, 190f);
            det.offsetMax = Vector2.zero;
            var f = items.Find(x => x.id == selItem);
            var pic = ItemPicture(det, f, f.owned ? Color.white : new Color(0.13f, 0.1f, 0.07f, 0.9f));
            UIKit.Place(pic.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -20), new Vector2(200, 200));
            if (f.scale > 0f) pic.rectTransform.localScale = Vector3.one * f.scale;
            var nm = UIKit.Label(det, f.owned ? f.name : "Chưa tìm thấy", 34, f.owned ? UIKit.GoldText : UIKit.Muted, TextAnchor.UpperCenter, UIKit.Title, "Name");
            TopBand(nm.rectTransform, 228f, 50f, 30f, 30f);
            var nf = nm.gameObject.AddComponent<FitOneLine>();
            nf.Max = 34;
            nf.Min = 22;
            var actions = UIKit.Rect("Actions", det);
            actions.anchorMin = new Vector2(0f, 0f);
            actions.anchorMax = new Vector2(1f, 0f);
            actions.pivot = new Vector2(0.5f, 0f);
            actions.offsetMin = new Vector2(30f, 24f);
            actions.offsetMax = new Vector2(-30f, 24f + 72f);
            UIKit.HList(actions, 10).childForceExpandWidth = true;
            int nAct = 0;
            if (f.owned)
            {
                if (f.id == "disc")
                {
                    string label = ArHost.PhonePossible && !ArHost.PreferDesk ? "Soi mặt sau bằng AR" : "Soi trên bàn khảo cổ";
                    UIKit.Button(actions, label, Style.Primary, () => { CloseAll(); game.Ar.Open(1, 0); }, ArHost.PhonePossible && !ArHost.PreferDesk ? "phone_ar" : "desk");
                    nAct++;
                }
                else if (f.id == "flashlight")
                {
                    UIKit.Button(actions, s.torchOn ? "Tắt đèn" : "Bật đèn", Style.Primary, () => { game.ToggleTorch(); FillSatchel(); }, "flashlight");
                    nAct++;
                }
                else if ((f.id == "focus" || f.id == "uv") && s.flashlight)
                {
                    int want = f.id == "focus" ? 1 : 2;
                    bool on = s.lens == want;
                    UIKit.Button(actions, on ? "Tháo thấu kính" : "Gắn vào đèn pin", on ? Style.Secondary : Style.Primary, () => { game.SetLens(on ? 0 : want); FillSatchel(); }, f.icon);
                    nAct++;
                }
                else if (f.id == "journal")
                {
                    UIKit.Button(actions, "Mở mục tiêu", Style.Primary, () => ShowJTab(0), "tab_quest");
                    nAct++;
                }
            }
            UIKit.CompactRow(actions, 240f);
            var ds = UIKit.Label(det, f.owned ? f.desc : "Vật này chưa có trong túi. Nhật ký và gợi ý có thể giúp định hướng.", 24, f.owned ? UIKit.Cream : UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Desc");
            ds.rectTransform.anchorMin = new Vector2(0f, 0f);
            ds.rectTransform.anchorMax = new Vector2(1f, 1f);
            ds.rectTransform.offsetMin = new Vector2(34f, nAct > 0 ? 110f : 24f);
            ds.rectTransform.offsetMax = new Vector2(-34f, -290f);
            ds.verticalOverflow = VerticalWrapMode.Truncate;
            ds.resizeTextForBestFit = true;
            ds.resizeTextMaxSize = 24;
            ds.resizeTextMinSize = 17;
            ds.lineSpacing = 1.2f;

            // artefacts strip
            var art = UIKit.Img(page, "ui_card", Color.white, "Artefacts").rectTransform;
            art.anchorMin = new Vector2(0f, 0f);
            art.anchorMax = new Vector2(1f, 0f);
            art.pivot = new Vector2(0.5f, 0f);
            art.offsetMin = Vector2.zero;
            art.offsetMax = new Vector2(0f, 174f);
            var at = UIKit.Label(art, "Cổ vật · " + s.ArtifactsFound + "/" + Puzzle.Artifacts, 24, UIKit.GoldText, TextAnchor.UpperLeft, UIKit.Bold, "Title");
            TopBand(at.rectTransform, 14f, 34f, 26f, 380f);
            var row = UIKit.Rect("Row", art);
            row.anchorMin = new Vector2(0f, 0f);
            row.anchorMax = new Vector2(1f, 1f);
            row.offsetMin = new Vector2(26f, 16f);
            row.offsetMax = new Vector2(-380f, -54f);
            UIKit.HList(row, 8).childForceExpandWidth = true;
            artTip = UIKit.Label(art, "", 20, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Tip");
            TopBand(artTip.rectTransform, 18f, 30f, 260f, 380f);
            for (int k = 0; k < Puzzle.Artifacts; k++)
            {
                int kk = k;
                bool have = s.artifacts[k];
                var slot = UIKit.Img(row, "ui_slot", Color.white, "Artefact " + k);
                slot.raycastTarget = true;
                var ic = UIKit.Img(slot.transform, "find_fragment", have ? UIKit.GoldText : new Color(1, 1, 1, 0.08f), "Icon");
                ic.preserveAspect = true;
                UIKit.Stretch(ic.rectTransform, 14, 14, 14, 14);
                var b = slot.gameObject.AddComponent<Button>();
                b.targetGraphic = slot;
                b.onClick.AddListener(() => artTip.text = S.artifacts[kk] ? Puzzle.ArtifactNames[kk] : "Chưa tìm thấy");
            }
            var show = UIKit.Button(art, "Tủ trưng bày", Style.Secondary, () => { CloseAll(); game.Ar.Open(6, 0); }, "ar_card");
            UIKit.Place((RectTransform)show.transform, new Vector2(1, 0.5f), new Vector2(-26, 0), new Vector2(330, 84));
            UIKit.Compact(show, 220f);
            show.interactable = s.ArtifactsFound > 0 || s.disc;
        }

        Text artTip;

        Image ItemPicture(Transform parent, Item it, Color c)
        {
            if (it.picture != null) return UIKit.ItemImg(parent, it.picture, c, "Picture");
            var img = UIKit.Img(parent, it.icon, it.owned ? UIKit.Cream : c, "Picture");
            img.preserveAspect = true;
            return img;
        }

        // ================================================================== 4 · Bản đồ
        RectTransform mapFrame, mapArea, mapFog, mapMarkers, mapLegend;
        RawImage mapImage;
        Image playerMarker;
        Text mapTitle, mapInfo;
        Button mapToggle;
        bool mapUnder;
        Image[] fogCells;
        float[] fogAlpha;
        Texture2D mapSurface, mapCistern;

        void BuildMapPage()
        {
            var page = jPages[4];
            var paper = UIKit.Img(page, "ui_paper", Color.white, "Paper");
            UIKit.Stretch(paper.rectTransform);
            mapFrame = UIKit.Rect("Frame", paper.transform);
            mapFrame.anchorMin = new Vector2(0f, 0f);
            mapFrame.anchorMax = new Vector2(0.72f, 1f);
            mapFrame.offsetMin = new Vector2(40f, 34f);
            mapFrame.offsetMax = new Vector2(-10f, -34f);
            var areaGo = UIKit.Rect("Map", mapFrame);
            mapArea = areaGo;
            var fit = areaGo.gameObject.AddComponent<AspectRatioFitter>();
            fit.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
            fit.aspectRatio = Guide.MapW / (float)Guide.MapH;
            mapImage = areaGo.gameObject.AddComponent<RawImage>();
            mapImage.color = Color.white;
            mapImage.raycastTarget = false;
            mapFog = UIKit.Rect("Fog", areaGo);
            UIKit.Stretch(mapFog);
            mapMarkers = UIKit.Rect("Markers", areaGo);
            UIKit.Stretch(mapMarkers);
            // an inked frame line around the sheet
            for (int e = 0; e < 4; e++)
            {
                var line = UIKit.Img(areaGo, null, new Color(0.3f, 0.2f, 0.1f, 0.7f), "Edge" + e);
                var r = line.rectTransform;
                r.anchorMin = new Vector2(e == 1 ? 1f : 0f, e == 3 ? 1f : 0f);
                r.anchorMax = new Vector2(e == 0 ? 0f : 1f, e == 2 ? 0f : 1f);
                r.pivot = new Vector2(e == 1 ? 0f : 1f, e == 3 ? 0f : 1f);
                if (e >= 2) r.pivot = new Vector2(0.5f, e == 2 ? 1f : 0f);
                else r.pivot = new Vector2(e == 0 ? 1f : 0f, 0.5f);
                r.sizeDelta = e < 2 ? new Vector2(4f, 8f) : new Vector2(8f, 4f);
                r.anchoredPosition = Vector2.zero;
            }
            mapLegend = UIKit.Rect("Legend", paper.transform);
            mapLegend.anchorMin = new Vector2(0.72f, 0f);
            mapLegend.anchorMax = new Vector2(1f, 1f);
            mapLegend.offsetMin = new Vector2(16f, 34f);
            mapLegend.offsetMax = new Vector2(-40f, -34f);
            var lv = UIKit.VList(mapLegend, 12);
            lv.childForceExpandHeight = false;
            mapTitle = UIKit.Para(mapLegend, "", 34, UIKit.Ink, UIKit.Title);
            mapInfo = UIKit.Para(mapLegend, "", 22, InkSoft, UIKit.Body);
            mapToggle = UIKit.Button(mapLegend, "Xem hầm bể chứa", Style.Secondary, () => { mapUnder = !mapUnder; FillMap(); }, "map");
            UIKit.Size(mapToggle, -1, 72);
            // AR-0: the survey team's 3D site model on a real table (or the virtual desk), with the next goal marked
            var model = UIKit.Button(mapLegend, "Mô hình khu di tích (AR)", Style.Primary, () => { CloseAll(); game.Ar.Open(7, 0); }, "ar_card");
            UIKit.Size(model, -1, 72);
            mapSurface = Resources.Load<Texture2D>("UI/Map/MapSurface");
            mapCistern = Resources.Load<Texture2D>("UI/Map/MapCistern");
        }

        void FillMap()
        {
            var s = S;
            if (!s.poolDrained) mapUnder = false;
            int w = mapUnder ? Guide.CisternW : Guide.MapW, h = mapUnder ? Guide.CisternH : Guide.MapH;
            mapArea.GetComponent<AspectRatioFitter>().aspectRatio = w / (float)h;
            var tex = mapUnder ? mapCistern : mapSurface;
            mapImage.texture = tex;
            mapImage.color = tex != null ? Color.white : new Color(0.86f, 0.78f, 0.62f, 1f);
            // fog cells
            UIKit.Clear(mapFog);
            int n = w * h, off = mapUnder ? Guide.MapW * Guide.MapH : 0;
            fogCells = new Image[n];
            fogAlpha = new float[n];
            var fogColor = new Color(0.86f, 0.79f, 0.64f, 1f);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    int i = y * w + x;
                    var c = UIKit.Img(mapFog, null, fogColor, "C" + i);
                    // cells overlap a little and the fog edge is soft so the unexplored parchment reads as hand shading
                    c.rectTransform.anchorMin = new Vector2((x - 0.08f) / w, (y - 0.08f) / h);
                    c.rectTransform.anchorMax = new Vector2((x + 1.08f) / w, (y + 1.08f) / h);
                    c.rectTransform.offsetMin = c.rectTransform.offsetMax = Vector2.zero;
                    bool seen = s.mapSeen[off + i];
                    fogAlpha[i] = seen ? 0f : 0.94f;
                    c.color = new Color(fogColor.r, fogColor.g, fogColor.b, fogAlpha[i]);
                    fogCells[i] = c;
                }
            // markers
            UIKit.Clear(mapMarkers);
            playerMarker = null;
            var rig = game.Rig;
            if (rig != null)
            {
                for (int k = 0; k < Puzzle.Shrines; k++)
                {
                    if (k >= Puzzle.BaseShrines && !s.newGamePlus) continue;
                    string node = "I_Shrine" + k + "_0";
                    if (!rig.Has(node)) continue;
                    Vector3 b = rig.BlenderPoint(rig.Pos(node));
                    bool under = b.z < -1.6f;
                    if (under != mapUnder) continue;
                    int cell = Guide.MapIndex(b.x, b.y, under);
                    if (cell < 0 || !s.mapSeen[cell]) continue;
                    Marker("marker_shrine", b, s.shrineDone[k] ? UIKit.Hex("A0702A") : UIKit.Hex("4A3A28"), 36f);
                }
                if (s.Diff.objectiveDetail == 0)
                {
                    string target = ObjectiveNode(s);
                    if (target != null && rig.Has(target))
                    {
                        Vector3 b = rig.BlenderPoint(rig.Pos(target));
                        if ((b.z < -1.6f) == mapUnder) Marker("marker_flag", b, UIKit.Hex("A8402A"), 44f);
                    }
                }
                if (game.Player != null)
                {
                    Vector3 p = rig.BlenderPoint(game.Player.Feet);
                    if ((p.z < -1.6f) == mapUnder)
                    {
                        playerMarker = Marker("marker_player", p, UIKit.Hex("1E4D52"), 46f);
                        if (playerMarker != null)
                            playerMarker.rectTransform.localEulerAngles = new Vector3(0f, 0f, -rig.Heading(game.Player.Cam.transform.forward));
                    }
                }
            }
            mapTitle.text = mapUnder ? "Hầm bể chứa" : "Khu di tích Aster";
            mapInfo.text = "Bản đồ Mai vẽ dở: đi tới đâu, nét vẽ hiện tới đó.\n\nĐã vẽ " + Mathf.RoundToInt(Guide.MapExplored(s) * 100f) + "%" +
                           "\n\n<color=#1E4D52>▲</color> Vị trí của bạn\n<color=#A0702A>◆</color> Điện thử thách đã giải\n<color=#4A3A28>◆</color> Điện thử thách chưa giải" +
                           (s.Diff.objectiveDetail == 0 ? "\n<color=#A8402A>⚑</color> Mục tiêu hiện tại" : "") +
                           "\n\nĐiểm lưu: " + Guide.CheckpointNames[Mathf.Clamp(s.checkpoint, 0, ExpeditionState.MaxCheckpoint)];
            mapToggle.gameObject.SetActive(s.poolDrained);
            UIKit.SetLabel(mapToggle, mapUnder ? "Xem mặt đất" : "Xem hầm bể chứa");
        }

        Image Marker(string sprite, Vector3 blender, Color c, float size)
        {
            Vector2 uv;
            if (mapUnder) uv = new Vector2((blender.x - Guide.CisternX0) / (Guide.CisternW * Guide.CisternCell), (blender.y - Guide.CisternY0) / (Guide.CisternH * Guide.CisternCell));
            else uv = new Vector2((blender.x - Guide.MapX0) / (Guide.MapW * Guide.MapCell), (blender.y - Guide.MapY0) / (Guide.MapH * Guide.MapCell));
            if (uv.x < 0f || uv.y < 0f || uv.x > 1f || uv.y > 1f) return null;
            var m = UIKit.Img(mapMarkers, sprite, c, sprite);
            m.preserveAspect = true;
            m.rectTransform.anchorMin = m.rectTransform.anchorMax = uv;
            m.rectTransform.pivot = new Vector2(0.5f, 0.5f);
            m.rectTransform.anchoredPosition = Vector2.zero;
            m.rectTransform.sizeDelta = new Vector2(size, size);
            return m;
        }

        /// <summary>Where the current task happens (Khám phá shows it on the map).</summary>
        static string ObjectiveNode(ExpeditionState s)
        {
            switch (Guide.CurrentStage(s))
            {
                case Stage.Camp: return !s.journal ? "I_Journal" : !s.flashlight ? "I_Flashlight" : "I_RubKit";
                case Stage.RubBoard: return "I_Ins_rub_board";
                case Stage.Disc: return "I_Disc";
                case Stage.Gate: return "I_GateLever";
                case Stage.Light: return s.shutterOpen ? "I_Mirror0" : "I_ShutterLever";
                case Stage.Handle: return "I_Handle";
                case Stage.Valve: return "I_Valve";
                case Stage.Network: return "I_Turn2";
                case Stage.Gears: return "I_Socket0";
                case Stage.Machine: return "I_MachineLever";
                case Stage.Diorama: return "I_Diorama";
                case Stage.MainValves: return "I_FinalValve1";
                case Stage.Torch: return "I_Flashlight";
                case Stage.Drawer: return "I_Drawer";
                case Stage.Lumen: return "I_Lumen0";
                case Stage.Forest: return "I_Ins_forest_route";
                case Stage.UvLens: return "I_Backpack";
                case Stage.FallGate: return "I_FallGate";
                case Stage.Eyes: return "I_Eye0";
                case Stage.Observatory: return s.skyRead ? "I_Armillary0" : "I_SkyAr";
                case Stage.Ring: return "I_Ring3";
                case Stage.Cistern: return "I_Recorder";
                case Stage.Tablets: return s.tablets ? "I_TabletDoor" : "I_TabletCrate";
                case Stage.Rest: return "I_Bedroll";
                case Stage.Dig: return "I_DigSite";
                case Stage.Stele: return "I_Stele";
                case Stage.Ritual: return "I_DawnMirror1";
                case Stage.Sluice: return "I_ForestSluice";
                default: return null;
            }
        }

        /// <summary>New cells were drawn while walking: the open map fades their fog away.</summary>
        public void MapChanged()
        {
            if (journal == null || !journal.activeSelf || jTab != 4 || fogCells == null) return;
            int off = mapUnder ? Guide.MapW * Guide.MapH : 0;
            for (int i = 0; i < fogCells.Length; i++) if (S.mapSeen[off + i]) fogAlpha[i] = 0f;
        }

        void MapUpdate(float dt)
        {
            if (fogCells == null) return;
            for (int i = 0; i < fogCells.Length; i++)
            {
                var c = fogCells[i].color;
                if (Mathf.Abs(c.a - fogAlpha[i]) > 0.001f) { c.a = Mathf.MoveTowards(c.a, fogAlpha[i], dt * 1.5f); fogCells[i].color = c; }
            }
            if (playerMarker != null)
            {
                float p = 1f + 0.12f * Mathf.Sin(Time.unscaledTime * 4f);
                playerMarker.rectTransform.localScale = new Vector3(p, p, 1f);
            }
        }
    }
}
