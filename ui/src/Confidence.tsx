import type { Checks } from './types'

// The breakdown keys the Verifier sends (src/verifier/verify.py), in plain words and in display order.
const ROWS = [
  ['evidence', 'Passages match the question'],
  ['citations', 'Citations support their claims'],
  ['sql_matches_question', 'SQL answers the question asked'],
  ['second_query_agrees', 'A second query agrees'],
  ['answer_matches_rows', 'Answer states the query result'],
] as const

const LEVEL_TEXT: Record<Checks['level'], string> = { high: 'High', medium: 'Medium', low: 'Low', 'n/a': '' }

export default function Confidence({ checks }: { checks: Checks }) {
  const rows = ROWS.filter(([key]) => key in checks.breakdown) // only the checks that ran

  return (
    <section className="sure" aria-label="Confidence">
      <div className="sure-top">
        <span>How sure is this answer</span>
        <strong>
          {checks.score}
          <small>/100</small>
          <small className={`level level-${checks.level}`}>{LEVEL_TEXT[checks.level]}</small>
        </strong>
      </div>

      {rows.map(([key, label]) => {
        const value = checks.breakdown[key] // 0 to 1
        return (
          <div key={key} className="sure-row">
            <span>{label}</span>
            <span className="meter" aria-hidden="true">
              <i style={{ width: `${Math.round(value * 100)}%` }} />
            </span>
            <span className="sure-val">{value.toFixed(2)}</span>
          </div>
        )
      })}

      {checks.missing_from_answer.length > 0 && (
        <p className="issue">The answer leaves out: {checks.missing_from_answer.join(', ')}</p>
      )}
      {checks.sanity.map((issue) => (
        <p key={issue} className="issue">{issue}</p>
      ))}
    </section>
  )
}
