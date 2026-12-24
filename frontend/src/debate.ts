import type { Argument, CreateDebate, Debate, DebateState, SessionStatus, Workflow } from './types'

export const statuses: Record<SessionStatus, { label: string; color: string }> = {
  in_progress: { label: 'In progress', color: 'blue' },
  awaiting_input: { label: 'Awaiting input', color: 'amber' },
  completed: { label: 'Completed', color: 'green' },
  unknown: { label: 'Unknown status', color: 'muted' },
}

export function newDebate(id: string, input: CreateDebate): Debate {
  return {
    thread_id: id, status: 'in_progress', interrupt: null,
    state: {
      ...input, current_round: 0, messages: [], arguments: [], verdict: null,
      status: 'pending', moderator_feedback: '', moderator_decision: null,
      research_findings: '', research_sources: [], fact_checks: [], human_action: null,
      classification: null, answer: null, telemetry: [], claims: [],
    },
  }
}

function mergeBy<T>(previous: T[], incoming: T[] | undefined, key: (item: T) => string | number): T[] {
  if (!incoming?.length) return previous
  const items = new Map(previous.map((item) => [key(item), item]))
  for (const item of incoming) items.set(key(item), item)
  return [...items.values()]
}

export const argumentKey = (argument: Argument) => JSON.stringify([argument.round_number, argument.speaker, argument.position])

export function applyUpdate(state: DebateState, patch: Partial<DebateState>): DebateState {
  return {
    ...state,
    ...patch,
    arguments: mergeBy(state.arguments, patch.arguments, argumentKey),
    fact_checks: mergeBy(state.fact_checks, patch.fact_checks, (report) => report.round_number),
    messages: mergeBy(state.messages, patch.messages, (message) => message.id ?? JSON.stringify(message)),
    telemetry: state.telemetry || patch.telemetry ? mergeBy(state.telemetry ?? [], patch.telemetry, (event) => event.id) : undefined,
  }
}

export function workflow(state: DebateState): Workflow | null {
  return state.classification?.kind ?? (state.classification === undefined ? 'debate' : null)
}

export function safeUrl(input: string): URL | null {
  try {
    const url = new URL(input)
    return (url.protocol === 'http:' || url.protocol === 'https:') && !url.username && !url.password ? url : null
  } catch {
    return null
  }
}

const percentage = new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 1 })

export function percent(value: number | null | undefined): string {
  return value == null ? 'Unavailable' : percentage.format(value)
}

export function duration(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  return [Math.floor(seconds / 60), seconds % 60].map((value) => String(value).padStart(2, '0')).join(':')
}
