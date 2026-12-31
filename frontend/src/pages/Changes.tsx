import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { getRevision, type Revision, revisionToOpen, type Side } from '../api'
import { CardHead } from '../cards'
import { fieldIcon, showField, showValue, statusNames } from '../show'
import DraftEffect from './DraftEffect'
import './notices.css'

const india = { timeZone: 'Asia/Kolkata' } as const

function showDate(date: string) {
  return new Date(`${date}T00:00:00+05:30`).toLocaleDateString('en-IN', { ...india, dateStyle: 'long' })
}

function NoticeSide({ label, field, side }: { label: string; field: string; side: Side }) {
  return (
    <div className="side">
      <h3>{label}</h3>
      <p className="value">{showValue(field, side.value)}</p>
      {side.quote ? (
        <blockquote>
          {side.quote}
          {side.page !== null && <cite>Page {side.page}</cite>}
        </blockquote>
      ) : (
        <p>The notice does not mention this.</p>
      )}
    </div>
  )
}

export default function Changes() {
  const [revision, setRevision] = useState<Revision | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    revisionToOpen()
      .then(getRevision)
      .then(setRevision)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  if (error || !revision) {
    return (
      <>
        <h1>Changes</h1>
        {error ? <p role="alert">{error}</p> : <p>Loading…</p>}
      </>
    )
  }

  const waiting = revision.changes.filter((change) => change.status === 'needs_answer').length

  return (
    <>
      <h1>Changes</h1>
      <h2>{revision.title}</h2>
      <p>
        {revision.old_notice.file_name} ({showDate(revision.old_notice.notice_date)}) compared with{' '}
        {revision.new_notice.file_name} ({showDate(revision.new_notice.notice_date)})
      </p>
      {revision.new_notice.notice_date < revision.old_notice.notice_date && (
        <p className="scan-note" role="alert">
          The revised notice has an earlier date than the old one. Please check that you did not swap the two files.
        </p>
      )}
      {(revision.old_notice.saved_reading || revision.new_notice.saved_reading) && (
        <p className="scan-note">The AI was not available, so we used a saved reading of this sample notice.</p>
      )}
      {(revision.old_notice.scanned || revision.new_notice.scanned) && (
        <p className="scan-note">Read from a scan. Please check these lines against the PDF before you approve.</p>
      )}
      {revision.status === 'archived' && (
        <p className="scan-note">
          The sample was started again, so this is an old copy. <Link to="/upload">Go to Upload</Link>
        </p>
      )}
      {revision.status === 'draft' && <DraftEffect revision={revision} onPublished={setRevision} />}
      {revision.changes.length === 0 ? (
        <p>Nothing important changed between these two notices.</p>
      ) : (
        <p>
          <strong>
            {revision.changes.length} {revision.changes.length === 1 ? 'change' : 'changes'}
          </strong>
          , {waiting} {waiting === 1 ? 'needs' : 'need'} an answer. <Link to="/questions">Go to questions</Link>
        </p>
      )}
      {revision.changes.map((change) => (
        <section className="change" key={change.id}>
          <CardHead icon={fieldIcon(change.field)} title={showField(change.field, revision.notice_type)}>
            <span className={`status ${change.status}`}>{statusNames[change.status]}</span>
          </CardHead>
          <div className="sides">
            <NoticeSide label="Before" field={change.field} side={change.old} />
            <NoticeSide label="Now" field={change.field} side={change.new} />
          </div>
          {change.field === 'subject' && change.status === 'needs_answer' && (
            <p>The subjects are different. Please check that both notices are about the same exam.</p>
          )}
          {change.resolved_value !== null && (
            <p>
              <strong>The office confirmed: {showValue(change.field, change.resolved_value)}</strong>
            </p>
          )}
        </section>
      ))}
    </>
  )
}
