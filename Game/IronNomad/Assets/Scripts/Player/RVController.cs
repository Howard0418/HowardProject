using UnityEngine;

namespace IronNomad
{
    public class RVController : MonoBehaviour
    {
        [Header("Driving Stats")]
        public float baseMaxSpeed = 18.5f;
        public float acceleration = 28f;
        public float reverseSpeed = 10f;
        public float turnSpeed = 155f;
        public float driftGrip = 3.8f;

        [Header("Combat & Survival")]
        public float maxHealth = 120f;
        public float currentHealth = 120f;
        public float baseMagnetRadius = 6.5f;
        public float collisionRadius = 1.65f;

        [Header("Nitro")]
        public float maxNitro = 100f;
        public float currentNitro = 100f;
        public float nitroDrainRate = 48f;
        public float nitroRechargeRate = 18f;

        public Vector3 CurrentVelocity { get; private set; }
        public bool IsNitroActive { get; private set; }
        public bool IsDrifting { get; private set; }
        public float MagnetRadius { get; private set; }
        public float MagnetPullSpeed { get; private set; }
        public float IronBonusMultiplier { get; private set; } = 1f;
        public float CurrentSpeed => CurrentVelocity.magnitude;

        public RVVisualBuilder Visuals { get; private set; }
        public RVWeapons Weapons { get; private set; }
        public ArmedTrailer Trailer { get; private set; }

        private float _invulnTimer;
        private float _ramSoundCooldown;
        private float _driftSparkTimer;
        private float _maxSpeed;
        private float _ramDamageMult = 1f;
        private float _ramSelfDamageMult = 1f;
        private float _ironHealAmount;
        private float _nitroSpeedMult = 1.55f;
        private float _nitroRechargeMult = 1f;

        private void Awake()
        {
            Visuals = gameObject.AddComponent<RVVisualBuilder>();
            Visuals.Build();
            Weapons = gameObject.AddComponent<RVWeapons>();
            ResetState();
        }

        public void ResetState()
        {
            transform.position = Vector3.zero;
            transform.rotation = Quaternion.identity;
            CurrentVelocity = Vector3.zero;
            maxHealth = 120f;
            currentHealth = maxHealth;
            currentNitro = maxNitro;
            IsNitroActive = false;
            IsDrifting = false;
            _invulnTimer = 0f;

            if (Trailer != null)
            {
                Destroy(Trailer.gameObject);
                Trailer = null;
            }

            if (GameManager.Instance != null)
            {
                OnUpgradesChanged(GameManager.Instance.Upgrades);
            }
        }

        public void OnUpgradesChanged(UpgradeSystem upgrades)
        {
            int sawLvl = upgrades.GetLevel(UpgradeId.SawBumper);
            int magnetLvl = upgrades.GetLevel(UpgradeId.MagnetCore);
            int nitroLvl = upgrades.GetLevel(UpgradeId.NitroEngine);
            int armorLvl = upgrades.GetLevel(UpgradeId.ArmorPlating);
            int trailerLvl = upgrades.GetLevel(UpgradeId.ArmedTrailer);

            _ramDamageMult = 1f + (sawLvl > 0 ? 0.6f + (sawLvl - 1) * 0.4f : 0f);
            _ramSelfDamageMult = Mathf.Max(0.2f, 1f - (sawLvl > 0 ? 0.35f + (sawLvl - 1) * 0.12f : 0f));

            MagnetRadius = baseMagnetRadius * (1f + (magnetLvl > 0 ? 0.55f + (magnetLvl - 1) * 0.35f : 0f));
            MagnetPullSpeed = 14f + magnetLvl * 7f;
            IronBonusMultiplier = 1f + Mathf.Max(0, magnetLvl - 1) * 0.15f;

            _maxSpeed = baseMaxSpeed * (1f + (nitroLvl > 0 ? 0.15f + (nitroLvl - 1) * 0.1f : 0f));
            _nitroSpeedMult = 1.55f + nitroLvl * 0.08f;
            _nitroRechargeMult = 1f + nitroLvl * 0.28f;
            maxNitro = 100f + nitroLvl * 20f;

            _ironHealAmount = armorLvl > 0 ? 0.8f + (armorLvl - 1) * 0.55f : 0f;

            Visuals.RefreshUpgrades(upgrades, MagnetRadius);
            Weapons.SyncUpgrades(upgrades);

            if (trailerLvl > 0)
            {
                if (Trailer == null)
                {
                    var tGo = new GameObject("ArmedTrailer");
                    tGo.transform.position = transform.position - transform.forward * 4.5f;
                    tGo.transform.rotation = transform.rotation;
                    Trailer = tGo.AddComponent<ArmedTrailer>();
                    Trailer.Init(this);
                }
                Trailer.SetLevel(trailerLvl);
            }
        }

        public void IncreaseMaxHealth(float amount, float healNow)
        {
            maxHealth += amount;
            currentHealth = Mathf.Min(maxHealth, currentHealth + healNow);
        }

        public void OnIronAbsorbed(int ironValue)
        {
            if (_ironHealAmount > 0f && currentHealth < maxHealth)
            {
                currentHealth = Mathf.Min(maxHealth, currentHealth + _ironHealAmount * Mathf.Max(1f, ironValue * 0.35f));
            }
        }

        private void Update()
        {
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying)
                return;

            float dt = Time.deltaTime;
            if (_invulnTimer > 0f) _invulnTimer -= dt;
            if (_ramSoundCooldown > 0f) _ramSoundCooldown -= dt;

            HandleDriving(dt);
            HandleCollisions();
        }

        private void HandleDriving(float dt)
        {
            float throttle = 0f;
            if (Input.GetKey(KeyCode.W) || Input.GetKey(KeyCode.UpArrow)) throttle += 1f;
            if (Input.GetKey(KeyCode.S) || Input.GetKey(KeyCode.DownArrow)) throttle -= 1f;

            float steer = 0f;
            if (Input.GetKey(KeyCode.D) || Input.GetKey(KeyCode.RightArrow)) steer += 1f;
            if (Input.GetKey(KeyCode.A) || Input.GetKey(KeyCode.LeftArrow)) steer -= 1f;

            bool wantsNitro = Input.GetKey(KeyCode.Space) || Input.GetKey(KeyCode.LeftShift);
            bool wasNitro = IsNitroActive;

            if (wantsNitro && currentNitro > (wasNitro ? 1f : 12f))
            {
                IsNitroActive = true;
                currentNitro = Mathf.Max(0f, currentNitro - nitroDrainRate * dt);
                if (!wasNitro && SynthAudio.Instance != null)
                {
                    SynthAudio.Instance.PlayNitro();
                }
                if (throttle <= 0f) throttle = 1f; // Nitro pushes forward automatically
            }
            else
            {
                IsNitroActive = false;
                currentNitro = Mathf.Min(maxNitro, currentNitro + nitroRechargeRate * _nitroRechargeMult * dt);
            }

            Vector3 forward = transform.forward;
            Vector3 right = transform.right;

            float forwardSpeed = Vector3.Dot(CurrentVelocity, forward);
            float lateralSpeed = Vector3.Dot(CurrentVelocity, right);

            float targetMax = IsNitroActive ? _maxSpeed * _nitroSpeedMult : _maxSpeed;
            float accel = IsNitroActive ? acceleration * 1.9f : acceleration;

            if (throttle > 0.01f)
            {
                forwardSpeed += throttle * accel * dt;
            }
            else if (throttle < -0.01f)
            {
                if (forwardSpeed > 1.5f)
                    forwardSpeed -= acceleration * 1.45f * dt; // braking
                else
                    forwardSpeed += throttle * acceleration * 0.7f * dt; // reversing
            }
            else
            {
                forwardSpeed = Mathf.MoveTowards(forwardSpeed, 0f, 12f * dt);
            }

            forwardSpeed = Mathf.Clamp(forwardSpeed, -reverseSpeed, targetMax);

            // Steering (works smoothly even at low speed)
            float speedFactor = Mathf.Clamp01(Mathf.Abs(forwardSpeed) / 5.5f + 0.35f);
            float dirSign = forwardSpeed >= -0.2f ? 1f : -1f;
            float turnAmount = steer * turnSpeed * speedFactor * dirSign * dt;
            transform.Rotate(0f, turnAmount, 0f);

            // Recompute forward/right after rotation, preserving momentum for natural drift!
            forward = transform.forward;
            right = transform.right;

            // Transfer a little lateral drift when steering hard at speed
            float grip = IsNitroActive ? driftGrip * 0.85f : driftGrip;
            lateralSpeed = Mathf.Lerp(lateralSpeed, 0f, 1f - Mathf.Exp(-grip * dt));

            // Rebuild planar velocity from old world velocity blended with new facing
            Vector3 oldVel = CurrentVelocity;
            float oldForward = Vector3.Dot(oldVel, forward);
            float oldLateral = Vector3.Dot(oldVel, right);
            float blendedForward = Mathf.Lerp(oldForward, forwardSpeed, 1f - Mathf.Exp(-10f * dt));
            float blendedLateral = Mathf.Lerp(oldLateral, 0f, 1f - Mathf.Exp(-grip * dt));

            CurrentVelocity = forward * blendedForward + right * blendedLateral;
            CurrentVelocity = new Vector3(CurrentVelocity.x, 0f, CurrentVelocity.z);

            transform.position += CurrentVelocity * dt;

            // Keep RV in a generous arena radius (140m) so player never gets lost infinitely
            float maxArenaRadius = 135f;
            Vector3 flatPos = new Vector3(transform.position.x, 0f, transform.position.z);
            if (flatPos.magnitude > maxArenaRadius)
            {
                flatPos = flatPos.normalized * maxArenaRadius;
                transform.position = flatPos;
                CurrentVelocity *= 0.7f;
            }

            IsDrifting = Mathf.Abs(blendedLateral) > 3.2f && CurrentSpeed > 7f;
            if (IsDrifting)
            {
                _driftSparkTimer -= dt;
                if (_driftSparkTimer <= 0f)
                {
                    _driftSparkTimer = 0.08f;
                    NeonVisuals.SpawnBurst(transform.position - transform.forward * 1.5f, new Color(0.2f, 0.9f, 1f), 2, 0.14f, 4.5f, 0.25f);
                }
            }

            Visuals.UpdateAnimations(steer, IsDrifting, IsNitroActive, CurrentSpeed);
        }

        private void HandleCollisions()
        {
            // Ramming Enemies
            var enemies = EnemyBase.ActiveEnemies;
            for (int i = enemies.Count - 1; i >= 0; i--)
            {
                var enemy = enemies[i];
                if (enemy == null || enemy.IsDead) continue;

                Vector3 diff = enemy.transform.position - transform.position;
                diff.y = 0f;
                float minDist = collisionRadius + enemy.collisionRadius;
                if (diff.sqrMagnitude < minDist * minDist)
                {
                    Vector3 pushDir = diff.sqrMagnitude > 0.001f ? diff.normalized : transform.forward;
                    float impactSpeed = Mathf.Max(0f, Vector3.Dot(CurrentVelocity, pushDir));
                    bool highSpeedRam = impactSpeed > 9.5f || IsNitroActive;

                    if (highSpeedRam)
                    {
                        float ramDmg = (14f + impactSpeed * 2.1f) * _ramDamageMult * (IsNitroActive ? 1.55f : 1f);
                        enemy.TakeDamage(ramDmg, pushDir * (14f + impactSpeed * 0.6f), true);

                        if (_ramSoundCooldown <= 0f)
                        {
                            _ramSoundCooldown = 0.09f;
                            SynthAudio.Instance?.PlayRam(IsNitroActive || ramDmg > 45f);
                            CameraRig.Instance?.Shake(IsNitroActive ? 0.55f : 0.3f, 0.14f);
                            if (IsNitroActive) CameraRig.Instance?.Hitstop(0.035f);
                        }

                        // Slight bounce / momentum drag unless nitro
                        if (!IsNitroActive)
                        {
                            CurrentVelocity *= 0.88f;
                        }

                        // Reduced self-damage on ramming big enemies
                        if (!IsNitroActive && enemy.contactDamage > 0f)
                        {
                            TakeDamage(enemy.contactDamage * 0.35f * _ramSelfDamageMult);
                        }
                    }
                    else
                    {
                        // Low speed bump: enemy hurts RV and bounces apart
                        enemy.TakeDamage(8f * _ramDamageMult, pushDir * 6f, true);
                        TakeDamage(enemy.contactDamage * _ramSelfDamageMult);
                        CurrentVelocity -= pushDir * 3.5f;
                    }
                }
            }

            // Ramming Scrap Piles
            var piles = ScrapPile.ActivePiles;
            for (int i = piles.Count - 1; i >= 0; i--)
            {
                var pile = piles[i];
                if (pile == null) continue;
                Vector3 diff = pile.transform.position - transform.position;
                diff.y = 0f;
                float minDist = collisionRadius + pile.radius;
                if (diff.sqrMagnitude < minDist * minDist)
                {
                    float dmg = (18f + CurrentSpeed * 2.2f) * _ramDamageMult * (IsNitroActive ? 1.8f : 1f);
                    pile.Hit(dmg, diff.normalized);
                    SynthAudio.Instance?.PlayRam(false);
                    CameraRig.Instance?.Shake(0.28f, 0.1f);
                    if (!IsNitroActive) CurrentVelocity *= 0.82f;
                }
            }
        }

        public void TakeDamage(float amount)
        {
            if (_invulnTimer > 0f || amount <= 0f) return;
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying) return;

            currentHealth -= amount;
            _invulnTimer = 0.42f;
            SynthAudio.Instance?.PlayDamage();
            CameraRig.Instance?.Shake(0.45f, 0.18f);
            NeonVisuals.SpawnBurst(transform.position + Vector3.up * 0.8f, new Color(1f, 0.25f, 0.2f), 8, 0.24f, 8f, 0.35f);

            if (currentHealth <= 0f)
            {
                currentHealth = 0f;
                NeonVisuals.SpawnBurst(transform.position + Vector3.up, new Color(1f, 0.4f, 0.15f), 28, 0.45f, 15f, 0.7f);
                SynthAudio.Instance?.PlayExplosion(true);
                GameManager.Instance?.TriggerGameOver();
            }
        }
    }
}
