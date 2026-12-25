// Ruins of Aster — base class of the per-area views: each puts its part of the world in the pose the state describes
// (Sync) and plays the animations for the outcomes the rules return.
using System.Collections;
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public abstract class View : MonoBehaviour
    {
        protected Expedition game;
        protected WorldRig rig;
        protected AudioDirector sound;
        static MaterialPropertyBlock block;
        static readonly int GlowId = Shader.PropertyToID("_Glow");

        public virtual void Init(Expedition g)
        {
            game = g;
            rig = g.Rig;
            sound = g.Sound;
            if (block == null) block = new MaterialPropertyBlock();
        }

        /// <summary>Puts every part in the pose the state describes (used on load and after skipping cinematics).</summary>
        public abstract void Sync(ExpeditionState s, bool instant);

        protected void SetVisible(string node, bool on)
        {
            var t = rig.Node(node);
            if (t == null) return;
            foreach (var r in t.GetComponentsInChildren<Renderer>(true))
            {
                var plate = r.GetComponent<GlyphPlate>();
                if (plate != null) { plate.SetHidden(!on); continue; }      // glyph plates keep their own reveal
                r.enabled = on;
            }
            foreach (var c in t.GetComponentsInChildren<Collider>(true)) if (!c.name.StartsWith("COL")) c.enabled = on;
            var it = t.GetComponent<Interactable>();
            if (it != null) it.Available = on;
        }

        protected Vector3 P(string node) { return rig.Pos(node); }

        protected Mover M(string node) { return rig.GetMover(node); }

        protected void Open(string node, bool open, bool instant, float duration = -1f)
        {
            var m = M(node);
            if (m == null) return;
            if (duration > 0f && !instant) m.Duration = duration;
            m.Open(open, instant);
        }

        protected void Step(string node, int k, bool instant)
        {
            var m = M(node);
            if (m != null) m.SetStep(k, instant);
        }

        protected void SetGlow(string node, float glow)
        {
            var t = rig.Node(node);
            if (t == null) return;
            foreach (var r in t.GetComponentsInChildren<Renderer>(true))
            {
                r.GetPropertyBlock(block);
                block.SetFloat(GlowId, glow);
                r.SetPropertyBlock(block);
            }
        }

        protected static float Smooth(float k) { k = Mathf.Clamp01(k); return k * k * (3f - 2f * k); }

        protected IEnumerator After(float seconds, System.Action a)
        {
            yield return new WaitForSeconds(seconds);
            if (a != null) a();
        }

        protected void Later(float seconds, System.Action a) { StartCoroutine(After(seconds, a)); }

        /// <summary>A lever arm thrown and (optionally) sprung back after `back` seconds.</summary>
        protected void Throw(string arm, string at, float back = -1f, string sfx = "lever_pull")
        {
            var m = M(arm);
            if (m != null) { m.Duration = 0.55f; m.Open(true); if (back > 0f) Later(back, () => { m.Duration = 0.9f; m.Open(false); }); }
            sound.PlayAt(sfx, P(at), 0.9f, Random.Range(0.96f, 1.04f));
        }

        protected Vector3 B(float x, float y, float z) { return rig.FromBlender(x, y, z); }

        protected Shot ShotAt(Vector3 cam, Vector3 look, float travel, float hold, System.Action arrive = null)
        {
            return new Shot(cam, look, travel, hold, arrive);
        }
    }
}
