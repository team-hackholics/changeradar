import { type FormEvent, useEffect, useState } from 'react'
import {
  getStudentList,
  type ListedStudent,
  newStudentPassword,
  removeStudentList,
  type StudentLogin,
  uploadStudentList,
} from '../api'
import { Note } from '../cards'
import { Avatar, Icon, Tile } from '../icons'
import './notices.css'
import './questions.css'
import './students.css'

// A file to hand out. A name that starts like a formula gets a ' in front, so a spreadsheet does not run it.
function download(logins: StudentLogin[]) {
  const cell = (text: string) => `"${text.replace(/^[=+\-@]/, "'$&").replaceAll('"', '""')}"`
  const rows = [['id', 'name', 'password'], ...logins.map((login) => [login.id, login.name, login.password])]
  const file = new Blob([rows.map((row) => row.map(cell).join(',')).join('\r\n')], { type: 'text/csv' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(file)
  link.download = 'student-logins.csv'
  link.click()
  URL.revokeObjectURL(link.href)
}

export default function Students() {
  const [list, setList] = useState<{ demo: number; students: ListedStudent[] } | null>(null)
  const [busy, setBusy] = useState(false)
  const [asking, setAsking] = useState(false) // "Remove" was clicked once.
  const [message, setMessage] = useState({ text: '', failed: false })
  const [logins, setLogins] = useState<StudentLogin[]>([]) // New passwords. They cannot be shown a second time.

  useEffect(() => {
    getStudentList()
      .then(setList)
      .catch((error: Error) => setMessage({ text: error.message, failed: true }))
  }, [])

  // Every button uses this: change the list, say what happened, then read the list again.
  async function change(work: () => Promise<string>) {
    setBusy(true)
    setMessage({ text: '', failed: false })
    try {
      setMessage({ text: await work(), failed: false })
      setList(await getStudentList())
    } catch (error) {
      setMessage({ text: (error as Error).message, failed: true })
    }
    setAsking(false)
    setBusy(false)
  }

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const file = new FormData(form).get('file') as File
    change(async () => {
      const { added, updated, logins: made } = await uploadStudentList(file)
      form.reset()
      if (made.length > 0) setLogins(made)
      return `Added ${added} and updated ${updated}.`
    })
  }

  const count = list?.students.length ?? 0

  return (
    <>
      <h1>Students</h1>
      <p>Add students from a CSV file.</p>
      <p className="demo-date">
        <Icon name="alert" />
        <span>
          <strong>Use made-up students only:</strong> anyone can open this demo as the office.
        </span>
      </p>

      <form className="change student-list" onSubmit={upload}>
        <label htmlFor="list">Student list (CSV)</label>
        <div>
          <span className="file-box">
            <Tile name="people" />
            <input id="list" type="file" name="file" accept=".csv,text/csv" required disabled={busy} />
          </span>
          <button type="submit" disabled={busy}>
            <Icon name="upload" />
            {busy ? 'Working…' : 'Upload list'}
          </button>
        </div>
        <a className="with-icon" href="/students-example.csv" download>
          <Icon name="download" />
          Download an example file
        </a>
        <p>
          Columns: id, name, branch, cgpa, applied, family_income, and if you have them submitted, subjects,
          scholarship_applied, scholarship_submitted, email and phone. Use a semicolon between two items in one cell.
        </p>
      </form>

      {message.text && <p role={message.failed ? 'alert' : 'status'}>{message.text}</p>}

      {logins.length > 0 && (
        <Note icon="key">
          <h3>New passwords</h3>
          <p>Give each student theirs now. They are not shown again after you leave this page.</p>
          <div className="students-table">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Password</th>
                </tr>
              </thead>
              <tbody>
                {logins.map((login) => (
                  <tr key={login.id}>
                    <td>{login.id}</td>
                    <td>{login.name}</td>
                    <td>
                      <code>{login.password}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button type="button" className="second" onClick={() => download(logins)}>
            <Icon name="download" />
            Download these logins
          </button>
        </Note>
      )}

      {list && (
        <>
          <h2>Uploaded students</h2>
          <p>
            {count} uploaded, next to the {list.demo} demo students. New students are included in the notices you
            upload from now on.
          </p>
        </>
      )}

      {list && count > 0 && (
        <>
          <div className="students-table">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Branch</th>
                  <th>Email</th>
                  <th>Phone</th>
                  <th>Login</th>
                </tr>
              </thead>
              <tbody>
                {list.students.map((student) => (
                  <tr key={student.id}>
                    <td>{student.id}</td>
                    <td>
                      <span className="with-icon">
                        <Avatar name={student.name} />
                        {student.name}
                      </span>
                    </td>
                    <td>{student.branch}</td>
                    <td>{student.email || '–'}</td>
                    <td>{student.phone || '–'}</td>
                    <td>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          change(async () => {
                            const made = await newStudentPassword(student.id)
                            // The others stay, because nobody can look them up again.
                            setLogins((all) => [...all.filter((login) => login.id !== made.id), made])
                            return `Made a new password for ${student.name}. The old one no longer works.`
                          })
                        }
                      >
                        <Icon name="key" />
                        New password<span className="hidden"> for {student.name}</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="question">
            {asking ? (
              <>
                <p>This also removes their results, tasks and reports. You cannot undo it.</p>
                <div className="buttons">
                  <button
                    type="button"
                    className="danger"
                    disabled={busy}
                    onClick={() =>
                      change(async () => {
                        const { removed } = await removeStudentList()
                        setLogins([])
                        return `Removed ${removed} students.`
                      })
                    }
                  >
                    Yes, remove {count}
                  </button>
                  <button type="button" className="second" disabled={busy} onClick={() => setAsking(false)}>
                    Keep them
                  </button>
                </div>
              </>
            ) : (
              <button type="button" className="danger" disabled={busy} onClick={() => setAsking(true)}>
                <Icon name="trash" />
                Remove uploaded students
              </button>
            )}
          </div>
        </>
      )}
    </>
  )
}
