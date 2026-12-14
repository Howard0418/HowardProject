export function isSpeechSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window
}

let cachedVoices: SpeechSynthesisVoice[] = []
let currentAudio: HTMLAudioElement | null = null

function refreshVoices(): SpeechSynthesisVoice[] {
  if (!isSpeechSupported()) return []
  const list = window.speechSynthesis.getVoices()
  if (list.length > 0) {
    cachedVoices = list
  }
  return cachedVoices
}

if (isSpeechSupported()) {
  refreshVoices()
  window.speechSynthesis.addEventListener?.('voiceschanged', () => {
    refreshVoices()
  })
}

export function isJapaneseVoice(v: SpeechSynthesisVoice): boolean {
  const lang = v.lang.toLowerCase().replace('_', '-')
  const name = v.name.toLowerCase()
  return (
    lang === 'ja-jp' ||
    lang.startsWith('ja-') ||
    lang === 'ja' ||
    name.includes('japanese') ||
    name.includes('日本語') ||
    name.includes('nanami') ||
    name.includes('keita') ||
    name.includes('haruka') ||
    name.includes('ayumi') ||
    name.includes('ichiro')
  )
}

export function getJapaneseVoices(): SpeechSynthesisVoice[] {
  return refreshVoices().filter(isJapaneseVoice)
}

export function findJapaneseVoice(preferredName?: string): SpeechSynthesisVoice | null {
  const jaVoices = getJapaneseVoices()
  if (jaVoices.length === 0) return null

  if (preferredName) {
    const exact = jaVoices.find((v) => v.name === preferredName)
    if (exact) return exact
  }

  const preferred = jaVoices.find((v) => {
    const n = v.name.toLowerCase()
    return n.includes('natural') || n.includes('google') || n.includes('nanami')
  })

  return preferred ?? jaVoices[0]
}

export function stripRubyAndMarkup(text: string): string {
  return text
    .replace(/\{([^|{}]+)\|[^|{}]+\}/g, '$1')
    .replace(/\[\[|\]\]/g, '')
}

export function containsJapanese(text: string): boolean {
  return /[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9faf]/.test(text)
}

export interface VoicevoxSpeakerOption {
  id: number
  label: string
}

export async function fetchVoicevoxSpeakers(
  baseUrl = 'http://127.0.0.1:50021',
): Promise<VoicevoxSpeakerOption[]> {
  const cleanBase = baseUrl.replace(/\/+$/, '')
  const res = await fetch(`${cleanBase}/speakers`)
  if (!res.ok) {
    throw new Error(`VOICEVOX HTTP ${res.status}`)
  }
  const data = (await res.json()) as Array<{
    name: string
    styles: Array<{ id: number; name: string }>
  }>
  const list: VoicevoxSpeakerOption[] = []
  for (const sp of data) {
    for (const style of sp.styles ?? []) {
      list.push({
        id: style.id,
        label: `${sp.name}（${style.name}）`,
      })
    }
  }
  return list
}

export interface SpeakOptions {
  voiceName?: string
  useVoicevox?: boolean
  voicevoxUrl?: string
  voicevoxSpeakerId?: number
  onError?: (reason: 'unsupported' | 'no-ja-voice') => void
}

export interface SpeakResult {
  ok: boolean
  reason?: 'unsupported' | 'no-ja-voice'
  engine?: 'browser' | 'voicevox'
}

export function stopJapaneseSpeech(): void {
  if (currentAudio) {
    currentAudio.pause()
    currentAudio = null
  }
  if (isSpeechSupported()) {
    window.speechSynthesis.cancel()
  }
}

async function speakWithVoicevox(
  text: string,
  rate: number,
  baseUrl: string,
  speakerId: number,
): Promise<boolean> {
  try {
    const cleanBase = baseUrl.replace(/\/+$/, '')
    const queryRes = await fetch(
      `${cleanBase}/audio_query?text=${encodeURIComponent(text)}&speaker=${speakerId}`,
      { method: 'POST' },
    )
    if (!queryRes.ok) return false
    const queryJson = (await queryRes.json()) as Record<string, unknown>
    queryJson.speedScale = rate

    const synthRes = await fetch(`${cleanBase}/synthesis?speaker=${speakerId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(queryJson),
    })
    if (!synthRes.ok) return false
    const blob = await synthRes.blob()
    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    currentAudio = audio
    audio.onended = () => {
      URL.revokeObjectURL(url)
      if (currentAudio === audio) currentAudio = null
    }
    await audio.play()
    return true
  } catch {
    return false
  }
}

export function speakJapanese(
  rawText: string,
  rate = 0.92,
  options?: SpeakOptions,
): SpeakResult {
  const text = stripRubyAndMarkup(rawText)
  stopJapaneseSpeech()

  if (options?.useVoicevox) {
    void speakWithVoicevox(
      text,
      rate,
      options.voicevoxUrl || 'http://127.0.0.1:50021',
      options.voicevoxSpeakerId ?? 2,
    ).then((played) => {
      if (!played) {
        const fallback = speakWithBrowser(text, rate, options.voiceName)
        if (!fallback.ok && fallback.reason) {
          options.onError?.(fallback.reason)
        }
      }
    })
    return { ok: true, engine: 'voicevox' }
  }

  const res = speakWithBrowser(text, rate, options?.voiceName)
  if (!res.ok && res.reason) {
    options?.onError?.(res.reason)
  }
  return res
}

function speakWithBrowser(
  text: string,
  rate: number,
  voiceName?: string,
): SpeakResult {
  if (!isSpeechSupported()) {
    return { ok: false, reason: 'unsupported' }
  }

  const voices = refreshVoices()
  const jaVoice = findJapaneseVoice(voiceName)

  if (voices.length > 0 && !jaVoice) {
    return { ok: false, reason: 'no-ja-voice' }
  }

  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'ja-JP'
  utterance.rate = rate
  if (jaVoice) {
    utterance.voice = jaVoice
  }

  window.speechSynthesis.speak(utterance)
  return { ok: true, engine: 'browser' }
}
