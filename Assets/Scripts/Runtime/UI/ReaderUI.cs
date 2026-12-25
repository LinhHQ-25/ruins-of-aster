// Ruins of Aster — reading screens: a page of the survey team (paper, recording or sketch), a rubbing of an inscription
// (charcoal glyphs revealed one by one, with the player's provisional translation) and the three-tier hint card.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.UI;

namespace Aster
{
    public partial class ExpeditionUI
    {
        // ================================================================== story page
        GameObject storyScreen;
        RectTransform storyBox, storyBodyCol;
        Text storyKind, storyTitle, storyBody, storyFoot;
        Image storyIcon;

        void BuildReaders()
        {
            storyScreen = MakeScreen("Story Page", new Vector2(1180, 920), out storyBox, true, false);
            var bg = storyBox.GetComponent<Image>();
            bg.sprite = UIKit.S("ui_paper");
            bg.type = Image.Type.Sliced;
            storyIcon = UIKit.Img(storyBox, "scroll", InkBrown, "Icon");
            UIKit.Place(storyIcon.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -42), new Vector2(54, 54));
            storyKind = UIKit.Label(storyBox, "", 22, InkSoft, TextAnchor.MiddleCenter, UIKit.Bold, "Kind");
            UIKit.Place(storyKind.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -104), new Vector2(980, 34));
            storyTitle = UIKit.Label(storyBox, "", 44, UIKit.Ink, TextAnchor.MiddleCenter, UIKit.Title, "Title");
            UIKit.Place(storyTitle.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -146), new Vector2(980, 64));
            var tf = storyTitle.gameObject.AddComponent<FitOneLine>();
            tf.Max = 44;
            tf.Min = 28;
            var area = UIKit.Rect("Text", storyBox);
            UIKit.Stretch(area, 110, 190, 110, 230);
            storyBodyCol = UIKit.Scroll(area, 14);
            storyBody = UIKit.Para(storyBodyCol, "", 29, UIKit.Ink, UIKit.Body);
            storyBody.lineSpacing = 1.32f;
            storyFoot = UIKit.Para(storyBodyCol, "", 23, InkBrown, UIKit.Body);
            var close = UIKit.Button(storyBox, "Cất vào nhật ký", Style.Primary, Pop, "check");
            UIKit.Place((RectTransform)close.transform, new Vector2(0.5f, 0), new Vector2(0, 58), new Vector2(420, 84));
            UIKit.Compact(close, 240f);

            BuildRubbing();
        }

        /// <summary>One of the 18 pages of the survey team (first = just found: the page settles in, words learned are listed).</summary>
        public void OpenStory(int k, bool first)
        {
            if (k < 0 || k >= Story.Count) return;
            var e = Story.All[k];
            storyKind.text = (e.kind + " · " + Story.Authors[e.author] + ", " + Story.AuthorRoles[e.author]).ToUpperInvariant();
            storyTitle.text = e.title;
            storyBody.text = e.text;
            storyIcon.sprite = UIKit.S(e.kind == "Ghi âm" ? "recorder" : e.kind.StartsWith("Phác") || e.kind == "Sổ phác họa" ? "eye" : e.kind == "Dấu sơn" ? "lens_uv" : e.kind == "Bản vẽ" ? "gear" : "scroll");
            string foot = "";
            if (e.teaches != null && e.teaches.Length > 0)
            {
                var w = new List<string>();
                foreach (int t in e.teaches) w.Add(Lexicon.WordNames[t]);
                foot = "Nghĩa mới trong ngân hàng từ điển: " + string.Join(", ", w.ToArray()) + ".";
            }
            if (first) foot += (foot.Length > 0 ? "\n" : "") + "Trang " + S.StoriesFound + "/" + Story.Count + " · đã lưu vào Nhật ký › Ghi chép.";
            storyFoot.text = foot;
            storyFoot.gameObject.SetActive(foot.Length > 0);
            storyBodyCol.anchoredPosition = Vector2.zero;
            Push(storyScreen);
            FadeIn.Play(storyBodyCol, first ? 0.7f : 0.25f, first ? 14f : 0f);
            game.Sound.UI("page_turn");
        }

        // ================================================================== rubbing
        GameObject rubScreen;
        RectTransform rubBox, rubGlyphs, rubCol;
        Text rubTitle, rubWhere, rubTranslation, rubNote;
        Button rubDict;
        int rubIndex = -1;

        void BuildRubbing()
        {
            rubScreen = MakeScreen("Rubbing", new Vector2(1320, 900), out rubBox, true, false);
            var bg = rubBox.GetComponent<Image>();
            bg.sprite = UIKit.S("ui_paper");
            bg.type = Image.Type.Sliced;
            rubTitle = UIKit.Label(rubBox, "", 40, UIKit.Ink, TextAnchor.MiddleCenter, UIKit.Title, "Title");
            UIKit.Place(rubTitle.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -58), new Vector2(1120, 60));
            var tf = rubTitle.gameObject.AddComponent<FitOneLine>();
            tf.Max = 40;
            tf.Min = 26;
            rubWhere = UIKit.Label(rubBox, "", 22, InkSoft, TextAnchor.MiddleCenter, UIKit.Body, "Where");
            UIKit.Place(rubWhere.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -112), new Vector2(1120, 34));
            // the charcoal sheet
            var sheet = UIKit.Img(rubBox, null, new Color(0.24f, 0.2f, 0.16f, 0.07f), "Sheet");
            sheet.rectTransform.anchorMin = new Vector2(0f, 1f);
            sheet.rectTransform.anchorMax = new Vector2(1f, 1f);
            sheet.rectTransform.pivot = new Vector2(0.5f, 1f);
            sheet.rectTransform.offsetMin = new Vector2(100f, -470f);
            sheet.rectTransform.offsetMax = new Vector2(-100f, -164f);
            rubGlyphs = UIKit.Rect("Glyphs", sheet.transform);
            UIKit.Stretch(rubGlyphs, 30, 24, 30, 24);
            var area = UIKit.Rect("Text", rubBox);
            area.anchorMin = new Vector2(0f, 0f);
            area.anchorMax = new Vector2(1f, 1f);
            area.offsetMin = new Vector2(110f, 160f);
            area.offsetMax = new Vector2(-110f, -490f);
            rubCol = UIKit.Scroll(area, 10);
            UIKit.Para(rubCol, "Bạn đọc được", 24, InkBrown, UIKit.Bold);
            rubTranslation = UIKit.Para(rubCol, "", 30, UIKit.Ink, UIKit.Body);
            rubTranslation.lineSpacing = 1.25f;
            rubNote = UIKit.Para(rubCol, "", 22, InkSoft, UIKit.Body);
            var row = UIKit.Rect("Row", rubBox);
            UIKit.Place(row, new Vector2(0.5f, 0), new Vector2(0, 52), new Vector2(900, 84));
            UIKit.HList(row, 24).childForceExpandWidth = true;
            rubDict = UIKit.Button(row, "Mở từ điển", Style.Secondary, () => { int k = rubIndex; Pop(); OpenDictionaryFor(k); }, "tab_dict");
            UIKit.Size(rubDict, 400, 84);
            UIKit.Size(UIKit.Button(row, "Cất bản dập", Style.Primary, Pop, "check"), 400, 84);
            UIKit.CompactRow(row, 220f);
        }

        /// <summary>A rubbing of inscription k (index in Lexicon.All). First time: the glyphs come up under the charcoal.</summary>
        public void OpenRubbing(int k, bool first)
        {
            if (k < 0 || k >= Lexicon.All.Count) return;
            var s = S;
            var ins = Lexicon.All[k];
            rubIndex = k;
            rubTitle.text = ins.title;
            string ink = ins.ink == Ink.Uv ? "mực huỳnh quang, chép dưới đèn tím" : ins.ink == Ink.Reflection ? "bóng chữ trên mặt nước, đọc ngược" :
                         ins.ink == Ink.Paper ? "bảng dập của đoàn khảo sát" : ins.ink == Ink.Ar ? "chép bằng ống kính" : "chữ khắc đá";
            rubWhere.text = ins.where + "  ·  " + ink;
            UIKit.Clear(rubGlyphs);
            var text = ins.text(s);
            float size = text.Count <= 10 ? 70f : text.Count <= 16 ? 58f : 48f;
            var imgs = new List<RawImage>();
            var line = GlyphUI.GlossLine(rubGlyphs, s, text, new Color(0.17f, 0.13f, 0.1f, 0.92f), size, 12f, imgs);
            line.anchorMin = new Vector2(0f, 1f);
            line.anchorMax = new Vector2(1f, 1f);
            line.pivot = new Vector2(0.5f, 1f);
            line.offsetMin = line.offsetMax = Vector2.zero;
            // under each glyph: a soft charcoal smudge so the sheet reads as a rubbing, not a print
            if (first) GlyphReveal.Play(rubGlyphs, imgs, 0.06f);
            int unknown;
            string tr = Lexicon.Translate(s, ins.text(s), out unknown);
            rubTranslation.text = "Đọc liền: " + tr;
            string note = unknown > 0 ? unknown + " ký tự chưa gán nghĩa (▢). Mở từ điển để thử nghĩa cho từng ký tự." : "";
            int unsure = Lexicon.UnknownWords(s, ins.id) - unknown;
            if (unsure > 0) note += (note.Length > 0 ? "\n" : "") + "Có " + unsure + " chữ chưa chắc đúng (nhóm của chúng chưa khóa).";
            if (first && ins.teaches != null && ins.teaches.Length > 0)
            {
                var w = new List<string>();
                foreach (int t in ins.teaches) w.Add(Lexicon.WordNames[t]);
                note += (note.Length > 0 ? "\n" : "") + (Lexicon.AutoLevel(s) > 0 ? "Đã ghi vào từ điển: " : "Nghĩa mới trong ngân hàng từ điển: ") + string.Join(", ", w.ToArray()) + ".";
            }
            if (note.Length == 0) note = "Mọi chữ trong dòng này đều đã chắc nghĩa.";
            if (ins.note != null) note += "\n" + ins.note(s);
            rubNote.text = note;
            rubDict.gameObject.SetActive(s.journal);
            rubCol.anchoredPosition = Vector2.zero;
            Push(rubScreen);
            FadeIn.Play(rubCol, first ? 0.6f : 0.2f, first ? 10f : 0f);
            if (first) game.Sound.Play("rubbing", 0.7f);
        }

        // ================================================================== hints
        GameObject hint;
        Text hintTitle, hintBody, hintFoot;
        Button hintMore;
        RectTransform hintTiers;

        void BuildHint()
        {
            RectTransform box;
            hint = MakeScreen("Hint", new Vector2(1140, 640), out box);
            hintTitle = Heading(box, "Gợi ý");
            CloseButton(box, Pop);
            hintTiers = UIKit.Rect("Tiers", box);
            UIKit.Place(hintTiers, new Vector2(0.5f, 1), new Vector2(0, -116), new Vector2(360, 26));
            UIKit.HList(hintTiers, 14).childForceExpandHeight = false;
            for (int i = 0; i < 3; i++) UIKit.Size(UIKit.Img(hintTiers, "ui_progress_pip", new Color(1, 1, 1, 0.3f), "Tier" + i), 22, 22);
            hintBody = UIKit.Label(box, "", 31, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Body");
            UIKit.Stretch(hintBody.rectTransform, 90, 200, 90, 160);
            hintBody.lineSpacing = 1.25f;
            hintBody.verticalOverflow = VerticalWrapMode.Truncate;
            hintBody.resizeTextForBestFit = true;
            hintBody.resizeTextMaxSize = 31;
            hintBody.resizeTextMinSize = 20;
            hintFoot = UIKit.Label(box, "", 22, UIKit.Muted, TextAnchor.MiddleCenter, UIKit.Body, "Foot");
            UIKit.Place(hintFoot.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 146), new Vector2(960, 40));
            var row = UIKit.Rect("Row", box);
            UIKit.Place(row, new Vector2(0.5f, 0), new Vector2(0, 40), new Vector2(1060, 86));
            UIKit.HList(row, 24).childForceExpandWidth = true;
            UIKit.Size(UIKit.Button(row, "Đã hiểu", Style.Primary, Pop, "check"), 300, 86);
            hintMore = UIKit.Button(row, "Gợi ý rõ hơn", Style.Secondary, () => game.RequestHint(), "hint");
            UIKit.Size(hintMore, 360, 86);
            // (AI) chapter I: the guiding firefly leads to the place of the current step
            hintFirefly = UIKit.Button(row, "Đom đóm dẫn đường", Style.Secondary, () => { Pop(); if (game.Firefly != null) game.Firefly.Summon(true); }, "star");
            UIKit.Size(hintFirefly, 360, 86);
            UIKit.CompactRow(row, 220f);
        }

        Button hintFirefly;

        public void ShowHint(HintResult h)
        {
            string[] names = { "Gợi ý · Quan sát", "Gợi ý · Nguyên lý", "Gợi ý · Lời giải" };
            int tier = Mathf.Clamp(h.tier, 0, 2);
            hintTitle.text = names[tier];
            hintBody.text = h.text;
            int max = Mathf.Clamp(S.Diff.hintTiers, 1, 3);
            for (int i = 0; i < 3; i++)
            {
                var pip = hintTiers.GetChild(i).GetComponent<Image>();
                pip.gameObject.SetActive(i < max);
                pip.color = i <= tier ? UIKit.GoldText : new Color(1, 1, 1, 0.3f);
            }
            if (h.nextIn < 0f)
            {
                hintMore.gameObject.SetActive(false);
                hintFoot.text = max <= 1 ? "Chế độ Học giả chỉ có gợi ý quan sát." : "Đây là mức gợi ý cao nhất.";
            }
            else if (h.nextIn > 0.5f)
            {
                hintMore.gameObject.SetActive(true);
                hintMore.interactable = false;
                hintFoot.text = "Gợi ý mức tiếp theo mở sau " + Mathf.CeilToInt(h.nextIn / 60f) + " phút khám phá.";
            }
            else
            {
                hintMore.gameObject.SetActive(true);
                hintMore.interactable = true;
                hintFoot.text = tier == 1 ? "Mức tiếp theo sẽ nói thẳng lời giải." : "";
            }
            hintFirefly.gameObject.SetActive(game.Firefly != null && game.Firefly.Offered && !game.Firefly.Visible);
            if (!Top(hint)) Push(hint);
            FadeIn.Play(hintBody, 0.3f, 8f);
            if (h.isNew) game.Sound.UI("page_turn");
        }
    }
}
