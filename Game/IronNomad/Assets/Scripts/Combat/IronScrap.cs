using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public enum ScrapTier { Common, Refined, CoreAlloy }

    public class IronScrap : MonoBehaviour
    {
        public static readonly List<IronScrap> ActiveScraps = new List<IronScrap>();

        private int _value;
        private Vector3 _popVelocity;
        private float _spinSpeed;
        private float _lifeTimer = 45f;
        private bool _isMagnetized;
        private LineRenderer _pullBeam;
        private Color _glowColor;

        public static void Spawn(Vector3 position, ScrapTier tier)
        {
            var go = new GameObject($"IronScrap_{tier}");
            go.transform.position = new Vector3(position.x, 0.55f, position.z);
            var scrap = go.AddComponent<IronScrap>();
            scrap.Init(tier);
        }

        private void Init(ScrapTier tier)
        {
            ActiveScraps.Add(this);
            _spinSpeed = Random.Range(110f, 220f);
            float popAngle = Random.Range(0f, Mathf.PI * 2f);
            float popSpd = Random.Range(3.5f, 8.5f);
            _popVelocity = new Vector3(Mathf.Cos(popAngle) * popSpd, Random.Range(4.5f, 7.5f), Mathf.Sin(popAngle) * popSpd);

            if (tier == ScrapTier.Common)
            {
                _value = 1;
                _glowColor = new Color(0.55f, 0.88f, 1f);
                var mat = NeonVisuals.GetNeonMat("scrap_common", new Color(0.4f, 0.52f, 0.62f), _glowColor, 1.9f, 0.8f, 0.7f);
                NeonVisuals.CreatePart(PrimitiveType.Cube, "Chunk", transform, Vector3.zero, new Vector3(0.42f, 0.24f, 0.52f), mat);
            }
            else if (tier == ScrapTier.Refined)
            {
                _value = 4;
                _glowColor = new Color(1f, 0.72f, 0.18f);
                var mat = NeonVisuals.GetNeonMat("scrap_refined", new Color(0.75f, 0.45f, 0.12f), _glowColor, 2.6f, 0.85f, 0.8f);
                NeonVisuals.CreatePart(PrimitiveType.Cube, "Ingot", transform, Vector3.zero, new Vector3(0.55f, 0.34f, 0.78f), mat);
            }
            else
            {
                _value = 15;
                _glowColor = new Color(1f, 0.92f, 0.28f);
                var mat = NeonVisuals.GetNeonMat("scrap_core", new Color(1f, 0.8f, 0.2f), _glowColor, 3.4f, 0.9f, 0.9f);
                NeonVisuals.CreatePart(PrimitiveType.Cube, "CoreA", transform, Vector3.zero, Vector3.one * 0.65f, mat, new Vector3(45f, 45f, 0f));
                NeonVisuals.CreatePart(PrimitiveType.Cube, "CoreB", transform, Vector3.zero, Vector3.one * 0.65f, mat, new Vector3(0f, 45f, 45f));
            }
        }

        private void OnDestroy()
        {
            ActiveScraps.Remove(this);
        }

        private void Update()
        {
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying) return;

            float dt = Time.deltaTime;
            _lifeTimer -= dt;
            if (_lifeTimer <= 0f)
            {
                Destroy(gameObject);
                return;
            }

            transform.Rotate(0f, _spinSpeed * dt, _spinSpeed * 0.4f * dt);

            var rv = GameManager.Instance != null ? GameManager.Instance.PlayerRV : null;
            if (rv != null)
            {
                Vector3 toPlayer = rv.transform.position + Vector3.up * 0.75f - transform.position;
                float dist = toPlayer.magnitude;

                if (dist <= rv.MagnetRadius)
                {
                    _isMagnetized = true;
                }

                if (_isMagnetized)
                {
                    if (dist < 1.65f)
                    {
                        int finalValue = Mathf.Max(1, Mathf.RoundToInt(_value * rv.IronBonusMultiplier));
                        GameManager.Instance.AddIron(finalValue);
                        rv.OnIronAbsorbed(finalValue);
                        SynthAudio.Instance?.PlayIronPickup();
                        NeonVisuals.SpawnBurst(rv.transform.position + Vector3.up * 0.8f, _glowColor, 3, 0.16f, 5f, 0.22f);
                        Destroy(gameObject);
                        return;
                    }

                    float pullSpd = rv.MagnetPullSpeed + Mathf.Max(0f, rv.CurrentSpeed * 0.85f);
                    transform.position += toPlayer.normalized * (pullSpd * dt);
                    UpdatePullBeam(rv.transform.position + Vector3.up * 0.75f);
                    return;
                }
            }

            // Ground pop bounce physics
            if (transform.position.y > 0.45f || _popVelocity.y > 0f)
            {
                _popVelocity.y -= 20f * dt;
                transform.position += _popVelocity * dt;
                if (transform.position.y <= 0.45f)
                {
                    var p = transform.position;
                    p.y = 0.45f;
                    transform.position = p;
                    _popVelocity.y = 0f;
                    _popVelocity.x *= 0.4f;
                    _popVelocity.z *= 0.4f;
                }
            }
            else
            {
                _popVelocity = Vector3.Lerp(_popVelocity, Vector3.zero, 6f * dt);
                transform.position += _popVelocity * dt;
            }
        }

        private void UpdatePullBeam(Vector3 targetPos)
        {
            if (_pullBeam == null)
            {
                _pullBeam = gameObject.AddComponent<LineRenderer>();
                _pullBeam.sharedMaterial = NeonVisuals.GetUnlitMat($"pull_{ColorUtility.ToHtmlStringRGB(_glowColor)}", _glowColor, 2.2f);
                _pullBeam.startWidth = 0.1f;
                _pullBeam.endWidth = 0.04f;
                _pullBeam.positionCount = 2;
                _pullBeam.useWorldSpace = true;
                _pullBeam.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            _pullBeam.SetPosition(0, transform.position);
            _pullBeam.SetPosition(1, targetPos);
        }
    }
}
