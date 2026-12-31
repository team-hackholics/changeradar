import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { finishTask, getStudents, getTasks, type Student, t, type Task } from '../api'
import { addToCalendar, hasDate } from '../calendar'
import { CardHead } from '../cards'
import { Icon, type IconName } from '../icons'
import { showValue } from '../show'
import { MyResults } from './Reports'
import './notices.css'
import './questions.css'

type CardProps = { task: Task; busy: boolean; error?: string; onDone?: () => void; onCalendar?: () => void }

function taskIcon(task: Task): IconName {
  if (task.status === 'done') return 'check'
  return task.kind === 'info' ? 'info' : 'tasks'
}

function TaskCard({ task, busy, error, onDone, onCalendar }: CardProps) {
  return (
    <section className="change">
      <CardHead icon={taskIcon(task)} title={task.title}>
        {task.status === 'done' && <span className="status approved">{t('Done')}</span>}
      </CardHead>
      {task.due && (
        <p className="now">
          {t('Due:')} <strong>{showValue('deadline', task.due)}</strong>
        </p>
      )}
      {task.reminded_at && task.status === 'todo' && (
        <p className="reminder">
          <strong>{t(task.reminded_by === 'agent' ? 'Automatic reminder:' : 'Reminder from the office:')}</strong>{' '}
          {t('you have not finished this yet.')}{' '}
          <small>{t('Sent {date}', { date: showValue('deadline', task.reminded_at) })}</small>
        </p>
      )}
      <p>{task.detail}</p>
      {task.quote && (
        <div className="side">
          <blockquote>
            {task.quote}
            {task.page !== null && <cite>{t('From the notice, page {page}', { page: task.page })}</cite>}
          </blockquote>
        </div>
      )}
      {task.confirmed_by === 'office' && task.status === 'todo' && (
        <p className="with-icon">
          <Icon name="info" />
          {t('The office confirms this after you have paid.')}
        </p>
      )}
      {(onDone || onCalendar) && (
        <div className="question">
          <div className="buttons">
            {onDone && (
              <button type="button" disabled={busy} onClick={onDone}>
                <Icon name="check" />
                {t('Mark as done')}<span className="hidden"> {task.title}</span>
              </button>
            )}
            {onCalendar && (
              <button type="button" className="second" onClick={onCalendar}>
                <Icon name="calendar" />
                {t('Add to calendar')}<span className="hidden"> {task.title}</span>
              </button>
            )}
          </div>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}

// The tasks of one student. It starts again from nothing for each student (see `key` below),
// so one student's tasks can never appear under another student's name.
// `isMe` is false for the office, which can look but not finish a task for someone.
function TaskList({ student, isMe, onFinished }: { student: Student; isMe: boolean; onFinished?: () => void }) {
  const [tasks, setTasks] = useState<Task[] | null>(null)
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState({ taskId: '', message: '' })

  useEffect(() => {
    getTasks(student.id)
      .then(setTasks)
      .catch((error: Error) => setLoadError(error.message))
  }, [student.id])

  async function markDone(task: Task) {
    setBusy(true)
    setProblem({ taskId: '', message: '' })
    try {
      const saved = await finishTask(task.id)
      // Swap the old task for the saved one, and keep the rest.
      setTasks((all) => all && all.map((item) => (item.id === saved.id ? saved : item)))
      onFinished?.()
    } catch (error) {
      setProblem({ taskId: task.id, message: (error as Error).message })
    }
    setBusy(false)
  }

  if (loadError) return <p role="alert">{loadError}</p>
  if (!tasks) return <p>{t('Loading…')}</p>

  const actions = tasks.filter((task) => task.kind === 'action')
  // Something to know has no button, because there is nothing to finish.
  const groups = [
    { name: t('To do'), list: actions.filter((task) => task.status === 'todo'), canFinish: isMe },
    { name: t('Good to know'), list: tasks.filter((task) => task.kind === 'info'), canFinish: false },
    { name: t('Done'), list: actions.filter((task) => task.status === 'done'), canFinish: false },
  ]

  return (
    <div className="tasks">
      <p aria-live="polite">
        <strong>{t('{count} to do', { count: groups[0].list.length })}</strong>,{' '}
        {t('{count} done', { count: groups[2].list.length })}.
      </p>
      {tasks.length === 0 && (
        <p>
          {t('Nothing for {name} right now. A task appears here after the office approves a change that affects them.', {
            name: student.name,
          })}
        </p>
      )}
      {groups
        .filter((group) => group.list.length > 0)
        .map((group) => (
          <div key={group.name}>
            <h2>{group.name}</h2>
            <div className="cards">
              {group.list.map((task) => (
                <TaskCard
                  key={task.id}
                  task={task}
                  busy={busy}
                  error={problem.taskId === task.id ? problem.message : undefined}
                  onDone={group.canFinish && !task.confirmed_by ? () => markDone(task) : undefined}
                  onCalendar={isMe && task.status === 'todo' && hasDate(task) ? () => addToCalendar(task) : undefined}
                />
              ))}
            </div>
          </div>
        ))}
    </div>
  )
}

// The office can look at every student's tasks, but only the student can finish them.
function ChooseStudent() {
  const [students, setStudents] = useState<Student[]>([])
  const [error, setError] = useState('')
  // The chosen student is kept in the address, like /student-tasks?student=asha,
  // so refreshing the page or sharing the link opens the same student.
  const [params, setParams] = useSearchParams()

  useEffect(() => {
    getStudents()
      .then(setStudents)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  const chosen = students.find((student) => student.id === params.get('student')) ?? students[0]

  if (error) return <p role="alert">{error}</p>
  if (!chosen) return <p>{t('Loading…')}</p>
  return (
    <>
      <div className="question choose">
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
      </div>
      <TaskList key={chosen.id} student={chosen} isMe={false} />
    </>
  )
}

// `me` is the student who is logged in. Without it, this is the office.
export default function StudentTasks({ me }: { me?: Student }) {
  const [finished, setFinished] = useState(0) // Counts up, so the results below load again.
  return me ? (
    <>
      <h1>{t('My tasks')}</h1>
      <TaskList key={me.id} student={me} isMe onFinished={() => setFinished(finished + 1)} />
      <MyResults student={me} finished={finished} />
    </>
  ) : (
    <>
      <h1>Student tasks</h1>
      <p>Choose a student to see what they see. Only the student can mark a task as done.</p>
      <ChooseStudent />
    </>
  )
}
