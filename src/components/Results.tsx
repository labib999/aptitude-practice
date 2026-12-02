import { formatDuration } from '../lib/format'
import { getResult } from '../lib/session'
import { difficultyTone } from '../lib/tone'
import type { Question, Session, SessionAnswer } from '../types'
import { Button, Card, CheckIcon, Pill } from './ui'

interface ResultsProps {
  session: Session
  onRetryMistakes: () => void
  onNewPractice: () => void
  onHome: () => void
}

function Passage({ question }: { question: Question }) {
  if (!question.passage) return null
  return (
    <div className="mt-3 rounded-lg border border-stone-200 bg-stone-50 px-3 py-2 text-sm leading-relaxed text-stone-700 whitespace-pre-line">
      {question.passage}
    </div>
  )
}

function FeedbackNote({ question, answer }: { question: Question; answer: SessionAnswer }) {
  const note = question.optionFeedback?.[answer.selectedIndex]
  if (!note) return null
  return (
    <p className="mt-2 rounded-lg bg-white/70 px-3 py-2 text-sm leading-relaxed text-stone-700">
      <span className="font-medium">On your choice: </span>
      {note}
    </p>
  )
}

function IncorrectCard({ question, answer }: { question: Question; answer: SessionAnswer }) {
  const isSj = question.kind === 'sj'
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Pill tone="red">{isSj ? 'Not the strongest response' : 'Incorrect'}</Pill>
        <span className="text-xs text-stone-500">
          {question.category} · {question.difficulty}
        </span>
      </div>
      <Passage question={question} />
      <p className="mt-3 text-sm font-medium leading-relaxed">{question.question}</p>
      <div className="mt-3 space-y-1.5 text-sm leading-relaxed">
        <p className="text-rose-700">
          <span className="font-medium">Your answer:</span> {question.options[answer.selectedIndex]}
        </p>
        <p className="text-emerald-700">
          <span className="font-medium">{isSj ? 'Most effective response:' : 'Correct answer:'}</span>{' '}
          {question.options[question.correctIndex]}
        </p>
      </div>
      <FeedbackNote question={question} answer={answer} />
      <p className="mt-3 border-t border-stone-100 pt-3 text-sm leading-relaxed text-stone-600">
        {question.explanation}
      </p>
    </Card>
  )
}

function CorrectRow({ question, answer }: { question: Question; answer: SessionAnswer }) {
  return (
    <details className="group rounded-xl border border-stone-200 bg-white">
      <summary className="flex cursor-pointer list-none items-center gap-2.5 px-4 py-3 text-sm">
        <CheckIcon className="size-4 shrink-0 text-emerald-600" />
        <span className="min-w-0 flex-1 truncate font-medium">{question.question}</span>
        <Pill tone={difficultyTone(question.difficulty)}>{question.difficulty}</Pill>
        <span className="text-stone-400 transition-transform group-open:rotate-90">›</span>
      </summary>
      <div className="border-t border-stone-100 px-4 py-3">
        <Passage question={question} />
        <p className="mt-2 text-sm leading-relaxed">
          <span className="font-medium text-emerald-700">
            {question.kind === 'sj' ? 'Most effective response:' : 'Answer:'}
          </span>{' '}
          {question.options[answer.selectedIndex]}
        </p>
        <FeedbackNote question={question} answer={answer} />
        <p className="mt-2 text-sm leading-relaxed text-stone-600">{question.explanation}</p>
      </div>
    </details>
  )
}

function ReflectionCard({ question, answer }: { question: Question; answer: SessionAnswer }) {
  const note = question.optionFeedback?.[answer.selectedIndex]
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Pill tone="indigo">Reflection</Pill>
        <span className="text-xs text-stone-500">{question.topic}</span>
      </div>
      <p className="mt-3 text-sm font-medium leading-relaxed">{question.question}</p>
      <p className="mt-2 text-sm leading-relaxed text-stone-700">
        <span className="font-medium">Your response:</span> {question.options[answer.selectedIndex]}
      </p>
      {note && (
        <p className="mt-3 rounded-lg bg-indigo-50 px-3 py-2 text-sm leading-relaxed text-stone-700">
          <span className="font-medium">What this may suggest: </span>
          {note}
        </p>
      )}
      <p className="mt-3 border-t border-stone-100 pt-3 text-sm leading-relaxed text-stone-600">
        {question.explanation}
      </p>
    </Card>
  )
}

function feedbackCopy(accuracy: number): string {
  if (accuracy >= 80) return 'Strong session. Keep the momentum going.'
  if (accuracy >= 60) return 'Solid work. Review the misses while they are fresh.'
  return 'Good practice. The questions you missed are the ones worth revisiting.'
}

export function Results({ session, onRetryMistakes, onNewPractice, onHome }: ResultsProps) {
  const result = getResult(session)
  const hasScored = result.total > 0
  const hasMistakes = result.incorrect.length > 0
  const hasReflections = result.reflections.length > 0

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-indigo-600">{session.label}</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Session complete</h1>
      </div>

      <Card className="p-5 sm:p-6">
        <div className="flex flex-wrap items-end justify-between gap-5">
          <div>
            <p className="text-sm text-stone-500">{hasScored ? 'Score' : 'Reflections completed'}</p>
            <p className="mt-1 text-4xl font-semibold tabular-nums tracking-tight">
              {hasScored ? result.correct : result.reflections.length}
              <span className="text-xl font-normal text-stone-400">
                {hasScored ? ` / ${result.total}` : ` / ${result.answered}`}
              </span>
            </p>
          </div>
          <div className="flex gap-8 text-sm">
            {hasScored && (
              <div>
                <p className="text-stone-500">Accuracy</p>
                <p className="mt-1 text-xl font-semibold tabular-nums">{result.accuracy}%</p>
              </div>
            )}
            <div>
              <p className="text-stone-500">Time</p>
              <p className="mt-1 text-xl font-semibold tabular-nums">{formatDuration(result.seconds)}</p>
            </div>
          </div>
        </div>
        <p className="mt-4 text-sm text-stone-600">
          {hasScored
            ? feedbackCopy(result.accuracy)
            : 'Use the reflection notes to notice patterns in how you prefer to work. There is no score to optimise.'}
        </p>
        {hasScored && hasReflections && (
          <p className="mt-2 text-xs text-stone-500">
            This session also included {result.reflections.length} unscored reflection
            {result.reflections.length === 1 ? '' : 's'}.
          </p>
        )}
      </Card>

      <div className="flex flex-col gap-2 sm:flex-row">
        {hasScored && hasMistakes && (
          <Button className="h-11 sm:flex-1" onClick={onRetryMistakes}>
            Practice mistakes ({result.incorrect.length})
          </Button>
        )}
        <Button variant="secondary" className="h-11 sm:flex-1" onClick={onNewPractice}>
          New practice
        </Button>
        <Button variant="ghost" className="h-11" onClick={onHome}>
          Home
        </Button>
      </div>

      <section>
        <h2 className="text-base font-semibold">Review</h2>
        {hasScored && hasMistakes ? (
          <div className="mt-3 space-y-3">
            {result.incorrect.map(({ question, answer }) => (
              <IncorrectCard key={question.id} question={question} answer={answer} />
            ))}
          </div>
        ) : hasScored ? (
          <Card className="mt-3 p-4 text-sm text-stone-600">No incorrect answers this time.</Card>
        ) : null}

        {hasReflections && (
          <div className="mt-6">
            <h3 className="mb-2 text-sm font-medium text-stone-600">Reflections</h3>
            <div className="space-y-3">
              {result.reflections.map(({ question, answer }) => (
                <ReflectionCard key={question.id} question={question} answer={answer} />
              ))}
            </div>
          </div>
        )}

        {result.correctList.length > 0 && (
          <div className="mt-6">
            <h3 className="mb-2 text-sm font-medium text-stone-600">Correct or strongest responses</h3>
            <div className="space-y-2">
              {result.correctList.map(({ question, answer }) => (
                <CorrectRow key={question.id} question={question} answer={answer} />
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  )
}
