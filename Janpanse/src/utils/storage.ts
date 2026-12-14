import type {
  ExamResult,
  JLPTLevel,
  JLPTQuestion,
  QuestionCategory,
  StudyStats,
} from '../types/jlpt'

const STATS_KEY = 'kotonoha_jlpt_stats_v1'
const CUSTOM_QUESTIONS_KEY = 'kotonoha_jlpt_custom_questions_v1'
const EXAM_HISTORY_KEY = 'kotonoha_jlpt_exam_history_v1'
const SETTINGS_KEY = 'kotonoha_jlpt_settings_v1'
const PRACTICE_PROGRESS_KEY = 'kotonoha_jlpt_practice_progress_v1'

export interface AppSettings {
  showFurigana: boolean
  theme: 'light' | 'dark'
  speechRate: number
  selectedVoiceName: string
  useVoicevox: boolean
  voicevoxUrl: string
  voicevoxSpeakerId: number
  autoSpeakPrompt: boolean
  autoSpeakAnswer: boolean
  showOptionAudio: boolean
  showShortcutHints: boolean
}

export interface PracticeProgress {
  level: JLPTLevel | 'ALL'
  category: QuestionCategory | 'ALL'
  source: 'all' | 'wrong' | 'bookmark'
  currentIndex: number
  listeningMode: boolean
  answers: Record<string, number>
}

export const DEFAULT_STATS: StudyStats = {
  totalAnswered: 0,
  totalCorrect: 0,
  streakDays: 0,
  lastStudyDate: null,
  todayCount: 0,
  history: [],
  wrongIds: [],
  wrongStreaks: {},
  bookmarkIds: [],
}

export function getTodayDateStr(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function getYesterdayDateStr(): string {
  const d = new Date()
  d.setDate(d.getDate() - 1)
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

export function loadStats(): StudyStats {
  try {
    const raw = localStorage.getItem(STATS_KEY)
    if (!raw) return DEFAULT_STATS
    const parsed = JSON.parse(raw) as Partial<StudyStats>
    const today = getTodayDateStr()
    const isSameDay = parsed.lastStudyDate === today
    return {
      ...DEFAULT_STATS,
      ...parsed,
      todayCount: isSameDay ? (parsed.todayCount ?? 0) : 0,
      history: Array.isArray(parsed.history) ? parsed.history : [],
      wrongIds: Array.isArray(parsed.wrongIds) ? parsed.wrongIds : [],
      wrongStreaks:
        parsed.wrongStreaks && typeof parsed.wrongStreaks === 'object'
          ? parsed.wrongStreaks
          : {},
      bookmarkIds: Array.isArray(parsed.bookmarkIds) ? parsed.bookmarkIds : [],
    }
  } catch {
    return DEFAULT_STATS
  }
}

export function saveStats(stats: StudyStats): void {
  localStorage.setItem(STATS_KEY, JSON.stringify(stats))
}

export const SRS_MASTER_THRESHOLD = 2

export function recordAnswer(
  prev: StudyStats,
  question: JLPTQuestion,
  isCorrect: boolean,
): StudyStats {
  const today = getTodayDateStr()
  const yesterday = getYesterdayDateStr()

  let nextStreak = prev.streakDays
  if (prev.lastStudyDate === today) {
    nextStreak = Math.max(1, prev.streakDays)
  } else if (prev.lastStudyDate === yesterday) {
    nextStreak = prev.streakDays + 1
  } else {
    nextStreak = 1
  }

  let nextWrongIds = [...prev.wrongIds]
  const nextWrongStreaks = { ...prev.wrongStreaks }

  if (!isCorrect) {
    if (!nextWrongIds.includes(question.id)) {
      nextWrongIds = [question.id, ...nextWrongIds]
    }
    nextWrongStreaks[question.id] = 0
  } else if (nextWrongIds.includes(question.id)) {
    const updated = (nextWrongStreaks[question.id] ?? 0) + 1
    if (updated >= SRS_MASTER_THRESHOLD) {
      nextWrongIds = nextWrongIds.filter((id) => id !== question.id)
      delete nextWrongStreaks[question.id]
    } else {
      nextWrongStreaks[question.id] = updated
    }
  }

  const nextHistory = [
    ...prev.history.slice(-499),
    {
      questionId: question.id,
      level: question.level,
      category: question.category,
      isCorrect,
      timestamp: Date.now(),
    },
  ]

  return {
    ...prev,
    totalAnswered: prev.totalAnswered + 1,
    totalCorrect: prev.totalCorrect + (isCorrect ? 1 : 0),
    streakDays: nextStreak,
    lastStudyDate: today,
    todayCount: prev.lastStudyDate === today ? prev.todayCount + 1 : 1,
    history: nextHistory,
    wrongIds: nextWrongIds,
    wrongStreaks: nextWrongStreaks,
  }
}

export function loadCustomQuestions(): JLPTQuestion[] {
  try {
    const raw = localStorage.getItem(CUSTOM_QUESTIONS_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function saveCustomQuestions(questions: JLPTQuestion[]): void {
  localStorage.setItem(CUSTOM_QUESTIONS_KEY, JSON.stringify(questions))
}

export function loadExamHistory(): ExamResult[] {
  try {
    const raw = localStorage.getItem(EXAM_HISTORY_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function saveExamResult(result: ExamResult): ExamResult[] {
  const prev = loadExamHistory()
  const next = [result, ...prev].slice(0, 20)
  localStorage.setItem(EXAM_HISTORY_KEY, JSON.stringify(next))
  return next
}

export const DEFAULT_SETTINGS: AppSettings = {
  showFurigana: true,
  theme: 'light',
  speechRate: 0.92,
  selectedVoiceName: '',
  useVoicevox: false,
  voicevoxUrl: 'http://127.0.0.1:50021',
  voicevoxSpeakerId: 2,
  autoSpeakPrompt: false,
  autoSpeakAnswer: false,
  showOptionAudio: true,
  showShortcutHints: true,
}

export function loadSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY)
    if (!raw) return DEFAULT_SETTINGS
    const parsed = JSON.parse(raw) as Partial<AppSettings>
    return {
      ...DEFAULT_SETTINGS,
      ...parsed,
      showFurigana: parsed.showFurigana ?? DEFAULT_SETTINGS.showFurigana,
      theme: parsed.theme === 'dark' ? 'dark' : 'light',
      speechRate:
        typeof parsed.speechRate === 'number'
          ? parsed.speechRate
          : DEFAULT_SETTINGS.speechRate,
    }
  } catch {
    return DEFAULT_SETTINGS
  }
}

export function saveSettings(settings: AppSettings): void {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings))
}

export function loadPracticeProgress(): PracticeProgress | null {
  try {
    const raw = localStorage.getItem(PRACTICE_PROGRESS_KEY)
    if (!raw) return null
    return JSON.parse(raw) as PracticeProgress
  } catch {
    return null
  }
}

export function savePracticeProgress(progress: PracticeProgress): void {
  localStorage.setItem(PRACTICE_PROGRESS_KEY, JSON.stringify(progress))
}
