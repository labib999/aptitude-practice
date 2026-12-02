import { useEffect, useRef, useState } from 'react'
import { formatClock, formatDuration } from '../lib/format'
import { questionById } from '../lib/questions'
import { difficultyTone } from '../lib/tone'
import type { Session, SessionAnswer } from '../types'
import {
  ArrowRightIcon,
  BulbIcon,
  Button,
  Card,
  CheckIcon,
  CrossIcon,
  Pill,
  ProgressBar,
} from './ui'

const LETTERS = ['A', 'B', 'C', 'D']

interface QuizProps {
  session: Session
  onAnswer: (answer: SessionAnswer, elapsedSeconds: number) => void
  onFinish: (elapsedSeconds: number) => void
  onExit: (elapsedSeconds: number) => void
}

export function Quiz({ session, onAnswer, onFinish, onExit }: QuizProps) {
  const [index, setIndex] = useState(session.answers.length)
  const [elapsed, setElapsed] = useState(session.elapsedSeconds)
  const [questionSeconds, setQuestionSeconds] = useState(0)
  const [hintOpen, setHintOpen] = useState(false)

  const baseRef = useRef(session.elapsedSeconds)
  const startRef = useRef(0)
  const feedbackRef = useRef<HTMLDivElement>(null)

  const total = session.questionIds.length
  const question = questionById.get(session.questionIds[index])
  const answered = session.answers[index]
  const isLast = index === total - 1

  useEffect(() => {
    if (startRef.current === 0) startRef.current = Date.now()

    const tick = () => {
      const seconds = Math.floor((Date.now() - startRef.current) / 1000)
      setQuestionSeconds(seconds)
      setElapsed(baseRef.current + seconds)
    }
    tick()
    const timer = window.setInterval(tick, 500)
    return () => window.clearInterval(timer)
  }, [index])

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [index])

  useEffect(() => {
    if (!answered || window.innerWidth >= 640) return
    feedbackRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [answered])

  function select(optionIndex: number) {
    if (answered || !question) return
    onAnswer(
      {
        questionId: question.id,
        selectedIndex: optionIndex,
        correct: optionIndex === question.correctIndex,
        seconds: Math.max(1, questionSeconds),
        hintUsed: hintOpen,
      },
      elapsed,
    )
  }

  function next() {
    if (!answered) return
    if (isLast) {
      onFinish(elapsed)
      return
    }
    baseRef.current = elapsed
    startRef.current = Date.now()
    setElapsed(elapsed)
    setQuestionSeconds(0)
    setHintOpen(false)
    setIndex((current) => current + 1)
  }

  useEffect(() => {
    function handleKey(event: KeyboardEvent) {
      if (event.metaKey || event.ctrlKey || event.altKey || !question) return

      if (answered) {
        if (event.key === 'Enter') {
          event.preventDefault()
          next()
        }
        return
      }

      const key = event.key.toLowerCase()
      if (key === '1' || key === '2' || key === '3' || key === '4') {
        event.preventDefault()
        select(Number(key) - 1)
      } else if (key === 'a' || key === 'b' || key === 'c' || key === 'd') {
        event.preventDefault()
        select('abcd'.indexOf(key))
      } else if (key === 'h') {
        setHintOpen((open) => !open)
      }
    }

    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  })

  if (!question) {
    return (
      <div className="py-16 text-center">
        <p className="text-sm text-stone-600">This question could not be loaded.</p>
        <Button variant="secondary" className="mt-4 h-10" onClick={() => onExit(elapsed)}>
          Back home
        </Button>
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-center justify-between gap-3 text-sm">
        <button
          type="button"
          onClick={() => onExit(elapsed)}
          className="-ml-2 flex h-10 items-center rounded-lg px-2 text-stone-500 transition-colors hover:bg-stone-100 hover:text-stone-800"
        >
          ← Exit
        </button>
        <span className="font-medium text-stone-700">
          {index + 1} of {total}
        </span>
        <span className="min-w-12 text-right tabular-nums text-stone-500">
          {session.showTimer ? formatClock(elapsed) : ''}
        </span>
      </div>

      <div className="mt-2">
        <ProgressBar value={index + (answered ? 1 : 0)} max={total} />
      </div>

      <Card className="mt-5 p-4 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          <Pill tone="indigo">{question.category}</Pill>
          <Pill tone={difficultyTone(question.difficulty)}>{question.difficulty}</Pill>
          <span className="text-xs text-stone-500">{question.topic}</span>
        </div>
        <p className="mt-1.5 text-xs text-stone-500">
          ~{formatDuration(question.estimatedTimeSeconds)} · {question.paperAllowed ? 'Paper allowed' : 'No paper'} ·{' '}
          {question.calculatorAllowed ? 'Calculator allowed' : 'No calculator'}
        </p>

        <h1 className="mt-4 text-lg font-medium leading-relaxed tracking-tight text-stone-900 sm:text-xl">
          {question.question}
        </h1>

        {!answered && (
          <div className="mt-4">
            {hintOpen ? (
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm leading-relaxed text-amber-900">
                <span className="font-semibold">Hint: </span>
                {question.hint}
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setHintOpen(true)}
                className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-stone-200 px-3 text-sm font-medium text-indigo-600 transition-colors hover:border-indigo-200 hover:bg-indigo-50/50 hover:text-indigo-800"
              >
                <BulbIcon />
                Show hint
                <span className="hidden text-xs font-normal text-stone-500 sm:inline">(H)</span>
              </button>
            )}
          </div>
        )}

        <div className="mt-5 space-y-2.5" role="group" aria-label="Answer options">
          {question.options.map((option, optionIndex) => {
            let container =
              'border-stone-200 bg-white hover:border-indigo-300 hover:bg-indigo-50/40'
            let badge = 'border-stone-200 bg-stone-100 text-stone-600'

            if (answered) {
              if (optionIndex === question.correctIndex) {
                container = 'border-emerald-400 bg-emerald-50'
                badge = 'border-emerald-600 bg-emerald-600 text-white'
              } else if (optionIndex === answered.selectedIndex) {
                container = 'border-rose-400 bg-rose-50'
                badge = 'border-rose-600 bg-rose-600 text-white'
              } else {
                container = 'border-stone-200 bg-white opacity-60'
                badge = 'border-stone-200 bg-stone-100 text-stone-400'
              }
            }

            return (
              <button
                key={optionIndex}
                type="button"
                disabled={Boolean(answered)}
                onClick={() => select(optionIndex)}
                className={`flex w-full items-start gap-3 rounded-xl border px-3.5 py-3.5 text-left text-sm leading-relaxed transition-colors disabled:cursor-default sm:text-[15px] ${container}`}
              >
                <span
                  className={`mt-0.5 grid size-6 shrink-0 place-items-center rounded-md border text-xs font-semibold ${badge}`}
                >
                  {LETTERS[optionIndex]}
                </span>
                <span className="flex-1">{option}</span>
                {answered && optionIndex === question.correctIndex && (
                  <CheckIcon className="mt-0.5 size-5 shrink-0 text-emerald-600" />
                )}
                {answered && optionIndex === answered.selectedIndex && !answered.correct && (
                  <CrossIcon className="mt-0.5 size-5 shrink-0 text-rose-600" />
                )}
              </button>
            )
          })}
        </div>

        {answered && (
          <div ref={feedbackRef} className="mt-5 scroll-mt-20 space-y-4" aria-live="polite">
            <div
              className={`rounded-xl border px-4 py-3.5 ${
                answered.correct ? 'border-emerald-200 bg-emerald-50' : 'border-rose-200 bg-rose-50'
              }`}
            >
              <p
                className={`flex items-center gap-2 text-sm font-semibold ${
                  answered.correct ? 'text-emerald-800' : 'text-rose-800'
                }`}
              >
                {answered.correct ? <CheckIcon className="size-4" /> : <CrossIcon className="size-4" />}
                {answered.correct ? 'Correct' : 'Not quite'}
              </p>
              {!answered.correct && (
                <p className="mt-2 text-sm text-stone-800">
                  <span className="font-medium">Correct answer:</span> {question.options[question.correctIndex]}
                </p>
              )}
              <p className="mt-2 text-sm leading-relaxed text-stone-700">{question.explanation}</p>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <p className="hidden text-xs text-stone-500 sm:block">
                Press Enter for the next question
              </p>
              <Button className="h-12 w-full text-base sm:h-11 sm:w-auto sm:px-6 sm:text-sm" onClick={next}>
                {isLast ? 'See results' : 'Next question'}
                <ArrowRightIcon />
              </Button>
            </div>
          </div>
        )}

        {!answered && (
          <p className="mt-5 hidden text-xs text-stone-500 sm:block">
            Tip: press 1–4 or A–D to answer, H for a hint.
          </p>
        )}
      </Card>
    </div>
  )
}
