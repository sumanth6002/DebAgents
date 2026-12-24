import { useState } from 'react'
import { ArrowRight, ChevronDown, CircleHelp, FileSearch, Waypoints } from 'lucide-react'
import type { Classification, ClarificationInput, DebateState, ResumeDebate, Workflow } from '../types'
import { AgentIcon } from './Pipeline'
import { classifications } from './Evidence'
import { Markdown, MarkdownList, SourceLink } from './Markdown'
import { Empty } from './Ui'

export const workflowLabels: Record<Workflow, string> = {
  debate: 'Debate', factual: 'Factual inquiry', clarification: 'Clarification',
}

export function QueryRoute({ classification }: { classification: Classification }) {
  const { kind, assumptions, reasoning } = classification
  return <details className="panel disclosure route-note">
    <summary><Waypoints size={15} aria-hidden="true" /><strong>{workflowLabels[kind]} path</strong><ChevronDown size={15} className="disclosure-chevron" aria-hidden="true" /></summary>
    <div className="disclosure-body"><Markdown>{reasoning}</Markdown>
      {assumptions.length > 0 && <div className="assumptions"><h3>Working assumptions</h3><MarkdownList items={assumptions} empty="" /></div>}
    </div>
  </details>
}

export function Clarification({ pending, disabled, submit }: {
  pending: ClarificationInput; disabled: boolean; submit: (input: ResumeDebate) => void;
}) {
  const [feedback, setFeedback] = useState('')
  return <form className="panel intervention" onSubmit={(event) => {
    event.preventDefault()
    if (feedback.trim() && !disabled) submit({ action: 'clarify', feedback: feedback.trim() })
  }}>
    <header className="intervention-head"><AgentIcon agent="clarification" /><div><h2>Clarification requested</h2><p>This inquiry is saved. You can return to it later.</p></div></header>
    <div className="intervention-body">
      <Markdown className="claim-text">{pending.question}</Markdown>
      <Markdown>{pending.reasoning}</Markdown>
      {pending.missing_criteria.length > 0 && <MarkdownList items={pending.missing_criteria} empty="" />}
      <div className="field"><div className="label-row"><label htmlFor="clarification-feedback">Your clarification</label><span className="counter">{feedback.length}/2000</span></div>
        <textarea id="clarification-feedback" maxLength={2000} required rows={2} value={feedback} onChange={(event) => setFeedback(event.target.value)} placeholder="Specify the criterion, scope, or time period…" />
      </div>
    </div>
    <footer className="intervention-actions"><button type="submit" className="button primary" disabled={disabled || !feedback.trim()}>Submit clarification <ArrowRight size={15} aria-hidden="true" /></button></footer>
  </form>
}

export function Investigation({ state, openEvidence }: { state: DebateState; openEvidence: () => void }) {
  const factual = state.claims?.filter((claim) => claim.kind === 'factual').length ?? 0
  if (!state.research_findings && !state.fact_checks.length) return (
    <Empty icon={<FileSearch size={23} />} title="Investigation">{state.classification?.kind === 'clarification'
      ? 'The workflow will be selected once the inquiry has enough detail.'
      : 'Research findings and verified claims will appear as the inquiry progresses.'}</Empty>
  )
  return <section className="panel detail-card inquiry-summary"><h2><FileSearch size={18} aria-hidden="true" /> Investigation</h2>
    <p>{state.research_sources.length} retrieved sources · {factual} extracted factual claims</p>
    {state.research_findings && <Markdown>{state.research_findings}</Markdown>}
    <button className="button secondary" type="button" onClick={openEvidence}>Explore evidence <ArrowRight size={15} aria-hidden="true" /></button>
  </section>
}

export function Answer({ state }: { state: DebateState }) {
  const answer = state.answer
  if (!answer) return <Empty icon={<CircleHelp size={23} />} title="Answer pending">The inquiry will synthesize an answer after claim verification.</Empty>
  const references = new Map<string, { title?: string | null; category?: string }>()
  const ids = new Set(answer.claim_ids)
  const findings = state.fact_checks.flatMap((report) => report.verifications)
    .filter((claim) => claim.claim_id && ids.has(claim.claim_id))
  for (const claim of findings) {
    for (const reference of claim.evidence_references) {
      references.set(reference.source_url, state.research_sources.find((source) => source.url === reference.source_url) ?? {})
    }
  }
  const primarySignal = [...references.values()].some((source) => ['government', 'institutional', 'academic', 'official_corporate'].includes(source.category ?? ''))
  return <section className="panel verdict-panel">
    <header className="verdict-head"><AgentIcon agent="answer" size={22} /><div><span className="eyebrow">Factual inquiry</span><h2>Answer</h2></div></header>
    <div className="verdict-body"><Markdown>{answer.summary}</Markdown>
      {!!state.classification?.assumptions.length && <div><h3>Scope and assumptions</h3><MarkdownList items={state.classification.assumptions} empty="" /></div>}
      {answer.limitations.length > 0 && <div><h3>Limitations</h3><MarkdownList items={answer.limitations} empty="" /></div>}
      {findings.length > 0 && <details className="argument-citations" open>
        <summary>Assessed findings <span className="count">{findings.length}</span><ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></summary>
        <ul className="answer-findings">{findings.map((claim) => <li key={claim.claim_id}>
          <span className={'badge tone-' + classifications[claim.verdict].tone}>{classifications[claim.verdict].label}</span>
          <Markdown>{claim.claim}</Markdown>
        </li>)}</ul>
      </details>}
      {references.size > 0 && <div><h3>Sources used in verified findings</h3><ul className="citation-list">
        {[...references].map(([url, source]) => <li key={url}><SourceLink url={url} title={source.title} /></li>)}
      </ul>{!primarySignal && <p className="field-hint">These links point to sources categorized as secondary or unclassified.</p>}</div>}
    </div>
  </section>
}
