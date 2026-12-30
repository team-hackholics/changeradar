import { type FormEvent, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  answerQuestion,
  approveChanges,
  type Change,
  getOwnNotices,
  getStudents,
  type Question,
  type Revision,
  type Student,
  uploadOwnNotices,
} from '../api'
import { showField, showValue } from '../show'
import { AnswerBox } from './Questions'
import './notices.css'
import './questions.css'

const statuses: Record<Change['status'], string> = {
  clear: 'Please check',
  needs_answer: 'Needs your answer',
  approved: 'Confirmed',
}

type CardProps = { revision: Revision; student: Student; onSaved: (revision: Revision) => void }

// One uploaded notice. The student answers and confirms here, in place of the office.
function OwnNotice({ revision, student, onSaved }: CardProps) {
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
        {revision.old_notice.file_name} compared with {revision.new_notice.file_name}
      </p>
      {revision.new_notice.notice_date < revision.old_notice.notice_date && (
        <p className="scan-note" role="alert">
          The revised notice has an earlier date than the old one. Please check that you did not swap the two files.
        </p>
      )}
      {(revision.old_notice.saved_reading || revision.new_notice.saved_reading) && (
        <p className="scan-note">The AI was not available, so we used a saved reading of this sample notice.</p>
      )}
      {(revision.old_notice.scanned || revision.new_notice.scanned) && (
        <p className="scan-note">Read from a scan. Please check these lines against the PDF before you confirm.</p>
      )}

      {revision.replaced && (
        <p className="scan-note">
          The office has now decided about this notice, so its answer counts instead of yours.{' '}
          <Link to={`/student-tasks?student=${student.id}`}>See your tasks</Link>
        </p>
      )}

      {changes.length === 0 ? (
        <p>Nothing important changed between these two notices.</p>
      ) : revision.replaced ? null : (
        <div className="note">
          <h3>What this means for you</h3>
          <p>{outcome ? outcome.reason : 'We can show what changed, but tasks for this kind of notice are not ready yet.'}</p>
          {outcome?.outcome === 'office_must_decide' && <p>Your result depends on your answers below.</p>}
          {affected && (
            <p aria-live="polite">
              {confirmed === changes.length ? (
                <>
                  You confirmed everything. <Link to={`/student-tasks?student=${student.id}`}>See your tasks</Link>
                </>
              ) : (
                <>
                  <strong>
                    {confirmed} of {changes.length} {changes.length === 1 ? 'change' : 'changes'} confirmed.
                  </strong>{' '}
                  Your tasks appear after you confirm the changes they depend on.
                </>
              )}
            </p>
          )}
        </div>
      )}

      {affected && ready.length > 1 && (
        <div className="question">
          <button type="button" disabled={busy} onClick={() => confirm('all', ready)}>
            Confirm these {ready.length} changes
          </button>
          <p>Compare them with your PDF first. You cannot undo this. If a line is wrong, do not confirm it.</p>
          {showProblem('all')}
        </div>
      )}

      {changes.map((change) => (
        <section className="change" key={change.id}>
          <header>
            <h3>{showField(change.field)}</h3>
            {affected && <span className={`status ${change.status}`}>{statuses[change.status]}</span>}
          </header>
          <p>Before: {showValue(change.field, change.old.value)}</p>
          <p className="now">
            Now: <strong>{showValue(change.field, change.resolved_value ?? change.new.value)}</strong>
            {change.resolved_value !== null && ' (your answer)'}
          </p>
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
                {question.answer === null && <p>Not sure? Ask your college office first. Please do not guess.</p>}
              </div>
            ))}

          {affected && ready.includes(change) && (
            <div className="question">
              <button type="button" disabled={busy} onClick={() => confirm(change.id, [change])}>
                Confirm<span className="hidden"> {showField(change.field)}</span>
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
          Old notice (PDF)
          <input
            type="file"
            accept="application/pdf,.pdf"
            required
            disabled={busy}
            onChange={(event) => setOldFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <label>
          Revised notice (PDF)
          <input
            type="file"
            accept="application/pdf,.pdf"
            required
            disabled={busy}
            onChange={(event) => setNewFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <button type="submit" disabled={busy || !oldFile || !newFile}>
          {busy ? 'Reading…' : 'Check my notice'}
        </button>
      </form>
      <div aria-live="polite">
        {busy && (
          <p>
            Reading the notices. This can take a minute if the server was asleep. A scan takes about a minute for each page.
          </p>
        )}
      </div>
      {error && <p role="alert">{error}</p>}

      {notices.map((revision) => (
        <OwnNotice key={revision.id} revision={revision} student={student} onSaved={keep} />
      ))}
    </>
  )
}

export default function StudentUpload() {
  const [students, setStudents] = useState<Student[]>([])
  const [error, setError] = useState('')
  // The same address style as the Student tasks page: /my-notices?student=asha
  const [params, setParams] = useSearchParams()

  useEffect(() => {
    getStudents()
      .then(setStudents)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  const chosen = students.find((student) => student.id === params.get('student')) ?? students[0]

  return (
    <>
      <h1>My notices</h1>
      <p>Got a revised notice that your office has not put here yet? Upload both versions and see what changes for you.</p>
      {error && <p role="alert">{error}</p>}
      {!error && !chosen && <p>Loading…</p>}
      {chosen && (
        <>
          <div className="question">
            <label>
              <span className="ask">Student</span>
              <select value={chosen.id} onChange={(event) => setParams({ student: event.target.value })}>
                {students.map((student) => (
                  <option key={student.id} value={student.id}>
                    {student.name}
                  </option>
                ))}
              </select>
            </label>
            <p>There is no login yet, so choose a student. Only this student gets tasks from the notice.</p>
          </div>
          <OwnNotices key={chosen.id} student={chosen} />
        </>
      )}
    </>
  )
}
