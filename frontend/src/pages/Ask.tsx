import { type FormEvent, useState } from 'react'
import { type Answer, type AnswerBlock, askQuestion, finishTask, type Student, t } from '../api'
import type { Text } from '../languages'
import { Icon } from '../icons'
import { outcomeNames, showField, showValue } from '../show'
import './notices.css'
import './questions.css'
import './ask.css'

const examples: Text[] = ['Can I still apply?', 'What do I have to do?', 'Which documents do I need?', 'What changed?']

type Turn = { id: number; question: string; answer?: Answer; error?: string }

function showLookup({ tool, field, notice }: Answer['lookups'][number]) {
  const what = {
    detail: field ? showField(field) : t('One detail'),
    result: t('What it means for you'),
    changes: t('Everything that changed'),
    tasks: t('Your open tasks'),
    finish: t('The task you may have finished'),
  }[tool]
  return notice ? t('{what}, in {notice}', { what, notice }) : what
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
    return (
      <p>
        {block.notice
          ? t('You have nothing left to do for {notice}.', { notice: block.notice })
          : t('You have nothing left to do.')}
      </p>
    )
  }
  if (block.kind === 'result') {
    return (
      <div className="found">
        <p>{block.reason}</p>
      </div>
    )
  }
  if (block.kind === 'task') {
    return (
      <div className="found">
        <h4>{block.title}</h4>
        {block.due && (
          <p>
            {t('Due {date}', { date: showValue('deadline', block.due) })}
            {block.time_left && `, ${block.time_left}`}
          </p>
        )}
        {state === 'done' ? (
          <p role="status">
            <strong>{t('Marked as done.')}</strong>
          </p>
        ) : (
          block.can_finish && (
            <>
              <p>{t('Is this what you finished?')}</p>
              <button type="button" disabled={state === 'busy'} onClick={() => markDone(block.id)}>
                {t('Yes, mark as done')}<span className="hidden"> {block.title}</span>
              </button>
            </>
          )
        )}
        {block.confirmed_by === 'office' && <p>{t('The office confirms this after you have paid.')}</p>}
        {error && <p role="alert">{error}</p>}
      </div>
    )
  }
  return (
    <div className="found">
      <small>{showField(block.field)}</small>
      <h4>
        {showValue(block.field, block.new)}
        {block.time_left && <span className="status needs_answer">{block.time_left}</span>}
      </h4>
      <p>
        {block.changed ? t('Before: {value}', { value: showValue(block.field, block.old) }) : t('This did not change.')}
        {block.confirmed && ` ${t('The line was unclear, so it was confirmed by a person.')}`}
      </p>
      {block.quote && (
        <div className="side">
          <blockquote>
            {block.quote}
            {block.page !== null && <cite>{t('From the notice, page {page}', { page: block.page })}</cite>}
          </blockquote>
        </div>
      )}
    </div>
  )
}

// Everything about one notice, with what it means for the student at the top.
function AboutNotice({ notice, blocks }: { notice: string | null; blocks: AnswerBlock[] }) {
  const result = blocks.find((block) => block.kind === 'result')
  return (
    <section className="about">
      {notice && (
        <div className="about-top">
          <h3>{notice}</h3>
          {result && <span className={`status ${result.outcome}`}>{t(outcomeNames[result.outcome])}</span>}
        </div>
      )}
      {blocks.map((block, index) => (
        <Block key={index} block={block} />
      ))}
    </section>
  )
}

function Reply({ answer }: { answer: Answer }) {
  if (answer.blocks.length === 0) {
    return (
      <p>
        {answer.chosen_by === null
          ? t('No revised notice has been approved for you yet, so there is nothing to look up.')
          : t('I could not find that in your notices. I can look up dates, documents, who can apply, halls and your tasks.')}
      </p>
    )
  }
  const notices = [...new Set(answer.blocks.map((block) => block.notice))]
  return (
    <>
      <div className="abouts">
        {notices.map((notice) => (
          <AboutNotice key={notice} notice={notice} blocks={answer.blocks.filter((block) => block.notice === notice)} />
        ))}
      </div>
      <details>
        <summary>{t('How I found this')}</summary>
        <ol>
          <li>
            {answer.chosen_by === 'ai'
              ? t('The AI read your question and chose what to look up. It did not see your details.')
              : t('The AI could not help this time, so I matched the words in your question.')}
          </li>
          {answer.lookups.map((lookup, index) => (
            <li key={index}>{t('Looked up: {what}', { what: showLookup(lookup) })}</li>
          ))}
          <li>{t('Every line above comes from an approved notice, not from the AI.')}</li>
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
      <h1>{t('Ask ChangeRadar')}</h1>
      <p>{t('Ask about your notices in your own words. Every answer shows the line it comes from.')}</p>
      <section className="change ask-box">
        <form onSubmit={submit}>
          <label htmlFor="question">{t('Your question')}</label>
          <div>
            <input
              id="question"
              value={text}
              maxLength={300}
              autoComplete="off"
              placeholder={t('For example: can I still apply?')}
              onChange={(event) => setText(event.target.value)}
            />
            <button type="submit" disabled={busy || !text.trim()}>
              <Icon name="chat" />
              {t(busy ? 'Looking…' : 'Ask')}
            </button>
          </div>
        </form>
        <div className="examples">
          {examples.map((example) => (
            <button type="button" key={example} disabled={busy} onClick={() => ask(t(example))}>
              {t(example)}
            </button>
          ))}
        </div>
        <p>{t('Your question goes to an AI service, so leave out private details. We never add your name, marks or income.')}</p>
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
              <p>{t('Choosing what to look up…')}</p>
            )}
          </section>
        ))}
      </div>
    </>
  )
}
