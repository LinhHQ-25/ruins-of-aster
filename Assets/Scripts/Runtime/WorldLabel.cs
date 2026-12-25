// Ruins of Aster — small readable labels placed in the world (round 5): a line or two of text on a dark plate, depth
// tested (hidden by walls), facing a fixed direction, fading in as the player comes close. Used where testers could not
// map a puzzle's words to the things in front of them (the gear board's sockets, the clock shrine's knobs).
using UnityEngine;

namespace Aster
{
    public class WorldLabel : MonoBehaviour
    {
        static Shader shader;
        static Material textMat, plateMat;
        static Font font;

        TextMesh tm;
        Transform plate;
        Renderer textR, plateR;
        MaterialPropertyBlock block;
        string lastText;
        public float ShowWithin = 4.5f;      // metres from the camera
        public bool Wanted = true;
        float alpha;

        static void EnsureMaterials()
        {
            if (textMat != null) return;
            shader = Resources.Load<Shader>("FX/AsterWorldText");
            if (shader == null) shader = Shader.Find("Aster/WorldText");
            if (shader == null) shader = Shader.Find("GUI/Text Shader");
            font = UIKit.Bold != null ? UIKit.Bold : Resources.Load<Font>("Fonts/BodyBold");
            textMat = new Material(shader) { name = "World Label Text" };
            if (font != null && font.material != null) textMat.mainTexture = font.material.mainTexture;
            plateMat = new Material(shader) { name = "World Label Plate" };
            plateMat.SetFloat("_Plate", 1f);
            Font.textureRebuilt += f => { if (f == font && textMat != null) textMat.mainTexture = f.material.mainTexture; };
        }

        /// <summary>Creates a label at a world position, its face looking along -forward (put forward INTO the surface it sits
        /// on), with letters <paramref name="height"/> metres tall.</summary>
        public static WorldLabel Make(string name, Vector3 pos, Vector3 forward, Vector3 up, float height, Color color, string text)
        {
            EnsureMaterials();
            var go = new GameObject(name);
            go.transform.position = pos;
            go.transform.rotation = Quaternion.LookRotation(forward, up);
            var l = go.AddComponent<WorldLabel>();
            var tgo = new GameObject("Text");
            tgo.transform.SetParent(go.transform, false);
            l.tm = tgo.AddComponent<TextMesh>();
            l.tm.font = font;
            l.tm.fontSize = 64;
            l.tm.characterSize = height * 10f / 64f;
            l.tm.anchor = TextAnchor.MiddleCenter;
            l.tm.alignment = TextAlignment.Center;
            l.tm.color = color;
            l.tm.lineSpacing = 1.05f;
            l.textR = tgo.GetComponent<MeshRenderer>();
            l.textR.sharedMaterial = textMat;
            l.textR.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            l.textR.receiveShadows = false;
            var p = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Object.Destroy(p.GetComponent<Collider>());
            p.name = "Plate";
            p.transform.SetParent(go.transform, false);
            p.transform.localPosition = new Vector3(0f, 0f, 0.003f);
            l.plate = p.transform;
            l.plateR = p.GetComponent<MeshRenderer>();
            l.plateR.sharedMaterial = plateMat;
            l.plateR.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            l.plateR.receiveShadows = false;
            l.block = new MaterialPropertyBlock();
            l.SetText(text);
            l.Apply(0f);
            return l;
        }

        public void SetText(string text)
        {
            if (text == lastText) return;
            lastText = text;
            tm.text = text;
        }

        void LateUpdate()
        {
            var cam = Camera.main;
            float target = 0f;
            if (Wanted && cam != null)
            {
                float d = Vector3.Distance(cam.transform.position, transform.position);
                // only from the front, and only nearby
                bool front = Vector3.Dot(cam.transform.position - transform.position, -transform.forward) > 0f;
                target = front ? Mathf.Clamp01((ShowWithin - d) / 1.2f) : 0f;
            }
            alpha = Mathf.MoveTowards(alpha, target, Time.deltaTime * 2.5f);
            Apply(alpha);
        }

        void Apply(float a)
        {
            bool on = a > 0.01f;
            textR.enabled = on;
            plateR.enabled = on;
            if (!on) return;
            // plate fitted to the text (+ a margin)
            var b = textR.localBounds;
            float h = tm.characterSize * tm.fontSize * 0.1f;
            plate.localScale = new Vector3(Mathf.Max(0.05f, b.size.x) + h * 0.9f, Mathf.Max(h, b.size.y) + h * 0.6f, 1f);
            plate.localPosition = new Vector3(b.center.x, b.center.y, 0.003f);
            block.Clear();
            block.SetColor("_Color", new Color(1f, 1f, 1f, a));
            textR.SetPropertyBlock(block);
            block.Clear();
            block.SetColor("_Color", new Color(0.07f, 0.055f, 0.04f, 0.72f * a));
            plateR.SetPropertyBlock(block);
        }
    }
}
