import { type FormEvent, useEffect, useState } from 'react'
import { type Account, getAccounts, logIn } from '../api'
import { Avatar, Icon, Tile } from '../icons'
import './home.css'
import './login.css'

export default function Login({ onLogin }: { onLogin: (account: Account) => void }) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [tries, setTries] = useState(1) // "Try again" adds one, and that loads the accounts again.

  useEffect(() => {
    getAccounts()
      .then(setAccounts)
      .catch((problem: Error) => setError(problem.message))
  }, [tries])

  function tryAgain() {
    setError('')
    setTries(tries + 1)
  }

  async function enter(id: string, password?: string) {
    setBusy(true)
    setError('')
    try {
      onLogin(await logIn(id, password)) // This page is gone after this.
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  // For a student the office uploaded.
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    enter(String(form.get('id')).trim().toLowerCase(), String(form.get('password')))
  }

  const groups = [
    { name: 'Office', help: 'Upload notices, answer questions and approve changes.', role: 'office' },
    { name: 'Students', help: 'See your own tasks, or upload a notice yourself.', role: 'student' },
  ]

  return (
    <div className="welcome">
      <header className="pitch">
        <p className="brand">
          <img src="/favicon.svg" alt="" />
          ChangeRadar
        </p>
        <h1>
          When a notice changes, every affected student knows <strong>what to do next.</strong>
        </h1>
        <figure className="example">
          <figcaption>For example, from our sample notices:</figcaption>
          <div>
            <span>First notice</span>
            <q>Applicants must submit a resume by 14 January, 5:00&nbsp;PM.</q>
          </div>
          <Icon name="arrow" />
          <div>
            <span>Revised notice</span>
            <q>
              Applicants must submit a resume and <mark>semester 5 marksheet</mark> by <mark>10 January</mark>, 5:00&nbsp;PM.
            </q>
          </div>
          <Icon name="arrow" />
          <div className="result">
            <span>What Asha sees</span>
            Upload your semester 5 marksheet by 10 January
          </div>
        </figure>
      </header>

      <main>
        <h1>Try the demo</h1>
        <p>The demo accounts are made up and need no password. Start with the office, then see what a student gets.</p>
        {error && <p role="alert">{error}</p>}
        {error && accounts.length === 0 && (
          <button type="button" onClick={tryAgain}>
            <Icon name="refresh" />
            Try again
          </button>
        )}
        {!error && accounts.length === 0 && <p>Loading… This can take a minute if the server was asleep.</p>}
        {accounts.length > 0 &&
          groups.map((group) => (
            <section className="accounts" key={group.role}>
              <h2>{group.name}</h2>
              <p>{group.help}</p>
              <div className={group.role}>
                {accounts
                  .filter((account) => account.role === group.role)
                  .map((account) => (
                    <button type="button" key={account.id} disabled={busy} onClick={() => enter(account.id)}>
                      {group.role === 'office' ? <Tile name="bank" /> : <Avatar name={account.name} />}
                      <span>
                        <span className="hidden">Log in as </span>
                        {account.name}
                      </span>
                      <Icon name="chevron" />
                    </button>
                  ))}
              </div>
            </section>
          ))}
        {accounts.length > 0 && (
          <form className="own-login" onSubmit={submit}>
            <h2>Your own account</h2>
            <p>For students that the office added from a list.</p>
            <div>
              <label>
                Student ID
                <input name="id" placeholder="Enter student ID" required autoComplete="username" autoCapitalize="none" disabled={busy} />
              </label>
              <label>
                Password
                <input
                  name="password"
                  type="password"
                  placeholder="Enter password"
                  required
                  autoComplete="current-password"
                  disabled={busy}
                />
              </label>
              <button type="submit" disabled={busy}>
                Log in
              </button>
            </div>
          </form>
        )}
      </main>
    </div>
  )
}
