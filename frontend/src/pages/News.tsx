import { useState } from 'react'
import type { NewsItem } from '../api'
import { CardHead } from '../cards'
import { showValue } from '../show'

const FEW = 4

// What the agent and the students did. `since` is the newest line that the office saw on the last visit.
export default function News({ news, since, onShow }: { news: NewsItem[]; since: string | null; onShow: (id: string) => void }) {
  const [all, setAll] = useState(false)
  if (news.length === 0) return null

  const isNew = (item: NewsItem) => since !== null && new Date(item.at) > new Date(since)
  const count = news.filter(isNew).length

  return (
    <section className="change activity news">
      <CardHead icon="clock" title={count ? 'While you were away' : 'What happened lately'} />
      <p>{count ? `${count} new since your last visit.` : 'What the agent and the students did.'}</p>
      <ol>
        {(all ? news : news.slice(0, FEW)).map((item, index) => (
          <li key={`${item.id} ${item.at} ${index}`} className={isNew(item) ? 'new' : undefined}>
            <strong>{item.who}</strong> {isNew(item) && <span className="status">New</span>}
            <br />
            {item.what}
            <small>
              <button type="button" className="link" onClick={() => onShow(item.id)}>
                {item.title}
              </button>
              , {showValue('deadline', item.at)}
            </small>
          </li>
        ))}
      </ol>
      {news.length > FEW && (
        <button type="button" className="refresh" onClick={() => setAll(!all)}>
          {all ? 'Show fewer' : `Show all ${news.length}`}
        </button>
      )}
    </section>
  )
}
