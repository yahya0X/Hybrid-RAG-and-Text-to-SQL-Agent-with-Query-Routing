// Splits the answer into claims (sentences) and decides which source backs each one.
import type { AskResponse, ClaimCheck } from './types'

// doc = backed by a document, data = backed by the query, gap = no source found, plain = nothing to show
export type ClaimKind = 'doc' | 'data' | 'gap' | 'plain'

export type Claim = {
  text: string    // the sentence without its [n] markers
  cited: number[] // passage numbers it points to
  kind: ClaimKind // which coloured edge it gets
  note: string    // the Verifier's reason, shown on hover ('' if there is none)
}

// The same rules as the Verifier (src/verifier/citations.py), so both split the answer identically.
const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g             // [1]  [2, 3]
const SENTENCE_END = /(?<=[.!?])\s+(?!\[)/                // after . ! ? unless a citation follows
const DATABASE_CLAIM = /according to the database|the database (shows|says)|query result/i

export function toClaims(result: AskResponse): Claim[] {
  const checks = result.verification?.claims ?? []
  const sentences = result.answer
    .split(SENTENCE_END)
    .map((s) => s.trim())
    .filter((s) => s !== '')

  return sentences.map((sentence) => {
    // "[1]" and "[2, 3]" -> [1, 2, 3]
    const cited = [...sentence.matchAll(CITATION)].flatMap((match) => match[1].split(',').map(Number))
    const bare = sentence.replace(CITATION, '').trim()      // exactly how the Verifier stores the claim
    const check = checks.find((c) => c.claim === bare)       // the Verifier's verdict on this sentence, if any
    const text = bare.replace(/\s+([.,;:!?])/g, '$1')        // "the card ." -> "the card." for display
    return { text, cited, kind: kindOf(result, text, cited, check), note: check?.reason ?? '' }
  })
}

function kindOf(result: AskResponse, text: string, cited: number[], check: ClaimCheck | undefined): ClaimKind {
  if (result.status === 'not_found' || result.status === 'needs_clarification') return 'gap'
  if (result.status !== 'answered') return 'plain' // refusals and errors are messages, not claims
  if (check) return check.verdict === 'supported' || check.verdict === 'partial' ? 'doc' : 'gap'
  // The Verifier skips database sentences; they are checked by the SQL checks instead.
  if (result.sql && (DATABASE_CLAIM.test(text) || result.sources.length === 0)) return 'data'
  if (cited.length > 0) return 'doc' // cited, but not checked (verification was off)
  return 'plain'
}
