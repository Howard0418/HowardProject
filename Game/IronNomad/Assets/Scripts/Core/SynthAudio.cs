using UnityEngine;

namespace IronNomad
{
    public class SynthAudio : MonoBehaviour
    {
        public static SynthAudio Instance { get; private set; }

        private AudioSource _sfxSource;
        private AudioClip _ironClip;
        private AudioClip _shootClip;
        private AudioClip _missileClip;
        private AudioClip _zapClip;
        private AudioClip _ramClip;
        private AudioClip _explosionClip;
        private AudioClip _nitroClip;
        private AudioClip _levelUpClip;
        private AudioClip _damageClip;
        private AudioClip _bossClip;

        private float _lastIronTime;
        private int _ironCombo;
        private float _lastShootTime;

        private const int SampleRate = 22050;

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }
            Instance = this;

            _sfxSource = gameObject.AddComponent<AudioSource>();
            _sfxSource.playOnAwake = false;
            _sfxSource.spatialBlend = 0f;
            _sfxSource.volume = 0.55f;

            GenerateClips();
        }

        private void GenerateClips()
        {
            _ironClip = BuildToneClip("IronPickup", 0.13f, (t, dur) =>
            {
                float env = Mathf.Exp(-t * 22f);
                float f1 = Mathf.Lerp(780f, 1320f, t / dur);
                float s = Mathf.Sin(2f * Mathf.PI * f1 * t) * 0.65f + Mathf.Sin(2f * Mathf.PI * f1 * 2f * t) * 0.25f;
                return s * env * 0.55f;
            });

            _shootClip = BuildToneClip("Shoot", 0.08f, (t, dur) =>
            {
                float env = Mathf.Exp(-t * 36f);
                float freq = Mathf.Lerp(640f, 180f, t / dur);
                float sq = Mathf.Sign(Mathf.Sin(2f * Mathf.PI * freq * t));
                return (sq * 0.35f + Random.Range(-0.18f, 0.18f)) * env * 0.45f;
            });

            _missileClip = BuildToneClip("Missile", 0.22f, (t, dur) =>
            {
                float env = Mathf.Sin(Mathf.PI * (t / dur)) * Mathf.Exp(-t * 4f);
                float freq = Mathf.Lerp(160f, 520f, t / dur);
                float tone = Mathf.Sin(2f * Mathf.PI * freq * t) * 0.3f;
                float noise = Random.Range(-0.45f, 0.45f);
                return (tone + noise) * env * 0.5f;
            });

            _zapClip = BuildToneClip("Zap", 0.14f, (t, dur) =>
            {
                float env = Mathf.Exp(-t * 18f);
                float freq = 950f + Mathf.Sin(t * 190f) * 380f;
                float saw = 2f * (t * freq - Mathf.Floor(0.5f + t * freq));
                return (saw * 0.4f + Random.Range(-0.25f, 0.25f)) * env * 0.45f;
            });

            _ramClip = BuildToneClip("Ram", 0.18f, (t, dur) =>
            {
                float env = Mathf.Exp(-t * 15f);
                float freq = Mathf.Lerp(210f, 55f, t / dur);
                float punch = Mathf.Sin(2f * Mathf.PI * freq * t);
                float crunch = Random.Range(-0.4f, 0.4f) * Mathf.Exp(-t * 25f);
                return (punch * 0.7f + crunch) * env * 0.7f;
            });

            _explosionClip = BuildToneClip("Explosion", 0.35f, (t, dur) =>
            {
                float env = Mathf.Exp(-t * 7.5f);
                float low = Mathf.Sin(2f * Mathf.PI * Mathf.Lerp(110f, 32f, t / dur) * t);
                float noise = Random.Range(-0.6f, 0.6f);
                return (low * 0.6f + noise * 0.55f) * env * 0.7f;
            });

            _nitroClip = BuildToneClip("Nitro", 0.32f, (t, dur) =>
            {
                float env = Mathf.Sin(Mathf.PI * (t / dur));
                float freq = Mathf.Lerp(140f, 440f, t / dur);
                float hum = Mathf.Sin(2f * Mathf.PI * freq * t) * 0.45f;
                float jet = Random.Range(-0.35f, 0.35f);
                return (hum + jet) * env * 0.5f;
            });

            _levelUpClip = BuildToneClip("LevelUp", 0.48f, (t, dur) =>
            {
                float[] notes = { 523.25f, 659.25f, 783.99f, 1046.5f };
                int idx = Mathf.Clamp((int)(t / (dur / notes.Length)), 0, notes.Length - 1);
                float localT = t - idx * (dur / notes.Length);
                float env = Mathf.Exp(-localT * 9f);
                float f = notes[idx];
                float wave = Mathf.Sin(2f * Mathf.PI * f * t) * 0.65f + Mathf.Sin(2f * Mathf.PI * f * 1.5f * t) * 0.2f;
                return wave * env * 0.55f;
            });

            _damageClip = BuildToneClip("Damage", 0.16f, (t, dur) =>
            {
                float env = Mathf.Exp(-t * 16f);
                float f = Mathf.Lerp(180f, 70f, t / dur);
                float sq = Mathf.Sign(Mathf.Sin(2f * Mathf.PI * f * t));
                return (sq * 0.45f + Random.Range(-0.25f, 0.25f)) * env * 0.65f;
            });

            _bossClip = BuildToneClip("BossWarn", 0.7f, (t, dur) =>
            {
                float env = Mathf.Sin(Mathf.PI * (t / dur));
                float pulse = 0.5f + 0.5f * Mathf.Sin(2f * Mathf.PI * 6f * t);
                float f = Mathf.Lerp(190f, 110f, t / dur);
                return Mathf.Sin(2f * Mathf.PI * f * t) * env * (0.4f + 0.6f * pulse) * 0.65f;
            });
        }

        private AudioClip BuildToneClip(string clipName, float duration, System.Func<float, float, float> generator)
        {
            int samples = Mathf.Max(64, Mathf.RoundToInt(SampleRate * duration));
            float[] data = new float[samples];
            for (int i = 0; i < samples; i++)
            {
                float t = i / (float)SampleRate;
                data[i] = Mathf.Clamp(generator(t, duration), -1f, 1f);
            }
            var clip = AudioClip.Create(clipName, samples, 1, SampleRate, false);
            clip.SetData(data, 0);
            return clip;
        }

        public void PlayIronPickup()
        {
            if (Time.unscaledTime - _lastIronTime < 0.35f)
                _ironCombo = Mathf.Min(_ironCombo + 1, 10);
            else
                _ironCombo = 0;

            _lastIronTime = Time.unscaledTime;
            _sfxSource.pitch = 0.92f + _ironCombo * 0.055f;
            _sfxSource.PlayOneShot(_ironClip, 0.55f);
        }

        public void PlayShoot()
        {
            if (Time.unscaledTime - _lastShootTime < 0.045f) return;
            _lastShootTime = Time.unscaledTime;
            _sfxSource.pitch = Random.Range(0.92f, 1.12f);
            _sfxSource.PlayOneShot(_shootClip, 0.38f);
        }

        public void PlayMissile()
        {
            _sfxSource.pitch = Random.Range(0.95f, 1.08f);
            _sfxSource.PlayOneShot(_missileClip, 0.55f);
        }

        public void PlayZap()
        {
            _sfxSource.pitch = Random.Range(0.9f, 1.2f);
            _sfxSource.PlayOneShot(_zapClip, 0.45f);
        }

        public void PlayRam(bool heavy)
        {
            _sfxSource.pitch = heavy ? Random.Range(0.75f, 0.9f) : Random.Range(0.95f, 1.15f);
            _sfxSource.PlayOneShot(_ramClip, heavy ? 0.85f : 0.55f);
        }

        public void PlayExplosion(bool big = false)
        {
            _sfxSource.pitch = big ? Random.Range(0.65f, 0.8f) : Random.Range(0.9f, 1.15f);
            _sfxSource.PlayOneShot(_explosionClip, big ? 0.9f : 0.55f);
        }

        public void PlayNitro()
        {
            _sfxSource.pitch = 1f;
            _sfxSource.PlayOneShot(_nitroClip, 0.65f);
        }

        public void PlayLevelUp()
        {
            _sfxSource.pitch = 1f;
            _sfxSource.PlayOneShot(_levelUpClip, 0.8f);
        }

        public void PlayDamage()
        {
            _sfxSource.pitch = Random.Range(0.85f, 1.0f);
            _sfxSource.PlayOneShot(_damageClip, 0.7f);
        }

        public void PlayBossWarning()
        {
            _sfxSource.pitch = 1f;
            _sfxSource.PlayOneShot(_bossClip, 0.85f);
        }
    }
}
