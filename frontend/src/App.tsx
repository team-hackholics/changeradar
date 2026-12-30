import { type ReactElement, useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useNavigate } from 'react-router'
import { type Account, chooseLanguage, currentAccount, currentLanguage, LOGGED_OUT, logOut, t } from './api'
import { Avatar, Icon, type IconName } from './icons'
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
type Page = { path: string; icon: IconName; label: string; element: ReactElement }

const officePages: Page[] = [
  { path: '/home', icon: 'home', label: 'Home', element: <OfficeHome /> },
  { path: '/upload', icon: 'upload', label: 'Upload', element: <Upload /> },
  { path: '/changes', icon: 'swap', label: 'Changes', element: <Changes /> },
  { path: '/questions', icon: 'question', label: 'Questions', element: <Questions /> },
  { path: '/student-tasks', icon: 'tasks', label: 'Student tasks', element: <StudentTasks /> },
  { path: '/progress', icon: 'chart', label: 'Progress', element: <Progress /> },
  { path: '/students', icon: 'people', label: 'Students', element: <Students /> },
]

const studentPages = (student: Account): Page[] => [
  { path: '/home', icon: 'home', label: t('Home'), element: <StudentHome student={student} /> },
  { path: '/ask', icon: 'chat', label: t('Ask'), element: <Ask student={student} /> },
  { path: '/student-tasks', icon: 'tasks', label: t('My tasks'), element: <StudentTasks me={student} /> },
  { path: '/my-notices', icon: 'file', label: t('My notices'), element: <StudentUpload student={student} /> },
]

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
              <Icon name={page.icon} />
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
          <Avatar name={account.name} />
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
