import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowDownRight, ArrowUpRight, Bookmark, ChevronDown, Cpu, Factory, FilePenLine, Play, SlidersHorizontal, Waypoints, Zap } from 'lucide-react'
import { AgentIcon, Pipeline } from './Pipeline'
import { Notice, Spinner } from './Ui'
import type { CreateDebate } from '../types'

const examples = [
  { icon: Cpu, label: 'Factual question', topic: 'Is an average car smaller than an average Airbus plane?' },
  { icon: Factory, label: 'Debatable proposition', topic: 'Should governments expand nuclear energy?' },
  { icon: Bookmark, label: 'Ambiguous question', topic: 'Which country is the richest?' },
]

function Hero() {
  return (
    <section className="hero" aria-labelledby="create-heading">
      <div className="hero-copy">
        <div className="eyebrow hero-label"><span /> Multi-agent reasoning workspace</div>
        <h1 id="create-heading">Start a new inquiry<span>.</span></h1>
        <p>Research a factual question or examine a proposition through structured debate and source verification.</p>
      </div>
      <div className="hero-art" aria-hidden="true">
        <div className="hero-grid" />
        <div className="network">
          <div className="network-ring ring-outer" /><div className="network-ring ring-inner" />
          <div className="network-link link-1" /><div className="network-link link-2" /><div className="network-link link-3" />
          <div className="network-link link-4" /><div className="network-link link-5" /><div className="network-link link-6" />
          <div className="network-node node-1"><AgentIcon agent="researcher" size={15} /></div>
          <div className="network-node node-2"><AgentIcon agent="proponent" size={15} /></div>
          <div className="network-node node-3"><AgentIcon agent="opponent" size={15} /></div>
          <div className="network-node node-4"><AgentIcon agent="fact_checker" size={15} /></div>
          <div className="network-node node-5"><AgentIcon agent="moderator" size={15} /></div>
          <div className="network-node node-6"><AgentIcon agent="judge" size={15} /></div>
          <div className="network-core"><Waypoints size={29} strokeWidth={1.55} /></div>
        </div>
      </div>
    </section>
  )
}

export function CreatePage({ submit, busy, starting, error }: {
  submit: (input: CreateDebate) => void; busy: boolean; starting: boolean; error?: string;
}) {
  const [topic, setTopic] = useState('')
  const [context, setContext] = useState('')
  const [rounds, setRounds] = useState(3)
  const [interactive, setInteractive] = useState(true)
  const [validation, setValidation] = useState('')
  const topicRef = useRef<HTMLTextAreaElement>(null)

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (topic.trim().length < 3) {
      setValidation('Enter a question or proposition with at least 3 characters.')
      topicRef.current?.focus()
      return
    }
    setValidation('')
    submit({ topic: topic.trim(), context: context.trim(), max_rounds: rounds, human_intervention_enabled: interactive })
  }

  return (
    <div className="workspace-content create-page">
      <Hero />
      <div className="setup-grid">
        <section className="panel setup" aria-labelledby="setup-heading">
          <div className="setup-head">
            <span className="section-icon accent-icon"><FilePenLine size={19} aria-hidden="true" /></span>
            <div><h2 id="setup-heading">Inquiry setup</h2><p>The query determines which workflow runs.</p></div>
          </div>
          <form onSubmit={start} noValidate>
            <div className="setup-fields">
              <div className="field">
                <div className="label-row"><label htmlFor="topic">Question or proposition <span className="required-mark" aria-hidden="true">*</span></label><span className="counter">{topic.length}/500</span></div>
                <textarea id="topic" ref={topicRef} rows={2} maxLength={500} required value={topic}
                  aria-invalid={!!validation} aria-describedby={validation ? 'topic-error' : undefined}
                  onChange={(event) => { setTopic(event.target.value); setValidation('') }}
                  placeholder="e.g. Should cities make public transit free?" />
                {validation && <p id="topic-error" className="field-error" role="alert">{validation}</p>}
              </div>
              <div className="field">
                <div className="label-row"><label htmlFor="context">Additional context <span className="optional">Optional</span></label>{context.length > 0 && <span className="counter">{context.length}/4000</span>}</div>
                <textarea id="context" rows={2} maxLength={4000} value={context} onChange={(event) => setContext(event.target.value)} placeholder="Add relevant background, constraints, or what you want the agents to consider…" />
              </div>
              <div className="setup-options">
                <fieldset className="field mode-field">
                  <legend>Debate mode <span className="optional">Debates only</span></legend>
                  <div className="mode-options">
                    <label className={`mode-option ${interactive ? 'selected' : ''}`}>
                      <input type="radio" name="mode" checked={interactive} onChange={() => setInteractive(true)} />
                      <SlidersHorizontal size={15} aria-hidden="true" /><span><strong>Interactive</strong><small>Review between rounds</small></span>
                    </label>
                    <label className={`mode-option ${!interactive ? 'selected' : ''}`}>
                      <input type="radio" name="mode" checked={!interactive} onChange={() => setInteractive(false)} />
                      <Zap size={15} aria-hidden="true" /><span><strong>Autonomous</strong><small>Run straight to verdict</small></span>
                    </label>
                  </div>
                </fieldset>
                <div className="field rounds-field">
                  <label htmlFor="rounds">Max rounds</label>
                  <div className="select-wrap">
                    <select id="rounds" value={rounds} onChange={(event) => setRounds(Number(event.target.value))}>
                      {Array.from({ length: 10 }, (_, index) => index + 1).map((count) => <option key={count} value={count}>{count} {count === 1 ? 'round' : 'rounds'}</option>)}
                    </select><ChevronDown size={14} aria-hidden="true" />
                  </div>
                </div>
              </div>
              {interactive && rounds === 1 && <p className="field-hint">Set at least two rounds to pause for human input.</p>}
              {error && <Notice>{error}</Notice>}
            </div>
            <div className="setup-footer">
              <span><Bookmark size={15} aria-hidden="true" /> Saved to session history</span>
              <button className="button primary" type="submit" disabled={busy}>
                {starting ? <Spinner /> : <Play size={15} aria-hidden="true" />} {starting ? 'Starting inquiry…' : 'Start inquiry'}
              </button>
            </div>
          </form>
        </section>
        <Pipeline />
      </div>
      <section className="examples" aria-labelledby="examples-heading">
        <h2 id="examples-heading"><ArrowDownRight size={17} aria-hidden="true" /> Try an example</h2>
        <div className="example-grid">
          {examples.map(({ icon: Icon, label, topic: example }) => (
            <button type="button" className="panel example" key={example} onClick={() => { setTopic(example); setValidation(''); topicRef.current?.focus() }}>
              <span className="example-label"><Icon size={15} aria-hidden="true" />{label}<ArrowUpRight size={15} aria-hidden="true" /></span>
              <span>{example}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  )
}
