import Icon from './Icon'
import type { Health } from './types'

// What to say when a /health check fails.
const PROBLEMS: Record<string, string> = {
  database: 'Database file missing',
  search_index: 'Documents not indexed',
  ollama: 'Ollama not running',
  model_installed: 'Model not installed',
}

type Props = {
  health: Health | null
  healthError: string
  canStartOver: boolean
  onStartOver: () => void
}

export default function Header({ health, healthError, canStartOver, onStartOver }: Props) {
  const problems = health
    ? Object.entries(health.checks).filter(([, ok]) => !ok).map(([name]) => PROBLEMS[name] ?? name)
    : []

  return (
    <header className="chat-head">
      <h1 className="app-title">Brightcart assistant</h1>
      <span className="badge-local">
        <Icon name="lock" />
        Runs locally
      </span>

      <div className="head-status" role="status">
        {healthError && (
          <span className="status status-bad">
            <i className="dot dot-bad" />
            API not reachable
          </span>
        )}
        {problems.map((problem) => (
          <span key={problem} className="status status-bad">
            <i className="dot dot-bad" />
            {problem}
          </span>
        ))}
        {health && problems.length === 0 && (
          <>
            <span className="status">
              <i className="dot dot-doc" />
              Documents indexed
            </span>
            <span className="status">
              <i className="dot dot-data" />
              Database is read-only
            </span>
          </>
        )}
      </div>

      <button type="button" className="icon-btn" aria-label="New question" title="New question"
        disabled={!canStartOver} onClick={onStartOver}>
        <Icon name="compose" />
      </button>
    </header>
  )
}
