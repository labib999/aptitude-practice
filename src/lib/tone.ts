import type { Difficulty } from '../types'

export type PillTone = 'neutral' | 'indigo' | 'green' | 'amber' | 'red'

export function difficultyTone(difficulty: Difficulty): PillTone {
  if (difficulty === 'Easy') return 'green'
  if (difficulty === 'Medium') return 'amber'
  return 'red'
}
