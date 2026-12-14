import React, { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, Headphones, RotateCcw, Shuffle, Trash2 } from 'lucide-react'
import { CATEGORY_LABELS, JLPT_LEVELS, SUBTYPE_LABELS } from '../constants/jlptLabels'
import type { JLPTLevel, JLPTQuestion, QuestionCategory, QuestionSubtype } from '../types/jlpt'
import { seededShuffle } from '../utils/shuffle'
import { containsJapanese, speakJapanese, type SpeakOptions } from '../utils/speech'
import { loadPracticeProgress, savePracticeProgress } from '../utils/storage'
import { QuestionCard } from './QuestionCard'

export type PracticeSourceFilter = 'all' | 'wrong' | 'bookmark'

interface PracticeViewProps {
  questions: JLPTQuestion[]
  wrongIds: string[]
  wrongStreaks: Record<string, number>
  bookmarkIds: string[]
  initialLevel?: JLPTLevel | 'ALL'
  initialSource?: PracticeSourceFilter
  selectionVersion: number
  speechRate: number
  onChangeSpeechRate: (rate: number) => void
  speakOptions?: SpeakOptions
  autoSpeakPrompt?: boolean
  autoSpeakAnswer?: boolean
  showOptionAudio?: boolean
  showShortcutHints?: boolean
  onAnswer: (question: JLPTQuestion, isCorrect: boolean) => void
  onToggleBookmark: (questionId: string) => void
  onRemoveWrongId: (questionId: string) => void
}

export const PracticeView: React.FC<PracticeViewProps> = ({
  questions,
  wrongIds,
  wrongStreaks,
  bookmarkIds,
  initialLevel = 'ALL',
  initialSource = 'all',
  selectionVersion,
  speechRate,
  onChangeSpeechRate,
  speakOptions,
  autoSpeakPrompt = false,
  autoSpeakAnswer = false,
  showOptionAudio = true,
  showShortcutHints = true,
  onAnswer,
  onToggleBookmark,
  onRemoveWrongId,
}) => {
  const saved = useMemo(() => loadPracticeProgress(), [])

  const [selectedLevel, setSelectedLevel] = useState<JLPTLevel | 'ALL'>(
    saved?.level ?? initialLevel,
  )
  const [selectedCategory, setSelectedCategory] = useState<QuestionCategory | 'ALL'>(
    saved?.category ?? 'ALL',
  )
  const [selectedSubtype, setSelectedSubtype] = useState<QuestionSubtype | 'ALL'>('ALL')
  const [sourceFilter, setSourceFilter] = useState<PracticeSourceFilter>(
    saved?.source ?? initialSource,
  )
  const [listeningMode, setListeningMode] = useState<boolean>(
    saved?.listeningMode ?? false,
  )
  const [shuffleSeed, setShuffleSeed] = useState(0)
  const [currentIndex, setCurrentIndex] = useState<number>(saved?.currentIndex ?? 0)
  const [answers, setAnswers] = useState<Record<string, number>>(saved?.answers ?? {})

  // Apply explicit navigation requests from Dashboard or Notebook
  useEffect(() => {
    if (selectionVersion === 0) return
    setSelectedLevel(initialLevel)
    setSourceFilter(initialSource)
    setCurrentIndex(0)
  }, [selectionVersion, initialLevel, initialSource])

  // Persist practice progress across tab switches and reloads
  useEffect(() => {
    savePracticeProgress({
      level: selectedLevel,
      category: selectedCategory,
      source: sourceFilter,
      currentIndex,
      listeningMode,
      answers,
    })
  }, [selectedLevel, selectedCategory, sourceFilter, currentIndex, listeningMode, answers])

  const filteredQuestions = useMemo(() => {
    let list = questions.filter((q) => {
      if (selectedLevel !== 'ALL' && q.level !== selectedLevel) return false
      if (selectedCategory !== 'ALL' && q.category !== selectedCategory) return false
      if (selectedSubtype !== 'ALL' && q.subtype !== selectedSubtype) return false
      if (sourceFilter === 'wrong' && !wrongIds.includes(q.id)) return false
      if (sourceFilter === 'bookmark' && !bookmarkIds.includes(q.id)) return false
      return true
    })

    return shuffleSeed > 0 ? seededShuffle(list, shuffleSeed) : list
  }, [
    questions,
    selectedLevel,
    selectedCategory,
    selectedSubtype,
    sourceFilter,
    wrongIds,
    bookmarkIds,
    shuffleSeed,
  ])

  const safeIndex = Math.min(currentIndex, Math.max(0, filteredQuestions.length - 1))
  const currentQuestion = filteredQuestions[safeIndex]
  const selectedAnswer = currentQuestion ? (answers[currentQuestion.id] ?? null) : null
  const hasAnswered = selectedAnswer !== null

  const handleSelectOption = (optionIdx: number) => {
    if (!currentQuestion || hasAnswered) return
    setAnswers((prev) => ({ ...prev, [currentQuestion.id]: optionIdx }))
    onAnswer(currentQuestion, optionIdx === currentQuestion.answerIndex)
    if (autoSpeakAnswer) {
      const answerText = currentQuestion.options[currentQuestion.answerIndex]
      if (containsJapanese(answerText)) {
        speakJapanese(answerText, speechRate, speakOptions)
      } else {
        speakJapanese(currentQuestion.audioText, speechRate, speakOptions)
      }
    }
  }

  // Auto-speak when moving to a new question
  useEffect(() => {
    if (!autoSpeakPrompt || !currentQuestion) return
    speakJapanese(currentQuestion.audioText, speechRate, speakOptions)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentQuestion?.id, autoSpeakPrompt])

  const handleResetFilters = (
    nextLevel: JLPTLevel | 'ALL',
    nextCat: QuestionCategory | 'ALL',
    nextSource: PracticeSourceFilter,
    nextSubtype: QuestionSubtype | 'ALL' = selectedSubtype,
  ) => {
    setSelectedLevel(nextLevel)
    setSelectedCategory(nextCat)
    setSelectedSubtype(nextSubtype)
    setSourceFilter(nextSource)
    setCurrentIndex(0)
  }

  // Keyboard shortcuts: 1-4 to answer (non-star), Left/Right arrows to navigate
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!currentQuestion) return
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return
      }
      if (
        !hasAnswered &&
        currentQuestion.subtype !== 'star-reorder' &&
        ['1', '2', '3', '4'].includes(e.key)
      ) {
        handleSelectOption(Number(e.key) - 1)
      } else if (e.key === 'ArrowRight' && safeIndex < filteredQuestions.length - 1) {
        setCurrentIndex((i) => i + 1)
      } else if (e.key === 'ArrowLeft' && safeIndex > 0) {
        setCurrentIndex((i) => i - 1)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  })

  return (
    <div className="space-y-6">
      {/* Filter Bar */}
      <div className="rounded-xl border border-[#e6e1d8] bg-white p-4 sm:p-5">
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Level pills */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-xs font-medium text-[#6b6863]">級別</span>
              <button
                type="button"
                onClick={() => handleResetFilters('ALL', selectedCategory, sourceFilter)}
                className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                  selectedLevel === 'ALL'
                    ? 'bg-[#2b4c65] text-white'
                    : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
              >
                全部
              </button>
              {JLPT_LEVELS.map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => handleResetFilters(lvl, selectedCategory, sourceFilter)}
                  className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                    selectedLevel === lvl
                      ? 'bg-[#2b4c65] text-white'
                      : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                  }`}
                >
                  {lvl}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setListeningMode((m) => !m)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                  listeningMode
                    ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                    : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
                title="隱藏題幹原文，先聽日語語音再作答"
              >
                <Headphones className="h-3.5 w-3.5" />
                聽解模式 {listeningMode ? '開' : '關'}
              </button>

              <button
                type="button"
                onClick={() => {
                  setShuffleSeed((s) => s + 1)
                  setAnswers({})
                  setCurrentIndex(0)
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-1.5 text-xs font-medium text-[#2b2b2b] transition-colors hover:border-[#2b4c65]/40"
              >
                <Shuffle className="h-3.5 w-3.5 text-[#2b4c65]" />
                洗牌重練
              </button>

              {Object.keys(answers).length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    setAnswers({})
                    setCurrentIndex(0)
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-2.5 py-1.5 text-xs text-[#6b6863] hover:text-[#2b2b2b]"
                  title="清空本輪作答紀錄"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  重置作答
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#f2efe9] pt-3">
            {/* Category pills */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-xs font-medium text-[#6b6863]">題型</span>
              <button
                type="button"
                onClick={() => handleResetFilters(selectedLevel, 'ALL', sourceFilter)}
                className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                  selectedCategory === 'ALL'
                    ? 'bg-[#2b2b2b] text-white'
                    : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
              >
                全部
              </button>
              {(['vocab', 'grammar', 'reading'] as QuestionCategory[]).map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => handleResetFilters(selectedLevel, cat, sourceFilter)}
                  className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                    selectedCategory === cat
                      ? 'bg-[#2b2b2b] text-white'
                      : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                  }`}
                >
                  {CATEGORY_LABELS[cat]}
                </button>
              ))}
            </div>

            {/* Source filter */}
            <div className="flex flex-wrap items-center gap-1.5">
              {(
                [
                  { id: 'all', label: '全部題庫' },
                  { id: 'wrong', label: `錯題 (${wrongIds.length})` },
                  { id: 'bookmark', label: `收藏 (${bookmarkIds.length})` },
                ] as const
              ).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() =>
                    handleResetFilters(selectedLevel, selectedCategory, item.id)
                  }
                  className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                    sourceFilter === item.id
                      ? 'bg-[#edf2f6] text-[#2b4c65] ring-1 ring-[#2b4c65]/30'
                      : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {/* Subtype filter */}
          <div className="flex flex-wrap items-center gap-1.5 border-t border-[#f2efe9] pt-3">
            <span className="mr-1 text-xs font-medium text-[#6b6863]">細項</span>
            <button
              type="button"
              onClick={() =>
                handleResetFilters(selectedLevel, selectedCategory, sourceFilter, 'ALL')
              }
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                selectedSubtype === 'ALL'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              全題型
            </button>
            {(
              [
                'kanji-reading',
                'kanji-writing',
                'vocab-context',
                'synonym',
                'vocab-usage',
                'grammar-choice',
                'star-reorder',
                'reading-short',
              ] as QuestionSubtype[]
            ).map((sub) => (
              <button
                key={sub}
                type="button"
                onClick={() =>
                  handleResetFilters(selectedLevel, selectedCategory, sourceFilter, sub)
                }
                className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                  selectedSubtype === sub
                    ? 'bg-[#2b4c65] text-white'
                    : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
              >
                {SUBTYPE_LABELS[sub]}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Question Area */}
      {currentQuestion ? (
        <>
          <QuestionCard
            question={currentQuestion}
            selectedIndex={selectedAnswer}
            onSelect={handleSelectOption}
            showResult={hasAnswered}
            isBookmarked={bookmarkIds.includes(currentQuestion.id)}
            onToggleBookmark={onToggleBookmark}
            questionNumber={safeIndex + 1}
            totalQuestions={filteredQuestions.length}
            listeningMode={listeningMode}
            speechRate={speechRate}
            onChangeSpeechRate={onChangeSpeechRate}
            speakOptions={speakOptions}
            showOptionAudio={showOptionAudio}
            wrongStreak={
              wrongIds.includes(currentQuestion.id)
                ? (wrongStreaks[currentQuestion.id] ?? 0)
                : undefined
            }
          />

          {/* Footer Navigation */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={safeIndex === 0}
                onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-white px-4 py-2 text-sm font-medium text-[#2b2b2b] transition-colors hover:bg-[#faf8f5] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ChevronLeft className="h-4 w-4" />
                上一題
              </button>

              {hasAnswered &&
                selectedAnswer === currentQuestion.answerIndex &&
                wrongIds.includes(currentQuestion.id) && (
                  <button
                    type="button"
                    onClick={() => onRemoveWrongId(currentQuestion.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#4a7c59]/40 bg-[#eef5f0] px-3.5 py-2 text-xs font-medium text-[#4a7c59] transition-colors hover:bg-[#4a7c59] hover:text-white"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    立即移出錯題本
                  </button>
                )}
            </div>

            {showShortcutHints && (
              <span className="hidden text-xs text-[#6b6863] sm:inline">
                快捷鍵：數字 1–4 作答、← / → 切換題目
              </span>
            )}

            <button
              type="button"
              disabled={safeIndex >= filteredQuestions.length - 1}
              onClick={() =>
                setCurrentIndex((i) => Math.min(filteredQuestions.length - 1, i + 1))
              }
              className="inline-flex items-center gap-1 rounded-lg bg-[#2b4c65] px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-[#20394d] disabled:cursor-not-allowed disabled:opacity-40"
            >
              下一題
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </>
      ) : (
        <div className="rounded-xl border border-dashed border-[#e6e1d8] bg-white p-12 text-center">
          <p className="text-base font-medium text-[#2b2b2b]">
            目前篩選條件下沒有題目
          </p>
          <p className="mt-1 text-sm text-[#6b6863]">
            請嘗試調整級別、題型或切換回「全部題庫」。
          </p>
        </div>
      )}
    </div>
  )
}
