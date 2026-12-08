// Light formatting and colouring for the SQL shown in the query card.
// Display only: the query that actually ran is never changed.

export type SqlToken = {
  text: string
  kind: 'k' | 's' | 'n' | '' // keyword, quoted string, number, anything else
}

const STRING = /('(?:[^']|'')*')/ // a quoted value such as 'damaged' ('' inside is an escaped quote)
const CLAUSE = /\s+(left join|inner join|join|from|where|group by|having|order by|limit|union)\b/gi
const TOKEN = /('(?:[^']|'')*'|\b[A-Za-z_][A-Za-z0-9_]*\b|\b\d+(?:\.\d+)?\b)/
const KEYWORDS = new Set([
  'select', 'from', 'join', 'left', 'inner', 'outer', 'on', 'where', 'and', 'or', 'not', 'in', 'is',
  'null', 'as', 'group', 'by', 'order', 'having', 'limit', 'between', 'like', 'case', 'when', 'then',
  'else', 'end', 'distinct', 'count', 'sum', 'avg', 'min', 'max', 'round', 'desc', 'asc', 'union',
  'with', 'julianday', 'date', 'strftime', 'coalesce',
])

// Starts each main clause (FROM, JOIN, WHERE, ...) on its own line. Quoted values are left alone.
export function formatSql(sql: string): string {
  return sql
    .trim()
    .split(STRING) // with a capturing group, the quoted values land at the odd positions
    .map((part, i) => (i % 2 === 1 ? part : part.replace(CLAUSE, '\n$1')))
    .join('')
}

// Cuts the SQL into pieces and labels each one, so keywords, strings and numbers can be coloured.
export function tokenizeSql(sql: string): SqlToken[] {
  return sql
    .split(TOKEN)
    .filter((piece) => piece !== '')
    .map((text): SqlToken => {
      if (text.startsWith("'")) return { text, kind: 's' }
      if (/^\d/.test(text)) return { text, kind: 'n' }
      if (KEYWORDS.has(text.toLowerCase())) return { text, kind: 'k' }
      return { text, kind: '' }
    })
}
