import { useEffect, useMemo, useState } from 'react'
import {
  BookText,
  CheckCircle2,
  Circle,
  HelpCircle,
  Languages,
  RefreshCw,
  Search,
  Sparkles,
  Volume2,
} from 'lucide-react'

interface GrammarItem {
  id: string
  category: string
  rule: string
  example: string
  note: string
}

interface PartOfSpeechItem {
  id: string
  name: string
  definition: string
  examples: string
  note: string
}

interface EnglishStudyData {
  source: string
  grammar: GrammarItem[]
  partsOfSpeech: PartOfSpeechItem[]
}

interface QuizQuestion {
  id: string
  kind: 'grammar' | 'pos'
  prompt: string
  subPrompt: string
  options: string[]
  answer: string
  explanation: string
}

type SubTab = 'grammar' | 'pos' | 'quiz'

const STORAGE_KEY = 'kotonoha_english_mastered_v1'

function loadMastered(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return []
  }
}

function saveMastered(ids: string[]) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(ids))
  } catch {
    // Ignore storage errors
  }
}

function speakEnglish(text: string) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return
  const clean = text.replace(/\s*\/\s*/g, '. ')
  window.speechSynthesis.cancel()
  const utter = new SpeechSynthesisUtterance(clean)
  utter.lang = 'en-US'
  utter.rate = 0.95
  window.speechSynthesis.speak(utter)
}

function shuffleArray<T>(arr: T[]): T[] {
  const copy = [...arr]
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[copy[i], copy[j]] = [copy[j], copy[i]]
  }
  return copy
}

function buildQuiz(data: EnglishStudyData): QuizQuestion[] {
  const qs: QuizQuestion[] = []
  const allGramCats = data.grammar.map((g) => g.category)
  const allPosNames = data.partsOfSpeech.map((p) => p.name)

  for (const g of data.grammar) {
    const distractors = shuffleArray(allGramCats.filter((c) => c !== g.category)).slice(0, 3)
    qs.push({
      id: `q-${g.id}`,
      kind: 'grammar',
      prompt: g.example,
      subPrompt: `規則提示：${g.rule}`,
      options: shuffleArray([g.category, ...distractors]),
      answer: g.category,
      explanation: `${g.category}：${g.rule}（${g.note}）`,
    })
  }

  for (const p of data.partsOfSpeech) {
    const distractors = shuffleArray(allPosNames.filter((n) => n !== p.name)).slice(0, 3)
    qs.push({
      id: `q-${p.id}`,
      kind: 'pos',
      prompt: p.definition,
      subPrompt: `範例詞彙：${p.examples}`,
      options: shuffleArray([p.name, ...distractors]),
      answer: p.name,
      explanation: `${p.name}：${p.definition}（${p.note}）`,
    })
  }

  return shuffleArray(qs).slice(0, 10)
}

export function EnglishView() {
  const [data, setData] = useState<EnglishStudyData | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [subTab, setSubTab] = useState<SubTab>('grammar')
  const [keyword, setKeyword] = useState('')
  const [masteredIds, setMasteredIds] = useState<string[]>(() => loadMastered())

  const [quizQuestions, setQuizQuestions] = useState<QuizQuestion[]>([])
  const [quizIndex, setQuizIndex] = useState(0)
  const [selectedOption, setSelectedOption] = useState<string | null>(null)
  const [quizScore, setQuizScore] = useState(0)
  const [quizFinished, setQuizFinished] = useState(false)

  useEffect(() => {
    let active = true
    fetch('/data/english-study.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<EnglishStudyData>
      })
      .then((loaded) => {
        if (!active) return
        setData(loaded)
        setLoadError(null)
        setQuizQuestions(buildQuiz(loaded))
      })
      .catch(() => {
        if (!active) return
        setLoadError('無法載入英文教材資料（/data/english-study.json）。')
      })
    return () => {
      active = false
    }
  }, [])

  const masteredSet = useMemo(() => new Set(masteredIds), [masteredIds])

  const totalItems = (data?.grammar.length ?? 0) + (data?.partsOfSpeech.length ?? 0)
  const masteredPercent =
    totalItems > 0 ? Math.round((masteredSet.size / totalItems) * 100) : 0

  const toggleMastered = (id: string) => {
    setMasteredIds((prev) => {
      const exists = prev.includes(id)
      const next = exists ? prev.filter((x) => x !== id) : [...prev, id]
      saveMastered(next)
      return next
    })
  }

  const filteredGrammar = useMemo(() => {
    const list = data?.grammar ?? []
    const q = keyword.trim().toLowerCase()
    if (!q) return list
    return list.filter((g) =>
      `${g.category} ${g.rule} ${g.example} ${g.note}`.toLowerCase().includes(q),
    )
  }, [data, keyword])

  const filteredPos = useMemo(() => {
    const list = data?.partsOfSpeech ?? []
    const q = keyword.trim().toLowerCase()
    if (!q) return list
    return list.filter((p) =>
      `${p.name} ${p.definition} ${p.examples} ${p.note}`.toLowerCase().includes(q),
    )
  }, [data, keyword])

  const startNewQuiz = () => {
    if (!data) return
    setQuizQuestions(buildQuiz(data))
    setQuizIndex(0)
    setSelectedOption(null)
    setQuizScore(0)
    setQuizFinished(false)
  }

  const currentQuestion = quizQuestions[quizIndex] ?? null

  const handleSelectOption = (option: string) => {
    if (selectedOption !== null || !currentQuestion) return
    setSelectedOption(option)
    if (option === currentQuestion.answer) {
      setQuizScore((s) => s + 1)
    }
  }

  const handleNextQuestion = () => {
    if (quizIndex + 1 >= quizQuestions.length) {
      setQuizFinished(true)
    } else {
      setQuizIndex((i) => i + 1)
      setSelectedOption(null)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="rounded-2xl border border-[#e6e1d8] bg-white p-5 shadow-xs sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-[#eef5ef] px-3 py-1 text-xs font-medium text-[#2f6846]">
              <Languages className="h-3.5 w-3.5" />
              雙語擴充模組（04_學習資源/英文）
            </div>
            <h1 className="font-jp-serif mt-2 text-2xl font-semibold text-[#2b2b2b]">
              英文文法與詞性學習
            </h1>
            <p className="mt-1 text-sm text-[#6b6863]">
              整合《英文文法大全》與《英文詞性整理》，提供例句美語朗讀、進度追蹤與隨堂測驗。
            </p>
          </div>

          <div className="min-w-[180px] rounded-xl border border-[#e6e1d8] bg-[#faf8f5] px-4 py-3">
            <div className="flex items-center justify-between text-xs text-[#6b6863]">
              <span>英文熟練進度</span>
              <span className="font-semibold text-[#2f6846]">{masteredPercent}%</span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-[#e6e1d8]">
              <div
                className="h-full rounded-full bg-[#2f6846] transition-all"
                style={{ width: `${masteredPercent}%` }}
              />
            </div>
            <div className="mt-1.5 text-[11px] text-[#6b6863]">
              已掌握 {masteredSet.size} / {totalItems} 項概念
            </div>
          </div>
        </div>

        {/* Sub-tabs & Search */}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#e6e1d8] pt-4">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setSubTab('grammar')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                subTab === 'grammar'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#f2efe9] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              <BookText className="h-3.5 w-3.5" />
              文法大全 ({data?.grammar.length ?? 0})
            </button>
            <button
              type="button"
              onClick={() => setSubTab('pos')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                subTab === 'pos'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#f2efe9] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              八大詞性 ({data?.partsOfSpeech.length ?? 0})
            </button>
            <button
              type="button"
              onClick={() => setSubTab('quiz')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                subTab === 'quiz'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#f2efe9] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              <HelpCircle className="h-3.5 w-3.5" />
              隨堂小測驗
            </button>
          </div>

          {subTab !== 'quiz' && (
            <div className="relative w-full sm:w-60">
              <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[#8c8881]" />
              <input
                type="text"
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
                placeholder="搜尋文法、詞性、例句..."
                className="w-full rounded-lg border border-[#e6e1d8] bg-[#faf8f5] py-1.5 pr-3 pl-8 text-xs text-[#2b2b2b] focus:border-[#2b4c65] focus:outline-none"
              />
            </div>
          )}
        </div>
      </section>

      {loadError && (
        <div className="rounded-xl border border-[#c84b31]/30 bg-[#fbefec] px-4 py-3 text-sm text-[#c84b31]">
          {loadError}
        </div>
      )}

      {/* Grammar Cards */}
      {subTab === 'grammar' && (
        <div className="grid gap-4 md:grid-cols-2">
          {filteredGrammar.map((item) => {
            const mastered = masteredSet.has(item.id)
            return (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-2xl border border-[#e6e1d8] bg-white p-5 shadow-xs"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="text-base font-semibold text-[#2b4c65]">{item.category}</h2>
                    <button
                      type="button"
                      onClick={() => toggleMastered(item.id)}
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors ${
                        mastered
                          ? 'border-[#2f6846]/30 bg-[#eef5ef] text-[#2f6846]'
                          : 'border-[#e6e1d8] bg-white text-[#6b6863] hover:text-[#2b2b2b]'
                      }`}
                    >
                      {mastered ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : (
                        <Circle className="h-3 w-3" />
                      )}
                      {mastered ? '已掌握' : '標記掌握'}
                    </button>
                  </div>

                  <div className="mt-2 rounded-lg bg-[#faf8f5] px-3 py-2 font-mono text-xs text-[#2b2b2b]">
                    {item.rule}
                  </div>

                  <div className="mt-3 flex items-start justify-between gap-2 rounded-xl border border-[#e6e1d8] bg-[#fcfbf8] px-3 py-2.5">
                    <p className="text-sm font-medium text-[#2b2b2b]">{item.example}</p>
                    <button
                      type="button"
                      onClick={() => speakEnglish(item.example)}
                      className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#e6e1d8] bg-white text-[#2b4c65] hover:bg-[#edf2f6]"
                      title="朗讀英文例句"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {item.note && (
                  <p className="mt-3 text-xs text-[#6b6863]">備註：{item.note}</p>
                )}
              </article>
            )
          })}
          {filteredGrammar.length === 0 && (
            <div className="col-span-full rounded-2xl border border-[#e6e1d8] bg-white py-10 text-center text-sm text-[#6b6863]">
              沒有符合搜尋條件的文法項目。
            </div>
          )}
        </div>
      )}

      {/* Parts of Speech Cards */}
      {subTab === 'pos' && (
        <div className="grid gap-4 md:grid-cols-2">
          {filteredPos.map((item) => {
            const mastered = masteredSet.has(item.id)
            return (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-2xl border border-[#e6e1d8] bg-white p-5 shadow-xs"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="text-base font-semibold text-[#2b4c65]">{item.name}</h2>
                    <button
                      type="button"
                      onClick={() => toggleMastered(item.id)}
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors ${
                        mastered
                          ? 'border-[#2f6846]/30 bg-[#eef5ef] text-[#2f6846]'
                          : 'border-[#e6e1d8] bg-white text-[#6b6863] hover:text-[#2b2b2b]'
                      }`}
                    >
                      {mastered ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : (
                        <Circle className="h-3 w-3" />
                      )}
                      {mastered ? '已掌握' : '標記掌握'}
                    </button>
                  </div>

                  <p className="mt-2 text-sm text-[#2b2b2b]">{item.definition}</p>

                  <div className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-[#e6e1d8] bg-[#fcfbf8] px-3 py-2">
                    <span className="font-mono text-xs font-medium text-[#2b4c65]">
                      {item.examples}
                    </span>
                    <button
                      type="button"
                      onClick={() => speakEnglish(item.examples)}
                      className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#e6e1d8] bg-white text-[#2b4c65] hover:bg-[#edf2f6]"
                      title="朗讀範例單字"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {item.note && (
                  <p className="mt-3 text-xs text-[#6b6863]">備註：{item.note}</p>
                )}
              </article>
            )
          })}
        </div>
      )}

      {/* Interactive Quiz */}
      {subTab === 'quiz' && (
        <section className="rounded-2xl border border-[#e6e1d8] bg-white p-6 shadow-xs">
          {quizFinished ? (
            <div className="py-6 text-center">
              <div className="text-sm font-medium text-[#6b6863]">隨堂測驗完成</div>
              <div className="mt-2 text-4xl font-bold text-[#2b4c65]">
                {quizScore} / {quizQuestions.length}
              </div>
              <p className="mt-2 text-sm text-[#6b6863]">
                答對率 {quizQuestions.length > 0 ? Math.round((quizScore / quizQuestions.length) * 100) : 0}%
              </p>
              <button
                type="button"
                onClick={startNewQuiz}
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-[#2b4c65] px-4 py-2 text-sm font-medium text-white hover:bg-[#233f54]"
              >
                <RefreshCw className="h-4 w-4" />
                再測一輪（隨機 10 題）
              </button>
            </div>
          ) : currentQuestion ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between text-xs text-[#6b6863]">
                <span>
                  第 {quizIndex + 1} / {quizQuestions.length} 題 ·{' '}
                  {currentQuestion.kind === 'grammar' ? '文法判別' : '詞性判別'}
                </span>
                <span>目前得分：{quizScore}</span>
              </div>

              <div className="rounded-xl border border-[#e6e1d8] bg-[#faf8f5] p-4">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-base font-semibold text-[#2b2b2b]">
                    {currentQuestion.prompt}
                  </p>
                  {currentQuestion.kind === 'grammar' && (
                    <button
                      type="button"
                      onClick={() => speakEnglish(currentQuestion.prompt)}
                      className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#e6e1d8] bg-white text-[#2b4c65] hover:bg-[#edf2f6]"
                      title="朗讀題目例句"
                    >
                      <Volume2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
                <p className="mt-1.5 text-xs text-[#6b6863]">{currentQuestion.subPrompt}</p>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-2">
                {currentQuestion.options.map((opt) => {
                  const isPicked = selectedOption === opt
                  const isCorrect = opt === currentQuestion.answer
                  let style =
                    'border-[#e6e1d8] bg-white text-[#2b2b2b] hover:border-[#2b4c65] hover:bg-[#edf2f6]/50'
                  if (selectedOption !== null) {
                    if (isCorrect) {
                      style = 'border-[#2f6846] bg-[#eef5ef] text-[#2f6846] font-semibold'
                    } else if (isPicked) {
                      style = 'border-[#c84b31] bg-[#fbefec] text-[#c84b31]'
                    } else {
                      style = 'border-[#e6e1d8] bg-[#faf8f5] text-[#8c8881]'
                    }
                  }
                  return (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => handleSelectOption(opt)}
                      disabled={selectedOption !== null}
                      className={`rounded-xl border px-4 py-3 text-left text-sm transition-colors ${style}`}
                    >
                      {opt}
                    </button>
                  )
                })}
              </div>

              {selectedOption !== null && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e6e1d8] bg-[#faf8f5] px-4 py-3">
                  <p className="text-xs text-[#2b2b2b]">{currentQuestion.explanation}</p>
                  <button
                    type="button"
                    onClick={handleNextQuestion}
                    className="rounded-lg bg-[#2b4c65] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#233f54]"
                  >
                    {quizIndex + 1 >= quizQuestions.length ? '查看成績' : '下一題'}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="py-8 text-center text-sm text-[#6b6863]">載入測驗中...</div>
          )}
        </section>
      )}
    </div>
  )
}
