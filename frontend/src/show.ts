// Turns the values we save into words people read. More than one page can use this.
import type { Change, Side } from './api'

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

export const statusNames: Record<Change['status'], string> = {
  clear: 'Ready to approve',
  needs_answer: 'Needs an answer',
  approved: 'Approved',
}

export function showField(field: string): string {
  return names[field] ?? field
}

// Notices are in Indian time, even if the computer is set to another time zone.
const india = { timeZone: 'Asia/Kolkata' } as const

export function showValue(field: string, value: Side['value']): string {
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
