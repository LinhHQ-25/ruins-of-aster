using UnityEngine;

namespace Aster
{
    /// <summary>
    /// Crows (bản 8): now and then — not often — a crow calls from a tree top somewhere around the ruins. Each call is one
    /// of four short phrases (one to four harsh caws), played from a point 16–38 m away and 7–14 m up, so it comes from the
    /// crowns, never from the explorer's ear; sometimes a second crow answers from another side a few seconds later. By day
    /// a call comes every 40–100 s, at night only every 90–200 s and quieter; in rain they keep still more. Never under
    /// ground or indoors, never during a cinematic.
    /// </summary>
    public sealed class Crows : MonoBehaviour
    {
        Expedition game;
        float next;
        float answerAt = -1f;
        Vector3 answerFrom;
        int last = -1;
        readonly System.Random rng = new System.Random(5150);

        float R(float a, float b) { return a + (float)rng.NextDouble() * (b - a); }

        public void Init(Expedition g)
        {
            game = g;
            next = Time.time + R(25f, 60f);
        }

        void Update()
        {
            if (game == null || !game.Playing || game.Player == null || game.Sound == null) return;
            float now = Time.time;
            var atm = game.Atmos;
            float outdoor = atm != null ? atm.Outdoor : 1f;
            float night = atm != null ? atm.NightAmount : 0f;
            float rain = atm != null ? atm.Rain : 0f;
            bool quiet = outdoor < 0.6f || (game.Cameras != null && game.Cameras.Busy);
            if (answerAt > 0f && now >= answerAt)
            {
                answerAt = -1f;
                if (!quiet) Call(answerFrom, night, rain, 0.85f);
            }
            if (now < next) return;
            float gap = Mathf.Lerp(R(40f, 100f), R(90f, 200f), night) * (1f + rain * 0.8f);
            next = now + gap;
            if (quiet) { next = now + R(8f, 20f); return; }
            Vector3 head = game.Player.Feet;
            float a = R(0f, Mathf.PI * 2f);
            Vector3 p = Spot(head, a);
            Call(p, night, rain, 1f);
            if (rng.NextDouble() < 0.3)
            {
                answerAt = now + R(1.8f, 4.5f);
                answerFrom = Spot(head, a + R(1.6f, 4.6f));
            }
        }

        Vector3 Spot(Vector3 feet, float ang)
        {
            float d = R(16f, 38f);
            return feet + new Vector3(Mathf.Cos(ang) * d, R(7f, 14f), Mathf.Sin(ang) * d);
        }

        void Call(Vector3 at, float night, float rain, float k)
        {
            int c = rng.Next(4);
            if (c == last) c = (c + 1) % 4;
            last = c;
            float vol = k * Mathf.Lerp(0.75f, 0.45f, night) * (1f - 0.35f * rain);
            game.Sound.PlayAt("crow_caw_" + c, at, vol, R(0.94f, 1.06f), 70f);
        }
    }
}
