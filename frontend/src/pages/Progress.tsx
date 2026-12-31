import { type ChangeEvent, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import {
  currentRevisionId,
  getProgress,
  getRevision,
  type PaidList,
  runReminders,
  type Progress as ProgressData,
  type Revision,
  revisionToOpen,
  type StudentProgress,
  uploadPaidList,
} from '../api'
import { CardHead, Note } from '../cards'
import { Avatar, Icon, type IconName } from '../icons'
import { showValue } from '../show'
import './notices.css'
import './progress.css'

const stateNames: Record<StudentProgress['state'], string> = {
  stuck: 'Stuck',
  todo: 'To do',
  waiting: 'Waiting for you',
  finished: 'Finished',
  nothing: 'Nothing to do',
}

const stateIcons: Record<'stuck' | 'todo' | 'waiting' | 'finished', IconName> = {
  stuck: 'alert',
  todo: 'tasks',
  waiting: 'clock',
  finished: 'check',
}

const taskNames: Record<StudentProgress['tasks'][number]['status'], string> = {
  waiting_approval: 'Hidden until you approve',
  todo: 'To do',
  done: 'Done',
}

// What the paid list did, in one line.
function describe({ paid, already, no_fee, unknown }: PaidList): string {
  const parts = [paid.length > 0 ? `Marked as paid: ${paid.join(', ')}.` : 'Nobody new was marked as paid.']
  if (already.length > 0) parts.push(`Already paid: ${already.join(', ')}.`)
  if (no_fee.length > 0) parts.push(`No open fee: ${no_fee.join(', ')}.`)
  if (unknown.length > 0) parts.push(`We do not know these ids: ${unknown.join(', ')}.`)
  return parts.join(' ')
}

export default function Progress() {
  const [revision, setRevision] = useState<Revision | null>(null)
  const [progress, setProgress] = useState<ProgressData | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const [checks, setChecks] = useState(0)
  const [message, setMessage] = useState('')
  const paidList = useRef<HTMLInputElement>(null)

  // Runs when the page opens, and again after each click on "Check again".
  // Both calls start together, and the page is drawn once both have answered.
  useEffect(() => {
    revisionToOpen()
      .then((id) => Promise.all([getRevision(id), getProgress(id)]))
      .then(([notice, students]) => {
        setRevision(notice)
        setProgress(students)
        setError('')
      })
      .catch((problem: Error) => setError(problem.message))
      .finally(() => setBusy(false))
  }, [checks])

  function checkAgain() {
    setBusy(true)
    setChecks(checks + 1)
  }

  async function markPaid(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget
    const file = input.files?.[0]
    if (!file) return
    setBusy(true)
    setMessage('')
    try {
      setMessage(describe(await uploadPaidList(currentRevisionId(), file)))
      checkAgain()
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
    input.value = '' // So the same file can be chosen again.
  }

  async function remind() {
    setBusy(true)
    setMessage('')
    try {
      const { sent, already } = await runReminders(currentRevisionId())
      const names = [...new Set(sent.map((item) => item.student))].join(', ')
      if (names) setMessage(`Reminded ${names}. They see it on their tasks page.`)
      else if (already) setMessage('Everyone who is stuck was already reminded in the last 24 hours.')
      else setMessage('Nobody is stuck, so no reminder was needed.')
      checkAgain()
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  if (!revision || !progress) {
    return (
      <>
        <h1>Progress</h1>
        {error ? <p role="alert">{error}</p> : <p>Loading…</p>}
      </>
    )
  }

  // Without outcomes we have no rules for this kind of notice yet, so "Nothing to do" would be wrong.
  if (revision.outcomes.length === 0) {
    return (
      <>
        <h1>Progress</h1>
        <h2>{revision.title}</h2>
        <p>Tasks for this kind of notice are not ready yet.</p>
      </>
    )
  }

  const { students, demo, now } = progress
  const hasFee = students.some(({ tasks }) =>
    tasks.some((task) => task.confirmed_by === 'office' && task.status !== 'waiting_approval'),
  )
  const count = (state: StudentProgress['state']) => students.filter((student) => student.state === state).length

  return (
    <>
      <h1>Progress</h1>
      <h2>{revision.title}</h2>

      {demo && (
        <p className="demo-date">
          <Icon name="calendar" />
          <span>
            <strong>Demo date:</strong> {showValue('deadline', now)}. This is not today’s real date.
          </span>
        </p>
      )}
      {revision.status === 'archived' && (
        <p className="scan-note">
          The sample was started again, so this is an old copy. <Link to="/upload">Go to Upload</Link>
        </p>
      )}
      {revision.status === 'draft' && (
        <Note icon="info">
          <p>
            This notice is a draft, so students cannot see it yet. Publish it on the <Link to="/changes">Changes page</Link>.
          </p>
        </Note>
      )}

      <dl className="counts" aria-live="polite">
        {(['stuck', 'todo', 'waiting', 'finished'] as const).map((state) => (
          <div key={state} className={state}>
            <dt>{stateNames[state]}</dt>
            <dd>
              <Icon name={stateIcons[state]} />
              {count(state)}
            </dd>
          </div>
        ))}
      </dl>

      <div className="actions">
        {revision.status === 'published' && (
          <button type="button" disabled={busy} onClick={remind}>
            <Icon name="megaphone" />
            Run reminders now
          </button>
        )}
        {revision.status === 'published' && hasFee && (
          <>
            <button type="button" className="second" disabled={busy} onClick={() => paidList.current?.click()}>
              <Icon name="upload" />
              Upload paid list
            </button>
            <input ref={paidList} type="file" accept=".csv,text/csv" aria-label="Paid list (CSV)" hidden onChange={markPaid} />
          </>
        )}
        <button type="button" className="refresh" disabled={busy} onClick={checkAgain}>
          <Icon name="refresh" />
          {busy ? 'Checking…' : 'Check again'}
        </button>
      </div>
      {revision.status === 'published' && hasFee && (
        <p>
          <small>The paid list is a CSV file with an “id” column: the students who have paid on the college’s own site.</small>
        </p>
      )}
      <p aria-live="polite">{message}</p>
      {error && <p role="alert">{error}</p>}

      {students.map((student) => (
        <section className="change person" key={student.id}>
          <header>
            <div className="card-title">
              <Avatar name={student.name} />
              <h3>{student.name}</h3>
            </div>
            <span className={`status ${student.state}`}>{stateNames[student.state]}</span>
          </header>

          {student.open_question && (
            <p>
              This student’s result depends on your answer. <Link to="/questions">Go to questions</Link>
            </p>
          )}
          {student.tasks.length > 0 ? (
            <ul className="jobs">
              {student.tasks.map((task) => (
                <li key={task.id}>
                  <strong>{task.title}</strong>
                  <span className={task.stuck ? 'late' : undefined}>
                    {taskNames[task.status]}
                    {task.time_left && `, ${task.time_left}`}
                  </span>
                  {task.due && task.status !== 'done' && <small>Deadline: {showValue('deadline', task.due)}</small>}
                  {task.reminded_at && task.status === 'todo' && (
                    <small>
                      Reminded{task.reminded_by === 'agent' && ' by the agent'}: {showValue('deadline', task.reminded_at)}
                    </small>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            !student.open_question && (
              <p>
                {student.state === 'waiting'
                  ? 'Nothing to do, but there is news for this student once you approve it.'
                  : 'This student has nothing to do for this notice.'}
              </p>
            )
          )}
        </section>
      ))}

      {revision.log && (
        <section className="change activity">
          <CardHead icon="clock" title="Activity" />
          {demo && <p>These are the real times, not the demo date.</p>}
          <ol>
            {[...revision.log].reverse().map((entry, index) => (
              <li key={revision.log!.length - index}>
                <strong>{entry.who}</strong> {entry.what}
                <small>{showValue('deadline', entry.at)}</small>
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  )
}
