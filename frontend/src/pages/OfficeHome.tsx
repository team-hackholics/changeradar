import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import {
  currentRevisionId,
  getOfficeHome,
  lastNews,
  type OfficeHome as Home,
  type OfficeNotice,
  openRevision,
  rememberNews,
  startSample,
  type Step,
} from '../api'
import { CardHead } from '../cards'
import { Icon, type IconName, Tile } from '../icons'
import { showValue } from '../show'
import News from './News'
import NoticePage from './NoticePage'
import './notices.css'
import './progress.css'
import './home.css'

const stateNames: Record<Step['state'], string> = { done: 'Done', now: 'Working', you: 'Needs you', later: 'Later' }
const typeNames: Record<OfficeNotice['notice_type'], string> = {
  placement: 'Placement',
  scholarship: 'Scholarship',
  exam: 'Exam',
}

const LOOK_AGAIN = 10_000 // The agent can find something while this page is open.

const many = (number: number, name: string) => `${number} ${name}${number === 1 ? '' : 's'}`

// What the office should do next, and the page where they can do it.
function nextStep(notice: OfficeNotice) {
  switch (notice.needs) {
    case 'publish':
      return { title: 'Check who this affects, then publish', to: '/changes', button: 'Check the changes' }
    case 'answer':
      return {
        title: `The agent has ${many(notice.questions, 'question')} for you`,
        to: '/questions',
        button: notice.questions === 1 ? 'Answer it' : 'Answer them',
      }
    case 'approve':
      return { title: 'The changes are ready for your approval', to: '/questions', button: 'Approve them' }
    case 'report':
      return {
        title: `${many(notice.reports, 'student')} reported a mistake`,
        to: '/questions',
        button: notice.reports === 1 ? 'Answer the report' : 'Answer the reports',
      }
    case 'remind':
      return { title: `${many(notice.stuck, 'student')} may miss the deadline`, to: '/progress', button: 'Send a reminder' }
    default:
      return { title: 'Nothing needs you right now', to: '/progress', button: 'See the progress' }
  }
}

// The page opens on the notice from the other pages, so the menu always opens what Home shows.
// Without one, it opens on something that needs the office.
function firstToShow(notices: OfficeNotice[]): string | null {
  const last = notices.find((item) => item.id === currentRevisionId() && !item.replaced)
  return (last ?? notices.find((item) => item.needs) ?? notices[0])?.id ?? null
}

export default function OfficeHome() {
  const [home, setHome] = useState<Home | null>(null)
  const [picked, setPicked] = useState<string | null>(null) // Stays the same until a click or a new find.
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const [since] = useState(lastNews) // Stays the same during this visit.
  const found = useRef<string | undefined>(undefined)

  function show(id: string) {
    setPicked(id)
    openRevision(id)
  }

  const take = useCallback((now: Home) => {
    const latest = now.watch.found[0]?.id ?? ''
    // Something new since the last look, so show it at once.
    if (found.current !== undefined && latest && latest !== found.current) show(latest)
    found.current = latest
    const first = firstToShow(now.notices)
    // On a new device, or when the sample was started again, the other pages would open an old copy.
    if (first) openRevision(first)
    setPicked((before) => before ?? first)
    rememberNews(now.news)
    setHome(now)
  }, [])

  useEffect(() => {
    let left = false // A late answer must not change the open notice after the office went to another page.
    const look = () => getOfficeHome().then((now) => left || take(now))
    look().catch((problem: Error) => setError(problem.message))
    const timer = setInterval(() => {
      if (document.hidden) return
      look().catch(() => {}) // The next look tries again.
    }, LOOK_AGAIN)
    return () => {
      left = true
      clearInterval(timer)
    }
  }, [take])

  const load = () => getOfficeHome().then(take)

  function showChanges(id: string) {
    openRevision(id)
    navigate('/changes')
  }

  async function trySample() {
    setBusy(true)
    setError('')
    try {
      await startSample()
      navigate('/changes')
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  if (!home) {
    return (
      <>
        <h1>Home</h1>
        {error ? <p role="alert">{error}</p> : <p>Loading… This can take a minute if the server was asleep.</p>}
      </>
    )
  }

  const { notices } = home
  if (notices.length === 0) {
    return (
      <div className="home">
        <section className="hero">
          <div>
            <p className="pill">Welcome</p>
            <h1>Upload a revised notice, and the agent does the rest with you</h1>
            <p>It finds what changed, asks you about anything unclear, and prepares a task for each affected student.</p>
            <div className="actions">
              <button type="button" disabled={busy} onClick={trySample}>
                {busy ? 'Reading…' : 'Try our sample'}
              </button>
              <Link className="button" to="/upload">
                Upload your own
              </Link>
            </div>
            {error && <p role="alert">{error}</p>}
          </div>
        </section>
        <NoticePage watch={home.watch} onChange={load} onShow={showChanges} />
      </div>
    )
  }

  const notice = notices.find((item) => item.id === picked) ?? notices[0]
  const next = nextStep(notice)
  const current = notices.filter((item) => !item.replaced)
  const total = (key: 'changes' | 'questions' | 'stuck') => current.reduce((sum, item) => sum + item[key], 0)
  const stuck = total('stuck')
  const counts: { name: string; icon: IconName; value: number; stuck?: boolean }[] = [
    { name: current.length === 1 ? 'Notice' : 'Notices', icon: 'file', value: current.length },
    { name: 'Changes found', icon: 'swap', value: total('changes') },
    { name: 'Questions for you', icon: 'question', value: total('questions') },
    { name: 'Students stuck', icon: 'people', value: stuck, stuck: stuck > 0 },
  ]
  const open = () => openRevision(notice.id) // So the next page shows this notice.

  return (
    <div className="home">
      <section className="hero">
        <div>
          <p className="pill">{notice.title}</p>
          <h1>{next.title}</h1>
          <Link className="button" to={next.to} onClick={open}>
            {next.button}
            <Icon name="arrow" />
          </Link>
        </div>
        <dl className="counts">
          {counts.map(({ name, icon, value, stuck }) => (
            <div key={name} className={stuck ? 'stuck' : undefined}>
              <dt>{name}</dt>
              <dd>
                <Icon name={icon} />
                {value}
              </dd>
            </div>
          ))}
        </dl>
      </section>

      {home.demo && (
        <p className="demo-date">
          <Icon name="calendar" />
          <span>
            <strong>Demo date:</strong> {showValue('deadline', home.now)}. This is not today’s real date.
          </span>
        </p>
      )}

      <NoticePage watch={home.watch} onChange={load} onShow={showChanges} />

      <div className="columns">
        <section className="change" aria-live="polite">
          <CardHead icon="steps" title="What the agent is doing">
            <span className="pill">{notice.title}</span>
          </CardHead>
          <ol className="steps">
            {notice.steps.map((step) => (
              <li key={step.name} className={step.state}>
                <header>
                  <h3>{step.name}</h3>
                  <span className="status">{stateNames[step.state]}</span>
                </header>
                <p>{step.text}</p>
              </li>
            ))}
          </ol>
          <p className="promise">The AI only reads the notices. Fixed rules decide who is affected, and you approve every change.</p>
        </section>

        <div className="stack">
          <section className="change">
            <CardHead icon="news" title="Your notices" />
            <p>Choose one to see its steps.</p>
            <ul className="picks">
              {notices.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    aria-pressed={item.id === notice.id}
                    onClick={() => show(item.id)}
                  >
                    <Tile name="file" />
                    <span>
                      <strong>{item.title}</strong>
                      <small>
                        {typeNames[item.notice_type]}, {item.file_name},{' '}
                        {item.needs ? 'needs you' : item.replaced ? 'replaced by a newer version' : 'up to date'}
                      </small>
                    </span>
                    <Icon name="chevron" />
                  </button>
                </li>
              ))}
            </ul>
            <Link className="with-icon" to="/upload">
              <Icon name="upload" />
              Upload another notice
            </Link>
          </section>
          <News news={home.news} since={since} onShow={show} />
        </div>
      </div>
    </div>
  )
}
