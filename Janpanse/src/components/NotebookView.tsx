import React, { useRef, useState } from 'react'
import {
  ArrowLeft,
  Bookmark,
  ChevronRight,
  Download,
  FileUp,
  RotateCcw,
  Trash2,
  Volume2,
} from 'lucide-react'
import { CATEGORY_LABELS } from '../constants/jlptLabels'
import type { ExamResult, JLPTLevel, JLPTQuestion, QuestionCategory } from '../types/jlpt'
import { speakJapanese } from '../utils/speech'
import { QuestionCard } from './QuestionCard'
import { RubyText } from './RubyText'

interface NotebookViewProps {
  questions: JLPTQuestion[]
  wrongIds: string[]
  wrongStreaks: Record<string, number>
  bookmarkIds: string[]
  examHistory: ExamResult[]
  customCount: number
  speechRate: number
  onPracticeSource: (source: 'wrong' | 'bookmark') => void
  onRemoveWrongId: (questionId: string) => void
  onToggleBookmark: (questionId: string) => void
  onImportCustomQuestions: (imported: JLPTQuestion[]) => void
  onExportBackup: () => void
  onResetAllData: () => void
}

function parseCsvLine(line: string): string[] {
  const result: string[] = []
  let current = ''
  let inQuotes = false
  for (let i = 0; i < line.length; i++) {
    const ch = line[i]
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"'
        i++
      } else {
        inQuotes = !inQuotes
      }
    } else if (ch === ',' && !inQuotes) {
      result.push(current.trim())
      current = ''
    } else {
      current += ch
    }
  }
  result.push(current.trim())
  return result
}

function parseCsvQuestions(csvText: string): JLPTQuestion[] {
  const lines = csvText
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
  if (lines.length === 0) return []

  const firstCols = parseCsvLine(lines[0]).map((c) => c.toLowerCase())
  const hasHeader =
    firstCols.includes('prompt') || firstCols.includes('level') || firstCols.includes('opt1')
  const startIdx = hasHeader ? 1 : 0

  const parsed: JLPTQuestion[] = []
  for (let i = startIdx; i < lines.length; i++) {
    const cols = parseCsvLine(lines[i])
    if (cols.length < 8) continue
    const [levelRaw, catRaw, prompt, opt1, opt2, opt3, opt4, ansRaw, explanation, keyPoint] =
      cols
    if (!prompt || !opt1 || !opt2 || !opt3 || !opt4) continue

    const level: JLPTLevel = ['N5', 'N4', 'N3', 'N2', 'N1'].includes(levelRaw.toUpperCase())
      ? (levelRaw.toUpperCase() as JLPTLevel)
      : 'N5'
    const category: QuestionCategory = ['vocab', 'grammar', 'reading'].includes(
      catRaw.toLowerCase(),
    )
      ? (catRaw.toLowerCase() as QuestionCategory)
      : 'vocab'
    const ansNum = Number(ansRaw)
    const answerIndex = ansNum >= 1 && ansNum <= 4 ? ansNum - 1 : 0

    parsed.push({
      id: `custom-csv-${Date.now()}-${i}`,
      level,
      category,
      subtype: category === 'grammar' ? 'grammar-choice' : 'vocab-usage',
      prompt,
      options: [opt1, opt2, opt3, opt4],
      answerIndex,
      audioText: prompt.replace(/\{([^|]+)\|[^}]+\}/g, '$1').replace(/\[\[|\]\]/g, ''),
      explanation: explanation || '自訂 CSV 匯入題目',
      keyPoint: keyPoint || undefined,
      isCustom: true,
    })
  }
  return parsed
}

export const NotebookView: React.FC<NotebookViewProps> = ({
  questions,
  wrongIds,
  wrongStreaks,
  bookmarkIds,
  examHistory,
  customCount,
  speechRate,
  onPracticeSource,
  onRemoveWrongId,
  onToggleBookmark,
  onImportCustomQuestions,
  onExportBackup,
  onResetAllData,
}) => {
  const [activeTab, setActiveTab] = useState<'wrong' | 'bookmark' | 'manage'>('wrong')
  const [importMessage, setImportMessage] = useState<string | null>(null)
  const [inspectingExam, setInspectingExam] = useState<ExamResult | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const wrongQuestions = questions.filter((q) => wrongIds.includes(q.id))
  const bookmarkedQuestions = questions.filter((q) => bookmarkIds.includes(q.id))

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const text = await file.text()
      if (file.name.toLowerCase().endsWith('.csv')) {
        const csvQuestions = parseCsvQuestions(text)
        if (csvQuestions.length === 0) {
          setImportMessage('CSV 中沒有找到有效題目，請確認欄位順序。')
          return
        }
        onImportCustomQuestions(csvQuestions)
        setImportMessage(`成功從 CSV 匯入 ${csvQuestions.length} 題自訂題目！`)
        return
      }

      const parsed = JSON.parse(text)
      if (!Array.isArray(parsed)) {
        setImportMessage('格式錯誤：JSON 根節點必須是題目陣列 [...]')
        return
      }
      const valid: JLPTQuestion[] = parsed
        .filter(
          (item) =>
            item &&
            typeof item.prompt === 'string' &&
            Array.isArray(item.options) &&
            item.options.length === 4 &&
            typeof item.answerIndex === 'number' &&
            Number.isInteger(item.answerIndex) &&
            item.answerIndex >= 0 &&
            item.answerIndex <= 3,
        )
        .map((item, i) => ({
          id: item.id || `custom-${Date.now()}-${i}`,
          level: ['N5', 'N4', 'N3', 'N2', 'N1'].includes(item.level) ? item.level : 'N5',
          category: ['vocab', 'grammar', 'reading'].includes(item.category)
            ? item.category
            : 'vocab',
          subtype: item.subtype || 'vocab-usage',
          passage: item.passage,
          prompt: item.prompt,
          options: item.options as [string, string, string, string],
          answerIndex: item.answerIndex,
          audioText: item.audioText || item.prompt.replace(/\{([^|]+)\|[^}]+\}/g, '$1'),
          explanation: item.explanation || '自訂匯入題目',
          keyPoint: item.keyPoint,
          isCustom: true,
        }))

      if (valid.length === 0) {
        setImportMessage('沒有找到符合格式的題目，請確認欄位。')
        return
      }
      onImportCustomQuestions(valid)
      setImportMessage(`成功從 JSON 匯入 ${valid.length} 題自訂題目！`)
    } catch {
      setImportMessage('無法解析檔案，請確認 JSON 或 CSV 格式是否正確。')
    } finally {
      e.target.value = ''
    }
  }

  const csvTemplate = `level,category,prompt,opt1,opt2,opt3,opt4,answerIndex,explanation,keyPoint
N4,vocab,{明日|あした}の[[予定]]を{教|おし}えてください。,よてい,よそう,よやく,ようい,1,「予定」讀作「よてい」，意思是預定計畫。,予定（よてい）`

  if (inspectingExam) {
    const correct = inspectingExam.questions.filter(
      (q, i) => inspectingExam.userAnswers[i] === q.answerIndex,
    ).length
    const pct = Math.round((correct / inspectingExam.questions.length) * 100)

    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e6e1d8] bg-white p-5">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setInspectingExam(null)}
              className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-1.5 text-xs font-medium text-[#2b2b2b]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              返回列表
            </button>
            <div>
              <h2 className="text-base font-semibold text-[#2b2b2b]">
                模擬測驗回顧（{inspectingExam.config.levels.join('・')}）
              </h2>
              <p className="text-xs text-[#6b6863]">
                {new Date(inspectingExam.timestamp).toLocaleString('zh-TW')} ・ 得分 {pct}{' '}
                分 ({correct}/{inspectingExam.questions.length})
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-4">
          {inspectingExam.questions.map((q, idx) => (
            <QuestionCard
              key={q.id}
              question={q}
              selectedIndex={inspectingExam.userAnswers[idx] ?? null}
              onSelect={() => {}}
              showResult={true}
              isBookmarked={bookmarkIds.includes(q.id)}
              onToggleBookmark={onToggleBookmark}
              questionNumber={idx + 1}
              totalQuestions={inspectingExam.questions.length}
              speechRate={speechRate}
            />
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Sub-navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e6e1d8] bg-white p-4">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setActiveTab('wrong')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              activeTab === 'wrong'
                ? 'bg-[#2b4c65] text-white'
                : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
            }`}
          >
            錯題本 ({wrongQuestions.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('bookmark')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              activeTab === 'bookmark'
                ? 'bg-[#2b4c65] text-white'
                : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
            }`}
          >
            收藏夾 ({bookmarkedQuestions.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('manage')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              activeTab === 'manage'
                ? 'bg-[#2b4c65] text-white'
                : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
            }`}
          >
            題庫與紀錄管理
          </button>
        </div>

        {activeTab === 'wrong' && wrongQuestions.length > 0 && (
          <button
            type="button"
            onClick={() => onPracticeSource('wrong')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#c84b31] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#b03e26]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            重練全部錯題
          </button>
        )}

        {activeTab === 'bookmark' && bookmarkedQuestions.length > 0 && (
          <button
            type="button"
            onClick={() => onPracticeSource('bookmark')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2b4c65] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#20394d]"
          >
            <Bookmark className="h-3.5 w-3.5" />
            練習收藏題目
          </button>
        )}
      </div>

      {/* Wrong List / Bookmark List */}
      {(activeTab === 'wrong' || activeTab === 'bookmark') && (
        <div className="space-y-3">
          {(activeTab === 'wrong' ? wrongQuestions : bookmarkedQuestions).length ===
          0 ? (
            <div className="rounded-xl border border-dashed border-[#e6e1d8] bg-white p-12 text-center">
              <p className="text-base font-medium text-[#2b2b2b]">
                {activeTab === 'wrong' ? '目前沒有待複習的錯題' : '目前還沒有收藏題目'}
              </p>
              <p className="mt-1 text-sm text-[#6b6863]">
                {activeTab === 'wrong'
                  ? '答錯的題目會自動收錄；連續答對 2 次後會自動移出。'
                  : '在練習或測驗時點擊「收藏」，就能在這裡隨時回顧。'}
              </p>
            </div>
          ) : (
            (activeTab === 'wrong' ? wrongQuestions : bookmarkedQuestions).map((q) => {
              const streak = wrongStreaks[q.id] ?? 0
              return (
                <div
                  key={q.id}
                  className="rounded-xl border border-[#e6e1d8] bg-white p-5"
                >
                  <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-[#2b4c65] px-2 py-0.5 text-xs font-medium text-white">
                        {q.level}
                      </span>
                      <span className="rounded bg-[#f2efe9] px-2 py-0.5 text-xs text-[#2b2b2b]">
                        {CATEGORY_LABELS[q.category]}
                      </span>
                      {activeTab === 'wrong' && (
                        <span className="rounded bg-[#eef5f0] px-2 py-0.5 text-[11px] font-medium text-[#4a7c59]">
                          熟練度 {streak}/2
                        </span>
                      )}
                      {q.keyPoint && (
                        <span className="text-xs text-[#6b6863]">
                          ・ {q.keyPoint}
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => speakJapanese(q.audioText, speechRate)}
                        className="inline-flex items-center gap-1 rounded border border-[#e6e1d8] px-2.5 py-1 text-xs text-[#2b2b2b] hover:bg-[#faf8f5]"
                      >
                        <Volume2 className="h-3.5 w-3.5 text-[#2b4c65]" />
                        發音
                      </button>
                      {activeTab === 'wrong' ? (
                        <button
                          type="button"
                          onClick={() => onRemoveWrongId(q.id)}
                          className="inline-flex items-center gap-1 rounded border border-[#e6e1d8] px-2.5 py-1 text-xs text-[#6b6863] hover:border-[#4a7c59] hover:text-[#4a7c59]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          移出錯題
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => onToggleBookmark(q.id)}
                          className="inline-flex items-center gap-1 rounded border border-[#e6e1d8] px-2.5 py-1 text-xs text-[#6b6863] hover:text-[#c84b31]"
                        >
                          取消收藏
                        </button>
                      )}
                    </div>
                  </div>

                  <p className="text-base leading-relaxed text-[#2b2b2b]">
                    <RubyText text={q.prompt} />
                  </p>

                  <div className="mt-3 rounded-lg bg-[#faf8f5] px-3.5 py-2.5 text-xs leading-relaxed text-[#6b6863]">
                    <span className="font-semibold text-[#4a7c59]">
                      正解：
                      <RubyText text={q.options[q.answerIndex]} />
                    </span>
                    <span className="mx-2">|</span>
                    <span>{q.explanation}</span>
                  </div>
                </div>
              )
            })
          )}
        </div>
      )}

      {/* Manage Tab */}
      {activeTab === 'manage' && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-[#e6e1d8] bg-white p-6">
            <h3 className="text-base font-semibold text-[#2b2b2b]">
              匯入自訂題庫（JSON / CSV）
            </h3>
            <p className="mt-1 text-xs leading-relaxed text-[#6b6863]">
              支援 JSON 陣列或 Excel 匯出的 CSV 檔（目前已匯入 {customCount}{' '}
              題自訂題目）。
            </p>

            <input
              ref={fileInputRef}
              type="file"
              accept=".json,.csv,application/json,text/csv"
              onChange={handleFileChange}
              className="hidden"
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-[#2b4c65] px-4 py-2 text-xs font-medium text-white hover:bg-[#20394d]"
            >
              <FileUp className="h-4 w-4" />
              選擇 JSON 或 CSV 檔案匯入
            </button>

            {importMessage && (
              <p className="mt-3 rounded-lg bg-[#edf2f6] px-3 py-2 text-xs text-[#2b4c65]">
                {importMessage}
              </p>
            )}

            <div className="mt-5">
              <p className="mb-1.5 text-xs font-medium text-[#6b6863]">
                CSV 格式範例（answerIndex 為 1～4）：
              </p>
              <pre className="overflow-x-auto rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-3 text-[11px] leading-relaxed text-[#2b2b2b]">
                {csvTemplate}
              </pre>
            </div>
          </div>

          <div className="space-y-6">
            <div className="rounded-xl border border-[#e6e1d8] bg-white p-6">
              <h3 className="text-base font-semibold text-[#2b2b2b]">
                學習紀錄備份與重置
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[#6b6863]">
                所有練習統計、錯題本與自訂題庫皆儲存於瀏覽器本機，建議定期匯出備份。
              </p>
              <div className="mt-4 flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={onExportBackup}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-4 py-2 text-xs font-medium text-[#2b2b2b] hover:border-[#2b4c65]/40"
                >
                  <Download className="h-4 w-4 text-[#2b4c65]" />
                  匯出完整備份 (.json)
                </button>
                <button
                  type="button"
                  onClick={onResetAllData}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#c84b31]/30 bg-[#fbefec] px-4 py-2 text-xs font-medium text-[#c84b31] hover:bg-[#c84b31] hover:text-white"
                >
                  <Trash2 className="h-4 w-4" />
                  清除本機紀錄
                </button>
              </div>
            </div>

            <div className="rounded-xl border border-[#e6e1d8] bg-white p-6">
              <h3 className="text-base font-semibold text-[#2b2b2b]">
                近期模擬測驗紀錄（點擊可檢視詳解）
              </h3>
              {examHistory.length === 0 ? (
                <p className="mt-2 text-xs text-[#6b6863]">尚未完成任何模擬測驗。</p>
              ) : (
                <div className="mt-3 space-y-2">
                  {examHistory.slice(0, 8).map((exam) => {
                    const correct = exam.questions.filter(
                      (q, i) => exam.userAnswers[i] === q.answerIndex,
                    ).length
                    const pct = Math.round((correct / exam.questions.length) * 100)
                    return (
                      <button
                        key={exam.id}
                        type="button"
                        onClick={() => setInspectingExam(exam)}
                        className="flex w-full items-center justify-between rounded-lg border border-[#f2efe9] bg-[#faf8f5] px-3.5 py-2.5 text-left text-xs transition-colors hover:border-[#2b4c65]/40"
                      >
                        <div>
                          <span className="font-medium text-[#2b2b2b]">
                            {exam.config.levels.join('・')}
                          </span>
                          <span className="ml-2 text-[#6b6863]">
                            {new Date(exam.timestamp).toLocaleDateString('zh-TW')}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span
                            className={`font-semibold ${
                              pct >= 60 ? 'text-[#4a7c59]' : 'text-[#c84b31]'
                            }`}
                          >
                            {pct} 分 ({correct}/{exam.questions.length})
                          </span>
                          <ChevronRight className="h-3.5 w-3.5 text-[#6b6863]" />
                        </div>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
