import type { AskResponse } from './types'

// Plain words for each status code the API can send.
// Record<AskResponse['status'], string> makes TypeScript insist on all six: miss one and the build fails.
const STATUS_TEXT: Record<AskResponse['status'], string> = {
  answered: 'Answered',
  not_found: "Couldn't find this",
  refused: 'Refused: this assistant only reads data',
  needs_clarification: 'Needs a clearer question',
  blocked: 'Blocked by the safety check',
  error: 'Something went wrong',
}

// Props: the inputs this component receives from its parent (App).
type Props = {
  result: AskResponse
}

export default function Answer({ result }: Props) {
  return (
    <article className="answer">
      <p className="meta">
        <span>{STATUS_TEXT[result.status]}</span>
        <span>Route: {result.route}</span>
        <span>{result.seconds}s</span>
      </p>
      <p className="answer-text">{result.answer}</p>
      <p className="reason">Why this route: {result.reason}</p>
    </article>
  )
}
