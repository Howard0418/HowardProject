using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public enum UpgradeId
    {
        SawBumper,
        RoofTurret,
        MissilePod,
        ArcCoil,
        ArmorPlating,
        MagnetCore,
        NitroEngine,
        ArmedTrailer
    }

    public class UpgradeDefinition
    {
        public UpgradeId Id;
        public string Title;
        public string Tag;
        public Color AccentColor;
        public int MaxLevel = 5;
        public System.Func<int, string> GetDescription;
    }

    public class UpgradeSystem
    {
        private readonly Dictionary<UpgradeId, int> _levels = new Dictionary<UpgradeId, int>();
        public readonly List<UpgradeDefinition> Catalog = new List<UpgradeDefinition>();

        public UpgradeSystem()
        {
            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.SawBumper,
                Title = "車頭鋸齒撞角",
                Tag = "衝撞強化",
                AccentColor = new Color(1f, 0.42f, 0.15f),
                GetDescription = lvl => lvl == 0
                    ? "加裝發光雙電鋸保險桿！撞擊傷害 +60%，撞擊反傷 -35%。"
                    : $"電鋸馬力提升至 Lv.{lvl + 1}：撞擊傷害 +40%，反傷再降 12%。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.RoofTurret,
                Title = "車頂自動機槍塔",
                Tag = "主砲武裝",
                AccentColor = new Color(0.15f, 0.92f, 1f),
                GetDescription = lvl => lvl == 0
                    ? "架設車頂自動追蹤機槍塔，持續掃射最近敵人。"
                    : lvl == 1
                        ? "進化為【雙聯裝機槍塔】！雙管齊發、射速提升。"
                        : $"機槍塔超頻至 Lv.{lvl + 1}：射速 +22%，單發傷害 +25%。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.MissilePod,
                Title = "側翼追蹤飛彈艙",
                Tag = "範圍爆破",
                AccentColor = new Color(1f, 0.22f, 0.55f),
                GetDescription = lvl => lvl == 0
                    ? "車體兩側加裝飛彈發射艙，定時齊射霓虹追蹤飛彈。"
                    : $"飛彈艙升級至 Lv.{lvl + 1}：每次齊射 +1 枚飛彈，爆破範圍擴大。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.ArcCoil,
                Title = "車尾電弧線圈",
                Tag = "連鎖閃電",
                AccentColor = new Color(0.68f, 0.35f, 1f),
                GetDescription = lvl => lvl == 0
                    ? "車尾安裝高壓電弧塔，定期電擊周圍敵人並連鎖跳躍。"
                    : $"電弧線圈升壓至 Lv.{lvl + 1}：連鎖目標 +2，傷害與射程提升。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.ArmorPlating,
                Title = "霓虹裝甲＆熔鐵爐",
                Tag = "生存續戰",
                AccentColor = new Color(0.25f, 1f, 0.55f),
                GetDescription = lvl => lvl == 0
                    ? "加裝車側發光裝甲！最大血量 +40，立即回復 35 血，吸鐵時修車回血。"
                    : $"裝甲加厚至 Lv.{lvl + 1}：最大血量 +35，吸鐵修車效率提升並回血。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.MagnetCore,
                Title = "超導磁力核心",
                Tag = "極速吸鐵",
                AccentColor = new Color(1f, 0.85f, 0.2f),
                GetDescription = lvl => lvl == 0
                    ? "啟動車底磁力環！吸鐵範圍 +55%，鐵塊吸附速度翻倍。"
                    : $"磁場擴大至 Lv.{lvl + 1}：吸鐵範圍 +35%，額外獲得 +15% 鐵量加成。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.NitroEngine,
                Title = "氮氣增壓引擎",
                Tag = "極速漂移",
                AccentColor = new Color(0.2f, 0.65f, 1f),
                GetDescription = lvl => lvl == 0
                    ? "極速 +15%、氮氣回充加速，開啟氮氣時車尾留下燃燒火焰軌跡！"
                    : $"引擎調校至 Lv.{lvl + 1}：極速 +10%，氮氣容量與火焰傷害提升。"
            });

            Catalog.Add(new UpgradeDefinition
            {
                Id = UpgradeId.ArmedTrailer,
                Title = "武裝甩尾拖車",
                Tag = "移動堡壘",
                AccentColor = new Color(0.95f, 0.95f, 0.3f),
                GetDescription = lvl => lvl == 0
                    ? "車尾掛載一節物理甩尾【獨立砲台拖車】！會跟著漂移並自動開火。"
                    : $"拖車火力強化至 Lv.{lvl + 1}：拖車砲塔射速與傷害大幅提升。"
            });

            Reset();
        }

        public void Reset()
        {
            _levels.Clear();
            foreach (var def in Catalog)
            {
                _levels[def.Id] = 0;
            }
            // Start with Lv.1 Roof Turret so player immediately feels armed while driving!
            _levels[UpgradeId.RoofTurret] = 1;
        }

        public int GetLevel(UpgradeId id)
        {
            return _levels.TryGetValue(id, out int lvl) ? lvl : 0;
        }

        public int TotalUpgradesCount()
        {
            int total = 0;
            foreach (var kv in _levels) total += kv.Value;
            return total;
        }

        public List<UpgradeDefinition> RollChoices(int count = 3)
        {
            var pool = new List<UpgradeDefinition>();
            foreach (var def in Catalog)
            {
                if (GetLevel(def.Id) < def.MaxLevel)
                    pool.Add(def);
            }

            var result = new List<UpgradeDefinition>();
            for (int i = 0; i < count && pool.Count > 0; i++)
            {
                int idx = Random.Range(0, pool.Count);
                result.Add(pool[idx]);
                pool.RemoveAt(idx);
            }
            return result;
        }

        public void ApplyUpgrade(UpgradeId id, RVController rv)
        {
            int next = GetLevel(id) + 1;
            _levels[id] = next;

            if (id == UpgradeId.ArmorPlating && rv != null)
            {
                rv.IncreaseMaxHealth(next == 1 ? 40f : 35f, 35f);
            }

            if (rv != null)
            {
                rv.OnUpgradesChanged(this);
            }
        }
    }
}
