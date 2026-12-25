// Ruins of Aster — on-screen controls for phones: floating move stick (left), look pad (right), use, flashlight, lens and
// a hold-to-crank dynamo button. Buttons only appear once the matching tool is in the satchel.
using Aster.Core;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace Aster
{
    public class TouchStick : MonoBehaviour, IPointerDownHandler, IDragHandler, IPointerUpHandler
    {
        public RectTransform baseRect, knob;
        public float radius = 120f;
        Vector2 origin;
        int pointer = -99;
        Vector2 home;
        float settle = 1f;

        void Start() { home = baseRect.anchoredPosition; }

        public void OnPointerDown(PointerEventData e)
        {
            if (pointer != -99) return;
            pointer = e.pointerId;
            Vector2 local;
            RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)baseRect.parent, e.position, e.pressEventCamera, out local);
            baseRect.localPosition = local;
            origin = e.position;
            settle = 1f;
            OnDrag(e);
        }

        public void OnDrag(PointerEventData e)
        {
            if (e.pointerId != pointer) return;
            float scale = baseRect.lossyScale.x > 0 ? baseRect.lossyScale.x : 1f;
            Vector2 d = (e.position - origin) / scale;
            Vector2 c = Vector2.ClampMagnitude(d, radius);
            knob.anchoredPosition = c;
            InputHub.TouchMove = c / radius;
        }

        public void OnPointerUp(PointerEventData e)
        {
            if (e.pointerId != pointer) return;
            pointer = -99;
            InputHub.TouchMove = Vector2.zero;
            settle = 0f;
        }

        void Update()
        {
            // the knob springs back and the base glides home instead of jumping
            if (pointer != -99 || settle >= 1f) return;
            settle = Mathf.Min(1f, settle + Time.unscaledDeltaTime / 0.18f);
            float k = 1f - Mathf.Exp(-Time.unscaledDeltaTime * 18f);
            knob.anchoredPosition = Vector2.Lerp(knob.anchoredPosition, Vector2.zero, k);
            baseRect.anchoredPosition = Vector2.Lerp(baseRect.anchoredPosition, home, k);
            if (settle >= 1f) { knob.anchoredPosition = Vector2.zero; baseRect.anchoredPosition = home; }
        }

        void OnDisable()
        {
            pointer = -99;
            InputHub.TouchMove = Vector2.zero;
            if (knob != null) knob.anchoredPosition = Vector2.zero;
            if (baseRect != null && home != Vector2.zero) baseRect.anchoredPosition = home;
        }
    }

    public class TouchLookPad : MonoBehaviour, IPointerDownHandler, IDragHandler, IPointerUpHandler
    {
        int pointer = -99;
        public void OnPointerDown(PointerEventData e) { if (pointer == -99) pointer = e.pointerId; }
        public void OnDrag(PointerEventData e)
        {
            if (e.pointerId != pointer) return;
            InputHub.TouchLookPixels += new Vector2(e.delta.x, e.delta.y);
        }
        public void OnPointerUp(PointerEventData e) { if (e.pointerId == pointer) pointer = -99; }
        void OnDisable() { pointer = -99; }
    }

    /// <summary>Reports press / release of a held on-screen button (the dynamo crank).</summary>
    public class TouchHold : MonoBehaviour, IPointerDownHandler, IPointerUpHandler
    {
        public System.Action<bool> Changed;
        bool down;
        public bool Down { get { return down; } }
        public void OnPointerDown(PointerEventData e) { Set(true); }
        public void OnPointerUp(PointerEventData e) { Set(false); }
        void OnDisable() { Set(false); }
        void Set(bool d)
        {
            if (d == down) return;
            down = d;
            if (Changed != null) Changed(d);
        }
    }

    public class TouchControls : MonoBehaviour
    {
        public Button Use, Flash, Lens, Crank;
        Image lensIcon, crankIcon, flashIcon;
        TouchHold crankHold;
        int lens = -1;

        public static TouchControls Build(Transform parent)
        {
            var root = UIKit.Rect("Touch Controls", parent);
            UIKit.Stretch(root);
            var tc = root.gameObject.AddComponent<TouchControls>();
            // look pad: right 60% of the screen (under the buttons)
            var look = UIKit.Img(root, null, new Color(0, 0, 0, 0), "Look Pad");
            look.raycastTarget = true;
            look.rectTransform.anchorMin = new Vector2(0.4f, 0f);
            look.rectTransform.anchorMax = new Vector2(1f, 0.8f);
            look.rectTransform.offsetMin = look.rectTransform.offsetMax = Vector2.zero;
            look.gameObject.AddComponent<TouchLookPad>();
            // move zone: left 40%, the stick appears where the thumb lands
            var zone = UIKit.Img(root, null, new Color(0, 0, 0, 0), "Move Zone");
            zone.raycastTarget = true;
            zone.rectTransform.anchorMin = new Vector2(0f, 0f);
            zone.rectTransform.anchorMax = new Vector2(0.4f, 0.66f);
            zone.rectTransform.offsetMin = zone.rectTransform.offsetMax = Vector2.zero;
            var b = UIKit.Img(zone.transform, "ui_joystick_base", new Color(1, 1, 1, 0.55f), "Stick Base");
            UIKit.Place(b.rectTransform, new Vector2(0, 0), new Vector2(150, 110), new Vector2(280, 280));
            b.rectTransform.pivot = new Vector2(0.5f, 0.5f);
            b.rectTransform.anchoredPosition = new Vector2(290, 250);
            var k = UIKit.Img(b.transform, "ui_joystick_knob", new Color(1, 1, 1, 0.85f), "Knob");
            UIKit.Place(k.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(124, 124));
            var stick = zone.gameObject.AddComponent<TouchStick>();
            stick.baseRect = b.rectTransform;
            stick.knob = k.rectTransform;
            stick.radius = 110f;
            // buttons (bottom right, thumb reach)
            tc.Use = UIKit.Button(root, "", Style.Round, () => InputHub.PressTouchInteract(), "hand", "Use");
            UIKit.Place((RectTransform)tc.Use.transform, new Vector2(1, 0), new Vector2(-90, 200), new Vector2(170, 170));
            tc.Flash = UIKit.Button(root, "", Style.Round, () => InputHub.PressTouchFlashlight(), "flashlight", "Flashlight");
            UIKit.Place((RectTransform)tc.Flash.transform, new Vector2(1, 0), new Vector2(-292, 96), new Vector2(112, 112));
            tc.flashIcon = tc.Flash.transform.Find("Icon").GetComponent<Image>();
            tc.Lens = UIKit.Button(root, "", Style.Round, () => InputHub.PressTouchLens(), "lens_white", "Lens");
            UIKit.Place((RectTransform)tc.Lens.transform, new Vector2(1, 0), new Vector2(-300, 236), new Vector2(100, 100));
            tc.lensIcon = tc.Lens.transform.Find("Icon").GetComponent<Image>();
            tc.Crank = UIKit.Button(root, "", Style.Round, null, "crank", "Crank");
            UIKit.Place((RectTransform)tc.Crank.transform, new Vector2(1, 0), new Vector2(-96, 392), new Vector2(112, 112));
            tc.crankIcon = tc.Crank.transform.Find("Icon").GetComponent<Image>();
            tc.crankHold = tc.Crank.gameObject.AddComponent<TouchHold>();
            tc.crankHold.Changed = d => InputHub.TouchCrank = d;
            tc.Flash.gameObject.SetActive(false);
            tc.Lens.gameObject.SetActive(false);
            tc.Crank.gameObject.SetActive(false);
            return tc;
        }

        public void Refresh(ExpeditionState s)
        {
            if (s == null) return;
            Flash.gameObject.SetActive(s.flashlight);
            Lens.gameObject.SetActive(s.flashlight && (s.focusLens || s.uvLens));
            Crank.gameObject.SetActive(s.flashlight && s.Diff.batterySeconds > 0f);
            if (lens != s.lens)
            {
                lens = s.lens;
                lensIcon.sprite = UIKit.S(lens == 1 ? "lens_focus" : lens == 2 ? "lens_uv" : "lens_white");
            }
            flashIcon.color = s.torchOn ? UIKit.GoldText : UIKit.Cream;
        }

        void Update()
        {
            if (crankIcon == null) return;
            // the crank handle spins while it is held, and eases to a stop
            float target = crankHold != null && crankHold.Down ? -540f : 0f;
            spin = Mathf.Lerp(spin, target, 1f - Mathf.Exp(-Time.unscaledDeltaTime * 8f));
            crankIcon.rectTransform.Rotate(0f, 0f, spin * Time.unscaledDeltaTime);
        }

        float spin;
    }
}
