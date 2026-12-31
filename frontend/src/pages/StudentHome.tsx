import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { getStudentHome, type Student, type StudentHome as Home, t } from '../api'
import { CardHead } from '../cards'
import { Icon, type IconName } from '../icons'
import { outcomeNames, showField, showValue, showCgpa } from '../show'
import './notices.css'
import './progress.css'
import './home.css'

type Notice = Home['notices'][number]

function NoticeCard({ notice }: { notice: Notice }) {
  return (
    <section className="change">
      <CardHead icon="file" title={notice.title}>
        {notice.outcome && <span className={`status ${notice.outcome}`}>{t(outcomeNames[notice.outcome])}</span>}
      </CardHead>
      <p>{notice.reason}</p>
      {notice.own && <p>{t('You uploaded this notice yourself.')}</p>}
      <table>
        <thead>
          <tr>
            <th scope="col">
              <span className="hidden">{t('Detail')}</span>
            </th>
            <th scope="col">{t('Before')}</th>
            <th scope="col">{t('Now')}</th>
          </tr>
        </thead>
        <tbody>
          {notice.changes.map((change) => (
            <tr key={change.field}>
              <th scope="row">{showField(change.field, notice.notice_type)}</th>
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
        <h1>{t('Hello, {name}', { name: me.name })}</h1>
        {error ? <p role="alert">{error}</p> : <p>{t('Loading… This can take a minute if the server was asleep.')}</p>}
      </>
    )
  }

  const { student, tasks, notices } = home
  const todo = tasks.filter((task) => task.kind === 'action' && task.status === 'todo')
  const next = todo[0] // The backend sends the most urgent one first.
  const done = (submitted: string[]) => (submitted.length ? submitted.join(', ') : t('nothing yet'))
  const applied = (yes: boolean, submitted: string[]) =>
    yes ? t('Applied. Submitted: {list}', { list: done(submitted) }) : t('Not applied')
  const details: { name: string; icon: IconName; value: string }[] = [
    { name: t('Branch'), icon: 'layers', value: student.branch },
    { name: t('CGPA'), icon: 'award', value: showCgpa(student.cgpa) },
    { name: t('Subjects'), icon: 'book', value: student.subjects.join(', ') },
    { name: t('Placement drive'), icon: 'building', value: applied(student.applied, student.submitted) },
    { name: t('Scholarship'), icon: 'rupee', value: applied(student.scholarship.applied, student.scholarship.submitted) },
  ]

  return (
    <div className="home">
      <section className="hero student">
        <div>
          <p className="pill">{t('Hello, {name}', { name: me.name })}</p>
          <h1>
            {next
              ? t(todo.length === 1 ? 'You have {count} thing to do' : 'You have {count} things to do', { count: todo.length })
              : tasks.some((task) => task.status === 'done')
                ? t('You have finished everything')
                : t('You have nothing to do right now')}
          </h1>
          {next?.time_left && (
            <p className={next.stuck ? 'urgent' : undefined}>
              {t(todo.length === 1 ? 'It is {left}.' : 'The first one is {left}.', { left: next.time_left })}
            </p>
          )}
          {!next && <p>{t('When a notice changes something for you, it appears here with the line it came from.')}</p>}
          <div className="actions">
            <Link className="button" to="/student-tasks">
              {t(next ? 'Open my tasks' : 'See my tasks')}
              <Icon name="arrow" />
            </Link>
            <Link className="button second" to="/ask">
              {t('Ask a question')}
            </Link>
          </div>
        </div>
      </section>

      {next && (
        <figure className="example in-row">
          <figcaption>{next.notice}</figcaption>
          <div>
            <span>{t('Before')}</span>
            {next.before ? <q>{next.before}</q> : t('It did not mention this.')}
          </div>
          <Icon name="arrow" />
          <div>
            <span>{t('Now')}</span>
            <q>{next.quote}</q>
          </div>
          <Icon name="arrow" />
          <div className="result">
            <span>{t('What you do')}</span>
            {next.due ? t('{task} by {date}', { task: next.title, date: showValue('deadline', next.due) }) : next.title}
          </div>
        </figure>
      )}

      {home.demo && (
        <p className="demo-date">
          <Icon name="calendar" />
          <span>
            <strong>{t('Demo date:')}</strong> {showValue('deadline', home.now)}. {t('This is not today’s real date.')}
          </span>
        </p>
      )}

      <div className="columns">
        <div>
          <h2>{t('What changed')}</h2>
          {notices.length === 0 ? (
            <section className="change">
              <p>
                {t('No revised notice has been approved yet. Do you have one that your office has not put here?')}{' '}
                <Link to="/my-notices">{t('Upload it yourself')}</Link>
              </p>
            </section>
          ) : (
            notices.map((notice) => <NoticeCard key={notice.id} notice={notice} />)
          )}
        </div>

        <div>
          <h2>{t('Your details')}</h2>
          <section className="change">
            <dl className="details">
              {details.map(({ name, icon, value }) => (
                <div key={name}>
                  <Icon name={icon} />
                  <dt>{name}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
            <p className="promise">{t('Fixed rules compare these details with each notice. We never send them to the AI.')}</p>
          </section>
        </div>
      </div>
    </div>
  )
}
