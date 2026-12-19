import type { Session, SessionSummary, Stats } from '../types'

const STATS_KEY = 'apt.stats.v1'
const SESSION_KEY = 'apt.session.v1'
const HISTORY_KEY = 'apt.history.v1'

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // Storage may be unavailable (private mode, quota). The app still works in memory.
  }
}

function remove(key: string) {
  try {
    localStorage.removeItem(key)
  } catch {
    // Ignore storage failures.
  }
}

export const loadStats = () => read<Stats>(STATS_KEY, {})
export const saveStats = (stats: Stats) => write(STATS_KEY, stats)

export const loadSession = () => {
  const session = read<Session | null>(SESSION_KEY, null)
  // Sessions saved before the unseen filter existed do not have onlyUnseen.
  if (session?.filters && typeof session.filters.onlyUnseen !== 'boolean') {
    return { ...session, filters: { ...session.filters, onlyUnseen: false } }
  }
  return session
}
export const saveSession = (session: Session | null) => {
  if (session) write(SESSION_KEY, session)
  else remove(SESSION_KEY)
}

export const loadHistory = () => read<SessionSummary[]>(HISTORY_KEY, [])
export const saveHistory = (history: SessionSummary[]) => write(HISTORY_KEY, history)
