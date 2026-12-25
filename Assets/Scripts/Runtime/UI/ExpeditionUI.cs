// Ruins of Aster — every screen of the game, built in code from the generated UI kit (uGUI, legacy Text). Split over
// partial files: ExpeditionUI.cs (canvas, HUD, title menu, pause, settings, help, difficulty, results, fades, captions,
// chapter cards), JournalUI.cs (the five-tab journal: tasks, dictionary, notes, satchel, map), ReaderUI.cs (story pages,
// rubbings, hints) and PickerUI.cs (gate dial, valve, gear and drawer pickers).
// Panels pause the world (Expedition sets timeScale 0), so every animation here runs on unscaled time.
using System;
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace Aster
{
    public partial class ExpeditionUI : MonoBehaviour
    {
        Expedition game;
        Canvas canvas;
        RectTransform root, safe, overlay, aim;
        CanvasGroup aimGroup;
        GameObject hud, touch;
        CanvasGroup hudGroup;
        float hudTarget;
        TouchControls touchUi;
        readonly Stack<GameObject> stack = new Stack<GameObject>();
        Image fade;
        float fadeTarget, fadeSpeed = 2f;
        StoryIntro story;
        GameObject menu, pause, settings, help, confirm, difficulty, results;

        public bool BlocksGameplay { get { return stack.Count > 0 || MenuOpen; } }
        public bool MenuOpen { get { return menu != null && menu.activeSelf; } }
        public bool StoryRunning { get { return story != null && story.Running; } }
        ExpeditionState S { get { return game.State; } }

        // ================================================================== build
        public void Build(Expedition g)
        {
            game = g;
            UIKit.Load();
            UIKit.Click = () => game.Sound.UI("ui_click");
            if (FindFirstObjectByType<EventSystem>() == null)
            {
                var es = new GameObject("EventSystem", typeof(EventSystem), typeof(InputSystemUIInputModule));
                es.transform.SetParent(transform, false);
            }
            var cgo = new GameObject("UI Canvas");
            cgo.layer = 5;
            cgo.transform.SetParent(transform, false);
            canvas = cgo.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 10;
            var scaler = cgo.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = 0.6f;
            cgo.AddComponent<GraphicRaycaster>();
            root = (RectTransform)cgo.transform;
            safe = UIKit.Stretch(UIKit.Rect("Safe Area", root));

            BuildHUD();
            touchUi = TouchControls.Build(safe);
            touch = touchUi.gameObject;
            touch.transform.SetSiblingIndex(0);
            BuildMenu();
            BuildJournal();
            BuildReaders();
            BuildHint();
            BuildPickers();
            BuildPause();
            BuildSettings();
            BuildHelp();
            BuildDifficulty();
            BuildResults();
            BuildConfirm();
            story = StoryIntro.Build(root, game);
            fade = UIKit.Img(root, null, new Color(0.03f, 0.022f, 0.015f, 1f), "Fade");
            UIKit.Stretch(fade.rectTransform);
            fade.raycastTarget = false;
            fadeTarget = 0f;
            BuildOverlay();
        }

        // ================================================================== screen stack
        GameObject MakeScreen(string name, Vector2 size, out RectTransform box, bool dim = true, bool gold = true)
        {
            var go = UIKit.Rect(name, root).gameObject;
            UIKit.Stretch((RectTransform)go.transform);
            if (dim) UIKit.Dim(go.transform);
            box = UIKit.PanelBox(go.transform, size, "Panel", gold);
            go.SetActive(false);
            return go;
        }

        Text Heading(RectTransform box, string text, float y = -46)
        {
            var orn = UIKit.Img(box, "ui_ornament_top", Color.white, "Ornament");
            UIKit.Place(orn.rectTransform, new Vector2(0.5f, 1), new Vector2(0, 34), new Vector2(256, 96));
            var t = UIKit.Label(box, text, 44, UIKit.GoldText, TextAnchor.MiddleCenter, UIKit.Title, "Heading");
            UIKit.Place(t.rectTransform, new Vector2(0.5f, 1), new Vector2(0, y), new Vector2(box.sizeDelta.x - 200, 64));
            var fit = t.gameObject.AddComponent<FitOneLine>();
            fit.Max = 44;
            fit.Min = 28;
            return t;
        }

        void CloseButton(RectTransform box, Action onClose)
        {
            var b = UIKit.Button(box, "", Style.Round, () => onClose(), "close", "Close");
            UIKit.Place((RectTransform)b.transform, new Vector2(1, 1), new Vector2(-22, -22), new Vector2(84, 84));
        }

        void Push(GameObject screen)
        {
            if (stack.Count > 0 && stack.Peek() == screen) return;
            if (stack.Contains(screen))
            {
                var keep = new List<GameObject>(stack);
                keep.Remove(screen);
                keep.Reverse();
                stack.Clear();
                foreach (var k in keep) stack.Push(k);
            }
            ScreenFx.For(screen).Show();
            screen.transform.SetAsLastSibling();
            fade.transform.SetAsLastSibling();
            overlay.SetAsLastSibling();
            stack.Push(screen);
            game.Sound.UI("ui_open");
            SelectFirst(screen);
        }

        void SelectFirst(GameObject screen)
        {
            if (EventSystem.current == null) return;
            var sel = screen.GetComponentInChildren<Selectable>();
            EventSystem.current.SetSelectedGameObject(InputHub.LastWasGamepad && sel != null ? sel.gameObject : null);
        }

        public void Pop()
        {
            if (stack.Count == 0) return;
            var top = stack.Pop();
            ScreenFx.For(top).Hide(false);
            game.Sound.UI("ui_close");
            OnClosed(top);
            if (stack.Count > 0) SelectFirst(stack.Peek());
            else game.OnPanelsClosed();
        }

        public void CloseAll()
        {
            while (stack.Count > 0)
            {
                var top = stack.Pop();
                ScreenFx.For(top).Hide(true);
                OnClosed(top);
            }
            game.OnPanelsClosed();
        }

        void OnClosed(GameObject screen)
        {
            if (screen == journal) JournalClosed();
            if (screen == valve && valvePending >= 0)
            {
                // closed while the needle was still swinging: the chosen notch still counts
                int n = valvePending;
                valvePending = -1;
                game.SetValve(n);
            }
            if (screen == settings) game.Settings.Save();
        }

        bool Top(GameObject g) { return stack.Count > 0 && stack.Peek() == g; }

        /// <summary>Esc / B / Back outside play (title menu): closes the top panel.</summary>
        public void Back()
        {
            if (stack.Count > 0) Pop();
            else if (!MenuOpen && game.Playing) OpenPause();
        }

        // ================================================================== HUD
        RectTransform objCard, pipRow, chipColumn, toastColumn, sparkleLayer, torchCluster;
        Text chapterText, zoneText, objectiveText, promptText, promptKeyText, tipText, batteryText;
        Image objGlow, promptKey, promptHand, crosshair, holdRing, torchIcon, lensIcon, batteryFill, crankIcon;
        const float CrossIdle = 44f, CrossFocus = 54f;
        CanvasGroup promptGroup, tipGroup, objGroup, torchGroup;
        readonly List<Image> pips = new List<Image>();
        int pipChapter = -1;
        string lastObjective;
        float objPulse = 1f, tipUntil, holdShown, crankSpin;

        void BuildHUD()
        {
            hud = UIKit.Rect("HUD", safe).gameObject;
            UIKit.Stretch((RectTransform)hud.transform);
            hudGroup = UIKit.Group(hud.transform);
            hudGroup.blocksRaycasts = false;
            hudGroup.alpha = 0f;
            // the aim layer covers the whole screen, not the safe area: the crosshair must sit on the exact centre of the
            // camera (where the probe ray goes), even on a phone whose notch makes the safe area lopsided
            aim = UIKit.Rect("Aim (screen centre)", root);
            UIKit.Stretch(aim);
            aim.SetAsFirstSibling();
            aimGroup = UIKit.Group(aim);
            aimGroup.blocksRaycasts = false;
            aimGroup.interactable = false;
            aimGroup.alpha = 0f;
            var vig = UIKit.Img(hud.transform, "ui_vignette", new Color(1, 1, 1, 0.55f), "Vignette");
            UIKit.Stretch(vig.rectTransform);
            sparkleLayer = UIKit.Rect("Sparkles", hud.transform);
            UIKit.Stretch(sparkleLayer);

            // objective card (top-left): chapter, zone, task
            var card = UIKit.Img(hud.transform, "ui_objective", Color.white, "Objective");
            objCard = card.rectTransform;
            UIKit.Place(objCard, new Vector2(0, 1), new Vector2(36, -30), new Vector2(690, 168));
            objGroup = UIKit.Group(card);
            objGlow = UIKit.Img(objCard, "ui_glow", new Color(1f, 0.82f, 0.45f, 0f), "Glow");
            UIKit.Stretch(objGlow.rectTransform, -40, -40, -40, -40);
            objGlow.transform.SetAsFirstSibling();
            chapterText = UIKit.Label(objCard, "", 19, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Bold, "Chapter");
            TopBand(chapterText.rectTransform, 18f, 26f, 34f, 26f);
            zoneText = UIKit.Label(objCard, "", 28, UIKit.GoldText, TextAnchor.UpperLeft, UIKit.Title, "Zone");
            TopBand(zoneText.rectTransform, 44f, 38f, 34f, 26f);
            var zf = zoneText.gameObject.AddComponent<FitOneLine>();
            zf.Max = 28;
            zf.Min = 20;
            objectiveText = UIKit.Label(objCard, "", 25, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Body, "Objective Text");
            objectiveText.rectTransform.anchorMin = Vector2.zero;
            objectiveText.rectTransform.anchorMax = Vector2.one;
            objectiveText.rectTransform.offsetMin = new Vector2(34f, 16f);
            objectiveText.rectTransform.offsetMax = new Vector2(-26f, -86f);
            objectiveText.verticalOverflow = VerticalWrapMode.Truncate;
            objectiveText.resizeTextForBestFit = true;
            objectiveText.resizeTextMaxSize = 25;
            objectiveText.resizeTextMinSize = 18;

            // milestone pips of the chapter
            pipRow = UIKit.Rect("Progress", hud.transform);
            UIKit.Place(pipRow, new Vector2(0, 1), new Vector2(60, -208), new Vector2(560, 22));
            var ph = UIKit.HList(pipRow, 8);
            ph.childAlignment = TextAnchor.MiddleLeft;
            ph.childForceExpandHeight = false;

            // flashlight cluster: torch, lens, battery, dynamo
            var tc = UIKit.Img(hud.transform, "ui_toast", Color.white, "Torch");
            torchCluster = tc.rectTransform;
            UIKit.Place(torchCluster, new Vector2(0, 1), new Vector2(40, -246), new Vector2(330, 66));
            torchGroup = UIKit.Group(tc);
            torchGroup.alpha = 0f;
            torchIcon = UIKit.Img(torchCluster, "flashlight", UIKit.Cream, "Torch Icon");
            UIKit.Place(torchIcon.rectTransform, new Vector2(0, 0.5f), new Vector2(18, 0), new Vector2(40, 40));
            lensIcon = UIKit.Img(torchCluster, "lens_white", UIKit.Cream, "Lens Icon");
            UIKit.Place(lensIcon.rectTransform, new Vector2(0, 0.5f), new Vector2(66, 0), new Vector2(36, 36));
            var track = UIKit.Img(torchCluster, null, new Color(1f, 1f, 1f, 0.16f), "Battery Track");
            UIKit.Place(track.rectTransform, new Vector2(0, 0.5f), new Vector2(116, 0), new Vector2(130, 12));
            batteryFill = UIKit.Img(track.rectTransform, null, UIKit.GoldText, "Battery");
            batteryFill.rectTransform.anchorMin = Vector2.zero;
            batteryFill.rectTransform.anchorMax = Vector2.one;
            batteryFill.rectTransform.offsetMin = batteryFill.rectTransform.offsetMax = Vector2.zero;
            batteryText = UIKit.Label(torchCluster, "", 20, UIKit.Muted, TextAnchor.MiddleLeft, UIKit.Bold, "Battery Text");
            UIKit.Place(batteryText.rectTransform, new Vector2(0, 0.5f), new Vector2(254, 0), new Vector2(70, 40));
            crankIcon = UIKit.Img(torchCluster, "crank", UIKit.GoldText, "Crank");
            UIKit.Place(crankIcon.rectTransform, new Vector2(1, 0.5f), new Vector2(-14, 0), new Vector2(34, 34));
            crankIcon.rectTransform.pivot = new Vector2(0.5f, 0.5f);
            crankIcon.enabled = false;

            // top-right buttons
            var bar = UIKit.Rect("Buttons", hud.transform);
            UIKit.Place(bar, new Vector2(1, 1), new Vector2(-30, -26), new Vector2(460, 100));
            UIKit.HList(bar, 14).childAlignment = TextAnchor.MiddleRight;
            UIKit.Size(UIKit.Button(bar, "", Style.Round, () => game.RequestHint(), "hint", "Hint"), 100, 100);
            UIKit.Size(UIKit.Button(bar, "", Style.Round, () => OpenJournal(4), "map", "Map"), 100, 100);
            UIKit.Size(UIKit.Button(bar, "", Style.Round, () => OpenJournal(0), "journal", "Journal"), 100, 100);
            UIKit.Size(UIKit.Button(bar, "", Style.Round, () => OpenPause(), "pause", "Pause"), 100, 100);
            hudButtons = bar;

            // timers and states (ritual, surge, lumen stones, sun) under the buttons
            chipColumn = UIKit.Rect("Chips", hud.transform);
            UIKit.Place(chipColumn, new Vector2(1, 1), new Vector2(-30, -142), new Vector2(470, 400));
            var cv = UIKit.VList(chipColumn, 0);
            cv.childAlignment = TextAnchor.UpperRight;

            // crosshair, hold ring and the interaction prompt
            // four rounded bars around an open centre (white, black outline, shadow); the exact centre of the screen is
            // the point the explorer's probe uses (Explorer.UpdateFocus), so nothing is drawn on it
            crosshair = UIKit.Img(aim, "ui_crosshair", new Color(1, 1, 1, 0.92f), "Crosshair");
            crosshair.raycastTarget = false;
            UIKit.Place(crosshair.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(CrossIdle, CrossIdle));
            holdRing = UIKit.RingImage(aim, UIKit.GoldText, "Hold Ring");
            UIKit.Place(holdRing.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(84, 84));
            var prompt = UIKit.Img(aim, "ui_toast", Color.white, "Prompt");
            prompt.rectTransform.anchorMin = prompt.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
            prompt.rectTransform.pivot = new Vector2(0f, 0.5f);
            prompt.rectTransform.anchoredPosition = new Vector2(40, -4);
            prompt.rectTransform.sizeDelta = new Vector2(420, 72);
            var fit = prompt.gameObject.AddComponent<HorizontalLayoutGroup>();
            fit.padding = new RectOffset(12, 30, 9, 9);
            fit.spacing = 14;
            fit.childAlignment = TextAnchor.MiddleLeft;
            fit.childControlWidth = true;
            fit.childControlHeight = true;
            fit.childForceExpandWidth = false;
            fit.childForceExpandHeight = false;
            var fitter = prompt.gameObject.AddComponent<ContentSizeFitter>();
            fitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
            promptGroup = prompt.gameObject.AddComponent<CanvasGroup>();
            promptGroup.alpha = 0f;
            promptGroup.blocksRaycasts = false;
            promptKey = UIKit.Img(prompt.transform, "ui_button_round", Color.white, "Key");
            UIKit.Size(promptKey, 54, 54);
            promptHand = UIKit.Img(promptKey.transform, "hand", UIKit.Cream, "Hand");
            UIKit.Stretch(promptHand.rectTransform, 11, 11, 11, 11);
            promptKeyText = UIKit.Label(promptKey.transform, "E", 26, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Bold, "KeyText");
            UIKit.Stretch(promptKeyText.rectTransform);
            promptText = UIKit.Label(prompt.transform, "", 28, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Bold, "PromptText");
            promptText.horizontalOverflow = HorizontalWrapMode.Overflow;
            UIKit.Size(promptText, -1, 54);

            // the tutorial tip (bottom centre); toasts live in the overlay so they also show over AR, menus and panels
            var tip = UIKit.Img(hud.transform, "ui_card", Color.white, "Tip");
            UIKit.Place(tip.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 40), new Vector2(900, 92));
            tipGroup = tip.gameObject.AddComponent<CanvasGroup>();
            tipGroup.alpha = 0f;
            tipGroup.blocksRaycasts = false;
            var bulb = UIKit.Img(tip.transform, "hint", UIKit.GoldText, "Icon");
            UIKit.Place(bulb.rectTransform, new Vector2(0, 0.5f), new Vector2(28, 0), new Vector2(44, 44));
            tipText = UIKit.Label(tip.transform, "", 25, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Body, "TipText");
            UIKit.Stretch(tipText.rectTransform, 92, 6, 30, 6);
            tipText.resizeTextForBestFit = true;
            tipText.resizeTextMaxSize = 25;
            tipText.resizeTextMinSize = 18;
            hud.SetActive(false);
        }

        RectTransform hudButtons;

        static void TopBand(RectTransform rt, float top, float height, float left, float right)
        {
            rt.anchorMin = new Vector2(0f, 1f);
            rt.anchorMax = new Vector2(1f, 1f);
            rt.pivot = new Vector2(0.5f, 1f);
            rt.offsetMin = new Vector2(left, -top - height);
            rt.offsetMax = new Vector2(-right, -top);
        }

        /// <summary>The HUD fades in and out (cinematics, panels over it keep it visible but dimmed).</summary>
        public void SetHUDVisible(bool on)
        {
            hudTarget = on ? 1f : 0f;
            if (on && !hud.activeSelf) { hud.SetActive(true); hudGroup.alpha = 0f; }
            bool wantTouch = on && (Application.isMobilePlatform || InputHub.TouchActive);
            if (touch.activeSelf != wantTouch) touch.SetActive(wantTouch);
            if (!on) { InputHub.TouchCrank = false; holdShown = 0f; }
        }

        public void UpdateHUD(ExpeditionState s)
        {
            if (s == null || hud == null) return;
            var st = Guide.CurrentStage(s);
            int detail = s.Diff.objectiveDetail;
            chapterText.text = Guide.ChapterNames[Mathf.Clamp(s.chapter, 1, 4)].ToUpperInvariant() + (s.newGamePlus ? "  ·  LỜI HẸN THỨ HAI" : "");
            zoneText.text = Guide.ZoneTitle(st);
            string obj = null;
            if (detail < 2)
            {
                obj = Guide.Objective(s, detail);
                string prefix = Guide.ZoneTitle(st) + " · ";
                if (obj != null && detail == 1 && obj.StartsWith(prefix)) obj = Upper1(obj.Substring(prefix.Length));
            }
            bool hasObj = !string.IsNullOrEmpty(obj);
            objectiveText.text = hasObj ? obj : "";
            // the card hugs its text: as wide as the longest line (380..690) and one or two task lines high, so a short task
            // ("Mở khe mái") no longer sits in a big empty box
            float textW = Mathf.Max(chapterText.preferredWidth, MeasureAt(zoneText, 28), hasObj ? MeasureAt(objectiveText, 25) : 0f);
            float cardW = Mathf.Clamp(Mathf.Ceil(textW) + 34f + 30f, 380f, 690f);
            bool twoLines = hasObj && MeasureAt(objectiveText, 25) > cardW - 60f;
            float cardH = !hasObj ? 96f : twoLines ? 168f : 134f;
            objCard.sizeDelta = new Vector2(cardW, cardH);
            pipRow.anchoredPosition = new Vector2(60f, -(30f + cardH + 10f));
            torchCluster.anchoredPosition = new Vector2(40f, -(30f + cardH + 48f));
            string key = s.chapter + "|" + zoneText.text + "|" + obj;
            if (lastObjective != null && key != lastObjective && hud.activeInHierarchy)
            {
                objPulse = 0f;
                game.Sound.Play("page_turn", 0.3f, 1.15f);
            }
            lastObjective = key;
            UpdatePips(s);
            touchUi.Refresh(s);
            torchGroup.alpha = s.flashlight ? Mathf.Max(torchGroup.alpha, 0.01f) : 0f;
        }

        /// <summary>One-line width of the label's text at the given font size (the label's own size is restored).</summary>
        static float MeasureAt(Text t, int size)
        {
            int keep = t.fontSize;
            bool fit = t.resizeTextForBestFit;
            t.resizeTextForBestFit = false;
            t.fontSize = size;
            float w = t.preferredWidth;
            t.fontSize = keep;
            t.resizeTextForBestFit = fit;
            return w;
        }

        static string Upper1(string t) { return string.IsNullOrEmpty(t) ? t : char.ToUpper(t[0]) + t.Substring(1); }

        void UpdatePips(ExpeditionState s)
        {
            var list = Milestones.For(s.chapter);
            if (pipChapter != s.chapter || pips.Count != list.Count)
            {
                pipChapter = s.chapter;
                UIKit.Clear(pipRow);
                pips.Clear();
                foreach (var m in list)
                {
                    var p = UIKit.Img(pipRow, "ui_progress_pip", new Color(1, 1, 1, 0.3f), "Pip");
                    UIKit.Size(p, 18, 18);
                    pips.Add(p);
                }
            }
            for (int i = 0; i < pips.Count; i++)
            {
                bool done = list[i].done(s);
                pips[i].color = done ? UIKit.GoldText : new Color(1, 1, 1, 0.28f);
            }
        }

        public void Prompt(string text) { Prompt(text, true); }

        public void Prompt(string text, bool available)
        {
            bool on = !string.IsNullOrEmpty(text);
            if (on)
            {
                promptText.text = text.StartsWith("·") ? text.Substring(1).Trim() : text;
                bool touchUi = touch.activeSelf;
                promptHand.gameObject.SetActive(touchUi);
                promptKeyText.gameObject.SetActive(!touchUi);
                promptKeyText.text = InputHub.LastWasGamepad ? "A" : "E";
                promptKey.color = available ? Color.white : new Color(1, 1, 1, 0.35f);
                promptText.color = available ? UIKit.Cream : UIKit.Muted;
            }
            promptGroup.alpha = Mathf.MoveTowards(promptGroup.alpha, on ? 1f : 0f, Time.unscaledDeltaTime * 8f);
            float k = 1f - Mathf.Exp(-Time.unscaledDeltaTime * 16f);
            // on something usable: the bars turn gold and open out a little (the outline stays black)
            crosshair.color = Color.Lerp(crosshair.color, on ? new Color(1f, 0.82f, 0.42f, 1f) : new Color(1, 1, 1, 0.92f), k);
            crosshair.rectTransform.sizeDelta = Vector2.Lerp(crosshair.rectTransform.sizeDelta, Vector2.one * (on ? CrossFocus : CrossIdle), k);
            if (touchUi != null && touchUi.Use != null)
            {
                var img = touchUi.Use.GetComponent<Image>();
                img.color = Color.Lerp(img.color, on ? Color.white : new Color(1, 1, 1, 0.45f), k);
            }
        }

        // ------------------------------------------------------------------ dynamic HUD (every frame in play)
        class Chip { public RectTransform rt; public CanvasGroup g; public LayoutElement le; public Image icon, fill, track; public Text text; public bool wanted; public float k; }
        readonly Dictionary<string, Chip> chips = new Dictionary<string, Chip>();

        Chip MakeChip(string id)
        {
            var bg = UIKit.Img(chipColumn, "ui_toast", Color.white, "Chip " + id);
            var c = new Chip { rt = bg.rectTransform };
            c.g = UIKit.Group(bg);
            c.g.alpha = 0f;
            c.g.blocksRaycasts = false;
            c.le = UIKit.Size(bg, 450, 0);
            c.icon = UIKit.Img(bg.transform, null, UIKit.GoldText, "Icon");
            UIKit.Place(c.icon.rectTransform, new Vector2(0, 0.5f), new Vector2(18, 3), new Vector2(38, 38));
            c.text = UIKit.Label(bg.transform, "", 22, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Body, "Text");
            UIKit.Stretch(c.text.rectTransform, 68, 14, 18, 6);
            c.text.resizeTextForBestFit = true;
            c.text.resizeTextMaxSize = 22;
            c.text.resizeTextMinSize = 16;
            c.track = UIKit.Img(bg.transform, null, new Color(1f, 1f, 1f, 0.12f), "Track");
            c.track.rectTransform.anchorMin = new Vector2(0f, 0f);
            c.track.rectTransform.anchorMax = new Vector2(1f, 0f);
            c.track.rectTransform.offsetMin = new Vector2(68f, 10f);
            c.track.rectTransform.offsetMax = new Vector2(-18f, 15f);
            c.fill = UIKit.Img(c.track.rectTransform, null, UIKit.GoldText, "Fill");
            c.fill.rectTransform.anchorMin = Vector2.zero;
            c.fill.rectTransform.anchorMax = Vector2.one;
            c.fill.rectTransform.offsetMin = c.fill.rectTransform.offsetMax = Vector2.zero;
            chips[id] = c;
            return c;
        }

        void SetChip(string id, string icon, string text, float fill, Color color)
        {
            Chip c;
            if (!chips.TryGetValue(id, out c)) c = MakeChip(id);
            c.wanted = true;
            var sp = UIKit.S(icon);
            if (c.icon.sprite != sp) c.icon.sprite = sp;
            c.icon.color = color;
            if (c.text.text != text) c.text.text = text;
            bool hasFill = fill >= 0f;
            c.track.enabled = hasFill;
            c.fill.enabled = hasFill;
            if (hasFill)
            {
                // the bar eases toward its value (timers tick smoothly, jumps glide)
                float cur = c.fill.rectTransform.anchorMax.x;
                float v = Mathf.Clamp01(fill);
                c.fill.rectTransform.anchorMax = new Vector2(Mathf.Abs(v - cur) > 0.25f ? Mathf.Lerp(cur, v, 0.25f) : v, 1f);
                c.fill.color = color;
            }
        }

        static readonly Color Water = UIKit.Hex("7FC8D8"), Warn = UIKit.Hex("E07A55"), Moon = UIKit.Hex("B8C8F0"), Lumen = UIKit.Hex("8FE3A0");

        /// <summary>Per-frame HUD: battery and lens, the focus-beam hold ring and the timers of the timed mechanisms.</summary>
        public void UpdateDynamic(ExpeditionState s)
        {
            if (s == null) return;
            float t = s.seconds;
            Vector3 feet = game.Player != null ? game.Player.Feet : Vector3.zero;

            // ---- flashlight
            if (s.flashlight)
            {
                torchIcon.color = s.torchOn ? UIKit.GoldText : UIKit.Muted;
                bool lensOwned = s.focusLens || s.uvLens;
                lensIcon.enabled = lensOwned;
                if (lensOwned) lensIcon.sprite = UIKit.S(s.lens == 1 ? "lens_focus" : s.lens == 2 ? "lens_uv" : "lens_white");
                lensIcon.color = s.lens == 2 ? UIKit.Hex("B58CFF") : s.lens == 1 ? UIKit.GoldText : UIKit.Cream;
                bool limited = s.Diff.batterySeconds > 0f;
                float b = Rules.BatteryFraction(s);
                batteryFill.transform.parent.gameObject.SetActive(limited);
                batteryText.text = limited ? Mathf.RoundToInt(b * 100f) + "%" : "∞";
                bool cranking = (InputHub.Crank || InputHub.TouchCrank) && limited;
                batteryFill.rectTransform.anchorMax = new Vector2(Mathf.Clamp01(b), 1f);
                float low = b < 0.2f ? 0.5f + 0.5f * Mathf.Sin(Time.unscaledTime * 6f) : 0f;
                batteryFill.color = cranking ? Color.Lerp(UIKit.GoldText, Color.white, 0.35f + 0.25f * Mathf.Sin(Time.unscaledTime * 14f)) : Color.Lerp(UIKit.GoldText, Warn, b < 0.2f ? 0.6f + 0.4f * low : 0f);
                crankIcon.enabled = cranking;
                crankSpin = Mathf.Lerp(crankSpin, cranking ? -420f : 0f, 1f - Mathf.Exp(-Time.unscaledDeltaTime * 8f));
                crankIcon.rectTransform.Rotate(0f, 0f, crankSpin * Time.unscaledDeltaTime);
            }

            // ---- focus beam hold ring around the crosshair
            float hold = game.Torch != null && game.Torch.HoldId != null ? game.Torch.HoldProgress : 0f;
            holdShown = Mathf.MoveTowards(holdShown, hold, Time.unscaledDeltaTime * (hold > holdShown ? 3f : 6f));
            holdRing.fillAmount = holdShown;
            holdRing.color = new Color(UIKit.GoldText.r, UIKit.GoldText.g, UIKit.GoldText.b, holdShown > 0.001f ? 0.95f : 0f);

            // ---- dawn ritual: the sun drum and the star basin
            if (s.chapter == 3 && s.ritualClock0 >= 0f && !s.ritualDone)
            {
                float sec = s.Diff.ritualStageSeconds;
                int stage = Puzzle.RitualStage(s, t);
                float left = Puzzle.RitualStageLeft(s, t);
                string head = s.Diff.stageMarkers ? "Nấc mặt trời " + (stage + 1) + "/4" : "Trống mặt trời đang quay";
                if (sec <= 0f)
                    // bản 8: the drum waits — no clock, the bar shows the petals lit
                    SetChip("ritual", "sun", head + "  ·  cánh sao " + Puzzle.RitualLitCount(s) + "/4", Puzzle.RitualLitCount(s) / 4f, UIKit.GoldText);
                else
                    SetChip("ritual", "sun", head + " · còn " + Score.Clock(left) + "  ·  cánh sao " + Puzzle.RitualLitCount(s) + "/4", left / sec,
                            left < 10f ? Color.Lerp(UIKit.GoldText, Warn, 0.5f + 0.5f * Mathf.Sin(Time.unscaledTime * 8f)) : UIKit.GoldText);
                float rh = game.RitualHold;
                if (rh > 0.01f) SetChip("ritualHold", "star", "Ánh bình minh đang tụ vào bể ngôi sao", rh, UIKit.Cream);
                else if (s.Diff.stageMarkers && game.RitualMirrorsOnTarget > 0)
                    SetChip("ritualHold", "dawn", "Gương bình minh trúng bể: " + game.RitualMirrorsOnTarget + "/3", -1f, UIKit.Cream);
                if (Puzzle.SluiceOpen(s, t)) SetChip("sluice", "water", "Nước đang dâng trong bể ngôi sao", -1f, Water);
            }

            // ---- cistern tide
            if (s.poolDrained && Puzzle.TideOn(s) && game.Rig != null && game.Rig.InZone("ZONE_Cistern", feet))
            {
                float cycle = s.Diff.cisternCycle;
                float lv = Puzzle.CisternLevel(t, cycle);
                float to = Puzzle.SecondsToSurge(t, cycle);
                if (lv > 0.02f) SetChip("surge", "water", lv > 0.98f ? "Nước dâng cao — các lối thấp bị ngập" : "Nước đang dâng!", lv, Warn);
                else SetChip("surge", "water", "Nước dâng sau " + Mathf.CeilToInt(to) + " giây", 1f - to / Mathf.Max(1f, 0.45f * cycle), to < 10f ? Warn : Water);
            }

            // ---- lumen stones in the west garden
            if (s.chapter == 2 && !s.lumenDone)
            {
                int lit = Guide.LumenLit(s);
                if (lit > 0)
                {
                    float win = s.Diff.lumenSeconds, least = 1f;
                    for (int i = 0; i < Puzzle.LumenStones; i++)
                    {
                        float age = t - s.lumenAt[i];
                        if (age < win) least = Mathf.Min(least, 1f - age / win);
                    }
                    SetChip("lumen", "star", "Đá nhớ sáng " + lit + "/5 · viên đầu tiên sắp tắt", least, Lumen);
                }
            }

            // ---- temple of light: the sunbeam on the stele
            if (s.chapter == 1 && s.shutterOpen && !s.lightSolved && game.Rig != null && game.Rig.InZone("ZONE_Hall", feet))
            {
                float steady = game.LightSteady;
                if (steady > 0.01f) SetChip("sun", "sun", "Bia mặt trời đang nhận nắng…", steady, UIKit.GoldText);
                else SetChip("sun", "sun", "Nắng đang chiếu qua khe mái", -1f, UIKit.GoldText);
            }

            // ---- gate lockout and reservoir refill
            if (s.gateLockUntil > t) SetChip("gate", "lock", "Cơ cấu cổng kẹt · " + Mathf.CeilToInt(s.gateLockUntil - t) + " giây", (s.gateLockUntil - t) / Puzzle.GateLockSeconds, Warn);
            if (s.reservoirLow && s.refillAt > t)
                SetChip("refill", "water", "Bể nguồn đang đầy lại · " + Mathf.CeilToInt(s.refillAt - t) + " giây", 1f - (s.refillAt - t) / Mathf.Max(1f, s.Diff.refillSeconds), Water);
            if (s.moonOnPool && s.Night && !s.poolDrained && game.Rig != null && game.Rig.InZone("ZONE_Court", feet))
                SetChip("moon", "night", "Ánh trăng đang phủ mặt hồ", -1f, Moon);
        }

        // ------------------------------------------------------------------ toasts and tips
        class ToastItem { public RectTransform rt; public CanvasGroup g; public LayoutElement le; public Text text; public float until, born, k; public bool alive; }
        readonly List<ToastItem> toasts = new List<ToastItem>();

        public void Toast(string text, float seconds = 4f)
        {
            if (string.IsNullOrEmpty(text) || toastColumn == null) return;
            float now = Time.unscaledTime;
            foreach (var x in toasts)
                if (x.alive && x.text.text == text) { x.until = Mathf.Max(x.until, now + seconds); return; }
            ToastItem item = null;
            foreach (var x in toasts) if (!x.alive && x.k <= 0f) { item = x; break; }
            int alive = 0;
            foreach (var x in toasts) if (x.alive) alive++;
            if (alive >= 3)
            {
                // the oldest one makes room
                ToastItem oldest = null;
                foreach (var x in toasts) if (x.alive && (oldest == null || x.born < oldest.born)) oldest = x;
                if (oldest != null) oldest.until = Mathf.Min(oldest.until, now);
            }
            if (item == null)
            {
                var bg = UIKit.Img(toastColumn, "ui_toast", Color.white, "Toast");
                item = new ToastItem { rt = bg.rectTransform };
                item.g = UIKit.Group(bg);
                item.g.blocksRaycasts = false;
                item.le = UIKit.Size(bg, 880, 0);
                item.text = UIKit.Label(bg.transform, "", 27, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Text");
                UIKit.Stretch(item.text.rectTransform, 40, 8, 40, 8);
                item.text.resizeTextForBestFit = true;
                item.text.resizeTextMaxSize = 27;
                item.text.resizeTextMinSize = 19;
                toasts.Add(item);
            }
            PlaceToasts(alive == 0);
            item.text.text = text;
            item.until = now + Mathf.Max(1.5f, seconds);
            item.born = now;
            item.alive = true;
            item.k = 0f;
            item.g.alpha = 0f;
            item.rt.SetAsLastSibling();
        }

        bool toastsLow;

        /// <summary>Over a panel, the menu or AR the toasts sit at the bottom; in play at the top. Only moved while none shows.</summary>
        void PlaceToasts(bool free)
        {
            bool ar = game.Ar != null && game.Ar.IsOpen;
            bool low = BlocksGameplay || StoryRunning || ar;
            float lowY = ar ? 270f : 150f;                      // above the AR buttons and hint line
            if (!free || (low == toastsLow && (!low || Mathf.Approximately(toastColumn.anchoredPosition.y, lowY)))) return;
            toastsLow = low;
            var v = toastColumn.GetComponent<VerticalLayoutGroup>();
            if (low)
            {
                UIKit.Place(toastColumn, new Vector2(0.5f, 0), new Vector2(0, lowY), new Vector2(900, 330));
                v.childAlignment = TextAnchor.LowerCenter;
            }
            else
            {
                UIKit.Place(toastColumn, new Vector2(0.5f, 1), new Vector2(0, -232), new Vector2(900, 330));
                v.childAlignment = TextAnchor.UpperCenter;
            }
        }

        void UpdateToasts(float dt)
        {
            float now = Time.unscaledTime;
            foreach (var x in toasts)
            {
                if (x.alive && now >= x.until) x.alive = false;
                x.k = Mathf.MoveTowards(x.k, x.alive ? 1f : 0f, dt / (x.alive ? 0.3f : 0.45f));
                float e = UIKit.SmoothK(x.k);
                x.g.alpha = e;
                // the height opens with the fade so the others slide instead of jumping
                float h = Mathf.Clamp(x.text.preferredHeight + 30f, 84f, 140f);
                x.le.preferredHeight = h * (x.alive ? Mathf.Min(1f, e * 1.6f) : e);
                x.rt.localScale = new Vector3(1f, 1f, 1f) * Mathf.Lerp(0.97f, 1f, e);
            }
        }

        public void Tip(string text, float seconds = 7f)
        {
            tipText.text = text;
            tipUntil = Time.unscaledTime + seconds;
        }

        // ================================================================== overlay: captions, chapter cards, sparkles
        CanvasGroup captionGroup, chapterGroup;
        Text captionText, chapterTag, chapterTitle;
        RectTransform chapterBox;
        float captionUntil, chapterT = -1f;

        void BuildOverlay()
        {
            overlay = UIKit.Rect("Overlay", root);
            UIKit.Stretch(overlay);
            // toasts: up to three stacked; top centre in play (under the objective card's height), bottom centre over panels
            var toastArea = UIKit.Rect("Toast Area", overlay);
            UIKit.Stretch(toastArea);
            toastColumn = UIKit.Rect("Toasts", toastArea);
            UIKit.Place(toastColumn, new Vector2(0.5f, 1), new Vector2(0, -232), new Vector2(900, 330));
            var tv = UIKit.VList(toastColumn, 0);
            tv.childAlignment = TextAnchor.UpperCenter;
            // cinematic captions: lower third, over the fades
            var cap = UIKit.Rect("Caption", overlay);
            cap.anchorMin = new Vector2(0.12f, 0.08f);
            cap.anchorMax = new Vector2(0.88f, 0.26f);
            cap.offsetMin = cap.offsetMax = Vector2.zero;
            captionGroup = UIKit.Group(cap);
            captionGroup.alpha = 0f;
            captionGroup.blocksRaycasts = false;
            captionText = UIKit.Label(cap, "", 34, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Text");
            UIKit.Stretch(captionText.rectTransform);
            captionText.lineSpacing = 1.25f;
            var sh = captionText.gameObject.AddComponent<Shadow>();
            sh.effectColor = new Color(0f, 0f, 0f, 0.7f);
            sh.effectDistance = new Vector2(2f, -2f);
            // chapter card
            chapterBox = UIKit.Rect("Chapter Card", overlay);
            UIKit.Place(chapterBox, new Vector2(0.5f, 0.5f), new Vector2(0, 20), new Vector2(1200, 360));
            chapterGroup = UIKit.Group(chapterBox);
            chapterGroup.alpha = 0f;
            chapterGroup.blocksRaycasts = false;
            var orn = UIKit.Img(chapterBox, "ui_ornament_top", Color.white, "Ornament");
            UIKit.Place(orn.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -10), new Vector2(300, 112));
            chapterTag = UIKit.Label(chapterBox, "", 30, UIKit.Muted, TextAnchor.MiddleCenter, UIKit.Bold, "Tag");
            UIKit.Place(chapterTag.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -130), new Vector2(1000, 44));
            chapterTitle = UIKit.Label(chapterBox, "", 96, UIKit.GoldText, TextAnchor.MiddleCenter, UIKit.Title, "Title");
            UIKit.Place(chapterTitle.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -176), new Vector2(1160, 120));
            var div = UIKit.Img(chapterBox, "ui_divider", Color.white, "Divider");
            UIKit.Place(div.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 20), new Vector2(512, 32));
        }

        /// <summary>A line of narration over a cinematic or a black screen (not part of the HUD).</summary>
        public void Caption(string text, float seconds)
        {
            captionText.text = text;
            captionUntil = Time.unscaledTime + seconds;
            overlay.SetAsLastSibling();
        }

        /// <summary>"CHƯƠNG II · Bóng tối" title card: rises in, holds, fades (drawn above the fade).</summary>
        public void ChapterCard(int chapter)
        {
            string n = Guide.ChapterNames[Mathf.Clamp(chapter, 1, 4)];
            int dot = n.IndexOf(" · ");
            chapterTag.text = (dot > 0 ? n.Substring(0, dot) : n).ToUpperInvariant();
            chapterTitle.text = dot > 0 ? n.Substring(dot + 3) : "";
            chapterT = 0f;
            overlay.SetAsLastSibling();
            game.Sound.Stinger("stinger_chapter", 0.6f);
        }

        /// <summary>A burst of light on screen at a world point (a solved shrine, a found secret).</summary>
        public void WorldSparkle(Vector3 world)
        {
            var cam = game.Player != null ? game.Player.Cam : Camera.main;
            if (cam == null) return;
            Vector3 sp = cam.WorldToScreenPoint(world);
            if (sp.z <= 0f) return;
            Vector2 local;
            if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(sparkleLayer, sp, null, out local)) return;
            for (int i = 0; i < 3; i++)
            {
                var img = UIKit.Img(sparkleLayer, i == 0 ? "ui_glow" : "star", i == 0 ? new Color(1f, 0.86f, 0.55f, 1f) : UIKit.GoldText, "Sparkle");
                img.rectTransform.anchorMin = img.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
                img.rectTransform.anchoredPosition = local;
                img.rectTransform.sizeDelta = Vector2.one * (i == 0 ? 220f : 60f);
                var b = img.gameObject.AddComponent<Burst>();
                b.delay = i * 0.12f;
                b.spin = i == 0 ? 20f : (i == 1 ? 140f : -160f);
                b.drift = i == 0 ? Vector2.zero : new Vector2(i == 1 ? 40f : -36f, 30f);
            }
        }

        /// <summary>Scale-up / fade-out of one sparkle image; destroys itself.</summary>
        class Burst : MonoBehaviour
        {
            public float delay, spin;
            public Vector2 drift;
            float t;
            Image img;
            Vector2 home;
            Color c0;
            void Start() { img = GetComponent<Image>(); home = img.rectTransform.anchoredPosition; c0 = img.color; img.color = new Color(c0.r, c0.g, c0.b, 0f); }
            void Update()
            {
                t += Time.unscaledDeltaTime;
                float k = Mathf.Clamp01((t - delay) / 0.9f);
                if (t < delay) return;
                img.rectTransform.localScale = Vector3.one * Mathf.Lerp(0.3f, 1.5f, UIKit.Ease(k));
                img.rectTransform.localEulerAngles = new Vector3(0, 0, spin * k);
                img.rectTransform.anchoredPosition = home + drift * UIKit.Ease(k);
                img.color = new Color(c0.r, c0.g, c0.b, c0.a * Mathf.Sin(Mathf.PI * Mathf.Min(1f, k * 1.15f)));
                if (k >= 1f) Destroy(gameObject);
            }
        }

        // ================================================================== title menu
        Button continueButton, plusButton;
        Text continueSub;

        void BuildMenu()
        {
            menu = UIKit.Rect("Title Menu", root).gameObject;
            UIKit.Stretch((RectTransform)menu.transform);
            var vig = UIKit.Img(menu.transform, "ui_vignette", Color.white, "Vignette");
            UIKit.Stretch(vig.rectTransform);
            var shade = UIKit.Img(menu.transform, null, new Color(0.08f, 0.06f, 0.04f, 0.55f), "Shade");
            shade.rectTransform.anchorMin = new Vector2(0, 0);
            shade.rectTransform.anchorMax = new Vector2(0.44f, 1);
            shade.rectTransform.offsetMin = shade.rectTransform.offsetMax = Vector2.zero;
            var col = UIKit.Rect("Column", menu.transform);
            col.anchorMin = new Vector2(0, 0);
            col.anchorMax = new Vector2(0.44f, 1);
            col.offsetMin = new Vector2(110, 70);
            col.offsetMax = new Vector2(-40, -80);
            var v = UIKit.VList(col, 14);
            v.childAlignment = TextAnchor.MiddleLeft;
            v.childForceExpandWidth = false;
            var mark = UIKit.Img(col, "aster", UIKit.GoldText, "Mark");
            mark.preserveAspect = true;
            UIKit.Size(mark, 110, 88);
            var title = UIKit.Label(col, "BÍ MẬT\nKHU DI TÍCH", 92, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Title, "Title");
            title.lineSpacing = 0.95f;
            UIKit.Size(title, 640, 210);
            var sub = UIKit.Label(col, "Ruins of Aster · ánh sáng, bóng tối và lời hẹn của người giữ đền", 27, UIKit.Muted, TextAnchor.MiddleLeft, UIKit.Body, "Subtitle");
            UIKit.Size(sub, 640, 44);
            var div = UIKit.Img(col, "ui_divider", Color.white, "Divider");
            UIKit.Size(div, 512, 32);
            continueButton = UIKit.Button(col, "Tiếp tục hành trình", Style.Primary, () => game.ContinueGame(), "play");
            UIKit.Size(continueButton, 540, 86);
            continueSub = UIKit.Label(col, "", 22, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Continue Info");
            UIKit.Size(continueSub, 540, 30);
            UIKit.Size(UIKit.Button(col, "Hành trình mới", Style.Secondary, () => game.AskNewGame(false), "compass"), 540, 78);
            plusButton = UIKit.Button(col, "Lời hẹn thứ hai (chơi lại)", Style.Secondary, () => game.AskNewGame(true), "star");
            UIKit.Size(plusButton, 540, 78);
            UIKit.Size(UIKit.Button(col, "Cài đặt", Style.Ghost, () => OpenSettings(), "settings"), 540, 72);
            UIKit.Size(UIKit.Button(col, "Hướng dẫn", Style.Ghost, () => OpenHelp(), "info"), 540, 72);
            if (!Application.isMobilePlatform && Application.platform != RuntimePlatform.WebGLPlayer)
                UIKit.Size(UIKit.Button(col, "Thoát", Style.Ghost, () => Application.Quit(), "close"), 540, 72);
            var credit = UIKit.Label(menu.transform, "Tai nghe được khuyến nghị · Mô hình, âm thanh và giao diện được tạo riêng cho dự án", 20, UIKit.Muted, TextAnchor.LowerRight, UIKit.Body, "Footer");
            UIKit.Stretch(credit.rectTransform, 40, 26, 40, 0);
            menu.SetActive(false);
        }

        public void ShowMenu(bool hasSave, bool plusUnlocked)
        {
            CloseAll();
            ScreenFx.For(menu).Show();
            menu.transform.SetAsLastSibling();
            fade.transform.SetAsLastSibling();
            overlay.SetAsLastSibling();
            continueButton.gameObject.SetActive(hasSave);
            continueSub.gameObject.SetActive(hasSave);
            if (hasSave && S != null)
                continueSub.text = Guide.ChapterNames[Mathf.Clamp(S.chapter, 1, 4)] + "  ·  " + Score.Clock(S.seconds) + "  ·  " + S.Diff.name + (S.newGamePlus ? "  ·  Lời hẹn thứ hai" : "");
            plusButton.gameObject.SetActive(plusUnlocked);
            SetHUDVisible(false);
            hudGroup.alpha = 0f;
            aimGroup.alpha = 0f;
            hud.SetActive(false);
            SelectFirst(menu);
        }

        public void HideMenu() { ScreenFx.For(menu).Hide(true); }

        /// <summary>Story pages before a new journey; hides the menu once covered, calls <paramref name="done"/> on black.</summary>
        public void PlayStory(Action done)
        {
            CloseAll();
            SetHUDVisible(false);
            ScreenFx.For(menu).Hide(false);
            story.Play(null, () => { HideMenu(); FadeInstant(1f); if (done != null) done(); });
        }

        /// <summary>Story pages in the middle of the journey (dusk, dawn, an ending), shown over a black screen; calls
        /// <paramref name="done"/> when the window has closed on black.</summary>
        public void PlayPages(Aster.Core.StoryPage[] set, string finalLabel, Action done)
        {
            story.Play(set, finalLabel, null, done);
        }

        // ================================================================== difficulty (new journey or lowering it in pause)
        RectTransform diffRow;
        Text diffTitle, diffNote;
        Button diffGo;
        Mode diffSel;
        bool diffPlus, diffChange;
        Action<Mode> diffPick;

        void BuildDifficulty()
        {
            RectTransform box;
            difficulty = MakeScreen("Difficulty", new Vector2(1600, 920), out box);
            diffTitle = Heading(box, "Chọn cách chơi");
            CloseButton(box, Pop);
            diffNote = UIKit.Label(box, "", 24, UIKit.Muted, TextAnchor.MiddleCenter, UIKit.Body, "Note");
            UIKit.Place(diffNote.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -104), new Vector2(1400, 56));
            diffRow = UIKit.Rect("Modes", box);
            // bản 7: three cards with the same comparison rows (Difficulty.Rows), so the modes read side by side
            UIKit.Place(diffRow, new Vector2(0.5f, 1), new Vector2(0, -160), new Vector2(1480, 600));
            var h = UIKit.HList(diffRow, 26);
            h.childForceExpandWidth = true;
            diffGo = UIKit.Button(box, "Bắt đầu", Style.Primary, () =>
            {
                var pick = diffPick;
                var m = diffSel;
                Pop();
                if (pick != null) pick(m);
            }, "play");
            UIKit.Place((RectTransform)diffGo.transform, new Vector2(0.5f, 0), new Vector2(0, 30), new Vector2(420, 86));
            UIKit.Compact(diffGo, 240f);
        }

        public void AskDifficulty(bool plus, Action<Mode> pick)
        {
            diffPlus = plus;
            diffChange = false;
            diffPick = pick;
            diffSel = Mode.Archaeologist;
            diffTitle.text = plus ? "Lời hẹn thứ hai" : "Chọn cách chơi";
            diffNote.text = plus ? "Nghĩa của các chữ Aster bị xáo trong từng nhóm và mọi lời giải đổi theo lượt chơi. Hai điện thử thách mới mở ra."
                                 : "Có thể hạ độ khó bất cứ lúc nào trong menu tạm dừng, nhưng không thể nâng lên.";
            UIKit.SetLabel(diffGo, "Bắt đầu");
            FillDifficulty();
            Push(difficulty);
        }

        void OpenDifficultyChange()
        {
            diffChange = true;
            diffPlus = false;
            diffSel = (Mode)S.difficulty;
            diffPick = m => { if (m != (Mode)S.difficulty) game.ChangeDifficulty(m); UpdateHUD(S); if (pause.activeSelf) { FillPause(); SelectFirst(pause); } };
            diffTitle.text = "Độ khó";
            diffNote.text = "Đang chơi ở chế độ " + S.Diff.name + ". Có thể chuyển sang chế độ dễ hơn; tiến trình được giữ nguyên.";
            UIKit.SetLabel(diffGo, "Áp dụng");
            FillDifficulty();
            Push(difficulty);
        }

        void FillDifficulty()
        {
            UIKit.Clear(diffRow);
            string[] icons = { "mode_explore", "mode_archaeologist", "mode_scholar" };
            for (int i = 0; i < Difficulty.Count; i++)
            {
                var m = (Mode)i;
                var d = Difficulty.Get(m);
                bool allowed = !diffChange || Difficulty.CanChange(S, m);
                bool sel = m == diffSel;
                var card = UIKit.Img(diffRow, sel ? "ui_slot_selected" : "ui_slot", Color.white, "Mode " + d.name);
                card.raycastTarget = true;
                UIKit.Size(card, 460, 600);
                var b = card.gameObject.AddComponent<Button>();
                b.targetGraphic = card;
                b.interactable = allowed;
                b.onClick.AddListener(() => { diffSel = m; game.Sound.UI("ui_select"); FillDifficulty(); Reselect(diffRow, "Mode " + Difficulty.Get(m).name); });
                // header: icon, name, difficulty stars and who the mode is for
                var ic = UIKit.Img(card.transform, icons[i], sel ? UIKit.GoldText : UIKit.Cream, "Icon");
                ic.preserveAspect = true;
                // (UIKit.Place puts the pivot on the anchor: these positions are top-left corners)
                UIKit.Place(ic.rectTransform, new Vector2(0, 1), new Vector2(30, -30), new Vector2(80, 80));
                var name = UIKit.Label(card.transform, d.name, 38, sel ? UIKit.GoldText : UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Title, "Name");
                UIKit.Place(name.rectTransform, new Vector2(0, 1), new Vector2(128, -24), new Vector2(304, 48));
                for (int k = 0; k < 3; k++)
                {
                    var st = UIKit.Img(card.transform, "star", k < d.stars ? UIKit.GoldText : new Color(0.55f, 0.5f, 0.42f, 0.35f), "Star" + k);
                    st.preserveAspect = true;
                    UIKit.Place(st.rectTransform, new Vector2(0, 1), new Vector2(128 + k * 32, -74), new Vector2(28, 28));
                }
                var tag = UIKit.Label(card.transform, d.tagline, 20, UIKit.Muted, TextAnchor.MiddleLeft, UIKit.Body, "Tagline");
                UIKit.Place(tag.rectTransform, new Vector2(0, 1), new Vector2(128, -106), new Vector2(304, 30));
                tag.resizeTextForBestFit = true;
                tag.resizeTextMaxSize = 20;
                tag.resizeTextMinSize = 15;
                var line = UIKit.Img(card.transform, null, new Color(1f, 0.86f, 0.6f, 0.22f), "Divider");
                line.rectTransform.anchorMin = new Vector2(0, 1);
                line.rectTransform.anchorMax = new Vector2(1, 1);
                line.rectTransform.offsetMin = new Vector2(30, -152);
                line.rectTransform.offsetMax = new Vector2(-30, -150);
                // the comparison rows: the same labels on every card
                var sb = new System.Text.StringBuilder();
                foreach (var row in d.Rows())
                {
                    if (sb.Length > 0) sb.Append('\n');
                    sb.Append("<size=15><color=#A8957A>").Append(row[0].ToUpperInvariant()).Append("</color></size>\n").Append(row[1]);
                }
                var f = UIKit.Label(card.transform, sb.ToString(), 20, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Body, "Rows");
                f.supportRichText = true;
                f.rectTransform.anchorMin = new Vector2(0, 0);
                f.rectTransform.anchorMax = new Vector2(1, 1);
                f.rectTransform.offsetMin = new Vector2(32, 22);
                f.rectTransform.offsetMax = new Vector2(-26, -166);
                f.lineSpacing = 1.0f;
                f.resizeTextForBestFit = true;
                f.resizeTextMaxSize = 20;
                f.resizeTextMinSize = 14;
                if (!allowed)
                {
                    var lk = UIKit.Img(card.transform, "lock", UIKit.Muted, "Locked");
                    UIKit.Place(lk.rectTransform, new Vector2(1, 1), new Vector2(-20, -20), new Vector2(44, 44));
                    UIKit.Group(card).alpha = 0.55f;
                }
                if (sel)
                {
                    var badge = UIKit.Img(card.transform, "ui_check_badge", Color.white, "Selected");
                    UIKit.Place(badge.rectTransform, new Vector2(1, 1), new Vector2(-14, -14), new Vector2(50, 50));
                }
            }
            FadeIn.Play(diffRow, 0.15f);
        }

        // ================================================================== pause
        RectTransform pauseCol;

        void BuildPause()
        {
            RectTransform box;
            pause = MakeScreen("Pause", new Vector2(780, 920), out box);
            Heading(box, "Tạm dừng");
            pauseCol = UIKit.Rect("Column", box);
            UIKit.Stretch(pauseCol, 110, 46, 110, 132);
            UIKit.VList(pauseCol, 10);
        }

        public void OpenPause()
        {
            if (!game.Playing) return;
            FillPause();
            Push(pause);
        }

        void FillPause()
        {
            var s = S;
            UIKit.Clear(pauseCol);
            UIKit.Size(UIKit.Button(pauseCol, "Tiếp tục", Style.Primary, Pop, "play"), -1, 82);
            UIKit.Size(UIKit.Button(pauseCol, "Gợi ý", Style.Secondary, () => { Pop(); game.RequestHint(); }, "hint"), -1, 74);
            UIKit.Size(UIKit.Button(pauseCol, "Nhật ký", Style.Secondary, () => { Pop(); OpenJournal(0); }, "journal"), -1, 74);
            if (s.chapter >= 4)
                UIKit.Size(UIKit.Button(pauseCol, s.epilogueNight ? "Chuyển sang ban ngày" : "Chuyển sang ban đêm", Style.Secondary,
                    () => { Pop(); game.SetEpilogueNight(!S.epilogueNight); }, s.epilogueNight ? "day" : "night"), -1, 74);
            UIKit.Size(UIKit.Button(pauseCol, "Cài đặt", Style.Ghost, () => OpenSettings(), "settings"), -1, 66);
            UIKit.Size(UIKit.Button(pauseCol, "Độ khó: " + s.Diff.name, Style.Ghost, () => OpenDifficultyChange(), "puzzle"), -1, 66);
            UIKit.Size(UIKit.Button(pauseCol, "Hướng dẫn", Style.Ghost, () => OpenHelp(), "info"), -1, 66);
            UIKit.Size(UIKit.Button(pauseCol, "Về điểm lưu: " + Guide.CheckpointNames[Mathf.Clamp(s.checkpoint, 0, ExpeditionState.MaxCheckpoint)], Style.Ghost,
                () => { CloseAll(); game.ReturnToCheckpoint(); }, "back"), -1, 66);
            UIKit.Size(UIKit.Button(pauseCol, "Lưu và về menu", Style.Ghost, () => game.QuitToMenu(), "home"), -1, 66);
        }

        // ================================================================== settings
        void BuildSettings()
        {
            RectTransform box;
            settings = MakeScreen("Settings", new Vector2(1180, 920), out box);
            Heading(box, "Cài đặt");
            CloseButton(box, Pop);
            var area = UIKit.Rect("Scroll", box);
            UIKit.Stretch(area, 90, 50, 90, 130);
            var col = UIKit.Scroll(area, 4);
            var g = game.Settings;
            UIKit.Slider(col, "Âm lượng tổng", g.master, v => { g.master = v; game.ApplySettings(); });
            UIKit.Slider(col, "Nhạc nền", g.music, v => { g.music = v; game.ApplySettings(); });
            UIKit.Slider(col, "Hiệu ứng", g.effects, v => { g.effects = v; game.ApplySettings(); });
            UIKit.Slider(col, "Âm thanh môi trường", g.ambience, v => { g.ambience = v; game.ApplySettings(); });
            UIKit.Slider(col, "Độ nhạy nhìn", g.look, v => { g.look = v; game.ApplySettings(); }, 0.3f, 2.5f);
            UIKit.Slider(col, "Góc nhìn (FOV)", g.fov, v => { g.fov = v; game.ApplySettings(); }, 55f, 85f);
            UIKit.Toggle(col, "Đảo trục dọc", g.invertY, v => { g.invertY = v; game.ApplySettings(); });
            UIKit.Toggle(col, "Rung đầu khi bước", g.headBob, v => { g.headBob = v; game.ApplySettings(); });
            if (ArHost.PhonePossible)
                UIKit.Toggle(col, "Dùng bàn khảo cổ ảo thay cho AR", ArHost.PreferDesk, v => { ArHost.PreferDesk = v; PlayerPrefs.Save(); });
            var qrow = UIKit.Rect("Quality", col);
            UIKit.Size(qrow, -1, 84);
            var ql = UIKit.Label(qrow, "Chất lượng đồ họa", 28, UIKit.Cream, TextAnchor.MiddleLeft);
            ql.rectTransform.anchorMin = Vector2.zero;
            ql.rectTransform.anchorMax = new Vector2(0.42f, 1);
            ql.rectTransform.offsetMin = ql.rectTransform.offsetMax = Vector2.zero;
            var qb = UIKit.Rect("Choices", qrow);
            qb.anchorMin = new Vector2(0.44f, 0);
            qb.anchorMax = new Vector2(1, 1);
            qb.offsetMin = qb.offsetMax = Vector2.zero;
            UIKit.HList(qb, 10).childForceExpandWidth = true;
            string[] q = { "Thấp", "Vừa", "Cao" };
            var qbuttons = new List<Button>();
            for (int i = 0; i < 3; i++)
            {
                int k = i;
                var b = UIKit.Button(qb, q[i], g.quality == i ? Style.Primary : Style.Ghost, null);
                qbuttons.Add(b);
                b.onClick.AddListener(() =>
                {
                    g.quality = k;
                    game.ApplySettings();
                    for (int j = 0; j < 3; j++)
                    {
                        qbuttons[j].GetComponent<Image>().sprite = UIKit.S(j == k ? "ui_button_primary" : "ui_button_ghost");
                        qbuttons[j].transform.Find("Label").GetComponent<Text>().color = j == k ? UIKit.Dark : UIKit.Cream;
                    }
                });
            }
        }

        public void OpenSettings() { Push(settings); }

        // ================================================================== help
        void BuildHelp()
        {
            RectTransform box;
            help = MakeScreen("Help", new Vector2(1640, 900), out box);
            Heading(box, "Hướng dẫn");
            CloseButton(box, Pop);
            var row = UIKit.Rect("Columns", box);
            UIKit.Stretch(row, 60, 60, 60, 140);
            UIKit.HList(row, 30).childForceExpandWidth = true;
            Col(row, "Bàn phím & chuột",
                "Đi: W A S D · Chạy: giữ Shift\nNhìn: chuột\nTương tác: E hoặc nhấp chuột\n\nĐèn pin: L hoặc F\nĐổi thấu kính: Q / chuột giữa\nQuay sạc dynamo: giữ R / chuột phải\n\n" +
                "Nhật ký: J · Từ điển: K\nBản đồ: M · Hành trang: Tab\nGợi ý: H · Tạm dừng: Esc");
            Col(row, "Tay cầm",
                "Đi: cần trái · Nhìn: cần phải\nTương tác: A\nĐèn pin: RB\nĐổi thấu kính: RT / mũi tên lên\nQuay sạc: giữ LB\n\n" +
                "Hành trang: Y · Nhật ký: Select\nBản đồ: mũi tên xuống\nTừ điển: mũi tên trái\nGợi ý: X · Đóng: B · Tạm dừng: Start\n\nTrong nhật ký: LB / RB đổi thẻ");
            Col(row, "Màn hình cảm ứng",
                "Đi: chạm và kéo nửa trái\nNhìn: vuốt nửa phải\nTương tác: nút bàn tay\nĐèn pin, thấu kính, tay quay sạc: các nút bên phải\n\n" +
                "Thực tế tăng cường (AR): soi camera xuống mặt bàn hoặc mặt sàn, hiện vật sẽ hiện lên ngay trên đó để bạn xem, xoay và thao tác. " +
                "Khi không dùng được camera AR, cùng cảnh đó mở trên bàn khảo cổ ảo trong lều: kéo để xoay, cuộn hoặc chụm hai ngón để phóng to.");
        }

        void Col(RectTransform row, string title, string body)
        {
            var card = UIKit.Img(row, "ui_card", Color.white, title);
            var t = UIKit.Label(card.transform, title, 32, UIKit.GoldText, TextAnchor.UpperLeft, UIKit.Bold, "Title");
            UIKit.Stretch(t.rectTransform, 30, 0, 30, 26);
            var b = UIKit.Label(card.transform, body, 24, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Body, "Body");
            UIKit.Stretch(b.rectTransform, 30, 20, 30, 90);
            b.lineSpacing = 1.3f;
            b.verticalOverflow = VerticalWrapMode.Truncate;
            b.resizeTextForBestFit = true;
            b.resizeTextMaxSize = 24;
            b.resizeTextMinSize = 17;
        }

        public void OpenHelp() { Push(help); }

        // ================================================================== confirm
        Text confirmText;
        Action confirmYes;

        void BuildConfirm()
        {
            RectTransform box;
            confirm = MakeScreen("Confirm", new Vector2(980, 460), out box);
            confirmText = UIKit.Label(box, "", 32, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Text");
            UIKit.Stretch(confirmText.rectTransform, 70, 150, 70, 60);
            var row = UIKit.Rect("Row", box);
            UIKit.Place(row, new Vector2(0.5f, 0), new Vector2(0, 46), new Vector2(820, 86));
            UIKit.HList(row, 24).childForceExpandWidth = true;
            UIKit.Size(UIKit.Button(row, "Đồng ý", Style.Primary, () => { var y = confirmYes; Pop(); if (y != null) y(); }, "check"), 360, 86);
            UIKit.Size(UIKit.Button(row, "Hủy", Style.Ghost, Pop, "close"), 360, 86);
            UIKit.CompactRow(row, 220f);
        }

        public void Confirm(string text, Action yes)
        {
            confirmText.text = text;
            confirmYes = yes;
            Push(confirm);
        }

        // ================================================================== results
        Text resultsLead, resultsRank, resultsPoints, resultsFoot, resultsTitle;
        RectTransform resultsGrid;
        Image resultsMedal;

        void BuildResults()
        {
            RectTransform box;
            results = MakeScreen("Results", new Vector2(1360, 900), out box);
            resultsTitle = Heading(box, "Hoàn thành khảo sát");
            resultsLead = UIKit.Label(box, "", 27, UIKit.Muted, TextAnchor.UpperCenter, UIKit.Body, "Lead");
            UIKit.Place(resultsLead.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -118), new Vector2(1180, 80));
            resultsMedal = UIKit.Img(box, "ui_glow", UIKit.GoldText, "Medal");
            UIKit.Place(resultsMedal.rectTransform, new Vector2(0.5f, 1), new Vector2(-250, -206), new Vector2(150, 150));
            var star = UIKit.Img(resultsMedal.transform, "star", UIKit.Dark, "Star");
            UIKit.Stretch(star.rectTransform, 40, 40, 40, 40);
            resultsPoints = UIKit.Label(box, "", 72, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Title, "Points");
            UIKit.Place(resultsPoints.rectTransform, new Vector2(0.5f, 1), new Vector2(110, -210), new Vector2(560, 90));
            resultsRank = UIKit.Label(box, "", 28, UIKit.GoldText, TextAnchor.MiddleLeft, UIKit.Bold, "Rank");
            UIKit.Place(resultsRank.rectTransform, new Vector2(0.5f, 1), new Vector2(110, -300), new Vector2(560, 50));
            resultsGrid = UIKit.Rect("Stats", box);
            UIKit.Place(resultsGrid, new Vector2(0.5f, 1), new Vector2(0, -360), new Vector2(1200, 300));
            var grid = resultsGrid.gameObject.AddComponent<GridLayoutGroup>();
            grid.cellSize = new Vector2(285, 140);
            grid.spacing = new Vector2(20, 20);
            grid.childAlignment = TextAnchor.UpperCenter;
            grid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
            grid.constraintCount = 4;
            resultsFoot = UIKit.Label(box, "", 25, UIKit.Muted, TextAnchor.MiddleCenter, UIKit.Body, "Foot");
            UIKit.Place(resultsFoot.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 140), new Vector2(1200, 80));
            resultsFoot.resizeTextForBestFit = true;
            resultsFoot.resizeTextMaxSize = 25;
            resultsFoot.resizeTextMinSize = 18;
            resultsFoot.verticalOverflow = VerticalWrapMode.Truncate;
            var row = UIKit.Rect("Row", box);
            UIKit.Place(row, new Vector2(0.5f, 0), new Vector2(0, 46), new Vector2(860, 90));
            UIKit.HList(row, 30).childForceExpandWidth = true;
            UIKit.Size(UIKit.Button(row, "Khám phá tiếp ›", Style.Primary, Pop), 400, 90);
            UIKit.Size(UIKit.Button(row, "Về menu", Style.Secondary, () => game.QuitToMenu()), 360, 90);
            UIKit.CompactRow(row, 220f);
        }

        public void ShowResults(ScoreCard c, ExpeditionState s)
        {
            resultsTitle.text = c.trueEnding ? "Lời hẹn đã được giữ" : "Hoàn thành khảo sát";
            resultsLead.text = c.trueEnding
                ? "Nước trở về rừng phía Tây. Bạn đã đọc trọn Bia Lời Hẹn và làm điều người giữ đền mong đợi ở người đến sau."
                : "Ánh bình minh đã gặp nước trong bể ngôi sao. Khu đền Aster thức dậy — dù mặt sau bia vẫn còn điều chưa làm.";
            resultsPoints.text = c.points + "<size=40>/100</size>";
            resultsRank.text = "Hạng " + c.rank + "  ·  " + c.mode + (c.scholarTitle ? "  ·  Danh hiệu: Học giả Aster" : "");
            resultsMedal.color = c.rank == "Vàng" ? UIKit.GoldText : c.rank == "Bạc" ? UIKit.Hex("C9D3D6") : UIKit.Hex("C08A5B");
            UIKit.Clear(resultsGrid);
            Stat("puzzle", "Câu đố", c.puzzles + "/" + c.puzzlesTotal);
            Stat("tab_dict", "Từ điển", c.dictionary + "/" + c.dictionaryTotal);
            Stat("scroll", "Ghi chép", c.stories + "/" + c.storiesTotal);
            Stat("tab_finds", "Cổ vật", c.artifacts + "/" + c.artifactsTotal);
            Stat("marker_shrine", "Điện thử thách", c.shrines + "/" + c.shrinesTotal);
            Stat("eye", "Bí mật", c.secrets + "/" + c.secretsTotal);
            Stat("clock", "Thời gian", Score.Clock(c.minutes * 60f));
            Stat("hint", "Gợi ý (1·2·3)", c.hintsByTier[0] + "·" + c.hintsByTier[1] + "·" + c.hintsByTier[2]);
            string foot = c.reunion ? "Bạn đã tìm đủ 18 trang ghi chép của đoàn khảo sát." : "Còn " + (c.storiesTotal - c.stories) + " trang ghi chép chưa tìm thấy.";
            if (!c.trueEnding && s.steleBackRead) foot += "\nCửa xả cuối ở vườn tây vẫn còn đóng.";
            else if (!c.trueEnding) foot += "\nMặt sau bia cần ít nhất " + Puzzle.TrueEndingWords + " chữ đúng trong từ điển.";
            if (!s.newGamePlus) foot += "\n<color=#E3B866>Đã mở: Lời hẹn thứ hai — chơi lại với nghĩa chữ và lời giải mới.</color>";
            resultsFoot.text = foot;
            Push(results);
            game.Sound.Stinger("stinger_discovery", 0.6f);
        }

        void Stat(string icon, string label, string value)
        {
            var card = UIKit.Img(resultsGrid, "ui_card", Color.white, label);
            var ic = UIKit.Img(card.transform, icon, UIKit.GoldText, "Icon");
            UIKit.Place(ic.rectTransform, new Vector2(0, 0.5f), new Vector2(22, 0), new Vector2(54, 54));
            var l = UIKit.Label(card.transform, label, 22, UIKit.Muted, TextAnchor.LowerLeft, UIKit.Body, "Label");
            l.rectTransform.anchorMin = new Vector2(0, 0.5f);
            l.rectTransform.anchorMax = new Vector2(1, 1);
            l.rectTransform.offsetMin = new Vector2(92, 0);
            l.rectTransform.offsetMax = new Vector2(-12, -18);
            var v = UIKit.Label(card.transform, value, 36, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Title, "Value");
            v.rectTransform.anchorMin = new Vector2(0, 0);
            v.rectTransform.anchorMax = new Vector2(1, 0.5f);
            v.rectTransform.offsetMin = new Vector2(92, 12);
            v.rectTransform.offsetMax = new Vector2(-12, 0);
        }

        // ================================================================== fades & update
        public void Fade(float to, float seconds)
        {
            fadeTarget = to;
            fadeSpeed = 1f / Mathf.Max(0.01f, seconds);
            fade.raycastTarget = to > 0.5f;
        }

        public void FadeInstant(float a)
        {
            var c = fade.color;
            c.a = a;
            fade.color = c;
            fadeTarget = a;
        }

        public bool FadeDone { get { return Mathf.Approximately(fade.color.a, fadeTarget); } }

        void Update()
        {
            if (fade == null) return;
            float dt = Time.unscaledDeltaTime;
            float now = Time.unscaledTime;
            // fade: eased toward the target (a smooth start and stop instead of a linear ramp)
            var c = fade.color;
            float step = dt * fadeSpeed;
            float diff = fadeTarget - c.a;
            c.a = Mathf.Abs(diff) <= step ? fadeTarget : c.a + Mathf.Sign(diff) * step * Mathf.Lerp(0.55f, 1.45f, 1f - Mathf.Abs(c.a - 0.5f) * 2f);
            fade.color = c;
            fade.enabled = c.a > 0.001f;

            // HUD fade, objective pulse; its buttons take clicks / taps only while it is shown
            hudGroup.alpha = Mathf.MoveTowards(hudGroup.alpha, hudTarget, dt / 0.25f);
            aimGroup.alpha = hud.activeSelf ? hudGroup.alpha : 0f;
            hudGroup.blocksRaycasts = hudTarget > 0.5f && hudGroup.alpha > 0.5f;
            hudGroup.interactable = hudGroup.blocksRaycasts;
            if (hudTarget <= 0f && hudGroup.alpha <= 0f && hud.activeSelf) hud.SetActive(false);
            if (objPulse < 1f)
            {
                objPulse = Mathf.Min(1f, objPulse + dt / 1.4f);
                float e = Mathf.Sin(Mathf.PI * Mathf.Min(1f, objPulse * 1.3f));
                objGlow.color = new Color(1f, 0.82f, 0.45f, 0.55f * e);
                objCard.localScale = Vector3.one * (1f + 0.025f * e);
                objGroup.alpha = Mathf.Lerp(0.6f, 1f, Mathf.Clamp01(objPulse * 3f));
            }
            torchGroup.alpha = Mathf.MoveTowards(torchGroup.alpha, S != null && S.flashlight ? 1f : 0f, dt * 3f);

            UpdateToasts(dt);
            tipGroup.alpha = Mathf.MoveTowards(tipGroup.alpha, now < tipUntil ? 1f : 0f, dt * 2.5f);

            // chips: open / close with their height so the column reflows smoothly
            foreach (var kv in chips)
            {
                var ch = kv.Value;
                ch.k = Mathf.MoveTowards(ch.k, ch.wanted ? 1f : 0f, dt / 0.3f);
                float e = UIKit.SmoothK(ch.k);
                ch.g.alpha = e;
                ch.le.preferredHeight = 74f * e;
                ch.rt.localScale = new Vector3(1f, Mathf.Lerp(0.6f, 1f, e), 1f);
                ch.wanted = false;
            }

            // captions and the chapter card
            captionGroup.alpha = Mathf.MoveTowards(captionGroup.alpha, now < captionUntil ? 1f : 0f, dt / (now < captionUntil ? 0.6f : 0.8f));
            if (chapterT >= 0f)
            {
                chapterT += dt;
                const float T = 4.4f;
                float a = chapterT < 0.9f ? UIKit.Ease(chapterT / 0.9f) : chapterT > T - 1f ? 1f - UIKit.SmoothK((chapterT - (T - 1f)) / 1f) : 1f;
                chapterGroup.alpha = a;
                chapterBox.anchoredPosition = new Vector2(0f, 20f - 18f * (1f - UIKit.Ease(Mathf.Min(1f, chapterT / 1.2f))));
                chapterTitle.rectTransform.localScale = Vector3.one * Mathf.Lerp(1.04f, 1f, UIKit.Ease(Mathf.Min(1f, chapterT / 2.5f)));
                if (chapterT >= T) { chapterT = -1f; chapterGroup.alpha = 0f; }
            }

            if (hud.activeSelf && hudTarget > 0f)
            {
                bool wantTouch = Application.isMobilePlatform || InputHub.TouchActive;
                if (touch.activeSelf != wantTouch) touch.SetActive(wantTouch);
            }
            JournalUpdate(dt);
            PickerUpdate(dt);

            // keep the safe area current (notches, rotation)
            Rect sa = UnityEngine.Screen.safeArea;
            if (UnityEngine.Screen.width > 0 && UnityEngine.Screen.height > 0)
            {
                safe.anchorMin = new Vector2(sa.xMin / UnityEngine.Screen.width, sa.yMin / UnityEngine.Screen.height);
                safe.anchorMax = new Vector2(sa.xMax / UnityEngine.Screen.width, sa.yMax / UnityEngine.Screen.height);
            }
        }

        public static string FormatTime(float seconds)
        {
            int m = Mathf.FloorToInt(seconds / 60f);
            int sec = Mathf.FloorToInt(seconds % 60f);
            return m >= 60 ? (m / 60) + " giờ " + (m % 60).ToString("00") + " phút" : m + " phút " + sec.ToString("00") + " giây";
        }
    }
}
