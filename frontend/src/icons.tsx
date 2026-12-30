// Every icon, drawn as lines on a square of 24 by 24. They are only decoration: the words next to them say the same.
const paths = {
  home: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z',
  upload: 'M12 16V4m0 0L7 9m5-5 5 5M4 16v4h16v-4',
  download: 'M12 4v12m0 0 5-5m-5 5-5-5M4 16v4h16v-4',
  swap: 'M4 8h14m0 0-4-4m4 4-4 4M20 16H6m0 0 4-4m-4 4 4 4',
  question: 'M9 9a3 3 0 1 1 4 2.8c-.7.3-1 .8-1 1.7M12 17h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  tasks: 'M4 6l1.5 1.5L8 5M4 13l1.5 1.5L8 12M4 20l1.5 1.5L8 19M12 6h8M12 13h8M12 20h8',
  chat: 'M4 5h16v11H10l-5 4v-4H4zM8 9h8M8 12h5',
  file: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
  chart: 'M5 20v-7M12 20V4M19 20v-10',
  people: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M3 20c0-3.3 2.7-5 6-5s6 1.7 6 5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 15.5c1.9.7 3 2.2 3 4.5',
  person: 'M12 11.5a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4.5 20.5c0-3.7 3.2-5.7 7.5-5.7s7.5 2 7.5 5.7',
  calendar: 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5M8 14h2M14 14h2',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3.5 2',
  layers: 'M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5',
  award: 'M12 14a5.5 5.5 0 1 0 0-11 5.5 5.5 0 0 0 0 11M8.5 13L7 21l5-2.7L17 21l-1.5-8',
  rupee: 'M7 4h10M7 8.5h10M7 4h3.5a4.5 4.5 0 0 1 0 9H7l7.5 7',
  book: 'M12 6c-2-1.6-5-2-8-2v14c3 0 6 .4 8 2 2-1.6 5-2 8-2V4c-3 0-6 .4-8 2zM12 6v14',
  place: 'M12 21s7-6.2 7-11.5a7 7 0 1 0-14 0C5 14.8 12 21 12 21M12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5',
  rule: 'M12 3l8 3v6c0 4.5-3.3 7.8-8 9-4.7-1.2-8-4.5-8-9V6zM8.5 12l2.5 2.5 4.5-5',
  robot: 'M5 9h14v10H5zM12 9V5M12 5a1.2 1.2 0 1 0 0-2.4A1.2 1.2 0 0 0 12 5M9 13v1.5M15 13v1.5M2.5 12.5v3M21.5 12.5v3',
  refresh: 'M20 11a8 8 0 0 0-14.3-4L4 9m0-5v5h5M4 13a8 8 0 0 0 14.3 4l1.7-2m0 5v-5h-5',
  megaphone: 'M4 10v4h3l9 4.5v-13L7 10zM8 14.5l1 5h2.5l-1-4M19 9.5a3.5 3.5 0 0 1 0 5',
  sparkles: 'M10 4l1.7 4.8L16.5 10.5l-4.8 1.7L10 17l-1.7-4.8L3.5 10.5l4.8-1.7zM18 15l.8 2.2L21 18l-2.2.8L18 21l-.8-2.2L15 18l2.2-.8z',
  arrow: 'M4 12h16m0 0-6-6m6 6-6 6',
  chevron: 'M9 5l7 7-7 7',
  steps: 'M6 6h.01M6 12h.01M6 18h.01M10 6h10M10 12h10M10 18h10',
  news: 'M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2h-1M7.5 9h6M7.5 12.5h6M7.5 16h4',
  info: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 11v5.5M12 7.5h.01',
  alert: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v6M12 16.5h.01',
  check: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 12.2l2.8 2.8L16 9.5',
  key: 'M14.5 14a5 5 0 1 0-4.7-3.3L4 16.5V20h3.5v-2.5H10V15l1.2-1.2a5 5 0 0 0 3.3.2M16 8h.01',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5',
  building: 'M4 21V6l8-3v18M12 9l8 2v10M2.5 21h19M7 9.5h2M7 13h2M7 16.5h2M15 14h2M15 17.5h2',
  bank: 'M3 10l9-6 9 6zM5 20h14M3 20h18M6 10v7M10 10v7M14 10v7M18 10v7M4.5 17h15',
}

export type IconName = keyof typeof paths

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  )
}

/** An icon on a soft square, for the start of a card. */
export function Tile({ name }: { name: IconName }) {
  return (
    <span className="tile">
      <Icon name={name} />
    </span>
  )
}

/** The first letter of a name, in a circle. The name is always next to it. */
export function Avatar({ name }: { name: string }) {
  return (
    <span className="avatar" aria-hidden="true">
      {name[0]}
    </span>
  )
}
