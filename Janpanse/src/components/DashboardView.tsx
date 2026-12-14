import React from 'react'
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Flame,
  RotateCcw,
} from 'lucide-react'
import { JLPT_LEVELS, LEVEL_META } from '../constants/jlptLabels'
import type { JLPTLevel, JLPTQuestion, StudyStats } from '../types/jlpt'

interface DashboardViewProps {
  stats: StudyStats
  questions: JLPTQuestion[]
  onStartPractice: (level?: JLPTLevel) => void
  onStartExam: () => void
  onOpenWrongNotebook: () => void
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  stats,
  questions,
  onStartPractice,
  onStartExam,
  onOpenWrongNotebook,
}) => {
  const accuracy =
    stats.totalAnswered > 0
      ? Math.round((stats.totalCorrect / stats.totalAnswered) * 100)
      : 0

  const getLevelStats = (level: JLPTLevel) => {
    const levelQuestions = questions.filter((q) => q.level === level)
    const levelHistory = stats.history.filter((h) => h.level === level)
    const uniqueSolved = new Set(
      levelHistory.filter((h) => h.isCorrect).map((h) => h.questionId),
    ).size
    const total = levelQuestions.length
    const ratio = total > 0 ? Math.min(100, Math.round((uniqueSolved / total) * 100)) : 0
    return { total, uniqueSolved, ratio }
  }

  return (
    <div className="space-y-8">
      {/* Hero / Greeting */}
      <section className="rounded-xl border border-[#e6e1d8] bg-white p-6 sm:p-8">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div>
            <p className="font-jp-serif mb-1 text-xs tracking-[0.2em] text-[#6b6863]">
              毎日の積み重ね
            </p>
            <h1 className="text-2xl font-semibold tracking-tight text-[#2b2b2b] sm:text-3xl">
              今日の日語練習
            </h1>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#6b6863]">
              收錄 N5～N1 題庫（共 {questions.length.toLocaleString()}{' '}
              題，含精選文法・讀解與開源詞彙庫），支援振假名切換、日語發音與錯題複習。
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => onStartPractice()}
              className="inline-flex items-center gap-2 rounded-lg bg-[#2b4c65] px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#20394d]"
            >
              <BookOpen className="h-4 w-4" />
              開始自由練習
            </button>
            <button
              type="button"
              onClick={onStartExam}
              className="inline-flex items-center gap-2 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-5 py-2.5 text-sm font-medium text-[#2b2b2b] transition-colors hover:border-[#2b4c65]/40 hover:bg-[#edf2f6]"
            >
              <ClipboardCheck className="h-4 w-4 text-[#2b4c65]" />
              進入模擬測驗
            </button>
          </div>
        </div>
      </section>

      {/* Key Metrics */}
      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="rounded-xl border border-[#e6e1d8] bg-white p-5">
          <div className="flex items-center justify-between text-xs text-[#6b6863]">
            <span>今日已練習</span>
            <CheckCircle2 className="h-4 w-4 text-[#4a7c59]" />
          </div>
          <p className="mt-2 text-2xl font-semibold text-[#2b2b2b]">
            {stats.todayCount} <span className="text-sm font-normal text-[#6b6863]">題</span>
          </p>
        </div>

        <div className="rounded-xl border border-[#e6e1d8] bg-white p-5">
          <div className="flex items-center justify-between text-xs text-[#6b6863]">
            <span>累計正確率</span>
            <span className="font-medium text-[#2b4c65]">
              {stats.totalCorrect}/{stats.totalAnswered}
            </span>
          </div>
          <p className="mt-2 text-2xl font-semibold text-[#2b2b2b]">
            {accuracy} <span className="text-sm font-normal text-[#6b6863]">%</span>
          </p>
        </div>

        <div className="rounded-xl border border-[#e6e1d8] bg-white p-5">
          <div className="flex items-center justify-between text-xs text-[#6b6863]">
            <span>連續練習天數</span>
            <Flame className="h-4 w-4 text-[#c84b31]" />
          </div>
          <p className="mt-2 text-2xl font-semibold text-[#2b2b2b]">
            {stats.streakDays} <span className="text-sm font-normal text-[#6b6863]">天</span>
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenWrongNotebook}
          className="rounded-xl border border-[#e6e1d8] bg-white p-5 text-left transition-colors hover:border-[#c84b31]/40 hover:bg-[#fbefec]/30"
        >
          <div className="flex items-center justify-between text-xs text-[#6b6863]">
            <span>待複習錯題</span>
            <RotateCcw className="h-4 w-4 text-[#c84b31]" />
          </div>
          <p className="mt-2 text-2xl font-semibold text-[#2b2b2b]">
            {stats.wrongIds.length}{' '}
            <span className="text-sm font-normal text-[#6b6863]">題</span>
          </p>
        </button>
      </section>

      {/* Level Breakdown N5 - N1 */}
      <section className="rounded-xl border border-[#e6e1d8] bg-white p-6 sm:p-8">
        <div className="mb-5 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-[#2b2b2b]">
              各級別題庫與掌握度
            </h2>
            <p className="text-xs text-[#6b6863]">
              點擊任一級別即可直接開始該級別練習
            </p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {JLPT_LEVELS.map((lvl) => {
            const { total, uniqueSolved, ratio } = getLevelStats(lvl)
            return (
              <button
                key={lvl}
                type="button"
                onClick={() => onStartPractice(lvl)}
                className="group flex flex-col justify-between rounded-xl border border-[#e6e1d8] bg-[#faf8f5] p-4 text-left transition-all hover:border-[#2b4c65]/50 hover:bg-white"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-base font-semibold text-[#2b4c65]">
                      {LEVEL_META[lvl].label}
                    </span>
                    <ArrowRight className="h-4 w-4 text-[#6b6863] transition-transform group-hover:translate-x-0.5 group-hover:text-[#2b4c65]" />
                  </div>
                  <p className="mt-0.5 text-xs text-[#6b6863]">
                    {LEVEL_META[lvl].desc}
                  </p>
                </div>

                <div className="mt-4">
                  <div className="mb-1.5 flex items-center justify-between text-xs text-[#6b6863]">
                    <span>已掌握 {uniqueSolved}</span>
                    <span>共 {total} 題</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#e6e1d8]">
                    <div
                      className="h-full rounded-full bg-[#4a7c59] transition-all"
                      style={{ width: `${ratio}%` }}
                    />
                  </div>
                </div>
              </button>
            )
          })}
        </div>
      </section>
    </div>
  )
}
