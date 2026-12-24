import { ArrowRight, BookOpen, ChevronDown, MessagesSquare, ShieldCheck } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import { argumentKey, percent } from '../debate'
import type { Argument, DebateState } from '../types'
import { AgentIcon } from './Pipeline'
import { Markdown, MarkdownList } from './Markdown'
import { Empty } from './Ui'

function ArgumentCard({ argument }: { argument: Argument }) {
  const reduceMotion = useReducedMotion()
  const { position, citation_issues: issues, concessions } = argument
  return (
    <motion.article className={'panel argument ' + position}
      initial={reduceMotion ? false : { opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.16 }}>
      <header className="argument-head">
        {(position !== 'neutral' || argument.speaker === 'Opponent') && <AgentIcon agent={position === 'support' ? 'proponent' : 'opponent'} />}
        <div><strong>{argument.speaker}</strong><span>{position === 'support' ? 'Supporting case' : position === 'oppose' ? 'Opposing case' : 'Neutral position'}</span></div>
      </header>
      <Markdown className="argument-claim">{argument.claim}</Markdown>
      <details className="argument-citations">
        <summary>Reasoning <ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></summary>
        <Markdown>{argument.reasoning}</Markdown>
      </details>
      {concessions && concessions.length > 0 && <details className="argument-citations">
        <summary>Concessions <span className="count">{concessions.length}</span><ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></summary>
        <MarkdownList items={concessions} empty="" />
      </details>}
      {argument.evidence.length > 0 && <details className="argument-citations">
        <summary><BookOpen size={14} aria-hidden="true" /> Cited evidence <span className="count">{argument.evidence.length}</span><ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></summary>
        <MarkdownList items={argument.evidence} empty="" />
        {issues?.map((issue, index) => <p className="citation-warning" key={index}>
          <span className="badge tone-amber">{issue.kind === 'missing' ? 'Missing URL' : 'Unknown at submission'}</span>{' '}{issue.url || issue.evidence}
        </p>)}
      </details>}
      {!argument.evidence.length && <p className="field-hint">The agent supplied no cited evidence for this argument.</p>}
      <footer><span title="The agent’s self-assessment. This is an uncalibrated score.">Uncalibrated model confidence</span><strong>{percent(argument.confidence)}</strong></footer>
    </motion.article>
  )
}

export function Transcript({ state, openEvidence, openVerdict, live }: {
  state: DebateState; openEvidence: () => void; openVerdict: () => void; live: boolean;
}) {
  const rounds = [...new Set([...state.arguments.map((argument) => argument.round_number), ...state.fact_checks.map((report) => report.round_number)])].sort((a, b) => b - a)
  if (!rounds.length && !state.verdict) return (
    <Empty icon={<MessagesSquare size={23} />} title={live ? 'Waiting for the first arguments' : 'No arguments saved yet'}>
      {live ? 'Arguments will appear here as each agent submits its response.' : 'The saved checkpoint has no arguments or fact-check reports.'}
    </Empty>
  )
  return (
    <div className="content-stack">
      {rounds.map((round, index) => {
        const argumentsInRound = state.arguments.filter((argument) => argument.round_number === round)
        const report = state.fact_checks.find((item) => item.round_number === round)
        return (
          <details className="round panel disclosure" key={round} open={index === 0}>
            <summary><span className="disclosure-title"><strong>Round {round}</strong><small>{argumentsInRound.length} arguments{report ? ' · ' + report.verifications.length + ' checked claims' : ''}</small></span><ChevronDown size={16} className="disclosure-chevron" aria-hidden="true" /></summary>
            <div className="disclosure-body round-body">
              {report && <button className="button subtle compact" type="button" onClick={openEvidence}><ShieldCheck size={15} aria-hidden="true" /> Fact-check report <ArrowRight size={13} aria-hidden="true" /></button>}
              <div className="arguments-grid">{argumentsInRound.map((argument) => <ArgumentCard key={argumentKey(argument)} argument={argument} />)}</div>
              {!argumentsInRound.length && <p className="muted">No arguments were saved for this round.</p>}
            </div>
          </details>
        )
      })}
      {state.verdict && <button className="panel verdict-shortcut" type="button" onClick={openVerdict}><AgentIcon agent="judge" /><span><strong>Final verdict available</strong><small>Read the judge’s synthesis and open questions</small></span><ArrowRight size={17} aria-hidden="true" /></button>}
    </div>
  )
}
