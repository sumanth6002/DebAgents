import { BarChart3, ClipboardCheck, Gauge, Info } from 'lucide-react'
import { BarElement, CategoryScale, Chart, LinearScale, Tooltip } from 'chart.js'
import { Bar } from 'react-chartjs-2'
import { percent } from '../debate'
import type { ClaimVerdict, Evaluation } from '../types'
import { classifications, sourceCategories } from './Evidence'
import { Markdown, MarkdownList, SourceLink } from './Markdown'
import { Empty, Notice, Spinner } from './Ui'

Chart.register(BarElement, CategoryScale, LinearScale, Tooltip)

const dimensions = [
  ['relevance', 'Relevance'], ['logical_consistency', 'Logical consistency'], ['evidence_quality', 'Evidence quality'],
  ['balance', 'Balance'], ['counterargument_quality', 'Counterarguments'], ['verdict_quality', 'Conclusion quality'],
] as const

function Rate({ label, value, caption, definition }: {
  label: string; value?: number | null; caption: string; definition: string;
}) {
  return <div className="rate">
    <div><strong title={definition}>{label} <Info size={12} aria-hidden="true" /></strong><span className={value == null ? 'muted' : ''}>{percent(value)}</span></div>
    {value != null && <meter aria-label={label} min={0} max={1} value={value} />}
    <p>{caption}</p>
  </div>
}

function Counts({ title, items, total, empty }: { title: string; items: { label: string; count: number; tone: string }[]; total: number; empty: string }) {
  return (
    <section className="panel detail-card count-card">
      <h2>{title}</h2>
      {total > 0 ? <ul className="chart-counts">{items.map(({ label, count, tone }) => (
        <li key={label}><span><i className={'status-dot tone-' + tone} aria-hidden="true" />{label}<strong>{count}</strong></span><meter className={'tone-' + tone} aria-label={label} min={0} max={total} value={count} /></li>
      ))}</ul> : <p className="muted">{empty}</p>}
    </section>
  )
}

export default function EvaluationView({ complete, result, loading, error, disabled, run }: {
  complete: boolean; result?: Evaluation; loading: boolean; error?: string; disabled: boolean; run: () => void;
}) {
  if (!complete) return <Empty icon={<BarChart3 size={23} />} title="Evaluation is available after completion">Run an independent review once the inquiry has a conclusion.</Empty>
  const model = result?.evaluation
  const metrics = result?.deterministic_metrics
  const scores = model ? dimensions.flatMap(([key, label]) => model[key] == null ? [] : [{ label, score: model[key] }]) : []
  const totalClaims = metrics?.extracted_factual_claims
  return (
    <div className="content-stack">
      <section className="panel detail-card eval-intro">
        <div><h2><Gauge size={18} aria-hidden="true" /> Independent evaluation</h2><p>Review reasoning quality and audit the evidence returned by the agents.</p></div>
        <button type="button" className={'button ' + (result ? 'secondary' : 'primary')} disabled={disabled || loading} onClick={run}>
          {loading ? <Spinner /> : <BarChart3 size={16} aria-hidden="true" />}{loading ? 'Evaluating…' : result ? 'Run again' : 'Run evaluation'}
        </button>
      </section>
      {error && <Notice>{error}</Notice>}
      {loading && <p className="live-caption" role="status"><Spinner size={15} /> Reviewing the saved inquiry and checking citations.</p>}
      {result && model && metrics && <>
        <section className="panel detail-card chart-section">
          <div className="chart-header"><div><span className="eyebrow">Subjective LLM assessment</span><h2>Reasoning quality</h2></div><div className="overall-score">{result.overall_score == null ? 'Unavailable' : <><strong>{result.overall_score}</strong><span> / 10</span></>}</div></div>
          {scores.length > 0 && <div className="quality-chart">
            <Bar aria-label={scores.map(({ label, score }) => label + ' ' + score + ' out of 10').join(', ')} role="img"
              data={{ labels: scores.map(({ label, score }) => label + ' · ' + score + '/10'), datasets: [{ label: 'Quality score', data: scores.map(({ score }) => score), backgroundColor: '#fa7958', borderRadius: 3, barThickness: 10 }] }}
              options={{ indexAxis: 'y', animation: false, maintainAspectRatio: false, scales: {
                x: { min: 0, max: 10, grid: { color: '#2a2d34' }, ticks: { color: '#a5a7b1', stepSize: 2 } },
                y: { grid: { display: false }, ticks: { color: '#c9cbd4', font: { family: 'Geist Variable', size: 11 } } },
              } }} />
          </div>}
          {result.evaluation_batch_count != null && <p className="field-hint">Review included {result.evaluation_batch_count} {result.evaluation_batch_count === 1 ? 'batch' : 'batches'}.</p>}
          <Markdown>{model.summary}</Markdown>
        </section>
        <section className="panel detail-card chart-section">
          <div><span className="eyebrow">Deterministic audit</span><h2><ClipboardCheck size={17} aria-hidden="true" /> Evidence checks</h2></div>
          <Rate label="Factual claim coverage" value={metrics.factual_claim_coverage}
            definition="Distinct extracted factual claim IDs assessed, including insufficient-evidence results, divided by distinct extracted factual claim IDs."
            caption={totalClaims == null ? 'This saved session predates stable claim IDs.' : totalClaims === 0 ? 'No factual claims were extracted.' : metrics.assessed_factual_claims + ' of ' + totalClaims + ' distinct factual claims assessed.'} />
          <Rate label="Citation validity" value={metrics.citation_validity_rate} definition="Share of supplied citation URLs matching retrieved source records."
            caption={metrics.total_argument_citations ? metrics.valid_argument_citations + ' of ' + metrics.total_argument_citations + ' published citation URLs match retrieved sources.' : 'No argument citations were available to audit.'} />
          <Rate label="Citation completeness" value={metrics.citation_completeness_rate} definition="Share of participant evidence statements with at least one citation that matches a retrieved source."
            caption={metrics.evidence_statement_count ? metrics.cited_evidence_statement_count + ' of ' + metrics.evidence_statement_count + ' statements link to retrieved sources · ' + metrics.missing_citation_count + ' supplied without a URL.' : 'No participant evidence statements were available to audit.'} />
          <Rate label="Quotation grounding" value={metrics.quotation_grounded_rate} definition="Presence of an exact quotation in retrieved text. Accuracy of the claim is assessed separately."
            caption={metrics.evaluated_claim_instances ? (metrics.grounded_claim_instances == null ? 'Share of ' + metrics.evaluated_claim_instances + ' assessed claim instances with a grounded quotation.' : metrics.grounded_claim_instances + ' of ' + metrics.evaluated_claim_instances + ' assessed claim instances have a grounded quotation.') : 'No claim assessments were available to audit.'} />
          <Rate label="Source quality signal" value={metrics.source_quality_signal} definition="Mean source category weight across retrieved URLs, based on domain heuristics."
            caption="Domain-based signal. Examine primary provenance and relevance in the source library." />
          <Rate label="Insufficient evidence" value={metrics.insufficient_evidence_rate} definition="Share of assessed claim instances for which the evidence did not support a decisive classification."
            caption={metrics.evaluated_claim_instances ? metrics.claim_classifications.insufficient_evidence + ' of ' + metrics.evaluated_claim_instances + ' assessed claim instances.' : 'No claim assessments were available to audit.'} />
          {metrics.unknown_argument_citations.length > 0 && <details className="unknown-citations"><summary>Unknown citation URLs ({metrics.unknown_argument_citations.length})</summary><ul className="citation-list">{metrics.unknown_argument_citations.map((url) => <li key={url}><SourceLink url={url} title={url} /></li>)}</ul></details>}
        </section>
        <div className="metric-grid">
          <Counts title="Source categories" total={metrics.total_sources} empty="No retrieved sources to categorize." items={Object.entries(metrics.source_categories).map(([label, count]) => ({ label: sourceCategories[label] ?? label, count, tone: 'teal' }))} />
          <Counts title="Claim classifications" total={metrics.evaluated_claim_instances} empty="No claim instances were assessed." items={(Object.keys(classifications) as ClaimVerdict[]).map((key) => ({ ...classifications[key], count: metrics.claim_classifications[key] }))} />
        </div>
        <section className="panel detail-card evaluation-notes">
          <span className="eyebrow">Subjective LLM assessment</span>
          <div><h2>Strengths</h2><MarkdownList items={model.strengths} empty="No strengths were listed." /></div>
          <div><h2>Weaknesses</h2><MarkdownList items={model.weaknesses} empty="No weaknesses were listed." /></div>
          <div><h2>Recommendations</h2><MarkdownList items={model.recommendations} empty="No recommendations were listed." /></div>
        </section>
      </>}
    </div>
  )
}
