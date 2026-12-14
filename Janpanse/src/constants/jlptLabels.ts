import type { JLPTLevel, QuestionCategory, QuestionSubtype } from '../types/jlpt'

export const JLPT_LEVELS: JLPTLevel[] = ['N5', 'N4', 'N3', 'N2', 'N1']

export const LEVEL_META: Record<JLPTLevel, { label: string; desc: string }> = {
  N5: { label: 'N5', desc: '基礎入門' },
  N4: { label: 'N4', desc: '日常會話' },
  N3: { label: 'N3', desc: '進階銜接' },
  N2: { label: 'N2', desc: '商務閱讀' },
  N1: { label: 'N1', desc: '高階精通' },
}

export const CATEGORY_LABELS: Record<QuestionCategory, string> = {
  vocab: '文字・語彙',
  grammar: '文法',
  reading: '讀解',
}

export const SUBTYPE_LABELS: Record<QuestionSubtype, string> = {
  'kanji-reading': '漢字讀音',
  'kanji-writing': '漢字寫法',
  'vocab-context': '文脈規定（填空）',
  synonym: '言い換え類義（近義）',
  'vocab-usage': '詞彙用法',
  'grammar-choice': '文法選擇',
  'star-reorder': '文句重組 ★',
  'reading-short': '短篇／新聞讀解',
  'listening-comprehension': '聽解理解',
}
