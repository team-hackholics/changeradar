// Every call to the backend goes in this file, so the pages never need to know its address.
import { type Language, type Text, translate } from './languages'

// On Vercel, VITE_API_URL is the Render link. On your own PC it is not set, so we use port 8000.
const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

// Only the parts we show so far. The full list is in DATA_FORMAT.md.
// A rule that is not one of our fields, for example "No active backlogs".
export type ExtraRule = { text: string }

export type Side = {
  value: string | number | string[] | ExtraRule | null
  page: number | null
  quote: string
}

export type Change = {
  id: string
  field: string
  vague: boolean
  resolved_value: Side['value']
  status: 'clear' | 'needs_answer' | 'approved'
  old: Side
  new: Side
}

export type Question = {
  id: string
  change_id: string
  answer_type: 'yes_no' | 'time' | 'datetime' | 'number' | 'text'
  answer: string | number | null
  text: string
  fixed_text?: string // The question as the rules wrote it. `text` differs when the AI reworded it.
  earlier?: { answer: string | number; from: string } // What the office answered for the same line before.
}

export type Outcome = {
  student_id: string
  outcome: 'new_task' | 'newly_eligible' | 'no_longer_eligible' | 'not_affected' | 'office_must_decide'
  reason: string
}

// What a student sees. The backend only sends tasks that this student may see.
export type Task = {
  id: string
  reminded_by?: 'office' | 'agent' // Who sent the last reminder. Missing in older ones, which came from the office.
  kind: 'action' | 'info' // Something to do, or something to know.
  status: 'todo' | 'done'
  title: string
  detail: string
  due: string | null
  page: number | null
  quote: string
  reminded_at?: string // When the office last sent a reminder.
  event?: { name: string; starts: string } // Only for an exam time, to put it in a calendar.
  confirmed_by?: 'office' // Only for the exam fee. The student cannot mark it as done.
}

export type Student = { id: string; name: string }

export type Account = Student & { role: 'office' | 'student' }

type Notice = { file_name: string; notice_date: string; scanned?: boolean; saved_reading?: boolean }

export type Revision = {
  id: string
  status: 'draft' | 'published' | 'archived' // Archived: an old copy of the sample.
  notice_type?: 'placement' | 'scholarship' | 'exam' // Missing means placement.
  title: string
  old_notice: Notice
  new_notice: Notice
  changes: Change[]
  questions: Question[]
  outcomes: Outcome[]
  log?: { at: string; who: string; what: string }[] // Who did what, oldest first. Missing in the sample.
  replaced?: boolean // A student's own notice, when the office's result counts instead.
  fields?: object // Missing in the sample, which cannot get a newer version.
}

export type StudentProgress = Student & {
  state: 'stuck' | 'todo' | 'waiting' | 'finished' | 'nothing'
  open_question: boolean // The office must still answer something about this student.
  tasks: {
    id: string
    title: string
    status: 'waiting_approval' | 'todo' | 'done'
    due: string | null
    stuck: boolean
    time_left: string | null
    reminded_at: string | null
    reminded_by: 'office' | 'agent' | null
    confirmed_by: 'office' | null // Only for the exam fee.
  }[]
}

type Clock = { now: string; demo: boolean }

// One of the agent's five steps. `you` means that it waits for the office.
export type Step = { name: string; state: 'done' | 'now' | 'you' | 'later'; text: string }

export type OfficeNotice = {
  id: string
  title: string
  notice_type: 'placement' | 'scholarship' | 'exam'
  file_name: string
  status: 'draft' | 'published'
  replaced: boolean // A newer version counts now.
  changes: number
  questions: number
  stuck: number
  reports: number // Mistakes that students reported, without an answer yet.
  needs: 'publish' | 'answer' | 'approve' | 'remind' | 'report' | null
  steps: Step[]
}

// The notice page that the agent looks at by itself.
export type Watch = {
  name: string
  url: string
  demo: boolean // Our made-up page, where the office can put out a revised notice.
  every_minutes: number
  checked_at: string | null
  files: number
  notes: string[] // What the agent could not do by itself.
  found: { id: string; title: string; file_name: string; at: string }[]
}

// A line of the activity log that the office did not write itself.
export type NewsItem = { id: string; title: string; at: string; who: string; what: string }

export type OfficeHome = Clock & { notices: OfficeNotice[]; news: NewsItem[]; watch: Watch }

export type StudentHome = Clock & {
  student: {
    name: string
    branch: string
    cgpa: number
    applied: boolean
    submitted: string[]
    subjects: string[]
    scholarship: { applied: boolean; submitted: string[] }
  }
  tasks: {
    id: string
    title: string
    kind: Task['kind']
    status: Task['status']
    notice: string
    quote: string
    before: string // The line in the first notice. Empty if it did not mention this.
    time_left: string | null
    stuck: boolean
    due: string | null
  }[]
  notices: {
    id: string
    title: string
    notice_type: OfficeNotice['notice_type']
    own: boolean
    outcome: Outcome['outcome'] | null
    reason: string
    changes: { field: string; old: Side['value']; new: Side['value'] }[]
  }[]
}

// What we found for a student's question. The AI only chose what to look up.
export type AnswerBlock =
  | {
      kind: 'detail'
      notice: string
      field: string
      changed: boolean
      old: Side['value']
      new: Side['value']
      confirmed: boolean // The line was unclear, so a person confirmed this.
      quote: string
      page: number | null
      time_left: string | null
    }
  | { kind: 'result'; notice: string; outcome: Outcome['outcome']; reason: string }
  | {
      kind: 'task'
      id: string
      title: string
      notice: string
      due: string | null
      time_left: string | null
      quote: string
      can_finish: boolean
      confirmed_by: 'office' | null // Only for the exam fee.
    }
  | { kind: 'nothing'; notice: string | null }

export type Answer = {
  chosen_by: 'ai' | 'words' | null
  lookups: { tool: 'detail' | 'result' | 'changes' | 'tasks' | 'finish'; field: string | null; notice: string | null }[]
  blocks: AnswerBlock[]
}

// `demo` is true when the backend uses a made-up date.
export type Progress = Clock & { students: StudentProgress[] }

// The notice we are working on, so every page opens the same one. On a new device, Home chooses it.
const OPEN_KEY = 'changeradar.revision'

export function currentRevisionId(): string {
  return localStorage.getItem(OPEN_KEY) ?? 'rev1'
}

// The same, but it asks the backend for the newest notice when this browser has not opened one yet.
export async function revisionToOpen(): Promise<string> {
  if (!localStorage.getItem(OPEN_KEY)) {
    const [newest] = (await getOfficeHome()).notices
    if (newest) openRevision(newest.id)
  }
  return currentRevisionId()
}

// The other office pages then open this notice.
export function openRevision(id: string): void {
  localStorage.setItem(OPEN_KEY, id)
}

// Who is logged in on this browser. The token proves it to the backend, which checks it for every call.
const LOGIN_KEY = 'changeradar.login'
type Login = { token: string; account: Account }

function savedLogin(): Login | null {
  try {
    return JSON.parse(localStorage.getItem(LOGIN_KEY) ?? 'null')
  } catch {
    return null
  }
}

export function currentAccount(): Account | null {
  return savedLogin()?.account ?? null
}

// Each student chooses a language, also when they share a computer. The office works in English.
const languageKey = (account: Account) => `changeradar.language.${account.id}`

export function currentLanguage(): Language {
  const account = currentAccount()
  if (account?.role !== 'student') return 'en'
  const saved = localStorage.getItem(languageKey(account))
  return saved === 'hi' || saved === 'mr' ? saved : 'en'
}

export function chooseLanguage(account: Account, language: Language): void {
  localStorage.setItem(languageKey(account), language)
}

/** One of our texts in the language of the account. The words are in languages.ts. */
export const t = (text: Text, fill?: Record<string, string | number>) => translate(text, currentLanguage(), fill)

export function getAccounts(): Promise<Account[]> {
  return call('/api/accounts')
}

export async function logIn(accountId: string, password = ''): Promise<Account> {
  const login = await send<Login>('/api/login', { account: accountId, password })
  localStorage.setItem(LOGIN_KEY, JSON.stringify(login))
  return login.account
}

// App.tsx listens for this, and then shows the Login page.
export const LOGGED_OUT = 'changeradar.logged-out'

export function logOut(): void {
  localStorage.removeItem(LOGIN_KEY)
  window.dispatchEvent(new Event(LOGGED_OUT))
}

// Calls the backend, and turns every problem into a message we can show.
async function call<T>(path: string, options?: RequestInit): Promise<T> {
  const token = savedLogin()?.token
  const headers = {
    ...options?.headers,
    'Accept-Language': currentLanguage(), // The backend then translates its own texts.
    ...(token && { Authorization: `Bearer ${token}` }),
  }
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, { ...options, headers })
  } catch {
    // fetch only fails like this when no answer came back at all.
    throw new Error(t('We could not reach the backend.'))
  }

  if (response.status === 401 && token) logOut() // The login is too old, so log in again.
  if (!response.ok) {
    // The backend explains its errors like this: {"detail": "Please answer the question first."}
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : t('Something went wrong.'))
  }
  return response.json()
}

export function getRevision(id: string): Promise<Revision> {
  return call(`/api/revisions/${encodeURIComponent(id)}`)
}

const NEWS_KEY = 'changeradar.news'

/** The time of the newest line that the office has seen, or null before the first visit. */
export const lastNews = () => localStorage.getItem(NEWS_KEY)

export function rememberNews(news: NewsItem[]) {
  if (news[0]) localStorage.setItem(NEWS_KEY, news[0].at)
}

export function getOfficeHome(): Promise<OfficeHome> {
  return call('/api/home')
}

export function checkNoticePage(): Promise<Watch> {
  return send('/api/watch/check', {})
}

export function putOutRevisedNotice(): Promise<Watch> {
  return send('/api/watch/demo', {})
}

// The made-up page is part of our backend. A real one has its full address.
export const noticePageLink = (watch: Watch) => (watch.demo ? API_URL + watch.url : watch.url)

export function getStudentHome(studentId: string): Promise<StudentHome> {
  return call(`/api/students/${encodeURIComponent(studentId)}/home`)
}

export function getProgress(id: string): Promise<Progress> {
  return call(`/api/revisions/${encodeURIComponent(id)}/progress`)
}

// Reminds every stuck student in the app. `already` were reminded in the last 24 hours.
export function runReminders(id: string): Promise<{ sent: { student: string; title: string }[]; already: number }> {
  return call(`/api/revisions/${encodeURIComponent(id)}/reminders`, { method: 'POST' })
}

export function getStudents(): Promise<Student[]> {
  return call('/api/students')
}

// Sends some data to the backend as JSON.
function send<T>(path: string, data: object): Promise<T> {
  return call(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
}

// Both of these return the whole notice again, with everything worked out from the new answer.
export function answerQuestion(id: string, questionId: string, answer: string): Promise<Revision> {
  return send(`/api/revisions/${encodeURIComponent(id)}/questions/${encodeURIComponent(questionId)}`, { answer })
}

export function approveChanges(id: string, changeIds: string[]): Promise<Revision> {
  return send(`/api/revisions/${encodeURIComponent(id)}/approve`, { change_ids: changeIds })
}

export function getTasks(studentId: string): Promise<Task[]> {
  return call(`/api/students/${encodeURIComponent(studentId)}/tasks`)
}

export function askQuestion(studentId: string, question: string): Promise<Answer> {
  return send(`/api/students/${encodeURIComponent(studentId)}/ask`, { question })
}

export function finishTask(taskId: string): Promise<Task> {
  return call(`/api/tasks/${encodeURIComponent(taskId)}/done`, { method: 'POST' })
}

// The notices a student uploaded for themselves, newest first.
export function getOwnNotices(studentId: string): Promise<Revision[]> {
  return call(`/api/students/${encodeURIComponent(studentId)}/notices`)
}

export function uploadOwnNotices(studentId: string, oldFile: File, newFile: File): Promise<Revision> {
  const form = new FormData()
  form.append('old_file', oldFile)
  form.append('new_file', newFile)
  return call(`/api/students/${encodeURIComponent(studentId)}/notices`, { method: 'POST', body: form })
}

export function publishRevision(id: string): Promise<Revision> {
  return call(`/api/revisions/${encodeURIComponent(id)}/publish`, { method: 'POST' })
}

// Opens our two sample notices as a new draft.
export async function startSample(): Promise<Revision> {
  const revision = await call<Revision>('/api/sample', { method: 'POST' })
  localStorage.setItem(OPEN_KEY, revision.id)
  return revision
}

// `old` is the old notice, or the id of a notice we already have. A draft is only for checking.
export async function uploadNotices(old: File | string, newFile: File, draft: boolean): Promise<Revision> {
  const form = new FormData()
  if (typeof old === 'string') form.append('previous_revision_id', old)
  else form.append('old_file', old)
  form.append('new_file', newFile)
  form.append('draft', String(draft))
  const revision = await call<Revision>('/api/revisions', { method: 'POST', body: form })
  localStorage.setItem(OPEN_KEY, revision.id)
  return revision
}

// Report a mistake. The backend works out the result again, and adds the proof for the office.
export type ReportKind = 'details' | 'notice' | 'other'

export type Report = {
  revision_id: string
  notice: string
  student_id: string
  student: string
  kind: ReportKind
  text: string
  at: string
  reason: string
  same: boolean // Is the result still the same after checking again?
  checks: {
    field: string
    value: Side['value']
    confirmed: boolean // The office's answer, because the notice was unclear.
    quote: string
    page: number | null
    yours: string | null // The student's own detail. Null if this is the same for everyone.
    fits: boolean | null
  }[]
  decision: 'right' | 'wrong' | null // Null until the office answers.
  reply: string
  answered_at: string | null
}

export type MyReports = { results: { id: string; title: string; reason: string }[]; reports: Report[] }

export function getMyReports(studentId: string): Promise<MyReports> {
  return call(`/api/students/${encodeURIComponent(studentId)}/reports`)
}

export function reportMistake(studentId: string, id: string, kind: ReportKind, text: string): Promise<Report> {
  return send(`/api/students/${encodeURIComponent(studentId)}/reports`, { revision_id: id, kind, text })
}

// What the office must still answer, about every notice.
export function getWaitingReports(): Promise<Report[]> {
  return call('/api/reports')
}

export function answerReport(report: Report, decision: 'right' | 'wrong', reply: string): Promise<Report> {
  const path = `/api/revisions/${encodeURIComponent(report.revision_id)}/reports/${encodeURIComponent(report.student_id)}`
  return send(path, { decision, reply })
}

// The names of the students, and the ids that we do not know.
export type PaidList = { paid: string[]; already: string[]; no_fee: string[]; unknown: string[] }

// The app never takes money. The office tells it who has paid the exam fee.
export function uploadPaidList(id: string, file: File): Promise<PaidList> {
  const form = new FormData()
  form.append('file', file)
  return call(`/api/revisions/${encodeURIComponent(id)}/paid`, { method: 'POST', body: form })
}

// The student list, for the office.
export type ListedStudent = { id: string; name: string; branch: string; email: string; phone: string }

export function getStudentList(): Promise<{ demo: number; students: ListedStudent[] }> {
  return call('/api/student-list')
}

export type StudentLogin = { id: string; name: string; password: string }

export function uploadStudentList(file: File): Promise<{ added: number; updated: number; logins: StudentLogin[] }> {
  const form = new FormData()
  form.append('file', file)
  return call('/api/student-list', { method: 'POST', body: form })
}

export function removeStudentList(): Promise<{ removed: number }> {
  return call('/api/student-list', { method: 'DELETE' })
}

export function newStudentPassword(studentId: string): Promise<StudentLogin> {
  return send(`/api/student-list/${studentId}/password`, {})
}
