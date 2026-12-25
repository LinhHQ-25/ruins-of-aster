// Ruins of Aster — end-of-game results: time, hints by tier, dictionary, secrets, mode → Đồng / Bạc / Vàng and the
// "Học giả Aster" title (pure C#).
using System;

namespace Aster.Core
{
    public sealed class ScoreCard
    {
        public int puzzles, puzzlesTotal = 22;
        public int dictionary, dictionaryTotal = Lexicon.Words;
        public int secrets, secretsTotal = Puzzle.Secrets;
        public int stories, storiesTotal = Story.Count;
        public int artifacts, artifactsTotal = Puzzle.Artifacts;
        public int shrines, shrinesTotal = Puzzle.BaseShrines;
        public int[] hintsByTier = new int[3];
        public float minutes;
        public int points;              // 0..100
        public string rank;             // Đồng · Bạc · Vàng
        public bool scholarTitle;       // Học giả Aster
        public bool trueEnding, reunion;
        public string mode;
    }

    public static class Score
    {
        /// <summary>Target play time (minutes) of the main path per mode, used for the time score.</summary>
        public static readonly float[] TargetMinutes = { 200f, 230f, 260f };

        public static ScoreCard Compute(ExpeditionState s)
        {
            var c = new ScoreCard
            {
                puzzles = s.PuzzlesSolved,
                dictionary = Lexicon.CorrectCount(s),
                secrets = s.SecretsFound,
                stories = s.StoriesFound,
                artifacts = s.ArtifactsFound,
                shrines = Math.Min(Puzzle.BaseShrines, CountBase(s)),
                minutes = s.seconds / 60f,
                trueEnding = s.ending == 2,
                reunion = s.StoriesFound >= Story.Count,
                mode = s.Diff.name,
            };
            for (int i = 0; i < 3; i++) c.hintsByTier[i] = s.hintsByTier != null && i < s.hintsByTier.Length ? s.hintsByTier[i] : 0;

            // 30 dictionary · 20 time · 20 hints · 15 secrets · 10 ending · 5 mode
            float p = 30f * c.dictionary / Lexicon.Words;
            float target = TargetMinutes[Math.Max(0, Math.Min(2, s.difficulty))];
            float over = Math.Max(0f, c.minutes - target);
            p += Math.Max(0f, 20f - over / 6f);                                  // lose a point every 6 minutes over target
            float hintCost = c.hintsByTier[0] * 0.5f + c.hintsByTier[1] * 1.5f + c.hintsByTier[2] * 3f;
            p += Math.Max(0f, 20f - hintCost);
            p += 15f * c.secrets / Puzzle.Secrets;
            p += c.trueEnding ? 10f : s.ending == 1 ? 5f : 0f;
            p += s.difficulty * 2.5f;
            c.points = (int)Math.Round(Math.Max(0f, Math.Min(100f, p)));
            c.rank = c.points >= 80 ? "Vàng" : c.points >= 55 ? "Bạc" : "Đồng";
            c.scholarTitle = s.difficulty == (int)Mode.Scholar && s.ending > 0 && c.dictionary == Lexicon.Words && c.hintsByTier[2] == 0;
            return c;
        }

        static int CountBase(ExpeditionState s)
        {
            int n = 0;
            for (int i = 0; i < Puzzle.BaseShrines; i++) if (s.shrineDone[i]) n++;
            return n;
        }

        public static string Clock(float seconds)
        {
            int t = (int)Math.Max(0f, seconds);
            return t >= 3600 ? (t / 3600) + ":" + (t / 60 % 60).ToString("00") + ":" + (t % 60).ToString("00") : (t / 60) + ":" + (t % 60).ToString("00");
        }
    }
}
