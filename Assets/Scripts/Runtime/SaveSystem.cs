// Ruins of Aster — save file (atomic write + backup + v1/v2 migration) and player settings.
using System;
using System.IO;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public static class SaveSystem
    {
        public static string SavePath { get { return Path.Combine(Application.persistentDataPath, "aster-save.json"); } }
        public static string LastMessage { get; private set; }

        public static bool HasSave()
        {
            return File.Exists(SavePath) || File.Exists(SavePath + ".bak");
        }

        public static void Save(ExpeditionState s)
        {
            try
            {
                Directory.CreateDirectory(Application.persistentDataPath);
                string json = JsonUtility.ToJson(s, true);
                string tmp = SavePath + ".tmp";
                File.WriteAllText(tmp, json);
                if (File.Exists(SavePath)) File.Copy(SavePath, SavePath + ".bak", true);
                File.Copy(tmp, SavePath, true);
                File.Delete(tmp);
            }
            catch (Exception e)
            {
                LastMessage = "Không thể lưu tiến trình: " + e.Message;
                Debug.LogWarning("ASTER save failed: " + e);
            }
        }

        /// <summary>Loads the newest valid save (main file, then backup). Migrates version 1 saves and keeps a copy of the original.</summary>
        public static ExpeditionState Load()
        {
            LastMessage = null;
            foreach (string path in new[] { SavePath, SavePath + ".bak" })
            {
                if (!File.Exists(path)) continue;
                try
                {
                    string json = File.ReadAllText(path);
                    var probe = JsonUtility.FromJson<SaveVersionProbe>(json);
                    if (probe == null) continue;
                    if (probe.version == 1)
                    {
                        var old = JsonUtility.FromJson<LegacyStateV1>(json);
                        var migrated = StateMigration.FromV1(old);
                        try { File.Copy(path, SavePath + ".v1.bak", true); } catch (Exception) { }
                        Save(migrated);
                        LastMessage = "Đã chuyển tiến trình từ phiên bản trước.";
                        return migrated;
                    }
                    if (probe.version == 2)
                    {
                        var old = JsonUtility.FromJson<LegacyStateV2>(json);
                        var migrated = StateMigration.FromV2(old);
                        try { File.Copy(path, SavePath + ".v2.bak", true); } catch (Exception) { }
                        Save(migrated);
                        LastMessage = "Đã chuyển tiến trình từ phiên bản trước: khu di tích giờ có thêm đêm, bình minh và nhiều câu đố mới.";
                        return migrated;
                    }
                    if (probe.version == ExpeditionState.CurrentVersion)
                    {
                        var s = JsonUtility.FromJson<ExpeditionState>(json);
                        StateMigration.Repair(s);
                        if (s.Valid()) return s;
                    }
                    else if (probe.version > ExpeditionState.CurrentVersion)
                    {
                        LastMessage = "Bản lưu được tạo bởi phiên bản mới hơn của trò chơi.";
                        return null;
                    }
                }
                catch (Exception e)
                {
                    Debug.LogWarning("ASTER: unreadable save " + path + ": " + e.Message);
                }
            }
            if (File.Exists(SavePath)) LastMessage = "Bản lưu bị hỏng, đã bắt đầu hành trình mới.";
            return null;
        }

        public static void Delete()
        {
            foreach (string p in new[] { SavePath, SavePath + ".bak", SavePath + ".tmp" })
                try { if (File.Exists(p)) File.Delete(p); } catch (Exception) { }
        }
    }

    /// <summary>Player preferences (kept separate from progress). Keys "music", "effects", "look" are shared with v1.</summary>
    public class GameSettings
    {
        public float master = 1f, music = 0.6f, effects = 0.8f, ambience = 0.8f;
        public float look = 1f;
        public bool invertY, headBob = true, captions = true;
        public int quality = -1;        // 0 low, 1 medium, 2 high, -1 auto
        public float fov = 66f;

        public static GameSettings Load()
        {
            var g = new GameSettings();
            g.master = PlayerPrefs.GetFloat("master", 1f);
            g.music = PlayerPrefs.GetFloat("music", 0.6f);
            g.effects = PlayerPrefs.GetFloat("effects", 0.8f);
            g.ambience = PlayerPrefs.GetFloat("ambience", 0.8f);
            g.look = PlayerPrefs.GetFloat("look", 1f);
            g.invertY = PlayerPrefs.GetInt("invertY", 0) == 1;
            g.headBob = PlayerPrefs.GetInt("headBob", 1) == 1;
            g.captions = PlayerPrefs.GetInt("captions", 1) == 1;
            g.quality = PlayerPrefs.GetInt("quality", -1);
            g.fov = PlayerPrefs.GetFloat("fov", 66f);
            if (g.quality < 0) g.quality = AutoQuality();
            return g;
        }

        public void Save()
        {
            PlayerPrefs.SetFloat("master", master);
            PlayerPrefs.SetFloat("music", music);
            PlayerPrefs.SetFloat("effects", effects);
            PlayerPrefs.SetFloat("ambience", ambience);
            PlayerPrefs.SetFloat("look", look);
            PlayerPrefs.SetInt("invertY", invertY ? 1 : 0);
            PlayerPrefs.SetInt("headBob", headBob ? 1 : 0);
            PlayerPrefs.SetInt("captions", captions ? 1 : 0);
            PlayerPrefs.SetInt("quality", quality);
            PlayerPrefs.SetFloat("fov", fov);
            PlayerPrefs.Save();
        }

        /// <summary>Conservative first guess: mobile GPUs with little memory start on Low, others on Medium; desktops on High.</summary>
        public static int AutoQuality()
        {
            if (!Application.isMobilePlatform) return 2;
            int mem = SystemInfo.systemMemorySize;
            if (mem > 0 && mem < 4000) return 0;
            if (SystemInfo.graphicsShaderLevel < 35) return 0;
            return 1;
        }
    }
}
