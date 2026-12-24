import { lazy, Suspense, useEffect, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { ArrowRight, BarChart3, BookOpen, ChevronDown, Clock3, Download, Gavel, History, MessagesSquare, RefreshCw, SlidersHorizontal, Zap } from 'lucide-react'
import { duration, statuses, workflow } from '../debate'
import type { Debate, Evaluation, ResumeDebate } from '../types'
import type { LiveRun } from '../useWorkspace'
import { Evidence } from './Evidence'
import { Intervention } from './Intervention'
import { Answer, Clarification, Investigation, QueryRoute, workflowLabels } from './Inquiry'
import { Markdown, MarkdownList } from './Markdown'
import { agents, Pipeline } from './Pipeline'
import { Transcript } from './Transcript'
import { Notice, Spinner } from './Ui'
import { Verdict } from './Verdict'

const EvaluationView = lazy(() => import('./Evaluation'))
const tabs = [
  { id: 'transcript', label: 'Transcript', icon: MessagesSquare },
  { id: 'evidence', label: 'Evidence', icon: BookOpen },
  { id: 'verdict', label: 'Verdict', icon: Gavel },
  { id: 'evaluation', label: 'Evaluation', icon: BarChart3 },
] as const
type Tab = typeof tabs[number]['id']

function RunStatus({ run }: { run: LiveRun }) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(interval)
  }, [])
  const stage = run.activeNode ? agents[run.activeNode] : undefined
  const activity = run.reconciling ? 'Loading the saved checkpoint'
    : run.activity || (stage ? stage.name + ' is processing' : 'Waiting for the next graph update')
  return <div className="run-status"><span role="status"><Spinner size={16} /> {activity}</span><span className="timer" aria-label={`Elapsed execution time ${duration(now - run.startedAt)}`}><Clock3 size={14} aria-hidden="true" />{duration(now - run.startedAt)}</span></div>
}

function exportDebate(debate: Debate, evaluation?: Evaluation) {
  const payload = { ...debate, ...(evaluation ? { evaluation } : {}) }
  const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `debagents-${debate.thread_id.replace(/[^a-zA-Z0-9-]/g, '')}.json`
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

interface Props {
  debate: Debate
  run?: LiveRun
  runError?: string
  detailError?: string
  syncing: boolean
  busy: boolean
  evaluating: boolean
  evaluation?: Evaluation
  evaluationError?: string
  refresh: () => void
  recover: () => void
  resume: (input: ResumeDebate) => void
  evaluate: () => void
}

export default function DebatePage({ debate, run, runError, detailError, syncing, busy, evaluating, evaluation, evaluationError, refresh, recover, resume, evaluate }: Props) {
  const [tab, setTab] = useState<Tab>(debate.status === 'completed' ? 'verdict' : 'transcript')
  const { state } = debate
  const route = workflow(state)
  const pending = debate.interrupt
  const status = statuses[debate.status] ?? statuses.unknown
  const needsRecovery = debate.status === 'in_progress' && !run && !detailError

  function focusTab(next: Tab) {
    setTab(next)
    document.getElementById(`tab-${next}`)?.focus()
  }

  function tabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let destination: number
    switch (event.key) {
      case 'ArrowRight': destination = (index + 1) % tabs.length; break
      case 'ArrowLeft': destination = (index + tabs.length - 1) % tabs.length; break
      case 'Home': destination = 0; break
      case 'End': destination = tabs.length - 1; break
      default: return
    }
    event.preventDefault()
    focusTab(tabs[destination].id)
  }

  return (
    <div className="workspace-content debate-page">
      <header className="debate-header">
        <div className="debate-meta">
          <span className={`badge tone-${status.color}`}><i className={`status-dot tone-${status.color}`} aria-hidden="true" />{run && debate.status === 'in_progress' ? 'Live execution' : status.label}</span>
          {route && <span className="debate-mode">{workflowLabels[route]}</span>}
          {route === 'debate' && <>
            <span className="debate-mode">{state.human_intervention_enabled ? <SlidersHorizontal size={14} aria-hidden="true" /> : <Zap size={14} aria-hidden="true" />}{state.human_intervention_enabled ? 'Interactive' : 'Autonomous'}</span>
            <span className="debate-mode">{state.current_round} / {state.max_rounds} rounds</span>
          </>}
        </div>
        <div className="debate-title-row"><h1>{state.topic}</h1><div className="debate-actions">
          <button className="icon-button" type="button" aria-label="Reload saved debate" title="Reload saved debate" disabled={!!run || syncing} onClick={refresh}>{syncing ? <Spinner /> : <RefreshCw size={17} />}</button>
          <button type="button" className="button secondary" disabled={!!run || !!detailError || syncing} onClick={() => exportDebate(debate, evaluation)}><Download size={16} aria-hidden="true" /> Export JSON</button>
        </div></div>
        {state.context && <details className="debate-context"><summary>Debate context <ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></summary><p>{state.context}</p></details>}
      </header>
      {run && <RunStatus key={run.startedAt} run={run} />}
      {runError && <Notice>{runError}</Notice>}
      {detailError && <Notice action={<button type="button" className="button secondary compact" onClick={refresh} disabled={syncing}>Reload checkpoint</button>}>{detailError}</Notice>}
      {needsRecovery && (
        <section className="panel recovery"><span className="section-icon tone-blue"><History size={19} aria-hidden="true" /></span><div><h2>Resume from a checkpoint</h2><p>This debate has an incomplete execution. Recovery continues from the saved graph state when the server is idle.</p></div><button className="button secondary" type="button" onClick={recover} disabled={busy || syncing}>Recover debate <ArrowRight size={15} aria-hidden="true" /></button></section>
      )}
      <div className="debate-grid">
        <div className="debate-results content-stack">
          {debate.status === 'awaiting_input' && !run && pending && (pending.kind === 'clarification'
            ? <Clarification key={pending.question} pending={pending} submit={resume} disabled={busy || syncing || !!detailError} />
            : <Intervention key={pending.round} debate={debate} submit={resume} disabled={busy || syncing || !!detailError} />)}
          {state.classification && <QueryRoute classification={state.classification} />}
          {state.verdict && tab !== 'verdict' && <button type="button" className="panel verdict-shortcut compact-verdict" onClick={() => focusTab('verdict')}>
            <Gavel size={17} aria-hidden="true" /><span><strong>Final verdict</strong><small>{state.verdict.outcome === 'supports' ? 'Supports the proposition' : state.verdict.outcome === 'opposes' ? 'Opposes the proposition' : state.verdict.outcome === 'conditional' ? 'Conditional' : 'Inconclusive'}</small></span><ArrowRight size={16} aria-hidden="true" />
          </button>}
          <div className="tabs" role="tablist" aria-label="Debate views">
            {tabs.map(({ id, label, icon: Icon }, index) => (
              <button key={id} type="button" id={`tab-${id}`} role="tab" aria-selected={tab === id} aria-controls={`panel-${id}`}
                tabIndex={tab === id ? 0 : -1} onKeyDown={(event) => tabKey(event, index)} onClick={() => setTab(id)}>
                <Icon size={16} aria-hidden="true" />{route !== 'debate' && id === 'transcript' ? 'Investigation' : route !== 'debate' && id === 'verdict' ? 'Answer' : label}{id === 'evidence' && state.research_sources.length > 0 && <span className="count">{state.research_sources.length}</span>}
              </button>
            ))}
          </div>
          {tabs.map(({ id }) => <div key={id} hidden={tab !== id} role="tabpanel" aria-labelledby={`tab-${id}`} id={`panel-${id}`} tabIndex={0}>
            {tab === id && (
              id === 'transcript' ? route === 'debate'
                ? <Transcript state={state} openEvidence={() => focusTab('evidence')} openVerdict={() => focusTab('verdict')} live={!!run} />
                : <Investigation state={state} openEvidence={() => focusTab('evidence')} />
                : id === 'evidence' ? <Evidence state={state} />
                : id === 'verdict' ? route === 'debate' ? <Verdict verdict={state.verdict} /> : <Answer state={state} />
                : <Suspense fallback={<p className="live-caption" role="status"><Spinner /> Loading evaluation view…</p>}>
                  <EvaluationView complete={debate.status === 'completed'} result={evaluation} error={evaluationError} loading={evaluating} disabled={busy || syncing || !!detailError} run={evaluate} />
                </Suspense>
            )}
          </div>)}
        </div>
        <aside className="debate-rail" aria-label="Agent execution">
          <Pipeline debate={debate} run={run} />
          {state.moderator_decision && !debate.interrupt && <details className="panel disclosure moderator-note">
            <summary><span className="disclosure-title"><strong>Latest moderator review</strong><small>Recommends {state.moderator_decision.decision === 'continue' ? 'continuing' : 'finishing'}</small></span><ChevronDown className="disclosure-chevron" size={16} aria-hidden="true" /></summary>
            <div className="disclosure-body"><Markdown>{state.moderator_decision.reasoning}</Markdown>{state.moderator_decision.unresolved_issues.length > 0 && <><h3>Unresolved issues</h3><MarkdownList items={state.moderator_decision.unresolved_issues} empty="" /></>}</div>
          </details>}
        </aside>
      </div>
    </div>
  )
}
