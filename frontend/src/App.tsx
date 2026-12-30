import { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes } from 'react-router'
import { type Account, currentAccount, LOGGED_OUT, logOut } from './api'
import Changes from './pages/Changes'
import Login from './pages/Login'
import Progress from './pages/Progress'
import Questions from './pages/Questions'
import StudentTasks from './pages/StudentTasks'
import StudentUpload from './pages/StudentUpload'
import Upload from './pages/Upload'

// One line for each page. The menu and the page links are both made from this list,
// so a new page only has to be added here. The first page of each list is the home page.
const officePages = [
  { path: '/upload', label: 'Upload', element: <Upload /> },
  { path: '/changes', label: 'Changes', element: <Changes /> },
  { path: '/questions', label: 'Questions', element: <Questions /> },
  { path: '/student-tasks', label: 'Student tasks', element: <StudentTasks /> },
  { path: '/progress', label: 'Progress', element: <Progress /> },
]

const studentPages = (student: Account) => [
  { path: '/student-tasks', label: 'My tasks', element: <StudentTasks me={student} /> },
  { path: '/my-notices', label: 'My notices', element: <StudentUpload student={student} /> },
]

export default function App() {
  const [account, setAccount] = useState(currentAccount)

  useEffect(() => {
    const forget = () => setAccount(null)
    window.addEventListener(LOGGED_OUT, forget)
    return () => window.removeEventListener(LOGGED_OUT, forget)
  }, [])

  const pages = !account ? [] : account.role === 'office' ? officePages : studentPages(account)

  return (
    <div className="layout">
      <header className="sidebar">
        <p className="brand">ChangeRadar</p>
        {account && (
          <div className="account">
            <span>{account.name}</span>
            <button type="button" onClick={logOut}>
              Log out
            </button>
          </div>
        )}
        <nav aria-label="Main menu">
          {/* NavLink marks the open page with the class "active", which index.css highlights. */}
          {pages.map((page) => (
            <NavLink key={page.path} to={page.path}>
              {page.label}
            </NavLink>
          ))}
        </nav>
      </header>

      <main>
        {/* Without a login, every address shows the Login page. The address stays, so it opens after the login. */}
        {!account ? (
          <Login onLogin={setAccount} />
        ) : (
          <Routes>
            {pages.map((page) => (
              <Route key={page.path} path={page.path} element={page.element} />
            ))}
            {/* The home address, or an address that is not for this account, opens the first page. */}
            <Route path="*" element={<Navigate to={pages[0].path} replace />} />
          </Routes>
        )}
      </main>
    </div>
  )
}
