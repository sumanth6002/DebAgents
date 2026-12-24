import { useState } from 'react'
import { BookOpen, ChevronDown, ClipboardCheck, ExternalLink as ExternalIcon, Library, Search, ShieldCheck } from 'lucide-react'
import type { ClaimVerdict, ClaimVerification, DebateState, FactCheck, Source } from '../types'
import { safeUrl } from '../debate'
import { Markdown, SourceLink } from './Markdown'
import { Empty } from './Ui'

export const classifications: Record<ClaimVerdict, { label: string; tone: string }> = {
  supported: { label: 'Supported', tone: 'green' },
  partially_supported: { label: 'Partially supported', tone: 'blue' },
  contradicted: { label: 'Contradicted', tone: 'rose' },
  insufficient_evidence: { label: 'Insufficient evidence', tone: 'amber' },
}

export const sourceCategories: Record<string, string> = {
  government: 'Government', institutional: 'Institutional', academic: 'Academic',
  official_corporate: 'Official corporate', news: 'News', commercial: 'Commercial',
  social_media: 'Social media', unknown: 'Unknown', unclassified: 'Unclassified',
}

function Excerpt({ text }: { text: string }) {
  if (text.length <= 420) return <p className="source-excerpt">{text}</p>
  return <details className="excerpt"><summary><span className="source-excerpt">{text.slice(0, 420).trimEnd()}…</span><span className="excerpt-toggle">Full excerpt <ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></span></summary><p className="source-excerpt">{text}</p></details>
}

function SourceCard({ source }: { source: Source }) {
  const domain = safeUrl(source.url)?.hostname
  const title = source.title || domain || source.url
  const excerpts = [...new Set([source.content, source.raw_content, ...(source.retrieved_excerpts ?? [])].filter((item): item is string => !!item))]
  const category = sourceCategories[source.category ?? 'unclassified'] ?? source.category
  return (
    <details className="source-card">
      <summary><Library size={16} aria-hidden="true" /><span><strong className="text-clamp" title={title}>{title}</strong>{domain && <small>{domain}</small>}</span><span className="badge tone-teal source-category" title="Source category is a domain-based heuristic">{category}</span><ChevronDown size={15} className="disclosure-chevron" aria-hidden="true" /></summary>
      <div className="source-card-body">
        <h3>{title}</h3>
        {excerpts.map((text, index) => <Excerpt key={index} text={text} />)}
        {!excerpts.length && <p className="field-hint">No source excerpt was returned.</p>}
        <SourceLink url={source.url} title={domain ? 'Open original source' : source.url} />
      </div>
    </details>
  )
}

function ClaimCard({ claim, sources, speakers }: { claim: ClaimVerification; sources: Map<string, Source>; speakers: string[] }) {
  const classification = classifications[claim.verdict]
  const quotedUrls = new Set(claim.evidence_references.map((item) => item.source_url))
  const otherUrls = claim.source_urls.filter((url) => !quotedUrls.has(url))
  return <article className="claim-check">
    <div className="claim-meta"><span className={'badge tone-' + classification.tone}>{classification.label}</span><span>{speakers.join(', ')}</span>
      {claim.claim_id && <code title={claim.claim_id}>Claim {claim.claim_id.slice(0, 8)}</code>}</div>
    <Markdown className="claim-text">{claim.claim}</Markdown>
    <Markdown>{claim.reasoning}</Markdown>
    {claim.evidence_references.map((item, index) => (
      <figure className="evidence-quote" key={index}>
        <figcaption>Quotation grounded in retrieved text</figcaption><blockquote>{item.quote}</blockquote>
        <SourceLink url={item.source_url} title={sources.get(item.source_url)?.title} />
      </figure>
    ))}
    {!claim.evidence_references.length && <p className="field-hint">No grounded quotation was returned for this claim.</p>}
    {otherUrls.length > 0 && <ul className="citation-list">{otherUrls.map((url) => <li key={url}><SourceLink url={url} title={sources.get(url)?.title} /></li>)}</ul>}
    {!!claim.rejected_source_urls?.length && <details className="argument-citations citation-warning">
      <summary>Rejected references <span className="count">{claim.rejected_source_urls.length}</span><ChevronDown size={14} className="disclosure-chevron" aria-hidden="true" /></summary>
      <p>The proposed quotations did not pass source and relevance checks.</p>
      <ul className="citation-list">{claim.rejected_source_urls.map((url) => <li key={url}>{url}</li>)}</ul>
    </details>}
    {claim.search_query && <p className="search-query"><Search size={14} aria-hidden="true" /> Follow-up query <span>{claim.search_query}</span></p>}
  </article>
}

function FactCheckCard({ report, visible, sources, factual, speakersFor }: {
  report: FactCheck; visible: ClaimVerification[]; sources: Map<string, Source>; factual: boolean;
  speakersFor: (item: ClaimVerification, round: number) => string[];
}) {
  return <details className="panel disclosure fact-report" open>
    <summary>
      <span className="section-icon tone-blue"><ShieldCheck size={17} aria-hidden="true" /></span>
      <span className="disclosure-title"><strong>{factual ? 'Factual findings' : 'Round ' + report.round_number + ' fact-check'}</strong><small>{visible.length} of {report.verifications.length} claims shown</small></span>
      <ChevronDown className="disclosure-chevron" size={17} aria-hidden="true" />
    </summary>
    <div className="disclosure-body">
      <div className="verdict-counts">{(Object.keys(classifications) as ClaimVerdict[]).flatMap((key) => {
        const count = report.verifications.filter((item) => item.verdict === key).length
        const { label, tone } = classifications[key]
        return count ? [<span key={key} className={'badge tone-' + tone}>{label} · {count}</span>] : []
      })}</div>
      {!!report.downgraded_count && <p className="field-hint">{report.downgraded_count} assessments downgraded during quotation validation.</p>}
      {visible.map((claim, index) => <ClaimCard claim={claim} sources={sources} speakers={speakersFor(claim, report.round_number)} key={claim.claim_id ?? index} />)}
      {!report.verifications.length && <p className="muted">This report contains no factual claims.</p>}
    </div>
  </details>
}

export function Evidence({ state }: { state: DebateState }) {
  const sources = new Map(state.research_sources.map((source) => [source.url, source]))
  const reports = [...state.fact_checks].sort((a, b) => a.round_number - b.round_number)
  const catalog = new Map(state.claims?.map((item) => [item.id, item.appearances]))
  const speakersFor = (item: ClaimVerification, round: number) => {
    const appearances = item.claim_id ? catalog.get(item.claim_id) : undefined
    return [...new Set([item.speaker, ...(appearances ?? []).filter((row) => row.round_number === round).map((row) => row.speaker)])]
  }
  const speakers = [...new Set(reports.flatMap((report) => report.verifications.flatMap((item) => speakersFor(item, report.round_number))))].sort()
  const [round, setRound] = useState('')
  const [speaker, setSpeaker] = useState('')
  const [verdict, setVerdict] = useState('')
  const [claim, setClaim] = useState('')
  const query = claim.trim().toLowerCase()
  const factual = state.classification?.kind === 'factual'
  const filtered = reports.filter((report) => !round || round === String(report.round_number)).map((report) => ({
    report, visible: report.verifications.filter((item) => (!speaker || speakersFor(item, report.round_number).includes(speaker)) &&
      (!verdict || item.verdict === verdict) && (!query || item.claim.toLowerCase().includes(query) || item.claim_id?.includes(query))),
  })).filter(({ visible }) => visible.length > 0 || (!speaker && !verdict && !query))

  if (!state.research_findings && !sources.size && !reports.length) return (
    <Empty icon={<Library size={22} />} title="No evidence saved yet">Research findings, retrieved sources, and fact-check reports will appear here as they become available.</Empty>
  )
  return (
    <div className="content-stack">
      <details className="panel disclosure" open={!!state.research_findings}>
        <summary><span className="section-icon tone-teal"><BookOpen size={17} aria-hidden="true" /></span><span className="disclosure-title"><strong>Research findings</strong><small>Researcher synthesis</small></span><ChevronDown size={17} className="disclosure-chevron" aria-hidden="true" /></summary>
        <div className="disclosure-body">{state.research_findings ? <Markdown>{state.research_findings}</Markdown> : <p className="muted">No findings were returned.</p>}</div>
      </details>
      <details className="panel disclosure">
        <summary><span className="section-icon tone-teal"><ExternalIcon size={16} aria-hidden="true" /></span><span className="disclosure-title"><strong>Source library</strong><small>{sources.size} retrieved {sources.size === 1 ? 'source' : 'sources'}</small></span><ChevronDown size={17} className="disclosure-chevron" aria-hidden="true" /></summary>
        <div className="disclosure-body source-library">
          <p className="field-hint">Source categories are domain-based signals. Assess each excerpt in context.</p>
          {[...sources.values()].map((source) => <SourceCard key={source.url} source={source} />)}
          {!sources.size && <p className="muted">No source excerpts were retrieved.</p>}
        </div>
      </details>
      <div className="content-heading"><ClipboardCheck size={18} aria-hidden="true" /><h2>Claim verification</h2></div>
      {reports.length > 0 && <div className="panel fact-filters">
        {!factual && <label>Round<select aria-label="Round" value={round} onChange={(event) => setRound(event.target.value)}><option value="">All rounds</option>{reports.map((report) => <option key={report.round_number} value={report.round_number}>Round {report.round_number}</option>)}</select></label>}
        <label>Speaker<select aria-label="Speaker" value={speaker} onChange={(event) => setSpeaker(event.target.value)}><option value="">All speakers</option>{speakers.map((speaker) => <option key={speaker}>{speaker}</option>)}</select></label>
        <label>Verdict<select aria-label="Verdict" value={verdict} onChange={(event) => setVerdict(event.target.value)}><option value="">All verdicts</option>{Object.entries(classifications).map(([key, value]) => <option key={key} value={key}>{value.label}</option>)}</select></label>
        <label>Claim<input type="search" aria-label="Claim" value={claim} onChange={(event) => setClaim(event.target.value)} placeholder="Text or claim ID" /></label>
      </div>}
      {filtered.map(({ report, visible }) => <FactCheckCard key={report.round_number} report={report} visible={visible} sources={sources} factual={factual} speakersFor={speakersFor} />)}
      {!filtered.length && <p className="muted" role="status">{reports.length ? 'No claims match these filters.' : 'No fact-check reports are available yet.'}</p>}
    </div>
  )
}
