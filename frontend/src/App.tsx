import { type ReactElement, useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useNavigate } from 'react-router'
import { type Account, chooseLanguage, currentAccount, currentLanguage, LOGGED_OUT, logOut, t } from './api'
import { type Language, languages } from './languages'
import Ask from './pages/Ask'
import Changes from './pages/Changes'
import Login from './pages/Login'
import OfficeHome from './pages/OfficeHome'
import Progress from './pages/Progress'
import Questions from './pages/Questions'
import StudentHome from './pages/StudentHome'
import Students from './pages/Students'
import StudentTasks from './pages/StudentTasks'
import StudentUpload from './pages/StudentUpload'
import Upload from './pages/Upload'

// One line for each page. The menu and the page links are both made from this list,
// so a new page only has to be added here. The first page of each list is the home page.
type Page = { path: string; label: string; element: ReactElement }

const officePages: Page[] = [
  { path: '/home', label: 'Home', element: <OfficeHome /> },
  { path: '/upload', label: 'Upload', element: <Upload /> },
  { path: '/changes', label: 'Changes', element: <Changes /> },
  { path: '/questions', label: 'Questions', element: <Questions /> },
  { path: '/student-tasks', label: 'Student tasks', element: <StudentTasks /> },
  { path: '/progress', label: 'Progress', element: <Progress /> },
  { path: '/students', label: 'Students', element: <Students /> },
]

const studentPages = (student: Account): Page[] => [
  { path: '/home', label: t('Home'), element: <StudentHome student={student} /> },
  { path: '/ask', label: t('Ask'), element: <Ask student={student} /> },
  { path: '/student-tasks', label: t('My tasks'), element: <StudentTasks me={student} /> },
  { path: '/my-notices', label: t('My notices'), element: <StudentUpload student={student} /> },
]

// The picture next to each name in the menu, drawn on a square of 24 by 24.
const icons: Record<string, string> = {
  '/home': 'M4 11l8-7 8 7v9h-5v-6H9v6H4z',
  '/upload': 'M12 16V4m0 0L7 9m5-5 5 5M4 16v4h16v-4',
  '/changes': 'M4 8h14m0 0-4-4m4 4-4 4M20 16H6m0 0 4-4m-4 4 4 4',
  '/questions': 'M9 9a3 3 0 1 1 4 2.8c-.7.3-1 .8-1 1.7M12 17h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  '/student-tasks': 'M4 6l1.5 1.5L8 5M4 13l1.5 1.5L8 12M4 20l1.5 1.5L8 19M12 6h8M12 13h8M12 20h8',
  '/ask': 'M4 5h16v11H10l-5 4v-4H4zM8 9h8M8 12h5',
  '/my-notices': 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
  '/progress': 'M5 20v-7M12 20V4M19 20v-10',
  '/students': 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M3 20c0-3.3 2.7-5 6-5s6 1.7 6 5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 15.5c1.9.7 3 2.2 3 4.5',
}

function Icon({ path }: { path: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={icons[path]} />
    </svg>
  )
}

export default function App() {
  const [account, setAccount] = useState(currentAccount)
  const [language, setLanguage] = useState(currentLanguage)
  const navigate = useNavigate()

  useEffect(() => {
    const forget = () => {
      setAccount(null)
      setLanguage('en')
    }
    window.addEventListener(LOGGED_OUT, forget)
    return () => window.removeEventListener(LOGGED_OUT, forget)
  }, [])

  // All tabs of a browser share one login. When another tab changes it, this tab follows,
  // so it never shows the office's pages with a student's login.
  useEffect(() => {
    const follow = () => {
      const now = currentAccount()
      setLanguage(currentLanguage())
      if (now?.id === account?.id) return // Another tab saved something else, such as the open notice.
      setAccount(now)
      navigate('/')
    }
    window.addEventListener('storage', follow)
    return () => window.removeEventListener('storage', follow)
  }, [account, navigate])

  // Screen readers and the browser then know how to read the page.
  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  function enter(next: Account) {
    setAccount(next)
    setLanguage(currentLanguage())
  }

  // The next account may be a different one, so it starts on its own first page.
  function leave() {
    logOut() // This also calls forget() above.
    navigate('/')
  }

  function speak(next: Language) {
    if (account) chooseLanguage(account, next)
    setLanguage(next)
  }

  const pages = account?.role === 'student' ? studentPages(account) : officePages

  // Without a login, every address shows the Login page. The address stays, so a shared link opens after the login.
  if (!account) return <Login onLogin={enter} />

  return (
    // The key starts every page again for another account, so nobody sees what the last one had open.
    // For another language too, because the texts of the backend must load again.
    <div className="layout" key={`${account.id} ${language}`}>
      <header className="sidebar">
        <p className="brand">
          <img src="/favicon.svg" alt="" />
          ChangeRadar
        </p>
        <nav aria-label={t('Main menu')}>
          {/* NavLink marks the open page with the class "active", which index.css highlights. */}
          {pages.map((page) => (
            <NavLink key={page.path} to={page.path}>
              <Icon path={page.path} />
              {page.label}
            </NavLink>
          ))}
        </nav>
        {account.role === 'student' && (
          <div className="languages" role="group" aria-label={t('Language')}>
            {languages.map(({ id, name }) => (
              <button key={id} type="button" lang={id} aria-pressed={id === language} onClick={() => speak(id)}>
                {name}
              </button>
            ))}
          </div>
        )}
        <div className="account">
          <span className="avatar" aria-hidden="true">
            {account.name[0]}
          </span>
          <span>{account.name}</span>
          <button type="button" onClick={leave}>
            {t('Log out')}
          </button>
        </div>
      </header>

      <main>
        <Routes>
          {pages.map((page) => (
            <Route key={page.path} path={page.path} element={page.element} />
          ))}
          {/* The home address, or an address that is not for this account, opens the first page. */}
          <Route path="*" element={<Navigate to={pages[0].path} replace />} />
        </Routes>
      </main>
    </div>
  )
}
