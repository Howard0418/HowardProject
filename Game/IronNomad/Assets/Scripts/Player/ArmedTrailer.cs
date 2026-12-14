using UnityEngine;

namespace IronNomad
{
    public class ArmedTrailer : MonoBehaviour
    {
        private RVController _rv;
        private Transform _turretHead;
        private LineRenderer _hitchBar;
        private int _level = 1;
        private float _fireTimer;
        private const float TowDistance = 4.2f;

        public void Init(RVController rv)
        {
            _rv = rv;
            BuildVisuals();
        }

        public void SetLevel(int level)
        {
            _level = Mathf.Max(1, level);
        }

        private void BuildVisuals()
        {
            var bodyMat = NeonVisuals.GetNeonMat("tr_body", new Color(0.14f, 0.17f, 0.24f), new Color(0.08f, 0.14f, 0.2f), 0.7f);
            var yellowMat = NeonVisuals.GetNeonMat("tr_yellow", new Color(1f, 0.92f, 0.22f), new Color(1f, 0.9f, 0.2f), 2.8f);
            var wheelMat = NeonVisuals.GetNeonMat("rv_wheel", new Color(0.06f, 0.07f, 0.09f), new Color(0.05f, 0.4f, 0.5f), 0.6f);

            NeonVisuals.CreatePart(PrimitiveType.Cube, "TrailerBed", transform, new Vector3(0f, 0.55f, 0f), new Vector3(1.85f, 0.55f, 2.5f), bodyMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "TrailerTrimL", transform, new Vector3(-0.94f, 0.68f, 0f), new Vector3(0.08f, 0.12f, 2.3f), yellowMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "TrailerTrimR", transform, new Vector3(0.94f, 0.68f, 0f), new Vector3(0.08f, 0.12f, 2.3f), yellowMat);

            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "WheelL", transform, new Vector3(-0.98f, 0.34f, -0.35f), new Vector3(0.68f, 0.2f, 0.68f), wheelMat, new Vector3(0f, 0f, 90f));
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "WheelR", transform, new Vector3(0.98f, 0.34f, -0.35f), new Vector3(0.68f, 0.2f, 0.68f), wheelMat, new Vector3(0f, 0f, 90f));

            var head = new GameObject("TrailerTurret");
            head.transform.SetParent(transform, false);
            head.transform.localPosition = new Vector3(0f, 1.05f, 0f);
            _turretHead = head.transform;
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Head", _turretHead, Vector3.zero, new Vector3(0.75f, 0.42f, 0.85f), bodyMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "BarrelL", _turretHead, new Vector3(-0.22f, 0.02f, 0.72f), new Vector3(0.15f, 0.15f, 0.95f), yellowMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "BarrelR", _turretHead, new Vector3(0.22f, 0.02f, 0.72f), new Vector3(0.15f, 0.15f, 0.95f), yellowMat);

            var hitchGo = new GameObject("HitchBar");
            hitchGo.transform.SetParent(transform, false);
            _hitchBar = hitchGo.AddComponent<LineRenderer>();
            _hitchBar.sharedMaterial = NeonVisuals.GetUnlitMat("hitch_bar", new Color(1f, 0.9f, 0.25f), 2.2f);
            _hitchBar.startWidth = 0.16f;
            _hitchBar.endWidth = 0.16f;
            _hitchBar.positionCount = 2;
            _hitchBar.useWorldSpace = true;
            _hitchBar.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private void Update()
        {
            if (_rv == null) return;
            if (GameManager.Instance != null && !GameManager.Instance.IsPlaying) return;

            // Articulated tow physics: trailer follows RV hitch point at fixed length
            Vector3 hitchPos = _rv.Visuals.HitchPoint != null
                ? _rv.Visuals.HitchPoint.position
                : _rv.transform.position - _rv.transform.forward * 2.3f;
            hitchPos.y = 0f;

            Vector3 toTrailer = transform.position - hitchPos;
            toTrailer.y = 0f;
            if (toTrailer.sqrMagnitude < 0.01f) toTrailer = -_rv.transform.forward;

            Vector3 desiredPos = hitchPos + toTrailer.normalized * TowDistance;
            transform.position = Vector3.Lerp(transform.position, desiredPos, 1f - Mathf.Exp(-14f * Time.deltaTime));

            Vector3 lookDir = hitchPos - transform.position;
            lookDir.y = 0f;
            if (lookDir.sqrMagnitude > 0.01f)
            {
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(lookDir), 1f - Mathf.Exp(-12f * Time.deltaTime));
            }

            if (_hitchBar != null)
            {
                _hitchBar.SetPosition(0, hitchPos + Vector3.up * 0.5f);
                _hitchBar.SetPosition(1, transform.position + transform.forward * 1.2f + Vector3.up * 0.5f);
            }

            // Independent turret firing
            var target = RVWeapons.FindNearestEnemy(transform.position, 24f);
            if (target != null && _turretHead != null)
            {
                Vector3 dir = target.transform.position - _turretHead.position;
                dir.y = 0f;
                if (dir.sqrMagnitude > 0.01f)
                {
                    _turretHead.rotation = Quaternion.RotateTowards(_turretHead.rotation, Quaternion.LookRotation(dir), 480f * Time.deltaTime);
                }

                _fireTimer -= Time.deltaTime;
                if (_fireTimer <= 0f)
                {
                    _fireTimer = Mathf.Max(0.16f, 0.52f - _level * 0.07f);
                    float dmg = 13f + _level * 6f;
                    Vector3 f = _turretHead.forward;
                    Vector3 r = _turretHead.right;
                    RVWeapons.FireBullet(_turretHead.position + f * 1.15f - r * 0.22f, f, dmg, 40f, new Color(1f, 0.92f, 0.25f));
                    RVWeapons.FireBullet(_turretHead.position + f * 1.15f + r * 0.22f, f, dmg, 40f, new Color(1f, 0.92f, 0.25f));
                    SynthAudio.Instance?.PlayShoot();
                }
            }
        }
    }
}
