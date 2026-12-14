import React, { useEffect, useState } from 'react'
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Play,
  RotateCcw,
} from 'lucide-react'
import { CATEGORY_LABELS, JLPT_LEVELS } from '../constants/jlptLabels'
import type {
  ExamConfig,
  ExamResult,
  JLPTLevel,
  JLPTQuestion,
  QuestionCategory,
} from '../types/jlpt'
import { QuestionCard } from './QuestionCard'

interface ExamViewProps {
  questions: JLPTQuestion[]
  bookmarkIds: string[]
  onToggleBookmark: (questionId: string) => void
  onCompleteExam: (result: ExamResult) => void
}

type ExamPhase = 'setup' | 'running' | 'result'

export const ExamView: React.FC<ExamViewProps> = ({
  questions,
  bookmarkIds,
  onToggleBookmark,
  onCompleteExam,
}) => {
  const [phase, setPhase] = useState<ExamPhase>('setup')
  const [selectedLevels, setSelectedLevels] = useState<JLPTLevel[]>([...JLPT_LEVELS])
  const [selectedCategories, setSelectedCategories] = useState<QuestionCategory[]>([
    'vocab',
    'grammar',
    'reading',
  ])
  const [questionCount, setQuestionCount] = useState(10)
  const [durationMinutes, setDurationMinutes] = useState(10)

  const [examQuestions, setExamQuestions] = useState<JLPTQuestion[]>([])
  const [userAnswers, setUserAnswers] = useState<(number | null)[]>([])
  const [currentIdx, setCurrentIdx] = useState(0)
  const [remainingSeconds, setRemainingSeconds] = useState(0)
  const [latestResult, setLatestResult] = useState<ExamResult | null>(null)

  const availablePool = questions.filter(
    (q) => selectedLevels.includes(q.level) && selectedCategories.includes(q.category),
  )

  const toggleLevel = (lvl: JLPTLevel) => {
    setSelectedLevels((prev) =>
      prev.includes(lvl) ? prev.filter((item) => item !== lvl) : [...prev, lvl],
    )
  }

  const toggleCategory = (cat: QuestionCategory) => {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((item) => item !== cat) : [...prev, cat],
    )
  }

  const startExam = () => {
    if (availablePool.length === 0) return
    const shuffled = [...availablePool].sort(() => Math.random() - 0.5)
    const picked = shuffled.slice(0, Math.min(questionCount, shuffled.length))
    setExamQuestions(picked)
    setUserAnswers(new Array(picked.length).fill(null))
    setCurrentIdx(0)
    setRemainingSeconds(durationMinutes * 60)
    setPhase('running')
  }

  const finishExam = () => {
    const config: ExamConfig = {
      levels: selectedLevels,
      categories: selectedCategories,
      questionCount: examQuestions.length,
      durationMinutes,
    }
    const elapsedSeconds = Math.max(0, durationMinutes * 60 - remainingSeconds)
    const result: ExamResult = {
      id: `exam-${Date.now()}`,
      timestamp: Date.now(),
      config,
      questions: examQuestions,
      userAnswers,
      elapsedSeconds,
    }
    setLatestResult(result)
    setPhase('result')
    onCompleteExam(result)
  }

  useEffect(() => {
    if (phase !== 'running') return
    const timer = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          window.clearInterval(timer)
          return 0
        }
        return prev - 1
      })
    }, 1000)
    return () => window.clearInterval(timer)
  }, [phase])

  useEffect(() => {
    if (phase === 'running' && remainingSeconds === 0 && examQuestions.length > 0) {
      finishExam()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [remainingSeconds, phase])

  const formatTime = (sec: number) => {
    const m = Math.floor(sec / 60)
    const s = sec % 60
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  }

  if (phase === 'setup') {
    return (
      <div className="mx-auto max-w-2xl rounded-xl border border-[#e6e1d8] bg-white p-6 sm:p-8">
        <p className="font-jp-serif text-xs tracking-[0.2em] text-[#6b6863]">
          模擬試験
        </p>
        <h2 className="mt-1 text-2xl font-semibold text-[#2b2b2b]">
          設定模擬測驗
        </h2>
        <p className="mt-1 text-sm text-[#6b6863]">
          測驗期間將隱藏答案解析並啟動倒數計時，交卷後統一結算分數與錯題分析。
        </p>

        <div className="mt-6 space-y-6">
          {/* Levels */}
          <div>
            <label className="mb-2 block text-xs font-medium text-[#6b6863]">
              測驗級別（可複選）
            </label>
            <div className="flex flex-wrap gap-2">
              {JLPT_LEVELS.map((lvl) => {
                const active = selectedLevels.includes(lvl)
                return (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => toggleLevel(lvl)}
                    className={`rounded-lg border px-4 py-2 text-sm font-medium transition-colors ${
                      active
                        ? 'border-[#2b4c65] bg-[#2b4c65] text-white'
                        : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                    }`}
                  >
                    {lvl}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Categories */}
          <div>
            <label className="mb-2 block text-xs font-medium text-[#6b6863]">
              測驗科目（可複選）
            </label>
            <div className="flex flex-wrap gap-2">
              {(['vocab', 'grammar', 'reading'] as QuestionCategory[]).map((cat) => {
                const active = selectedCategories.includes(cat)
                return (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => toggleCategory(cat)}
                    className={`rounded-lg border px-4 py-2 text-sm font-medium transition-colors ${
                      active
                        ? 'border-[#2b2b2b] bg-[#2b2b2b] text-white'
                        : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                    }`}
                  >
                    {CATEGORY_LABELS[cat]}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Count & Duration */}
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-2 block text-xs font-medium text-[#6b6863]">
                題數（目前符合條件：{availablePool.length} 題）
              </label>
              <div className="flex gap-2">
                {[5, 10, 15, 25].map((cnt) => (
                  <button
                    key={cnt}
                    type="button"
                    onClick={() => setQuestionCount(cnt)}
                    className={`flex-1 rounded-lg border py-2 text-sm font-medium transition-colors ${
                      questionCount === cnt
                        ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                        : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863]'
                    }`}
                  >
                    {cnt} 題
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-2 block text-xs font-medium text-[#6b6863]">
                作答時間限制
              </label>
              <div className="flex gap-2">
                {[5, 10, 15, 25].map((min) => (
                  <button
                    key={min}
                    type="button"
                    onClick={() => setDurationMinutes(min)}
                    className={`flex-1 rounded-lg border py-2 text-sm font-medium transition-colors ${
                      durationMinutes === min
                        ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                        : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863]'
                    }`}
                  >
                    {min} 分
                  </button>
                ))}
              </div>
            </div>
          </div>

          {availablePool.length === 0 && (
            <p className="rounded-lg border border-[#c84b31]/30 bg-[#fbefec] px-3.5 py-2 text-xs text-[#c84b31]">
              目前條件下沒有題目，請至少選擇一個測驗級別與一個測驗科目。
            </p>
          )}

          <button
            type="button"
            disabled={availablePool.length === 0}
            onClick={startExam}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#2b4c65] py-3 text-sm font-medium text-white transition-colors hover:bg-[#20394d] disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Play className="h-4 w-4" />
            開始測驗（實際出題 {Math.min(questionCount, availablePool.length)} 題）
          </button>
        </div>
      </div>
    )
  }

  if (phase === 'running') {
    const q = examQuestions[currentIdx]
    const answeredCount = userAnswers.filter((a) => a !== null).length
    const isLowTime = remainingSeconds <= 60

    return (
      <div className="space-y-6">
        {/* Top Exam Status Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#e6e1d8] bg-white px-5 py-3.5">
          <div className="flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1 text-sm font-semibold tabular-nums ${
                isLowTime
                  ? 'bg-[#fbefec] text-[#c84b31]'
                  : 'bg-[#faf8f5] text-[#2b2b2b]'
              }`}
            >
              <Clock className="h-4 w-4" />
              {formatTime(remainingSeconds)}
            </span>
            <span className="text-xs text-[#6b6863]">
              已作答 {answeredCount} / {examQuestions.length} 題
            </span>
          </div>

          <button
            type="button"
            onClick={finishExam}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#4a7c59] px-4 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#3d684a]"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            提前交卷
          </button>
        </div>

        {/* Question Navigator */}
        <div className="flex flex-wrap gap-1.5">
          {examQuestions.map((item, i) => {
            const isCurrent = i === currentIdx
            const isAnswered = userAnswers[i] !== null
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setCurrentIdx(i)}
                className={`h-8 w-8 rounded-lg text-xs font-medium transition-colors ${
                  isCurrent
                    ? 'bg-[#2b4c65] text-white'
                    : isAnswered
                      ? 'bg-[#edf2f6] text-[#2b4c65] ring-1 ring-[#2b4c65]/30'
                      : 'border border-[#e6e1d8] bg-white text-[#6b6863]'
                }`}
              >
                {i + 1}
              </button>
            )
          })}
        </div>

        {q && (
          <QuestionCard
            question={q}
            selectedIndex={userAnswers[currentIdx] ?? null}
            onSelect={(optIdx) => {
              setUserAnswers((prev) => {
                const next = [...prev]
                next[currentIdx] = optIdx
                return next
              })
            }}
            showResult={false}
            isBookmarked={bookmarkIds.includes(q.id)}
            onToggleBookmark={onToggleBookmark}
            questionNumber={currentIdx + 1}
            totalQuestions={examQuestions.length}
          />
        )}

        <div className="flex items-center justify-between">
          <button
            type="button"
            disabled={currentIdx === 0}
            onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
            className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-white px-4 py-2 text-sm font-medium text-[#2b2b2b] disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" />
            上一題
          </button>

          {currentIdx < examQuestions.length - 1 ? (
            <button
              type="button"
              onClick={() => setCurrentIdx((i) => i + 1)}
              className="inline-flex items-center gap-1 rounded-lg bg-[#2b4c65] px-5 py-2 text-sm font-medium text-white hover:bg-[#20394d]"
            >
              下一題
              <ChevronRight className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={finishExam}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#4a7c59] px-5 py-2 text-sm font-medium text-white hover:bg-[#3d684a]"
            >
              <CheckCircle2 className="h-4 w-4" />
              提交試卷
            </button>
          )}
        </div>
      </div>
    )
  }

  // Result Phase
  if (!latestResult) return null

  const total = latestResult.questions.length
  const correctCount = latestResult.questions.filter(
    (q, idx) => latestResult.userAnswers[idx] === q.answerIndex,
  ).length

  // JLPT-style scaled scoring:
  // 言語知識 (vocab + grammar) -> 120 pts (threshold 38 pts)
  // 讀解 (reading) -> 60 pts (threshold 19 pts)
  const langItems = latestResult.questions
    .map((q, idx) => ({ q, ans: latestResult.userAnswers[idx] }))
    .filter((item) => item.q.category === 'vocab' || item.q.category === 'grammar')
  const readItems = latestResult.questions
    .map((q, idx) => ({ q, ans: latestResult.userAnswers[idx] }))
    .filter((item) => item.q.category === 'reading')

  const hasLang = langItems.length > 0
  const hasRead = readItems.length > 0

  const langCorrect = langItems.filter((i) => i.ans === i.q.answerIndex).length
  const readCorrect = readItems.filter((i) => i.ans === i.q.answerIndex).length

  const langScore = hasLang ? Math.round((langCorrect / langItems.length) * 120) : 0
  const readScore = hasRead ? Math.round((readCorrect / readItems.length) * 60) : 0

  const maxScaledScore = (hasLang ? 120 : 0) + (hasRead ? 60 : 0)
  const totalScaledScore = langScore + readScore
  const passThreshold = maxScaledScore === 180 ? 95 : Math.round(maxScaledScore * 0.55)

  const langPassed = !hasLang || langScore >= 38
  const readPassed = !hasRead || readScore >= 19
  const passed = totalScaledScore >= passThreshold && langPassed && readPassed

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-[#e6e1d8] bg-white p-6 sm:p-8">
        <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-center">
          <div>
            <span
              className={`inline-block rounded-md px-2.5 py-0.5 text-xs font-semibold ${
                passed
                  ? 'bg-[#eef5f0] text-[#4a7c59]'
                  : 'bg-[#fbefec] text-[#c84b31]'
              }`}
            >
              {passed
                ? `合格目安達成（總分達 ${passThreshold} 分且各科達基準點）`
                : !langPassed || !readPassed
                  ? '未達分科基準點（基準点未達成）'
                  : `再接再厲（未達總分門檻 ${passThreshold} 分）`}
            </span>
            <h2 className="mt-2 text-3xl font-semibold text-[#2b2b2b]">
              {totalScaledScore} / {maxScaledScore} 分{' '}
              <span className="text-base font-normal text-[#6b6863]">
                （答對 {correctCount} / {total} 題）
              </span>
            </h2>
            <p className="mt-1 text-xs text-[#6b6863]">
              用時 {formatTime(latestResult.elapsedSeconds)} ・ 採 JLPT 擬真分科換算制（言語知識 120 分／讀解 60 分）
            </p>
          </div>

          <button
            type="button"
            onClick={() => setPhase('setup')}
            className="inline-flex items-center gap-2 rounded-lg bg-[#2b4c65] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#20394d]"
          >
            <RotateCcw className="h-4 w-4" />
            再測驗一次
          </button>
        </div>

        {/* JLPT Section & Category Breakdown */}
        <div className="mt-6 grid gap-3 border-t border-[#f2efe9] pt-5 sm:grid-cols-2 lg:grid-cols-4">
          {hasLang && (
            <div className="rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-3.5">
              <div className="flex items-center justify-between text-xs text-[#6b6863]">
                <span>言語知識（語彙・文法）</span>
                <span className={langPassed ? 'text-[#4a7c59]' : 'text-[#c84b31]'}>
                  門檻 38
                </span>
              </div>
              <p className="mt-1 text-lg font-semibold text-[#2b2b2b]">
                {langScore} / 120 分
              </p>
            </div>
          )}

          {hasRead && (
            <div className="rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-3.5">
              <div className="flex items-center justify-between text-xs text-[#6b6863]">
                <span>讀解</span>
                <span className={readPassed ? 'text-[#4a7c59]' : 'text-[#c84b31]'}>
                  門檻 19
                </span>
              </div>
              <p className="mt-1 text-lg font-semibold text-[#2b2b2b]">
                {readScore} / 60 分
              </p>
            </div>
          )}

          {(['vocab', 'grammar', 'reading'] as QuestionCategory[]).map((cat) => {
            const catItems = latestResult.questions
              .map((q, idx) => ({ q, ans: latestResult.userAnswers[idx] }))
              .filter((item) => item.q.category === cat)
            if (catItems.length === 0) return null
            const catCorrect = catItems.filter(
              (item) => item.ans === item.q.answerIndex,
            ).length
            return (
              <div
                key={cat}
                className="rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-3.5"
              >
                <p className="text-xs text-[#6b6863]">{CATEGORY_LABELS[cat]}答對數</p>
                <p className="mt-1 text-lg font-semibold text-[#2b2b2b]">
                  {catCorrect} / {catItems.length} 題
                </p>
              </div>
            )
          })}
        </div>
      </section>

      {/* Detailed Review */}
      <section className="space-y-4">
        <h3 className="text-base font-semibold text-[#2b2b2b]">試題詳解檢視</h3>
        {latestResult.questions.map((q, idx) => (
          <QuestionCard
            key={q.id}
            question={q}
            selectedIndex={latestResult.userAnswers[idx] ?? null}
            onSelect={() => {}}
            showResult={true}
            isBookmarked={bookmarkIds.includes(q.id)}
            onToggleBookmark={onToggleBookmark}
            questionNumber={idx + 1}
            totalQuestions={total}
          />
        ))}
      </section>
    </div>
  )
}
