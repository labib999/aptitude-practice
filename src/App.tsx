import { useState } from 'react'
import { Home } from './components/Home'
import { Quiz } from './components/Quiz'
import { Results } from './components/Results'
import { Setup } from './components/Setup'
import { filterQuestions, isUnseen, mistakesFrom, questionById, questions } from './lib/questions'
import { createSession, getResult, labelForFilters, recordAnswer } from './lib/session'
import {
  loadHistory,
  loadSession,
  loadStats,
  saveHistory,
  saveSession,
  saveStats,
} from './lib/storage'
import type { Category, Filters, Session, SessionAnswer, SessionSummary, Stats } from './types'

type View = 'home' | 'setup' | 'quiz' | 'results'

export default function App() {
  const [stats, setStats] = useState<Stats>(loadStats)
  const [history, setHistory] = useState<SessionSummary[]>(loadHistory)
  const [session, setSession] = useState<Session | null>(loadSession)
  const [resultSession, setResultSession] = useState<Session | null>(null)
  const [setupCategory, setSetupCategory] = useState<Category | 'All'>('All')
  const [view, setView] = useState<View>('home')

  const inProgress = session && session.answers.length < session.questionIds.length ? session : null

  function begin(next: Session | null) {
    if (!next) return
    setSession(next)
    saveSession(next)
    setView('quiz')
  }

  function startQuickPractice() {
    const unseenCore = questions.filter(
      (question) => question.category !== 'Psychometric Practice' && isUnseen(question, stats),
    )
    begin(
      createSession(unseenCore, 10, stats, {
        showTimer: true,
        filters: null,
        label: 'Quick practice · unseen',
      }),
    )
  }

  function openSetup(category: Category | 'All' = 'All') {
    setSetupCategory(category)
    setView('setup')
  }

  function startFromSetup(filters: Filters, count: number, showTimer: boolean) {
    const pool = filterQuestions(filters, stats)
    begin(
      createSession(pool, count, stats, {
        showTimer,
        filters,
        label: labelForFilters(filters),
      }),
    )
  }

  function startMistakes() {
    const pool = mistakesFrom(stats)
    begin(
      createSession(pool, 10, stats, {
        showTimer: true,
        filters: null,
        label: 'Mistakes practice',
      }),
    )
  }

  function handleAnswer(answer: SessionAnswer, elapsedSeconds: number) {
    if (!session) return

    const updated: Session = {
      ...session,
      answers: [...session.answers, answer],
      elapsedSeconds,
    }
    setSession(updated)
    saveSession(updated)

    const question = questionById.get(answer.questionId)
    if (question && question.kind !== 'preference') {
      const nextStats = recordAnswer(stats, answer.questionId, answer.correct)
      setStats(nextStats)
      saveStats(nextStats)
    }
  }

  function finishSession(target: Session, elapsedSeconds: number) {
    const finished: Session = { ...target, elapsedSeconds }
    const result = getResult(finished)
    const summary: SessionSummary = {
      finishedAt: Date.now(),
      total: result.total,
      correct: result.correct,
      label: finished.label,
      reflections: result.reflections.length,
    }
    const nextHistory = [summary, ...history].slice(0, 20)

    setHistory(nextHistory)
    saveHistory(nextHistory)
    setResultSession(finished)
    setSession(null)
    saveSession(null)
    setView('results')
  }

  function handleFinish(elapsedSeconds: number) {
    if (session) finishSession(session, elapsedSeconds)
  }

  function handleExit(elapsedSeconds: number) {
    if (!session) return
    if (session.answers.length >= session.questionIds.length) {
      finishSession(session, elapsedSeconds)
      return
    }
    const updated: Session = { ...session, elapsedSeconds }
    setSession(updated)
    saveSession(updated)
    setView('home')
  }

  function retryMistakes() {
    if (!resultSession) return
    const result = getResult(resultSession)
    const pool = result.incorrect.map((entry) => entry.question)
    begin(
      createSession(pool, pool.length, stats, {
        showTimer: resultSession.showTimer,
        filters: null,
        label: 'Mistakes review',
      }),
    )
  }

  function goHome() {
    setView('home')
  }

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-20 border-b border-stone-200/80 bg-stone-50/85 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between px-4">
          <button
            type="button"
            onClick={goHome}
            className="flex items-center gap-2.5 rounded-lg text-sm font-semibold tracking-tight"
          >
            <span className="grid size-7 place-items-center rounded-lg bg-indigo-600 text-white">
              <svg
                viewBox="0 0 16 16"
                className="size-4"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                aria-hidden="true"
              >
                <path d="M3 12V8M8 12V4M13 12V6" />
              </svg>
            </span>
            Aptitude
          </button>

          {view !== 'home' && view !== 'quiz' && (
            <button
              type="button"
              onClick={goHome}
              className="rounded-lg px-2 py-1 text-sm text-stone-500 transition-colors hover:text-stone-900"
            >
              Home
            </button>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 pb-14 pt-6 sm:pt-10">
        {view === 'home' && (
          <Home
            stats={stats}
            history={history}
            session={inProgress}
            onQuickStart={startQuickPractice}
            onSetup={openSetup}
            onContinue={() => setView('quiz')}
            onMistakes={startMistakes}
          />
        )}

        {view === 'setup' && (
          <Setup
            initialCategory={setupCategory}
            stats={stats}
            onStart={startFromSetup}
            onCancel={goHome}
          />
        )}

        {view === 'quiz' && session && (
          <Quiz
            key={session.id}
            session={session}
            onAnswer={handleAnswer}
            onFinish={handleFinish}
            onExit={handleExit}
          />
        )}

        {view === 'results' && resultSession && (
          <Results
            session={resultSession}
            onRetryMistakes={retryMistakes}
            onNewPractice={() => openSetup('All')}
            onHome={goHome}
          />
        )}
      </main>
    </div>
  )
}
