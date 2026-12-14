import type { JLPTLevel, JLPTQuestion } from '../types/jlpt'
import { loadRawVocabTuples } from './vocabLoader'

export interface NewsArticle {
  id: string
  title: string
  description: string
  link: string
  pubDate: string
  categoryLabel: string
}

export interface NewsVocabHit {
  level: JLPTLevel
  expr: string
  reading: string
  meaning: string
}

export interface NewsGrammarHit {
  pattern: string
  level: JLPTLevel
  meaning: string
  explanation: string
}

export interface NewsAnalysis {
  vocabs: NewsVocabHit[]
  grammars: NewsGrammarHit[]
}

const NEWS_GRAMMAR_PATTERNS: Array<{
  match: string[]
  pattern: string
  level: JLPTLevel
  meaning: string
  explanation: string
}> = [
  {
    match: ['見込み'],
    pattern: '〜見込みだ／見込みです',
    level: 'N2',
    meaning: '預計將會…、預料…',
    explanation: '新聞最常見的推測結尾，表示根據目前情勢預估未來的發展（如氣象預報、經濟預測）。',
  },
  {
    match: ['おそれ'],
    pattern: '〜おそれがある',
    level: 'N2',
    meaning: '恐怕有…的風險',
    explanation: '用於預測可能發生不好的結果（如災害、事故、風險），常見於防災與警戒報導。',
  },
  {
    match: ['としています', 'としている'],
    pattern: '〜としている',
    level: 'N2',
    meaning: '表示…、認為…／正準備…',
    explanation: '新聞轉述官方、機構或相關人士的立場與看法時常用「〜としています」。',
  },
  {
    match: ['呼びかけています', '呼びかけ'],
    pattern: '〜を呼びかける',
    level: 'N3',
    meaning: '呼籲大家…',
    explanation: '表示政府、警察或氣象單位向民眾發出提醒或呼籲採取行動（如「警戒を呼びかけています」）。',
  },
  {
    match: ['ということです', 'ということだ'],
    pattern: '〜ということだ',
    level: 'N3',
    meaning: '據說…、也就是說…',
    explanation: '新聞轉述他人說法或調查結果時的常用句尾。',
  },
  {
    match: ['によって', 'により', 'による'],
    pattern: '〜によって／により',
    level: 'N3',
    meaning: '由於…、根據…、藉由…',
    explanation: '「により」是「によって」的較書面用法，在新聞中常表示原因（由於台風影響）或手段依據。',
  },
  {
    match: ['について'],
    pattern: '〜について',
    level: 'N4',
    meaning: '關於…',
    explanation: '接在名詞後，指出討論、調查或報導的主題對象。',
  },
  {
    match: ['に対して', 'に対し'],
    pattern: '〜に対して／に対し',
    level: 'N3',
    meaning: '針對…、對…',
    explanation: '表示動作或態度的對象，新聞中常用書面簡體「〜に対し」。',
  },
  {
    match: ['ため'],
    pattern: '〜ため（に）',
    level: 'N4',
    meaning: '因為…／為了…',
    explanation: '前接普通形或「名詞＋の」，可表示原因理由（因為…）或目的（為了…）。',
  },
  {
    match: ['一方で', '一方'],
    pattern: '〜一方（で）',
    level: 'N2',
    meaning: '另一方面…',
    explanation: '用來對比同一件事的兩個面向，或引出另一邊的狀況。',
  },
  {
    match: ['に向けて', 'に向け'],
    pattern: '〜に向けて',
    level: 'N2',
    meaning: '朝向…、為了迎接…',
    explanation: '表示以某個目標或時間點為方向進行準備（如「実現に向けて」）。',
  },
  {
    match: ['をめぐって', 'をめぐり'],
    pattern: '〜をめぐって／をめぐり',
    level: 'N2',
    meaning: '圍繞著…（展開討論／爭議）',
    explanation: '政治或社會新聞高頻句型，表示各方針對某個焦點問題進行討論或對立。',
  },
  {
    match: ['に伴って', 'に伴い'],
    pattern: '〜に伴って／に伴い',
    level: 'N2',
    meaning: '伴隨著…',
    explanation: '表示隨著某個變化發生，另一件事也隨之改變。',
  },
  {
    match: ['ことから'],
    pattern: '〜ことから',
    level: 'N3',
    meaning: '因為…（所以判斷／發生…）',
    explanation: '從前項的事實或特徵作為根據，推導出後項的結果或名稱由來。',
  },
  {
    match: ['必要があります', '必要がある'],
    pattern: '〜必要がある',
    level: 'N3',
    meaning: '有必要…',
    explanation: '客觀指出應該要採取某項行動或對策。',
  },
  {
    match: ['ています', 'ていて'],
    pattern: '〜ている',
    level: 'N5',
    meaning: '正在…／處於…狀態',
    explanation: '表示動作正在持續進行（如「進んでいます」正在前進），或動作後留下的持續狀態（如「続いています」持續著）。',
  },
  {
    match: ['てください'],
    pattern: '〜てください',
    level: 'N5',
    meaning: '請…',
    explanation: '動詞て形接「ください」，新聞中常於防災提醒時請民眾注意安全（如「警戒を続けてください」）。',
  },
]

export async function analyzeNewsArticle(art: NewsArticle): Promise<NewsAnalysis> {
  const fullText = `${art.title}。${art.description}`
  const vocabTuples = await loadRawVocabTuples()

  const seenExpr = new Set<string>()
  const vocabs: NewsVocabHit[] = []

  // Prefer multi-character kanji words for accurate matching
  for (const [level, expr, reading, meaning] of vocabTuples) {
    if (expr.length < 2) continue
    if (seenExpr.has(expr)) continue
    if (fullText.includes(expr)) {
      seenExpr.add(expr)
      vocabs.push({ level, expr, reading, meaning })
      if (vocabs.length >= 16) break
    }
  }

  const grammars: NewsGrammarHit[] = []
  for (const g of NEWS_GRAMMAR_PATTERNS) {
    if (g.match.some((m) => fullText.includes(m))) {
      grammars.push({
        pattern: g.pattern,
        level: g.level,
        meaning: g.meaning,
        explanation: g.explanation,
      })
    }
  }

  return { vocabs, grammars }
}

export const NHK_CATEGORIES = [
  { id: 'cat0.xml', label: '主要新聞' },
  { id: 'cat1.xml', label: '社會' },
  { id: 'cat3.xml', label: '科學・文化' },
  { id: 'cat4.xml', label: '政治' },
  { id: 'cat5.xml', label: '經濟' },
  { id: 'cat6.xml', label: '國際' },
] as const

export async function fetchNhkNews(catFile = 'cat0.xml'): Promise<NewsArticle[]> {
  const res = await fetch(`/api/nhk-rss/${catFile}`)
  if (!res.ok) {
    throw new Error(`無法取得新聞 (HTTP ${res.status})`)
  }
  const xmlText = await res.text()
  const parser = new DOMParser()
  const doc = parser.parseFromString(xmlText, 'application/xml')
  if (doc.querySelector('parsererror')) {
    throw new Error('新聞 RSS 格式解析失敗（可能代理尚未啟用）')
  }
  const items = Array.from(doc.querySelectorAll('item'))
  if (items.length === 0) {
    throw new Error('目前未取得任何新聞項目，請稍後再試')
  }
  const catLabel =
    NHK_CATEGORIES.find((c) => c.id === catFile)?.label ?? 'NHK 新聞'

  return items
    .map((item, idx) => {
      const title = item.querySelector('title')?.textContent?.trim() ?? ''
      const description = item.querySelector('description')?.textContent?.trim() ?? ''
      const link = item.querySelector('link')?.textContent?.trim() ?? ''
      const pubDate = item.querySelector('pubDate')?.textContent?.trim() ?? ''
      return {
        id: `nhk-${catFile}-${idx}`,
        title,
        description,
        link,
        pubDate,
        categoryLabel: catLabel,
      }
    })
    .filter((a) => a.title && a.description)
}

/**
 * Generates multiple JLPT question types from live NHK news articles using
 * the MIT-licensed JLPT vocabulary bank (100% free, no external LLM API).
 *
 * Generated types:
 *  - kanji-reading (新聞漢字讀音)
 *  - vocab-context (新聞文脈填空)
 *  - star-reorder (新聞文句重組 ★)
 *  - reading-short (新聞主旨理解)
 *  - listening-comprehension (新聞聽解理解)
 */
export async function generateJlptQuestionsFromNews(
  articles: NewsArticle[],
): Promise<JLPTQuestion[]> {
  if (articles.length === 0) return []
  const vocabTuples = await loadRawVocabTuples()
  const generated: JLPTQuestion[] = []

  // Index vocab by expression length >= 2 for cleaner matching in news sentences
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

  for (let aIdx = 0; aIdx < articles.length; aIdx++) {
    const art = articles[aIdx]
    const sentences = art.description
      .split('。')
      .map((s) => s.trim())
      .filter((s) => s.length >= 12)

    // 1. Reading Comprehension (主旨理解) - requires at least 4 articles for distractors
    if (articles.length >= 4) {
      const otherTitles: string[] = []
      let step = 1
      while (otherTitles.length < 3 && step < articles.length) {
        const cand = articles[(aIdx + step) % articles.length].title
        if (cand !== art.title && !otherTitles.includes(cand)) {
          otherTitles.push(cand)
        }
        step++
      }
      if (otherTitles.length === 3) {
        const ansIdx = aIdx % 4
        const opts = [...otherTitles]
        opts.splice(ansIdx, 0, art.title)
        generated.push({
          id: `news-read-${art.id}`,
          level: 'N2',
          category: 'reading',
          subtype: 'reading-short',
          passage: art.description,
          prompt: 'このニュースの{内容|ないよう}に{最|もっと}も{合|あ}うタイトルはどれですか。',
          options: opts as [string, string, string, string],
          answerIndex: ansIdx,
          audioText: art.description,
          keyPoint: `NHK ${art.categoryLabel}｜時事讀解`,
          explanation: `這篇新聞的標題為「${art.title}」。內文主要說明：${art.description}`,
        })

        // 2. Listening Comprehension (新聞聽解)
        generated.push({
          id: `news-listen-${art.id}`,
          level: 'N2',
          category: 'reading',
          subtype: 'listening-comprehension',
          prompt: '音声を聞いて、ニュースのテーマとして最も適切なものを選びなさい。',
          options: opts as [string, string, string, string],
          answerIndex: ansIdx,
          audioText: art.description,
          keyPoint: `NHK ${art.categoryLabel}｜時事聽解`,
          explanation: `新聞原文：「${art.description}」\n對應主題為「${art.title}」。`,
        })
      }
    }

    // 3. Kanji Reading & Vocab Context from matched JLPT words inside news sentences
    const firstSentence = sentences[0]
    if (firstSentence && vocabTuples.length >= 20) {
      const matched = kanjiWords.find(([, expr]) => firstSentence.includes(expr))
      if (matched) {
        const [level, expr, reading, meaning] = matched
        const pool = byLevel[level].length >= 4 ? byLevel[level] : vocabTuples

        // 3a. Kanji Reading in News Context
        const rDistractors: string[] = []
        let k = 1
        while (rDistractors.length < 3 && k < pool.length) {
          const cand = pool[(aIdx * 13 + k * 19) % pool.length][2]
          if (cand !== reading && !rDistractors.includes(cand)) {
            rDistractors.push(cand)
          }
          k++
        }
        if (rDistractors.length === 3) {
          const ansIdx = aIdx % 4
          const opts = [...rDistractors]
          opts.splice(ansIdx, 0, reading)
          generated.push({
            id: `news-kr-${art.id}`,
            level,
            category: 'vocab',
            subtype: 'kanji-reading',
            prompt: `${firstSentence.replace(expr, `[[${expr}]]`)}。`,
            options: opts as [string, string, string, string],
            answerIndex: ansIdx,
            audioText: `${firstSentence}。`,
            keyPoint: `${expr}（${reading}）`,
            explanation: `新聞原句中的「${expr}」讀作「${reading}」（釋義：${meaning}）。`,
          })
        }

        // 3b. Vocab Context Fill-in-the-blank
        const wDistractors: string[] = []
        let m = 1
        while (wDistractors.length < 3 && m < pool.length) {
          const cand = pool[(aIdx * 17 + m * 23) % pool.length][1]
          if (cand !== expr && !wDistractors.includes(cand)) {
            wDistractors.push(cand)
          }
          m++
        }
        if (wDistractors.length === 3) {
          const ansIdx = (aIdx + 1) % 4
          const opts = [...wDistractors]
          opts.splice(ansIdx, 0, expr)
          generated.push({
            id: `news-vc-${art.id}`,
            level,
            category: 'vocab',
            subtype: 'vocab-context',
            prompt: `${firstSentence.replace(expr, '＿＿＿')}。`,
            options: opts as [string, string, string, string],
            answerIndex: ansIdx,
            audioText: `${firstSentence}。`,
            keyPoint: `文脈填空｜${expr}（${reading}）`,
            explanation: `依新聞語境此處應填入「${expr}（${reading}，${meaning}）」。原句：${firstSentence}。`,
          })
        }
      }
    }

    // 4. Star-Reorder (文句重組 ★) from a clean news clause
    const clauseCandidate = sentences.find((s) => s.length >= 18 && s.length <= 42)
    if (clauseCandidate) {
      // Split roughly into 4 balanced chunks at particle/comma boundaries if possible
      const tokens = clauseCandidate
        .split(/(?<=、|は|が|を|に|で|と|へ|から|まで)/)
        .map((t) => t.trim())
        .filter(Boolean)

      if (tokens.length >= 4) {
        const groupSize = Math.ceil(tokens.length / 4)
        const chunks = [
          tokens.slice(0, groupSize).join(''),
          tokens.slice(groupSize, groupSize * 2).join(''),
          tokens.slice(groupSize * 2, groupSize * 3).join(''),
          tokens.slice(groupSize * 3).join(''),
        ].filter(Boolean)

        if (chunks.length === 4 && new Set(chunks).size === 4) {
          const starTarget = chunks[2]
          // Deterministic shuffle so option order isn't 1-2-3-4
          const shuffled = [chunks[2], chunks[0], chunks[3], chunks[1]]
          const ansIdx = shuffled.indexOf(starTarget)
          generated.push({
            id: `news-star-${art.id}`,
            level: 'N2',
            category: 'grammar',
            subtype: 'star-reorder',
            prompt: '＿＿＿ ＿＿＿ ★ ＿＿＿ 。',
            options: shuffled as [string, string, string, string],
            answerIndex: ansIdx,
            audioText: `${clauseCandidate}。`,
            keyPoint: `新聞語順重組 ★`,
            explanation: `完整新聞原句為：「${chunks.join(' / ')}。」故 ★ 位置應填入「${starTarget}」。`,
          })
        }
      }
    }
  }

  return generated
}
