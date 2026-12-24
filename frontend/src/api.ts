import { readSse } from './sse'
import type { CreateDebate, Debate, Evaluation, ResumeDebate, Session, StreamEvent } from './types'

const apiBase = (import.meta.env.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000').replace(/\/+$/, '')
const threadPath = (id: string) => `/debates/${encodeURIComponent(id)}`

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request(path: string, options: RequestInit = {}): Promise<Response> {
  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, { cache: 'no-store', ...options })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new Error('Could not reach the DebAgents API. Check the connection and try again.')
  }
  if (response.ok) return response

  const payload: { detail?: unknown } | null = await response.json().catch(() => null)
  let message = `The API returned HTTP ${response.status}.`
  if (typeof payload?.detail === 'string') message = payload.detail
  if (Array.isArray(payload?.detail)) {
    message = payload.detail.map((issue) => {
      const field = Array.isArray(issue.loc) ? issue.loc.slice(1).join(' ').replaceAll('_', ' ') : ''
      return [field, issue.msg].filter(Boolean).join(' · ')
    }).filter(Boolean).join('. ') || message
  }
  throw new ApiError(message, response.status)
}

async function json<T>(path: string, options?: RequestInit): Promise<T> {
  return (await request(path, options)).json() as Promise<T>
}

export const api = {
  health: (signal: AbortSignal) => json<{ status: string }>('/health', { signal }),
  sessions: (signal: AbortSignal) => json<Session[]>('/debates', { signal }),
  debate: (id: string, signal?: AbortSignal) => json<Debate>(threadPath(id), { signal }),
  evaluate: (id: string, signal: AbortSignal) => json<Evaluation>(`${threadPath(id)}/evaluate`, { method: 'POST', signal }),
}

export type RunRequest =
  | { kind: 'create'; input: CreateDebate }
  | { kind: 'resume'; debate: Debate; input: ResumeDebate }
  | { kind: 'recover'; debate: Debate }

export async function* streamDebate(run: RunRequest, signal: AbortSignal): AsyncGenerator<StreamEvent> {
  const path = run.kind === 'create' ? '/debates' : `${threadPath(run.debate.thread_id)}/${run.kind}`
  const input = run.kind === 'recover' ? undefined : run.input
  const response = await request(path, {
    method: 'POST',
    signal,
    headers: { Accept: 'text/event-stream', ...(input && { 'Content-Type': 'application/json' }) },
    body: input ? JSON.stringify(input) : undefined,
  })
  if (!response.body || !response.headers.get('content-type')?.includes('text/event-stream')) {
    throw new Error('The API did not return a debate event stream.')
  }

  for await (const { event, data } of readSse(response.body)) {
    switch (event) {
      case 'started':
      case 'node_started':
      case 'activity':
      case 'node_update':
      case 'awaiting_input':
      case 'finished':
      case 'error': {
        const payload: unknown = JSON.parse(data)
        if (typeof payload !== 'object' || payload === null || Array.isArray(payload)) {
          throw new Error('The API sent an invalid debate event.')
        }
        const fields = payload as Record<string, unknown>
        const valid = event === 'activity' ? typeof fields.message === 'string'
          : event === 'node_started' || event === 'node_update' ? typeof fields.node === 'string'
          : typeof fields.thread_id === 'string'
        if (!valid) throw new Error('The API sent an invalid debate event.')
        yield { type: event, data: payload } as StreamEvent
        break
      }
    }
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'An unexpected error occurred.'
}
