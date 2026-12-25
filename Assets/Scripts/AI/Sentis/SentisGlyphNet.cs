// Ruins of Aster — runs GlyphNet.onnx with Unity Sentis (com.unity.ai.inference). Compiled only when the package is
// installed (asmdef version define ASTER_SENTIS); registers itself with Aster.AI.NeuralBackend before the first scene.
using Unity.InferenceEngine;
using UnityEngine;

namespace Aster.AI
{
    static class SentisGlyphNet
    {
        static ModelAsset asset;
        static Worker worker;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Register()
        {
            asset = Resources.Load<ModelAsset>("AI/GlyphNet");
            if (asset == null)
            {
                Debug.LogWarning("ASTER: Resources/AI/GlyphNet.onnx was not imported as a Sentis model; the C# fallback reads the drawings.");
                return;
            }
            NeuralBackend.GlyphNet = Run;
            NeuralBackend.GlyphNetName = "Sentis · CPU";
            Application.quitting += Release;
        }

        static float[] Run(float[] image)
        {
            if (worker == null)
            {
                // a 52k-parameter CNN: the CPU backend answers in about a millisecond and needs no GPU readback
                Model model = ModelLoader.Load(asset);
                worker = new Worker(model, BackendType.CPU);
            }
            using (var input = new Tensor<float>(new TensorShape(1, 1, 28, 28), image))
            {
                worker.Schedule(input);
                var output = worker.PeekOutput() as Tensor<float>;   // owned by the worker: not disposed here
                return output.DownloadToArray();                       // blocking copy; immediate on the CPU backend
            }
        }

        static void Release()
        {
            if (worker != null) worker.Dispose();
            worker = null;
        }
    }
}
