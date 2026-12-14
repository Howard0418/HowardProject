export type JLPTLevel = 'N5' | 'N4' | 'N3' | 'N2' | 'N1'

export type QuestionCategory = 'vocab' | 'grammar' | 'reading'

export type QuestionSubtype =
  | 'kanji-reading'
  | 'kanji-writing'
  | 'vocab-context'
  | 'synonym'
  | 'vocab-usage'
  | 'grammar-choice'
  | 'star-reorder'
  | 'reading-short'
  | 'listening-comprehension'

export interface JLPTQuestion {
  id: string
  level: JLPTLevel
  category: QuestionCategory
  subtype: QuestionSubtype
  /** Optional reading passage (supports {漢字|ふりがな} markup) */
  passage?: string
  /** Question prompt (supports {漢字|ふりがな} and [[target]] highlight markup) */
  prompt: string
  /** Four choices (index 0-3) */
  options: [string, string, string, string]
  /** 0-based index of the correct option */
  answerIndex: number
  /** Plain Japanese text for Web Speech API pronunciation */
  audioText: string
  /** Traditional Chinese explanation shown after answering */
  explanation: string
  /** Optional grammar/vocab point tag */
  keyPoint?: string
  /** Whether this question was imported by the user */
  isCustom?: boolean
}

export interface AnswerRecord {
  questionId: string
  level: JLPTLevel
  category: QuestionCategory
  isCorrect: boolean
  timestamp: number
}

export interface StudyStats {
  totalAnswered: number
  totalCorrect: number
  streakDays: number
  lastStudyDate: string | null // YYYY-MM-DD
  todayCount: number
  history: AnswerRecord[]
  wrongIds: string[]
  /** Consecutive correct answers for each question currently in wrongIds */
  wrongStreaks: Record<string, number>
  bookmarkIds: string[]
}

export interface ExamConfig {
  levels: JLPTLevel[]
  categories: QuestionCategory[]
  questionCount: number
  durationMinutes: number
}

export interface ExamResult {
  id: string
  timestamp: number
  config: ExamConfig
  questions: JLPTQuestion[]
  userAnswers: (number | null)[]
  elapsedSeconds: number
}
