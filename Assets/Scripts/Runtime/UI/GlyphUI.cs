// Ruins of Aster — Aster script in the interface: single glyph images and wrapped glyph lines cut from the same atlas the
// world uses (T_Glyphs_A: white signs on transparent, tinted per use — charcoal on paper, gold for confirmed words).
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.UI;

namespace Aster
{
    public static class GlyphUI
    {
        static Texture2D atlas;
        static bool warned;

        public static Texture2D Atlas
        {
            get
            {
                if (atlas == null)
                {
                    atlas = Resources.Load<Texture2D>("FX/T_Glyphs_A");
                    if (atlas == null && !warned) { warned = true; Debug.LogWarning("ASTER UI: Resources/FX/T_Glyphs_A missing - glyphs in the journal are blank."); }
                }
                return atlas;
            }
        }

        /// <summary>A square glyph image (atlas cell, or GlyphAtlas.Separator for the upright bar between phrases).</summary>
        public static RawImage Cell(Transform parent, int cell, Color color, float size, string name = "Glyph")
        {
            var rt = UIKit.Rect(name, parent);
            rt.sizeDelta = new Vector2(size, size);
            var img = rt.gameObject.AddComponent<RawImage>();
            img.raycastTarget = false;
            img.color = color;
            Set(img, cell);
            return img;
        }

        public static void Set(RawImage img, int cell)
        {
            img.texture = Atlas;
            bool sep = cell == GlyphAtlas.Separator;
            img.uvRect = GlyphAtlas.Cell(sep ? GlyphAtlas.CellBar : Mathf.Clamp(cell, 0, 63));
            img.rectTransform.localEulerAngles = new Vector3(0f, 0f, sep ? 90f : 0f);
            img.enabled = Atlas != null && cell >= -1;
        }

        /// <summary>Cells of an inscription as the player sees it in this save (New Game+ shapes, seeded answers).</summary>
        public static List<int> Cells(ExpeditionState s, Inscription ins)
        {
            return ins == null ? new List<int>() : GlyphAtlas.Cells(s, ins.text(s));
        }

        /// <summary>A line of glyphs that wraps inside the parent's width (grid layout) and grows in height.</summary>
        public static RectTransform Line(Transform parent, List<int> cells, Color color, float size, float spacing, List<RawImage> outImages = null, string name = "Glyph Line")
        {
            var rt = UIKit.Rect(name, parent);
            var grid = rt.gameObject.AddComponent<GridLayoutGroup>();
            grid.cellSize = new Vector2(size, size);
            grid.spacing = new Vector2(spacing, spacing * 0.6f);
            grid.startCorner = GridLayoutGroup.Corner.UpperLeft;
            grid.startAxis = GridLayoutGroup.Axis.Horizontal;
            grid.childAlignment = TextAnchor.UpperCenter;
            grid.constraint = GridLayoutGroup.Constraint.Flexible;
            var fit = rt.gameObject.AddComponent<ContentSizeFitter>();
            fit.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
            for (int i = 0; i < cells.Count; i++)
            {
                var g = Cell(rt, cells[i], color, size, "G" + i);
                if (outImages != null) outImages.Add(g);
            }
            return rt;
        }

        /// <summary>A rubbing line with a gloss under every sign: the meaning the player has given each glyph (or ▢),
        /// digits as numbers, pictures by name. One column per sign, so the translation can never drift away from the
        /// glyph it belongs to.</summary>
        public static RectTransform GlossLine(Transform parent, ExpeditionState s, List<Sym> text, Color color, float size, float spacing,
                                              List<RawImage> outImages = null, string name = "Gloss Line")
        {
            var rt = UIKit.Rect(name, parent);
            var grid = rt.gameObject.AddComponent<GridLayoutGroup>();
            float labelH = Mathf.Round(size * 0.42f);
            grid.cellSize = new Vector2(size * 1.18f, size + labelH);
            grid.spacing = new Vector2(spacing * 0.5f, spacing);
            grid.startCorner = GridLayoutGroup.Corner.UpperLeft;
            grid.startAxis = GridLayoutGroup.Axis.Horizontal;
            grid.childAlignment = TextAnchor.UpperCenter;
            grid.constraint = GridLayoutGroup.Constraint.Flexible;
            var fit = rt.gameObject.AddComponent<ContentSizeFitter>();
            fit.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
            for (int i = 0; i < text.Count; i++)
            {
                var y = text[i];
                var col = UIKit.Rect("S" + i, rt);
                var g = Cell(col, Lexicon.Cell(s, y), color, size, "Glyph");
                var grt = g.rectTransform;
                grt.anchorMin = grt.anchorMax = new Vector2(0.5f, 1f);
                grt.pivot = new Vector2(0.5f, 1f);
                grt.anchoredPosition = Vector2.zero;
                if (outImages != null) outImages.Add(g);
                string gloss;
                Color gc;
                switch (y.kind)
                {
                    case SymKind.Word:
                        {
                            int glyph = Lexicon.GlyphFor(s, y.value);
                            int m = s.dict[glyph];
                            bool locked = s.groupDone[Lexicon.GroupOf(glyph)];
                            gloss = m < 0 ? "▢" : m < Lexicon.WordNames.Length ? Lexicon.WordNames[m] : "?";
                            gc = locked ? new Color(0.62f, 0.42f, 0.12f) : m >= 0 ? new Color(0.24f, 0.19f, 0.14f) : new Color(0.45f, 0.4f, 0.34f);
                            break;
                        }
                    case SymKind.Digit: gloss = y.value.ToString(); gc = new Color(0.24f, 0.19f, 0.14f); break;
                    case SymKind.Pict: gloss = "(" + Lexicon.PictName(y.value).Replace("chòm ", "") + ")"; gc = new Color(0.4f, 0.34f, 0.28f); break;
                    default: gloss = ""; gc = Color.clear; break;
                }
                var lbl = UIKit.Label(col, gloss, Mathf.RoundToInt(labelH * 0.62f), gc, TextAnchor.UpperCenter, UIKit.Bold, "Gloss");
                var lrt = lbl.rectTransform;
                lrt.anchorMin = new Vector2(0f, 0f);
                lrt.anchorMax = new Vector2(1f, 0f);
                lrt.pivot = new Vector2(0.5f, 0f);
                lrt.sizeDelta = new Vector2(0f, labelH);
                lrt.anchoredPosition = Vector2.zero;
                lbl.resizeTextForBestFit = true;
                lbl.resizeTextMaxSize = Mathf.RoundToInt(labelH * 0.62f);
                lbl.resizeTextMinSize = 10;
                lbl.horizontalOverflow = HorizontalWrapMode.Wrap;
            }
            return rt;
        }

        /// <summary>Atlas cell of an Aster digit 0..7.</summary>
        public static int Digit(int d) { return Lexicon.Words + Mathf.Clamp(d, 0, 7); }

        /// <summary>Atlas cell of a pictogram.</summary>
        public static int Pict(int p) { return Lexicon.Words + Lexicon.Digits + p; }
    }

    /// <summary>Glyphs of a rubbing appear one after another, as if the charcoal passed over the paper.</summary>
    public class GlyphReveal : MonoBehaviour
    {
        readonly List<RawImage> glyphs = new List<RawImage>();
        readonly List<Color> colors = new List<Color>();
        float t, step = 0.07f, fade = 0.35f;

        public static void Play(Component host, List<RawImage> images, float step = 0.07f)
        {
            var r = host.GetComponent<GlyphReveal>();
            if (r == null) r = host.gameObject.AddComponent<GlyphReveal>();
            r.glyphs.Clear();
            r.colors.Clear();
            foreach (var g in images) { r.glyphs.Add(g); r.colors.Add(g.color); var c = g.color; c.a = 0f; g.color = c; }
            r.step = step;
            r.t = 0f;
            r.enabled = true;
        }

        void Update()
        {
            t += Time.unscaledDeltaTime;
            bool done = true;
            for (int i = 0; i < glyphs.Count; i++)
            {
                if (glyphs[i] == null) continue;
                float k = Mathf.Clamp01((t - i * step) / fade);
                if (k < 1f) done = false;
                var c = colors[i];
                c.a *= UIKit.Ease(k);
                glyphs[i].color = c;
                glyphs[i].rectTransform.localScale = Vector3.one * Mathf.Lerp(1.18f, 1f, UIKit.Ease(k));
            }
            if (done) enabled = false;
        }
    }
}
