using UnityEngine;

namespace IronNomad
{
    public class RVVisualBuilder : MonoBehaviour
    {
        public Transform VisualRoot { get; private set; }
        public Transform TurretHead { get; private set; }
        public Transform TurretMuzzleL { get; private set; }
        public Transform TurretMuzzleR { get; private set; }
        public Transform HitchPoint { get; private set; }
        public Transform ArcCoilTop { get; private set; }

        private Transform _wheelFL;
        private Transform _wheelFR;
        private GameObject _sawBumperRoot;
        private Transform _sawBladeL;
        private Transform _sawBladeR;
        private GameObject _turretRoot;
        private GameObject _barrelCenter;
        private GameObject _barrelTwinL;
        private GameObject _barrelTwinR;
        private GameObject _missilePodsRoot;
        private GameObject _arcCoilRoot;
        private GameObject _armorRoot;
        private GameObject _nitroFlameL;
        private GameObject _nitroFlameR;
        private LineRenderer _magnetRing;
        private TrailRenderer _trailL;
        private TrailRenderer _trailR;

        public void Build()
        {
            VisualRoot = new GameObject("RV_Visuals").transform;
            VisualRoot.SetParent(transform, false);

            var bodyMat = NeonVisuals.GetNeonMat("rv_body", new Color(0.11f, 0.14f, 0.2f), new Color(0.05f, 0.12f, 0.18f), 0.6f, 0.65f, 0.7f);
            var cabinMat = NeonVisuals.GetNeonMat("rv_cabin", new Color(0.16f, 0.2f, 0.28f), new Color(0.08f, 0.18f, 0.26f), 0.7f, 0.55f, 0.75f);
            var cyanMat = NeonVisuals.GetNeonMat("rv_cyan", new Color(0.1f, 0.9f, 1f), new Color(0.1f, 0.95f, 1f), 2.8f, 0.3f, 0.8f);
            var orangeMat = NeonVisuals.GetNeonMat("rv_orange", new Color(1f, 0.45f, 0.12f), new Color(1f, 0.45f, 0.1f), 3.0f, 0.3f, 0.7f);
            var magentaMat = NeonVisuals.GetNeonMat("rv_magenta", new Color(1f, 0.18f, 0.52f), new Color(1f, 0.2f, 0.55f), 2.8f, 0.3f, 0.7f);
            var purpleMat = NeonVisuals.GetNeonMat("rv_purple", new Color(0.68f, 0.3f, 1f), new Color(0.72f, 0.35f, 1f), 3.0f, 0.3f, 0.7f);
            var greenMat = NeonVisuals.GetNeonMat("rv_green", new Color(0.2f, 1f, 0.55f), new Color(0.2f, 1f, 0.55f), 2.4f, 0.5f, 0.7f);
            var wheelMat = NeonVisuals.GetNeonMat("rv_wheel", new Color(0.06f, 0.07f, 0.09f), new Color(0.05f, 0.4f, 0.5f), 0.6f, 0.2f, 0.3f);
            var tailLightMat = NeonVisuals.GetNeonMat("rv_tail", new Color(1f, 0.12f, 0.12f), new Color(1f, 0.15f, 0.1f), 3.2f);
            var headLightMat = NeonVisuals.GetNeonMat("rv_head", new Color(0.95f, 0.98f, 1f), new Color(0.85f, 0.97f, 1f), 3.4f);

            // Base Chassis (Armored RV silhouette)
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Chassis", VisualRoot, new Vector3(0f, 0.55f, 0f), new Vector3(2.15f, 0.58f, 4.4f), bodyMat);
            // RV Rear Living/Fortress Cabin
            NeonVisuals.CreatePart(PrimitiveType.Cube, "CamperCabin", VisualRoot, new Vector3(0f, 1.25f, -0.45f), new Vector3(2.05f, 0.98f, 3.05f), cabinMat);
            // RV Front Hood + Sloped Cab
            NeonVisuals.CreatePart(PrimitiveType.Cube, "FrontCab", VisualRoot, new Vector3(0f, 1.05f, 1.35f), new Vector3(1.9f, 0.68f, 1.05f), cabinMat);
            // Glowing Neon Windshield
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Windshield", VisualRoot, new Vector3(0f, 1.18f, 1.56f), new Vector3(1.66f, 0.42f, 0.7f), cyanMat, new Vector3(18f, 0f, 0f));
            // Neon Trim Stripes along RV sides
            NeonVisuals.CreatePart(PrimitiveType.Cube, "TrimL", VisualRoot, new Vector3(-1.06f, 0.92f, -0.35f), new Vector3(0.08f, 0.12f, 3.4f), cyanMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "TrimR", VisualRoot, new Vector3(1.06f, 0.92f, -0.35f), new Vector3(0.08f, 0.12f, 3.4f), cyanMat);
            // Headlights & Taillights
            NeonVisuals.CreatePart(PrimitiveType.Cube, "HeadlightL", VisualRoot, new Vector3(-0.72f, 0.65f, 2.22f), new Vector3(0.38f, 0.18f, 0.1f), headLightMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "HeadlightR", VisualRoot, new Vector3(0.72f, 0.65f, 2.22f), new Vector3(0.38f, 0.18f, 0.1f), headLightMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "TaillightL", VisualRoot, new Vector3(-0.72f, 0.72f, -2.22f), new Vector3(0.42f, 0.18f, 0.1f), tailLightMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "TaillightR", VisualRoot, new Vector3(0.72f, 0.72f, -2.22f), new Vector3(0.42f, 0.18f, 0.1f), tailLightMat);

            // 4 Wheels (Front 2 pivot on steer)
            _wheelFL = CreateWheel("Wheel_FL", new Vector3(-1.12f, 0.36f, 1.35f), wheelMat, cyanMat);
            _wheelFR = CreateWheel("Wheel_FR", new Vector3(1.12f, 0.36f, 1.35f), wheelMat, cyanMat);
            CreateWheel("Wheel_RL", new Vector3(-1.12f, 0.36f, -1.35f), wheelMat, cyanMat);
            CreateWheel("Wheel_RR", new Vector3(1.12f, 0.36f, -1.35f), wheelMat, cyanMat);

            // Rear tire trails
            _trailL = CreateTireTrail("TrailL", new Vector3(-1.05f, 0.08f, -1.45f));
            _trailR = CreateTireTrail("TrailR", new Vector3(1.05f, 0.08f, -1.45f));

            // Hitch Point for Armed Trailer
            var hitch = new GameObject("HitchPoint");
            hitch.transform.SetParent(VisualRoot, false);
            hitch.transform.localPosition = new Vector3(0f, 0.5f, -2.35f);
            HitchPoint = hitch.transform;

            // --- UPGRADE MODULE 1: Saw Bumper ---
            _sawBumperRoot = new GameObject("Upgrade_SawBumper");
            _sawBumperRoot.transform.SetParent(VisualRoot, false);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "RamBar", _sawBumperRoot.transform, new Vector3(0f, 0.55f, 2.48f), new Vector3(2.45f, 0.35f, 0.45f), orangeMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "RamSpikeL", _sawBumperRoot.transform, new Vector3(-0.95f, 0.55f, 2.75f), new Vector3(0.32f, 0.32f, 0.55f), orangeMat, new Vector3(0f, 25f, 0f));
            NeonVisuals.CreatePart(PrimitiveType.Cube, "RamSpikeR", _sawBumperRoot.transform, new Vector3(0.95f, 0.55f, 2.75f), new Vector3(0.32f, 0.32f, 0.55f), orangeMat, new Vector3(0f, -25f, 0f));
            _sawBladeL = CreateSawBlade("SawL", _sawBumperRoot.transform, new Vector3(-0.68f, 0.55f, 2.82f), orangeMat);
            _sawBladeR = CreateSawBlade("SawR", _sawBumperRoot.transform, new Vector3(0.68f, 0.55f, 2.82f), orangeMat);
            _sawBumperRoot.SetActive(false);

            // --- UPGRADE MODULE 2: Roof Turret ---
            _turretRoot = new GameObject("Upgrade_RoofTurret");
            _turretRoot.transform.SetParent(VisualRoot, false);
            _turretRoot.transform.localPosition = new Vector3(0f, 1.82f, -0.15f);
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "TurretBase", _turretRoot.transform, Vector3.zero, new Vector3(0.95f, 0.14f, 0.95f), bodyMat);

            var head = new GameObject("TurretHead");
            head.transform.SetParent(_turretRoot.transform, false);
            head.transform.localPosition = new Vector3(0f, 0.22f, 0f);
            TurretHead = head.transform;
            NeonVisuals.CreatePart(PrimitiveType.Cube, "HeadBox", TurretHead, Vector3.zero, new Vector3(0.75f, 0.42f, 0.85f), cabinMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "HeadGlow", TurretHead, new Vector3(0f, 0.22f, 0f), new Vector3(0.5f, 0.08f, 0.55f), cyanMat);

            _barrelCenter = NeonVisuals.CreatePart(PrimitiveType.Cube, "BarrelCenter", TurretHead, new Vector3(0f, 0.02f, 0.72f), new Vector3(0.18f, 0.18f, 0.95f), cyanMat);
            _barrelTwinL = NeonVisuals.CreatePart(PrimitiveType.Cube, "BarrelTwinL", TurretHead, new Vector3(-0.22f, 0.02f, 0.75f), new Vector3(0.16f, 0.16f, 1.0f), cyanMat);
            _barrelTwinR = NeonVisuals.CreatePart(PrimitiveType.Cube, "BarrelTwinR", TurretHead, new Vector3(0.22f, 0.02f, 0.75f), new Vector3(0.16f, 0.16f, 1.0f), cyanMat);
            _barrelTwinL.SetActive(false);
            _barrelTwinR.SetActive(false);

            var mL = new GameObject("MuzzleL");
            mL.transform.SetParent(TurretHead, false);
            mL.transform.localPosition = new Vector3(-0.22f, 0.02f, 1.3f);
            TurretMuzzleL = mL.transform;

            var mR = new GameObject("MuzzleR");
            mR.transform.SetParent(TurretHead, false);
            mR.transform.localPosition = new Vector3(0.22f, 0.02f, 1.3f);
            TurretMuzzleR = mR.transform;

            // --- UPGRADE MODULE 3: Side Missile Pods ---
            _missilePodsRoot = new GameObject("Upgrade_MissilePods");
            _missilePodsRoot.transform.SetParent(VisualRoot, false);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "PodL", _missilePodsRoot.transform, new Vector3(-1.22f, 1.48f, -0.5f), new Vector3(0.45f, 0.42f, 1.1f), magentaMat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "PodR", _missilePodsRoot.transform, new Vector3(1.22f, 1.48f, -0.5f), new Vector3(0.45f, 0.42f, 1.1f), magentaMat);
            _missilePodsRoot.SetActive(false);

            // --- UPGRADE MODULE 4: Rear Arc Coil ---
            _arcCoilRoot = new GameObject("Upgrade_ArcCoil");
            _arcCoilRoot.transform.SetParent(VisualRoot, false);
            _arcCoilRoot.transform.localPosition = new Vector3(0f, 1.8f, -1.45f);
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "CoilPost", _arcCoilRoot.transform, new Vector3(0f, 0.4f, 0f), new Vector3(0.28f, 0.45f, 0.28f), bodyMat);
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "CoilRing1", _arcCoilRoot.transform, new Vector3(0f, 0.45f, 0f), new Vector3(0.65f, 0.07f, 0.65f), purpleMat);
            var orb = NeonVisuals.CreatePart(PrimitiveType.Sphere, "CoilOrb", _arcCoilRoot.transform, new Vector3(0f, 0.92f, 0f), Vector3.one * 0.48f, purpleMat);
            ArcCoilTop = orb.transform;
            _arcCoilRoot.SetActive(false);

            // --- UPGRADE MODULE 5: Armor Plating ---
            _armorRoot = new GameObject("Upgrade_Armor");
            _armorRoot.transform.SetParent(VisualRoot, false);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "ArmorL", _armorRoot.transform, new Vector3(-1.25f, 0.68f, -0.1f), new Vector3(0.24f, 0.55f, 3.6f), greenMat, new Vector3(0f, 0f, -10f));
            NeonVisuals.CreatePart(PrimitiveType.Cube, "ArmorR", _armorRoot.transform, new Vector3(1.25f, 0.68f, -0.1f), new Vector3(0.24f, 0.55f, 3.6f), greenMat, new Vector3(0f, 0f, 10f));
            NeonVisuals.CreatePart(PrimitiveType.Cube, "RoofBar1", _armorRoot.transform, new Vector3(0f, 1.78f, 0.85f), new Vector3(2.15f, 0.14f, 0.18f), greenMat);
            _armorRoot.SetActive(false);

            // --- Nitro Thruster Flames ---
            var flameMat = NeonVisuals.GetNeonMat("rv_nitro", new Color(0.2f, 0.78f, 1f), new Color(0.15f, 0.85f, 1f), 4.0f);
            _nitroFlameL = NeonVisuals.CreatePart(PrimitiveType.Cube, "NitroL", VisualRoot, new Vector3(-0.55f, 0.45f, -2.8f), new Vector3(0.32f, 0.28f, 1.35f), flameMat);
            _nitroFlameR = NeonVisuals.CreatePart(PrimitiveType.Cube, "NitroR", VisualRoot, new Vector3(0.55f, 0.45f, -2.8f), new Vector3(0.32f, 0.28f, 1.35f), flameMat);
            _nitroFlameL.SetActive(false);
            _nitroFlameR.SetActive(false);

            // --- Subtle Magnet Aura Ring ---
            var ringGo = new GameObject("MagnetRing");
            ringGo.transform.SetParent(VisualRoot, false);
            ringGo.transform.localPosition = new Vector3(0f, 0.08f, 0f);
            _magnetRing = ringGo.AddComponent<LineRenderer>();
            _magnetRing.sharedMaterial = NeonVisuals.GetUnlitMat("magnet_ring", new Color(1f, 0.85f, 0.25f, 0.35f), 1.4f);
            _magnetRing.loop = true;
            _magnetRing.useWorldSpace = false;
            _magnetRing.startWidth = 0.07f;
            _magnetRing.endWidth = 0.07f;
            _magnetRing.positionCount = 36;
            _magnetRing.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            UpdateMagnetRing(6.5f);
        }

        private Transform CreateWheel(string name, Vector3 localPos, Material tireMat, Material rimMat)
        {
            var pivot = new GameObject(name).transform;
            pivot.SetParent(VisualRoot, false);
            pivot.localPosition = localPos;
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "Tire", pivot, Vector3.zero, new Vector3(0.74f, 0.22f, 0.74f), tireMat, new Vector3(0f, 0f, 90f));
            NeonVisuals.CreatePart(PrimitiveType.Cylinder, "Rim", pivot, Vector3.zero, new Vector3(0.42f, 0.25f, 0.42f), rimMat, new Vector3(0f, 0f, 90f));
            return pivot;
        }

        private Transform CreateSawBlade(string name, Transform parent, Vector3 localPos, Material mat)
        {
            var pivot = new GameObject(name).transform;
            pivot.SetParent(parent, false);
            pivot.localPosition = localPos;
            NeonVisuals.CreatePart(PrimitiveType.Cube, "BladeA", pivot, Vector3.zero, new Vector3(0.85f, 0.09f, 0.85f), mat);
            NeonVisuals.CreatePart(PrimitiveType.Cube, "BladeB", pivot, Vector3.zero, new Vector3(0.85f, 0.09f, 0.85f), mat, new Vector3(0f, 45f, 0f));
            return pivot;
        }

        private TrailRenderer CreateTireTrail(string name, Vector3 localPos)
        {
            var go = new GameObject(name);
            go.transform.SetParent(VisualRoot, false);
            go.transform.localPosition = localPos;
            var tr = go.AddComponent<TrailRenderer>();
            tr.time = 0.55f;
            tr.startWidth = 0.26f;
            tr.endWidth = 0.04f;
            tr.sharedMaterial = NeonVisuals.GetUnlitMat("tire_trail", new Color(0.1f, 0.85f, 1f, 0.6f), 1.6f);
            tr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            tr.emitting = false;
            return tr;
        }

        public void RefreshUpgrades(UpgradeSystem upgrades, float magnetRadius)
        {
            int sawLvl = upgrades.GetLevel(UpgradeId.SawBumper);
            _sawBumperRoot.SetActive(sawLvl > 0);
            if (sawLvl > 0)
            {
                float s = 1f + (sawLvl - 1) * 0.1f;
                _sawBumperRoot.transform.localScale = new Vector3(s, 1f, s);
            }

            int turretLvl = upgrades.GetLevel(UpgradeId.RoofTurret);
            _turretRoot.SetActive(turretLvl > 0);
            bool twin = turretLvl >= 2;
            _barrelCenter.SetActive(!twin);
            _barrelTwinL.SetActive(twin);
            _barrelTwinR.SetActive(twin);

            _missilePodsRoot.SetActive(upgrades.GetLevel(UpgradeId.MissilePod) > 0);
            _arcCoilRoot.SetActive(upgrades.GetLevel(UpgradeId.ArcCoil) > 0);
            _armorRoot.SetActive(upgrades.GetLevel(UpgradeId.ArmorPlating) > 0);

            UpdateMagnetRing(magnetRadius);
        }

        public void UpdateMagnetRing(float radius)
        {
            if (_magnetRing == null) return;
            int n = _magnetRing.positionCount;
            for (int i = 0; i < n; i++)
            {
                float a = i * Mathf.PI * 2f / n;
                _magnetRing.SetPosition(i, new Vector3(Mathf.Cos(a) * radius, 0f, Mathf.Sin(a) * radius));
            }
        }

        public void UpdateAnimations(float steerInput, bool isDrifting, bool isNitro, float speed)
        {
            float wheelAngle = steerInput * 28f;
            if (_wheelFL != null) _wheelFL.localEulerAngles = new Vector3(0f, wheelAngle, 0f);
            if (_wheelFR != null) _wheelFR.localEulerAngles = new Vector3(0f, wheelAngle, 0f);

            if (_sawBumperRoot != null && _sawBumperRoot.activeSelf)
            {
                float spin = (480f + speed * 25f) * Time.deltaTime;
                _sawBladeL.Rotate(0f, spin, 0f);
                _sawBladeR.Rotate(0f, -spin, 0f);
            }

            if (_nitroFlameL != null)
            {
                _nitroFlameL.SetActive(isNitro);
                _nitroFlameR.SetActive(isNitro);
                if (isNitro)
                {
                    float flicker = Random.Range(0.85f, 1.45f);
                    _nitroFlameL.transform.localScale = new Vector3(0.32f, 0.28f, 1.35f * flicker);
                    _nitroFlameR.transform.localScale = new Vector3(0.32f, 0.28f, 1.35f * flicker);
                }
            }

            bool emitTrail = (isDrifting || isNitro) && speed > 6f;
            if (_trailL != null) _trailL.emitting = emitTrail;
            if (_trailR != null) _trailR.emitting = emitTrail;
        }
    }
}
