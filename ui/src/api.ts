// Everything that talks to the FastAPI backend lives here.
import type { AskResponse, Stage } from './types'

export const API_DOWN = 'Cannot reach the API. Start it with: uvicorn src.api.main:app'

// Turns a failed reply into a sentence a person can act on.
export function errorMessage(status: number, detail: unknown): string {
  if (status === 502 || status === 504) return API_DOWN // the dev proxy's way of saying "FastAPI is not running"
  if (status === 422) return 'Type a question of up to 500 characters.'
  if (status === 503 && typeof detail === 'string') return `${detail} Is Ollama running?`
  return `The API answered with error ${status}.`
}

// What to do with each kind of event the stream sends.
export type StreamHandlers = {
  onStage: (stage: Stage) => void
  onAnswer: (result: AskResponse) => void
  onError: (message: string) => void
}

// POST /ask/stream answers with Server-Sent Events: blocks of text that end with a blank line.
//   event: stage
//   data: {"stage": "routing"}
// The browser's built-in EventSource can only send GET requests, so we read the stream ourselves.
export async function streamAnswer(question: string, handlers: StreamHandlers): Promise<void> {
  const response = await fetch('/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null)
    throw new Error(errorMessage(response.status, body?.detail))
  }

  const reader = response.body.getReader() // hands us the reply piece by piece, as it arrives
  const decoder = new TextDecoder()        // turns those bytes into text
  let buffer = ''                          // text received but not yet used (an unfinished block)
  let finished = false                     // did an answer or error event arrive?

  for (;;) {
    const { done, value } = await reader.read() // waits for the next piece
    if (done) break                              // the server closed the stream
    buffer += decoder.decode(value, { stream: true })
    let end = buffer.indexOf('\n\n')
    while (end !== -1) {                         // handle every complete block in the buffer
      finished = handleEvent(buffer.slice(0, end), handlers) || finished
      buffer = buffer.slice(end + 2)
      end = buffer.indexOf('\n\n')
    }
  }
  if (!finished) throw new Error('The answer stopped arriving before it was finished. Try again.')
}

// Reads one block ("event: ...\ndata: ...") and calls the matching handler.
// Returns true when the block was the final one (an answer or an error).
function handleEvent(block: string, handlers: StreamHandlers): boolean {
  let kind = ''
  let data = ''
  for (const line of block.split('\n')) {
    if (line.startsWith('event: ')) kind = line.slice('event: '.length)
    if (line.startsWith('data: ')) data += line.slice('data: '.length)
  }
  if (!data) return false
  const payload = JSON.parse(data)
  if (kind === 'stage') handlers.onStage(payload.stage)
  if (kind === 'answer') handlers.onAnswer(payload)
  if (kind === 'error') handlers.onError(payload.message)
  return kind === 'answer' || kind === 'error'
}
