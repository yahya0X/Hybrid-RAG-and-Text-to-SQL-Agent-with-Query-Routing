import type { AskResponse, Checks, Stage } from './types'

// What each stage is called while it runs.
const RUNNING: Record<Stage, string> = {
  routing: 'Choosing where to look',
  searching_documents: 'Searching the documents',
  querying_database: 'Querying the database',
  writing_answer: 'Writing the answer',
  verifying: 'Checking the answer',
}

// How the finished "Routed" step describes each route.
const ROUTE_TEXT: Record<AskResponse['route'], string> = {
  documents: 'to documents only.',
  database: 'to the database only.',
  both: 'to documents and the database.',
  none: 'nowhere: neither source covers this.',
  change: 'to a refusal: the request asks to change data.',
}

// "Refund Policy > 2. Refunds > 2.4 Exceptions" -> "Refund Policy 2.4 Exceptions"
function chipName(section: string): string {
  const parts = section.split(' > ')
  return parts.length > 1 ? `${parts[0]} ${parts[parts.length - 1]}` : section
}

// "4 claims against their sources, the SQL against your question and a second query"
function checkedText(v: Checks): string {
  const parts: string[] = []
  if (v.claims.length > 0) parts.push(`${v.claims.length} ${v.claims.length === 1 ? 'claim' : 'claims'} against their sources`)
  if (v.sql_read_back) parts.push('the SQL against your question')
  if (v.second_query) parts.push('the result with a second, independent query')
  if (parts.length < 2) return parts[0] ?? 'the answer'
  return `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}`
}

type Props = {
  stages: Stage[]             // stages reported so far, in order
  result: AskResponse | null  // the finished answer, once it arrives
}

// While working: a live list of stages. When done: the steps taken, like the mockup.
export default function Steps({ stages, result }: Props) {
  if (result) return <DoneSteps result={result} />
  return (
    <ul className="steps" aria-label="Progress" aria-live="polite">
      {stages.map((stage, i) => {
        const current = i === stages.length - 1 // the last stage reported is the one still running
        return (
          <li key={i} className={current ? 'step current' : 'step'}>
            <span className="step-mark">{current ? '…' : '✓'}</span>
            {RUNNING[stage]}
          </li>
        )
      })}
    </ul>
  )
}

function DoneSteps({ result }: { result: AskResponse }) {
  const { route, reason, sources, sql, verification } = result
  return (
    <ul className="steps" aria-label="Steps taken">
      <li className="step">
        <span className="step-label">Routed</span>
        <span className="step-text">
          {ROUTE_TEXT[route]} {reason}
        </span>
      </li>

      {sources.length > 0 && (
        <li className="step">
          <span className="step-label">Read</span>
          {sources.map((s) => (
            <span key={s.number} className="chip chip-doc" title={`${s.file}: ${s.section}`}>
              {chipName(s.section)}
            </span>
          ))}
        </li>
      )}

      {sql && (
        <li className="step">
          <span className="step-label">Ran</span>
          <span className="chip chip-data">1 read-only query</span>
          <span>
            {sql.row_count} {sql.row_count === 1 ? 'row' : 'rows'}
            {sql.truncated && ', cut at the row limit'}
          </span>
        </li>
      )}

      {verification && verification.level !== 'n/a' && (
        <li className="step">
          <span className="step-label">Checked</span>
          <span className="step-text">{checkedText(verification)}</span>
        </li>
      )}
    </ul>
  )
}
