import Icon from './Icon'
import { formatSql, tokenizeSql } from './sql'
import type { Checks, SqlResult } from './types'

const MAX_SHOWN = 100 // rows drawn in the table; the query may return up to 1,000

// Plain words for the Verifier's verdicts (src/verifier/sql_checks.py).
const READ_BACK: Record<string, string> = {
  match: 'Matches your question',
  partial: 'Partly matches your question',
  mismatch: 'Does not match your question',
  failed: 'Could not be checked',
}
const SECOND_QUERY: Record<string, string> = {
  agree: 'A second, independently written query got the same result.',
  disagree: 'A second, independently written query got a different result.',
  failed: 'The second query could not be run.',
}

// How one table cell is written: empty cells as a dash, decimals with two places.
function show(value: unknown): string {
  if (value === null || value === undefined) return '–'
  if (typeof value === 'number' && !Number.isInteger(value)) return value.toFixed(2)
  return String(value)
}

export default function QueryCard({ sql, checks }: { sql: SqlResult; checks: Checks | null }) {
  const shown = sql.rows.slice(0, MAX_SHOWN)
  const rowWord = sql.row_count === 1 ? 'row' : 'rows'
  let caption = `${sql.row_count} ${rowWord}`
  if (sql.truncated) caption += ', cut at the row limit'
  if (sql.row_count > MAX_SHOWN) caption += `. Showing the first ${MAX_SHOWN}`

  return (
    <>
      {sql.explanation && <p className="explanation">{sql.explanation}</p>}
      <p className="note">Written by the Accountant and run with a read-only database connection.</p>
      <pre className="sql">
        {tokenizeSql(formatSql(sql.sql)).map((token, i) =>
          token.kind ? <span key={i} className={token.kind}>{token.text}</span> : token.text,
        )}
      </pre>
      <ul className="run-meta">
        <li><Icon name="check" />No write statements</li>
        <li><Icon name="check" />Row limit applied</li>
        <li>{sql.elapsed_ms} ms</li>
      </ul>

      {sql.row_count === 0 ? (
        <p className="note">The query returned no rows.</p>
      ) : (
        <div className="table-wrap">
          <table className="results">
            <caption>{caption}.</caption>
            <thead>
              <tr>
                {sql.columns.map((column, i) => (
                  <th key={i} scope="col">{column}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.map((row, i) => (
                <tr key={i}>
                  {row.map((value, j) => (
                    <td key={j} className={typeof value === 'number' ? 'r' : undefined}>{show(value)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {checks?.sql_read_back && (
        <div className="readback">
          Read back as
          <q>{checks.sql_read_back}</q>
          <span className={`verdict verdict-${checks.sql_read_back_verdict}`}>
            {READ_BACK[checks.sql_read_back_verdict ?? ''] ?? checks.sql_read_back_verdict}
          </span>
        </div>
      )}
      {checks?.second_query && (
        <p className={`note second verdict-${checks.second_query}`}>
          {SECOND_QUERY[checks.second_query] ?? checks.second_query}
        </p>
      )}
    </>
  )
}
