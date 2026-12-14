using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public enum EnemyType
    {
        Swarmer,
        SawBomber,
        SniperTurret,
        HeavyRammer,
        BossHarvester
    }

    public class EnemyBase : MonoBehaviour
    {
        public static readonly List<EnemyBase> ActiveEnemies = new List<EnemyBase>();
        public static EnemyBase ActiveBoss { get; private set; }

        public EnemyType Type { get; private set; }
        public float MaxHealth { get; private set; }
        public float CurrentHealth { get; private set; }
        public float collisionRadius = 1.0f;
        public float contactDamage = 12f;
        public bool IsDead { get; private set; }

        private float _moveSpeed;
        private Vector3 _knockbackVel;
        private Color _themeColor;
        private Transform _spinPart;
        private float _attackTimer;
        private float _bossDashTimer;
        private Vector3 _bossDashDir;
        private LineRenderer _sniperSight;
        private float _sniperCharge;
        private int _scoreValue;

        public static EnemyBase Spawn(EnemyType type, Vector3 position, float difficultyScale)
        {
            var go = new GameObject($"Enemy_{type}");
            go.transform.position = new Vector3(position.x, 0f, position.z);
            var enemy = go.AddComponent<EnemyBase>();
            enemy.Init(type, difficultyScale);
            return enemy;
        }

        private void Init(EnemyType type, float diff)
        {
            Type = type;
            ActiveEnemies.Add(this);

            switch (type)
            {
                case EnemyType.Swarmer:
                    MaxHealth = 22f * diff;
                    _moveSpeed = 9.5f + Mathf.Min(4f, diff * 1.1f);
                    collisionRadius = 0.85f;
                    contactDamage = 10f;
                    _scoreValue = 15;
                    _themeColor = new Color(1f, 0.32f, 0.18f);
                    BuildSwarmer();
                    break;

                case EnemyType.SawBomber:
                    MaxHealth = 32f * diff;
                    _moveSpeed = 12.2f + Mathf.Min(3.5f, diff);
                    collisionRadius = 1.05f;
                    contactDamage = 24f;
                    _scoreValue = 30;
                    _themeColor = new Color(1f, 0.15f, 0.55f);
                    BuildSawBomber();
                    break;

                case EnemyType.SniperTurret:
                    MaxHealth = 42f * diff;
                    _moveSpeed = 6.2f;
                    collisionRadius = 1.1f;
                    contactDamage = 12f;
                    _scoreValue = 45;
                    _themeColor = new Color(1f, 0.22f, 0.22f);
                    _attackTimer = 1.8f;
                    BuildSniper();
                    break;

                case EnemyType.HeavyRammer:
                    MaxHealth = 115f * diff;
                    _moveSpeed = 8.4f + Mathf.Min(3f, diff * 0.8f);
                    collisionRadius = 1.6f;
                    contactDamage = 22f;
                    _scoreValue = 70;
                    _themeColor = new Color(0.82f, 0.24f, 1f);
                    BuildHeavyRammer();
                    break;

                case EnemyType.BossHarvester:
                    MaxHealth = 780f * diff;
                    _moveSpeed = 8.2f;
                    collisionRadius = 3.1f;
                    contactDamage = 32f;
                    _scoreValue = 500;
                    _themeColor = new Color(1f, 0.18f, 0.32f);
                    _attackTimer = 2.4f;
                    ActiveBoss = this;
                    BuildBoss();
                    break;
            }

            CurrentHealth = MaxHealth;
        }

        private void OnDestroy()
        {
            ActiveEnemies.Remove(this);
            if (ActiveBoss == this) ActiveBoss = null;
        }

        private void BuildSwarmer()
        {
            var mat = NeonVisuals.GetNeonMat("en_swarmer", new Color(0.25f, 0.08f, 0.08f), _themeColor, 2.4f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Body", transform, new Vector3(0f, 0.5f, 0f), new Vector3(1.1f, 0.55f, 1.45f), mat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Nose", transform, new Vector3(0f, 0.55f, 0.72f), new Vector3(0.55f, 0.35f, 0.55f), mat, new Vector3(0f, 45f, 0f));
        }

        private void BuildSawBomber()
        {
            var bodyMat = NeonVisuals.GetNeonMat("en_bomber_b", new Color(0.22f, 0.06f, 0.16f), _themeColor, 2.8f);
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "Core", transform, new Vector3(0f, 0.55f, 0f), new Vector3(1.25f, 0.35f, 1.25f), bodyMat);
            var spinner = new GameObject("Spinner").transform;
            spinner.SetParent(transform, false);
            spinner.localPosition = new Vector3(0f, 0.55f, 0f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Blade1", spinner, Vector3.zero, new Vector3(2.0f, 0.12f, 0.45f), bodyMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Blade2", spinner, Vector3.zero, new Vector3(0.45f, 0.12f, 2.0f), bodyMat);
            _spinPart = spinner;
        }

        private void BuildSniper()
        {
            var bodyMat = NeonVisuals.GetNeonMat("en_sniper", new Color(0.18f, 0.12f, 0.15f), _themeColor, 2.5f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Base", transform, new Vector3(0f, 0.65f, 0f), new Vector3(1.4f, 0.85f, 1.4f), bodyMat, new Vector3(0f, 45f, 0f));
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Cannon", transform, new Vector3(0f, 0.9f, 0.85f), new Vector3(0.32f, 0.32f, 1.4f), bodyMat);

            var lrGo = new GameObject("LaserSight");
            lrGo.transform.SetParent(transform, false);
            _sniperSight = lrGo.AddComponent<LineRenderer>();
            _sniperSight.sharedMaterial = NeonVisuals.GetUnlitMat("sniper_sight", new Color(1f, 0.12f, 0.12f), 2.5f);
            _sniperSight.startWidth = 0.08f;
            _sniperSight.endWidth = 0.08f;
            _sniperSight.positionCount = 2;
            _sniperSight.useWorldSpace = true;
            _sniperSight.enabled = false;
            _sniperSight.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private void BuildHeavyRammer()
        {
            var armorMat = NeonVisuals.GetNeonMat("en_heavy", new Color(0.18f, 0.1f, 0.25f), _themeColor, 2.2f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Truck", transform, new Vector3(0f, 0.9f, 0f), new Vector3(2.2f, 1.35f, 3.1f), armorMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "FrontPlow", transform, new Vector3(0f, 0.65f, 1.75f), new Vector3(2.45f, 0.65f, 0.5f), armorMat);
        }

        private void BuildBoss()
        {
            var coreMat = NeonVisuals.GetNeonMat("boss_core", new Color(0.2f, 0.06f, 0.1f), _themeColor, 3.0f);
            var goldMat = NeonVisuals.GetNeonMat("boss_gold", new Color(1f, 0.78f, 0.2f), new Color(1f, 0.8f, 0.2f), 3.0f);
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "Fortress", transform, new Vector3(0f, 1.4f, 0f), new Vector3(4.8f, 1.3f, 4.8f), coreMat);
            NeonVisuals.CreatePart(PrimitiveType.Sphere, "Reactor", transform, new Vector3(0f, 2.65f, 0f), Vector3.one * 2.1f, goldMat);

            var spinner = new GameObject("BossBlades").transform;
            spinner.SetParent(transform, false);
            spinner.localPosition = new Vector3(0f, 1.15f, 0f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Arm1", spinner, Vector3.zero, new Vector3(6.8f, 0.55f, 1.1f), coreMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Arm2", spinner, Vector3.zero, new Vector3(1.1f, 0.55f, 6.8f), coreMat);
            _spinPart = spinner;
        }

        private void Update()
        {
            if (IsDead) return;
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying) return;

            var rv = GameManager.Instance != null ? GameManager.Instance.PlayerRV : null;
            if (rv == null) return;

            float dt = Time.deltaTime;
            if (_spinPart != null)
            {
                _spinPart.Rotate(0f, (Type == EnemyType.BossHarvester ? 110f : 420f) * dt, 0f);
            }

            Vector3 toPlayer = rv.transform.position - transform.position;
            toPlayer.y = 0f;
            float dist = toPlayer.magnitude;
            Vector3 dir = dist > 0.01f ? toPlayer / dist : transform.forward;

            // Knockback decay
            if (_knockbackVel.sqrMagnitude > 0.05f)
            {
                transform.position += _knockbackVel * dt;
                _knockbackVel = Vector3.Lerp(_knockbackVel, Vector3.zero, 8f * dt);
            }

            if (Type == EnemyType.SniperTurret)
            {
                UpdateSniperBehavior(dir, dist, dt);
            }
            else if (Type == EnemyType.BossHarvester)
            {
                UpdateBossBehavior(dir, dist, dt);
            }
            else
            {
                transform.position += dir * (_moveSpeed * dt);
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir), 8f * dt);

                if (Type == EnemyType.SawBomber && dist < 2.6f)
                {
                    DetonateBomber(rv);
                }
            }
        }

        private void UpdateSniperBehavior(Vector3 dir, float dist, float dt)
        {
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir), 7f * dt);

            if (dist > 17f)
            {
                transform.position += dir * (_moveSpeed * dt);
            }
            else if (dist < 11f)
            {
                transform.position -= dir * (_moveSpeed * 0.65f * dt);
            }

            _attackTimer -= dt;
            if (_attackTimer <= 0.75f && _attackTimer > 0f && dist < 26f)
            {
                _sniperCharge += dt;
                _sniperSight.enabled = true;
                _sniperSight.SetPosition(0, transform.position + Vector3.up * 0.9f);
                _sniperSight.SetPosition(1, transform.position + Vector3.up * 0.9f + transform.forward * 24f);
            }
            else if (_attackTimer <= 0f)
            {
                _sniperSight.enabled = false;
                _attackTimer = 2.6f;
                RVWeapons.FireBullet(transform.position + Vector3.up * 0.9f + transform.forward * 1.3f, transform.forward, 16f, 24f, new Color(1f, 0.18f, 0.18f), true);
                SynthAudio.Instance?.PlayShoot();
            }
        }

        private void UpdateBossBehavior(Vector3 dir, float dist, float dt)
        {
            if (_bossDashTimer > 0f)
            {
                _bossDashTimer -= dt;
                transform.position += _bossDashDir * (_moveSpeed * 2.5f * dt);
                return;
            }

            transform.position += dir * (_moveSpeed * dt);
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir), 4f * dt);

            _attackTimer -= dt;
            if (_attackTimer <= 0f)
            {
                _attackTimer = 2.8f;
                if (Random.value < 0.45f && dist < 24f)
                {
                    // Dash charge!
                    _bossDashDir = dir;
                    _bossDashTimer = 0.75f;
                    NeonVisuals.SpawnShockwave(transform.position, 4.5f, _themeColor, 0.35f);
                }
                else
                {
                    // Radial neon barrage
                    int count = 12;
                    for (int i = 0; i < count; i++)
                    {
                        float a = i * Mathf.PI * 2f / count + Time.time;
                        Vector3 bDir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                        RVWeapons.FireBullet(transform.position + Vector3.up * 1.1f + bDir * 2.5f, bDir, 16f, 16f, _themeColor, true);
                    }
                    SynthAudio.Instance?.PlayMissile();
                }
            }
        }

        private void DetonateBomber(RVController rv)
        {
            NeonVisuals.SpawnBurst(transform.position + Vector3.up * 0.7f, _themeColor, 18, 0.32f, 12f, 0.45f);
            NeonVisuals.SpawnShockwave(transform.position, 4.2f, _themeColor, 0.25f);
            SynthAudio.Instance?.PlayExplosion(false);
            if ((rv.transform.position - transform.position).magnitude < 4.5f)
            {
                rv.TakeDamage(contactDamage);
            }
            Die(false);
        }

        public void TakeDamage(float amount, Vector3 knockback, bool isRam)
        {
            if (IsDead) return;

            CurrentHealth -= amount;
            float kbMult = Type == EnemyType.BossHarvester ? 0.12f : (Type == EnemyType.HeavyRammer ? 0.4f : 1f);
            _knockbackVel += knockback * kbMult;

            if (isRam)
            {
                NeonVisuals.SpawnBurst(transform.position + Vector3.up * 0.7f, _themeColor, 6, 0.2f, 8f, 0.25f);
            }

            if (CurrentHealth <= 0f)
            {
                Die(true);
            }
        }

        private void Die(bool dropLoot)
        {
            if (IsDead) return;
            IsDead = true;

            bool isBoss = Type == EnemyType.BossHarvester;
            NeonVisuals.SpawnBurst(transform.position + Vector3.up * 0.8f, _themeColor, isBoss ? 36 : 12, isBoss ? 0.48f : 0.26f, isBoss ? 16f : 10f, isBoss ? 0.75f : 0.4f);
            if (isBoss)
            {
                NeonVisuals.SpawnShockwave(transform.position, 10f, new Color(1f, 0.85f, 0.2f), 0.5f);
                CameraRig.Instance?.Shake(0.9f, 0.45f);
                SynthAudio.Instance?.PlayExplosion(true);
            }
            else
            {
                SynthAudio.Instance?.PlayExplosion(false);
            }

            GameManager.Instance?.OnEnemyKilled(_scoreValue, isBoss);

            if (dropLoot)
            {
                if (isBoss)
                {
                    for (int i = 0; i < 6; i++) IronScrap.Spawn(transform.position, ScrapTier.CoreAlloy);
                    for (int i = 0; i < 10; i++) IronScrap.Spawn(transform.position, ScrapTier.Refined);
                }
                else if (Type == EnemyType.HeavyRammer)
                {
                    for (int i = 0; i < 3; i++) IronScrap.Spawn(transform.position, ScrapTier.Refined);
                    IronScrap.Spawn(transform.position, ScrapTier.Common);
                }
                else if (Type == EnemyType.SniperTurret || Type == EnemyType.SawBomber)
                {
                    IronScrap.Spawn(transform.position, ScrapTier.Refined);
                    IronScrap.Spawn(transform.position, ScrapTier.Common);
                }
                else
                {
                    IronScrap.Spawn(transform.position, ScrapTier.Common);
                    if (Random.value < 0.25f) IronScrap.Spawn(transform.position, ScrapTier.Common);
                }
            }

            Destroy(gameObject);
        }
    }
}
