import { Check, Circle, Gavel, GitBranch, ListTree, MessageCircleQuestion, ScanSearch, ShieldCheck, Swords, Target, Waypoints, BookOpenCheck, FileSearch } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import { workflow } from '../debate'
import type { Debate, StageId } from '../types'
import type { LiveRun } from '../useWorkspace'
import { Spinner } from './Ui'

export const agents = {
  classifier: { name: 'Query routing', icon: Waypoints, tone: 'violet', role: 'Selects the inquiry path' },
  clarification: { name: 'Clarification', icon: MessageCircleQuestion, tone: 'amber', role: 'Asks for missing criteria' },
  researcher: { name: 'Researcher', icon: ScanSearch, tone: 'teal', role: 'Gathers sources and context' },
  proponent: { name: 'Proponent', icon: Target, tone: 'green', role: 'Builds the supporting case' },
  opponent: { name: 'Opponent', icon: Swords, tone: 'rose', role: 'Challenges the proposition' },
  factual_draft: { name: 'Evidence review', icon: FileSearch, tone: 'green', role: 'Identifies testable findings' },
  fact_checker: { name: 'Fact-checker', icon: ShieldCheck, tone: 'blue', role: 'Verifies claims against sources' },
  moderator: { name: 'Moderator', icon: GitBranch, tone: 'violet', role: 'Reviews gaps and guides rounds' },
  judge: { name: 'Judge', icon: Gavel, tone: 'amber', role: 'Delivers the final verdict' },
  answer: { name: 'Answer synthesis', icon: BookOpenCheck, tone: 'amber', role: 'Answers using verified evidence' },
} as const

const debateStages: StageId[] = ['researcher', 'proponent', 'opponent', 'fact_checker', 'moderator', 'judge']
const factualStages: StageId[] = ['classifier', 'researcher', 'factual_draft', 'fact_checker', 'answer']

export function AgentIcon({ agent, size = 17 }: { agent: StageId; size?: number }) {
  const { icon: Icon, tone } = agents[agent]
  return <span className={'agent-icon tone-' + tone}><Icon size={size} strokeWidth={1.7} aria-hidden="true" /></span>
}

function legacyComplete(agent: StageId, debate: Debate, round: number) {
  const state = debate.state
  switch (agent) {
    case 'researcher': return Boolean(state.research_findings || state.research_sources.length || state.arguments.length)
    case 'proponent': return state.arguments.some((argument) => argument.position === 'support' && argument.round_number === round)
    case 'opponent': return state.arguments.some((argument) => argument.position === 'oppose' && argument.round_number === round)
    case 'fact_checker': return state.fact_checks.some((report) => report.round_number === round)
    case 'moderator': return Boolean(state.moderator_decision && (debate.interrupt?.kind !== 'clarification' && debate.interrupt?.round === round || state.verdict))
    case 'judge': return Boolean(state.verdict)
    default: return false
  }
}

export function Pipeline({ debate, run }: { debate?: Debate; run?: LiveRun }) {
  const reduceMotion = useReducedMotion()
  const state = debate?.state
  const route = state ? workflow(state) : null
  const stages: StageId[] = !debate ? debateStages : route === 'debate'
    ? state?.classification ? ['classifier', ...debateStages] : debateStages
    : route === 'factual' ? factualStages : route === 'clarification' ? ['classifier', 'clarification'] : ['classifier']
  const round = state ? Math.max(1, state.current_round, run?.round ?? 0,
    ...state.arguments.map((item) => item.round_number)) : 0
  const title = !debate ? 'Agent pipeline' : 'Execution path'
  const subtitle = !debate ? 'Agents in the debate path'
    : route === 'debate' ? 'Round ' + round + ' of ' + state?.max_rounds
    : route === 'factual' ? 'Factual inquiry' : route === 'clarification' ? 'Question clarification' : 'Routing inquiry'
  const timings = state?.telemetry ?? []
  const recentTimings = [...timings].reverse()
  const total = timings.reduce((count, item) => count + item.duration_ms, 0)
  const tokens = timings.filter((item) => item.total_tokens != null)

  return (
    <section className={'panel pipeline ' + (debate ? 'pipeline-live' : '')} aria-label={title}>
      <div className="pipeline-head">
        <span className="section-icon"><ListTree size={18} aria-hidden="true" /></span>
        <div><h2>{title}</h2><p>{subtitle}</p></div>
      </div>
      <ol className="pipeline-list">
        {stages.map((agent) => {
          const perRound = route === 'debate' && ['proponent', 'opponent', 'fact_checker', 'moderator'].includes(agent)
          const timing = recentTimings.find((item) => item.node === agent && (!perRound || item.round === round))
          const completed = Boolean(timing || debate && legacyComplete(agent, debate, round))
          const waiting = agent === 'clarification' && debate?.interrupt?.kind === 'clarification'
          const stage = waiting ? 'waiting' : run?.activeNode === agent ? 'processing' : completed ? 'completed' : 'pending'
          const label = { processing: 'Processing', completed: 'Completed', pending: 'Pending', waiting: 'Awaiting input' }[stage]
          return (
            <li key={agent} className={'pipeline-step ' + stage}>
              {stage === 'processing' && <motion.span className="pipeline-active" layoutId="active-agent" transition={{ duration: reduceMotion ? 0 : 0.22 }} />}
              <AgentIcon agent={agent} />
              <div className="pipeline-step-copy">
                <strong>{agents[agent].name}</strong>
                <span>{debate ? label : agents[agent].role}</span>
              </div>
              {timing && <small className="stage-duration">{(timing.duration_ms / 1000).toFixed(1)}s</small>}
              {debate && <span className="pipeline-state" aria-hidden="true">{stage === 'processing' ? <Spinner size={14} /> : stage === 'completed' ? <Check size={15} /> : <Circle size={8} />}</span>}
            </li>
          )
        })}
      </ol>
      {!debate && <div className="pipeline-footer"><GitBranch size={14} aria-hidden="true" /> The query determines which agents run</div>}
      {timings.length > 0 && <dl className="execution-metrics">
        <div><dt>Recorded stage time</dt><dd>{(total / 1000).toFixed(1)}s</dd></div>
        <div><dt>Model calls</dt><dd>{timings.reduce((count, item) => count + item.model_calls, 0)}</dd></div>
        <div><dt>Search tool calls</dt><dd>{timings.reduce((count, item) => count + item.tool_calls, 0)}</dd></div>
        {tokens.length > 0 && <div><dt>Reported tokens</dt><dd>{tokens.reduce((count, item) => count + (item.total_tokens ?? 0), 0).toLocaleString()}</dd></div>}
      </dl>}
    </section>
  )
}
