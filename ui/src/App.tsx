import { useEffect, useState } from 'react'
import Answer from './Answer'
import Composer from './Composer'
import Evidence from './Evidence'
import Header from './Header'
import Steps from './Steps'
import { API_DOWN, streamAnswer } from './api'
import type { AskResponse, Health, Stage } from './types'

// Questions offered on the empty screen, one per kind of route.
const EXAMPLES = [
  'What does error E-402 mean?',
  'How many refunds were given for damaged items?',
  'Which Q3 2026 late refunds are not covered by the damaged-item exception?',
]

export default function App() {
  // --- health check (piece 1) ---
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState('')

  // --- asking a question (pieces 2 and 3) ---
  const [question, setQuestion] = useState('')                   // what is typed in the box
  const [asked, setAsked] = useState('')                         // the question being answered
  const [loading, setLoading] = useState(false)                  // true while the answer is on its way
  const [stages, setStages] = useState<Stage[]>([])              // stages reported so far (piece 3)
  const [result, setResult] = useState<AskResponse | null>(null) // the last answer
  const [askError, setAskError] = useState('')

  // --- evidence (piece 4) ---
  // Which evidence card is open ("doc-1", "sql", ...). It lives here, in the parent, because two
  // components need it: Answer opens cards (citation clicks) and Evidence shows them.
  const [openId, setOpenId] = useState<string | null>(null)

  useEffect(() => {
    fetch('/health')
      .then((response) => response.json())
      .then((data: Health) => setHealth(data))
      .catch(() => setHealthError(API_DOWN))
  }, [])

  // Sends a question: from the box, or from an example button.
  async function ask(text: string) {
    if (loading || !text.trim()) return
    setAsked(text)
    setQuestion('') // empty the box, like a chat app
    setLoading(true)
    setAskError('')
    setResult(null)
    setStages([])
    setOpenId(null)
    try {
      await streamAnswer(text, {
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

  // "New question": back to the empty screen.
  function startOver() {
    setAsked('')
    setResult(null)
    setStages([])
    setAskError('')
    setOpenId(null)
  }

  return (
    <div className="page">
      <main className="frame">
        <section className="chat" aria-label="Conversation">
          <Header health={health} healthError={healthError} canStartOver={asked !== '' && !loading}
            onStartOver={startOver} />

          <div className="thread">
            {asked === '' ? (
              <div className="empty">
                <h2>Ask about Brightcart's policies or its data.</h2>
                <p>
                  Questions about policies are answered from the documents, with each claim cited. Questions about
                  orders and refunds are answered with a read-only database query you can inspect.
                </p>
                <ul className="examples">
                  {EXAMPLES.map((example) => (
                    <li key={example}>
                      <button type="button" className="example" onClick={() => ask(example)}>{example}</button>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <div className="turn">
                <div className="ask">
                  <p className="ask-pill">{asked}</p>
                </div>
                <Steps stages={stages} result={result} onOpen={setOpenId} />
                {askError && <p className="error" role="alert">{askError}</p>}
                {result && <Answer result={result} onOpen={setOpenId} />}
              </div>
            )}
          </div>

          <Composer value={question} onChange={setQuestion} onSubmit={() => ask(question)} busy={loading}
            model={health?.model ?? 'Model'} />
        </section>

        <Evidence result={result} openId={openId}
          onToggle={(id) => setOpenId((current) => (current === id ? null : id))} />
      </main>
    </div>
  )
}
