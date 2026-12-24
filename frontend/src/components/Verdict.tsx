import { Gavel, HelpCircle, Scale, Star } from 'lucide-react'
import type { Verdict as VerdictData } from '../types'
import { percent } from '../debate'
import { AgentIcon } from './Pipeline'
import { Markdown, MarkdownList } from './Markdown'
import { Empty } from './Ui'

const outcomes = {
  supports: { label: 'Supports the proposition', tone: 'green' },
  opposes: { label: 'Opposes the proposition', tone: 'rose' },
  conditional: { label: 'Conditional verdict', tone: 'amber' },
  inconclusive: { label: 'Inconclusive verdict', tone: 'muted' },
}

export function Verdict({ verdict }: { verdict: VerdictData | null }) {
  if (!verdict) return <Empty icon={<Gavel size={24} />} title="No verdict available">The Judge delivers a verdict after the debate concludes.</Empty>
  const outcome = outcomes[verdict.outcome]
  return (
    <div className="content-stack">
      <section className="panel verdict-panel">
        <header className="verdict-head">
          <AgentIcon agent="judge" size={22} />
          <div><div className="eyebrow"><Scale size={14} aria-hidden="true" /> Final verdict</div><h2>{outcome.label}</h2></div>
        </header>
        <div className="verdict-body">
          <div className={`verdict-confidence tone-${outcome.tone}`}><span>Judge’s model confidence</span><strong>{percent(verdict.confidence)}</strong></div>
          <Markdown>{verdict.summary}</Markdown>
        </div>
      </section>
      <section className="panel detail-card"><h2><Star size={18} aria-hidden="true" /> Strongest arguments</h2><MarkdownList items={verdict.strongest_arguments} empty="The Judge did not identify any strongest arguments." /></section>
      <section className="panel detail-card"><h2><HelpCircle size={18} aria-hidden="true" /> Unresolved questions</h2><MarkdownList items={verdict.unresolved_questions} empty="The Judge did not report unresolved questions." /></section>
    </div>
  )
}
