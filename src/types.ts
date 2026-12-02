export const CATEGORIES = [
  'Numerical',
  'Logical',
  'Verbal',
  'Data Interpretation',
  'Critical Thinking',
  'Business/Situational',
] as const

export type Category = (typeof CATEGORIES)[number]

export const DIFFICULTIES = ['Easy', 'Medium', 'Hard'] as const
export type Difficulty = (typeof DIFFICULTIES)[number]

export const NUMERICAL_TOPICS = [
  'Percentages',
  'Averages',
  'Speed & Distance',
  'Profit & Loss',
  'Ratios',
  'Number Series',
  'Interest & Investments',
] as const
export type NumericalTopic = (typeof NUMERICAL_TOPICS)[number]

export function isNumericalTopic(value: string): value is NumericalTopic {
  return (NUMERICAL_TOPICS as readonly string[]).includes(value)
}

export type YesNo = 'Yes' | 'No'
export type Either<Value> = Value | 'Either'

export interface Question {
  id: string
  category: Category
  topic: string
  difficulty: Difficulty
  question: string
  options: string[]
  correctIndex: number
  explanation: string
  hint: string
  tags: string[]
  estimatedTimeSeconds: number
  paperAllowed: boolean
  calculatorAllowed: boolean
}

export interface QuestionStat {
  attempts: number
  correct: number
  streak: number
  lastSeen: number
  lastCorrect: boolean
}

export type Stats = Record<string, QuestionStat>

export interface Filters {
  category: Category | 'All'
  topic: string
  difficulty: Difficulty | 'Any'
  paper: Either<YesNo>
  calculator: Either<YesNo>
  onlyIncorrect: boolean
}

export interface SessionAnswer {
  questionId: string
  selectedIndex: number
  correct: boolean
  seconds: number
  hintUsed: boolean
}

export interface Session {
  id: string
  questionIds: string[]
  answers: SessionAnswer[]
  startedAt: number
  elapsedSeconds: number
  showTimer: boolean
  filters: Filters | null
  label: string
}

export interface SessionSummary {
  finishedAt: number
  total: number
  correct: number
  label: string
}
