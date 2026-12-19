import { formatDate } from '../lib/format'
import { CATEGORY_SHORT_LABELS } from '../lib/labels'
import { categoryProgress, isUnseen, mistakesFrom, overallStats, questions } from '../lib/questions'
import { CATEGORIES, type Category, type Session, type SessionSummary, type Stats } from '../types'
import type { PillTone } from '../lib/tone'
import { Button, Card, Pill, ProgressBar } from './ui'

interface HomeProps {
  stats: Stats
  history: SessionSummary[]
  session: Session | null
  onQuickStart: () => void
  onSetup: (category?: Category | 'All') => void
  onContinue: () => void
  onMistakes: () => void
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl bg-stone-50 px-3 py-3 text-center sm:py-4">
      <p className="text-lg font-semibold tabular-nums tracking-tight sm:text-xl">{value}</p>
      <p className="mt-0.5 text-xs text-stone-500">{label}</p>
    </div>
  )
}

function accuracyTone(accuracy: number): PillTone {
  if (accuracy >= 80) return 'green'
  if (accuracy >= 50) return 'amber'
  return 'red'
}

export function Home({ stats, history, session, onQuickStart, onSetup, onContinue, onMistakes }: HomeProps) {
  const overall = overallStats(stats)
  const mistakeCount = mistakesFrom(stats).length
  const mistakeSessionSize = Math.min(10, mistakeCount)
  const unseenCore = questions.filter(
    (question) => question.category !== 'Psychometric Practice' && isUnseen(question, stats),
  ).length
  const quickCount = Math.min(10, unseenCore)
  const quickComplete = unseenCore === 0
  const answered = session?.answers.length ?? 0
  const total = session?.questionIds.length ?? 0

  return (
    <div className="space-y-8">
      <section>
        <p className="text-sm font-medium text-indigo-600">Daily practice</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Aptitude practice</h1>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-stone-600 sm:text-base">
          Short, focused sets with instant feedback. Practice draws only from questions you haven&apos;t attempted yet,
          and your progress is saved on this device.
        </p>
      </section>

      {session && total > 0 && (
        <Card className="p-4 sm:p-5">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-stone-500">In progress</p>
              <h2 className="mt-1 text-base font-semibold">{session.label}</h2>
            </div>
            <span className="shrink-0 text-sm tabular-nums text-stone-600">
              {answered} / {total}
            </span>
          </div>
          <div className="mt-3">
            <ProgressBar value={answered} max={total} />
          </div>
          <Button className="mt-4 h-11 w-full sm:w-auto sm:px-5" onClick={onContinue}>
            Continue practice
          </Button>
        </Card>
      )}

      <section className="rounded-2xl bg-indigo-600 p-5 text-white sm:p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">Quick practice</h2>
            <p className="mt-1 text-sm leading-relaxed text-indigo-100">
              {quickComplete
                ? "You've attempted every core question. Use Custom practice or Mistakes to review."
                : `Up to 10 adaptive questions drawn only from core questions you haven't attempted yet. ${unseenCore} unseen left. Psychometric practice stays separate.`}
            </p>
          </div>
          <span className="shrink-0 rounded-full bg-white/15 px-2.5 py-1 text-xs font-medium">
            {quickComplete ? 'All done' : `${quickCount} Qs`}
          </span>
        </div>
        {!quickComplete && (
          <Button variant="inverse" className="mt-5 h-11 w-full sm:w-auto sm:px-5" onClick={onQuickStart}>
            Start quick practice
          </Button>
        )}
      </section>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <Button variant="secondary" className="h-11" onClick={() => onSetup()}>
          Custom practice
        </Button>
        {mistakeCount > 0 && (
          <Button variant="secondary" className="h-11" onClick={onMistakes}>
            Practice mistakes ({mistakeSessionSize})
          </Button>
        )}
      </div>

      <Card className="grid grid-cols-2 gap-2 p-2 sm:grid-cols-4">
        <Stat label="Scored answers" value={overall.attempts} />
        <Stat label="Overall accuracy" value={overall.accuracy === null ? '—' : `${overall.accuracy}%`} />
        <Stat label="Unseen core" value={unseenCore} />
        <Stat label="Sessions finished" value={history.length} />
      </Card>

      <section>
        <div className="mb-3 flex items-end justify-between gap-4">
          <h2 className="text-base font-semibold">Practice by category</h2>
          <span className="text-xs text-stone-500">{questions.length} questions</span>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {CATEGORIES.map((category) => {
            const progress = categoryProgress(category, stats)
            return (
              <button
                key={category}
                type="button"
                title={category}
                onClick={() => onSetup(category)}
                className="rounded-xl border border-stone-200 bg-white p-3 text-left transition-colors hover:border-indigo-300 hover:bg-indigo-50/40"
              >
                <span className="block text-sm font-medium leading-snug">
                  {CATEGORY_SHORT_LABELS[category]}
                </span>
                <span className="mt-1 block text-xs text-stone-500">
                  {progress.unseen} unseen · {progress.total} total
                </span>
                {progress.accuracy !== null && (
                  <span className="mt-0.5 block text-xs text-stone-400">{progress.accuracy}% accuracy</span>
                )}
              </button>
            )
          })}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-base font-semibold">Recent sessions</h2>
        {history.length === 0 ? (
          <p className="text-sm text-stone-500">Finish a session and it will show up here.</p>
        ) : (
          <Card className="divide-y divide-stone-100">
            {history.slice(0, 5).map((entry, index) => {
              const scored = entry.total > 0
              const accuracy = scored ? Math.round((entry.correct / entry.total) * 100) : 0
              const reflections = entry.reflections ?? 0
              return (
                <div key={`${entry.finishedAt}-${index}`} className="flex items-center justify-between gap-4 px-4 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{entry.label}</p>
                    <p className="text-xs text-stone-500">{formatDate(entry.finishedAt)}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-3">
                    <span className="text-sm tabular-nums text-stone-600">
                      {scored
                        ? `${entry.correct}/${entry.total}`
                        : `${reflections} reflection${reflections === 1 ? '' : 's'}`}
                    </span>
                    {scored ? (
                      <Pill tone={accuracyTone(accuracy)}>{accuracy}%</Pill>
                    ) : (
                      <Pill tone="indigo">Reflection</Pill>
                    )}
                  </div>
                </div>
              )
            })}
          </Card>
        )}
      </section>
    </div>
  )
}
