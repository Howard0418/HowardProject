import React, { useEffect, useMemo, useState } from 'react'
import {
  Bookmark,
  Check,
  ChevronLeft,
  ChevronRight,
  RotateCw,
  Shuffle,
  Volume2,
} from 'lucide-react'
import { CATEGORY_LABELS, JLPT_LEVELS } from '../constants/jlptLabels'
import type { JLPTLevel, JLPTQuestion, QuestionCategory } from '../types/jlpt'
import { seededShuffle } from '../utils/shuffle'
import { speakJapanese, type SpeakOptions } from '../utils/speech'
import { RubyText } from './RubyText'

interface FlashcardViewProps {
  questions: JLPTQuestion[]
  bookmarkIds: string[]
  speechRate: number
  speakOptions?: SpeakOptions
  autoSpeakPrompt?: boolean
  onToggleBookmark: (questionId: string) => void
}

export const FlashcardView: React.FC<FlashcardViewProps> = ({
  questions,
  bookmarkIds,
  speechRate,
  speakOptions,
  autoSpeakPrompt = false,
  onToggleBookmark,
}) => {
  const [level, setLevel] = useState<JLPTLevel | 'ALL'>('ALL')
  const [category, setCategory] = useState<QuestionCategory | 'ALL'>('ALL')
  const [shuffleSeed, setShuffleSeed] = useState(0)
  const [index, setIndex] = useState(0)
  const [flipped, setFlipped] = useState(false)
  const [speechNotice, setSpeechNotice] = useState<string | null>(null)

  const cards = useMemo(() => {
    const list = questions.filter((q) => {
      if (level !== 'ALL' && q.level !== level) return false
      if (category !== 'ALL' && q.category !== category) return false
      return true
    })
    return shuffleSeed > 0 ? seededShuffle(list, shuffleSeed) : list
  }, [questions, level, category, shuffleSeed])

  const safeIdx = Math.min(index, Math.max(0, cards.length - 1))
  const card = cards[safeIdx]

  const handleSpeakCard = () => {
    if (!card) return
    setSpeechNotice(null)
    speakJapanese(card.audioText, speechRate, {
      ...speakOptions,
      onError: (reason) => {
        setSpeechNotice(
          reason === 'no-ja-voice'
            ? '未偵測到日語語音包：請改用 Microsoft Edge 或在「設定與開關」啟用 VOICEVOX。'
            : '目前瀏覽器不支援語音朗讀功能。',
        )
      },
    })
  }

  useEffect(() => {
    if (!autoSpeakPrompt || !card) return
    speakJapanese(card.audioText, speechRate, speakOptions)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [card?.id, autoSpeakPrompt])

  const goNext = () => {
    setFlipped(false)
    setIndex((i) => (i + 1 < cards.length ? i + 1 : 0))
  }

  const goPrev = () => {
    setFlipped(false)
    setIndex((i) => (i - 1 >= 0 ? i - 1 : Math.max(0, cards.length - 1)))
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e6e1d8] bg-white p-4">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setLevel('ALL')
              setIndex(0)
              setFlipped(false)
            }}
            className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
              level === 'ALL'
                ? 'bg-[#2b4c65] text-white'
                : 'bg-[#faf8f5] text-[#6b6863]'
            }`}
          >
            全部
          </button>
          {JLPT_LEVELS.map((lvl) => (
            <button
              key={lvl}
              type="button"
              onClick={() => {
                setLevel(lvl)
                setIndex(0)
                setFlipped(false)
              }}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                level === lvl
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#faf8f5] text-[#6b6863]'
              }`}
            >
              {lvl}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {(['ALL', 'vocab', 'grammar', 'reading'] as const).map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => {
                setCategory(cat)
                setIndex(0)
                setFlipped(false)
              }}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                category === cat
                  ? 'bg-[#2b2b2b] text-white'
                  : 'bg-[#faf8f5] text-[#6b6863]'
              }`}
            >
              {cat === 'ALL' ? '全科' : CATEGORY_LABELS[cat]}
            </button>
          ))}
          <button
            type="button"
            onClick={() => {
              setShuffleSeed((s) => s + 1)
              setIndex(0)
              setFlipped(false)
            }}
            className="ml-1 inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-2.5 py-1 text-xs text-[#2b2b2b]"
          >
            <Shuffle className="h-3 w-3" />
            洗牌
          </button>
        </div>
      </div>

      {/* Flashcard */}
      {card ? (
        <div className="rounded-xl border border-[#e6e1d8] bg-white p-6 shadow-[0_2px_12px_rgba(43,43,43,0.03)] sm:p-8">
          <div className="mb-6 flex items-center justify-between border-b border-[#f2efe9] pb-3">
            <div className="flex items-center gap-2">
              <span className="rounded bg-[#2b4c65] px-2 py-0.5 text-xs font-medium text-white">
                {card.level}
              </span>
              <span className="text-xs text-[#6b6863]">
                {CATEGORY_LABELS[card.category]} ・ {safeIdx + 1} / {cards.length}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleSpeakCard}
                className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-2.5 py-1 text-xs text-[#2b2b2b]"
              >
                <Volume2 className="h-3.5 w-3.5 text-[#2b4c65]" />
                發音
              </button>
              <button
                type="button"
                onClick={() => onToggleBookmark(card.id)}
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs ${
                  bookmarkIds.includes(card.id)
                    ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                    : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863]'
                }`}
              >
                <Bookmark
                  className={`h-3.5 w-3.5 ${
                    bookmarkIds.includes(card.id) ? 'fill-[#2b4c65]' : ''
                  }`}
                />
                收藏
              </button>
            </div>
          </div>

          {speechNotice && (
            <div className="mb-4 rounded-lg border border-[#c84b31]/30 bg-[#fbefec] px-3.5 py-2 text-xs text-[#c84b31]">
              {speechNotice}
            </div>
          )}

          <div
            onClick={() => setFlipped((f) => !f)}
            className="flex min-h-[220px] cursor-pointer flex-col items-center justify-center rounded-xl border border-[#f2efe9] bg-[#faf8f5] p-6 text-center transition-colors hover:border-[#2b4c65]/30"
          >
            {!flipped ? (
              <div className="space-y-3">
                <span className="text-[11px] tracking-widest text-[#6b6863]">
                  點擊卡片翻面看詳解
                </span>
                <p className="font-jp text-2xl font-semibold text-[#2b2b2b]">
                  {card.keyPoint || <RubyText text={card.prompt} />}
                </p>
                <p className="text-sm leading-relaxed text-[#6b6863]">
                  <RubyText text={card.prompt} />
                </p>
              </div>
            ) : (
              <div className="space-y-4 text-left">
                <div className="rounded-lg bg-white p-3.5 text-sm leading-relaxed text-[#2b2b2b]">
                  <p className="mb-1 text-xs font-medium text-[#4a7c59]">
                    例句與正解：<RubyText text={card.options[card.answerIndex]} />
                  </p>
                  <p className="font-jp text-base">{card.audioText}</p>
                </div>
                <p className="text-sm leading-relaxed text-[#2b2b2b]">
                  {card.explanation}
                </p>
              </div>
            )}
          </div>

          <div className="mt-6 flex items-center justify-between">
            <button
              type="button"
              onClick={goPrev}
              className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-white px-4 py-2 text-xs font-medium text-[#2b2b2b]"
            >
              <ChevronLeft className="h-4 w-4" />
              上一張
            </button>

            <button
              type="button"
              onClick={() => setFlipped((f) => !f)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-4 py-2 text-xs font-medium text-[#2b2b2b]"
            >
              <RotateCw className="h-3.5 w-3.5" />
              {flipped ? '看正面' : '翻面看解析'}
            </button>

            <button
              type="button"
              onClick={goNext}
              className="inline-flex items-center gap-1 rounded-lg bg-[#4a7c59] px-4 py-2 text-xs font-medium text-white hover:bg-[#3d684a]"
            >
              <Check className="h-3.5 w-3.5" />
              下一張
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-[#e6e1d8] bg-white p-12 text-center text-sm text-[#6b6863]">
          目前篩選條件下沒有閃卡。
        </div>
      )}
    </div>
  )
}
