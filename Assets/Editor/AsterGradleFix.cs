// Ruins of Aster — Android build fix for Unity 6 + AR Foundation / ARCore: two library modules of the generated Gradle
// project share a namespace and AGP 8 stops with "Namespace ... is used in multiple modules". Adding
// android.uniquePackageNames=false to gradle.properties of every exported project lets the build go through.
// Runs after Unity writes the Gradle project; only appends the line when it is missing (never rewrites the file).
#if UNITY_ANDROID
using System.IO;
using UnityEditor.Android;
using UnityEngine;

namespace Aster.EditorTools
{
    public class AsterGradleFix : IPostGenerateGradleAndroidProject
    {
        const string Line = "android.uniquePackageNames=false";

        public int callbackOrder { get { return 999; } }

        public void OnPostGenerateGradleAndroidProject(string path)
        {
            // `path` is the unityLibrary module; gradle.properties lives in the project root above it
            var dir = new DirectoryInfo(path);
            string root = dir.Parent != null ? dir.Parent.FullName : path;
            string file = Path.Combine(root, "gradle.properties");
            try
            {
                string text = File.Exists(file) ? File.ReadAllText(file) : "";
                if (text.Contains("android.uniquePackageNames")) return;
                if (text.Length > 0 && !text.EndsWith("\n")) text += "\n";
                File.WriteAllText(file, text + Line + "\n");
                Debug.Log("ASTER: đã thêm " + Line + " vào " + file);
            }
            catch (IOException e)
            {
                Debug.LogWarning("ASTER: không ghi được gradle.properties (" + e.Message + "). Thêm thủ công dòng: " + Line);
            }
        }
    }
}
#endif
