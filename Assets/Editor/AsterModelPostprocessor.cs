// Ruins of Aster — import rules for the world model and generated assets.
// World.fbx naming contract (SourceArt/blender/world): COL_* collision boxes (unit cubes scaled by their transform),
// COL_Terrain mesh collider, ZONE_* audio zones, I_* interactables, A_* moving parts, W_* water, FX_* effects,
// VEG_Txxx tree groups with _LOD0/1/2 children, ENV_/PROP_ static chunks, P_/S_/L_/AX_ empty anchors.
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Aster.EditorTools
{
    public class AsterModelPostprocessor : AssetPostprocessor
    {
        const string WorldPath = "Assets/Resources/Art/World.fbx";

        // bump when the import rules change so Unity re-imports the affected assets
        public override uint GetVersion() { return 2; }

        void OnPreprocessModel()
        {
            if (assetPath != WorldPath) return;
            var m = (ModelImporter)assetImporter;
            m.globalScale = 1f;
            m.useFileScale = true;
            m.importAnimation = false;
            m.importCameras = false;
            m.importLights = false;
            m.importVisibility = false;
            m.importBlendShapes = false;
            m.importNormals = ModelImporterNormals.Import;
            m.importTangents = ModelImporterTangents.CalculateMikk;
            m.meshCompression = ModelImporterMeshCompression.Off;
            m.optimizeMeshPolygons = true;
            m.optimizeMeshVertices = true;
            m.weldVertices = false;
            m.isReadable = false;
            m.addCollider = false;
            m.preserveHierarchy = true;
            m.sortHierarchyByName = false;
            m.animationType = ModelImporterAnimationType.None;
            m.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            m.materialLocation = ModelImporterMaterialLocation.InPrefab;
        }

        void OnPostprocessModel(GameObject root)
        {
            if (assetPath != WorldPath) return;
            int boxes = 0, lods = 0;
            // Unity builds one LODGroup on the model root from every *_LODn node it finds. Each tree gets its own group
            // below, so the root group would register every tree renderer twice ("registered with more than one LODGroup").
            foreach (var g in root.GetComponents<LODGroup>()) Object.DestroyImmediate(g);
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
            {
                string n = t.name;
                var r = t.GetComponent<MeshRenderer>();
                if (n.StartsWith("COL_"))
                {
                    var mf = t.GetComponent<MeshFilter>();
                    if (n == "COL_Terrain")
                    {
                        if (mf != null && mf.sharedMesh != null)
                        {
                            var mc = t.gameObject.AddComponent<MeshCollider>();
                            mc.sharedMesh = mf.sharedMesh;
                            mc.cookingOptions = MeshColliderCookingOptions.CookForFasterSimulation | MeshColliderCookingOptions.EnableMeshCleaning |
                                                MeshColliderCookingOptions.WeldColocatedVertices | MeshColliderCookingOptions.UseFastMidphase;
                        }
                    }
                    else if (mf != null && mf.sharedMesh != null)
                    {
                        var bc = t.gameObject.AddComponent<BoxCollider>();
                        var b = mf.sharedMesh.bounds;
                        bc.center = b.center;
                        bc.size = b.size;
                        boxes++;
                    }
                    if (r != null) Object.DestroyImmediate(r);
                    if (n != "COL_Terrain" && mf != null) Object.DestroyImmediate(mf);
                    GameObjectUtility.SetStaticEditorFlags(t.gameObject, 0);
                    continue;
                }
                if (n.StartsWith("ZONE_"))
                {
                    if (r != null) r.enabled = false;
                    continue;
                }
                if (r != null)
                {
                    if (n.StartsWith("W_") || n.StartsWith("FX_") || n.StartsWith("A_Lily"))
                    {
                        r.shadowCastingMode = ShadowCastingMode.Off;
                        r.receiveShadows = !n.StartsWith("FX_");
                        r.lightProbeUsage = LightProbeUsage.Off;
                        r.reflectionProbeUsage = n.StartsWith("W_") ? ReflectionProbeUsage.BlendProbesAndSkybox : ReflectionProbeUsage.Off;
                    }
                    else if (n.StartsWith("VEG_Under") || n.StartsWith("VEG_Ivy") || n.StartsWith("VEG_FarRing") || n == "VEG_Canopy" || n.Contains("_LOD2"))
                        r.shadowCastingMode = ShadowCastingMode.Off;
                }
                bool moving = false;
                for (var p = t; p != null && p != root.transform; p = p.parent)
                    if (p.name.StartsWith("I_") || p.name.StartsWith("A_") || p.name.StartsWith("W_") || p.name.StartsWith("FX_")) { moving = true; break; }
                if (!moving && (n.StartsWith("ENV_") || n.StartsWith("PROP_") || n.StartsWith("VEG_Under") || n.StartsWith("VEG_Ivy") || n.StartsWith("VEG_FarRing") || n == "VEG_Canopy"))
                    GameObjectUtility.SetStaticEditorFlags(t.gameObject, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccludeeStatic);
                if (n.StartsWith("VEG_T") && !n.Contains("_LOD") && t.GetComponent<LODGroup>() == null)
                {
                    var list = new System.Collections.Generic.List<LOD>();
                    float[] h = { 0.32f, 0.11f, 0.012f };
                    for (int i = 0; i < 3; i++)
                    {
                        var c = t.Find(n + "_LOD" + i);
                        if (c == null) break;
                        list.Add(new LOD(h[i], c.GetComponents<Renderer>()));
                    }
                    if (list.Count > 0)
                    {
                        var g = t.gameObject.AddComponent<LODGroup>();
                        g.SetLODs(list.ToArray());
                        g.fadeMode = LODFadeMode.None;
                        g.RecalculateBounds();
                        lods++;
                    }
                }
            }
            Debug.Log("ASTER import: World.fbx → " + boxes + " box colliders, " + lods + " tree LOD groups.");
        }

        void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith("Assets/Resources/Audio/")) return;
            var a = (AudioImporter)assetImporter;
            string file = System.IO.Path.GetFileNameWithoutExtension(assetPath);
            bool longClip = file.StartsWith("mus_") || file.StartsWith("amb_");
            bool loop3D = file.StartsWith("loop_");
            a.forceToMono = !longClip && !file.StartsWith("stinger");
            a.loadInBackground = longClip;
            var s = a.defaultSampleSettings;
            s.compressionFormat = AudioCompressionFormat.Vorbis;
            s.quality = longClip ? 0.55f : 0.7f;
            s.loadType = longClip ? AudioClipLoadType.Streaming : loop3D ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.DecompressOnLoad;
            s.sampleRateSetting = AudioSampleRateSetting.PreserveSampleRate;
            s.preloadAudioData = !longClip;
            a.defaultSampleSettings = s;
        }
    }
}
