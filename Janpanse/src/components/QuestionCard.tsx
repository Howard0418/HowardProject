import React, { useEffect, useState } from 'react'
import { Bookmark, CheckCircle2, Headphones, RotateCcw, Volume2, XCircle } from 'lucide-react'
import { CATEGORY_LABELS, SUBTYPE_LABELS } from '../constants/jlptLabels'
import type { JLPTQuestion } from '../types/jlpt'
import { containsJapanese, speakJapanese, type SpeakOptions } from '../utils/speech'
import { RubyText } from './RubyText'

interface QuestionCardProps {
  question: JLPTQuestion
  selectedIndex: number | null
  onSelect: (index: number) => void
  /** When true, highlights correct/incorrect answers and displays explanation */
  showResult: boolean
  isBookmarked: boolean
  onToggleBookmark: (questionId: string) => void
  questionNumber?: number
  totalQuestions?: number
  listeningMode?: boolean
  speechRate?: number
  onChangeSpeechRate?: (rate: number) => void
  speakOptions?: SpeakOptions
  showOptionAudio?: boolean
  wrongStreak?: number
}

const SPEECH_RATES = [0.75, 0.92, 1.15] as const

export const QuestionCard: React.FC<QuestionCardProps> = ({
  question,
  selectedIndex,
  onSelect,
  showResult,
  isBookmarked,
  onToggleBookmark,
  questionNumber,
  totalQuestions,
  listeningMode = false,
  speechRate = 0.92,
  onChangeSpeechRate,
  speakOptions,
  showOptionAudio = true,
  wrongStreak,
}) => {
  const isCorrect = selectedIndex === question.answerIndex
  const isStarQuestion = question.subtype === 'star-reorder'

  // Interactive 4-slot state for star-reorder questions
  const [slots, setSlots] = useState<(number | null)[]>([null, null, null, null])
  const [speechNotice, setSpeechNotice] = useState<string | null>(null)

  useEffect(() => {
    setSlots([null, null, null, null])
    setSpeechNotice(null)
  }, [question.id])

  const handleSpeak = (text = question.audioText) => {
    setSpeechNotice(null)
    speakJapanese(text, speechRate, {
      ...speakOptions,
      onError: (reason) => {
        setSpeechNotice(
          reason === 'no-ja-voice'
            ? '目前系統／瀏覽器未偵測到日語語音包（因此無法用日語朗讀）。建議改用 Microsoft Edge（內建日語自然語音），或在「設定與開關」啟用本機 VOICEVOX。'
            : '目前瀏覽器不支援語音朗讀功能。',
        )
      },
    })
  }

  const handleStarOptionClick = (optIdx: number) => {
    if (showResult) return
    const existingSlot = slots.indexOf(optIdx)
    if (existingSlot !== -1) {
      // Remove from slot
      setSlots((prev) => prev.map((v, i) => (i === existingSlot ? null : v)))
      return
    }
    const firstEmpty = slots.indexOf(null)
    if (firstEmpty !== -1) {
      setSlots((prev) => prev.map((v, i) => (i === firstEmpty ? optIdx : v)))
    }
  }

  const handleClearSlot = (slotIdx: number) => {
    if (showResult) return
    setSlots((prev) => prev.map((v, i) => (i === slotIdx ? null : v)))
  }

  const starSlotValue = slots[2]

  const cycleSpeechRate = () => {
    if (!onChangeSpeechRate) return
    const idx = SPEECH_RATES.indexOf(speechRate as (typeof SPEECH_RATES)[number])
    const next = SPEECH_RATES[(idx + 1) % SPEECH_RATES.length]
    onChangeSpeechRate(next)
  }

  const rateLabel =
    speechRate <= 0.8 ? '0.75x' : speechRate >= 1.1 ? '1.15x' : '1.0x'

  const hideTextForListening =
    (listeningMode || question.subtype === 'listening-comprehension') && !showResult

  return (
    <div className="rounded-xl border border-[#e6e1d8] bg-white p-6 shadow-[0_2px_12px_rgba(43,43,43,0.03)] sm:p-8">
      {/* Header Meta */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-[#f2efe9] pb-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-[#2b4c65] px-2.5 py-0.5 text-xs font-medium tracking-wider text-white">
            {question.level}
          </span>
          <span className="rounded-md bg-[#f2efe9] px-2.5 py-0.5 text-xs font-medium text-[#2b2b2b]">
            {CATEGORY_LABELS[question.category]}
          </span>
          <span className="text-xs text-[#6b6863]">
            {SUBTYPE_LABELS[question.subtype]}
          </span>
          {questionNumber !== undefined && totalQuestions !== undefined && (
            <span className="ml-1 text-xs text-[#6b6863]">
              ・ 第 {questionNumber} / {totalQuestions} 題
            </span>
          )}
          {wrongStreak !== undefined && wrongStreak > 0 && (
            <span className="rounded bg-[#eef5f0] px-2 py-0.5 text-[11px] font-medium text-[#4a7c59]">
              複習連續答對 {wrongStreak}/2
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {onChangeSpeechRate && (
            <button
              type="button"
              onClick={cycleSpeechRate}
              className="rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-2.5 py-1.5 text-xs font-medium text-[#6b6863] transition-colors hover:text-[#2b2b2b]"
              title="切換語音朗讀速度"
            >
              {rateLabel}
            </button>
          )}

          <button
            type="button"
            onClick={() => handleSpeak()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-1.5 text-xs font-medium text-[#2b2b2b] transition-colors hover:border-[#2b4c65]/40 hover:bg-[#edf2f6]"
            title="朗讀日語題目"
          >
            <Volume2 className="h-3.5 w-3.5 text-[#2b4c65]" />
            發音
          </button>

          <button
            type="button"
            onClick={() => onToggleBookmark(question.id)}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
              isBookmarked
                ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
            }`}
            title={isBookmarked ? '取消收藏' : '加入收藏'}
          >
            <Bookmark
              className={`h-3.5 w-3.5 ${isBookmarked ? 'fill-[#2b4c65]' : ''}`}
            />
            {isBookmarked ? '已收藏' : '收藏'}
          </button>
        </div>
      </div>

      {/* Speech Notice */}
      {speechNotice && (
        <div className="mb-5 rounded-lg border border-[#c84b31]/30 bg-[#fbefec] px-4 py-2.5 text-xs leading-relaxed text-[#c84b31]">
          {speechNotice}
        </div>
      )}

      {/* Listening Mode Banner */}
      {hideTextForListening ? (
        <div className="mb-6 flex flex-col items-center justify-center rounded-xl border border-dashed border-[#2b4c65]/40 bg-[#edf2f6]/50 px-6 py-8 text-center">
          <Headphones className="mb-3 h-8 w-8 text-[#2b4c65]" />
          <p className="text-sm font-medium text-[#2b2b2b]">
            聽解練習模式：題目原文已隱藏
          </p>
          <p className="mt-1 text-xs text-[#6b6863]">
            請點擊下方按鈕聆聽日語題目並選出正確答案，作答後將顯示原文與解析。
          </p>
          <button
            type="button"
            onClick={() => handleSpeak()}
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-[#2b4c65] px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#20394d]"
          >
            <Volume2 className="h-4 w-4" />
            播放題目語音 ({rateLabel})
          </button>
        </div>
      ) : (
        <>
          {/* Optional Reading Passage */}
          {question.passage && (
            <div className="mb-6 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-5 leading-loose text-[#2b2b2b]">
              <div className="mb-2 flex items-center justify-between gap-2">
                <p className="text-xs font-medium tracking-wider text-[#6b6863]">
                  本文
                </p>
                <button
                  type="button"
                  onClick={() => handleSpeak(question.passage)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-white px-2.5 py-1 text-xs font-medium text-[#2b2b2b] transition-colors hover:border-[#2b4c65]/40 hover:bg-[#edf2f6]"
                  title="朗讀整篇讀解本文"
                >
                  <Volume2 className="h-3.5 w-3.5 text-[#2b4c65]" />
                  朗讀本文
                </button>
              </div>
              <div className="text-[16px] leading-[2.1]">
                <RubyText text={question.passage} />
              </div>
            </div>
          )}

          {/* Question Prompt */}
          <div className="mb-6">
            {isStarQuestion && (
              <p className="mb-2 text-xs text-[#6b6863]">
                請依序點擊下方選項填入 4 個空格，最後將以「★」格的選項作為作答結果：
              </p>
            )}
            <div className="text-lg leading-[2.1] font-medium text-[#2b2b2b] sm:text-[19px]">
              <RubyText text={question.prompt} />
            </div>
          </div>
        </>
      )}

      {/* Interactive Star Reorder Slots */}
      {isStarQuestion && !showResult && !hideTextForListening && (
        <div className="mb-6 rounded-xl border border-[#e6e1d8] bg-[#faf8f5] p-4">
          <div className="mb-2.5 flex items-center justify-between">
            <span className="text-xs font-medium text-[#6b6863]">
              語順排列區（點擊已填格可取消）
            </span>
            <button
              type="button"
              onClick={() => setSlots([null, null, null, null])}
              className="inline-flex items-center gap-1 text-xs text-[#6b6863] hover:text-[#2b2b2b]"
            >
              <RotateCcw className="h-3 w-3" />
              重排
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {slots.map((optIdx, slotIdx) => {
              const isStarSlot = slotIdx === 2
              return (
                <button
                  key={slotIdx}
                  type="button"
                  onClick={() => handleClearSlot(slotIdx)}
                  className={`flex min-h-[44px] items-center justify-center rounded-lg border px-2.5 py-2 text-sm transition-colors ${
                    isStarSlot
                      ? 'border-[#2b4c65] bg-[#edf2f6] font-semibold text-[#2b4c65]'
                      : 'border-[#e6e1d8] bg-white text-[#2b2b2b]'
                  }`}
                >
                  {optIdx !== null ? (
                    <RubyText text={question.options[optIdx]} />
                  ) : (
                    <span className="text-xs text-[#6b6863]">
                      {isStarSlot ? '★ 空格' : `第 ${slotIdx + 1} 格`}
                    </span>
                  )}
                </button>
              )
            })}
          </div>

          {starSlotValue !== null && (
            <div className="mt-3 flex justify-end">
              <button
                type="button"
                onClick={() => onSelect(starSlotValue)}
                className="rounded-lg bg-[#2b4c65] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#20394d]"
              >
                確認以「<RubyText text={question.options[starSlotValue]} />」作答
              </button>
            </div>
          )}
        </div>
      )}

      {/* Options */}
      <div className="grid gap-3">
        {question.options.map((option, idx) => {
          const isSelected = selectedIndex === idx
          const isAnswer = question.answerIndex === idx
          const placedSlot = isStarQuestion && !showResult ? slots.indexOf(idx) : -1

          let cardStyle =
            'border-[#e6e1d8] bg-white hover:border-[#2b4c65]/50 hover:bg-[#faf8f5]'
          let badgeStyle = 'bg-[#f2efe9] text-[#6b6863]'

          if (showResult) {
            if (isAnswer) {
              cardStyle = 'border-[#4a7c59] bg-[#eef5f0]'
              badgeStyle = 'bg-[#4a7c59] text-white'
            } else if (isSelected && !isAnswer) {
              cardStyle = 'border-[#c84b31] bg-[#fbefec]'
              badgeStyle = 'bg-[#c84b31] text-white'
            } else {
              cardStyle = 'border-[#e6e1d8] bg-white opacity-65'
            }
          } else if (isSelected || placedSlot !== -1) {
            cardStyle = 'border-[#2b4c65] bg-[#edf2f6]'
            badgeStyle = 'bg-[#2b4c65] text-white'
          }

          return (
            <div
              key={idx}
              className={`flex w-full items-center justify-between gap-2 rounded-lg border px-4 py-3.5 transition-all ${cardStyle}`}
            >
              <button
                type="button"
                disabled={showResult}
                onClick={() =>
                  isStarQuestion && !hideTextForListening
                    ? handleStarOptionClick(idx)
                    : onSelect(idx)
                }
                className={`flex flex-1 items-center gap-3.5 text-left ${
                  showResult ? 'cursor-default' : 'cursor-pointer'
                }`}
              >
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold transition-colors ${badgeStyle}`}
                >
                  {idx + 1}
                </span>
                <span className="text-[16px] leading-relaxed text-[#2b2b2b]">
                  <RubyText text={option} />
                </span>
              </button>

              <div className="flex shrink-0 items-center gap-2">
                {showOptionAudio && containsJapanese(option) && (
                  <button
                    type="button"
                    onClick={() => handleSpeak(option)}
                    className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863] transition-colors hover:border-[#2b4c65]/40 hover:text-[#2b4c65]"
                    title="朗讀此選項"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                  </button>
                )}

                {placedSlot !== -1 && (
                  <span className="rounded bg-[#2b4c65] px-2 py-0.5 text-[11px] font-medium text-white">
                    {placedSlot === 2 ? '★' : `第 ${placedSlot + 1} 格`}
                  </span>
                )}

                {showResult && isAnswer && (
                  <CheckCircle2 className="h-5 w-5 shrink-0 text-[#4a7c59]" />
                )}
                {showResult && isSelected && !isAnswer && (
                  <XCircle className="h-5 w-5 shrink-0 text-[#c84b31]" />
                )}
              </div>
            </div>
          )
        })}
      </div>

      {/* Explanation Panel */}
      {showResult && (
        <div
          className={`mt-6 rounded-lg border p-5 ${
            isCorrect
              ? 'border-[#4a7c59]/30 bg-[#eef5f0]/60'
              : 'border-[#c84b31]/30 bg-[#fbefec]/60'
          }`}
        >
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span
              className={`text-sm font-semibold ${
                isCorrect ? 'text-[#4a7c59]' : 'text-[#c84b31]'
              }`}
            >
              {selectedIndex === null
                ? `未作答・正確答案為選項 ${question.answerIndex + 1}`
                : isCorrect
                  ? '正解！答對了'
                  : `可惜！正確答案為選項 ${question.answerIndex + 1}`}
            </span>
            {question.keyPoint && (
              <span className="rounded bg-white/80 px-2.5 py-0.5 text-xs font-medium text-[#2b4c65]">
                考點：{question.keyPoint}
              </span>
            )}
          </div>
          <p className="text-sm leading-relaxed text-[#2b2b2b]">
            {question.explanation}
          </p>
        </div>
      )}
    </div>
  )
}
