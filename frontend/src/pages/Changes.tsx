import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { type Change, currentRevisionId, getRevision, type Revision, type Side } from '../api'
import DraftEffect from './DraftEffect'
import './notices.css'

const names: Record<string, string> = {
  deadline: 'Deadline',
  documents: 'Documents',
  branches: 'Branches',
  min_cgpa: 'Minimum CGPA',
  reporting_time: 'Reporting time',
  max_income: 'Family income limit',
  subject: 'Subject',
  exam_time: 'Exam time',
  hall: 'Hall',
}

const statuses: Record<Change['status'], string> = {
  clear: 'Ready to approve',
  needs_answer: 'Needs an answer',
  approved: 'Approved',
}

const india = { timeZone: 'Asia/Kolkata' } as const

function showDate(date: string) {
  return new Date(`${date}T00:00:00+05:30`).toLocaleDateString('en-IN', { ...india, dateStyle: 'long' })
}

function showValue(field: string, value: Side['value']) {
  if (value === null) return 'Not clear'
  if (Array.isArray(value)) return value.join(', ')
  if (field === 'deadline' || field === 'exam_time') {
    return new Date(value).toLocaleString('en-IN', { ...india, dateStyle: 'long', timeStyle: 'short' })
  }
  if (field === 'reporting_time') {
    return new Date(`2000-01-01T${value}:00+05:30`).toLocaleTimeString('en-IN', { ...india, timeStyle: 'short' })
  }
  if (field === 'max_income') return `₹${Number(value).toLocaleString('en-IN')} a year`
  if (field === 'min_cgpa') return Number(value).toFixed(1)
  return String(value)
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
    getRevision(currentRevisionId())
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
      {(revision.old_notice.scanned || revision.new_notice.scanned) && (
        <p className="scan-note">Read from a scan. Please check these lines against the PDF before you approve.</p>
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
          <header>
            <h3>{names[change.field] ?? change.field}</h3>
            <span className={`status ${change.status}`}>{statuses[change.status]}</span>
          </header>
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
