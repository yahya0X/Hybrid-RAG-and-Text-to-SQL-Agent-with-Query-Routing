import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import Confidence from './Confidence'
import Icon from './Icon'
import QueryCard from './QueryCard'
import type { AskResponse } from './types'

// "SELECT ... FROM refunds r JOIN orders o ..." -> "Query on refunds and orders"
function queryTitle(sql: string): string {
  const tables = [...sql.matchAll(/\b(?:from|join)\s+([a-z_]+)/gi)].map((match) => match[1].toLowerCase())
  const unique = [...new Set(tables)] // a Set keeps each name once
  if (unique.length === 0) return 'Database query'
  if (unique.length === 1) return `Query on ${unique[0]}`
  return `Query on ${unique.slice(0, -1).join(', ')} and ${unique[unique.length - 1]}`
}

// The line under the "Evidence" heading.
function summary(result: AskResponse | null): string {
  if (!result) return 'Sources and checks for an answer appear here.'
  const used: string[] = []
  if (result.sources.length > 0) used.push(`${result.sources.length} ${result.sources.length === 1 ? 'passage' : 'passages'}`)
  if (result.sql) used.push('1 query')
  return used.length > 0 ? `For this answer: ${used.join(' and ')}` : 'No sources were used for this answer.'
}

type Props = {
  result: AskResponse | null   // null before the first answer: the column still shows, empty
  openId: string | null        // which card is open: "doc-1", "doc-2", ... "sql", or none
  onToggle: (id: string) => void
}

// The right-hand column: how sure the answer is, then one card per source.
export default function Evidence({ result, openId, onToggle }: Props) {
  const verification = result?.verification
  return (
    <aside className="evidence" aria-label="Evidence">
      <div className="ev-head">
        <h2>Evidence</h2>
        <p>{summary(result)}</p>
      </div>

      <div className="ev-scroll">
        {verification && verification.score !== null && <Confidence checks={verification} />}

        {result?.sources.map((s) => (
          <Card
            key={s.number}
            id={`doc-${s.number}`}
            tag={String(s.number)}
            kind="doc"
            title={s.section}
            subtitle={s.judge_score === null ? 'Passage' : `Passage, match ${s.judge_score}/10`}
            open={openId === `doc-${s.number}`}
            onToggle={onToggle}
          >
            <blockquote className="passage">{s.text}</blockquote>
            <p className="src-line">data/docs/{s.file}</p>
          </Card>
        ))}

        {result?.sql && (
          <Card
            id="sql"
            tag="Q1"
            kind="data"
            title={queryTitle(result.sql.sql)}
            subtitle={`Read-only query, ${result.sql.row_count} ${result.sql.row_count === 1 ? 'row' : 'rows'}`}
            open={openId === 'sql'}
            onToggle={onToggle}
          >
            <QueryCard sql={result.sql} checks={verification ?? null} />
          </Card>
        )}
      </div>
    </aside>
  )
}

type CardProps = {
  id: string
  tag: string               // the label in the coloured box: "1", "2", "Q1"
  kind: 'doc' | 'data'
  title: string
  subtitle: string
  open: boolean
  onToggle: (id: string) => void
  children: ReactNode       // whatever is written between <Card> and </Card>
}

// A card that opens and closes when its heading is clicked.
function Card({ id, tag, kind, title, subtitle, open, onToggle, children }: CardProps) {
  const ref = useRef<HTMLElement>(null) // a handle on this card's element on the page

  // When the card opens (for example from a citation click), scroll it into view.
  useEffect(() => {
    if (!open) return
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ref.current?.scrollIntoView({ block: 'nearest', behavior: calm ? 'auto' : 'smooth' })
  }, [open])

  return (
    <section className="ev" ref={ref}>
      <button type="button" className="ev-toggle" aria-expanded={open} aria-controls={`${id}-body`}
        onClick={() => onToggle(id)}>
        <span className={`ev-key ev-key-${kind}`}>{tag}</span>
        <span className="ev-name">
          {title}
          <small>{subtitle}</small>
        </span>
        <Icon name="chev" />
      </button>
      {open && (
        <div className="ev-body" id={`${id}-body`}>
          {children}
        </div>
      )}
    </section>
  )
}
