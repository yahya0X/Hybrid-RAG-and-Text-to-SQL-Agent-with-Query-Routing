import { toClaims } from './claims'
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

// What the coloured edges mean, in the order the legend lists them.
const LEGEND = [
  ['doc', 'Backed by a document'],
  ['data', 'Backed by a database query'],
  ['gap', 'No source found'],
] as const

type Props = {
  result: AskResponse
  onOpen: (id: string) => void // opens an evidence card: "doc-1", "doc-2", ... or "sql"
}

export default function Answer({ result, onOpen }: Props) {
  const claims = toClaims(result)
  const shownKinds = LEGEND.filter(([kind]) => claims.some((claim) => claim.kind === kind))
  const warning = result.verification?.warning

  return (
    <article className="answer">
      <p className="meta">
        <span>{STATUS_TEXT[result.status]}</span>
        <span>Route: {result.route}</span>
        <span>{result.seconds}s</span>
      </p>

      {warning && <p className="warning">{warning}</p>}

      {claims.map((claim, i) => (
        <p key={i} className={`claim claim-${claim.kind}`} title={claim.note || undefined}>
          {claim.text}
          {claim.cited.map((n) => (
            <button key={n} type="button" className="cite cite-doc" aria-label={`Show passage ${n}`}
              onClick={() => onOpen(`doc-${n}`)}>
              {n}
            </button>
          ))}
          {claim.kind === 'data' && (
            <button type="button" className="cite cite-data" aria-label="Show the query"
              onClick={() => onOpen('sql')}>
              Q1
            </button>
          )}
        </p>
      ))}

      {shownKinds.length > 0 && (
        <ul className="legend" aria-label="What the coloured edges mean">
          {shownKinds.map(([kind, label]) => (
            <li key={kind} className={`legend-${kind}`}>{label}</li>
          ))}
        </ul>
      )}

      <p className="reason">Why this route: {result.reason}</p>
    </article>
  )
}
