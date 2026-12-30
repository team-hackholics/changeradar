// "Add to calendar": makes a small .ics file, which Google, Apple and Outlook calendars can open.
// It is made in the browser, so nothing is sent to another website.
import { t, type Task } from './api'

const HALF_HOUR = 30 * 60 * 1000

// 2027-01-10T17:00:00+05:30 becomes 20270110T113000Z. The Z means world time, so every calendar shows the right hour.
const stamp = (time: number) => new Date(time).toISOString().replace(/[-:]|\.\d{3}/g, '')

// These letters have a meaning in the file, so they need a backslash.
const escape = (text: string) => text.replace(/[\\;,]/g, '\\$&').replace(/\r?\n/g, '\\n')

// A line may have 75 bytes at most. The rest goes on the next line, after one space.
function fold(line: string): string {
  const parts = ['']
  let size = 0
  for (const letter of line) {
    const bytes = new TextEncoder().encode(letter).length
    if (size + bytes > 74) {
      parts.push('')
      size = 0
    }
    parts[parts.length - 1] += letter
    size += bytes
  }
  return parts.join('\r\n ')
}

const reminder = (before: string, text: string) => [
  'BEGIN:VALARM',
  'ACTION:DISPLAY',
  `DESCRIPTION:${escape(text)}`,
  `TRIGGER:-${before}`,
  'END:VALARM',
]

// Only a task with a date can go in a calendar.
export function hasDate(task: Task): boolean {
  return Boolean(task.event || task.due)
}

export function calendarFile(task: Task, now = Date.now()): string {
  // An exam starts at its time. The notice does not say when it ends, so we do not guess.
  // A deadline is the end of the last half hour, so it stands before the deadline in the calendar.
  const times = task.event
    ? [`DTSTART:${stamp(Date.parse(task.event.starts))}`]
    : [
        `DTSTART:${stamp(Date.parse(task.due!) - HALF_HOUR)}`,
        `DTEND:${stamp(Date.parse(task.due!))}`,
      ]
  const name = task.event ? task.event.name : t('Deadline: {task}', { task: task.title })
  const text = [
    task.detail,
    task.quote && t('From the notice: "{line}"', { line: task.quote }),
    t('Notices can change again, so check ChangeRadar before this date.'),
  ].filter(Boolean)
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//ChangeRadar//Student tasks//EN',
    'BEGIN:VEVENT',
    `UID:${task.id.replaceAll(':', '-')}@changeradar`, // Adding the same task twice gives one event, not two.
    `DTSTAMP:${stamp(now)}`,
    ...times,
    `SUMMARY:${escape(name)}`,
    `DESCRIPTION:${escape(text.join('\n'))}`,
    ...reminder('P1D', name),
    ...reminder('PT2H', name),
    'END:VEVENT',
    'END:VCALENDAR',
  ]
  return lines.map(fold).join('\r\n') + '\r\n'
}

export function addToCalendar(task: Task): void {
  // Only plain letters are safe in a file name everywhere, so a Hindi title can leave nothing.
  const letters = (task.event?.name ?? task.title).toLowerCase().match(/[a-z0-9]+/g) ?? ['changeradar']
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([calendarFile(task)], { type: 'text/calendar' }))
  link.download = `${letters.join('-')}.ics`
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000) // After the browser has read it.
}
