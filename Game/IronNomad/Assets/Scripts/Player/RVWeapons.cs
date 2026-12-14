using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public class RVWeapons : MonoBehaviour
    {
        private RVController _rv;
        private int _turretLevel = 1;
        private int _missileLevel;
        private int _arcLevel;
        private int _nitroLevel;

        private float _turretTimer;
        private float _missileTimer;
        private float _arcTimer;
        private float _flameTimer;
        private bool _muzzleToggle;

        private void Awake()
        {
            _rv = GetComponent<RVController>();
        }

        public void SyncUpgrades(UpgradeSystem upgrades)
        {
            _turretLevel = upgrades.GetLevel(UpgradeId.RoofTurret);
            _missileLevel = upgrades.GetLevel(UpgradeId.MissilePod);
            _arcLevel = upgrades.GetLevel(UpgradeId.ArcCoil);
            _nitroLevel = upgrades.GetLevel(UpgradeId.NitroEngine);
        }

        private void Update()
        {
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying) return;

            float dt = Time.deltaTime;
            UpdateRoofTurret(dt);
            UpdateMissiles(dt);
            UpdateArcCoil(dt);
            UpdateNitroFlames(dt);
        }

        private void UpdateRoofTurret(float dt)
        {
            if (_turretLevel <= 0 || _rv.Visuals.TurretHead == null) return;

            float range = 22f + _turretLevel * 2f;
            EnemyBase target = FindNearestEnemy(transform.position, range);

            if (target != null)
            {
                Vector3 dir = target.transform.position - _rv.Visuals.TurretHead.position;
                dir.y = 0f;
                if (dir.sqrMagnitude > 0.01f)
                {
                    Quaternion desired = Quaternion.LookRotation(dir);
                    _rv.Visuals.TurretHead.rotation = Quaternion.RotateTowards(_rv.Visuals.TurretHead.rotation, desired, 520f * dt);
                }
            }

            _turretTimer -= dt;
            if (target != null && _turretTimer <= 0f)
            {
                float cooldown = Mathf.Max(0.11f, 0.42f * Mathf.Pow(0.82f, _turretLevel - 1));
                _turretTimer = cooldown;
                float dmg = 14f * (1f + (_turretLevel - 1) * 0.25f);

                bool twin = _turretLevel >= 2;
                if (twin)
                {
                    FireBullet(_rv.Visuals.TurretMuzzleL.position, _rv.Visuals.TurretHead.forward, dmg, 42f, new Color(0.15f, 0.95f, 1f));
                    FireBullet(_rv.Visuals.TurretMuzzleR.position, _rv.Visuals.TurretHead.forward, dmg, 42f, new Color(0.15f, 0.95f, 1f));
                }
                else
                {
                    Vector3 muzzle = _rv.Visuals.TurretHead.position + _rv.Visuals.TurretHead.forward * 1.25f;
                    FireBullet(muzzle, _rv.Visuals.TurretHead.forward, dmg, 40f, new Color(0.15f, 0.95f, 1f));
                }
                SynthAudio.Instance?.PlayShoot();
            }
        }

        private void UpdateMissiles(float dt)
        {
            if (_missileLevel <= 0) return;
            _missileTimer -= dt;
            if (_missileTimer > 0f) return;

            EnemyBase firstTarget = FindNearestEnemy(transform.position, 32f);
            if (firstTarget == null) return;

            _missileTimer = Mathf.Max(1.2f, 2.8f - _missileLevel * 0.28f);
            int salvoCount = 1 + _missileLevel;
            float dmg = 28f + _missileLevel * 12f;
            float blastRadius = 3.5f + _missileLevel * 0.55f;

            for (int i = 0; i < salvoCount; i++)
            {
                _muzzleToggle = !_muzzleToggle;
                Vector3 side = _muzzleToggle ? transform.right : -transform.right;
                Vector3 spawnPos = transform.position + Vector3.up * 1.55f + side * 1.25f;
                Vector3 launchDir = (transform.forward * 0.4f + side * 0.85f).normalized;

                var go = new GameObject("HomingMissile");
                go.transform.position = spawnPos;
                var proj = go.AddComponent<Projectile>();
                proj.InitMissile(launchDir, dmg, 24f, blastRadius, new Color(1f, 0.22f, 0.55f));
            }
            SynthAudio.Instance?.PlayMissile();
        }

        private void UpdateArcCoil(float dt)
        {
            if (_arcLevel <= 0) return;
            _arcTimer -= dt;
            if (_arcTimer > 0f) return;

            float range = 11.5f + _arcLevel * 2.2f;
            int maxTargets = 2 + _arcLevel * 2;
            float dmg = 18f + _arcLevel * 10f;

            var hit = new List<EnemyBase>();
            Vector3 origin = _rv.Visuals.ArcCoilTop != null ? _rv.Visuals.ArcCoilTop.position : transform.position + Vector3.up * 2f;
            Vector3 currentPos = origin;

            for (int i = 0; i < maxTargets; i++)
            {
                EnemyBase next = FindNearestEnemyExcluding(currentPos, i == 0 ? range : 9.5f, hit);
                if (next == null) break;

                hit.Add(next);
                Vector3 targetPos = next.transform.position + Vector3.up * 0.8f;
                NeonVisuals.SpawnBeam(currentPos, targetPos, new Color(0.72f, 0.38f, 1f), 0.22f, 0.18f, true);
                next.TakeDamage(dmg, (next.transform.position - currentPos).normalized * 3f, false);
                currentPos = targetPos;
            }

            if (hit.Count > 0)
            {
                _arcTimer = Mathf.Max(0.7f, 1.75f - _arcLevel * 0.18f);
                SynthAudio.Instance?.PlayZap();
            }
            else
            {
                _arcTimer = 0.25f;
            }
        }

        private void UpdateNitroFlames(float dt)
        {
            if (_nitroLevel <= 0 || !_rv.IsNitroActive) return;
            _flameTimer -= dt;
            if (_flameTimer > 0f) return;
            _flameTimer = 0.12f;

            Vector3 flamePos = transform.position - transform.forward * 2.3f;
            flamePos.y = 0.2f;
            NeonVisuals.SpawnBurst(flamePos, new Color(0.2f, 0.78f, 1f), 4, 0.3f, 3.5f, 0.4f);

            float dmg = 14f + _nitroLevel * 8f;
            var enemies = EnemyBase.ActiveEnemies;
            for (int i = enemies.Count - 1; i >= 0; i--)
            {
                var e = enemies[i];
                if (e == null || e.IsDead) continue;
                if ((e.transform.position - flamePos).sqrMagnitude < 12f)
                {
                    e.TakeDamage(dmg, Vector3.zero, false);
                }
            }
        }

        public static void FireBullet(Vector3 pos, Vector3 dir, float damage, float speed, Color color, bool isEnemy = false)
        {
            var go = new GameObject(isEnemy ? "EnemyBolt" : "PlayerBolt");
            go.transform.position = pos;
            var proj = go.AddComponent<Projectile>();
            proj.InitBullet(dir.normalized, damage, speed, color, isEnemy);
        }

        public static EnemyBase FindNearestEnemy(Vector3 from, float maxRange)
        {
            EnemyBase best = null;
            float bestSq = maxRange * maxRange;
            var enemies = EnemyBase.ActiveEnemies;
            for (int i = 0; i < enemies.Count; i++)
            {
                var e = enemies[i];
                if (e == null || e.IsDead) continue;
                float sq = (e.transform.position - from).sqrMagnitude;
                if (sq < bestSq)
                {
                    bestSq = sq;
                    best = e;
                }
            }
            return best;
        }

        private static EnemyBase FindNearestEnemyExcluding(Vector3 from, float maxRange, List<EnemyBase> exclude)
        {
            EnemyBase best = null;
            float bestSq = maxRange * maxRange;
            var enemies = EnemyBase.ActiveEnemies;
            for (int i = 0; i < enemies.Count; i++)
            {
                var e = enemies[i];
                if (e == null || e.IsDead || exclude.Contains(e)) continue;
                float sq = (e.transform.position - from).sqrMagnitude;
                if (sq < bestSq)
                {
                    bestSq = sq;
                    best = e;
                }
            }
            return best;
        }
    }
}
