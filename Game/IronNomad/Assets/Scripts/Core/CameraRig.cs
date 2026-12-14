using UnityEngine;

namespace IronNomad
{
    public class CameraRig : MonoBehaviour
    {
        public static CameraRig Instance { get; private set; }

        [Header("Follow Settings")]
        public Transform target;
        public Vector3 baseOffset = new Vector3(0f, 25f, -14.5f);
        public float followSmooth = 7.5f;
        public float leadMultiplier = 0.28f;

        private Vector3 _velocity;
        private float _shakeTimer;
        private float _shakeIntensity;
        private float _hitstopTimer;
        private float _nitroZoom;

        private void Awake()
        {
            Instance = this;
        }

        public void Shake(float intensity, float duration = 0.16f)
        {
            _shakeIntensity = Mathf.Max(_shakeIntensity, intensity);
            _shakeTimer = Mathf.Max(_shakeTimer, duration);
        }

        public void Hitstop(float duration = 0.045f)
        {
            if (GameManager.Instance != null && GameManager.Instance.IsPaused) return;
            _hitstopTimer = Mathf.Max(_hitstopTimer, duration);
            Time.timeScale = 0.12f;
        }

        private void Update()
        {
            if (_hitstopTimer > 0f)
            {
                _hitstopTimer -= Time.unscaledDeltaTime;
                if (_hitstopTimer <= 0f)
                {
                    if (GameManager.Instance == null || !GameManager.Instance.IsPaused)
                        Time.timeScale = 1f;
                }
            }
        }

        private void LateUpdate()
        {
            if (target == null) return;

            var rv = target.GetComponent<RVController>();
            Vector3 lead = Vector3.zero;
            float desiredZoom = 0f;
            if (rv != null)
            {
                lead = rv.CurrentVelocity * leadMultiplier;
                lead.y = 0f;
                desiredZoom = rv.IsNitroActive ? 3.5f : 0f;
            }

            _nitroZoom = Mathf.Lerp(_nitroZoom, desiredZoom, Time.unscaledDeltaTime * 5f);
            Vector3 zoomOffset = baseOffset.normalized * _nitroZoom;
            Vector3 desiredPos = target.position + baseOffset + zoomOffset + lead;

            transform.position = Vector3.Lerp(transform.position, desiredPos, 1f - Mathf.Exp(-followSmooth * Time.unscaledDeltaTime));

            if (_shakeTimer > 0f)
            {
                _shakeTimer -= Time.unscaledDeltaTime;
                Vector3 shakeOffset = new Vector3(
                    Random.Range(-_shakeIntensity, _shakeIntensity),
                    Random.Range(-_shakeIntensity * 0.4f, _shakeIntensity * 0.4f),
                    Random.Range(-_shakeIntensity, _shakeIntensity));
                transform.position += shakeOffset;
                if (_shakeTimer <= 0f) _shakeIntensity = 0f;
            }

            transform.LookAt(target.position + lead * 0.35f + Vector3.up * 0.8f);
        }
    }
}
