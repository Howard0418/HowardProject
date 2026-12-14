using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace IronNomad
{
    public class GameHUD : MonoBehaviour
    {
        private Canvas _canvas;
        private Font _font;

        private Image _hpFill;
        private Text _hpText;
        private Image _nitroFill;
        private Image _ironFill;
        private Text _ironText;
        private Text _levelText;
        private Text _statsText;

        private GameObject _bossBarRoot;
        private Image _bossFill;
        private Text _bossText;

        private Text _bannerText;
        private float _bannerTimer;

        private GameObject _titlePanel;
        private GameObject _upgradePanel;
        private readonly List<UpgradeCardUI> _cards = new List<UpgradeCardUI>();
        private GameObject _gameOverPanel;
        private Text _gameOverStats;

        private class UpgradeCardUI
        {
            public GameObject Root;
            public Image Border;
            public Text Tag;
            public Text Title;
            public Text LevelBadge;
            public Text Desc;
            public Button Btn;
        }

        public void BuildUI()
        {
            if (_canvas != null) return;
            _font = NeonVisuals.GetUIFont();

            EnsureEventSystem();

            var canvasGo = new GameObject("HUD_Canvas");
            canvasGo.transform.SetParent(transform, false);
            _canvas = canvasGo.AddComponent<Canvas>();
            _canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            _canvas.sortingOrder = 100;

            var scaler = canvasGo.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.matchWidthOrHeight = 0.5f;
            canvasGo.AddComponent<GraphicRaycaster>();

            BuildTopLeftBars(canvasGo.transform);
            BuildTopCenterStats(canvasGo.transform);
            BuildBossBar(canvasGo.transform);
            BuildBottomIronBar(canvasGo.transform);
            BuildBanner(canvasGo.transform);
            BuildTitleOverlay(canvasGo.transform);
            BuildUpgradeOverlay(canvasGo.transform);
            BuildGameOverOverlay(canvasGo.transform);
        }

        private void EnsureEventSystem()
        {
            if (FindFirstObjectByType<EventSystem>() == null)
            {
                var es = new GameObject("EventSystem");
                es.AddComponent<EventSystem>();
                es.AddComponent<StandaloneInputModule>();
            }
        }

        private void BuildTopLeftBars(Transform parent)
        {
            var box = CreatePanel("TopLeft", parent, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(28f, -24f), new Vector2(390f, 142f), new Color(0.04f, 0.07f, 0.12f, 0.78f));

            _levelText = CreateText("LevelTxt", box.transform, "LV.1  武裝房車", 24, TextAnchor.MiddleLeft, new Color(0.2f, 0.95f, 1f), new Vector2(16f, -12f), new Vector2(350f, 34f), new Vector2(0f, 1f));

            // HP Bar
            var hpBg = CreatePanel("HpBg", box.transform, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(16f, -54f), new Vector2(356f, 28f), new Color(0.12f, 0.14f, 0.18f, 0.95f));
            _hpFill = CreateFillBar("HpFill", hpBg.transform, new Color(0.18f, 0.95f, 0.52f));
            _hpText = CreateText("HpText", hpBg.transform, "HP 120 / 120", 17, TextAnchor.MiddleCenter, Color.white, Vector2.zero, Vector2.zero, new Vector2(0.5f, 0.5f), true);

            // Nitro Bar
            var nBg = CreatePanel("NitroBg", box.transform, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(16f, -94f), new Vector2(356f, 22f), new Color(0.12f, 0.14f, 0.18f, 0.95f));
            _nitroFill = CreateFillBar("NitroFill", nBg.transform, new Color(0.15f, 0.78f, 1f));
            CreateText("NitroLbl", nBg.transform, "NITRO 氮氣 (SPACE / SHIFT)", 14, TextAnchor.MiddleCenter, new Color(0.9f, 0.98f, 1f), Vector2.zero, Vector2.zero, new Vector2(0.5f, 0.5f), true);
        }

        private void BuildTopCenterStats(Transform parent)
        {
            var box = CreatePanel("TopCenter", parent, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -24f), new Vector2(460f, 62f), new Color(0.04f, 0.07f, 0.12f, 0.78f));
            _statsText = CreateText("StatsTxt", box.transform, "00:00  |  分數 0  |  擊殺 0  |  吸鐵 0", 22, TextAnchor.MiddleCenter, Color.white, Vector2.zero, Vector2.zero, new Vector2(0.5f, 0.5f), true);
        }

        private void BuildBossBar(Transform parent)
        {
            _bossBarRoot = CreatePanel("BossBar", parent, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -100f), new Vector2(680f, 44f), new Color(0.18f, 0.04f, 0.08f, 0.88f));
            _bossFill = CreateFillBar("BossFill", _bossBarRoot.transform, new Color(1f, 0.2f, 0.35f));
            _bossText = CreateText("BossTxt", _bossBarRoot.transform, "⚠ 巨型收割者 BOSS", 20, TextAnchor.MiddleCenter, Color.white, Vector2.zero, Vector2.zero, new Vector2(0.5f, 0.5f), true);
            _bossBarRoot.SetActive(false);
        }

        private void BuildBottomIronBar(Transform parent)
        {
            var container = CreatePanel("IronBarBox", parent, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 26f), new Vector2(860f, 66f), new Color(0.04f, 0.07f, 0.12f, 0.82f));

            var barBg = CreatePanel("IronBg", container.transform, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -10f), new Vector2(820f, 26f), new Color(0.12f, 0.15f, 0.2f, 0.95f));
            _ironFill = CreateFillBar("IronFill", barBg.transform, new Color(1f, 0.78f, 0.2f));
            _ironText = CreateText("IronTxt", barBg.transform, "吸鐵升級進度 0 / 10", 16, TextAnchor.MiddleCenter, Color.white, Vector2.zero, Vector2.zero, new Vector2(0.5f, 0.5f), true);

            CreateText("HintTxt", container.transform, "WASD / 方向鍵：開車漂移   |   SPACE / SHIFT：氮氣衝撞   |   撞碎廢鐵堆＆敵人吸收鐵塊升級", 16, TextAnchor.MiddleCenter, new Color(0.7f, 0.82f, 0.92f), new Vector2(0f, 8f), new Vector2(840f, 24f), new Vector2(0.5f, 0f));
        }

        private void BuildBanner(Transform parent)
        {
            _bannerText = CreateText("Banner", parent, "", 30, TextAnchor.MiddleCenter, new Color(0.2f, 0.95f, 1f), new Vector2(0f, 240f), new Vector2(1200f, 60f), new Vector2(0.5f, 0.5f));
            _bannerText.gameObject.SetActive(false);
        }

        private void BuildTitleOverlay(Transform parent)
        {
            _titlePanel = CreateFullOverlay("TitleOverlay", parent, new Color(0.02f, 0.04f, 0.08f, 0.86f));

            CreateText("GameTitle", _titlePanel.transform, "IRON NOMAD：霓虹鐵馭", 68, TextAnchor.MiddleCenter, new Color(0.18f, 0.95f, 1f), new Vector2(0f, 130f), new Vector2(1100f, 100f), new Vector2(0.5f, 0.5f));
            CreateText("SubTitle", _titlePanel.transform, "駕駛武裝露營房車在霓虹荒原甩尾衝撞\n磁吸廢鐵即時進化：電鋸撞角、雙聯砲塔、追蹤飛彈、武裝拖車！", 26, TextAnchor.MiddleCenter, new Color(0.85f, 0.92f, 0.98f), new Vector2(0f, 20f), new Vector2(1000f, 90f), new Vector2(0.5f, 0.5f));

            var startBtn = CreateButton("StartBtn", _titlePanel.transform, "開始出擊 (ENTER)", new Vector2(0f, -120f), new Vector2(340f, 74f), new Color(0.12f, 0.78f, 0.95f));
            startBtn.onClick.AddListener(() => GameManager.Instance.StartNewRun());
        }

        private void BuildUpgradeOverlay(Transform parent)
        {
            _upgradePanel = CreateFullOverlay("UpgradeOverlay", parent, new Color(0.02f, 0.03f, 0.07f, 0.85f));
            CreateText("UpHeader", _upgradePanel.transform, "⚡ 鐵量充能完畢！選擇一項房車改裝 (按 1 / 2 / 3 或點擊)", 36, TextAnchor.MiddleCenter, new Color(1f, 0.85f, 0.25f), new Vector2(0f, 260f), new Vector2(1200f, 65f), new Vector2(0.5f, 0.5f));

            _cards.Clear();
            float[] xPositions = { -420f, 0f, 420f };
            for (int i = 0; i < 3; i++)
            {
                int idx = i;
                var cardBorder = CreatePanel($"Card_{i}", _upgradePanel.transform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(xPositions[i], -20f), new Vector2(370f, 420f), new Color(0.2f, 0.85f, 1f));
                var inner = CreatePanel("Inner", cardBorder.transform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(358f, 408f), new Color(0.05f, 0.08f, 0.14f, 0.98f));

                var btn = cardBorder.AddComponent<Button>();
                btn.targetGraphic = inner.GetComponent<Image>();
                btn.onClick.AddListener(() => GameManager.Instance.SelectUpgrade(idx));

                var tag = CreateText("Tag", inner.transform, "改裝部件", 18, TextAnchor.MiddleCenter, new Color(0.2f, 0.95f, 1f), new Vector2(0f, 155f), new Vector2(320f, 32f), new Vector2(0.5f, 0.5f));
                var title = CreateText("Title", inner.transform, "名稱", 30, TextAnchor.MiddleCenter, Color.white, new Vector2(0f, 95f), new Vector2(330f, 52f), new Vector2(0.5f, 0.5f));
                var lvl = CreateText("Level", inner.transform, "LV.0 → LV.1", 20, TextAnchor.MiddleCenter, new Color(1f, 0.85f, 0.25f), new Vector2(0f, 40f), new Vector2(300f, 34f), new Vector2(0.5f, 0.5f));
                var desc = CreateText("Desc", inner.transform, "描述", 21, TextAnchor.UpperCenter, new Color(0.84f, 0.9f, 0.96f), new Vector2(0f, -55f), new Vector2(315f, 145f), new Vector2(0.5f, 0.5f));
                CreateText("KeyHint", inner.transform, $"[ 按 {i + 1} 或點擊安裝 ]", 18, TextAnchor.MiddleCenter, new Color(0.55f, 0.72f, 0.85f), new Vector2(0f, -165f), new Vector2(300f, 32f), new Vector2(0.5f, 0.5f));

                _cards.Add(new UpgradeCardUI
                {
                    Root = cardBorder,
                    Border = cardBorder.GetComponent<Image>(),
                    Tag = tag,
                    Title = title,
                    LevelBadge = lvl,
                    Desc = desc,
                    Btn = btn
                });
            }

            _upgradePanel.SetActive(false);
        }

        private void BuildGameOverOverlay(Transform parent)
        {
            _gameOverPanel = CreateFullOverlay("GameOverOverlay", parent, new Color(0.06f, 0.02f, 0.04f, 0.88f));
            CreateText("GoTitle", _gameOverPanel.transform, "房車裝甲摧毀！", 60, TextAnchor.MiddleCenter, new Color(1f, 0.28f, 0.32f), new Vector2(0f, 160f), new Vector2(800f, 90f), new Vector2(0.5f, 0.5f));
            _gameOverStats = CreateText("GoStats", _gameOverPanel.transform, "", 28, TextAnchor.MiddleCenter, Color.white, new Vector2(0f, 15f), new Vector2(900f, 180f), new Vector2(0.5f, 0.5f));

            var retryBtn = CreateButton("RetryBtn", _gameOverPanel.transform, "再次出擊 (R)", new Vector2(0f, -155f), new Vector2(320f, 70f), new Color(1f, 0.45f, 0.15f));
            retryBtn.onClick.AddListener(() => GameManager.Instance.StartNewRun());

            _gameOverPanel.SetActive(false);
        }

        public void ShowTitleOverlay(bool show)
        {
            if (_titlePanel != null) _titlePanel.SetActive(show);
        }

        public void ShowUpgradePanel(bool show, List<UpgradeDefinition> choices)
        {
            if (_upgradePanel == null) return;
            _upgradePanel.SetActive(show);
            if (!show || choices == null) return;

            for (int i = 0; i < _cards.Count; i++)
            {
                bool hasChoice = i < choices.Count;
                _cards[i].Root.SetActive(hasChoice);
                if (!hasChoice) continue;

                var def = choices[i];
                int curLvl = GameManager.Instance.Upgrades.GetLevel(def.Id);
                _cards[i].Border.color = def.AccentColor;
                _cards[i].Tag.text = $"[ {def.Tag} ]";
                _cards[i].Tag.color = def.AccentColor;
                _cards[i].Title.text = def.Title;
                _cards[i].LevelBadge.text = curLvl == 0 ? "★ 全新改裝安裝" : $"LV.{curLvl}  →  LV.{curLvl + 1}";
                _cards[i].Desc.text = def.GetDescription(curLvl);
            }
        }

        public void ShowGameOverOverlay(bool show)
        {
            if (_gameOverPanel == null) return;
            _gameOverPanel.SetActive(show);
            if (show && GameManager.Instance != null)
            {
                var gm = GameManager.Instance;
                int mins = Mathf.FloorToInt(gm.ElapsedTime / 60f);
                int secs = Mathf.FloorToInt(gm.ElapsedTime % 60f);
                _gameOverStats.text =
                    $"生存時間：{mins:00}:{secs:00}   |   最終等級：LV.{gm.Level}\n" +
                    $"吸收總鐵量：{gm.TotalIronCollected}   |   擊毀敵機：{gm.Kills}\n" +
                    $"本局分數：{gm.Score}   |   歷史最高分：{gm.HighScore}";
            }
        }

        public void ShowBanner(string message, Color color, float duration)
        {
            if (_bannerText == null) return;
            _bannerText.text = message;
            _bannerText.color = color;
            _bannerText.gameObject.SetActive(true);
            _bannerTimer = duration;
        }

        private void Update()
        {
            var gm = GameManager.Instance;
            if (gm == null || gm.PlayerRV == null || _hpFill == null) return;

            var rv = gm.PlayerRV;
            _levelText.text = $"LV.{gm.Level}  武裝露營房車";

            float hpPct = Mathf.Clamp01(rv.currentHealth / Mathf.Max(1f, rv.maxHealth));
            _hpFill.rectTransform.anchorMax = new Vector2(hpPct, 1f);
            _hpText.text = $"裝甲 HP {Mathf.CeilToInt(rv.currentHealth)} / {Mathf.CeilToInt(rv.maxHealth)}";

            float nitroPct = Mathf.Clamp01(rv.currentNitro / Mathf.Max(1f, rv.maxNitro));
            _nitroFill.rectTransform.anchorMax = new Vector2(nitroPct, 1f);

            float ironPct = Mathf.Clamp01(gm.CurrentIron / (float)Mathf.Max(1, gm.IronToNextLevel));
            _ironFill.rectTransform.anchorMax = new Vector2(ironPct, 1f);
            _ironText.text = $"吸鐵進化能量：{gm.CurrentIron} / {gm.IronToNextLevel}";

            int mins = Mathf.FloorToInt(gm.ElapsedTime / 60f);
            int secs = Mathf.FloorToInt(gm.ElapsedTime % 60f);
            _statsText.text = $"{mins:00}:{secs:00}  |  分數 {gm.Score}  |  擊殺 {gm.Kills}  |  吸鐵 {gm.TotalIronCollected}";

            var boss = EnemyBase.ActiveBoss;
            if (boss != null && !boss.IsDead)
            {
                _bossBarRoot.SetActive(true);
                float bPct = Mathf.Clamp01(boss.CurrentHealth / Mathf.Max(1f, boss.MaxHealth));
                _bossFill.rectTransform.anchorMax = new Vector2(bPct, 1f);
                _bossText.text = $"⚠ 巨型收割者 BOSS  ({Mathf.CeilToInt(boss.CurrentHealth)} / {Mathf.CeilToInt(boss.MaxHealth)})";
            }
            else if (_bossBarRoot.activeSelf)
            {
                _bossBarRoot.SetActive(false);
            }

            if (_bannerTimer > 0f)
            {
                _bannerTimer -= Time.unscaledDeltaTime;
                if (_bannerTimer <= 0f) _bannerText.gameObject.SetActive(false);
            }
        }

        private GameObject CreatePanel(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, Vector2 anchoredPos, Vector2 size, Color color)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var rt = go.AddComponent<RectTransform>();
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.pivot = anchorMin;
            rt.anchoredPosition = anchoredPos;
            rt.sizeDelta = size;
            var img = go.AddComponent<Image>();
            img.color = color;
            return go;
        }

        private GameObject CreateFullOverlay(string name, Transform parent, Color color)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var rt = go.AddComponent<RectTransform>();
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
            var img = go.AddComponent<Image>();
            img.color = color;
            return go;
        }

        private Image CreateFillBar(string name, Transform parent, Color color)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var rt = go.AddComponent<RectTransform>();
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
            var img = go.AddComponent<Image>();
            img.color = color;
            return img;
        }

        private Text CreateText(string name, Transform parent, string content, int fontSize, TextAnchor align, Color color, Vector2 pos, Vector2 size, Vector2 anchor, bool stretch = false)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var rt = go.AddComponent<RectTransform>();
            if (stretch)
            {
                rt.anchorMin = Vector2.zero;
                rt.anchorMax = Vector2.one;
                rt.offsetMin = Vector2.zero;
                rt.offsetMax = Vector2.zero;
            }
            else
            {
                rt.anchorMin = anchor;
                rt.anchorMax = anchor;
                rt.pivot = anchor;
                rt.anchoredPosition = pos;
                rt.sizeDelta = size;
            }

            var txt = go.AddComponent<Text>();
            txt.text = content;
            txt.font = _font;
            txt.fontSize = fontSize;
            txt.alignment = align;
            txt.color = color;
            txt.horizontalOverflow = HorizontalWrapMode.Wrap;
            txt.verticalOverflow = VerticalWrapMode.Overflow;
            return txt;
        }

        private Button CreateButton(string name, Transform parent, string label, Vector2 pos, Vector2 size, Color bgColor)
        {
            var go = CreatePanel(name, parent, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), pos, size, bgColor);
            var btn = go.AddComponent<Button>();
            btn.targetGraphic = go.GetComponent<Image>();
            CreateText("Label", go.transform, label, 28, TextAnchor.MiddleCenter, new Color(0.03f, 0.05f, 0.08f), Vector2.zero, Vector2.zero, new Vector2(0.5f, 0.5f), true);
            return btn;
        }
    }
}
