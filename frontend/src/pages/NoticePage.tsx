import { useState } from 'react'
import { checkNoticePage, noticePageLink, putOutRevisedNotice, type Watch } from '../api'
import { Icon, Tile } from '../icons'
import { showClock } from '../show'

// The notice page that the agent looks at by itself. The office can also ask it to look now.
export default function NoticePage({
  watch,
  onChange,
  onShow,
}: {
  watch: Watch
  onChange: () => Promise<void>
  onShow: (id: string) => void
}) {
  const [busy, setBusy] = useState<'check' | 'demo' | null>(null)
  // It goes away when the agent has found something newer than `after`.
  const [message, setMessage] = useState({ text: '', after: '' })
  const [error, setError] = useState('')

  async function run(what: 'check' | 'demo') {
    setBusy(what)
    setMessage({ text: '', after: '' })
    setError('')
    try {
      if (what === 'demo') {
        const now = await putOutRevisedNotice()
        setMessage({
          text: 'A revised exam notice is on the page now. Wait up to a minute, and the agent finds it by itself.',
          after: now.found[0]?.id ?? '',
        })
      } else {
        await checkNoticePage()
        setMessage({ text: 'Nothing new on the page.', after: watch.found[0]?.id ?? '' })
      }
      await onChange()
    } catch (problem) {
      setError((problem as Error).message)
    }
    setBusy(null)
  }

  const latest = watch.found[0]
  const often = watch.every_minutes === 1 ? 'every minute' : `every ${watch.every_minutes} minutes`

  return (
    <section className="change watch">
      <Tile name="robot" />
      <div>
        <h2>The agent watches a notice page</h2>
        <ul className="facts">
          <li>
            <Icon name="building" />
            <a href={noticePageLink(watch)} target="_blank" rel="noreferrer">
              {watch.name}
            </a>
          </li>
          <li>
            <Icon name="refresh" />
            Checks {often} while the app is awake
          </li>
          <li>
            <Icon name="clock" />
            {watch.checked_at
              ? `Last checked at ${showClock(watch.checked_at)}, ${watch.files} ${watch.files === 1 ? 'notice' : 'notices'}`
              : 'The first check starts in a moment'}
          </li>
        </ul>
      </div>
      <div className="actions">
        <button type="button" disabled={busy !== null} onClick={() => run('check')}>
          <Icon name="refresh" />
          {busy === 'check' ? 'Checking…' : 'Check now'}
        </button>
        {watch.demo && (
          <button type="button" className="refresh" disabled={busy !== null} onClick={() => run('demo')}>
            <Icon name="megaphone" />
            Demo: put out a revised notice
          </button>
        )}
      </div>
      <div className="watch-news" aria-live="polite">
        {latest && (
          <div className="found-it">
            <Icon name="sparkles" />
            <p>
              <strong>Found by itself at {showClock(latest.at)}:</strong> {latest.title} ({latest.file_name})
            </p>
            <button type="button" className="refresh" onClick={() => onShow(latest.id)}>
              Show it
              <Icon name="arrow" />
            </button>
          </div>
        )}
        {message.text && message.after === (latest?.id ?? '') && <p>{message.text}</p>}
        {watch.notes.map((note) => (
          <p key={note}>{note}</p>
        ))}
        {error && <p role="alert">{error}</p>}
      </div>
    </section>
  )
}
