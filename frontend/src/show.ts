// Turns the values we save into words people read. More than one page can use this.
import type { Change, Outcome, Side } from './api'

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
  x_active_backlogs: 'Rule: active backlogs',
  x_study_year: 'Rule: year of study',
  x_class_10: 'Rule: class 10 marks',
  x_class_12: 'Rule: class 12 marks',
}

// Every other rule in a notice has its own name that starts like this.
const isExtraRule = (field: string) => field.startsWith('x_')

export const statusNames: Record<Change['status'], string> = {
  clear: 'Ready to approve',
  needs_answer: 'Needs an answer',
  approved: 'Approved',
}

export const outcomeNames: Record<Outcome['outcome'], string> = {
  new_task: 'Changed for you',
  newly_eligible: 'You can now apply',
  no_longer_eligible: 'You can no longer apply',
  not_affected: 'Nothing changes for you',
  office_must_decide: 'The office is checking',
}

export function showField(field: string): string {
  return names[field] ?? (isExtraRule(field) ? 'Other rule' : field)
}

// Notices are in Indian time, even if the computer is set to another time zone.
const india = { timeZone: 'Asia/Kolkata' } as const

export function showClock(time: string): string {
  return new Date(time).toLocaleTimeString('en-IN', { ...india, hour: 'numeric', minute: '2-digit' })
}

export function showValue(field: string, value: Side['value']): string {
  if (value === null) return isExtraRule(field) ? 'No such rule' : 'Not clear'
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'object') return value.text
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
