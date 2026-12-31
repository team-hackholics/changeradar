import { type FormEvent, useEffect, useState } from 'react'
import { Link } from 'react-router'
import {
  answerQuestion,
  approveChanges,
  type Change,
  getRevision,
  getStudents,
  type Question,
  type Revision,
  revisionToOpen,
  type Student,
  t,
} from '../api'
import { BeforeNow, CardHead, Note } from '../cards'
import { Icon } from '../icons'
import { fieldIcon, showField, showValue, statusNames } from '../show'
import { WaitingReports } from './Reports'
import './notices.css'
import './questions.css'

type AnswerProps = {
  question: Question
  change: Change
  busy: boolean
  editing: boolean // The office is changing an answer that was already saved.
  onEdit: (editing: boolean) => void
  onAnswer: (answer: string) => void
}

// Also used when students upload their own notice.
// One question. The kind of answer we need decides what the office sees: two buttons or a box.
export function AnswerBox({ question, change, busy, editing, onEdit, onAnswer }: AnswerProps) {
  const { answer, answer_type: type } = question

  // Say so when the AI chose the words. The line from the notice is shown above, to check them against.
  const worded = question.fixed_text && question.fixed_text !== question.text && (
    <small className="worded">Worded by AI</small>
  )

  // After approval, students may have seen the result, so the answer can no longer change.
  if (change.status === 'approved') {
    const shown = type === 'yes_no' ? t(answer === 'yes' ? 'Yes' : 'No') : showValue(change.field, answer)
    return (
      <div className="question">
        <p className="ask">{question.text}</p>
        <p>{t('Your answer: {value}', { value: shown })}</p>
      </div>
    )
  }

  if (type === 'yes_no') {
    return (
      <div className="question" role="group" aria-label={question.text}>
        <p className="ask">{question.text}</p>
        <div className="buttons">
          {['yes', 'no'].map((reply) => (
            <button
              key={reply}
              type="button"
              className="choice"
              aria-pressed={answer === reply}
              disabled={busy}
              onClick={() => onAnswer(reply)}
            >
              {t(reply === 'yes' ? 'Yes' : 'No')}
            </button>
          ))}
        </div>
      </div>
    )
  }

  if (answer !== null && !editing) {
    return (
      <div className="question">
        <p className="ask">{question.text}</p>
        <p>{t('Your answer: {value}', { value: showValue(change.field, answer) })}</p>
        <button type="button" className="second" disabled={busy} onClick={() => onEdit(true)}>
          {t('Change answer')}
        </button>
      </div>
    )
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onAnswer(String(new FormData(event.currentTarget).get('answer')))
  }

  const isList = change.field === 'documents' || change.field === 'branches'
  // The browser gives us a clock, a calendar or a number box for free.
  const inputs = {
    time: { type: 'time' },
    datetime: { type: 'datetime-local' },
    number:
      change.field === 'max_income'
        ? { type: 'number', min: 1000, step: 1, placeholder: t('For example 250000') }
        : change.field === 'fee'
          ? { type: 'number', min: 1, step: 1, placeholder: t('For example 1200') }
          : { type: 'number', min: 0, max: 10, step: 0.01 },
    text: { type: 'text', placeholder: isList ? t('Use commas between items') : '' },
  }
  // A saved date looks like 2027-01-10T17:00:00+05:30. The calendar box wants only the first 16 letters.
  const saved = type === 'datetime' ? String(answer ?? '').slice(0, 16) : (answer ?? '')

  // The same unclear line was answered before. One click uses that answer, and nothing happens without it.
  const earlier = answer === null && question.earlier

  return (
    <form className="question" onSubmit={submit}>
      {earlier && (
        <div className="earlier">
          <p>
            The office answered this line before, in “{earlier.from}”:{' '}
            <strong>{showValue(change.field, earlier.answer)}</strong>
          </p>
          <button type="button" className="second" disabled={busy} onClick={() => onAnswer(String(earlier.answer))}>
            Use this answer
          </button>
        </div>
      )}
      <label>
        <span className="ask">{question.text}</span>
        {worded}
        <input name="answer" required disabled={busy} defaultValue={saved} {...inputs[type]} />
      </label>
      <div className="buttons">
        <button type="submit" disabled={busy}>
          {t('Save answer')}
        </button>
        {editing && (
          <button type="button" className="second" disabled={busy} onClick={() => onEdit(false)}>
            {t('Cancel')}
          </button>
        )}
      </div>
    </form>
  )
}

export default function Questions() {
  // What the page remembers. Changing one of these makes React draw the page again.
  const [revision, setRevision] = useState<Revision | null>(null)
  const [students, setStudents] = useState<Student[]>([])
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState<Question | null>(null)
  // What went wrong, and in which part of the page, so the message appears next to the button.
  const [problem, setProblem] = useState({ place: '', message: '' })

  // Runs once, when the page opens. It asks for the notice that was uploaded last.
  useEffect(() => {
    revisionToOpen()
      .then(getRevision)
      .then(setRevision)
      .catch((error: Error) => setLoadError(error.message))
    getStudents()
      .then(setStudents)
      .catch(() => {}) // Without the names we still show each student's id.
  }, [])

  // Every button uses this: save, then show the notice the backend sends back.
  // While one click is being saved, the other buttons are switched off.
  async function save(place: string, request: Promise<Revision>) {
    setBusy(true)
    setProblem({ place: '', message: '' })
    try {
      setRevision(await request)
      setEditing(null)
    } catch (error) {
      setProblem({ place, message: (error as Error).message })
    }
    setBusy(false)
  }

  if (loadError || !revision) {
    return (
      <>
        <h1>Questions</h1>
        <WaitingReports />
        {loadError ? <p role="alert">{loadError}</p> : <p>Loading…</p>}
      </>
    )
  }

  const { id, changes, questions, outcomes } = revision
  const isDraft = revision.status === 'draft'
  const isOld = revision.status === 'archived' // The sample was started again. The backend refuses every change.
  const canApprove = revision.status === 'published'
  const open = questions.filter((question) => question.answer === null).length
  // While an answer is being changed, its change is not ready. Otherwise the old answer could be approved by mistake.
  const ready = changes.filter((change) => change.status === 'clear' && change.id !== editing?.change_id)
  const approved = changes.filter((change) => change.status === 'approved').length
  const waiting = outcomes.filter((item) => item.outcome === 'office_must_decide')
  const approve = (place: string, list: Change[]) =>
    save(place, approveChanges(id, list.map((change) => change.id)))
  const showProblem = (place: string) => problem.place === place && <p role="alert">{problem.message}</p>

  return (
    <>
      <h1>Questions</h1>
      <WaitingReports />
      <h2>{revision.title}</h2>

      {changes.length === 0 ? (
        <p>Nothing important changed, so there is nothing to answer or approve.</p>
      ) : (
        // aria-live: a screen reader reads this line out when the numbers change.
        <p aria-live="polite">
          <strong>
            {open} {open === 1 ? 'question' : 'questions'} to answer
          </strong>
          , {approved} of {changes.length} {changes.length === 1 ? 'change' : 'changes'} approved.
        </p>
      )}

      {isOld && (
        <p className="scan-note">
          The sample was started again, so this is an old copy. <Link to="/upload">Go to Upload</Link>
        </p>
      )}

      {isDraft && (
        <Note icon="info">
          <p>
            This notice is a draft. You can answer the questions now. To approve, first publish it on the{' '}
            <Link to="/changes">Changes page</Link>.
          </p>
        </Note>
      )}

      {!isOld && waiting.length > 0 && (
        <Note icon="clock">
          <h3>Waiting for your answer</h3>
          <ul>
            {waiting.map((item) => (
              <li key={item.student_id}>
                <strong>{students.find((student) => student.id === item.student_id)?.name ?? item.student_id}:</strong>{' '}
                {item.reason}
              </li>
            ))}
          </ul>
        </Note>
      )}

      {canApprove && ready.length > 1 && (
        <div className="question">
          <button type="button" disabled={busy} onClick={() => approve('all', ready)}>
            <Icon name="check" />
            Approve the {ready.length} ready changes
          </button>
          <p>Students can see a task once every change it depends on is approved. You cannot undo this.</p>
          {showProblem('all')}
        </div>
      )}

      {!isOld && changes.length > 0 && approved === changes.length && (
        <p>
          Everything is approved. <Link to="/student-tasks">See the student tasks</Link>
        </p>
      )}

      {changes.map((change) => (
        <section className="change" key={change.id}>
          <CardHead icon={fieldIcon(change.field)} title={showField(change.field, revision.notice_type)}>
            <span className={`status ${change.status}`}>{statusNames[change.status]}</span>
          </CardHead>
          <BeforeNow
            before={showValue(change.field, change.old.value)}
            now={showValue(change.field, change.resolved_value ?? change.new.value)}
            note={change.resolved_value !== null ? '(your answer)' : undefined}
          />
          <div className="side">
            {change.new.quote ? (
              <blockquote>
                {change.new.quote}
                {change.new.page !== null && <cite>New notice, page {change.new.page}</cite>}
              </blockquote>
            ) : (
              <p>The new notice does not mention this.</p>
            )}
          </div>

          {questions
            .filter((question) => question.change_id === change.id)
            .map((question) => (
              <AnswerBox
                key={question.id}
                question={question}
                change={change}
                busy={busy || isOld}
                editing={editing?.id === question.id}
                onEdit={(start) => setEditing(start ? question : null)}
                onAnswer={(answer) => save(change.id, answerQuestion(id, question.id, answer))}
              />
            ))}

          {canApprove && ready.includes(change) && (
            <div className="question">
              <button type="button" disabled={busy} onClick={() => approve(change.id, [change])}>
                <Icon name="check" />
                Approve<span className="hidden"> {showField(change.field, revision.notice_type)}</span>
              </button>
            </div>
          )}
          {showProblem(change.id)}
        </section>
      ))}
    </>
  )
}
