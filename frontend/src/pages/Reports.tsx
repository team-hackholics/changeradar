// "Report a mistake": the student's part (MyResults) and the office's part (WaitingReports).
import { type FormEvent, useEffect, useState } from 'react'
import {
  answerReport,
  getMyReports,
  getWaitingReports,
  type MyReports,
  type Report,
  type ReportKind,
  reportMistake,
  type Student,
  t,
} from '../api'
import type { Text } from '../languages'
import { CardHead, Note } from '../cards'
import { showField, showValue } from '../show'
import './notices.css'
import './questions.css'
import './reports.css'

const kindNames: Record<ReportKind, Text> = {
  details: 'My details are wrong',
  notice: 'The notice was read wrong',
  other: 'Something else',
}

// Each line of the notice next to the student's own details.
function Proof({ report, whose }: { report: Report; whose: string }) {
  return (
    <ul className="proof">
      {report.checks.map((check) => (
        <li key={check.field}>
          <header>
            <strong>{showField(check.field)}</strong>
            {check.fits !== null && (
              <span className={`status ${check.fits ? 'clear' : 'no_longer_eligible'}`}>
                {t(check.fits ? 'Fits' : 'Does not fit')}
              </span>
            )}
          </header>
          <p>
            {t('Notice:')} <strong>{showValue(check.field, check.value)}</strong>
            {check.confirmed && ` ${t('(confirmed by the office, because the line was unclear)')}`}
          </p>
          {check.yours !== null && (
            <p>
              {whose}: <strong>{check.yours}</strong>
            </p>
          )}
          {check.quote && (
            <div className="side">
              <blockquote>
                {check.quote}
                {check.page !== null && <cite>{t('From the notice, page {page}', { page: check.page })}</cite>}
              </blockquote>
            </div>
          )}
        </li>
      ))}
    </ul>
  )
}

function CheckedAgain({ report }: { report: Report }) {
  return (
    <p>
      <strong>{t(report.same ? 'Checked again: the result is the same.' : 'Checked again: the result is different now.')}</strong>{' '}
      {report.reason}
    </p>
  )
}

// The student

function MyReport({ report }: { report: Report }) {
  return (
    <section className="change">
      <CardHead icon="chat" title={report.notice}>
        <span className={`status ${report.decision ? 'approved' : 'needs_answer'}`}>
          {t(report.decision ? 'Answered' : 'Sent to the office')}
        </span>
      </CardHead>
      <p>
        {t('You reported:')} {t(kindNames[report.kind])}. “{report.text}”
      </p>
      <CheckedAgain report={report} />
      {report.decision && (
        <Note icon="chat">
          <p>
            <strong>
              {t(report.decision === 'right' ? 'The office says that the result is right.' : 'The office says that you are right.')}
            </strong>{' '}
            {report.reply}
          </p>
        </Note>
      )}
      <details>
        <summary>{t('See the proof')}</summary>
        <Proof report={report} whose={t('Your details')} />
      </details>
    </section>
  )
}

// `finished` changes when the student finishes a task, because that changes the text of a result.
export function MyResults({ student, finished }: { student: Student; finished: number }) {
  const [mine, setMine] = useState<MyReports | null>(null)
  const [writing, setWriting] = useState('') // The notice the student is writing about.
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getMyReports(student.id)
      .then(setMine)
      .catch((problem: Error) => setError(problem.message))
  }, [student.id, finished])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const saved = await reportMistake(student.id, writing, form.get('kind') as ReportKind, String(form.get('text')))
      setMine((all) => all && { ...all, reports: [saved, ...all.reports] })
      setWriting('')
    } catch (problem) {
      setError((problem as Error).message)
    }
    setBusy(false)
  }

  if (!mine) return error ? <p role="alert">{error}</p> : null
  if (mine.results.length === 0 && mine.reports.length === 0) return null

  const waits = (id: string) => mine.reports.some((report) => report.revision_id === id && report.decision === null)

  return (
    <div className="tasks">
      <h2>{t('Your results')}</h2>
      <p>{t('Does something look wrong? Tell the office. We first work out your result again, and send it with the proof.')}</p>
      <div aria-live="polite">
        {mine.reports.map((report) => (
          <MyReport key={report.at + report.revision_id} report={report} />
        ))}
      </div>
      <div className="cards">
        {mine.results
          .filter((result) => !waits(result.id))
          .map((result) => (
            <section className="change" key={result.id}>
              <CardHead icon="file" title={result.title} />
              <p>{result.reason}</p>
              {writing === result.id ? (
                <form className="question" onSubmit={submit}>
                  <label>
                    <span className="ask">{t('What is wrong?')}</span>
                    <select name="kind" disabled={busy}>
                      {Object.entries(kindNames).map(([kind, name]) => (
                        <option key={kind} value={kind}>
                          {t(name)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span className="ask">{t('Tell the office more')}</span>
                    <textarea
                      name="text"
                      required
                      maxLength={300}
                      rows={3}
                      disabled={busy}
                      placeholder={t('For example: my CGPA is 7.6 since the last result')}
                    />
                  </label>
                  {error && <p role="alert">{error}</p>}
                  <div className="buttons">
                    <button type="submit" disabled={busy}>
                      {t(busy ? 'Checking…' : 'Check again and send')}
                    </button>
                    <button type="button" className="second" disabled={busy} onClick={() => setWriting('')}>
                      {t('Cancel')}
                    </button>
                  </div>
                </form>
              ) : (
                <div className="question">
                  <button
                    type="button"
                    className="second"
                    disabled={busy}
                    onClick={() => {
                      setError('')
                      setWriting(result.id)
                    }}
                  >
                    {t('Report a mistake')}<span className="hidden">: {result.title}</span>
                  </button>
                </div>
              )}
            </section>
          ))}
      </div>
    </div>
  )
}

// The office

function WaitingReport({ report }: { report: Report }) {
  const [reply, setReply] = useState('')
  const [answered, setAnswered] = useState<Report['decision']>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function answer(decision: 'right' | 'wrong') {
    setBusy(true)
    setError('')
    try {
      await answerReport(report, decision, reply)
      setAnswered(decision)
    } catch (problem) {
      setError((problem as Error).message)
    }
    setBusy(false)
  }

  return (
    <section className="change">
      <CardHead icon="chat" title={`${report.student}: ${report.notice}`}>
        <span className={`status ${answered ? 'approved' : 'needs_answer'}`}>{answered ? 'Answered' : 'Needs an answer'}</span>
      </CardHead>
      <p>
        {kindNames[report.kind]}. “{report.text}”
      </p>
      <CheckedAgain report={report} />
      {answered ? (
        <p role="status">{report.student} can see your answer now.</p>
      ) : (
        <>
          <details>
            <summary>See the proof</summary>
            <Proof report={report} whose={report.student} />
          </details>
          <div className="question">
            <label>
              <span className="ask">Your reply to {report.student}</span>
              <textarea
                value={reply}
                maxLength={300}
                rows={2}
                disabled={busy}
                onChange={(event) => setReply(event.target.value)}
              />
            </label>
            <div className="buttons">
              <button type="button" disabled={busy} onClick={() => answer('right')}>
                The result is right
              </button>
              <button type="button" className="second" disabled={busy} onClick={() => answer('wrong')}>
                Something is wrong
              </button>
            </div>
            <p>Your answer does not change the result. If something is wrong, correct it and tell {report.student} what happens next.</p>
            {error && <p role="alert">{error}</p>}
          </div>
        </>
      )}
    </section>
  )
}

// On the Questions page, because a report is one more thing that only the office can decide.
export function WaitingReports() {
  const [reports, setReports] = useState<Report[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    getWaitingReports()
      .then(setReports)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  if (error) return <p role="alert">{error}</p>
  if (reports.length === 0) return null
  return (
    <div className="reports">
      <h2>Reports from students</h2>
      {reports.map((report) => (
        <WaitingReport key={report.at + report.revision_id + report.student_id} report={report} />
      ))}
    </div>
  )
}
