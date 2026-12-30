import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { getStudentHome, type Student, type StudentHome as Home } from '../api'
import { showField, showValue } from '../show'
import './notices.css'
import './progress.css'
import './home.css'

type Notice = Home['notices'][number]

const outcomeNames: Record<NonNullable<Notice['outcome']>, string> = {
  new_task: 'Changed for you',
  newly_eligible: 'You can now apply',
  no_longer_eligible: 'You can no longer apply',
  not_affected: 'Nothing changes for you',
  office_must_decide: 'The office is checking',
}

function NoticeCard({ notice }: { notice: Notice }) {
  return (
    <section className="change">
      <header>
        <h3>{notice.title}</h3>
        {notice.outcome && <span className={`status ${notice.outcome}`}>{outcomeNames[notice.outcome]}</span>}
      </header>
      <p>{notice.reason}</p>
      {notice.own && <p>You uploaded this notice yourself.</p>}
      <table>
        <thead>
          <tr>
            <th scope="col">
              <span className="hidden">Detail</span>
            </th>
            <th scope="col">Before</th>
            <th scope="col">Now</th>
          </tr>
        </thead>
        <tbody>
          {notice.changes.map((change) => (
            <tr key={change.field}>
              <th scope="row">{showField(change.field)}</th>
              <td>{showValue(change.field, change.old)}</td>
              <td>{showValue(change.field, change.new)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

export default function StudentHome({ student: me }: { student: Student }) {
  const [home, setHome] = useState<Home | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getStudentHome(me.id)
      .then(setHome)
      .catch((problem: Error) => setError(problem.message))
  }, [me.id])

  if (!home) {
    return (
      <>
        <h1>Hello, {me.name}</h1>
        {error ? <p role="alert">{error}</p> : <p>Loading… This can take a minute if the server was asleep.</p>}
      </>
    )
  }

  const { student, tasks, notices } = home
  const todo = tasks.filter((task) => task.kind === 'action' && task.status === 'todo')
  const next = todo[0] // The backend sends the most urgent one first.
  const done = (submitted: string[]) => (submitted.length ? submitted.join(', ') : 'nothing yet')

  return (
    <div className="home">
      <section className="hero">
        <div>
          <p>Hello, {me.name}</p>
          <h1>
            {next
              ? `You have ${todo.length} ${todo.length === 1 ? 'thing' : 'things'} to do`
              : tasks.some((task) => task.status === 'done')
                ? 'You have finished everything'
                : 'You have nothing to do right now'}
          </h1>
          {next?.time_left && (
            <p className={next.stuck ? 'urgent' : undefined}>
              {todo.length === 1 ? 'It is' : 'The first one is'} {next.time_left}.
            </p>
          )}
          {!next && <p>When a notice changes something for you, it appears here with the line it came from.</p>}
          <Link className="button" to="/student-tasks">
            {next ? 'Open my tasks' : 'See my tasks'}
          </Link>
        </div>
        {next && (
          <figure className="example">
            <figcaption>{next.notice}</figcaption>
            <div>
              <span>First notice</span>
              {next.before ? <q>{next.before}</q> : 'It did not mention this.'}
            </div>
            <div>
              <span>Revised notice</span>
              <q>{next.quote}</q>
            </div>
            <div className="result">
              <span>What you do</span>
              {next.title}
              {next.due && ` by ${showValue('deadline', next.due)}`}
            </div>
          </figure>
        )}
      </section>

      {home.demo && (
        <p className="demo-date">
          <strong>Demo date:</strong> {showValue('deadline', home.now)}. This is not today’s real date.
        </p>
      )}

      <div className="columns">
        <div>
          <h2>What changed</h2>
          {notices.length === 0 ? (
            <section className="change">
              <p>
                No revised notice has been approved yet. Do you have one that your office has not put here?{' '}
                <Link to="/my-notices">Upload it yourself</Link>
              </p>
            </section>
          ) : (
            notices.map((notice) => <NoticeCard key={notice.id} notice={notice} />)
          )}
        </div>

        <div>
          <h2>Your details</h2>
          <section className="change">
            <dl className="details">
              <div>
                <dt>Branch</dt>
                <dd>{student.branch}</dd>
              </div>
              <div>
                <dt>CGPA</dt>
                <dd>{student.cgpa.toFixed(1)}</dd>
              </div>
              <div>
                <dt>Subjects</dt>
                <dd>{student.subjects.join(', ')}</dd>
              </div>
              <div>
                <dt>Placement drive</dt>
                <dd>{student.applied ? `Applied. Submitted: ${done(student.submitted)}` : 'Not applied'}</dd>
              </div>
              <div>
                <dt>Scholarship</dt>
                <dd>
                  {student.scholarship.applied
                    ? `Applied. Submitted: ${done(student.scholarship.submitted)}`
                    : 'Not applied'}
                </dd>
              </div>
            </dl>
            <p className="promise">Fixed rules compare these details with each notice. We never send them to the AI.</p>
          </section>
        </div>
      </div>
    </div>
  )
}
