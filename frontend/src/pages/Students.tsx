import { type FormEvent, useEffect, useState } from 'react'
import { getStudentList, type ListedStudent, removeStudentList, uploadStudentList } from '../api'
import './notices.css'
import './questions.css'
import './students.css'

export default function Students() {
  const [list, setList] = useState<{ demo: number; students: ListedStudent[] } | null>(null)
  const [busy, setBusy] = useState(false)
  const [asking, setAsking] = useState(false) // "Remove" was clicked once.
  const [message, setMessage] = useState({ text: '', failed: false })

  useEffect(() => {
    getStudentList()
      .then(setList)
      .catch((error: Error) => setMessage({ text: error.message, failed: true }))
  }, [])

  // Both buttons use this: change the list, say what happened, then read the list again.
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
      const { added, updated } = await uploadStudentList(file)
      form.reset()
      return `Added ${added} and updated ${updated}.`
    })
  }

  const count = list?.students.length ?? 0

  return (
    <>
      <h1>Students</h1>
      <p>
        Add students from a CSV file. <strong>Use made-up students only:</strong> anyone can open this demo as the
        office.
      </p>

      <form className="question" onSubmit={upload}>
        <label>
          <span className="ask">Student list (CSV)</span>
          <input type="file" name="file" accept=".csv,text/csv" required disabled={busy} />
        </label>
        <div className="buttons">
          <button type="submit" disabled={busy}>
            {busy ? 'Working…' : 'Upload list'}
          </button>
        </div>
        <p>
          <a href="/students-example.csv" download>
            Download an example file
          </a>
          . Columns: id, name, branch, cgpa, applied, family_income, and if you have them submitted, subjects,
          scholarship_applied, scholarship_submitted, email and phone. Use a semicolon between two items in one cell.
        </p>
      </form>

      {message.text && <p role={message.failed ? 'alert' : 'status'}>{message.text}</p>}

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
                </tr>
              </thead>
              <tbody>
                {list.students.map((student) => (
                  <tr key={student.id}>
                    <td>{student.id}</td>
                    <td>{student.name}</td>
                    <td>{student.branch}</td>
                    <td>{student.email || '–'}</td>
                    <td>{student.phone || '–'}</td>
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
                    disabled={busy}
                    onClick={() => change(async () => `Removed ${(await removeStudentList()).removed} students.`)}
                  >
                    Yes, remove {count}
                  </button>
                  <button type="button" className="second" disabled={busy} onClick={() => setAsking(false)}>
                    Keep them
                  </button>
                </div>
              </>
            ) : (
              <button type="button" className="second" disabled={busy} onClick={() => setAsking(true)}>
                Remove uploaded students
              </button>
            )}
          </div>
        </>
      )}
    </>
  )
}
