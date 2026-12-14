using UnityEngine;

namespace IronNomad
{
    public class WaveSpawner : MonoBehaviour
    {
        private float _spawnTimer;
        private float _pileTimer;
        private float _nextBossTime = 90f;
        private int _bossCount;
        private GameObject _arenaRoot;

        public void BuildNeonArena()
        {
            if (_arenaRoot != null) Destroy(_arenaRoot);
            _arenaRoot = new GameObject("NeonArena");

            // Dark cyber-wasteland floor
            var floorMat = NeonVisuals.GetNeonMat("arena_floor", new Color(0.03f, 0.04f, 0.07f), new Color(0.01f, 0.02f, 0.04f), 0.2f, 0.2f, 0.35f);
            var floor = NeonVisuals.CreatePart(PrimitiveType.Plane, "Floor", _arenaRoot.transform, Vector3.zero, new Vector3(30f, 1f, 30f), floorMat);
            floor.transform.position = Vector3.zero;

            // Glowing grid lines every 12 units
            var gridMat = NeonVisuals.GetUnlitMat("arena_grid", new Color(0.08f, 0.36f, 0.52f, 0.45f), 1.15f);
            int halfExtent = 144;
            int step = 12;

            for (int x = -halfExtent; x <= halfExtent; x += step)
            {
                CreateGridLine($"GridX_{x}", new Vector3(x, 0.03f, -halfExtent), new Vector3(x, 0.03f, halfExtent), gridMat);
            }
            for (int z = -halfExtent; z <= halfExtent; z += step)
            {
                CreateGridLine($"GridZ_{z}", new Vector3(-halfExtent, 0.03f, z), new Vector3(halfExtent, 0.03f, z), gridMat);
            }

            // Neon boundary ring at radius 136m
            var wallGo = new GameObject("ArenaBoundary");
            wallGo.transform.SetParent(_arenaRoot.transform, false);
            var lr = wallGo.AddComponent<LineRenderer>();
            lr.sharedMaterial = NeonVisuals.GetUnlitMat("arena_wall", new Color(1f, 0.2f, 0.45f), 2.5f);
            lr.loop = true;
            lr.startWidth = 0.65f;
            lr.endWidth = 0.65f;
            lr.positionCount = 72;
            lr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            for (int i = 0; i < 72; i++)
            {
                float a = i * Mathf.PI * 2f / 72f;
                lr.SetPosition(i, new Vector3(Mathf.Cos(a) * 136f, 0.45f, Mathf.Sin(a) * 136f));
            }
        }

        private void CreateGridLine(string name, Vector3 a, Vector3 b, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_arenaRoot.transform, false);
            var lr = go.AddComponent<LineRenderer>();
            lr.sharedMaterial = mat;
            lr.startWidth = 0.1f;
            lr.endWidth = 0.1f;
            lr.positionCount = 2;
            lr.SetPosition(0, a);
            lr.SetPosition(1, b);
            lr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            lr.receiveShadows = false;
        }

        public void ResetWaves()
        {
            _spawnTimer = 0.6f;
            _pileTimer = 2f;
            _nextBossTime = 90f;
            _bossCount = 0;

            // Clear old enemies, scraps, piles
            foreach (var e in EnemyBase.ActiveEnemies.ToArray())
                if (e != null) Destroy(e.gameObject);
            foreach (var s in IronScrap.ActiveScraps.ToArray())
                if (s != null) Destroy(s.gameObject);
            foreach (var p in ScrapPile.ActivePiles.ToArray())
                if (p != null) Destroy(p.gameObject);

            // Spawn initial scrap piles around player for immediate fun ramming & iron absorption!
            for (int i = 0; i < 12; i++)
            {
                float a = i * Mathf.PI * 2f / 12f + Random.Range(-0.2f, 0.2f);
                float r = Random.Range(14f, 45f);
                ScrapPile.Spawn(new Vector3(Mathf.Cos(a) * r, 0f, Mathf.Sin(a) * r));
            }
        }

        private void Update()
        {
            if (GameManager.Instance == null || !GameManager.Instance.IsPlaying) return;
            var rv = GameManager.Instance.PlayerRV;
            if (rv == null) return;

            float elapsed = GameManager.Instance.ElapsedTime;
            float diff = 1f + elapsed / 75f;

            // Boss spawn every 90s
            if (elapsed >= _nextBossTime && EnemyBase.ActiveBoss == null)
            {
                _nextBossTime += 90f;
                _bossCount++;
                Vector3 pos = GetRingSpawnPos(rv.transform.position, 32f, 38f);
                EnemyBase.Spawn(EnemyType.BossHarvester, pos, diff * (1f + _bossCount * 0.25f));
                SynthAudio.Instance?.PlayBossWarning();
                GameManager.Instance.ShowBanner("⚠ 巨型收割者 BOSS 來襲！擊毀獲取核心合金！", new Color(1f, 0.25f, 0.35f), 4f);
            }

            // Regular enemy spawning
            _spawnTimer -= Time.deltaTime;
            int maxEnemies = Mathf.Min(65, 16 + Mathf.FloorToInt(elapsed * 0.35f));
            if (_spawnTimer <= 0f && EnemyBase.ActiveEnemies.Count < maxEnemies)
            {
                float interval = Mathf.Max(0.32f, 1.35f - elapsed * 0.006f);
                _spawnTimer = interval;

                int batch = elapsed > 60f ? Random.Range(2, 4) : (elapsed > 20f ? Random.Range(1, 3) : 1);
                for (int i = 0; i < batch; i++)
                {
                    EnemyType type = PickEnemyType(elapsed);
                    Vector3 spawnPos = GetRingSpawnPos(rv.transform.position, 26f, 38f);
                    EnemyBase.Spawn(type, spawnPos, diff);
                }
            }

            // Maintain scrap piles in the wasteland
            _pileTimer -= Time.deltaTime;
            if (_pileTimer <= 0f)
            {
                _pileTimer = 5.5f;
                if (ScrapPile.ActivePiles.Count < 14)
                {
                    Vector3 pos = GetRingSpawnPos(rv.transform.position, 22f, 55f);
                    ScrapPile.Spawn(pos);
                }
            }
        }

        private EnemyType PickEnemyType(float elapsed)
        {
            float r = Random.value;
            if (elapsed < 20f)
                return r < 0.85f ? EnemyType.Swarmer : EnemyType.SawBomber;
            if (elapsed < 50f)
            {
                if (r < 0.55f) return EnemyType.Swarmer;
                if (r < 0.8f) return EnemyType.SawBomber;
                return EnemyType.SniperTurret;
            }
            if (r < 0.42f) return EnemyType.Swarmer;
            if (r < 0.65f) return EnemyType.SawBomber;
            if (r < 0.84f) return EnemyType.SniperTurret;
            return EnemyType.HeavyRammer;
        }

        private Vector3 GetRingSpawnPos(Vector3 center, float minR, float maxR)
        {
            float a = Random.Range(0f, Mathf.PI * 2f);
            float r = Random.Range(minR, maxR);
            Vector3 p = center + new Vector3(Mathf.Cos(a) * r, 0f, Mathf.Sin(a) * r);
            if (p.magnitude > 128f) p = p.normalized * 128f;
            return p;
        }
    }
}
