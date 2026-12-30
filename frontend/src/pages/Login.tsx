import { useEffect, useState } from 'react'
import { type Account, getAccounts, logIn } from '../api'
import './login.css'

export default function Login({ onLogin }: { onLogin: (account: Account) => void }) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getAccounts()
      .then(setAccounts)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  async function choose(account: Account) {
    setBusy(true)
    setError('')
    try {
      onLogin(await logIn(account.id)) // This page is gone after this.
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  const groups = [
    { name: 'Office', help: 'Upload notices, answer questions and approve changes.', role: 'office' },
    { name: 'Students', help: 'See your own tasks, or upload a notice yourself.', role: 'student' },
  ]

  return (
    <>
      <h1>Log in</h1>
      <p>These are made-up accounts for the demo, so there is no password. Start with the office, then see what a student gets.</p>
      {error && <p role="alert">{error}</p>}
      {!error && accounts.length === 0 && <p>Loading… This can take a minute if the server was asleep.</p>}
      {accounts.length > 0 &&
        groups.map((group) => (
          <section className="accounts" key={group.role}>
            <h2>{group.name}</h2>
            <p>{group.help}</p>
            <div>
              {accounts
                .filter((account) => account.role === group.role)
                .map((account) => (
                  <button type="button" key={account.id} disabled={busy} onClick={() => choose(account)}>
                    <span className="hidden">Log in as </span>
                    {account.name}
                  </button>
                ))}
            </div>
          </section>
        ))}
    </>
  )
}
