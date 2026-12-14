using UnityEngine;

namespace IronNomad
{
    public class Projectile : MonoBehaviour
    {
        private Vector3 _dir;
        private float _speed;
        private float _damage;
        private float _blastRadius;
        private bool _isMissile;
        private bool _isEnemy;
        private float _life = 2.4f;
        private Color _color;

        public void InitBullet(Vector3 dir, float damage, float speed, Color color, bool isEnemy)
        {
            _dir = new Vector3(dir.x, 0f, dir.z).normalized;
            _damage = damage;
            _speed = speed;
            _color = color;
            _isEnemy = isEnemy;
            _isMissile = false;
            _life = isEnemy ? 3.2f : 1.5f;

            transform.rotation = Quaternion.LookRotation(_dir);
            var mat = NeonVisuals.GetNeonMat($"proj_{ColorUtility.ToHtmlStringRGB(color)}", color, color, 3.2f);
            Vector3 scale = isEnemy ? new Vector3(0.32f, 0.32f, 0.85f) : new Vector3(0.2f, 0.2f, 0.95f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Bolt", transform, Vector3.zero, scale, mat);
        }

        public void InitMissile(Vector3 dir, float damage, float speed, float blastRadius, Color color)
        {
            _dir = new Vector3(dir.x, 0f, dir.z).normalized;
            _damage = damage;
            _speed = speed;
            _blastRadius = blastRadius;
            _color = color;
            _isMissile = true;
            _isEnemy = false;
            _life = 3.2f;

            transform.rotation = Quaternion.LookRotation(_dir);
            var mat = NeonVisuals.GetNeonMat("missile_mat", color, color, 3.2f);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Body", transform, Vector3.zero, new Vector3(0.28f, 0.28f, 0.9f), mat);

            var trail = gameObject.AddComponent<TrailRenderer>();
            trail.time = 0.28f;
            trail.startWidth = 0.2f;
            trail.endWidth = 0.02f;
            trail.sharedMaterial = NeonVisuals.GetUnlitMat("missile_trail", color, 2.2f);
            trail.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private void Update()
        {
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying) return;

            float dt = Time.deltaTime;
            _life -= dt;
            if (_life <= 0f)
            {
                if (_isMissile) Explode();
                else Destroy(gameObject);
                return;
            }

            if (_isMissile)
            {
                var target = RVWeapons.FindNearestEnemy(transform.position, 28f);
                if (target != null)
                {
                    Vector3 desired = target.transform.position - transform.position;
                    desired.y = 0f;
                    if (desired.sqrMagnitude > 0.01f)
                    {
                        _dir = Vector3.RotateTowards(_dir, desired.normalized, 6.2f * dt, 0f).normalized;
                        transform.rotation = Quaternion.LookRotation(_dir);
                    }
                }
            }

            transform.position += _dir * (_speed * dt);

            if (_isEnemy)
            {
                var rv = GameManager.Instance != null ? GameManager.Instance.PlayerRV : null;
                if (rv != null)
                {
                    Vector3 diff = rv.transform.position - transform.position;
                    diff.y = 0f;
                    if (diff.sqrMagnitude < (rv.collisionRadius + 0.45f) * (rv.collisionRadius + 0.45f))
                    {
                        rv.TakeDamage(_damage);
                        NeonVisuals.SpawnBurst(transform.position, _color, 6, 0.2f, 6f, 0.28f);
                        Destroy(gameObject);
                    }
                }
                return;
            }

            // Player projectile hits enemies
            var enemies = EnemyBase.ActiveEnemies;
            for (int i = enemies.Count - 1; i >= 0; i--)
            {
                var e = enemies[i];
                if (e == null || e.IsDead) continue;
                Vector3 diff = e.transform.position - transform.position;
                diff.y = 0f;
                float hitR = e.collisionRadius + (_isMissile ? 0.65f : 0.45f);
                if (diff.sqrMagnitude < hitR * hitR)
                {
                    if (_isMissile)
                    {
                        Explode();
                    }
                    else
                    {
                        e.TakeDamage(_damage, _dir * 2.5f, false);
                        NeonVisuals.SpawnBurst(transform.position, _color, 4, 0.16f, 6f, 0.2f);
                        Destroy(gameObject);
                    }
                    return;
                }
            }

            // Player projectile hits scrap piles
            var piles = ScrapPile.ActivePiles;
            for (int i = piles.Count - 1; i >= 0; i--)
            {
                var p = piles[i];
                if (p == null) continue;
                Vector3 diff = p.transform.position - transform.position;
                diff.y = 0f;
                if (diff.sqrMagnitude < (p.radius + 0.4f) * (p.radius + 0.4f))
                {
                    p.Hit(_damage, _dir);
                    if (_isMissile) Explode();
                    else Destroy(gameObject);
                    return;
                }
            }
        }

        private void Explode()
        {
            NeonVisuals.SpawnBurst(transform.position, _color, 16, 0.34f, 12f, 0.45f);
            NeonVisuals.SpawnShockwave(transform.position, _blastRadius, _color, 0.28f);
            SynthAudio.Instance?.PlayExplosion(false);
            CameraRig.Instance?.Shake(0.24f, 0.12f);

            var enemies = EnemyBase.ActiveEnemies;
            for (int i = enemies.Count - 1; i >= 0; i--)
            {
                var e = enemies[i];
                if (e == null || e.IsDead) continue;
                Vector3 diff = e.transform.position - transform.position;
                diff.y = 0f;
                if (diff.magnitude <= _blastRadius + e.collisionRadius)
                {
                    e.TakeDamage(_damage, diff.normalized * 8f, false);
                }
            }
            Destroy(gameObject);
        }
    }
}
