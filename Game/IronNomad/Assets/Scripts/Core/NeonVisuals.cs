using System.Collections.Generic;
using UnityEngine;

namespace IronNomad
{
    public static class NeonVisuals
    {
        private static readonly Dictionary<string, Material> MaterialCache = new Dictionary<string, Material>();
        private static Shader _litShader;
        private static Shader _unlitShader;
        private static Mesh _cubeMesh;
        private static Font _uiFont;

        public static Font GetUIFont()
        {
            if (_uiFont != null) return _uiFont;

            try
            {
                _uiFont = Font.CreateDynamicFontFromOSFont(
                    new[] { "Microsoft JhengHei", "Microsoft JhengHei UI", "PingFang TC", "Noto Sans TC", "Segoe UI", "Arial" },
                    24);
            }
            catch
            {
                _uiFont = null;
            }

            if (_uiFont == null)
            {
                _uiFont = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            }
            return _uiFont;
        }

        public static Material GetNeonMat(string key, Color baseColor, Color emissionColor, float emissionIntensity = 2.2f, float metallic = 0.45f, float smoothness = 0.65f)
        {
            if (MaterialCache.TryGetValue(key, out var cached) && cached != null)
                return cached;

            if (_litShader == null)
            {
                _litShader = Shader.Find("Universal Render Pipeline/Lit");
                if (_litShader == null) _litShader = Shader.Find("Standard");
                if (_litShader == null) _litShader = Shader.Find("Sprites/Default");
            }

            var mat = new Material(_litShader);
            mat.name = $"NeonMat_{key}";
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", baseColor);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", baseColor);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);

            if (emissionIntensity > 0.01f && mat.HasProperty("_EmissionColor"))
            {
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", emissionColor * emissionIntensity);
            }

            MaterialCache[key] = mat;
            return mat;
        }

        public static Material GetUnlitMat(string key, Color color, float intensity = 1.8f)
        {
            if (MaterialCache.TryGetValue(key, out var cached) && cached != null)
                return cached;

            if (_unlitShader == null)
            {
                _unlitShader = Shader.Find("Universal Render Pipeline/Unlit");
                if (_unlitShader == null) _unlitShader = Shader.Find("Sprites/Default");
                if (_unlitShader == null) _unlitShader = Shader.Find("Unlit/Color");
            }

            var mat = new Material(_unlitShader);
            mat.name = $"UnlitMat_{key}";
            Color hdr = color * intensity;
            hdr.a = color.a;
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", hdr);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", hdr);

            MaterialCache[key] = mat;
            return mat;
        }

        public static GameObject CreatePart(
            PrimitiveType type,
            string name,
            Transform parent,
            Vector3 localPos,
            Vector3 localScale,
            Material mat,
            Vector3 localEuler = default,
            bool removeCollider = true)
        {
            var go = GameObject.CreatePrimitive(type);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localEulerAngles = localEuler;
            go.transform.localScale = localScale;

            var renderer = go.GetComponent<Renderer>();
            if (renderer != null && mat != null)
            {
                renderer.sharedMaterial = mat;
            }

            if (removeCollider)
            {
                var col = go.GetComponent<Collider>();
                if (col != null) Object.Destroy(col);
            }

            return go;
        }

        public static void SpawnBurst(Vector3 position, Color color, int count = 12, float size = 0.28f, float speed = 9f, float lifetime = 0.45f)
        {
            var mat = GetNeonMat($"burst_{ColorUtility.ToHtmlStringRGB(color)}", color, color, 2.8f, 0.2f, 0.4f);
            if (_cubeMesh == null)
            {
                var tmp = GameObject.CreatePrimitive(PrimitiveType.Cube);
                _cubeMesh = tmp.GetComponent<MeshFilter>().sharedMesh;
                Object.Destroy(tmp);
            }

            for (int i = 0; i < count; i++)
            {
                var go = new GameObject("Spark");
                go.transform.position = position + new Vector3(Random.Range(-0.3f, 0.3f), Random.Range(0.2f, 0.7f), Random.Range(-0.3f, 0.3f));
                var mf = go.AddComponent<MeshFilter>();
                mf.sharedMesh = _cubeMesh;
                var mr = go.AddComponent<MeshRenderer>();
                mr.sharedMaterial = mat;
                mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;

                var spark = go.AddComponent<NeonSpark>();
                Vector3 dir = new Vector3(Random.Range(-1f, 1f), Random.Range(0.35f, 1.15f), Random.Range(-1f, 1f)).normalized;
                spark.Init(dir * Random.Range(speed * 0.45f, speed * 1.15f), Random.Range(size * 0.6f, size * 1.3f), Random.Range(lifetime * 0.7f, lifetime * 1.25f));
            }
        }

        public static void SpawnBeam(Vector3 start, Vector3 end, Color color, float width = 0.16f, float duration = 0.12f, bool jagged = false)
        {
            var go = new GameObject("NeonBeam");
            var lr = go.AddComponent<LineRenderer>();
            lr.sharedMaterial = GetUnlitMat($"beam_{ColorUtility.ToHtmlStringRGB(color)}", color, 2.5f);
            lr.startColor = color;
            lr.endColor = color * 0.85f;
            lr.startWidth = width;
            lr.endWidth = width * 0.55f;
            lr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            lr.receiveShadows = false;
            lr.useWorldSpace = true;

            if (jagged)
            {
                int segs = 6;
                lr.positionCount = segs;
                for (int i = 0; i < segs; i++)
                {
                    float t = i / (float)(segs - 1);
                    Vector3 p = Vector3.Lerp(start, end, t);
                    if (i > 0 && i < segs - 1)
                    {
                        p += new Vector3(Random.Range(-0.55f, 0.55f), Random.Range(-0.25f, 0.35f), Random.Range(-0.55f, 0.55f));
                    }
                    lr.SetPosition(i, p);
                }
            }
            else
            {
                lr.positionCount = 2;
                lr.SetPosition(0, start);
                lr.SetPosition(1, end);
            }

            var fade = go.AddComponent<NeonBeamFade>();
            fade.Init(lr, duration, width);
        }

        public static void SpawnShockwave(Vector3 center, float maxRadius, Color color, float duration = 0.3f)
        {
            var go = new GameObject("Shockwave");
            go.transform.position = new Vector3(center.x, 0.15f, center.z);
            var lr = go.AddComponent<LineRenderer>();
            lr.sharedMaterial = GetUnlitMat($"wave_{ColorUtility.ToHtmlStringRGB(color)}", color, 2.4f);
            lr.loop = true;
            lr.useWorldSpace = false;
            lr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            int points = 28;
            lr.positionCount = points;
            var ring = go.AddComponent<NeonShockwave>();
            ring.Init(lr, maxRadius, duration);
        }

        public static void ClearCache()
        {
            MaterialCache.Clear();
        }
    }

    public class NeonSpark : MonoBehaviour
    {
        private Vector3 _vel;
        private Vector3 _spin;
        private float _life;
        private float _maxLife;
        private float _baseScale;

        public void Init(Vector3 velocity, float scale, float lifetime)
        {
            _vel = velocity;
            _baseScale = scale;
            _life = lifetime;
            _maxLife = lifetime;
            _spin = new Vector3(Random.Range(-360f, 360f), Random.Range(-360f, 360f), Random.Range(-360f, 360f));
            transform.localScale = Vector3.one * scale;
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            _life -= dt;
            if (_life <= 0f)
            {
                Destroy(gameObject);
                return;
            }

            _vel.y -= 18f * dt;
            transform.position += _vel * dt;
            if (transform.position.y < 0.08f)
            {
                var p = transform.position;
                p.y = 0.08f;
                transform.position = p;
                _vel.y = Mathf.Abs(_vel.y) * 0.35f;
                _vel.x *= 0.8f;
                _vel.z *= 0.8f;
            }
            transform.Rotate(_spin * dt);
            float t = _life / _maxLife;
            transform.localScale = Vector3.one * (_baseScale * t);
        }
    }

    public class NeonBeamFade : MonoBehaviour
    {
        private LineRenderer _lr;
        private float _life;
        private float _maxLife;
        private float _startWidth;

        public void Init(LineRenderer lr, float duration, float width)
        {
            _lr = lr;
            _life = duration;
            _maxLife = duration;
            _startWidth = width;
        }

        private void Update()
        {
            _life -= Time.deltaTime;
            if (_life <= 0f)
            {
                Destroy(gameObject);
                return;
            }
            float t = _life / _maxLife;
            _lr.startWidth = _startWidth * t;
            _lr.endWidth = _startWidth * 0.5f * t;
        }
    }

    public class NeonShockwave : MonoBehaviour
    {
        private LineRenderer _lr;
        private float _maxRadius;
        private float _life;
        private float _maxLife;

        public void Init(LineRenderer lr, float maxRadius, float duration)
        {
            _lr = lr;
            _maxRadius = maxRadius;
            _life = duration;
            _maxLife = duration;
            UpdateRing(0.1f);
        }

        private void Update()
        {
            _life -= Time.deltaTime;
            if (_life <= 0f)
            {
                Destroy(gameObject);
                return;
            }
            float progress = 1f - (_life / _maxLife);
            float radius = Mathf.Lerp(0.35f, _maxRadius, 1f - Mathf.Pow(1f - progress, 2.5f));
            _lr.startWidth = Mathf.Lerp(0.35f, 0.03f, progress);
            _lr.endWidth = _lr.startWidth;
            UpdateRing(radius);
        }

        private void UpdateRing(float radius)
        {
            int count = _lr.positionCount;
            for (int i = 0; i < count; i++)
            {
                float angle = i * Mathf.PI * 2f / count;
                _lr.SetPosition(i, new Vector3(Mathf.Cos(angle) * radius, 0f, Mathf.Sin(angle) * radius));
            }
        }
    }
}
