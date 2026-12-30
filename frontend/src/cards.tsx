import type { ReactNode } from 'react'
import { t } from './api'
import { Icon, type IconName, Tile } from './icons'

/** The top of a card: an icon, its name, and a label on the right. */
export function CardHead({ icon, title, children }: { icon: IconName; title: string; children?: ReactNode }) {
  return (
    <header>
      <div className="card-title">
        <Tile name={icon} />
        <h3>{title}</h3>
      </div>
      {children}
    </header>
  )
}

/** What a notice said, and what it says now, next to each other. */
export function BeforeNow({ before, now, note }: { before: string; now: string; note?: string }) {
  return (
    <dl className="before-now">
      <div>
        <dt>{t('Before')}</dt>
        <dd>{before}</dd>
      </div>
      <div>
        <dt>{t('Now')}</dt>
        <dd>
          <strong>{now}</strong>
          {note && ` ${note}`}
        </dd>
      </div>
    </dl>
  )
}

/** Something the reader must know first. */
export function Note({ icon, children }: { icon: IconName; children: ReactNode }) {
  return (
    <section className="note">
      <Icon name={icon} />
      <div>{children}</div>
    </section>
  )
}

/** A box for one PDF. The browser also takes a file that is dropped on it. */
export function PdfBox({ disabled, onChange }: { disabled: boolean; onChange: (file: File | null) => void }) {
  return (
    <span className="file-box">
      <Tile name="file" />
      <input
        type="file"
        accept="application/pdf,.pdf"
        required
        disabled={disabled}
        onChange={(event) => onChange(event.target.files?.[0] ?? null)}
      />
    </span>
  )
}
