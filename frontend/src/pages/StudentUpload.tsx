import { type FormEvent, useEffect, useState } from 'react'
import { Link } from 'react-router'
import {
  answerQuestion,
  approveChanges,
  type Change,
  getOwnNotices,
  type Question,
  type Revision,
  type Student,
  t,
  uploadOwnNotices,
} from '../api'
import type { Text } from '../languages'
import { showField, showValue } from '../show'
import { AnswerBox } from './Questions'
import './notices.css'
import './questions.css'

const statuses: Record<Change['status'], Text> = {
  clear: 'Please check',
  needs_answer: 'Needs your answer',
  approved: 'Confirmed',
}

type CardProps = { revision: Revision; onSaved: (revision: Revision) => void }

// One uploaded notice. The student answers and confirms here, in place of the office.
function OwnNotice({ revision, onSaved }: CardProps) {
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState<Question | null>(null)
  const [problem, setProblem] = useState({ place: '', message: '' })

  const { id, changes, questions, outcomes } = revision
  const outcome = outcomes[0] // Only the student who uploaded it gets one.
  // Nothing to answer or confirm if this student is not affected, or the office has decided.
  const affected = !revision.replaced && outcome !== undefined && outcome.outcome !== 'not_affected'
  const ready = changes.filter((change) => change.status === 'clear' && change.id !== editing?.change_id)
  const confirmed = changes.filter((change) => change.status === 'approved').length

  async function save(place: string, request: Promise<Revision>) {
    setBusy(true)
    setProblem({ place: '', message: '' })
    try {
      onSaved(await request)
      setEditing(null)
    } catch (error) {
      setProblem({ place, message: (error as Error).message })
    }
    setBusy(false)
  }

  const confirm = (place: string, list: Change[]) => save(place, approveChanges(id, list.map((change) => change.id)))
  const showProblem = (place: string) => problem.place === place && <p role="alert">{problem.message}</p>

  return (
    <section className="tasks">
      <h2>{revision.title}</h2>
      <p>
        {t('{old} compared with {new}', { old: revision.old_notice.file_name, new: revision.new_notice.file_name })}
      </p>
      {revision.new_notice.notice_date < revision.old_notice.notice_date && (
        <p className="scan-note" role="alert">
          {t('The revised notice has an earlier date than the old one. Please check that you did not swap the two files.')}
        </p>
      )}
      {(revision.old_notice.saved_reading || revision.new_notice.saved_reading) && (
        <p className="scan-note">{t('The AI was not available, so we used a saved reading of this sample notice.')}</p>
      )}
      {(revision.old_notice.scanned || revision.new_notice.scanned) && (
        <p className="scan-note">{t('Read from a scan. Please check these lines against the PDF before you confirm.')}</p>
      )}

      {revision.replaced && (
        <p className="scan-note">
          {t('The office has now decided about this notice, so its answer counts instead of yours.')}{' '}
          <Link to="/student-tasks">{t('See your tasks')}</Link>
        </p>
      )}

      {changes.length === 0 ? (
        <p>{t('Nothing important changed between these two notices.')}</p>
      ) : revision.replaced ? null : (
        <div className="note">
          <h3>{t('What this means for you')}</h3>
          <p>{outcome ? outcome.reason : t('We can show what changed, but tasks for this kind of notice are not ready yet.')}</p>
          {outcome?.outcome === 'office_must_decide' && <p>{t('Your result depends on your answers below.')}</p>}
          {affected && (
            <p aria-live="polite">
              {confirmed === changes.length ? (
                <>
                  {t('You confirmed everything.')} <Link to="/student-tasks">{t('See your tasks')}</Link>
                </>
              ) : (
                <>
                  <strong>
                    {t('{count} of {all} changes confirmed.', { count: confirmed, all: changes.length })}
                  </strong>{' '}
                  {t('Your tasks appear after you confirm the changes they depend on.')}
                </>
              )}
            </p>
          )}
        </div>
      )}

      {affected && ready.length > 1 && (
        <div className="question">
          <button type="button" disabled={busy} onClick={() => confirm('all', ready)}>
            {t('Confirm these {count} changes', { count: ready.length })}
          </button>
          <p>{t('Compare them with your PDF first. You cannot undo this. If a line is wrong, do not confirm it.')}</p>
          {showProblem('all')}
        </div>
      )}

      {changes.map((change) => (
        <section className="change" key={change.id}>
          <header>
            <h3>{showField(change.field)}</h3>
            {affected && <span className={`status ${change.status}`}>{t(statuses[change.status])}</span>}
          </header>
          <p>{t('Before: {value}', { value: showValue(change.field, change.old.value) })}</p>
          <p className="now">
            {t('Now:')} <strong>{showValue(change.field, change.resolved_value ?? change.new.value)}</strong>
            {change.resolved_value !== null && ` ${t('(your answer)')}`}
          </p>
          <div className="side">
            {change.new.quote ? (
              <blockquote>
                {change.new.quote}
                {change.new.page !== null && <cite>{t('New notice, page {page}', { page: change.new.page })}</cite>}
              </blockquote>
            ) : (
              <p>{t('The new notice does not mention this.')}</p>
            )}
          </div>

          {questions
            .filter((question) => affected && question.change_id === change.id)
            .map((question) => (
              <div key={question.id}>
                <AnswerBox
                  question={question}
                  change={change}
                  busy={busy}
                  editing={editing?.id === question.id}
                  onEdit={(start) => setEditing(start ? question : null)}
                  onAnswer={(answer) => save(change.id, answerQuestion(id, question.id, answer))}
                />
                {question.answer === null && <p>{t('Not sure? Ask your college office first. Please do not guess.')}</p>}
              </div>
            ))}

          {affected && ready.includes(change) && (
            <div className="question">
              <button type="button" disabled={busy} onClick={() => confirm(change.id, [change])}>
                {t('Confirm')}<span className="hidden"> {showField(change.field)}</span>
              </button>
            </div>
          )}
          {showProblem(change.id)}
        </section>
      ))}
    </section>
  )
}

// Everything for one student. It starts again from nothing for each student (see `key` below).
function OwnNotices({ student }: { student: Student }) {
  const [notices, setNotices] = useState<Revision[]>([])
  const [oldFile, setOldFile] = useState<File | null>(null)
  const [newFile, setNewFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getOwnNotices(student.id)
      .then(setNotices)
      .catch((problem: Error) => setError(problem.message))
  }, [student.id])

  // Put a new notice at the top, or swap one we already show for its newest state.
  function keep(saved: Revision) {
    setNotices((all) =>
      all.some((item) => item.id === saved.id) ? all.map((item) => (item.id === saved.id ? saved : item)) : [saved, ...all],
    )
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!oldFile || !newFile) return
    setBusy(true)
    setError('')
    try {
      keep(await uploadOwnNotices(student.id, oldFile, newFile))
    } catch (problem) {
      setError((problem as Error).message)
    }
    setBusy(false)
  }

  return (
    <>
      <form className="upload" onSubmit={submit}>
        <label>
          {t('Old notice (PDF)')}
          <input
            type="file"
            accept="application/pdf,.pdf"
            required
            disabled={busy}
            onChange={(event) => setOldFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <label>
          {t('Revised notice (PDF)')}
          <input
            type="file"
            accept="application/pdf,.pdf"
            required
            disabled={busy}
            onChange={(event) => setNewFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <button type="submit" disabled={busy || !oldFile || !newFile}>
          {t(busy ? 'Reading…' : 'Check my notice')}
        </button>
      </form>
      <div aria-live="polite">
        {busy && (
          <p>
            {t('Reading the notices. This can take a minute if the server was asleep. A scan takes about a minute for each page.')}
          </p>
        )}
      </div>
      {error && <p role="alert">{error}</p>}

      {notices.map((revision) => (
        <OwnNotice key={revision.id} revision={revision} onSaved={keep} />
      ))}
    </>
  )
}

export default function StudentUpload({ student }: { student: Student }) {
  return (
    <>
      <h1>{t('My notices')}</h1>
      <p>{t('Got a revised notice that your office has not put here yet? Upload both versions and see what changes for you.')}</p>
      <p>{t('Other students cannot see what you upload here.')}</p>
      <OwnNotices key={student.id} student={student} />
    </>
  )
}
