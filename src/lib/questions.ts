import rawQuestions from '../data/questions.json'
import rawAbstractQuestions from '../data/abstract-questions.json'
import rawQuantQuestions from '../data/quant-questions.json'
import rawVerbalQuestions from '../data/verbal-questions.json'
import rawCriticalQuestions from '../data/critical-questions.json'
import rawLogicQuestions from '../data/logic-questions.json'
import rawPsychometricQuestions from '../data/psychometric-questions.json'
import {
  NUMERICAL_TOPICS,
  type Category,
  type Filters,
  type Question,
  type QuestionStat,
  type Stats,
} from '../types'

export const questions = [
  ...(rawQuestions as Question[]),
  ...(rawAbstractQuestions as Question[]),
  ...(rawQuantQuestions as Question[]),
  ...(rawVerbalQuestions as Question[]),
  ...(rawCriticalQuestions as Question[]),
  ...(rawLogicQuestions as Question[]),
  ...(rawPsychometricQuestions as Question[]),
]
export const questionById = new Map(questions.map((q) => [q.id, q]))

export function topicsFor(category: Category | 'All'): string[] {
  const pool = category === 'All' ? questions : questions.filter((q) => q.category === category)
  const topics = new Set(pool.map((q) => q.topic))
  if (category === 'All' || category === 'Numerical Reasoning') {
    for (const topic of NUMERICAL_TOPICS) topics.add(topic)
  }
  return [...topics].sort()
}

export function matchesFilters(question: Question, filters: Filters): boolean {
  if (filters.category !== 'All' && question.category !== filters.category) return false
  if (filters.topic !== 'All' && question.topic !== filters.topic) return false
  if (filters.difficulty !== 'Any' && question.difficulty !== filters.difficulty) return false
  if (filters.paper !== 'Either' && question.paperAllowed !== (filters.paper === 'Yes')) return false
  if (filters.calculator !== 'Either' && question.calculatorAllowed !== (filters.calculator === 'Yes')) {
    return false
  }
  return true
}

/** A scored question is unseen until it has been attempted at least once. */
export function isUnseen(question: Question, stats: Stats): boolean {
  if (question.kind === 'preference') return false
  const stat = stats[question.id]
  return !stat || stat.attempts === 0
}

export function filterQuestions(filters: Filters, stats: Stats): Question[] {
  return questions.filter((question) => {
    if (!matchesFilters(question, filters)) return false
    if (filters.onlyUnseen && !isUnseen(question, stats)) return false
    if (filters.onlyIncorrect && stats[question.id]?.lastCorrect !== false) return false
    return true
  })
}

const DAY = 24 * 60 * 60 * 1000

/**
 * Adaptive weight per question:
 *   never attempted         4    (highest priority)
 *   last answer wrong       3
 *   last answer right       1.5, dropping to 0.5 after 3 correct in a row
 *   not seen for 30+ days   x1.5
 */
export function weightFor(stat: QuestionStat | undefined, now: number): number {
  if (!stat || stat.attempts === 0) return 4
  let weight = stat.lastCorrect ? (stat.streak >= 3 ? 0.5 : 1.5) : 3
  if (now - stat.lastSeen >= 30 * DAY) weight *= 1.5
  return weight
}

/** Weighted random sample without replacement, so a session never repeats a question. */
export function pickQuestions(pool: Question[], count: number, stats: Stats, now = Date.now()): Question[] {
  const remaining = pool.map((question) => ({ question, weight: weightFor(stats[question.id], now) }))
  const picked: Question[] = []

  while (picked.length < count && remaining.length > 0) {
    const total = remaining.reduce((sum, item) => sum + item.weight, 0)
    let roll = Math.random() * total
    let index = remaining.length - 1

    for (let i = 0; i < remaining.length; i += 1) {
      roll -= remaining[i].weight
      if (roll <= 0) {
        index = i
        break
      }
    }

    picked.push(remaining[index].question)
    remaining.splice(index, 1)
  }

  return picked
}

export function mistakesFrom(stats: Stats): Question[] {
  return questions.filter((q) => stats[q.id]?.lastCorrect === false)
}

export function categoryProgress(category: Category, stats: Stats) {
  const pool = questions.filter((q) => q.category === category)
  let attempts = 0
  let correct = 0
  let seen = 0
  let unseen = 0

  for (const q of pool) {
    if (q.kind === 'preference') continue
    const stat = stats[q.id]
    if (!stat || stat.attempts === 0) {
      unseen += 1
      continue
    }
    seen += 1
    attempts += stat.attempts
    correct += stat.correct
  }

  return {
    total: pool.length,
    seen,
    unseen,
    accuracy: attempts > 0 ? Math.round((correct / attempts) * 100) : null,
  }
}

export function overallStats(stats: Stats) {
  const values = Object.values(stats)
  const attempts = values.reduce((sum, s) => sum + s.attempts, 0)
  const correct = values.reduce((sum, s) => sum + s.correct, 0)

  return {
    attempted: values.length,
    attempts,
    accuracy: attempts > 0 ? Math.round((correct / attempts) * 100) : null,
  }
}
