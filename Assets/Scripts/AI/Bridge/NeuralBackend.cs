// Ruins of Aster — the meeting point between the game and the optional Sentis assembly (Aster.AI.Sentis).
// Aster.AI.Sentis is only compiled when the Sentis package (com.unity.ai.inference) is installed; when it is, it fills these
// at start-up. The game (Assembly-CSharp) reads them and falls back to its own C# forward pass when they are empty, so the
// project builds and plays with or without the package.
namespace Aster.AI
{
    public static class NeuralBackend
    {
        /// <summary>28×28 image (row-major, values 0..1) → class probabilities, run by Sentis. Null without the package.</summary>
        public static System.Func<float[], float[]> GlyphNet;

        /// <summary>Shown to the player under the result, e.g. "Sentis · CPU".</summary>
        public static string GlyphNetName;
    }
}
