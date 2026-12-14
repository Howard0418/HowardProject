import type { JLPTLevel, JLPTQuestion } from '../types/jlpt'

export type RawVocabTuple = [JLPTLevel, string, string, string]

let cachedRawTuples: RawVocabTuple[] | null = null

export async function loadRawVocabTuples(): Promise<RawVocabTuple[]> {
  if (cachedRawTuples) return cachedRawTuples
  try {
    const res = await fetch('/data/jlpt-vocab.json')
    if (!res.ok) return []
    const tuples = (await res.json()) as RawVocabTuple[]
    if (!Array.isArray(tuples)) return []
    cachedRawTuples = tuples
    return tuples
  } catch {
    return []
  }
}

function pickDistractors<T>(
  pool: RawVocabTuple[],
  startIdx: number,
  stride: number,
  extract: (t: RawVocabTuple) => T,
  isValid: (t: RawVocabTuple, val: T) => boolean,
  count = 3,
): T[] {
  const picked: T[] = []
  let step = 1
  while (picked.length < count && step < pool.length) {
    const candidate = pool[(startIdx + step * stride) % pool.length]
    const val = extract(candidate)
    if (isValid(candidate, val) && !picked.includes(val)) {
      picked.push(val)
    }
    step++
  }
  return picked
}

/**
 * Loads the MIT-licensed JLPT N5-N1 vocabulary bank from /data/jlpt-vocab.json
 * and generates 3 practice variations per word:
 *   1. kanji-reading: Kanji -> Hiragana reading
 *   2. kanji-writing: Hiragana + meaning -> Kanji expression
 *   3. vocab-usage:   Word with furigana -> Meaning
 */
export async function loadOpenVocabQuestions(): Promise<JLPTQuestion[]> {
  try {
    const tuples = await loadRawVocabTuples()
    if (tuples.length === 0) return []

    const byLevel: Record<JLPTLevel, RawVocabTuple[]> = {
      N5: [],
      N4: [],
      N3: [],
      N2: [],
      N1: [],
    }
    const levelIndexMap = new Map<number, number>()

    for (let i = 0; i < tuples.length; i++) {
      const t = tuples[i]
      if (byLevel[t[0]]) {
        levelIndexMap.set(i, byLevel[t[0]].length)
        byLevel[t[0]].push(t)
      }
    }

    const questions: JLPTQuestion[] = []

    for (let i = 0; i < tuples.length; i++) {
      const [level, expr, reading, meaning] = tuples[i]
      const pool = byLevel[level]
      const poolIdx = levelIndexMap.get(i) ?? 0
      if (!pool || pool.length < 4) continue

      // 1. Kanji Reading (漢字 -> 讀音)
      const readingDistractors = pickDistractors(
        pool,
        poolIdx,
        17,
        (t) => t[2],
        (_t, val) => val !== reading,
      )
      if (readingDistractors.length === 3) {
        const ansIdx = i % 4
        const opts = [...readingDistractors]
        opts.splice(ansIdx, 0, reading)
        questions.push({
          id: `open-${level.toLowerCase()}-r-${i}`,
          level,
          category: 'vocab',
          subtype: 'kanji-reading',
          prompt: `「[[${expr}]]」の{読|よ}み{方|かた}はどれですか。`,
          options: opts as [string, string, string, string],
          answerIndex: ansIdx,
          audioText: expr,
          keyPoint: `${expr}（${reading}）`,
          explanation: `「${expr}」讀作「${reading}」，釋義：${meaning}。`,
        })
      }

      // 2. Kanji Writing (讀音 + 釋義 -> 漢字) - exclude homophones
      const writingDistractors = pickDistractors(
        pool,
        poolIdx,
        23,
        (t) => t[1],
        (t, val) => val !== expr && t[2] !== reading,
      )
      if (writingDistractors.length === 3) {
        const ansIdx = (i + 1) % 4
        const opts = [...writingDistractors]
        opts.splice(ansIdx, 0, expr)
        questions.push({
          id: `open-${level.toLowerCase()}-w-${i}`,
          level,
          category: 'vocab',
          subtype: 'kanji-writing',
          prompt: `「[[${reading}]]」（${meaning}）の{漢字|かんじ}はどれですか。`,
          options: opts as [string, string, string, string],
          answerIndex: ansIdx,
          audioText: expr,
          keyPoint: `${expr}（${reading}）`,
          explanation: `讀音為「${reading}」（${meaning}）的漢字寫法為「${expr}」。`,
        })
      }

      // 3. Meaning Match (詞彙 -> 釋義)
      const meaningDistractors = pickDistractors(
        pool,
        poolIdx,
        31,
        (t) => t[3],
        (_t, val) => val !== meaning,
      )
      if (meaningDistractors.length === 3) {
        const ansIdx = (i + 2) % 4
        const opts = [...meaningDistractors]
        opts.splice(ansIdx, 0, meaning)
        questions.push({
          id: `open-${level.toLowerCase()}-m-${i}`,
          level,
          category: 'vocab',
          subtype: 'vocab-usage',
          prompt: `「{${expr}|${reading}}」の{意味|いみ}として{正|ただ}しいものはどれですか。`,
          options: opts as [string, string, string, string],
          answerIndex: ansIdx,
          audioText: expr,
          keyPoint: `${expr}（${reading}）`,
          explanation: `「${expr}（${reading}）」的意思為：${meaning}。`,
        })
      }
    }

    return questions
  } catch {
    return []
  }
}
