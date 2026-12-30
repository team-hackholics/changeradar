import { type FormEvent, useState } from 'react'
import { type Answer, type AnswerBlock, askQuestion, finishTask, type Student } from '../api'
import { outcomeNames, showField, showValue } from '../show'
import './notices.css'
import './questions.css'
import './ask.css'

const examples = ['Can I still apply?', 'What do I have to do?', 'Which documents do I need?', 'What changed?']

type Turn = { id: number; question: string; answer?: Answer; error?: string }

function showLookup({ tool, field, notice }: Answer['lookups'][number]) {
  const what = {
    detail: field ? showField(field) : 'One detail',
    result: 'What it means for you',
    changes: 'Everything that changed',
    tasks: 'Your open tasks',
    finish: 'The task you may have finished',
  }[tool]
  return notice ? `${what}, in ${notice}` : what
}

function Block({ block }: { block: AnswerBlock }) {
  const [state, setState] = useState<'open' | 'busy' | 'done'>('open')
  const [error, setError] = useState('')

  async function markDone(id: string) {
    setState('busy')
    setError('')
    try {
      await finishTask(id)
      setState('done')
    } catch (problem) {
      setError((problem as Error).message)
      setState('open')
    }
  }

  if (block.kind === 'nothing') {
    return <p>You have nothing left to do{block.notice && ` for ${block.notice}`}.</p>
  }
  if (block.kind === 'result') {
    return (
      <div className="found">
        <small>{block.notice}</small>
        <h3>{outcomeNames[block.outcome]}</h3>
        <p>{block.reason}</p>
      </div>
    )
  }
  if (block.kind === 'task') {
    return (
      <div className="found">
        <small>{block.notice}</small>
        <h3>{block.title}</h3>
        {block.due && (
          <p>
            Due {showValue('deadline', block.due)}
            {block.time_left && `, ${block.time_left}`}
          </p>
        )}
        {state === 'done' ? (
          <p role="status">
            <strong>Marked as done.</strong>
          </p>
        ) : (
          block.can_finish && (
            <>
              <p>Is this what you finished?</p>
              <button type="button" disabled={state === 'busy'} onClick={() => markDone(block.id)}>
                Yes, mark as done<span className="hidden"> {block.title}</span>
              </button>
            </>
          )
        )}
        {error && <p role="alert">{error}</p>}
      </div>
    )
  }
  return (
    <div className="found">
      <small>
        {block.notice}: {showField(block.field)}
      </small>
      <h3>
        {showValue(block.field, block.new)}
        {block.time_left && <span className="status needs_answer">{block.time_left}</span>}
      </h3>
      <p>
        {block.changed ? `Before: ${showValue(block.field, block.old)}` : 'This did not change.'}
        {block.confirmed && ' The line was unclear, so it was confirmed by a person.'}
      </p>
      {block.quote && (
        <div className="side">
          <blockquote>
            {block.quote}
            {block.page !== null && <cite>From the notice, page {block.page}</cite>}
          </blockquote>
        </div>
      )}
    </div>
  )
}

function Reply({ answer }: { answer: Answer }) {
  if (answer.blocks.length === 0) {
    return (
      <p>
        {answer.chosen_by === null
          ? 'No revised notice has been approved for you yet, so there is nothing to look up.'
          : 'I could not find that in your notices. I can look up dates, documents, who can apply, halls and your tasks.'}
      </p>
    )
  }
  return (
    <>
      {answer.blocks.map((block, index) => (
        <Block key={index} block={block} />
      ))}
      <details>
        <summary>How I found this</summary>
        <ol>
          <li>
            {answer.chosen_by === 'ai'
              ? 'The AI read your question and chose what to look up. It did not see your details.'
              : 'The AI was busy, so I matched the words in your question.'}
          </li>
          {answer.lookups.map((lookup, index) => (
            <li key={index}>Looked up: {showLookup(lookup)}</li>
          ))}
          <li>Every line above comes from an approved notice, not from the AI.</li>
        </ol>
      </details>
    </>
  )
}

export default function Ask({ student }: { student: Student }) {
  const [text, setText] = useState('')
  const [turns, setTurns] = useState<Turn[]>([]) // Newest first.
  const [busy, setBusy] = useState(false)

  async function ask(question: string) {
    const id = turns.length
    setBusy(true)
    setText('')
    setTurns((all) => [{ id, question }, ...all])
    let result: Partial<Turn>
    try {
      result = { answer: await askQuestion(student.id, question) }
    } catch (problem) {
      result = { error: (problem as Error).message }
      setText(question) // So it can be sent again.
    }
    setTurns((all) => all.map((turn) => (turn.id === id ? { ...turn, ...result } : turn)))
    setBusy(false)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    ask(text.trim())
  }

  return (
    <>
      <h1>Ask ChangeRadar</h1>
      <p>Ask about your notices in your own words. Every answer shows the line it comes from.</p>
      <section className="change ask-box">
        <form onSubmit={submit}>
          <label htmlFor="question">Your question</label>
          <div>
            <input
              id="question"
              value={text}
              maxLength={300}
              autoComplete="off"
              placeholder="For example: can I still apply?"
              onChange={(event) => setText(event.target.value)}
            />
            <button type="submit" disabled={busy || !text.trim()}>
              {busy ? 'Looking…' : 'Ask'}
            </button>
          </div>
        </form>
        <div className="examples">
          {examples.map((example) => (
            <button type="button" key={example} disabled={busy} onClick={() => ask(example)}>
              {example}
            </button>
          ))}
        </div>
        <p>Your question goes to an AI service, so leave out private details. We never add your name, marks or income.</p>
      </section>
      <div aria-live="polite">
        {turns.map((turn) => (
          <section className="change answer" key={turn.id}>
            <h2>{turn.question}</h2>
            {turn.error ? (
              <p role="alert">{turn.error}</p>
            ) : turn.answer ? (
              <Reply answer={turn.answer} />
            ) : (
              <p>Choosing what to look up…</p>
            )}
          </section>
        ))}
      </div>
    </>
  )
}
