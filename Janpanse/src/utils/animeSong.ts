import type { JLPTLevel, JLPTQuestion } from '../types/jlpt'
import { loadRawVocabTuples } from './vocabLoader'

export interface AnimeGrammarPattern {
  id: string
  pattern: string
  spokenForm?: string
  level: JLPTLevel
  meaning: string
  example: string
  exampleAudio: string
  explanation: string
  match: string[]
}

export interface SavedAnimeSong {
  id: string
  title: string
  animeTitle: string
  youtubeUrl: string
  lyrics: string
  createdAt: number
}

export interface LyricVocabHit {
  level: JLPTLevel
  expr: string
  reading: string
  meaning: string
}

export interface LyricAnalysis {
  vocabs: LyricVocabHit[]
  grammars: AnimeGrammarPattern[]
}

const SAVED_SONGS_KEY = 'kotonoha_jlpt_anime_songs_v1'

export const ANIME_GRAMMAR_PATTERNS: AnimeGrammarPattern[] = [
  {
    id: 'ag-teru',
    pattern: '〜てる／〜てた',
    spokenForm: '原形：〜ている／〜ていた',
    level: 'N5',
    meaning: '正在…／一直…著',
    example: '{君|きみ}のことをずっと{待|ま}ってるよ。',
    exampleAudio: '君のことをずっと待ってるよ。',
    explanation: '動漫歌最常見的口語省略！把「ている」裡的「い」省掉變成「てる」，唱起來更流暢自然。',
    match: ['てる', 'てた', 'でる', 'でた'],
  },
  {
    id: 'ag-chau',
    pattern: '〜ちゃう／〜じゃう',
    spokenForm: '原形：〜てしまう／〜でしまう',
    level: 'N4',
    meaning: '不小心…／徹底…完了',
    example: '{涙|なみだ}がこぼれちゃう{前|まえ}に{走|はし}り{出|だ}す。',
    exampleAudio: '涙がこぼれちゃう前に走り出す。',
    explanation: '「てしまう」的口語縮約形，在歌詞中常用來表達「忍不住…、不知不覺就…、遺憾地…」。',
    match: ['ちゃう', 'ちゃった', 'じゃう', 'じゃった', 'てしまう', 'てしまった'],
  },
  {
    id: 'ag-nakucha',
    pattern: '〜なくちゃ／〜なきゃ',
    spokenForm: '原形：〜なくては（ならない）／〜なければ',
    level: 'N4',
    meaning: '必須…、非得…不可',
    example: 'もう{前|まえ}を{向|む}いて{歩|ある}かなくちゃ。',
    exampleAudio: 'もう前を向いて歩かなくちゃ。',
    explanation: '歌詞中常省略後面的「ならない／いけない」，只說「〜なくちゃ／〜なきゃ」來表現內心的決心或催促自己。',
    match: ['なくちゃ', 'なきゃ', 'なくては', 'なければ'],
  },
  {
    id: 'ag-tatoe',
    pattern: 'たとえ〜ても',
    level: 'N3',
    meaning: '就算…也…、即使…也…',
    example: 'たとえ{世界|せかい}が{変|か}わっても、この{約束|やくそく}は{忘|わす}れない。',
    exampleAudio: 'たとえ世界が変わっても、この約束は忘れない。',
    explanation: '熱血與抒情動漫歌的招牌句型！「たとえ」放在句首加強假設語氣，後方常呼應「〜ても／〜でも」。',
    match: ['たとえ', 'ても', 'でも'],
  },
  {
    id: 'ag-youni',
    pattern: '〜ように（祈願・目的）',
    level: 'N4',
    meaning: '希望…／為了能夠…／宛如…',
    example: '{明日|あした}も{笑顔|えがお}でいられるように。',
    exampleAudio: '明日も笑顔でいられるように。',
    explanation: '放在句尾省略「祈る」時表示「祈願、但願…」；接在名詞後「〜のように」則表示比喻「像…一樣」。',
    match: ['ように', 'ような', 'みたいに'],
  },
  {
    id: 'ag-naide',
    pattern: '〜ないで／〜ずに',
    level: 'N5',
    meaning: '請不要…／沒有做…就…',
    example: '{一人|ひとり}で{泣|な}かないで、{手|て}を{伸|の}ばして。',
    exampleAudio: '一人で泣かないで、手を伸ばして。',
    explanation: '「ないで（ください）」在歌詞中常省略「ください」，直接表達溫柔的請求「別…」。「ずに」則是較書面／詩意的「沒有…就…」。',
    match: ['ないで', 'ずに'],
  },
  {
    id: 'ag-nante',
    pattern: '〜なんて',
    level: 'N3',
    meaning: '…之類的／竟然…',
    example: 'あきらめるなんて、まだ{早|はや}すぎるよ。',
    exampleAudio: 'あきらめるなんて、まだ早すぎるよ。',
    explanation: '帶有輕視、驚訝或強烈情緒的口語用法，相當於「など／とは」，歌詞裡常表達「沒想到會…、才不要…之類的」。',
    match: ['なんて', 'なんか'],
  },
  {
    id: 'ag-hazu',
    pattern: '〜はずだ／〜はずがない',
    level: 'N4',
    meaning: '應該…／不可能…',
    example: 'きっと{届|とど}くはずだと{信|しん}じてる。',
    exampleAudio: 'きっと届くはずだと信じてる。',
    explanation: '表示根據信念或推論「理應如此」。搭配「きっと（一定）」在動漫歌副歌出現率極高。',
    match: ['はず', '筈'],
  },
  {
    id: 'ag-mama',
    pattern: '〜まま（で）',
    level: 'N4',
    meaning: '就這樣維持著…的狀態',
    example: 'あの{日|ひ}のまま、{時間|じかん}が{止|と}まればいいのに。',
    exampleAudio: 'あの日のまま、時間が止まればいいのに。',
    explanation: '接在「動詞た形／名詞＋の」後面，表示保持原狀不變。',
    match: ['まま'],
  },
  {
    id: 'ag-dake',
    pattern: '〜だけ／〜ばかり',
    level: 'N4',
    meaning: '只有…／淨是…、光會…',
    example: '{強|つよ}がるばかりで、{本音|ほんね}が{言|い}えない。',
    exampleAudio: '強がるばかりで、本音が言えない。',
    explanation: '「だけ」表示限定（只要…、只有…）；「ばかり」表示「滿腦子都是…、一味地…」。',
    match: ['だけ', 'ばかり', 'ばっかり'],
  },
  {
    id: 'ag-kedo',
    pattern: '〜けど／〜けれど',
    level: 'N5',
    meaning: '雖然…但是…',
    example: '{少|すこ}し{怖|こわ}いけど、{一歩|いっぽ}{踏|ふ}み{出|だ}すよ。',
    exampleAudio: '少し怖いけど、一歩踏み出すよ。',
    explanation: '口語轉折連接詞，也常放在句尾留白，讓聽眾感受未說完的餘韻。',
    match: ['けど', 'けれど'],
  },
  {
    id: 'ag-noni',
    pattern: '〜のに',
    level: 'N4',
    meaning: '明明…卻…／要是…就好了',
    example: 'そばにいるのに、{遠|とお}く{感|かん}じる。',
    exampleAudio: 'そばにいるのに、遠く感じる。',
    explanation: '表達與期待相反的遺憾或不滿；接在條件形後「〜ばいいのに」表示「要是…就好了」。',
    match: ['のに'],
  },
  {
    id: 'ag-kitto',
    pattern: 'きっと／ずっと／もう',
    level: 'N5',
    meaning: '一定／一直／已經',
    example: 'ずっと{探|さが}してた{光|ひかり}を、きっと{見|み}つける。',
    exampleAudio: 'ずっと探してた光を、きっと見つける。',
    explanation: '動漫歌三大高頻副詞：「きっと（一定，表強烈期盼）」、「ずっと（一直、始終）」、「もう（已經／再也）」。',
    match: ['きっと', 'ずっと', 'もう'],
  },
  {
    id: 'ag-pronoun',
    pattern: '僕（ぼく）／俺（おれ）／君（きみ）',
    level: 'N5',
    meaning: '歌詞人稱語氣差異',
    example: '{僕|ぼく}と{君|きみ}で{描|えが}く{未来|みらい}の{地図|ちず}。',
    exampleAudio: '僕と君で描く未来の地図。',
    explanation: '在日文歌詞中，女性歌手也常唱「僕（ぼく）」表達少年感或純粹感；「君（きみ）」則是歌詞最常用來稱呼「你」的詩意說法。',
    match: ['僕', 'ぼく', '俺', 'おれ', '君', 'きみ'],
  },
]

export function extractYoutubeId(url: string): string | null {
  const trimmed = url.trim()
  if (!trimmed) return null
  const patterns = [
    /(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/|youtube\.com\/shorts\/)([A-Za-z0-9_-]{11})/,
    /^([A-Za-z0-9_-]{11})$/,
  ]
  for (const p of patterns) {
    const m = trimmed.match(p)
    if (m) return m[1]
  }
  return null
}

export interface YoutubeFetchResult {
  title: string
  author: string
  lyrics: string | null
  captionNotice: string
}

function decodeHtmlEntities(str: string): string {
  const txt = document.createElement('textarea')
  txt.innerHTML = str
  return txt.value
}

/**
 * Fetches YouTube video title via official oEmbed and attempts to extract
 * public Japanese CC captions (if the video provides them).
 */
export async function fetchYoutubeSongInfo(url: string): Promise<YoutubeFetchResult> {
  const videoId = extractYoutubeId(url)
  if (!videoId) {
    throw new Error('YouTube 連結格式不正確，請貼上完整的 youtube.com 或 youtu.be 網址。')
  }

  let title = ''
  let author = ''
  try {
    const oembedRes = await fetch(
      `/api/youtube/oembed?url=${encodeURIComponent(`https://www.youtube.com/watch?v=${videoId}`)}&format=json`,
    )
    if (oembedRes.ok) {
      const data = (await oembedRes.json()) as { title?: string; author_name?: string }
      title = data.title?.trim() ?? ''
      author = data.author_name?.trim() ?? ''
    }
  } catch {
    // Continue to try watch page
  }

  let lyrics: string | null = null
  try {
    const watchRes = await fetch(`/api/youtube/watch?v=${videoId}&hl=ja`)
    if (watchRes.ok) {
      const html = await watchRes.text()
      const capMatch = html.match(/"captionTracks":(\[[\s\S]*?\])/)
      if (capMatch) {
        const tracks = JSON.parse(capMatch[1]) as Array<{
          baseUrl?: string
          languageCode?: string
        }>
        const jaTrack = tracks.find((t) =>
          (t.languageCode ?? '').toLowerCase().startsWith('ja'),
        )
        if (jaTrack?.baseUrl) {
          const parsedUrl = new URL(jaTrack.baseUrl)
          const timedRes = await fetch(
            `/api/youtube${parsedUrl.pathname}${parsedUrl.search}`,
          )
          if (timedRes.ok) {
            const xml = await timedRes.text()
            const parser = new DOMParser()
            const doc = parser.parseFromString(xml, 'application/xml')
            const lines = Array.from(doc.querySelectorAll('text'))
              .map((el) => decodeHtmlEntities(el.textContent ?? '').replace(/\s+/g, ' ').trim())
              .filter(Boolean)
            if (lines.length > 0) {
              lyrics = lines.join('\n')
            }
          }
        }
      }
    }
  } catch {
    // Caption extraction is best-effort
  }

  if (!title && !lyrics) {
    throw new Error('無法連線取得 YouTube 資訊，請確認網址有效且網路連線正常。')
  }

  return {
    title,
    author,
    lyrics,
    captionNotice: lyrics
      ? '已自動抓到影片標題與日文 CC 字幕！可直接儲存開始解析學習。'
      : '已自動抓到影片標題，但此影片未提供公開日文 CC 字幕；可點擊「搜尋這首歌的日文歌詞」貼上即可解析。',
  }
}

export function loadSavedSongs(): SavedAnimeSong[] {
  try {
    const raw = localStorage.getItem(SAVED_SONGS_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function saveSongs(songs: SavedAnimeSong[]): void {
  localStorage.setItem(SAVED_SONGS_KEY, JSON.stringify(songs))
}

export async function analyzeLyricText(text: string): Promise<LyricAnalysis> {
  const vocabTuples = await loadRawVocabTuples()
  const seen = new Set<string>()
  const vocabs: LyricVocabHit[] = []

  for (const [level, expr, reading, meaning] of vocabTuples) {
    if (expr.length < 2 || seen.has(expr)) continue
    if (text.includes(expr)) {
      seen.add(expr)
      vocabs.push({ level, expr, reading, meaning })
      if (vocabs.length >= 20) break
    }
  }

  const grammars = ANIME_GRAMMAR_PATTERNS.filter((g) =>
    g.match.some((m) => text.includes(m)),
  )

  return { vocabs, grammars }
}

export async function generateQuestionsFromSong(
  song: SavedAnimeSong,
): Promise<JLPTQuestion[]> {
  const lines = song.lyrics
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length >= 4)
  if (lines.length === 0) return []

  const vocabTuples = await loadRawVocabTuples()
  const kanjiWords = vocabTuples.filter(([, expr]) => expr.length >= 2)
  const byLevel: Record<JLPTLevel, typeof vocabTuples> = {
    N5: [],
    N4: [],
    N3: [],
    N2: [],
    N1: [],
  }
  for (const t of vocabTuples) {
    byLevel[t[0]]?.push(t)
  }

  const questions: JLPTQuestion[] = []
  const usedExpr = new Set<string>()

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const matched = kanjiWords.find(
      ([, expr]) => !usedExpr.has(expr) && line.includes(expr),
    )
    if (!matched) continue
    usedExpr.add(matched[1])

    const [level, expr, reading, meaning] = matched
    const pool = byLevel[level].length >= 4 ? byLevel[level] : vocabTuples

    // 1. Kanji Reading in Lyric
    const rDist: string[] = []
    let k = 1
    while (rDist.length < 3 && k < pool.length) {
      const cand = pool[(i * 11 + k * 17) % pool.length][2]
      if (cand !== reading && !rDist.includes(cand)) rDist.push(cand)
      k++
    }
    if (rDist.length === 3) {
      const ansIdx = i % 4
      const opts = [...rDist]
      opts.splice(ansIdx, 0, reading)
      questions.push({
        id: `song-kr-${song.id}-${i}`,
        level,
        category: 'vocab',
        subtype: 'kanji-reading',
        prompt: `${line.replace(expr, `[[${expr}]]`)}`,
        options: opts as [string, string, string, string],
        answerIndex: ansIdx,
        audioText: line,
        keyPoint: `歌詞單字｜${expr}（${reading}）`,
        explanation: `出自《${song.title}》歌詞：「${expr}」讀作「${reading}」（釋義：${meaning}）。`,
      })
    }

    // 2. Lyric Fill-in-the-blank
    const wDist: string[] = []
    let m = 1
    while (wDist.length < 3 && m < pool.length) {
      const cand = pool[(i * 13 + m * 23) % pool.length][1]
      if (cand !== expr && !wDist.includes(cand)) wDist.push(cand)
      m++
    }
    if (wDist.length === 3) {
      const ansIdx = (i + 1) % 4
      const opts = [...wDist]
      opts.splice(ansIdx, 0, expr)
      questions.push({
        id: `song-vc-${song.id}-${i}`,
        level,
        category: 'vocab',
        subtype: 'vocab-context',
        prompt: `${line.replace(expr, '＿＿＿')}`,
        options: opts as [string, string, string, string],
        answerIndex: ansIdx,
        audioText: line,
        keyPoint: `歌詞填空｜${expr}（${reading}）`,
        explanation: `出自《${song.title}》原句：「${line}」，空格處為「${expr}（${reading}，${meaning}）」。`,
      })
    }

    if (questions.length >= 20) break
  }

  return questions
}
