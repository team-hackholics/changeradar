import { useEffect, useState } from 'react'
import { CardHead } from '../cards'
import { Avatar, Icon } from '../icons'
import { getStudents, type Outcome, publishRevision, type Revision, type Student } from '../api'

const labels: Record<Outcome['outcome'], string> = {
  new_task: 'Gets a new task',
  newly_eligible: 'Can now apply',
  no_longer_eligible: 'Can no longer apply',
  not_affected: 'Not affected',
  office_must_decide: 'You must decide',
}

type Props = { revision: Revision; onPublished: (revision: Revision) => void }

// Shows who a draft would affect, before any student can see it.
export default function DraftEffect({ revision, onPublished }: Props) {
  const [students, setStudents] = useState<Student[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getStudents()
      .then(setStudents)
      .catch((problem: Error) => setError(problem.message))
  }, [])

  async function publish() {
    setBusy(true)
    setError('')
    try {
      onPublished(await publishRevision(revision.id))
    } catch (problem) {
      setError((problem as Error).message)
      setBusy(false)
    }
  }

  const nameOf = (id: string) => students.find((student) => student.id === id)?.name ?? id
  const affected = revision.outcomes.filter((item) => item.outcome !== 'not_affected').length

  return (
    <section className="draft">
      <CardHead icon="people" title="Draft: students cannot see this yet" />
      {revision.outcomes.length === 0 ? (
        <p>We cannot work out who this affects yet.</p>
      ) : (
        <p>
          It would affect{' '}
          <strong>
            {affected} of {revision.outcomes.length} students
          </strong>
          .
        </p>
      )}
      <ul>
        {revision.outcomes.map((item) => (
          <li key={item.student_id}>
            <Avatar name={nameOf(item.student_id)} />
            <strong>{nameOf(item.student_id)}</strong>
            <span className={`status ${item.outcome}`}>{labels[item.outcome]}</span>
            <p>{item.reason}</p>
          </li>
        ))}
      </ul>
      <button type="button" onClick={publish} disabled={busy}>
        <Icon name="megaphone" />
        {busy ? 'Publishing…' : 'Publish'}
      </button>
      <p>Publishing does not approve anything. You still approve each change before students get tasks.</p>
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
