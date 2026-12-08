import type { FormEvent } from 'react'
import Icon from './Icon'

type Props = {
  value: string                    // what is typed in the box
  onChange: (value: string) => void
  onSubmit: () => void
  busy: boolean                    // an answer is on its way: sending is paused
  model: string                    // shown as a label: the model the API reports
}

// The box at the bottom where questions are typed.
export default function Composer({ value, onChange, onSubmit, busy, model }: Props) {
  function submit(event: FormEvent) {
    event.preventDefault() // a form normally reloads the page; stop that
    onSubmit()
  }

  return (
    <form className="composer" onSubmit={submit}>
      <div className="composer-inner">
        <div className="composer-box">
          <input
            className="composer-input"
            aria-label="Ask a question"
            placeholder="Ask about your documents or your data"
            value={value}
            onChange={(event) => onChange(event.target.value)}
            maxLength={500}
          />
          <div className="tools">
            <span className="model">
              <Icon name="chip" />
              {model}
              <span className="model-tag">Local</span>
            </span>
            <span className="spacer" />
            <button className="send" type="submit" aria-label="Send question" disabled={busy || !value.trim()}>
              <Icon name="up" />
            </button>
          </div>
        </div>
        <p className="footnote">Answers come from a local model. Check the evidence before you act on them.</p>
      </div>
    </form>
  )
}
