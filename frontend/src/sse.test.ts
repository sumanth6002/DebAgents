import { describe, expect, it } from 'vitest'
import { readSse } from './sse'

function byteStream(chunks: Uint8Array[]) {
  return new ReadableStream<Uint8Array>({ start(controller) {
    for (const chunk of chunks) controller.enqueue(chunk)
    controller.close()
  } })
}

async function collectFrames(chunks: Uint8Array[]) {
  const events = []
  for await (const event of readSse(byteStream(chunks))) events.push(event)
  return events
}

describe('SSE framing', () => {
  it('handles fragmented UTF-8, CRLF, comments, and multi-line data', async () => {
    const bytes = new TextEncoder().encode('\uFEFF: keepalive\r\nevent: node_update\r\ndata: {"text": "café",\r\ndata: "round": 1}\r\n\r\n')
    const events = await collectFrames(Array.from(bytes, (byte) => Uint8Array.of(byte)))
    expect(events).toEqual([{ event: 'node_update', data: '{"text": "café",\n"round": 1}' }])
  })

  it('reads several events in a chunk and discards a truncated terminal frame', async () => {
    const chunk = new TextEncoder().encode('event: started\rdata: {}\r\revent: error\ndata: {}\n\nevent: finished\ndata: {}\n')
    expect(await collectFrames([chunk])).toEqual([
      { event: 'started', data: '{}' }, { event: 'error', data: '{}' },
    ])
  })
})
