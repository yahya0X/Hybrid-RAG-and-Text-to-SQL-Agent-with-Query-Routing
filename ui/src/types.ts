// Shapes of the JSON the API sends back. They mirror the Pydantic models in src/api/main.py.

export type Health = {
  status: 'ok' | 'degraded'
  model: string
  checks: Record<string, boolean> // e.g. { database: true, ollama: false, ... }
}

// The stages the pipeline reports while it works (STAGES in src/progress.py).
export type Stage = 'routing' | 'searching_documents' | 'querying_database' | 'writing_answer' | 'verifying'

// A document passage the answer used; number is the [n] in the answer text.
export type Source = {
  number: number
  file: string
  section: string
  text: string
  judge_score: number | null
}

// The read-only query the Accountant ran, and what it returned.
export type SqlResult = {
  sql: string
  explanation: string
  columns: string[]
  rows: unknown[][] // each row is a list of values: text, numbers or null
  row_count: number
  truncated: boolean
  elapsed_ms: number
}

export type ClaimCheck = {
  claim: string
  cited: number[]
  verdict: 'supported' | 'partial' | 'unsupported' | 'missing_passage'
  reason: string
}

// The Verifier's report on the answer.
export type Checks = {
  score: number | null // 0 to 100
  level: 'high' | 'medium' | 'low' | 'n/a'
  warning: string
  breakdown: Record<string, number>
  claims: ClaimCheck[]
  sql_read_back: string | null
  sql_read_back_verdict: string | null
  second_query: string | null
  second_query_reason: string | null
  sanity: string[]
  missing_from_answer: string[]
}

// The reply from POST /ask, and the "answer" event of POST /ask/stream.
export type AskResponse = {
  question: string
  route: 'documents' | 'database' | 'both' | 'none' | 'change'
  reason: string
  status: 'answered' | 'not_found' | 'refused' | 'needs_clarification' | 'blocked' | 'error'
  answer: string
  sources: Source[]
  sql: SqlResult | null
  verification: Checks | null
  seconds: number
}
