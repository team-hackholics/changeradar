import { useEffect, useState } from 'react'
import { currentRevisionId, getRevision, type Revision } from '../api'

export default function Questions() {
  // What the page remembers. Changing one of these makes React draw the page again.
  const [revision, setRevision] = useState<Revision | null>(null)
  const [error, setError] = useState('')

  // Runs once, when the page opens. It asks for the notice that was uploaded last.
  useEffect(() => {
    getRevision(currentRevisionId())
      .then(setRevision)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  return (
    <>
      <h1>Questions</h1>
      {error ? (
        <p role="alert">{error}</p>
      ) : revision ? (
        <h2>{revision.title}</h2>
      ) : (
        <p>Loading…</p>
      )}
      <p>Answer the open questions and approve changes.</p>
    </>
  )
}
