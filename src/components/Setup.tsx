import { useState } from 'react'
import { CATEGORY_SHORT_LABELS } from '../lib/labels'
import { filterQuestions, topicsFor } from '../lib/questions'
import {
  CATEGORIES,
  DIFFICULTIES,
  type Category,
  type Difficulty,
  type Either,
  type Filters,
  type Stats,
  type YesNo,
} from '../types'
import { Button, Card, Choice, Segmented } from './ui'

const CATEGORY_OPTIONS: (Category | 'All')[] = ['All', ...CATEGORIES]
const DIFFICULTY_OPTIONS: (Difficulty | 'Any')[] = ['Any', ...DIFFICULTIES]
const YES_NO_OPTIONS: Either<YesNo>[] = ['Either', 'Yes', 'No']
const COUNT_OPTIONS = [5, 10, 15, 20]

function categoryLabel(value: Category | 'All'): string {
  return value === 'All' ? 'All' : CATEGORY_SHORT_LABELS[value]
}

interface SetupProps {
  initialCategory: Category | 'All'
  stats: Stats
  onStart: (filters: Filters, count: number, showTimer: boolean) => void
  onCancel: () => void
}

export function Setup({ initialCategory, stats, onStart, onCancel }: SetupProps) {
  const [filters, setFilters] = useState<Filters>({
    category: initialCategory,
    topic: 'All',
    difficulty: 'Any',
    paper: 'Either',
    calculator: 'Either',
    onlyIncorrect: false,
  })
  const [countChoice, setCountChoice] = useState<number | 'custom'>(10)
  const [customCount, setCustomCount] = useState('8')
  const [showTimer, setShowTimer] = useState(true)

  const update = (patch: Partial<Filters>) => setFilters((current) => ({ ...current, ...patch }))

  const isPsychometric = filters.category === 'Psychometric Practice'
  const topics = topicsFor(filters.category)
  const pool = filterQuestions(filters, stats)
  const available = pool.length
  const allTopicsCount = filterQuestions({ ...filters, topic: 'All' }, stats).length
  const topicCounts = Object.fromEntries(
    topics.map((topic) => [topic, filterQuestions({ ...filters, topic }, stats).length]),
  )
  const parsedCustom = Math.floor(Number(customCount))
  const requested = countChoice === 'custom' ? (Number.isFinite(parsedCustom) ? parsedCustom : 0) : countChoice
  const actual = Math.max(0, Math.min(requested, available))

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Set up practice</h1>
        <p className="mt-2 text-sm leading-relaxed text-stone-600">
          Choose what to practise. Your saved progress shapes the question mix.
        </p>
      </div>

      <Card className="space-y-6 p-4 sm:p-6">
        <Segmented
          label="Category"
          value={filters.category}
          options={CATEGORY_OPTIONS}
          formatOption={categoryLabel}
          onChange={(category) =>
            update({
              category,
              topic: 'All',
              ...(category === 'Psychometric Practice'
                ? { onlyIncorrect: false, paper: 'Either', calculator: 'Either' }
                : {}),
            })
          }
        />

        {isPsychometric && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-relaxed text-amber-900">
            <span className="font-semibold">Self-awareness practice. </span>
            Situational-judgement items have a most-effective response; behavioural preferences have no right answer
            and are not scored. This is not a diagnosis or an official OPQ32 result.
          </div>
        )}

        <div className="grid gap-5 sm:grid-cols-2">
          <label className="block">
            <span className="mb-2 block text-sm font-medium text-stone-700">Topic</span>
            <select
              value={filters.topic}
              onChange={(event) => update({ topic: event.target.value })}
              className="h-11 w-full rounded-lg border border-stone-300 bg-white px-3 text-sm text-stone-800 focus:border-indigo-500 sm:h-10"
            >
              <option value="All">All topics ({allTopicsCount})</option>
              {topics.map((topic) => (
                <option key={topic} value={topic}>
                  {topic} ({topicCounts[topic]})
                </option>
              ))}
            </select>
          </label>

          <Segmented
            label="Difficulty"
            value={filters.difficulty}
            options={DIFFICULTY_OPTIONS}
            onChange={(difficulty) => update({ difficulty })}
          />
        </div>

        {!isPsychometric && (
          <>
            <div className="grid gap-5 sm:grid-cols-2">
              <Segmented
                label="Paper allowed"
                value={filters.paper}
                options={YES_NO_OPTIONS}
                onChange={(paper) => update({ paper })}
              />
              <Segmented
                label="Calculator allowed"
                value={filters.calculator}
                options={YES_NO_OPTIONS}
                onChange={(calculator) => update({ calculator })}
              />
            </div>

            <label className="flex cursor-pointer items-center justify-between gap-4 rounded-xl border border-stone-200 px-4 py-3">
              <span>
                <span className="block text-sm font-medium">Only questions I got wrong</span>
                <span className="mt-0.5 block text-xs text-stone-500">
                  Uses your most recent answer for each question.
                </span>
              </span>
              <input
                type="checkbox"
                checked={filters.onlyIncorrect}
                onChange={(event) => update({ onlyIncorrect: event.target.checked })}
                className="size-5 shrink-0 accent-indigo-600"
              />
            </label>
          </>
        )}
      </Card>

      <Card className="space-y-5 p-4 sm:p-6">
        <div>
          <span className="mb-2 block text-sm font-medium text-stone-700">Number of questions</span>
          <div className="flex flex-wrap items-center gap-2">
            {COUNT_OPTIONS.map((count) => (
              <Choice key={count} selected={countChoice === count} onClick={() => setCountChoice(count)}>
                {count}
              </Choice>
            ))}
            <Choice selected={countChoice === 'custom'} onClick={() => setCountChoice('custom')}>
              Custom
            </Choice>
            {countChoice === 'custom' && (
              <input
                type="number"
                min={1}
                max={50}
                value={customCount}
                onChange={(event) => setCustomCount(event.target.value)}
                aria-label="Custom number of questions"
                className="h-11 w-20 rounded-lg border border-stone-300 bg-white px-3 text-sm tabular-nums text-stone-800 focus:border-indigo-500 sm:h-10"
              />
            )}
          </div>
          <p className={`mt-2 text-xs ${available === 0 ? 'text-rose-600' : 'text-stone-500'}`}>
            {available === 0
              ? 'No questions match these filters. Try loosening one.'
              : `${available} question${available === 1 ? '' : 's'} match these filters.${
                  requested > available ? ` Starting with ${available}.` : ''
                }`}
          </p>
        </div>

        <label className="flex cursor-pointer items-center justify-between gap-4 rounded-xl border border-stone-200 px-4 py-3">
          <span>
            <span className="block text-sm font-medium">Show timer</span>
            <span className="mt-0.5 block text-xs text-stone-500">Time is recorded either way; this only displays it.</span>
          </span>
          <input
            type="checkbox"
            checked={showTimer}
            onChange={(event) => setShowTimer(event.target.checked)}
            className="size-5 shrink-0 accent-indigo-600"
          />
        </label>
      </Card>

      <div className="sticky bottom-0 z-10 -mx-4 flex gap-2 border-t border-stone-200 bg-stone-50/95 px-4 py-3 backdrop-blur sm:static sm:mx-0 sm:border-0 sm:bg-transparent sm:p-0">
        <Button variant="ghost" className="h-12 shrink-0 px-4 sm:h-11" onClick={onCancel}>
          Cancel
        </Button>
        <Button className="h-12 flex-1 text-base sm:h-11 sm:flex-none sm:px-6 sm:text-sm" disabled={actual < 1} onClick={() => onStart(filters, actual, showTimer)}>
          {actual > 0 ? `Start practice · ${actual} question${actual === 1 ? '' : 's'}` : 'No questions match'}
        </Button>
      </div>
    </div>
  )
}
