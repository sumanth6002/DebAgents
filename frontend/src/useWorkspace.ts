import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, errorMessage, streamDebate } from './api'
import type { RunRequest } from './api'
import { applyUpdate, newDebate } from './debate'
import type { StageId, Debate, Evaluation, Session } from './types'

export interface LiveRun {
  kind: RunRequest['kind']
  id: string | null
  startedAt: number
  activeNode: StageId | null
  round: number
  activity: string
  reconciling: boolean
}

function readRoute(): string | null {
  const match = /^#\/debates\/([^/]+)$/.exec(window.location.hash)
  try {
    return match ? decodeURIComponent(match[1]) : null
  } catch {
    return null
  }
}

export function useWorkspace() {
  const [id, setId] = useState(readRoute)
  const route = useRef(id)
  const [sessions, setSessions] = useState<Session[]>([])
  const [historyLoading, setHistoryLoading] = useState(true)
  const [historyError, setHistoryError] = useState('')
  const [health, setHealth] = useState<'checking' | 'online' | 'offline'>('checking')
  const [debates, setDebates] = useState<Record<string, Debate>>({})
  const [detailLoading, setDetailLoading] = useState<string | null>(id)
  const [detailError, setDetailError] = useState<Record<string, string>>({})
  const [evaluations, setEvaluations] = useState<Record<string, Evaluation>>({})
  const [evaluationError, setEvaluationError] = useState<Record<string, string>>({})
  const [evaluating, setEvaluating] = useState<string | null>(null)
  const [run, setRun] = useState<LiveRun | null>(null)
  const [runError, setRunError] = useState<Record<string, string>>({})
  const [reload, setReload] = useState(0)
  const historyRequest = useRef<AbortController | null>(null)
  const operation = useRef<AbortController | null>(null)
  const runningId = useRef<string | null>(null)

  const save = useCallback((debate: Debate) => {
    setDebates((previous) => ({ ...previous, [debate.thread_id]: debate }))
  }, [])

  const navigate = useCallback((next: string | null) => {
    if (route.current === next) return
    const path = next ? `#/debates/${encodeURIComponent(next)}` : window.location.pathname + window.location.search
    window.history.pushState(null, '', path)
    route.current = next
    setId(next)
  }, [])

  const refreshHistory = useCallback(async () => {
    historyRequest.current?.abort()
    const controller = new AbortController()
    historyRequest.current = controller
    setHistoryLoading(true)
    setHistoryError('')
    try {
      const items = await api.sessions(controller.signal)
      if (!controller.signal.aborted) setSessions(items)
    } catch (error) {
      if (!controller.signal.aborted) setHistoryError(errorMessage(error))
    } finally {
      if (!controller.signal.aborted) setHistoryLoading(false)
    }
  }, [])

  useEffect(() => {
    const onLocation = () => {
      route.current = readRoute()
      setId(route.current)
    }
    window.addEventListener('popstate', onLocation)
    window.addEventListener('hashchange', onLocation)
    void refreshHistory()
    return () => {
      window.removeEventListener('popstate', onLocation)
      window.removeEventListener('hashchange', onLocation)
      historyRequest.current?.abort()
      operation.current?.abort()
    }
  }, [refreshHistory])

  useEffect(() => {
    let disposed = false
    let current: AbortController | undefined
    const check = async () => {
      const controller = new AbortController()
      current = controller
      const timeout = window.setTimeout(() => controller.abort(), 8000)
      try {
        const result = await api.health(controller.signal)
        if (!disposed) setHealth(result.status === 'healthy' ? 'online' : 'offline')
      } catch {
        if (!disposed) setHealth('offline')
      } finally {
        window.clearTimeout(timeout)
      }
    }
    void check()
    const interval = window.setInterval(() => void check(), 30_000)
    return () => {
      disposed = true
      current?.abort()
      window.clearInterval(interval)
    }
  }, [])

  useEffect(() => {
    if (!id || id === runningId.current) {
      setDetailLoading(null)
      return
    }
    const controller = new AbortController()
    setDetailLoading(id)
    setDetailError((previous) => ({ ...previous, [id]: '' }))
    void api.debate(id, controller.signal).then((debate) => {
      if (!controller.signal.aborted && runningId.current !== id) save(debate)
    }).catch((error: unknown) => {
      if (!controller.signal.aborted && runningId.current !== id) {
        setDetailError((previous) => ({ ...previous, [id]: errorMessage(error) }))
      }
    }).finally(() => {
      if (!controller.signal.aborted) setDetailLoading(null)
    })
    return () => controller.abort()
  }, [id, reload, save])

  async function execute(request: RunRequest) {
    if (operation.current) return
    const controller = new AbortController()
    operation.current = controller
    const origin = route.current
    let snapshot = request.kind === 'create' ? null : request.debate
    let thread = snapshot?.thread_id ?? null
    let progress: LiveRun = {
      kind: request.kind, id: thread, startedAt: Date.now(), activeNode: null, reconciling: false,
      round: 0, activity: '',
    }
    runningId.current = thread
    setRun(progress)
    setRunError((previous) => ({ ...previous, [thread ?? '']: '' }))
    let terminal = false
    let problem = ''
    let sawNode = false

    try {
      for await (const event of streamDebate(request, controller.signal)) {
        switch (event.type) {
          case 'started':
            thread = event.data.thread_id
            runningId.current = thread
            if (request.kind === 'create') {
              snapshot = newDebate(thread, request.input)
              progress = { ...progress, id: thread }
              if (route.current === origin) navigate(thread)
            } else if (snapshot) {
              snapshot = { ...snapshot, status: 'in_progress', interrupt: null }
            }
            break
          case 'node_started':
            progress = { ...progress, activeNode: event.data.node, round: event.data.round, activity: '' }
            break
          case 'activity':
            progress = { ...progress, activity: event.data.message }
            break
          case 'node_update':
            if (snapshot && event.data.data) {
              const state = applyUpdate(snapshot.state, event.data.data)
              snapshot = { ...snapshot, state }
              if (progress.activeNode === event.data.node) progress = { ...progress, activeNode: null, activity: '' }
              if (!sawNode && request.kind === 'create') void refreshHistory()
              sawNode = true
            }
            break
          case 'awaiting_input':
            if (snapshot) snapshot = { ...snapshot, status: 'awaiting_input', interrupt: event.data.interrupt }
            terminal = true
            break
          case 'finished':
            if (snapshot) snapshot = { ...snapshot, status: event.data.status, interrupt: null }
            terminal = true
            break
          case 'error':
            thread = event.data.thread_id || thread
            throw new Error(event.data.message || 'Debate execution failed.')
        }
        if (snapshot) save(snapshot)
        setRun(terminal ? { ...progress, activeNode: null, activity: '', reconciling: true } : progress)
        if (terminal) break
      }
      if (!terminal) problem = 'The live connection closed before the debate reported its next state.'
    } catch (error) {
      if (!controller.signal.aborted) problem = errorMessage(error)
    } finally {
      if (thread && !controller.signal.aborted) {
        setRun({ ...progress, id: thread, activeNode: null, activity: '', reconciling: true })
        try {
          const saved = await api.debate(thread, controller.signal)
          if (!controller.signal.aborted) {
            save(saved)
            setDetailError((previous) => ({ ...previous, [saved.thread_id]: '' }))
          }
        } catch (error) {
          if (!controller.signal.aborted) {
            const detail = error instanceof ApiError && error.status === 404
              ? 'No saved checkpoint is available for this debate.'
              : `Could not reload the saved checkpoint. ${errorMessage(error)}`
            const key = thread
            setDetailError((previous) => ({ ...previous, [key]: detail }))
          }
        }
        if (!controller.signal.aborted) void refreshHistory()
      }
      if (!controller.signal.aborted) {
        const key = thread ?? ''
        setRunError((previous) => ({ ...previous, [key]: problem }))
        setRun(null)
      }
      if (operation.current === controller) {
        runningId.current = null
        operation.current = null
      }
    }
  }

  async function evaluate(thread: string) {
    if (operation.current) return
    const controller = new AbortController()
    operation.current = controller
    setEvaluating(thread)
    setEvaluationError((previous) => ({ ...previous, [thread]: '' }))
    try {
      const result = await api.evaluate(thread, controller.signal)
      if (!controller.signal.aborted) setEvaluations((previous) => ({ ...previous, [thread]: result }))
    } catch (error) {
      if (!controller.signal.aborted) setEvaluationError((previous) => ({ ...previous, [thread]: errorMessage(error) }))
    } finally {
      if (operation.current === controller) operation.current = null
      if (!controller.signal.aborted) setEvaluating(null)
    }
  }

  return {
    id, navigate, sessions, historyLoading, historyError, refreshHistory, health,
    debate: id ? debates[id] : undefined, detailLoading: detailLoading === id && !!id,
    detailError: id ? detailError[id] : '', refreshDebate: () => setReload((previous) => previous + 1),
    run, runError: runError[id ?? ''], execute, busy: !!run || !!evaluating,
    evaluate, evaluating: evaluating === id && !!id, evaluation: id ? evaluations[id] : undefined,
    evaluationError: id ? evaluationError[id] : '',
  }
}
