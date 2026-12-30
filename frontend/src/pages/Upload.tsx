import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router'
import { uploadNotices } from '../api'
import './notices.css'

export default function Upload() {
  const [oldFile, setOldFile] = useState<File | null>(null)
  const [newFile, setNewFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!oldFile || !newFile) return
    setBusy(true)
    setError('')
    try {
      await uploadNotices(oldFile, newFile)
      navigate('/changes')
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  return (
    <>
      <h1>Upload</h1>
      <p>Choose the notice students already have, and the revised one.</p>
      <form className="upload" onSubmit={submit}>
        <label>
          Old notice (PDF)
          <input
            type="file"
            accept="application/pdf,.pdf"
            required
            disabled={busy}
            onChange={(event) => setOldFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <label>
          Revised notice (PDF)
          <input
            type="file"
            accept="application/pdf,.pdf"
            required
            disabled={busy}
            onChange={(event) => setNewFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <button type="submit" disabled={busy || !oldFile || !newFile}>
          {busy ? 'Reading…' : 'Find the changes'}
        </button>
      </form>
      <div aria-live="polite">
        {busy && <p>Reading both notices. If the server was asleep, this can take about a minute.</p>}
      </div>
      {error && <p role="alert">{error}</p>}
    </>
  )
}
