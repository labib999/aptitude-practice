import { questionById, pickQuestions } from './questions'
import type { Filters, Question, Session, SessionAnswer, Stats } from '../types'

export function createSession(
  pool: Question[],
  requestedCount: number,
  stats: Stats,
  options: { showTimer: boolean; filters: Filters | null; label: string },
): Session | null {
  const count = Math.min(requestedCount, pool.length)
  if (count < 1) return null

  const picked = pickQuestions(pool, count, stats)
  const id =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`

  return {
    id,
    questionIds: picked.map((q) => q.id),
    answers: [],
    startedAt: Date.now(),
    elapsedSeconds: 0,
    showTimer: options.showTimer,
    filters: options.filters,
    label: options.label,
  }
}

export function sessionQuestions(session: Session): Question[] {
  return session.questionIds
    .map((id) => questionById.get(id))
    .filter((q): q is Question => q !== undefined)
}

export interface SessionResult {
  /** Number of objectively scored answers (MCQ and situational judgement). */
  total: number
  correct: number
  accuracy: number
  seconds: number
  answered: number
  incorrect: { question: Question; answer: SessionAnswer }[]
  correctList: { question: Question; answer: SessionAnswer }[]
  /** Behavioural-preference answers. These are reflected on, not scored. */
  reflections: { question: Question; answer: SessionAnswer }[]
}

export function getResult(session: Session): SessionResult {
  const incorrect: SessionResult['incorrect'] = []
  const correctList: SessionResult['correctList'] = []
  const reflections: SessionResult['reflections'] = []
  let seconds = 0

  for (const answer of session.answers) {
    const question = questionById.get(answer.questionId)
    if (!question) continue
    seconds += answer.seconds

    if (question.kind === 'preference') {
      reflections.push({ question, answer })
      continue
    }

    if (answer.correct) correctList.push({ question, answer })
    else incorrect.push({ question, answer })
  }

  const total = correctList.length + incorrect.length
  return {
    total,
    correct: correctList.length,
    accuracy: total > 0 ? Math.round((correctList.length / total) * 100) : 0,
    seconds,
    answered: session.answers.length,
    incorrect,
    correctList,
    reflections,
  }
}

export function labelForFilters(filters: Filters): string {
  if (filters.onlyUnseen) {
    return filters.category !== 'All' ? `${filters.category} · unseen` : 'Unseen practice'
  }
  if (filters.onlyIncorrect) return 'Mistake review'
  if (filters.category !== 'All') return filters.category
  if (filters.difficulty !== 'Any') return `${filters.difficulty} mixed practice`
  return 'Mixed practice'
}

export function recordAnswer(stats: Stats, questionId: string, correct: boolean, now = Date.now()): Stats {
  const previous = stats[questionId] ?? {
    attempts: 0,
    correct: 0,
    streak: 0,
    lastSeen: 0,
    lastCorrect: false,
  }

  return {
    ...stats,
    [questionId]: {
      attempts: previous.attempts + 1,
      correct: previous.correct + (correct ? 1 : 0),
      streak: correct ? previous.streak + 1 : 0,
      lastSeen: now,
      lastCorrect: correct,
    },
  }
}
