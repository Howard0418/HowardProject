using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public enum GameState
    {
        Title,
        Playing,
        ChoosingUpgrade,
        GameOver
    }

    public class GameManager : MonoBehaviour
    {
        public static GameManager Instance { get; private set; }

        public GameState State { get; private set; } = GameState.Title;
        public bool IsPlaying => State == GameState.Playing;
        public bool IsPaused => State != GameState.Playing;

        public RVController PlayerRV { get; private set; }
        public WaveSpawner Spawner { get; private set; }
        public GameHUD HUD { get; private set; }
        public UpgradeSystem Upgrades { get; private set; }

        public int Level { get; private set; } = 1;
        public int CurrentIron { get; private set; }
        public int IronToNextLevel { get; private set; } = 10;
        public int TotalIronCollected { get; private set; }
        public int Score { get; private set; }
        public int HighScore { get; private set; }
        public int Kills { get; private set; }
        public float ElapsedTime { get; private set; }

        private List<UpgradeDefinition> _pendingChoices = new List<UpgradeDefinition>();
        private const string HighScoreKey = "IronNomad_HighScore";

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }
            Instance = this;
            Upgrades = new UpgradeSystem();
            HighScore = PlayerPrefs.GetInt(HighScoreKey, 0);
        }

        private void Start()
        {
            BootstrapWorld();
            ShowTitle();
        }

        private void BootstrapWorld()
        {
            // Ambient dark cyber atmosphere
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.14f, 0.18f, 0.28f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.02f, 0.03f, 0.06f);
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogStartDistance = 42f;
            RenderSettings.fogEndDistance = 95f;

            // Ensure Audio
            if (SynthAudio.Instance == null)
            {
                new GameObject("SynthAudio").AddComponent<SynthAudio>();
            }

            // Ensure Camera + CameraRig
            Camera mainCam = Camera.main;
            if (mainCam == null)
            {
                var camGo = new GameObject("Main Camera");
                camGo.tag = "MainCamera";
                mainCam = camGo.AddComponent<Camera>();
                camGo.AddComponent<AudioListener>();
            }
            mainCam.clearFlags = CameraClearFlags.SolidColor;
            mainCam.backgroundColor = new Color(0.02f, 0.03f, 0.06f);
            mainCam.fieldOfView = 48f;
            mainCam.farClipPlane = 200f;

            var rig = mainCam.GetComponent<CameraRig>();
            if (rig == null) rig = mainCam.gameObject.AddComponent<CameraRig>();

            // Ensure Directional Light
            if (FindFirstObjectByType<Light>() == null)
            {
                var lightGo = new GameObject("CyberKeyLight");
                var light = lightGo.AddComponent<Light>();
                light.type = LightType.Directional;
                light.color = new Color(0.82f, 0.9f, 1f);
                light.intensity = 1.15f;
                lightGo.transform.rotation = Quaternion.Euler(52f, -35f, 0f);
            }

            // Arena & Wave Spawner
            Spawner = FindFirstObjectByType<WaveSpawner>();
            if (Spawner == null)
            {
                Spawner = new GameObject("WaveSpawner").AddComponent<WaveSpawner>();
            }
            Spawner.BuildNeonArena();

            // Player RV
            PlayerRV = FindFirstObjectByType<RVController>();
            if (PlayerRV == null)
            {
                PlayerRV = new GameObject("PlayerRV").AddComponent<RVController>();
            }
            rig.target = PlayerRV.transform;

            // HUD
            HUD = FindFirstObjectByType<GameHUD>();
            if (HUD == null)
            {
                HUD = new GameObject("GameHUD").AddComponent<GameHUD>();
            }
            HUD.BuildUI();
        }

        public void ShowTitle()
        {
            State = GameState.Title;
            Time.timeScale = 0f;
            HUD.ShowTitleOverlay(true);
            HUD.ShowUpgradePanel(false, null);
            HUD.ShowGameOverOverlay(false);
        }

        public void StartNewRun()
        {
            Level = 1;
            CurrentIron = 0;
            IronToNextLevel = 10;
            TotalIronCollected = 0;
            Score = 0;
            Kills = 0;
            ElapsedTime = 0f;

            Upgrades.Reset();
            PlayerRV.ResetState();
            Spawner.ResetWaves();

            State = GameState.Playing;
            Time.timeScale = 1f;

            HUD.ShowTitleOverlay(false);
            HUD.ShowUpgradePanel(false, null);
            HUD.ShowGameOverOverlay(false);
            ShowBanner("發動引擎！撞碎廢鐵堆與敵人，吸收鐵塊進化房車！", new Color(0.15f, 0.95f, 1f), 3.6f);
        }

        private void Update()
        {
            if (State == GameState.Playing)
            {
                ElapsedTime += Time.deltaTime;
            }
            else if (State == GameState.ChoosingUpgrade)
            {
                if (Input.GetKeyDown(KeyCode.Alpha1) && _pendingChoices.Count >= 1) SelectUpgrade(0);
                else if (Input.GetKeyDown(KeyCode.Alpha2) && _pendingChoices.Count >= 2) SelectUpgrade(1);
                else if (Input.GetKeyDown(KeyCode.Alpha3) && _pendingChoices.Count >= 3) SelectUpgrade(2);
            }
            else if (State == GameState.GameOver)
            {
                if (Input.GetKeyDown(KeyCode.R) || Input.GetKeyDown(KeyCode.Return))
                {
                    StartNewRun();
                }
            }
            else if (State == GameState.Title)
            {
                if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.Space))
                {
                    StartNewRun();
                }
            }
        }

        public void AddIron(int amount)
        {
            if (State != GameState.Playing) return;

            CurrentIron += amount;
            TotalIronCollected += amount;
            Score += amount * 5;

            if (CurrentIron >= IronToNextLevel)
            {
                CurrentIron -= IronToNextLevel;
                Level++;
                IronToNextLevel = Mathf.RoundToInt(10 + Level * 6 + Mathf.Pow(Level, 1.35f) * 2.2f);
                TriggerUpgradeChoice();
            }
        }

        private void TriggerUpgradeChoice()
        {
            _pendingChoices = Upgrades.RollChoices(3);
            if (_pendingChoices.Count == 0)
            {
                // All maxed: reward full repair + score bonus!
                PlayerRV.IncreaseMaxHealth(15f, 50f);
                Score += 250;
                ShowBanner("全武裝已滿級！裝甲強化 +15 並緊急修復！", new Color(0.25f, 1f, 0.55f), 2.5f);
                return;
            }

            State = GameState.ChoosingUpgrade;
            Time.timeScale = 0f;
            SynthAudio.Instance?.PlayLevelUp();
            HUD.ShowUpgradePanel(true, _pendingChoices);
        }

        public void SelectUpgrade(int index)
        {
            if (State != GameState.ChoosingUpgrade) return;
            if (index < 0 || index >= _pendingChoices.Count) return;

            var chosen = _pendingChoices[index];
            Upgrades.ApplyUpgrade(chosen.Id, PlayerRV);

            State = GameState.Playing;
            Time.timeScale = 1f;
            HUD.ShowUpgradePanel(false, null);
            NeonVisuals.SpawnShockwave(PlayerRV.transform.position, 8f, chosen.AccentColor, 0.4f);
            ShowBanner($"改裝完成：【{chosen.Title} Lv.{Upgrades.GetLevel(chosen.Id)}】", chosen.AccentColor, 2.5f);
        }

        public void OnEnemyKilled(int scoreValue, bool isBoss)
        {
            Kills++;
            Score += scoreValue;
            if (isBoss)
            {
                ShowBanner("★ 巨型收割者已擊毀！快去磁吸核心合金！ ★", new Color(1f, 0.88f, 0.22f), 4f);
            }
        }

        public void TriggerGameOver()
        {
            if (State == GameState.GameOver) return;
            State = GameState.GameOver;
            Time.timeScale = 0f;

            if (Score > HighScore)
            {
                HighScore = Score;
                PlayerPrefs.SetInt(HighScoreKey, HighScore);
                PlayerPrefs.Save();
            }

            HUD.ShowGameOverOverlay(true);
        }

        public void ShowBanner(string message, Color color, float duration = 2.8f)
        {
            HUD?.ShowBanner(message, color, duration);
        }
    }
}
