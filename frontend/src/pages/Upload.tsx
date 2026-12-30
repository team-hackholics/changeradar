import { type FormEvent, useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { currentRevisionId, getRevision, type Revision, uploadNotices } from '../api'
import './notices.css'

export default function Upload() {
  const [oldFile, setOldFile] = useState<File | null>(null)
  const [newFile, setNewFile] = useState<File | null>(null)
  const [earlier, setEarlier] = useState<Revision | null>(null)
  const [useEarlier, setUseEarlier] = useState(false)
  const [draft, setDraft] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  // A newer version can only follow a published notice that was uploaded here.
  useEffect(() => {
    getRevision(currentRevisionId())
      .then((revision) => {
        if (revision.status === 'published' && revision.fields) setEarlier(revision)
      })
      .catch(() => {}) // Uploading two notices still works without it.
  }, [])

  const old = useEarlier && earlier ? earlier.id : oldFile

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!old || !newFile) return
    setBusy(true)
    setError('')
    try {
      await uploadNotices(old, newFile, draft)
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
        {earlier && (
          <label className="check">
            <input
              type="checkbox"
              checked={useEarlier}
              disabled={busy}
              onChange={(event) => setUseEarlier(event.target.checked)}
            />
            <span>
              This is a newer version of {earlier.title} ({earlier.new_notice.file_name})
            </span>
          </label>
        )}
        {!(useEarlier && earlier) && (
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
        )}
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
        <label className="check">
          <input
            type="checkbox"
            checked={draft}
            disabled={busy}
            onChange={(event) => setDraft(event.target.checked)}
          />
          <span>Check who it affects first. Nothing is published yet.</span>
        </label>
        <button type="submit" disabled={busy || !old || !newFile}>
          {busy ? 'Reading…' : 'Find the changes'}
        </button>
      </form>
      <div aria-live="polite">
        {busy && <p>Reading the notices. This can take a minute if the server was asleep. A scan takes about a minute for each page.</p>}
      </div>
      {error && <p role="alert">{error}</p>}
    </>
  )
}
