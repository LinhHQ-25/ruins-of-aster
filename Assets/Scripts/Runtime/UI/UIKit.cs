// Ruins of Aster — small uGUI toolkit: loads the generated sprites/fonts and builds consistent widgets in code.
using System;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace Aster
{
    public enum Style { Primary, Secondary, Ghost, Round }

    public static class UIKit
    {
        public static Font Body, Bold, Title;
        /// <summary>Played by every button built with UIKit.Button (set by ExpeditionUI).</summary>
        public static System.Action Click;
        // aged-temple palette: weathered dark sandstone, worn antique brass, faded parchment, moss green
        public static readonly Color Panel = Hex("231C15"), Gold = Hex("B8955A"), Cream = Hex("EADBC0"), Muted = Hex("A99F8B"),
            GoldText = Hex("D4AE68"), Dark = Hex("1B150F"), Card = Hex("362D23"), Success = Hex("6E9A55"), Paper = Hex("E2D2AE"), Ink = Hex("3A2A18");

        static readonly System.Collections.Generic.Dictionary<string, Sprite> cache = new System.Collections.Generic.Dictionary<string, Sprite>();

        public static Color Hex(string h)
        {
            Color c;
            ColorUtility.TryParseHtmlString("#" + h, out c);
            return c;
        }

        public static void Load()
        {
            Body = Resources.Load<Font>("Fonts/Body");
            Bold = Resources.Load<Font>("Fonts/BodyBold");
            Title = Resources.Load<Font>("Fonts/Title");
            if (Body == null) Body = Font.CreateDynamicFontFromOSFont(new[] { "Roboto", "Arial", "Noto Sans" }, 32);
            if (Bold == null) Bold = Body;
            if (Title == null) Title = Bold;
        }

        public static Sprite S(string name)
        {
            Sprite s;
            if (cache.TryGetValue(name, out s)) return s;
            s = Resources.Load<Sprite>("UI/Sprites/" + name);
            if (s == null) s = Resources.Load<Sprite>("UI/Icons/" + name);
            if (s == null) s = Resources.Load<Sprite>("UI/Items/" + name);
            if (s == null && name == "ui_progress_ring") s = Ring();
            if (s == null) Debug.LogWarning("ASTER UI: missing sprite " + name);
            cache[name] = s;
            return s;
        }

        /// <summary>Inventory picture of an item: always the render of the real mesh in UI/Items (an icon with the same
        /// name in UI/Icons, e.g. the line-art "journal" glyph, must not shadow it).</summary>
        public static Sprite ItemSprite(string name)
        {
            Sprite s;
            string key = "item:" + name;
            if (cache.TryGetValue(key, out s)) return s;
            s = Resources.Load<Sprite>("UI/Items/" + name);
            if (s == null) s = S(name);
            cache[key] = s;
            return s;
        }

        public static Image ItemImg(Transform parent, string item, Color color, string name = "Item")
        {
            var img = Img(parent, null, color, name);
            img.sprite = ItemSprite(item);
            img.preserveAspect = true;
            return img;
        }

        public static RectTransform Rect(string name, Transform parent)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.layer = 5;
            var rt = (RectTransform)go.transform;
            rt.SetParent(parent, false);
            return rt;
        }

        public static RectTransform Stretch(RectTransform rt, float left = 0, float bottom = 0, float right = 0, float top = 0)
        {
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = new Vector2(left, bottom);
            rt.offsetMax = new Vector2(-right, -top);
            return rt;
        }

        /// <summary>anchor = pivot = a (0..1 each axis), position relative to it, fixed size.</summary>
        public static RectTransform Place(RectTransform rt, Vector2 a, Vector2 pos, Vector2 size)
        {
            rt.anchorMin = rt.anchorMax = a;
            rt.pivot = a;
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            return rt;
        }

        public static Image Img(Transform parent, string sprite, Color color, string name = "Image")
        {
            var rt = Rect(name, parent);
            var img = rt.gameObject.AddComponent<Image>();
            img.sprite = sprite != null ? S(sprite) : null;
            img.color = color;
            if (img.sprite != null && img.sprite.border.sqrMagnitude > 0f) img.type = Image.Type.Sliced;
            img.raycastTarget = false;
            return img;
        }

        public static Text Label(Transform parent, string text, int size, Color color, TextAnchor anchor = TextAnchor.MiddleLeft, Font font = null, string name = "Text")
        {
            var rt = Rect(name, parent);
            var t = rt.gameObject.AddComponent<Text>();
            t.font = font ?? Body;
            t.text = text;
            t.fontSize = size;
            t.color = color;
            t.alignment = anchor;
            t.horizontalOverflow = HorizontalWrapMode.Wrap;
            t.verticalOverflow = VerticalWrapMode.Overflow;
            t.lineSpacing = 1.12f;
            t.supportRichText = true;
            t.raycastTarget = false;
            return t;
        }

        public static Button Button(Transform parent, string label, Style style, UnityAction onClick, string icon = null, string name = null)
        {
            string sprite = style == Style.Primary ? "ui_button_primary" : style == Style.Secondary ? "ui_button_secondary" :
                style == Style.Ghost ? "ui_button_ghost" : "ui_button_round";
            var img = Img(parent, sprite, Color.white, name ?? ("Button " + label));
            img.raycastTarget = true;
            var b = img.gameObject.AddComponent<Button>();
            b.targetGraphic = img;
            var colors = b.colors;
            colors.normalColor = Color.white;
            colors.highlightedColor = new Color(1.08f, 1.06f, 1f);
            colors.pressedColor = new Color(0.82f, 0.8f, 0.76f);
            colors.selectedColor = new Color(1.12f, 1.08f, 0.98f);
            colors.disabledColor = new Color(0.55f, 0.55f, 0.55f, 0.6f);
            colors.fadeDuration = 0.08f;
            b.colors = colors;
            var nav = b.navigation;
            nav.mode = Navigation.Mode.Automatic;
            b.navigation = nav;
            b.onClick.AddListener(() => { if (Click != null) Click(); });
            if (onClick != null) b.onClick.AddListener(onClick);
            Color textColor = style == Style.Primary ? Dark : Cream;
            if (style == Style.Round)
            {
                if (icon != null)
                {
                    var ic = Img(img.transform, icon, Cream, "Icon");
                    Stretch(ic.rectTransform, 26, 26, 26, 26);
                }
            }
            else
            {
                float pad = 26f;
                if (icon != null)
                {
                    var ic = Img(img.transform, icon, textColor, "Icon");
                    ic.rectTransform.anchorMin = new Vector2(0, 0.5f);
                    ic.rectTransform.anchorMax = new Vector2(0, 0.5f);
                    ic.rectTransform.pivot = new Vector2(0, 0.5f);
                    ic.rectTransform.anchoredPosition = new Vector2(22, 0);
                    ic.rectTransform.sizeDelta = new Vector2(38, 38);
                    pad = 70f;
                }
                var t = Label(img.transform, label, 30, textColor, icon != null ? TextAnchor.MiddleLeft : TextAnchor.MiddleCenter, Bold, "Label");
                Stretch(t.rectTransform, pad, 4, 22, 4);
                var fit = t.gameObject.AddComponent<FitOneLine>();
                fit.Max = 30;
                fit.Min = 17;
            }
            return b;
        }

        /// <summary>A standalone button (one or two in a row, not part of a list): its width follows its label (never wider
        /// than it was built, never narrower than minWidth) and icon + label sit centred as one group, so a short label
        /// does not leave a wide empty stretch. Rows of such buttons should not force-expand their children.</summary>
        public static Button Compact(Button b, float minWidth = 200f)
        {
            if (b == null) return b;
            if (b.transform.parent != null && b.transform.parent.GetComponent<HorizontalOrVerticalLayoutGroup>() != null) Size(b);
            var f = b.GetComponent<ButtonFit>();
            if (f == null) f = b.gameObject.AddComponent<ButtonFit>();
            f.MinWidth = minWidth;
            return b;
        }

        /// <summary>Compact() for the buttons of a row: the row stops stretching them and keeps them centred.</summary>
        public static void CompactRow(RectTransform row, float minWidth = 200f)
        {
            var h = row.GetComponent<HorizontalLayoutGroup>();
            if (h != null) { h.childForceExpandWidth = false; h.childAlignment = TextAnchor.MiddleCenter; }
            foreach (Transform c in row)
            {
                var b = c.GetComponent<Button>();
                if (b != null) Compact(b, minWidth);
            }
        }

        public static void SetLabel(Button b, string text)
        {
            var t = b.transform.Find("Label");
            if (t != null) t.GetComponent<Text>().text = text;
        }

        public static RectTransform PanelBox(Transform parent, Vector2 size, string name, bool gold = true)
        {
            var img = Img(parent, gold ? "ui_panel" : "ui_panel_plain", Color.white, name);
            img.raycastTarget = true;
            var rt = img.rectTransform;
            Place(rt, new Vector2(0.5f, 0.5f), Vector2.zero, size);
            return rt;
        }

        public static Image Dim(Transform parent, float alpha = 0.62f)
        {
            var img = Img(parent, null, new Color(0.06f, 0.045f, 0.03f, alpha), "Dim");
            img.raycastTarget = true;
            Stretch(img.rectTransform);
            return img;
        }

        public static Slider Slider(Transform parent, string label, float value, Action<float> changed, float min = 0f, float max = 1f)
        {
            var row = Rect("Row " + label, parent);
            var le = row.gameObject.AddComponent<LayoutElement>();
            le.preferredHeight = 72;
            var t = Label(row, label, 28, Cream, TextAnchor.MiddleLeft);
            t.rectTransform.anchorMin = new Vector2(0, 0);
            t.rectTransform.anchorMax = new Vector2(0.42f, 1);
            t.rectTransform.offsetMin = t.rectTransform.offsetMax = Vector2.zero;
            var area = Rect("Slider", row);
            area.anchorMin = new Vector2(0.44f, 0.5f);
            area.anchorMax = new Vector2(1f, 0.5f);
            area.sizeDelta = new Vector2(-20, 44);
            area.anchoredPosition = new Vector2(-10, 0);
            var track = Img(area, "ui_slider_track", Color.white, "Track");
            Stretch(track.rectTransform, 0, 10, 0, 10);
            var fillArea = Rect("Fill Area", area);
            Stretch(fillArea, 0, 10, 0, 10);
            var fill = Img(fillArea, "ui_slider_fill", Color.white, "Fill");
            fill.rectTransform.anchorMin = Vector2.zero;
            fill.rectTransform.anchorMax = new Vector2(0, 1);
            fill.rectTransform.sizeDelta = Vector2.zero;
            var handleArea = Rect("Handle Area", area);
            Stretch(handleArea, 16, 0, 16, 0);
            var handle = Img(handleArea, "ui_slider_handle", Color.white, "Handle");
            handle.rectTransform.sizeDelta = new Vector2(48, 4);           // the slider stretches the handle to the 44 px area
            handle.raycastTarget = true;
            var s = area.gameObject.AddComponent<Slider>();
            s.fillRect = fill.rectTransform;
            s.handleRect = handle.rectTransform;
            s.targetGraphic = handle;
            s.minValue = min;
            s.maxValue = max;
            s.value = value;
            s.direction = UnityEngine.UI.Slider.Direction.LeftToRight;
            if (changed != null) s.onValueChanged.AddListener(v => changed(v));
            // whole row is draggable on touch screens
            track.raycastTarget = true;
            return s;
        }

        public static Toggle Toggle(Transform parent, string label, bool value, Action<bool> changed)
        {
            var row = Rect("Row " + label, parent);
            var le = row.gameObject.AddComponent<LayoutElement>();
            le.preferredHeight = 72;
            var t = Label(row, label, 28, Cream, TextAnchor.MiddleLeft);
            t.rectTransform.anchorMin = new Vector2(0, 0);
            t.rectTransform.anchorMax = new Vector2(0.75f, 1);
            t.rectTransform.offsetMin = t.rectTransform.offsetMax = Vector2.zero;
            var box = Img(row, "ui_slot", Color.white, "Box");
            box.raycastTarget = true;
            Place(box.rectTransform, new Vector2(1, 0.5f), new Vector2(-10, 0), new Vector2(64, 64));
            var check = Img(box.transform, "check", GoldText, "Check");
            Stretch(check.rectTransform, 14, 14, 14, 14);
            var tg = row.gameObject.AddComponent<Toggle>();
            tg.targetGraphic = box;
            tg.graphic = check;
            tg.isOn = value;
            if (changed != null) tg.onValueChanged.AddListener(v => changed(v));
            return tg;
        }

        public static VerticalLayoutGroup VList(RectTransform rt, float spacing, RectOffset pad = null, bool expandH = true)
        {
            var v = rt.gameObject.AddComponent<VerticalLayoutGroup>();
            v.spacing = spacing;
            v.padding = pad ?? new RectOffset(0, 0, 0, 0);
            v.childControlWidth = true;
            v.childControlHeight = true;
            v.childForceExpandWidth = expandH;
            v.childForceExpandHeight = false;
            v.childAlignment = TextAnchor.UpperCenter;
            return v;
        }

        public static HorizontalLayoutGroup HList(RectTransform rt, float spacing, RectOffset pad = null)
        {
            var h = rt.gameObject.AddComponent<HorizontalLayoutGroup>();
            h.spacing = spacing;
            h.padding = pad ?? new RectOffset(0, 0, 0, 0);
            h.childControlWidth = true;
            h.childControlHeight = true;
            h.childForceExpandWidth = false;
            h.childForceExpandHeight = true;
            h.childAlignment = TextAnchor.MiddleCenter;
            return h;
        }

        public static LayoutElement Size(Component c, float w = -1, float h = -1, float flexW = -1)
        {
            var le = c.GetComponent<LayoutElement>();
            if (le == null) le = c.gameObject.AddComponent<LayoutElement>();
            if (w >= 0) le.preferredWidth = w;
            if (h >= 0) le.preferredHeight = h;
            if (flexW >= 0) le.flexibleWidth = flexW;
            return le;
        }

        /// <summary>Removes the children now (hidden and detached at once; destroyed at the end of the frame), so a rebuild
        /// can select its new controls in the same frame.</summary>
        public static void Clear(Transform t)
        {
            for (int i = t.childCount - 1; i >= 0; i--)
            {
                var go = t.GetChild(i).gameObject;
                go.SetActive(false);
                go.transform.SetParent(null, false);
                UnityEngine.Object.Destroy(go);
            }
        }

        public static CanvasGroup Group(Component c)
        {
            var g = c.GetComponent<CanvasGroup>();
            if (g == null) g = c.gameObject.AddComponent<CanvasGroup>();
            return g;
        }

        static Sprite ring;

        /// <summary>White anti-aliased ring for radial progress (Image.Type.Filled). Drawn in code when the kit has no
        /// ui_progress_ring sprite.</summary>
        public static Sprite Ring()
        {
            if (ring != null) return ring;
            var s = Resources.Load<Sprite>("UI/Sprites/ui_progress_ring");
            if (s != null) return ring = s;
            const int N = 128;
            var tex = new Texture2D(N, N, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear, name = "ui_progress_ring (code)" };
            var px = new Color32[N * N];
            float c = (N - 1) * 0.5f, outer = N * 0.5f - 2f, width = 10f, mid = outer - width * 0.5f;
            for (int y = 0; y < N; y++)
                for (int x = 0; x < N; x++)
                {
                    float d = Mathf.Sqrt((x - c) * (x - c) + (y - c) * (y - c));
                    float a = Mathf.Clamp01(width * 0.5f - Mathf.Abs(d - mid) + 0.5f);
                    px[y * N + x] = new Color32(255, 255, 255, (byte)(a * 255f));
                }
            tex.SetPixels32(px);
            tex.Apply(false, true);
            return ring = Sprite.Create(tex, new Rect(0, 0, N, N), new Vector2(0.5f, 0.5f), 100f);
        }

        /// <summary>Radial fill image (progress ring) around its centre, clockwise from the top.</summary>
        public static Image RingImage(Transform parent, Color color, string name = "Ring")
        {
            var img = Img(parent, null, color, name);
            img.sprite = Ring();
            img.type = Image.Type.Filled;
            img.fillMethod = Image.FillMethod.Radial360;
            img.fillOrigin = (int)Image.Origin360.Top;
            img.fillClockwise = true;
            img.fillAmount = 0f;
            return img;
        }

        /// <summary>Vertical scroll list filling `area`: returns the content rect (vertical layout, grows with its children).
        /// Drag, wheel and gamepad navigation scroll it.</summary>
        public static RectTransform Scroll(RectTransform area, float spacing, RectOffset pad = null)
        {
            var view = Rect("Viewport", area);
            Stretch(view);
            view.gameObject.AddComponent<RectMask2D>();
            var hit = view.gameObject.AddComponent<Image>();
            hit.color = new Color(0f, 0f, 0f, 0f);
            hit.raycastTarget = true;
            var content = Rect("Content", view);
            content.anchorMin = new Vector2(0f, 1f);
            content.anchorMax = new Vector2(1f, 1f);
            content.pivot = new Vector2(0.5f, 1f);
            content.offsetMin = content.offsetMax = Vector2.zero;
            var v = VList(content, spacing, pad);
            v.childAlignment = TextAnchor.UpperLeft;
            var fit = content.gameObject.AddComponent<ContentSizeFitter>();
            fit.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
            var sr = area.gameObject.AddComponent<ScrollRect>();
            sr.content = content;
            sr.viewport = view;
            sr.horizontal = false;
            sr.vertical = true;
            sr.movementType = ScrollRect.MovementType.Elastic;
            sr.elasticity = 0.08f;
            sr.inertia = true;
            sr.decelerationRate = 0.1f;
            sr.scrollSensitivity = 42f;
            return content;
        }

        /// <summary>Text that sizes itself to its wrapped content inside a layout group.</summary>
        public static Text Para(Transform parent, string text, int size, Color color, Font font = null, TextAnchor anchor = TextAnchor.UpperLeft, string name = "Text")
        {
            var t = Label(parent, text, size, color, anchor, font, name);
            t.horizontalOverflow = HorizontalWrapMode.Wrap;
            t.verticalOverflow = VerticalWrapMode.Overflow;
            return t;
        }

        public static float Ease(float k) { k = Mathf.Clamp01(k); return 1f - (1f - k) * (1f - k) * (1f - k); }
        public static float SmoothK(float k) { k = Mathf.Clamp01(k); return k * k * (3f - 2f * k); }
    }

    /// <summary>Keeps a label on one line inside its rect by shrinking the font (Unity's Best Fit only works with wrapping,
    /// which let long button labels spill out of the button). Wraps only if even the smallest size does not fit.</summary>
    public class FitOneLine : MonoBehaviour
    {
        public int Max = 30, Min = 17;
        Text text;
        string last;
        float lastWidth = -1f;

        void OnEnable() { text = GetComponent<Text>(); lastWidth = -1f; }

        void LateUpdate()
        {
            if (text == null) return;
            float w = ((RectTransform)transform).rect.width;
            if (w <= 1f || (text.text == last && Mathf.Approximately(w, lastWidth))) return;
            last = text.text;
            lastWidth = w;
            text.resizeTextForBestFit = false;
            text.horizontalOverflow = HorizontalWrapMode.Overflow;
            int size = Max;
            text.fontSize = size;
            while (size > Min && text.preferredWidth > w)
            {
                size--;
                text.fontSize = size;
            }
            if (text.preferredWidth > w) text.horizontalOverflow = HorizontalWrapMode.Wrap;
        }
    }

    /// <summary>Sizes a standalone button to its label and centres icon + label (see UIKit.Compact). Re-fits whenever the
    /// label text changes.</summary>
    public class ButtonFit : MonoBehaviour
    {
        public float MinWidth = 200f, Pad = 40f, Gap = 12f;
        Text label;
        RectTransform icon;
        FitOneLine fit;
        LayoutElement le;
        float maxWidth = -1f;
        string last;

        void LateUpdate()
        {
            if (label == null)
            {
                var lt = transform.Find("Label");
                if (lt == null) return;
                label = lt.GetComponent<Text>();
                var it = transform.Find("Icon");
                icon = it != null ? (RectTransform)it : null;
                fit = label.GetComponent<FitOneLine>();
                le = GetComponent<LayoutElement>();
            }
            var rt = (RectTransform)transform;
            if (maxWidth < 0f)
            {
                maxWidth = le != null ? (le.preferredWidth > 0f ? le.preferredWidth : ((RectTransform)transform.parent).rect.width) : rt.rect.width;
                if (maxWidth <= 1f) { maxWidth = -1f; return; }       // not laid out yet
            }
            if (label.text == last) return;
            last = label.text;
            if (fit != null) label.fontSize = fit.Max;
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            float iconW = icon != null ? icon.sizeDelta.x + Gap : 0f;
            float textW = Mathf.Ceil(label.preferredWidth) + 4f;
            float w = Mathf.Clamp(textW + iconW + 2f * Pad, Mathf.Min(MinWidth, maxWidth), maxWidth);
            textW = Mathf.Min(textW, w - iconW - 2f * Pad);
            if (le != null) le.preferredWidth = w;
            else rt.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, w);
            // icon + label centred as one group
            float start = -(textW + iconW) * 0.5f;
            var lr = label.rectTransform;
            lr.anchorMin = lr.anchorMax = new Vector2(0.5f, 0.5f);
            lr.pivot = new Vector2(0f, 0.5f);
            lr.sizeDelta = new Vector2(textW, rt.rect.height - 8f);
            lr.anchoredPosition = new Vector2(start + iconW, 0f);
            label.alignment = TextAnchor.MiddleCenter;
            if (icon != null)
            {
                icon.anchorMin = icon.anchorMax = new Vector2(0.5f, 0.5f);
                icon.pivot = new Vector2(0f, 0.5f);
                icon.anchoredPosition = new Vector2(start, 0f);
            }
        }
    }

    /// <summary>Opens a screen with a quick fade + settle (alpha 0 -> 1, panel 96.5 % -> 100 %) and closes it with a shorter
    /// fade; uses unscaled time because the game is paused behind panels.</summary>
    public class ScreenFx : MonoBehaviour
    {
        CanvasGroup group;
        RectTransform panel;
        float t;
        int dir;

        public static ScreenFx For(GameObject screen)
        {
            var fx = screen.GetComponent<ScreenFx>();
            if (fx == null) fx = screen.AddComponent<ScreenFx>();
            if (fx.group == null)
            {
                fx.group = UIKit.Group(fx);
                fx.panel = screen.transform.Find("Panel") as RectTransform;
            }
            return fx;
        }

        public void Show()
        {
            gameObject.SetActive(true);
            dir = 1;
            enabled = true;
            group.interactable = true;
            group.blocksRaycasts = true;
            Apply();
        }

        public void Hide(bool instant)
        {
            dir = -1;
            group.interactable = false;
            group.blocksRaycasts = false;
            if (instant || !gameObject.activeInHierarchy)
            {
                t = 0f;
                Apply();
                gameObject.SetActive(false);
                return;
            }
            enabled = true;
        }

        void Update()
        {
            float dt = Time.unscaledDeltaTime;
            t = Mathf.Clamp01(t + dir * dt / (dir > 0 ? 0.2f : 0.13f));
            Apply();
            if (dir < 0 && t <= 0f) gameObject.SetActive(false);
            else if (dir > 0 && t >= 1f) enabled = false;
        }

        void Apply()
        {
            float e = 1f - (1f - t) * (1f - t) * (1f - t);
            group.alpha = e;
            if (panel != null) panel.localScale = Vector3.one * Mathf.Lerp(0.965f, 1f, e);
        }
    }

    /// <summary>One-shot fade-in of a block of UI (tab contents, story text).</summary>
    public class FadeIn : MonoBehaviour
    {
        CanvasGroup group;
        float t, duration = 0.18f, rise;
        RectTransform rt;
        Vector2 home;

        public static void Play(Component c, float duration = 0.18f, float rise = 0f)
        {
            var f = c.GetComponent<FadeIn>();
            if (f == null) f = c.gameObject.AddComponent<FadeIn>();
            if (f.group == null) { f.group = UIKit.Group(f); f.rt = (RectTransform)f.transform; f.home = f.rt.anchoredPosition; }
            f.duration = Mathf.Max(0.01f, duration);
            f.rise = rise;
            f.t = 0f;
            f.group.alpha = 0f;
            f.enabled = true;
        }

        void Update()
        {
            t += Time.unscaledDeltaTime;
            float k = Mathf.Clamp01(t / duration);
            float e = 1f - (1f - k) * (1f - k) * (1f - k);
            group.alpha = e;
            if (rise != 0f) rt.anchoredPosition = home + Vector2.down * rise * (1f - e);
            if (k >= 1f) enabled = false;
        }
    }
}
