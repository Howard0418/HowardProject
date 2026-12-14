import React, { useState } from 'react'
import {
  BookOpen,
  Download,
  ExternalLink,
  Music,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Volume2,
} from 'lucide-react'
import type { JLPTQuestion } from '../types/jlpt'
import {
  ANIME_GRAMMAR_PATTERNS,
  analyzeLyricText,
  extractYoutubeId,
  fetchYoutubeSongInfo,
  generateQuestionsFromSong,
  loadSavedSongs,
  saveSongs,
  type LyricAnalysis,
  type SavedAnimeSong,
} from '../utils/animeSong'
import { speakJapanese, type SpeakOptions } from '../utils/speech'
import { QuestionCard } from './QuestionCard'
import { RubyText } from './RubyText'

interface AnimeSongViewProps {
  bookmarkIds: string[]
  speechRate: number
  speakOptions?: SpeakOptions
  showOptionAudio?: boolean
  onToggleBookmark: (questionId: string) => void
  onAnswer: (question: JLPTQuestion, isCorrect: boolean) => void
}

export const AnimeSongView: React.FC<AnimeSongViewProps> = ({
  bookmarkIds,
  speechRate,
  speakOptions,
  showOptionAudio = true,
  onToggleBookmark,
  onAnswer,
}) => {
  const [subTab, setSubTab] = useState<'songs' | 'patterns'>('songs')
  const [songs, setSongs] = useState<SavedAnimeSong[]>(() => loadSavedSongs())
  const [selectedSongId, setSelectedSongId] = useState<string | null>(
    () => loadSavedSongs()[0]?.id ?? null,
  )

  // Add song form state
  const [showAddForm, setShowAddForm] = useState(false)
  const [titleInput, setTitleInput] = useState('')
  const [animeInput, setAnimeInput] = useState('')
  const [ytInput, setYtInput] = useState('')
  const [lyricsInput, setLyricsInput] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [ytFetchStatus, setYtFetchStatus] = useState<string | null>(null)
  const [ytFetching, setYtFetching] = useState(false)

  const handleFetchYoutube = async () => {
    setFormError(null)
    setYtFetchStatus(null)
    setYtFetching(true)
    try {
      const info = await fetchYoutubeSongInfo(ytInput)
      if (info.title && !titleInput.trim()) setTitleInput(info.title)
      if (info.author && !animeInput.trim()) setAnimeInput(info.author)
      if (info.lyrics) setLyricsInput(info.lyrics)
      setYtFetchStatus(info.captionNotice)
    } catch (err) {
      setFormError(err instanceof Error ? err.message : '無法抓取 YouTube 資訊')
    } finally {
      setYtFetching(false)
    }
  }

  // Line analysis & quiz state
  const [selectedLine, setSelectedLine] = useState<string | null>(null)
  const [lineAnalysis, setLineAnalysis] = useState<LyricAnalysis | null>(null)
  const [quizQuestions, setQuizQuestions] = useState<JLPTQuestion[]>([])
  const [quizMode, setQuizMode] = useState(false)
  const [quizIndex, setQuizIndex] = useState(0)
  const [quizAnswers, setQuizAnswers] = useState<Record<string, number>>({})
  const [speechNotice, setSpeechNotice] = useState<string | null>(null)

  const currentSong = songs.find((s) => s.id === selectedSongId) ?? null
  const videoId = currentSong ? extractYoutubeId(currentSong.youtubeUrl) : null

  const handleSpeak = (text: string) => {
    setSpeechNotice(null)
    speakJapanese(text, speechRate, {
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

  const handleAddSong = (e: React.FormEvent) => {
    e.preventDefault()
    setFormError(null)
    if (!titleInput.trim() || !lyricsInput.trim()) {
      setFormError('請至少填寫「歌曲名稱」與「日文歌詞」。')
      return
    }
    if (ytInput.trim() && !extractYoutubeId(ytInput)) {
      setFormError('YouTube 連結格式不正確，請貼上完整的 youtube.com 或 youtu.be 網址。')
      return
    }
    const newSong: SavedAnimeSong = {
      id: `song-${Date.now()}`,
      title: titleInput.trim(),
      animeTitle: animeInput.trim() || '動漫歌曲',
      youtubeUrl: ytInput.trim(),
      lyrics: lyricsInput.trim(),
      createdAt: Date.now(),
    }
    const next = [newSong, ...songs]
    setSongs(next)
    saveSongs(next)
    setSelectedSongId(newSong.id)
    setTitleInput('')
    setAnimeInput('')
    setYtInput('')
    setLyricsInput('')
    setShowAddForm(false)
    setSelectedLine(null)
    setLineAnalysis(null)
    setQuizMode(false)
  }

  const handleDeleteSong = (id: string) => {
    const next = songs.filter((s) => s.id !== id)
    setSongs(next)
    saveSongs(next)
    if (selectedSongId === id) {
      setSelectedSongId(next[0]?.id ?? null)
      setSelectedLine(null)
      setLineAnalysis(null)
      setQuizMode(false)
    }
  }

  const handleAnalyzeLine = async (line: string) => {
    setSelectedLine(line)
    const res = await analyzeLyricText(line)
    setLineAnalysis(res)
  }

  const handleStartSongQuiz = async () => {
    if (!currentSong) return
    const qs = await generateQuestionsFromSong(currentSong)
    if (qs.length === 0) {
      setSpeechNotice('這段歌詞中尚未匹配到足夠的漢字詞彙來產生題目，可貼上更多歌詞再試。')
      return
    }
    setQuizQuestions(qs)
    setQuizAnswers({})
    setQuizIndex(0)
    setQuizMode(true)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-xl border border-[#e6e1d8] bg-white p-5 sm:p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="font-jp-serif text-xs tracking-[0.2em] text-[#6b6863]">
              アニソン学習
            </p>
            <h1 className="mt-1 flex items-center gap-2 text-xl font-semibold text-[#2b2b2b]">
              <Music className="h-5 w-5 text-[#2b4c65]" />
              動漫歌曲＆歌詞文法解說
            </h1>
            <p className="mt-1 text-xs text-[#6b6863]">
              貼上 YouTube 連結與日文歌詞自動解析單字與口語文法，或直接學習動漫歌超高頻句型特輯。
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSubTab('songs')}
              className={`rounded-lg px-4 py-2 text-xs font-medium transition-colors ${
                subTab === 'songs'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              我的動漫歌筆記 ({songs.length})
            </button>
            <button
              type="button"
              onClick={() => setSubTab('patterns')}
              className={`rounded-lg px-4 py-2 text-xs font-medium transition-colors ${
                subTab === 'patterns'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#faf8f5] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              動漫歌高頻句型解說 ({ANIME_GRAMMAR_PATTERNS.length})
            </button>
          </div>
        </div>
      </div>

      {speechNotice && (
        <div className="rounded-xl border border-[#c84b31]/30 bg-[#fbefec] px-4 py-3 text-xs text-[#c84b31]">
          {speechNotice}
        </div>
      )}

      {/* TAB C: Curated High-Frequency Anime Song Grammar Patterns */}
      {subTab === 'patterns' && (
        <div className="grid gap-4 md:grid-cols-2">
          {ANIME_GRAMMAR_PATTERNS.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-[#e6e1d8] bg-white p-5"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-[#2b4c65] px-2 py-0.5 text-[11px] font-medium text-white">
                      {item.level}
                    </span>
                    <span className="font-jp text-base font-semibold text-[#2b2b2b]">
                      {item.pattern}
                    </span>
                  </div>
                  {item.spokenForm && (
                    <p className="mt-1 text-xs font-medium text-[#4a7c59]">
                      {item.spokenForm}
                    </p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => handleSpeak(item.exampleAudio)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-2.5 py-1 text-xs text-[#2b2b2b] hover:border-[#2b4c65]/40"
                >
                  <Volume2 className="h-3.5 w-3.5 text-[#2b4c65]" />
                  朗讀例句
                </button>
              </div>

              <p className="mt-2 text-xs font-medium text-[#2b4c65]">
                意思：{item.meaning}
              </p>

              <div className="mt-3 rounded-lg border border-[#f2efe9] bg-[#faf8f5] p-3 text-sm leading-loose text-[#2b2b2b]">
                <RubyText text={item.example} />
              </div>

              <p className="mt-3 text-xs leading-relaxed text-[#6b6863]">
                {item.explanation}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* TAB A: My Anime Songs (YouTube + Auto Lyric Analysis + Quiz) */}
      {subTab === 'songs' && (
        <div className="space-y-6">
          {/* Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {songs.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => {
                    setSelectedSongId(s.id)
                    setSelectedLine(null)
                    setLineAnalysis(null)
                    setQuizMode(false)
                  }}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    selectedSongId === s.id
                      ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                      : 'border-[#e6e1d8] bg-white text-[#6b6863] hover:text-[#2b2b2b]'
                  }`}
                >
                  {s.title}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setShowAddForm((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#2b4c65] px-4 py-2 text-xs font-medium text-white hover:bg-[#20394d]"
            >
              <Plus className="h-3.5 w-3.5" />
              {showAddForm ? '取消新增' : '新增動漫歌筆記'}
            </button>
          </div>

          {/* Add Song Form */}
          {showAddForm && (
            <form
              onSubmit={handleAddSong}
              className="space-y-4 rounded-xl border border-[#e6e1d8] bg-white p-6"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-semibold text-[#2b2b2b]">
                  新增動漫歌曲與歌詞
                </h2>
                <a
                  href="https://www.youtube.com/results?search_query=アニメ+OP+歌詞"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-1.5 text-xs font-medium text-[#2b4c65] hover:border-[#2b4c65]/40"
                >
                  <Search className="h-3.5 w-3.5" />
                  去 YouTube 搜尋點歌
                </a>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-[#6b6863]">
                  步驟 1：貼上 YouTube 影片連結（自動抓歌名與日文 CC 字幕）
                </label>
                <div className="flex flex-wrap gap-2">
                  <input
                    type="text"
                    value={ytInput}
                    onChange={(e) => setYtInput(e.target.value)}
                    placeholder="https://www.youtube.com/watch?v=..."
                    className="min-w-[220px] flex-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-2 text-sm text-[#2b2b2b]"
                  />
                  <button
                    type="button"
                    disabled={ytFetching || !ytInput.trim()}
                    onClick={() => void handleFetchYoutube()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#2b4c65] px-4 py-2 text-xs font-medium text-white hover:bg-[#20394d] disabled:opacity-40"
                  >
                    <Download className="h-3.5 w-3.5" />
                    {ytFetching ? '抓取中...' : '自動抓歌名與字幕'}
                  </button>
                </div>
                {ytFetchStatus && (
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#edf2f6] px-3 py-2 text-xs text-[#2b4c65]">
                    <span>{ytFetchStatus}</span>
                    {!lyricsInput.trim() && titleInput.trim() && (
                      <a
                        href={`https://www.google.com/search?q=${encodeURIComponent(`${titleInput} 歌詞`)}`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-semibold underline"
                      >
                        <Search className="h-3 w-3" />
                        搜尋這首歌的日文歌詞
                      </a>
                    )}
                  </div>
                )}
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#6b6863]">
                    歌曲名稱 *
                  </label>
                  <input
                    type="text"
                    value={titleInput}
                    onChange={(e) => setTitleInput(e.target.value)}
                    placeholder="例：紅蓮華 / アイドル"
                    className="w-full rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-2 text-sm text-[#2b2b2b]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#6b6863]">
                    動畫作品／頻道名稱（選填）
                  </label>
                  <input
                    type="text"
                    value={animeInput}
                    onChange={(e) => setAnimeInput(e.target.value)}
                    placeholder="例：鬼滅之刃"
                    className="w-full rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-2 text-sm text-[#2b2b2b]"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-[#6b6863]">
                  日文歌詞（每行一句，貼上想學的段落即可）*
                </label>
                <textarea
                  rows={6}
                  value={lyricsInput}
                  onChange={(e) => setLyricsInput(e.target.value)}
                  placeholder="貼上日文歌詞，儲存後點擊任一句即可自動解析單字與文法..."
                  className="font-jp w-full rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-3 text-sm leading-relaxed text-[#2b2b2b]"
                />
              </div>

              {formError && (
                <p className="text-xs text-[#c84b31]">{formError}</p>
              )}

              <div className="flex justify-end">
                <button
                  type="submit"
                  className="rounded-lg bg-[#2b4c65] px-5 py-2 text-xs font-medium text-white hover:bg-[#20394d]"
                >
                  儲存並開始學習
                </button>
              </div>
            </form>
          )}

          {/* Empty state */}
          {!currentSong && !showAddForm && (
            <div className="rounded-xl border border-dashed border-[#e6e1d8] bg-white p-12 text-center">
              <Music className="mx-auto mb-3 h-8 w-8 text-[#2b4c65]/60" />
              <p className="text-base font-medium text-[#2b2b2b]">
                還沒有建立任何動漫歌筆記
              </p>
              <p className="mt-1 text-xs text-[#6b6863]">
                點擊上方「新增動漫歌筆記」，貼上 YouTube 連結與一段喜歡的日文歌詞，系統會自動幫你解析文法與單字，並生成練習題！
              </p>
            </div>
          )}

          {/* Song Study Workspace */}
          {currentSong && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e6e1d8] bg-white p-5">
                <div>
                  <span className="rounded bg-[#edf2f6] px-2 py-0.5 text-[11px] font-medium text-[#2b4c65]">
                    {currentSong.animeTitle}
                  </span>
                  <h2 className="mt-1 text-lg font-semibold text-[#2b2b2b]">
                    {currentSong.title}
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {currentSong.youtubeUrl && (
                    <a
                      href={currentSong.youtubeUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-1.5 text-xs text-[#2b2b2b]"
                    >
                      在 YouTube 開啟
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      quizMode ? setQuizMode(false) : void handleStartSongQuiz()
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#2b4c65] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#20394d]"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {quizMode ? '返回歌詞解說' : '歌詞自動出題'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteSong(currentSong.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#c84b31]/30 px-2.5 py-1.5 text-xs text-[#c84b31] hover:bg-[#fbefec]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    刪除
                  </button>
                </div>
              </div>

              {/* Embedded YouTube Player */}
              {videoId && !quizMode && (
                <div className="overflow-hidden rounded-xl border border-[#e6e1d8] bg-black aspect-video max-h-[380px] w-full">
                  <iframe
                    className="h-full w-full"
                    src={`https://www.youtube.com/embed/${videoId}`}
                    title={currentSong.title}
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  />
                </div>
              )}

              {/* Quiz Mode */}
              {quizMode && quizQuestions[quizIndex] ? (
                <div className="space-y-4">
                  <QuestionCard
                    question={quizQuestions[quizIndex]}
                    selectedIndex={quizAnswers[quizQuestions[quizIndex].id] ?? null}
                    onSelect={(optIdx) => {
                      const q = quizQuestions[quizIndex]
                      if (quizAnswers[q.id] !== undefined) return
                      setQuizAnswers((prev) => ({ ...prev, [q.id]: optIdx }))
                      onAnswer(q, optIdx === q.answerIndex)
                    }}
                    showResult={quizAnswers[quizQuestions[quizIndex].id] !== undefined}
                    isBookmarked={bookmarkIds.includes(quizQuestions[quizIndex].id)}
                    onToggleBookmark={onToggleBookmark}
                    questionNumber={quizIndex + 1}
                    totalQuestions={quizQuestions.length}
                    speechRate={speechRate}
                    speakOptions={speakOptions}
                    showOptionAudio={showOptionAudio}
                  />
                  <div className="flex justify-between">
                    <button
                      type="button"
                      disabled={quizIndex === 0}
                      onClick={() => setQuizIndex((i) => i - 1)}
                      className="rounded-lg border border-[#e6e1d8] bg-white px-4 py-2 text-xs font-medium disabled:opacity-40"
                    >
                      上一題
                    </button>
                    <button
                      type="button"
                      disabled={quizIndex >= quizQuestions.length - 1}
                      onClick={() => setQuizIndex((i) => i + 1)}
                      className="rounded-lg bg-[#2b4c65] px-5 py-2 text-xs font-medium text-white disabled:opacity-40"
                    >
                      下一題
                    </button>
                  </div>
                </div>
              ) : (
                /* Dual-Pane Lyrics & Line Breakdown */
                <div className="grid gap-6 lg:grid-cols-2">
                  {/* Left: Interactive Lyric Lines */}
                  <div className="rounded-xl border border-[#e6e1d8] bg-white p-5">
                    <p className="mb-3 text-xs font-medium text-[#6b6863]">
                      點擊任一句歌詞即可展開文法與單字解說：
                    </p>
                    <div className="space-y-2">
                      {currentSong.lyrics
                        .split(/\r?\n/)
                        .map((line) => line.trim())
                        .filter(Boolean)
                        .map((line, idx) => {
                          const active = selectedLine === line
                          return (
                            <div
                              key={idx}
                              className={`flex items-center justify-between gap-2 rounded-lg border px-3.5 py-2.5 transition-colors ${
                                active
                                  ? 'border-[#2b4c65] bg-[#edf2f6]'
                                  : 'border-[#f2efe9] bg-[#faf8f5] hover:border-[#2b4c65]/40'
                              }`}
                            >
                              <button
                                type="button"
                                onClick={() => void handleAnalyzeLine(line)}
                                className="font-jp flex-1 text-left text-sm leading-relaxed text-[#2b2b2b]"
                              >
                                {line}
                              </button>
                              <button
                                type="button"
                                onClick={() => handleSpeak(line)}
                                className="shrink-0 rounded border border-[#e6e1d8] bg-white p-1.5 text-[#6b6863] hover:text-[#2b4c65]"
                                title="朗讀這句歌詞"
                              >
                                <Volume2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          )
                        })}
                    </div>
                  </div>

                  {/* Right: Selected Line Analysis */}
                  <div className="rounded-xl border border-[#e6e1d8] bg-white p-5">
                    <div className="mb-3 flex items-center gap-2 border-b border-[#f2efe9] pb-3">
                      <BookOpen className="h-4 w-4 text-[#2b4c65]" />
                      <h3 className="text-sm font-semibold text-[#2b2b2b]">
                        單句文法與單字解說
                      </h3>
                    </div>

                    {!selectedLine || !lineAnalysis ? (
                      <p className="py-10 text-center text-xs text-[#6b6863]">
                        請從左側點選一句歌詞查看詳細解說。
                      </p>
                    ) : (
                      <div className="space-y-4">
                        <div className="rounded-lg bg-[#faf8f5] p-3 font-jp text-sm font-medium text-[#2b2b2b]">
                          {selectedLine}
                        </div>

                        <div>
                          <p className="mb-2 text-xs font-semibold text-[#2b4c65]">
                            偵測到的文法／口語表現 ({lineAnalysis.grammars.length})
                          </p>
                          {lineAnalysis.grammars.length === 0 ? (
                            <p className="text-xs text-[#6b6863]">
                              此句未偵測到特定複合口語句型，可參考下方單字表。
                            </p>
                          ) : (
                            <div className="space-y-2">
                              {lineAnalysis.grammars.map((g) => (
                                <div
                                  key={g.id}
                                  className="rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-3 text-xs"
                                >
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <span className="rounded bg-[#2b4c65] px-1.5 py-0.5 text-[10px] text-white">
                                      {g.level}
                                    </span>
                                    <span className="font-jp font-semibold text-[#2b2b2b]">
                                      {g.pattern}
                                    </span>
                                    {g.spokenForm && (
                                      <span className="text-[#4a7c59]">
                                        ({g.spokenForm})
                                      </span>
                                    )}
                                  </div>
                                  <p className="mt-1 font-medium text-[#2b4c65]">
                                    {g.meaning}
                                  </p>
                                  <p className="mt-0.5 leading-relaxed text-[#6b6863]">
                                    {g.explanation}
                                  </p>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>

                        <div>
                          <p className="mb-2 text-xs font-semibold text-[#2b4c65]">
                            偵測到的 JLPT 單字 ({lineAnalysis.vocabs.length})
                          </p>
                          {lineAnalysis.vocabs.length === 0 ? (
                            <p className="text-xs text-[#6b6863]">
                              此句暫無匹配的漢字詞彙。
                            </p>
                          ) : (
                            <div className="space-y-2">
                              {lineAnalysis.vocabs.map((v) => (
                                <div
                                  key={v.expr}
                                  className="flex items-center justify-between gap-2 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-2 text-xs"
                                >
                                  <div>
                                    <span className="mr-1.5 rounded bg-[#f2efe9] px-1.5 py-0.5 text-[10px]">
                                      {v.level}
                                    </span>
                                    <span className="font-jp font-semibold text-[#2b2b2b]">
                                      {v.expr}
                                    </span>
                                    <span className="font-jp ml-1 text-[#6b6863]">
                                      （{v.reading}）— {v.meaning}
                                    </span>
                                  </div>
                                  <button
                                    type="button"
                                    onClick={() => handleSpeak(v.expr)}
                                    className="rounded border border-[#e6e1d8] bg-white p-1 text-[#6b6863] hover:text-[#2b4c65]"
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
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
