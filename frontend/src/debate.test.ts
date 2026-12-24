import { describe, expect, it } from 'vitest'
import { applyUpdate, newDebate, workflow, percent, safeUrl } from './debate'
import type { Argument } from './types'

const input = { topic: 'Test debate', context: '', max_rounds: 3, human_intervention_enabled: true }
const argument: Argument = { speaker: 'Proponent', position: 'support', claim: 'Claim', reasoning: 'Reasoning', round_number: 1, evidence: [], confidence: 0.5 }

describe('debate updates', () => {
  it('merges the reducer-backed arrays and uses the latest source list', () => {
    const initial = newDebate('test', input).state
    const report = { round_number: 1, summary: 'Initial', verifications: [] }
    const previous = applyUpdate(initial, { arguments: [argument], fact_checks: [report], research_sources: [{ url: 'https://example.org' }] })
    const updated = applyUpdate(previous, {
      arguments: [argument, { ...argument, round_number: 2 }],
      fact_checks: [{ ...report, summary: 'Updated' }], research_sources: [],
    })
    expect(updated.arguments.map(({ round_number }) => round_number)).toEqual([1, 2])
    expect(updated.fact_checks).toEqual([{ ...report, summary: 'Updated' }])
    expect(updated.research_sources).toEqual([])
  })

  it('uses the saved classification and falls back to debate for legacy checkpoints', () => {
    const state = newDebate('test', input).state
    expect(workflow(state)).toBeNull()
    expect(workflow({ ...state, classification: undefined })).toBe('debate')
    const classified = applyUpdate(state, {
      classification: { kind: 'factual', reasoning: 'Empirical question', question: '', missing_criteria: [], assumptions: [] },
    })
    expect(workflow(classified)).toBe('factual')
  })

  it('deduplicates repeated timing updates', () => {
    const initial = newDebate('test', input).state
    const timing = { id: 'research-1', node: 'researcher', round: 0, duration_ms: 300, model_calls: 1, tool_calls: 2 }
    const streamed = applyUpdate(initial, { telemetry: [timing] })
    expect(applyUpdate(streamed, { telemetry: [timing] }).telemetry).toEqual([timing])
  })
})

describe('external data presentation', () => {
  it('filters unsafe links and preserves unavailable metrics', () => {
    expect(safeUrl('javascript:alert(1)')).toBeNull()
    expect(safeUrl('//example.org')).toBeNull()
    expect(safeUrl('https://example.org')).not.toBeNull()
    expect(percent(null)).toBe('Unavailable')
    expect(percent(0)).toBe('0%')
  })
})
