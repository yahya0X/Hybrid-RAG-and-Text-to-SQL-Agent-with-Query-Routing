import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import Answer from './Answer'
import Steps from './Steps'
import { API_DOWN, streamAnswer } from './api'
import type { AskResponse, Health, Stage } from './types'

// Friendlier names for the check keys the API uses.
const LABELS: Record<string, string> = {
  database: 'Database file',
  search_index: 'Search index',
  ollama: 'Ollama running',
  model_installed: 'Model installed',
}

export default function App() {
  // --- health check (piece 1) ---
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState('')

  // --- asking a question (pieces 2 and 3) ---
  const [question, setQuestion] = useState('')                   // what is typed in the box
  const [loading, setLoading] = useState(false)                  // true while the answer is on its way
  const [stages, setStages] = useState<Stage[]>([])              // stages reported so far (piece 3)
  const [result, setResult] = useState<AskResponse | null>(null) // the last answer
  const [askError, setAskError] = useState('')

  useEffect(() => {
    fetch('/health')
      .then((response) => response.json())
      .then((data: Health) => setHealth(data))
      .catch(() => setHealthError(API_DOWN))
  }, [])

  // Runs when the form is submitted (button click or Enter).
  async function ask(event: FormEvent) {
    event.preventDefault() // a form normally reloads the page; stop that
    setLoading(true)
    setAskError('')
    setResult(null)
    setStages([])
    try {
      await streamAnswer(question, {
        // Add the new stage to the list, unless it is the same as the last one.
        onStage: (stage) => setStages((previous) => (previous.at(-1) === stage ? previous : [...previous, stage])),
        onAnswer: (answer) => setResult(answer),
        onError: (message) => setAskError(message),
      })
    } catch (error) {
      // fetch throws a TypeError when it cannot connect at all
      setAskError(error instanceof TypeError ? API_DOWN : (error as Error).message)
    } finally {
      setLoading(false) // runs whether it worked or not
    }
  }

  const failing = health ? Object.entries(health.checks).filter(([, ok]) => !ok) : []

  return (
    <main>
      <h1>Brightcart assistant</h1>

      {healthError && <p className="error">{healthError}</p>}
      {health && (
        <p className={health.status === 'ok' ? 'ok' : 'bad'}>
          Model <strong>{health.model}</strong> is {health.status === 'ok' ? 'ready' : 'not ready'}.
          {failing.map(([name]) => ` ✗ ${LABELS[name] ?? name}.`)}
        </p>
      )}

      <form onSubmit={ask}>
        <input
          aria-label="Question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask about policies, orders or refunds"
          maxLength={500}
          disabled={loading}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? 'Thinking…' : 'Ask'}
        </button>
      </form>

      {(stages.length > 0 || result) && <Steps stages={stages} result={result} />}
      {askError && <p className="error">{askError}</p>}
      {result && <Answer result={result} />}
    </main>
  )
}
