// Turns the values we save into words people read. More than one page can use this.
import type { IconName } from './icons'
import { type Change, currentLanguage, type Outcome, type Revision, type Side, t } from './api'
import { locales, type Text } from './languages'

const names: Record<string, Text> = {
  deadline: 'Deadline',
  documents: 'Documents',
  branches: 'Branches',
  min_cgpa: 'Minimum CGPA',
  reporting_time: 'Reporting time',
  max_income: 'Family income limit',
  subject: 'Subject',
  exam_time: 'Exam time',
  hall: 'Hall',
  fee: 'Exam fee',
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

export const outcomeNames: Record<Outcome['outcome'], Text> = {
  new_task: 'Changed for you',
  newly_eligible: 'You can now apply',
  no_longer_eligible: 'You can no longer apply',
  not_affected: 'Nothing changes for you',
  office_must_decide: 'The office is checking',
}

// An exam has two dates, so its deadline gets a longer name.
export function showField(field: string, noticeType?: Revision['notice_type']): string {
  if (field === 'deadline' && noticeType === 'exam') return t('Form deadline')
  if (names[field]) return t(names[field])
  return isExtraRule(field) ? t('Other rule') : field
}

// Notices are in Indian time, even if the computer is set to another time zone.
const india = { timeZone: 'Asia/Kolkata' } as const

export function showClock(time: string): string {
  return new Date(time).toLocaleTimeString('en-IN', { ...india, hour: 'numeric', minute: '2-digit' })
}

export function showValue(field: string, value: Side['value']): string {
  const locale = locales[currentLanguage()]
  if (value === null) return t(isExtraRule(field) ? 'No such rule' : 'Not clear')
  if (Array.isArray(value)) return value.join(', ') || t('None')
  if (typeof value === 'object') return value.text
  if (field === 'deadline' || field === 'exam_time') {
    const moment = new Date(value)
    if (locale === locales.en) return moment.toLocaleString(locale, { ...india, dateStyle: 'long', timeStyle: 'short' })
    // Written separately, because Hindi would add "बजे" (o'clock) after "5:00 pm".
    return `${moment.toLocaleDateString(locale, { ...india, dateStyle: 'long' })}, ${showClock(String(value))}`
  }
  if (field === 'reporting_time') {
    return new Date(`2000-01-01T${value}:00+05:30`).toLocaleTimeString(locale, { ...india, timeStyle: 'short' })
  }
  if (field === 'max_income') return t('{money} a year', { money: showRupees(value) })
  if (field === 'fee') return showRupees(value)
  if (field === 'min_cgpa') return showCgpa(Number(value))
  return String(value)
}

const showRupees = (value: string | number) => `₹${Number(value).toLocaleString('en-IN')}`

// 7.0, 7.5 and 7.25. Never rounded to 7.3, because that could look like enough.
export const showCgpa = (value: number) => value.toFixed(2).replace(/0$/, '')

const fieldIcons: Record<string, IconName> = {
  deadline: 'calendar',
  documents: 'file',
  branches: 'layers',
  min_cgpa: 'award',
  reporting_time: 'clock',
  max_income: 'rupee',
  subject: 'book',
  exam_time: 'calendar',
  hall: 'place',
  fee: 'rupee',
}

/** The icon of one detail of a notice. Every other rule gets the same one. */
export const fieldIcon = (field: string): IconName => fieldIcons[field] ?? 'rule'
