import { useEffect, useMemo, useState } from 'react'
import {
  BookMarked,
  BookOpen,
  ClipboardCheck,
  Eye,
  EyeOff,
  Headphones,
  Home,
  Languages,
  Layers,
  Moon,
  Music,
  Newspaper,
  Settings,
  Sun,
} from 'lucide-react'
import { AnimeSongView } from './components/AnimeSongView'
import { DashboardView } from './components/DashboardView'
import { EnglishView } from './components/EnglishView'
import { ExamView } from './components/ExamView'
import { FlashcardView } from './components/FlashcardView'
import { ListeningView } from './components/ListeningView'
import { NewsView } from './components/NewsView'
import { NotebookView } from './components/NotebookView'
import { PracticeView, type PracticeSourceFilter } from './components/PracticeView'
import { SettingsView } from './components/SettingsView'
import { BUILTIN_QUESTIONS } from './data/questions'
import type { ExamResult, JLPTLevel, JLPTQuestion, StudyStats } from './types/jlpt'
import type { SpeakOptions } from './utils/speech'
import {
  DEFAULT_SETTINGS,
  DEFAULT_STATS,
  loadCustomQuestions,
  loadExamHistory,
  loadSettings,
  loadStats,
  recordAnswer,
  saveCustomQuestions,
  saveExamResult,
  saveSettings,
  saveStats,
  type AppSettings,
} from './utils/storage'
import { loadOpenVocabQuestions } from './utils/vocabLoader'

type NavTab =
  | 'dashboard'
  | 'practice'
  | 'flashcard'
  | 'listening'
  | 'english'
  | 'news'
  | 'anime'
  | 'exam'
  | 'notebook'
  | 'settings'

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard')
  const [stats, setStats] = useState<StudyStats>(() => loadStats())
  const [customQuestions, setCustomQuestions] = useState<JLPTQuestion[]>(() =>
    loadCustomQuestions(),
  )
  const [openVocabQuestions, setOpenVocabQuestions] = useState<JLPTQuestion[]>([])
  const [vocabLoadError, setVocabLoadError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    loadOpenVocabQuestions().then((loaded) => {
      if (!active) return
      if (loaded.length === 0) {
        setVocabLoadError('開源詞彙題庫（jlpt-vocab.json）載入失敗，目前僅顯示精選題庫。')
      } else {
        setVocabLoadError(null)
        setOpenVocabQuestions(loaded)
      }
    })
    return () => {
      active = false
    }
  }, [])

  const [examHistory, setExamHistory] = useState<ExamResult[]>(() => loadExamHistory())
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings())

  const [practiceLevel, setPracticeLevel] = useState<JLPTLevel | 'ALL'>('ALL')
  const [practiceSource, setPracticeSource] = useState<PracticeSourceFilter>('all')
  const [selectionVersion, setSelectionVersion] = useState(0)

  const allQuestions = useMemo(
    () => [...BUILTIN_QUESTIONS, ...openVocabQuestions, ...customQuestions],
    [openVocabQuestions, customQuestions],
  )

  const speakOptions: SpeakOptions = useMemo(
    () => ({
      voiceName: settings.selectedVoiceName,
      useVoicevox: settings.useVoicevox,
      voicevoxUrl: settings.voicevoxUrl,
      voicevoxSpeakerId: settings.voicevoxSpeakerId,
    }),
    [
      settings.selectedVoiceName,
      settings.useVoicevox,
      settings.voicevoxUrl,
      settings.voicevoxSpeakerId,
    ],
  )

  const updateSettings = (patch: Partial<AppSettings>) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch }
      saveSettings(next)
      return next
    })
  }

  const resetSettings = () => {
    setSettings(DEFAULT_SETTINGS)
    saveSettings(DEFAULT_SETTINGS)
  }

  const handleAnswer = (question: JLPTQuestion, isCorrect: boolean) => {
    setStats((prev) => {
      const next = recordAnswer(prev, question, isCorrect)
      saveStats(next)
      return next
    })
  }

  const handleToggleBookmark = (questionId: string) => {
    setStats((prev) => {
      const exists = prev.bookmarkIds.includes(questionId)
      const nextBookmarks = exists
        ? prev.bookmarkIds.filter((id) => id !== questionId)
        : [questionId, ...prev.bookmarkIds]
      const next = { ...prev, bookmarkIds: nextBookmarks }
      saveStats(next)
      return next
    })
  }

  const handleRemoveWrongId = (questionId: string) => {
    setStats((prev) => {
      const nextStreaks = { ...prev.wrongStreaks }
      delete nextStreaks[questionId]
      const next = {
        ...prev,
        wrongIds: prev.wrongIds.filter((id) => id !== questionId),
        wrongStreaks: nextStreaks,
      }
      saveStats(next)
      return next
    })
  }

  const handleCompleteExam = (result: ExamResult) => {
    setStats((prev) => {
      let next = prev
      result.questions.forEach((q, idx) => {
        const ans = result.userAnswers[idx]
        const isCorrect = ans === q.answerIndex
        next = recordAnswer(next, q, isCorrect)
      })
      saveStats(next)
      return next
    })
    const updatedHistory = saveExamResult(result)
    setExamHistory(updatedHistory)
  }

  const handleImportCustomQuestions = (imported: JLPTQuestion[]) => {
    setCustomQuestions((prev) => {
      const next = [...prev, ...imported]
      saveCustomQuestions(next)
      return next
    })
  }

  const handleExportBackup = () => {
    const payload = {
      exportedAt: new Date().toISOString(),
      stats,
      customQuestions,
      examHistory,
      settings,
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json',
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `kotonoha-jlpt-backup-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleResetAllData = () => {
    if (!window.confirm('確定要清除所有本機練習紀錄與錯題本嗎？此動作無法復原。')) {
      return
    }
    setStats(DEFAULT_STATS)
    saveStats(DEFAULT_STATS)
    setCustomQuestions([])
    saveCustomQuestions([])
    setExamHistory([])
    localStorage.removeItem('kotonoha_jlpt_exam_history_v1')
    localStorage.removeItem('kotonoha_jlpt_practice_progress_v1')
  }

  const startPractice = (level?: JLPTLevel) => {
    setPracticeLevel(level ?? 'ALL')
    setPracticeSource('all')
    setSelectionVersion((v) => v + 1)
    setActiveTab('practice')
  }

  const startPracticeFromSource = (source: 'wrong' | 'bookmark') => {
    setPracticeLevel('ALL')
    setPracticeSource(source)
    setSelectionVersion((v) => v + 1)
    setActiveTab('practice')
  }

  const navItems: { id: NavTab; label: string; icon: typeof Home }[] = [
    { id: 'dashboard', label: '總覽', icon: Home },
    { id: 'practice', label: '自由練習', icon: BookOpen },
    { id: 'flashcard', label: '閃卡複習', icon: Layers },
    { id: 'listening', label: '聽力練習', icon: Headphones },
    { id: 'english', label: '英文學習', icon: Languages },
    { id: 'news', label: '日本新聞', icon: Newspaper },
    { id: 'anime', label: '動漫歌曲', icon: Music },
    { id: 'exam', label: '模擬測驗', icon: ClipboardCheck },
    { id: 'notebook', label: '錯題與管理', icon: BookMarked },
    { id: 'settings', label: '設定與開關', icon: Settings },
  ]

  return (
    <div
      className={`min-h-screen bg-[#faf8f5] text-[#2b2b2b] transition-colors ${
        settings.theme === 'dark' ? 'dark' : ''
      } ${settings.showFurigana ? '' : 'furigana-hidden'}`}
    >
      {/* Top Navigation */}
      <header className="sticky top-0 z-20 border-b border-[#e6e1d8] bg-[#faf8f5]/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <button
            type="button"
            onClick={() => setActiveTab('dashboard')}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#2b4c65] font-jp-serif text-sm font-semibold text-white">
              言
            </div>
            <div>
              <span className="font-jp-serif block text-sm font-semibold tracking-wider text-[#2b2b2b]">
                ことのは JLPT
              </span>
              <span className="block text-[10px] tracking-widest text-[#6b6863]">
                日本語練習・測驗
              </span>
            </div>
          </button>

          <nav className="hidden items-center gap-1 lg:flex">
            {navItems.map((item) => {
              const Icon = item.icon
              const active = activeTab === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors xl:px-3 xl:text-sm ${
                    active
                      ? 'bg-[#edf2f6] text-[#2b4c65]'
                      : 'text-[#6b6863] hover:bg-[#f2efe9] hover:text-[#2b2b2b]'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </button>
              )
            })}
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => updateSettings({ showFurigana: !settings.showFurigana })}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                settings.showFurigana
                  ? 'border-[#2b4c65]/40 bg-white text-[#2b4c65]'
                  : 'border-[#e6e1d8] bg-[#f2efe9] text-[#6b6863]'
              }`}
              title="切換漢字上方的振假名（平假名讀音）"
            >
              {settings.showFurigana ? (
                <Eye className="h-3.5 w-3.5" />
              ) : (
                <EyeOff className="h-3.5 w-3.5" />
              )}
              振假名 {settings.showFurigana ? '開' : '關'}
            </button>

            <button
              type="button"
              onClick={() =>
                updateSettings({
                  theme: settings.theme === 'dark' ? 'light' : 'dark',
                })
              }
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#e6e1d8] bg-white text-[#6b6863] transition-colors hover:text-[#2b2b2b]"
              title={
                settings.theme === 'dark' ? '切換為和紙日間模式' : '切換為墨夜深色模式'
              }
            >
              {settings.theme === 'dark' ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {/* Mobile / Tablet Nav */}
        <div className="flex overflow-x-auto border-t border-[#e6e1d8] bg-white px-2 py-1.5 lg:hidden">
          {navItems.map((item) => {
            const Icon = item.icon
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`flex min-w-[68px] flex-1 flex-col items-center gap-0.5 rounded-md py-1.5 text-[11px] font-medium ${
                  active ? 'text-[#2b4c65]' : 'text-[#6b6863]'
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </button>
            )
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
        {vocabLoadError && (
          <div className="mb-6 rounded-xl border border-[#c84b31]/30 bg-[#fbefec] px-4 py-3 text-xs text-[#c84b31]">
            {vocabLoadError}
          </div>
        )}
        {activeTab === 'dashboard' && (
          <DashboardView
            stats={stats}
            questions={allQuestions}
            onStartPractice={startPractice}
            onStartExam={() => setActiveTab('exam')}
            onOpenWrongNotebook={() => setActiveTab('notebook')}
          />
        )}

        {activeTab === 'practice' && (
          <PracticeView
            questions={allQuestions}
            wrongIds={stats.wrongIds}
            wrongStreaks={stats.wrongStreaks}
            bookmarkIds={stats.bookmarkIds}
            initialLevel={practiceLevel}
            initialSource={practiceSource}
            selectionVersion={selectionVersion}
            speechRate={settings.speechRate}
            onChangeSpeechRate={(rate) => updateSettings({ speechRate: rate })}
            speakOptions={speakOptions}
            autoSpeakPrompt={settings.autoSpeakPrompt}
            autoSpeakAnswer={settings.autoSpeakAnswer}
            showOptionAudio={settings.showOptionAudio}
            showShortcutHints={settings.showShortcutHints}
            onAnswer={handleAnswer}
            onToggleBookmark={handleToggleBookmark}
            onRemoveWrongId={handleRemoveWrongId}
          />
        )}

        {activeTab === 'flashcard' && (
          <FlashcardView
            questions={allQuestions}
            bookmarkIds={stats.bookmarkIds}
            speechRate={settings.speechRate}
            speakOptions={speakOptions}
            autoSpeakPrompt={settings.autoSpeakPrompt}
            onToggleBookmark={handleToggleBookmark}
          />
        )}

        {activeTab === 'listening' && <ListeningView />}

        {activeTab === 'english' && <EnglishView />}

        {activeTab === 'news' && (
          <NewsView
            bookmarkIds={stats.bookmarkIds}
            speechRate={settings.speechRate}
            speakOptions={speakOptions}
            showOptionAudio={settings.showOptionAudio}
            onToggleBookmark={handleToggleBookmark}
            onAnswer={handleAnswer}
          />
        )}

        {activeTab === 'anime' && (
          <AnimeSongView
            bookmarkIds={stats.bookmarkIds}
            speechRate={settings.speechRate}
            speakOptions={speakOptions}
            showOptionAudio={settings.showOptionAudio}
            onToggleBookmark={handleToggleBookmark}
            onAnswer={handleAnswer}
          />
        )}

        {activeTab === 'exam' && (
          <ExamView
            questions={allQuestions}
            bookmarkIds={stats.bookmarkIds}
            onToggleBookmark={handleToggleBookmark}
            onCompleteExam={handleCompleteExam}
          />
        )}

        {activeTab === 'notebook' && (
          <NotebookView
            questions={allQuestions}
            wrongIds={stats.wrongIds}
            wrongStreaks={stats.wrongStreaks}
            bookmarkIds={stats.bookmarkIds}
            examHistory={examHistory}
            customCount={customQuestions.length}
            speechRate={settings.speechRate}
            onPracticeSource={startPracticeFromSource}
            onRemoveWrongId={handleRemoveWrongId}
            onToggleBookmark={handleToggleBookmark}
            onImportCustomQuestions={handleImportCustomQuestions}
            onExportBackup={handleExportBackup}
            onResetAllData={handleResetAllData}
          />
        )}

        {activeTab === 'settings' && (
          <SettingsView
            settings={settings}
            onUpdateSettings={updateSettings}
            onResetSettings={resetSettings}
          />
        )}
      </main>
    </div>
  )
}

export default App
