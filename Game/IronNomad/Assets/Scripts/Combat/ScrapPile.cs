using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public class ScrapPile : MonoBehaviour
    {
        public static readonly List<ScrapPile> ActivePiles = new List<ScrapPile>();

        public float radius = 1.75f;
        private float _hp = 45f;
        private float _shakeTimer;
        private Vector3 _basePos;

        public static void Spawn(Vector3 position)
        {
            var go = new GameObject("ScrapPile");
            go.transform.position = new Vector3(position.x, 0f, position.z);
            var pile = go.AddComponent<ScrapPile>();
            pile.BuildVisuals();
        }

        private void Awake()
        {
            ActivePiles.Add(this);
        }

        private void OnDestroy()
        {
            ActivePiles.Remove(this);
        }

        private void BuildVisuals()
        {
            _basePos = transform.position;
            var darkMetal = NeonVisuals.GetNeonMat("pile_metal", new Color(0.22f, 0.26f, 0.32f), new Color(0.1f, 0.22f, 0.28f), 0.7f, 0.8f, 0.6f);
            var amberGlow = NeonVisuals.GetNeonMat("pile_amber", new Color(1f, 0.72f, 0.2f), new Color(1f, 0.75f, 0.2f), 2.5f, 0.7f, 0.7f);

            NeonVisuals.CreatePart(PrimitiveType.Cube, "BaseScrap", transform, new Vector3(0f, 0.55f, 0f), new Vector3(2.2f, 1.1f, 1.9f), darkMetal, new Vector3(0f, Random.Range(0f, 360f), 8f));
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Beam1", transform, new Vector3(0.45f, 1.05f, -0.2f), new Vector3(0.5f, 1.5f, 0.5f), amberGlow, new Vector3(22f, 35f, -18f));
            NeonVisuals.CreatePart(PrimitiveType.Cube, "Beam2", transform, new Vector3(-0.55f, 0.85f, 0.35f), new Vector3(0.65f, 0.95f, 0.65f), amberGlow, new Vector3(-15f, 12f, 25f));
        }

        public void Hit(float damage, Vector3 dir)
        {
            _hp -= damage;
            _shakeTimer = 0.14f;
            NeonVisuals.SpawnBurst(transform.position + Vector3.up * 0.9f, new Color(1f, 0.75f, 0.25f), 6, 0.22f, 7f, 0.3f);

            if (_hp <= 0f)
            {
                Shatter();
            }
        }

        private void Shatter()
        {
            NeonVisuals.SpawnBurst(transform.position + Vector3.up * 0.8f, new Color(1f, 0.78f, 0.25f), 16, 0.3f, 10f, 0.45f);
            SynthAudio.Instance?.PlayExplosion(false);

            int commonCount = Random.Range(3, 6);
            for (int i = 0; i < commonCount; i++)
            {
                IronScrap.Spawn(transform.position, ScrapTier.Common);
            }
            int refinedCount = Random.Range(1, 3);
            for (int i = 0; i < refinedCount; i++)
            {
                IronScrap.Spawn(transform.position, ScrapTier.Refined);
            }
            Destroy(gameObject);
        }

        private void Update()
        {
            if (_shakeTimer > 0f)
            {
                _shakeTimer -= Time.deltaTime;
                transform.position = _basePos + new Vector3(Random.Range(-0.18f, 0.18f), 0f, Random.Range(-0.18f, 0.18f));
                if (_shakeTimer <= 0f) transform.position = _basePos;
            }
        }
    }
}
