// Ruins of Aster — the story told in illustrated pages in a framed window (about 89 % of the screen): six pages before a
// new journey, two at dusk when chapter I ends, two at dawn in the middle of chapter II and one for each ending (the texts
// live in Core/StoryPages.cs). The menu scene behind it is blurred and dimmed. Pages only turn when the player asks ("Tiếp theo" bottom right,
// a tap / click on the picture, Space / Enter or gamepad A) so nobody is rushed; "Quay lại" / Backspace / LB go back.
// On the last page the button reads "Bắt đầu" (or "Tiếp tục" for an interlude). Esc / Start skips the rest.
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace Aster
{
    public class StoryIntro : MonoBehaviour
    {
        /// <summary>Seconds over which the picture drifts (Ken Burns); pages never turn by themselves.</summary>
        public const float PageSeconds = 14f;
        /// <summary>Share of the screen the story window may use (16:9 up to MaxAspect inside this box).</summary>
        public const float WindowSize = 0.93f;     // bản 8: larger (0.89 looked small, above all on wide phones)
        const float MaxAspect = 2.05f;             // on wide screens the window widens too (the picture is cropped a little)
        const float Dim = 0.18f;                   // how much the blurred scene round the window is darkened (was 0.38)

        struct Page { public string image, tag, title, body; public Vector2 panFrom, panTo; }

        /// <summary>Most pages one set may have (the page pips are made once).</summary>
        const int MaxPages = 14;                 // the journal replays the intro and every interlude reached

        Page[] Pages = new Page[0];
        string lastLabel = "Bắt đầu";

        static Page[] From(Aster.Core.StoryPage[] set)
        {
            int n = Mathf.Min(MaxPages, set.Length);
            var r = new Page[n];
            for (int i = 0; i < n; i++)
            {
                var p = set[i];
                r[i] = new Page { image = p.image, tag = p.tag, title = p.title, body = p.body,
                                  panFrom = new Vector2(p.fromX, p.fromY), panTo = new Vector2(p.toX, p.toY) };
            }
            return r;
        }

        // blurred snapshot of the scene behind the window
        RawImage blurImage;
        Texture2D blurTex;

        Expedition game;
        Action onDone, onShown;
        readonly Image[] pics = new Image[2];
        readonly RectTransform[] picRt = new RectTransform[2];
        int front;                       // which picture layer shows the current page
        float picFade = 1f;              // 0..1 cross-fade toward the front layer
        int page = -1;
        float pageTime, openT, closing = -1f;
        float textOut = -1f;             // >= 0 while the old page's text fades out before the new one rises in
        Text tagText, titleText, bodyText, nextLabel;
        RectTransform window, textBlock, bar;
        Image backdrop;
        Image[] pips;
        CanvasGroup group, windowGroup, textGroup;
        bool finished, shown;

        public bool Running { get { return gameObject.activeSelf && !finished; } }

        public static StoryIntro Build(RectTransform canvasRoot, Expedition g)
        {
            var rt = UIKit.Rect("Story", canvasRoot);
            UIKit.Stretch(rt);
            var s = rt.gameObject.AddComponent<StoryIntro>();
            s.game = g;
            s.Create(rt);
            rt.gameObject.SetActive(false);
            return s;
        }

        void Create(RectTransform rt)
        {
            group = UIKit.Group(this);
            // the menu scene stays visible behind the window, blurred and dimmed; it turns fully black when the story
            // hands over to the game
            blurImage = new GameObject("Blur", typeof(RectTransform)).AddComponent<RawImage>();
            blurImage.rectTransform.SetParent(rt, false);
            UIKit.Stretch(blurImage.rectTransform);
            blurImage.color = new Color(1f, 1f, 1f, 0f);
            blurImage.raycastTarget = false;
            backdrop = UIKit.Img(rt, null, new Color(0.03f, 0.022f, 0.015f, 0f), "Backdrop");
            UIKit.Stretch(backdrop.rectTransform);
            backdrop.raycastTarget = true;

            // window: the largest 16:9 box inside the central 89 % of the screen
            var area = UIKit.Rect("Window Area", rt);
            float m = (1f - WindowSize) * 0.5f;
            area.anchorMin = new Vector2(m, m);
            area.anchorMax = new Vector2(1f - m, 1f - m);
            area.offsetMin = area.offsetMax = Vector2.zero;
            var frame = UIKit.Img(area, "ui_panel", Color.white, "Window");
            frame.raycastTarget = true;
            window = frame.rectTransform;
            var fit = frame.gameObject.AddComponent<AspectRatioFitter>();
            fit.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
            fit.aspectRatio = 16f / 9f;
            windowFit = fit;
            windowArea = area;
            windowGroup = UIKit.Group(frame);

            // pictures, inset inside the gold line; each layer drifts and scales (the fitter drives the picture itself,
            // so the motion lives on its parent layer)
            var clip = UIKit.Rect("Pictures", window);
            UIKit.Stretch(clip, 10, 10, 10, 10);
            clip.gameObject.AddComponent<RectMask2D>();
            for (int i = 0; i < 2; i++)
            {
                var layer = UIKit.Rect("Layer" + i, clip);
                UIKit.Stretch(layer);
                var img = UIKit.Img(layer, null, Color.white, "Picture");
                var pf = img.gameObject.AddComponent<AspectRatioFitter>();
                pf.aspectMode = AspectRatioFitter.AspectMode.EnvelopeParent;
                pf.aspectRatio = 16f / 9f;
                pics[i] = img;
                picRt[i] = layer;
            }
            var shade = UIKit.Img(clip, null, Color.white, "Shade");
            shade.sprite = GradientSprite();
            shade.rectTransform.anchorMin = new Vector2(0f, 0f);
            shade.rectTransform.anchorMax = new Vector2(1f, 0.84f);     // bản 7: the longer pages reach half the picture
            shade.rectTransform.offsetMin = shade.rectTransform.offsetMax = Vector2.zero;
            var vig = UIKit.Img(clip, "ui_vignette", new Color(1f, 1f, 1f, 0.6f), "Vignette");
            UIKit.Stretch(vig.rectTransform);
            var orn = UIKit.Img(window, "ui_ornament_top", Color.white, "Ornament");
            UIKit.Place(orn.rectTransform, new Vector2(0.5f, 1f), new Vector2(0f, 30f), new Vector2(220f, 82f));

            // a click / tap on the picture also turns the page (the button sits above it)
            var next = UIKit.Img(window, null, new Color(0f, 0f, 0f, 0f), "Next Area");
            UIKit.Stretch(next.rectTransform);
            next.raycastTarget = true;
            var nextArea = next.gameObject.AddComponent<Button>();
            nextArea.transition = Selectable.Transition.None;
            nextArea.navigation = new Navigation { mode = Navigation.Mode.None };
            nextArea.onClick.AddListener(Next);

            // text, bottom left of the picture; it never runs past the window (body text shrinks if needed)
            textBlock = UIKit.Rect("Text", window);
            textBlock.anchorMin = new Vector2(0f, 0f);
            textBlock.anchorMax = new Vector2(0.76f, 0f);
            textBlock.pivot = new Vector2(0f, 0f);
            textBlock.offsetMin = new Vector2(58f, 104f);
            textBlock.offsetMax = new Vector2(0f, 104f + 400f);           // bản 7: longer pages (the story is told in more detail)
            textGroup = UIKit.Group(textBlock);
            tagText = UIKit.Label(textBlock, "", 22, UIKit.Muted, TextAnchor.UpperLeft, UIKit.Bold, "Tag");
            Top(tagText.rectTransform, 0f, 32f);
            titleText = UIKit.Label(textBlock, "", 46, UIKit.GoldText, TextAnchor.UpperLeft, UIKit.Title, "Title");
            Top(titleText.rectTransform, 34f, 64f);
            titleText.gameObject.AddComponent<FitOneLine>().Max = 46;
            titleText.GetComponent<FitOneLine>().Min = 30;
            bodyText = UIKit.Label(textBlock, "", 27, UIKit.Cream, TextAnchor.UpperLeft, UIKit.Body, "Body");
            bodyText.lineSpacing = 1.18f;
            Top(bodyText.rectTransform, 108f, 290f);
            bodyText.verticalOverflow = VerticalWrapMode.Truncate;
            bodyText.resizeTextForBestFit = true;
            bodyText.resizeTextMaxSize = 27;
            bodyText.resizeTextMinSize = 19;
            bodyText.supportRichText = true;
            // a soft drop shadow keeps the text readable where the picture behind it is bright
            foreach (var t in new[] { tagText, titleText, bodyText })
            {
                var sh = t.gameObject.AddComponent<Shadow>();
                sh.effectColor = new Color(0f, 0f, 0f, 0.65f);
                sh.effectDistance = new Vector2(1.6f, -1.6f);
            }

            // page pips + auto-advance bar, bottom left
            var pipRow = UIKit.Rect("Pages", window);
            pipRow.anchorMin = pipRow.anchorMax = pipRow.pivot = new Vector2(0f, 0f);
            pipRow.anchoredPosition = new Vector2(58f, 58f);
            pipRow.sizeDelta = new Vector2(460f, 22f);
            UIKit.HList(pipRow, 12).childAlignment = TextAnchor.MiddleLeft;
            pips = new Image[MaxPages];
            for (int i = 0; i < MaxPages; i++)
            {
                pips[i] = UIKit.Img(pipRow, "ui_progress_pip", new Color(1f, 1f, 1f, 0.3f), "Pip" + i);
                UIKit.Size(pips[i], 20, 20);
            }
            var track = UIKit.Img(window, null, new Color(1f, 1f, 1f, 0f), "Timer Track");          // hidden: pages wait for the player
            track.rectTransform.anchorMin = track.rectTransform.anchorMax = track.rectTransform.pivot = new Vector2(0f, 0f);
            track.rectTransform.anchoredPosition = new Vector2(58f, 40f);
            track.rectTransform.sizeDelta = new Vector2(320f, 4f);
            var fill = UIKit.Img(track.rectTransform, null, new Color(0f, 0f, 0f, 0f), "Timer");
            bar = fill.rectTransform;
            bar.anchorMin = new Vector2(0f, 0f);
            bar.anchorMax = new Vector2(0f, 1f);
            bar.pivot = new Vector2(0f, 0.5f);
            bar.offsetMin = bar.offsetMax = Vector2.zero;

            // "Tiếp theo" (next page), bottom right inside the window
            // (bản 8: both buttons the same size, whatever their labels)
            var nextButton = UIKit.Button(window, "Tiếp theo", Style.Secondary, Next, "next", "Next");
            UIKit.Place((RectTransform)nextButton.transform, new Vector2(1f, 0f), new Vector2(-40f, 34f), new Vector2(ButtonWidth, 74f));
            nextButton.navigation = new Navigation { mode = Navigation.Mode.None };
            nextLabel = nextButton.transform.Find("Label").GetComponent<Text>();
            nextRt = (RectTransform)nextButton.transform;
            // "Quay lại" (previous page), left of it
            backButton = UIKit.Button(window, "Quay lại", Style.Secondary, Back, "back", "Back");
            UIKit.Place((RectTransform)backButton.transform, new Vector2(1f, 0f), new Vector2(-40f - ButtonWidth - 20f, 34f), new Vector2(ButtonWidth, 74f));
            backButton.navigation = new Navigation { mode = Navigation.Mode.None };
        }

        Button backButton;
        RectTransform nextRt, windowArea;
        AspectRatioFitter windowFit;
        const float ButtonWidth = 250f;

        void LateUpdate()
        {
            // the window follows the screen's shape between 16:9 and MaxAspect (the pictures cover it either way)
            if (windowFit != null && windowArea != null)
            {
                var r = windowArea.rect;
                if (r.height > 1f)
                {
                    float want = Mathf.Clamp(r.width / r.height, 16f / 9f, MaxAspect);
                    if (Mathf.Abs(windowFit.aspectRatio - want) > 0.001f) windowFit.aspectRatio = want;
                }
            }
        }

        void Back()
        {
            if (closing >= 0f || page <= 0) return;
            ShowPage(page - 1);
        }

        /// <summary>Grabs the frame behind the story (after it has been drawn) and blurs it by repeated half-size
        /// downsampling, which is cheap on every GPU, phones included.</summary>
        IEnumerator CaptureBlur()
        {
            yield return new WaitForEndOfFrame();
            // render the world camera (the menu view, without any UI) into a small texture, then blur it by repeated
            // half-size downsampling — cheap on every GPU, phones included
            Camera cam = game != null && game.Player != null ? game.Player.Cam : Camera.main;
            if (cam == null) yield break;
            int w = Mathf.Max(64, Screen.width / 2), h = Mathf.Max(36, Screen.height / 2);
            var a = RenderTexture.GetTemporary(w, h, 24);
            a.filterMode = FilterMode.Bilinear;
            var keep = cam.targetTexture;
            cam.targetTexture = a;
            cam.Render();
            cam.targetTexture = keep;
            // bản 8: only a light softening (no halving at all): the scene behind the window is just out of focus, with a
            // fine grain on top, not smeared into blobs
            for (int i = 0; i < 0; i++)
            {
                var b = RenderTexture.GetTemporary(Mathf.Max(8, a.width / 2), Mathf.Max(8, a.height / 2), 0);
                b.filterMode = FilterMode.Bilinear;
                Graphics.Blit(a, b);
                RenderTexture.ReleaseTemporary(a);
                a = b;
            }
            // a small copy blurred on the CPU (a few box passes, edges clamped): the GPU half-size chain alone left the
            // blur blocky and uneven, sharp-looking in some places and smeared in others
            var keepActive = RenderTexture.active;
            RenderTexture.active = a;
            if (blurTex == null || blurTex.width != a.width || blurTex.height != a.height)
            {
                if (blurTex != null) Destroy(blurTex);
                blurTex = new Texture2D(a.width, a.height, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp, name = "Story Blur" };
            }
            blurTex.ReadPixels(new Rect(0, 0, a.width, a.height), 0, 0, false);
            RenderTexture.active = keepActive;
            RenderTexture.ReleaseTemporary(a);
            var px = blurTex.GetPixels32();
            BoxBlur(px, blurTex.width, blurTex.height, 1, 3);
            // fine film grain: the eye reads it as frosted glass rather than a blurry photo
            var rng = new System.Random(7);
            for (int i = 0; i < px.Length; i++)
            {
                int g = rng.Next(-9, 10);
                var c = px[i];
                px[i] = new Color32((byte)Mathf.Clamp(c.r + g, 0, 255), (byte)Mathf.Clamp(c.g + g, 0, 255), (byte)Mathf.Clamp(c.b + g, 0, 255), 255);
            }
            blurTex.SetPixels32(px);
            blurTex.Apply(false);
            blurImage.texture = blurTex;
        }

        /// <summary>Separable box blur, repeated (3 passes approximate a Gaussian); edges clamp so the border is as soft as
        /// the middle.</summary>
        static void BoxBlur(Color32[] px, int w, int h, int r, int passes)
        {
            var tmp = new Color32[px.Length];
            int n = 2 * r + 1;
            for (int pass = 0; pass < passes; pass++)
            {
                for (int y = 0; y < h; y++)                                  // horizontal: px -> tmp
                {
                    int row = y * w;
                    for (int x = 0; x < w; x++)
                    {
                        int sr = 0, sg = 0, sb = 0;
                        for (int k = -r; k <= r; k++)
                        {
                            var c = px[row + Mathf.Clamp(x + k, 0, w - 1)];
                            sr += c.r; sg += c.g; sb += c.b;
                        }
                        tmp[row + x] = new Color32((byte)(sr / n), (byte)(sg / n), (byte)(sb / n), 255);
                    }
                }
                for (int y = 0; y < h; y++)                                  // vertical: tmp -> px
                {
                    for (int x = 0; x < w; x++)
                    {
                        int sr = 0, sg = 0, sb = 0;
                        for (int k = -r; k <= r; k++)
                        {
                            var c = tmp[Mathf.Clamp(y + k, 0, h - 1) * w + x];
                            sr += c.r; sg += c.g; sb += c.b;
                        }
                        px[y * w + x] = new Color32((byte)(sr / n), (byte)(sg / n), (byte)(sb / n), 255);
                    }
                }
            }
        }

        void OnDestroy()
        {
            if (blurTex != null) Destroy(blurTex);
        }

        static void Top(RectTransform rt, float top, float height)
        {
            rt.anchorMin = new Vector2(0f, 1f);
            rt.anchorMax = new Vector2(1f, 1f);
            rt.pivot = new Vector2(0.5f, 1f);
            rt.offsetMin = new Vector2(0f, -top - height);
            rt.offsetMax = new Vector2(0f, -top);
        }

        static Sprite GradientSprite()
        {
            var tex = new Texture2D(1, 64, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            for (int y = 0; y < 64; y++)
            {
                float k = y / 63f;                       // 0 bottom .. 1 top
                // a dark plateau under the text (bottom two thirds), then a soft fade into the picture
                float a = k < 0.64f ? 0.86f - 0.1f * (k / 0.64f) : Mathf.Pow(1f - (k - 0.64f) / 0.36f, 1.6f) * 0.76f;
                tex.SetPixel(0, y, new Color(0.04f, 0.03f, 0.02f, a));
            }
            tex.Apply();
            return Sprite.Create(tex, new Rect(0, 0, 1, 64), new Vector2(0.5f, 0.5f));
        }

        /// <summary>Opens the story. <paramref name="whenShown"/> runs once the window has settled (fade the menu there);
        /// <paramref name="done"/> runs when the story has faded to black (start the game there).</summary>
        public void Play(Action whenShown, Action done)
        {
            Play(Aster.Core.StoryPages.Intro(game != null ? game.State : null), "Bắt đầu", whenShown, done);
        }

        /// <summary>Opens any page set (an interlude in the middle of the journey, an epilogue page); the last page's
        /// button reads <paramref name="finalLabel"/>.</summary>
        public void Play(Aster.Core.StoryPage[] set, string finalLabel, Action whenShown, Action done)
        {
            Pages = From(set);
            lastLabel = string.IsNullOrEmpty(finalLabel) ? "Tiếp tục" : finalLabel;
            for (int i = 0; i < pips.Length; i++) pips[i].gameObject.SetActive(i < Pages.Length);
            if (Pages.Length == 0) { if (whenShown != null) whenShown(); if (done != null) done(); return; }
            onDone = done;
            onShown = whenShown;
            finished = false;
            shown = false;
            closing = -1f;
            textOut = -1f;
            openT = 0f;
            gameObject.SetActive(true);
            transform.SetAsLastSibling();
            if (UnityEngine.EventSystems.EventSystem.current != null)
                UnityEngine.EventSystems.EventSystem.current.SetSelectedGameObject(null);
            group.alpha = 1f;
            windowGroup.alpha = 0f;
            textGroup.alpha = 1f;
            window.localScale = Vector3.one * 0.94f;
            SetBackdrop(0f);
            page = -1;
            for (int i = 0; i < 2; i++) { pics[i].sprite = null; pics[i].color = new Color(1f, 1f, 1f, 0f); }
            blurImage.texture = null;
            blurImage.color = new Color(1f, 1f, 1f, 0f);
            StartCoroutine(CaptureBlur());
            ShowPage(0);
        }

        void SetBackdrop(float a)
        {
            var c = backdrop.color;
            c.a = a;
            backdrop.color = c;
        }

        void ShowPage(int k)
        {
            page = k;
            pageTime = 0f;
            var p = Pages[k];
            front = 1 - front;
            pics[front].sprite = Picture(p.image);
            picRt[front].SetAsLastSibling();
            picRt[front].localScale = Vector3.one * 1.045f;
            picRt[front].anchoredPosition = p.panFrom;
            picFade = 0f;
            if (k == 0) ApplyText();
            else textOut = 0f;
            if (k > 0 && game != null) game.Sound.UI("page_turn");
        }

        /// <summary>A story picture: imported as a sprite, or (a freshly added file Unity imported as a plain texture) wrapped
        /// into one.</summary>
        static Sprite Picture(string name)
        {
            var sp = Resources.Load<Sprite>("UI/Story/" + name);
            if (sp != null) return sp;
            var tex = Resources.Load<Texture2D>("UI/Story/" + name);
            if (tex == null) tex = Resources.Load<Texture2D>("UI/Story/Story0");
            return tex == null ? null : Sprite.Create(tex, new Rect(0, 0, tex.width, tex.height), new Vector2(0.5f, 0.5f));
        }

        void ApplyText()
        {
            var p = Pages[page];
            tagText.text = p.tag;
            titleText.text = p.title;
            bodyText.text = p.body;
            FadeIn.Play(textBlock, 0.9f, 16f);
            nextLabel.text = page == Pages.Length - 1 ? lastLabel : "Tiếp theo";
            if (backButton != null) backButton.gameObject.SetActive(page > 0);
        }

        void Next()
        {
            if (closing >= 0f || page < 0) return;
            if (page < Pages.Length - 1) ShowPage(page + 1);
            else Skip();
        }

        void Skip()
        {
            if (closing >= 0f) return;
            closing = 0f;
        }

        void Update()
        {
            float dt = Time.unscaledDeltaTime;
            if (closing < 0f)
            {
                // open: the menu scene dims, the window fades in and settles from 94 % to full size
                openT = Mathf.Min(1f, openT + dt / 0.5f);
                float e = 1f - (1f - openT) * (1f - openT) * (1f - openT);
                windowGroup.alpha = e;
                window.localScale = Vector3.one * Mathf.Lerp(0.94f, 1f, e);
                SetBackdrop(Dim * e);
                if (!shown && openT >= 1f)
                {
                    shown = true;
                    var s = onShown;
                    onShown = null;
                    if (s != null) s();
                }
                var kb = Keyboard.current;
                var pad = Gamepad.current;
                if (kb != null && kb.escapeKey.wasPressedThisFrame) Skip();
                else if (kb != null && (kb.spaceKey.wasPressedThisFrame || kb.enterKey.wasPressedThisFrame || kb.eKey.wasPressedThisFrame || kb.rightArrowKey.wasPressedThisFrame)) Next();
                else if (kb != null && (kb.backspaceKey.wasPressedThisFrame || kb.leftArrowKey.wasPressedThisFrame)) Back();
                else if (pad != null && (pad.startButton.wasPressedThisFrame || pad.buttonEast.wasPressedThisFrame)) Skip();
                else if (pad != null && pad.buttonSouth.wasPressedThisFrame) Next();
                else if (pad != null && pad.leftShoulder.wasPressedThisFrame) Back();
                pageTime += dt;                        // drives the picture drift only: pages never turn by themselves
                if (blurImage.texture != null) blurImage.color = new Color(1f, 1f, 1f, Mathf.MoveTowards(blurImage.color.a, 1f, dt / 0.35f));
            }
            else
            {
                // close: the window fades and sinks back while the backdrop goes to black, then the game fades in
                closing += dt;
                float c = Mathf.Clamp01(closing / 0.8f);
                float e = c * c * (3f - 2f * c);
                windowGroup.alpha = Mathf.Min(windowGroup.alpha, 1f - Mathf.Clamp01(closing / 0.55f));
                window.localScale = Vector3.one * Mathf.Lerp(1f, 0.97f, e);
                SetBackdrop(Mathf.Max(backdrop.color.a, Mathf.Lerp(Dim, 1f, e)));
                if (closing >= 0.8f && !finished)
                {
                    finished = true;
                    if (onShown != null) { var s = onShown; onShown = null; s(); }
                    var d = onDone;
                    onDone = null;
                    if (d != null) d();
                    gameObject.SetActive(false);
                    return;
                }
            }
            if (textOut >= 0f)
            {
                var fi = textBlock.GetComponent<FadeIn>();
                if (fi != null) fi.enabled = false;
                textOut += dt;
                textGroup.alpha = Mathf.Min(textGroup.alpha, 1f - Mathf.Clamp01(textOut / 0.25f));
                if (textOut >= 0.25f) { textOut = -1f; ApplyText(); }
            }
            // cross-fade and Ken Burns drift (the outgoing layer keeps drifting so nothing stops abruptly)
            picFade = Mathf.MoveTowards(picFade, 1f, dt / 1.1f);
            float f = picFade * picFade * (3f - 2f * picFade);
            pics[front].color = new Color(1f, 1f, 1f, f);
            pics[1 - front].color = new Color(1f, 1f, 1f, picFade < 1f && pics[1 - front].sprite != null ? 1f : 0f);
            if (page >= 0)
            {
                var p = Pages[page];
                float k = Mathf.Clamp01(pageTime / (PageSeconds + 1.5f));
                float e = k * k * (3f - 2f * k);
                picRt[front].localScale = Vector3.one * Mathf.Lerp(1.045f, 1.11f, e);
                picRt[front].anchoredPosition = Vector2.Lerp(p.panFrom, p.panTo, e);
                picRt[1 - front].localScale *= 1f + dt * 0.006f;
            }
            float pk = 1f - Mathf.Exp(-dt * 10f);
            for (int i = 0; i < pips.Length; i++)
            {
                var want = i == page ? UIKit.GoldText : new Color(1f, 1f, 1f, i < page ? 0.6f : 0.3f);
                pips[i].color = Color.Lerp(pips[i].color, want, pk);
                pips[i].rectTransform.localScale = Vector3.one * Mathf.Lerp(pips[i].rectTransform.localScale.x, i == page ? 1.15f : 0.9f, pk);
            }
        }
    }
}
