import { useRef, useState } from 'react'
import { ArrowRight, Flag, GitBranch, MessageSquare, Play } from 'lucide-react'
import type { Debate, HumanAction, ResumeDebate } from '../types'
import { Markdown, MarkdownList } from './Markdown'

export function Intervention({ debate, submit, disabled }: {
  debate: Debate; submit: (input: ResumeDebate) => void; disabled: boolean;
}) {
  const pending = debate.interrupt
  const [feedback, setFeedback] = useState('')
  const [invalid, setInvalid] = useState(false)
  const field = useRef<HTMLTextAreaElement>(null)
  if (!pending || pending.kind === 'clarification') return null

  function decide(action: HumanAction) {
    if (disabled) return
    if (action === 'redirect' && !feedback.trim()) {
      field.current?.focus()
      setInvalid(true)
      return
    }
    setInvalid(false)
    submit({ action, feedback: action === 'redirect' ? feedback.trim() : '' })
  }

  const issues = debate.state.moderator_decision?.unresolved_issues ?? []
  return (
    <section className="panel intervention" aria-labelledby="intervention-heading">
      <header className="intervention-head"><span className="section-icon tone-amber"><MessageSquare size={19} aria-hidden="true" /></span><div><h2 id="intervention-heading">Your input is requested</h2><p>Paused after round {pending.round} of {pending.max_rounds}. You can return to this saved session later.</p></div></header>
      <div className="intervention-body">
        <span className="badge tone-violet"><GitBranch size={14} aria-hidden="true" /> Moderator recommends {pending.recommendation === 'finish' ? 'finishing' : 'continuing'}</span>
        <Markdown>{pending.reasoning}</Markdown>
        {issues.length > 0 && <div><h3>Unresolved issues</h3><MarkdownList items={issues} empty="" /></div>}
        {pending.next_focus && <div><h3>Suggested next focus</h3><Markdown>{pending.next_focus}</Markdown></div>}
        <div className="field">
          <div className="label-row"><label htmlFor="intervention-feedback">Instructions for the next round</label><span className="counter">{feedback.length}/2000</span></div>
          <textarea id="intervention-feedback" ref={field} rows={2} maxLength={2000} value={feedback} aria-invalid={invalid} aria-describedby={invalid ? 'intervention-error' : 'intervention-hint'} onChange={(event) => { setFeedback(event.target.value); setInvalid(false) }} placeholder="Ask the agents to investigate a source, constraint, or unanswered question…" />
          {invalid ? <p id="intervention-error" className="field-error" role="alert">Enter instructions to redirect the debate.</p> : <p id="intervention-hint" className="field-hint">Select Redirect to apply these instructions.</p>}
        </div>
      </div>
      <footer className="intervention-actions">
        <button type="button" className="button primary" disabled={disabled} onClick={() => decide('continue')}><Play size={15} aria-hidden="true" /> Continue</button>
        <button type="button" className="button secondary" disabled={disabled} onClick={() => decide('redirect')}><ArrowRight size={16} aria-hidden="true" /> Redirect</button>
        <button type="button" className="button subtle" disabled={disabled} onClick={() => decide('finish')}><Flag size={15} aria-hidden="true" /> Finish debate</button>
      </footer>
    </section>
  )
}
