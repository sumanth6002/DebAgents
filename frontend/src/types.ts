export type SessionStatus = 'in_progress' | 'awaiting_input' | 'completed' | 'unknown'
export type HumanAction = 'continue' | 'redirect' | 'finish'
export type Workflow = 'factual' | 'debate' | 'clarification'

export interface Classification {
  kind: Workflow
  reasoning: string
  question: string
  missing_criteria: string[]
  assumptions: string[]
}

export interface FactualAnswer {
  summary: string
  claim_ids: string[]
  limitations: string[]
}

export interface StageTiming {
  id: string
  node: string
  round: number
  duration_ms: number
  model_calls: number
  tool_calls: number
  total_tokens?: number
}

export interface CreateDebate {
  topic: string
  context: string
  max_rounds: number
  human_intervention_enabled: boolean
}

export interface ResumeDebate {
  action: HumanAction | 'clarify'
  feedback: string
}

export interface Argument {
  speaker: string
  position: 'support' | 'oppose' | 'neutral'
  claim: string
  reasoning: string
  evidence: string[]
  round_number: number
  confidence: number
  concessions?: string[]
  citation_issues?: { kind: 'missing' | 'unknown'; evidence: string; url: string | null }[]
}

export interface Verdict {
  outcome: 'supports' | 'opposes' | 'conditional' | 'inconclusive'
  summary: string
  strongest_arguments: string[]
  unresolved_questions: string[]
  confidence: number
}

export interface ModeratorDecision {
  decision: 'continue' | 'finish'
  reasoning: string
  unresolved_issues: string[]
  next_round_focus: string
}

export interface ModeratorInput {
  kind?: 'moderation'
  round: number
  max_rounds: number
  recommendation: ModeratorDecision['decision']
  reasoning: string
  next_focus: string
}

export interface ClarificationInput {
  kind: 'clarification'
  question: string
  reasoning: string
  missing_criteria: string[]
}

export type PendingInput = ModeratorInput | ClarificationInput

export interface Source {
  url: string
  title?: string | null
  content?: string | null
  raw_content?: string | null
  retrieved_excerpts?: string[]
  category?: string
  quality_signal?: number
}

export type ClaimVerdict = 'supported' | 'partially_supported' | 'contradicted' | 'insufficient_evidence'

export interface ClaimVerification {
  speaker: string
  claim: string
  claim_id?: string | null
  rejected_source_urls?: string[]
  verdict: ClaimVerdict
  reasoning: string
  source_urls: string[]
  evidence_references: { source_url: string; quote: string }[]
  search_query: string | null
}

export interface FactCheck {
  round_number: number
  verifications: ClaimVerification[]
  summary: string
  downgraded_count?: number | null
}

interface GraphMessage {
  id?: string | null
  [key: string]: unknown
}

export interface DebateState extends CreateDebate {
  classification?: Classification | null
  claims?: { id: string; text: string; kind: 'factual' | 'opinion' | 'recommendation' | 'prediction'; appearances: { speaker: string; round_number: number }[] }[]
  answer?: FactualAnswer | null
  telemetry?: StageTiming[]
  current_round: number
  messages: GraphMessage[]
  arguments: Argument[]
  verdict: Verdict | null
  status: 'pending' | 'in_progress' | 'completed' | 'needs_input'
  moderator_feedback: string
  moderator_decision: ModeratorDecision | null
  research_findings: string
  research_sources: Source[]
  fact_checks: FactCheck[]
  human_action: HumanAction | null
}

export interface Debate {
  thread_id: string
  status: SessionStatus
  interrupt: PendingInput | null
  state: DebateState
}

export interface Session {
  thread_id: string
  topic: string
  status: SessionStatus
  current_round: number
  max_rounds: number
  updated_at: string | null
  workflow?: Workflow | null
}

export type AgentId = 'researcher' | 'proponent' | 'opponent' | 'fact_checker' | 'moderator' | 'judge'
export type StageId = AgentId | 'classifier' | 'clarification' | 'factual_draft' | 'answer'

export type StreamEvent =
  | { type: 'started'; data: { thread_id: string } }
  | { type: 'node_started'; data: { node: StageId; round: number } }
  | { type: 'activity'; data: { phase: string; message: string; source_count?: number; claim_count?: number } }
  | { type: 'node_update'; data: { node: string; data: Partial<DebateState> | null } }
  | { type: 'awaiting_input'; data: { thread_id: string; interrupt: PendingInput } }
  | { type: 'finished'; data: { thread_id: string; status: SessionStatus } }
  | { type: 'error'; data: { thread_id: string; message: string } }

export interface Evaluation {
  overall_score: number | null
  evaluation_batch_count?: number
  estimated_claim_coverage: number | null
  deterministic_metrics: {
    total_sources: number
    source_categories: Record<string, number>
    source_quality_signal?: number | null
    citation_completeness_rate?: number | null
    evidence_statement_count?: number
    cited_evidence_statement_count?: number
    missing_citation_count?: number
    grounded_claim_instances?: number
    extracted_factual_claims?: number | null
    assessed_factual_claims?: number | null
    factual_claim_coverage?: number | null
    total_argument_citations: number
    valid_argument_citations: number
    unknown_argument_citations: string[]
    citation_validity_rate: number | null
    completed_rounds: number
    total_arguments: number
    evaluated_claim_instances: number
    claim_classifications: Record<ClaimVerdict, number>
    quotation_grounded_rate: number | null
    insufficient_evidence_rate: number | null
  }
  evaluation: {
    relevance: number
    logical_consistency: number
    evidence_quality: number
    balance: number | null
    counterargument_quality: number | null
    verdict_quality: number
    estimated_factual_claims: number | null
    estimated_covered_claims: number | null
    strengths: string[]
    weaknesses: string[]
    recommendations: string[]
    summary: string
  }
}
