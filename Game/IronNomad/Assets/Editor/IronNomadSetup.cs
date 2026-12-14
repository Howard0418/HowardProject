#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace IronNomad.Editor
{
    [InitializeOnLoad]
    public static class IronNomadSetup
    {
        static IronNomadSetup()
        {
            EditorApplication.delayCall += () =>
            {
                if (!File.Exists("Assets/Scenes/MainGame.unity"))
                {
                    Debug.Log("<color=#22EEFF>[IRON NOMAD]</color> 歡迎！請點選上方選單 <b>Iron Nomad → 一鍵建置主場景 (Build Main Scene)</b>，即可直接按 Play 試玩！");
                }
            };
        }

        [MenuItem("Iron Nomad/一鍵建置主場景 (Build Main Scene)")]
        public static void BuildMainScene()
        {
            if (!Directory.Exists("Assets/Scenes"))
            {
                Directory.CreateDirectory("Assets/Scenes");
            }

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Main Camera with CameraRig
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.02f, 0.03f, 0.06f);
            cam.fieldOfView = 48f;
            cam.farClipPlane = 200f;
            camGo.transform.position = new Vector3(0f, 25f, -14.5f);
            camGo.transform.LookAt(Vector3.zero);
            camGo.AddComponent<AudioListener>();
            camGo.AddComponent<CameraRig>();

            // Key Directional Light
            var lightGo = new GameObject("CyberKeyLight");
            var light = lightGo.AddComponent<Light>();
            light.type = LightType.Directional;
            light.color = new Color(0.82f, 0.9f, 1f);
            light.intensity = 1.15f;
            lightGo.transform.rotation = Quaternion.Euler(52f, -35f, 0f);

            // GameManager (auto-spawns RV, Neon Arena, SynthAudio, Spawner, HUD on Play)
            var gmGo = new GameObject("GameManager");
            gmGo.AddComponent<GameManager>();

            string scenePath = "Assets/Scenes/MainGame.unity";
            EditorSceneManager.SaveScene(scene, scenePath);
            AssetDatabase.Refresh();

            // Set as Build Scene
            EditorBuildSettings.scenes = new[]
            {
                new EditorBuildSettingsScene(scenePath, true)
            };

            Debug.Log("<color=#22EEFF>[IRON NOMAD]</color> 主場景建置完成！直接按下 Unity 上方的 <b>▶ Play</b> 按鈕即可開玩！");
            EditorUtility.DisplayDialog(
                "IRON NOMAD 場景建置完成",
                "已建立並儲存 Assets/Scenes/MainGame.unity！\n\n現在直接按下上方 ▶ Play 按鈕即可開始駕駛武裝房車！",
                "太棒了！");
        }
    }
}
#endif
