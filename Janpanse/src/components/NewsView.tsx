import React, { useEffect, useState } from 'react'
import { BookOpen, ExternalLink, Newspaper, RefreshCw, Sparkles, Volume2 } from 'lucide-react'
import { SUBTYPE_LABELS } from '../constants/jlptLabels'
import type { JLPTQuestion } from '../types/jlpt'
import {
  analyzeNewsArticle,
  fetchNhkNews,
  generateJlptQuestionsFromNews,
  NHK_CATEGORIES,
  type NewsAnalysis,
  type NewsArticle,
} from '../utils/newsToJlpt'
import { speakJapanese, type SpeakOptions } from '../utils/speech'
import { QuestionCard } from './QuestionCard'

interface NewsViewProps {
  bookmarkIds: string[]
  speechRate: number
  speakOptions?: SpeakOptions
  showOptionAudio?: boolean
  onToggleBookmark: (questionId: string) => void
  onAnswer: (question: JLPTQuestion, isCorrect: boolean) => void
  onAddNewsQuestionsToBank?: (questions: JLPTQuestion[]) => void
}

export const NewsView: React.FC<NewsViewProps> = ({
  bookmarkIds,
  speechRate,
  speakOptions,
  showOptionAudio = true,
  onToggleBookmark,
  onAnswer,
}) => {
  const [catFile, setCatFile] = useState<string>('cat0.xml')
  const [articles, setArticles] = useState<NewsArticle[]>([])
  const [newsQuestions, setNewsQuestions] = useState<JLPTQuestion[]>([])
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [mode, setMode] = useState<'read' | 'quiz'>('read')
  const [quizIndex, setQuizIndex] = useState(0)
  const [analyses, setAnalyses] = useState<Record<string, NewsAnalysis>>({})
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [speechNotice, setSpeechNotice] = useState<string | null>(null)

  const handleSpeakText = (text: string) => {
    setSpeechNotice(null)
    speakJapanese(text, speechRate, {
      ...speakOptions,
      onError: (reason) => {
        setSpeechNotice(
          reason === 'no-ja-voice'
            ? '目前系統／瀏覽器未偵測到日語語音包（無法朗讀日語）。建議改用 Microsoft Edge 或在「設定與開關」啟用 VOICEVOX。'
            : '目前瀏覽器不支援語音朗讀功能。',
        )
      },
    })
  }

  const handleToggleAnalysis = async (art: NewsArticle) => {
    if (expandedId === art.id) {
      setExpandedId(null)
      return
    }
    setExpandedId(art.id)
    if (!analyses[art.id]) {
      try {
        const res = await analyzeNewsArticle(art)
        setAnalyses((prev) => ({ ...prev, [art.id]: res }))
      } catch {
        setError('單字與文法解析載入失敗，請稍後再試。')
      }
    }
  }

  const loadNews = async (targetCat: string) => {
    setLoading(true)
    setError(null)
    try {
      const list = await fetchNhkNews(targetCat)
      setArticles(list)
      const generated = await generateJlptQuestionsFromNews(list)
      setNewsQuestions(generated)
      setAnswers({})
      setQuizIndex(0)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : '無法取得 NHK 即時新聞，請確認網路連線正常，且開發伺服器（npm run dev）已啟動。',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadNews(catFile)
  }, [catFile])

  const currentQuiz = newsQuestions[quizIndex]
  const currentAns = currentQuiz ? (answers[currentQuiz.id] ?? null) : null

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="rounded-xl border border-[#e6e1d8] bg-white p-5 sm:p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="font-jp-serif text-xs tracking-[0.2em] text-[#6b6863]">
              時事日本語
            </p>
            <h1 className="mt-1 flex items-center gap-2 text-xl font-semibold text-[#2b2b2b]">
              <Newspaper className="h-5 w-5 text-[#2b4c65]" />
              日本即時新聞＆自動出題
            </h1>
            <p className="mt-1 text-xs text-[#6b6863]">
              即時抓取 NHK 公開新聞（免費 RSS），並自動轉換為漢字讀音、文脈填空、★ 重組、讀解與聽解題目。
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void loadNews(catFile)}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3.5 py-2 text-xs font-medium text-[#2b2b2b] hover:border-[#2b4c65]/40"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              重新抓取
            </button>

            <button
              type="button"
              disabled={newsQuestions.length === 0}
              onClick={() => setMode((m) => (m === 'read' ? 'quiz' : 'read'))}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#2b4c65] px-4 py-2 text-xs font-medium text-white hover:bg-[#20394d] disabled:opacity-40"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {mode === 'read'
                ? `開始新聞刷題 (${newsQuestions.length} 題)`
                : '返回新聞列表'}
            </button>
          </div>
        </div>

        {/* Category Pills */}
        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-[#f2efe9] pt-4">
          {NHK_CATEGORIES.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => {
                setCatFile(c.id)
                setMode('read')
              }}
              className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                catFile === c.id
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-[#c84b31]/30 bg-[#fbefec] p-5 text-xs leading-relaxed text-[#c84b31]">
          {error}
        </div>
      )}

      {speechNotice && (
        <div className="rounded-xl border border-[#c84b31]/30 bg-[#fbefec] p-4 text-xs leading-relaxed text-[#c84b31]">
          {speechNotice}
        </div>
      )}

      {loading && (
        <div className="rounded-xl border border-[#e6e1d8] bg-white p-12 text-center text-sm text-[#6b6863]">
          正在從 NHK 抓取最新日本新聞並產生 JLPT 題目...
        </div>
      )}

      {/* Read Mode */}
      {!loading && !error && mode === 'read' && (
        <div className="space-y-4">
          {articles.map((art) => (
            <article
              key={art.id}
              className="rounded-xl border border-[#e6e1d8] bg-white p-5 sm:p-6"
            >
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-[#edf2f6] px-2 py-0.5 text-[11px] font-medium text-[#2b4c65]">
                    {art.categoryLabel}
                  </span>
                  <span className="text-[11px] text-[#6b6863]">
                    {art.pubDate ? new Date(art.pubDate).toLocaleString('zh-TW') : ''}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleToggleAnalysis(art)}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                      expandedId === art.id
                        ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                        : 'border-[#e6e1d8] bg-[#faf8f5] text-[#2b2b2b] hover:border-[#2b4c65]/40'
                    }`}
                  >
                    <BookOpen className="h-3.5 w-3.5 text-[#2b4c65]" />
                    {expandedId === art.id ? '收起解析' : '單字與文法解析'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSpeakText(`${art.title}。${art.description}`)}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-2.5 py-1 text-xs font-medium text-[#2b2b2b] hover:border-[#2b4c65]/40"
                  >
                    <Volume2 className="h-3.5 w-3.5 text-[#2b4c65]" />
                    朗讀新聞
                  </button>
                  {art.link && (
                    <a
                      href={art.link}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] px-2.5 py-1 text-xs text-[#6b6863] hover:text-[#2b2b2b]"
                    >
                      原文
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>

              <h2 className="font-jp text-base font-semibold text-[#2b2b2b] sm:text-lg">
                {art.title}
              </h2>
              <p className="font-jp mt-2 text-sm leading-relaxed text-[#6b6863]">
                {art.description}
              </p>

              {/* Expandable Vocab & Grammar Analysis */}
              {expandedId === art.id && analyses[art.id] && (
                <div className="mt-4 space-y-4 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-4">
                  {/* Grammar section */}
                  <div>
                    <p className="mb-2 text-xs font-semibold text-[#2b4c65]">
                      重點文法解析（{analyses[art.id].grammars.length} 項）
                    </p>
                    {analyses[art.id].grammars.length === 0 ? (
                      <p className="text-xs text-[#6b6863]">
                        本則短訊未偵測到特定複合句型，可參考下方單字表或搭配朗讀練習。
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {analyses[art.id].grammars.map((g) => (
                          <div
                            key={g.pattern}
                            className="rounded-lg border border-[#e6e1d8] bg-white px-3.5 py-2.5 text-xs"
                          >
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="rounded bg-[#2b4c65] px-1.5 py-0.5 text-[10px] font-medium text-white">
                                {g.level}
                              </span>
                              <span className="font-jp font-semibold text-[#2b2b2b]">
                                {g.pattern}
                              </span>
                              <span className="text-[#4a7c59]">— {g.meaning}</span>
                            </div>
                            <p className="mt-1 leading-relaxed text-[#6b6863]">
                              {g.explanation}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Vocab section */}
                  <div>
                    <p className="mb-2 text-xs font-semibold text-[#2b4c65]">
                      重點單字表（{analyses[art.id].vocabs.length} 個）
                    </p>
                    {analyses[art.id].vocabs.length === 0 ? (
                      <p className="text-xs text-[#6b6863]">暫無匹配的 JLPT 詞彙。</p>
                    ) : (
                      <div className="grid gap-2 sm:grid-cols-2">
                        {analyses[art.id].vocabs.map((v) => (
                          <div
                            key={v.expr}
                            className="flex items-center justify-between gap-2 rounded-lg border border-[#e6e1d8] bg-white px-3 py-2 text-xs"
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <span className="rounded bg-[#f2efe9] px-1.5 py-0.5 text-[10px] font-medium text-[#2b2b2b]">
                                  {v.level}
                                </span>
                                <span className="font-jp font-semibold text-[#2b2b2b]">
                                  {v.expr}
                                </span>
                                <span className="font-jp text-[#6b6863]">
                                  （{v.reading}）
                                </span>
                              </div>
                              <p className="mt-0.5 truncate text-[11px] text-[#6b6863]">
                                {v.meaning}
                              </p>
                            </div>
                            <button
                              type="button"
                              onClick={() => handleSpeakText(v.expr)}
                              className="shrink-0 rounded border border-[#e6e1d8] p-1 text-[#6b6863] hover:text-[#2b4c65]"
                              title="朗讀單字"
                            >
                              <Volume2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </article>
          ))}
        </div>
      )}

      {/* Quiz Mode */}
      {!loading && !error && mode === 'quiz' && currentQuiz && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e6e1d8] bg-white px-4 py-3 text-xs">
            <span className="text-[#6b6863]">
              新聞出題類型：<strong className="text-[#2b4c65]">{SUBTYPE_LABELS[currentQuiz.subtype]}</strong>
            </span>
            <span className="text-[#6b6863]">
              第 {quizIndex + 1} / {newsQuestions.length} 題
            </span>
          </div>

          <QuestionCard
            question={currentQuiz}
            selectedIndex={currentAns}
            onSelect={(optIdx) => {
              if (currentAns !== null) return
              setAnswers((prev) => ({ ...prev, [currentQuiz.id]: optIdx }))
              onAnswer(currentQuiz, optIdx === currentQuiz.answerIndex)
            }}
            showResult={currentAns !== null}
            isBookmarked={bookmarkIds.includes(currentQuiz.id)}
            onToggleBookmark={onToggleBookmark}
            questionNumber={quizIndex + 1}
            totalQuestions={newsQuestions.length}
            speechRate={speechRate}
            speakOptions={speakOptions}
            showOptionAudio={showOptionAudio}
          />

          <div className="flex items-center justify-between">
            <button
              type="button"
              disabled={quizIndex === 0}
              onClick={() => setQuizIndex((i) => Math.max(0, i - 1))}
              className="rounded-lg border border-[#e6e1d8] bg-white px-4 py-2 text-xs font-medium text-[#2b2b2b] disabled:opacity-40"
            >
              上一題
            </button>
            <button
              type="button"
              disabled={quizIndex >= newsQuestions.length - 1}
              onClick={() =>
                setQuizIndex((i) => Math.min(newsQuestions.length - 1, i + 1))
              }
              className="rounded-lg bg-[#2b4c65] px-5 py-2 text-xs font-medium text-white disabled:opacity-40"
            >
              下一題
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
