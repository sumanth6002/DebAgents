interface Frame {
  event: string
  data: string
}

export async function* readSse(stream: ReadableStream<Uint8Array>): AsyncGenerator<Frame> {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let line = ''
  let event = ''
  let data: string[] = []
  let afterCarriageReturn = false
  let ended = false

  function acceptLine(): Frame | undefined {
    const value = line
    line = ''
    if (value === '') {
      const frame = data.length ? { event: event || 'message', data: data.join('\n') } : undefined
      event = ''
      data = []
      return frame
    }
    if (value.startsWith(':')) return

    const separator = value.indexOf(':')
    const field = separator < 0 ? value : value.slice(0, separator)
    const raw = separator < 0 ? '' : value.slice(separator + 1)
    const content = raw.startsWith(' ') ? raw.slice(1) : raw
    if (field === 'event') event = content
    if (field === 'data') data.push(content)
  }

  try {
    while (!ended) {
      const result = await reader.read()
      ended = result.done
      const chunk = decoder.decode(result.value, { stream: !ended })
      // CR, LF and CRLF are legal delimiters, even across transport chunks.
      for (const character of chunk) {
        if (afterCarriageReturn) {
          afterCarriageReturn = false
          if (character === '\n') continue
        }
        if (character === '\r' || character === '\n') {
          afterCarriageReturn = character === '\r'
          const frame = acceptLine()
          if (frame) yield frame
        } else {
          line += character
        }
      }
    }
    // An event without its final blank line is incomplete and must not dispatch.
  } finally {
    if (!ended) await reader.cancel().catch(() => undefined)
    reader.releaseLock()
  }
}
