import { Navigate, NavLink, Route, Routes } from 'react-router'
import Changes from './pages/Changes'
import Progress from './pages/Progress'
import Questions from './pages/Questions'
import StudentTasks from './pages/StudentTasks'
import StudentUpload from './pages/StudentUpload'
import Upload from './pages/Upload'

// One line for each page. The menu and the page links are both made from this list,
// so a new page only has to be added here.
const pages = [
  { path: '/upload', label: 'Upload', element: <Upload /> },
  { path: '/changes', label: 'Changes', element: <Changes /> },
  { path: '/questions', label: 'Questions', element: <Questions /> },
  { path: '/student-tasks', label: 'Student tasks', element: <StudentTasks /> },
  { path: '/my-notices', label: 'My notices', element: <StudentUpload /> },
  { path: '/progress', label: 'Progress', element: <Progress /> },
]

export default function App() {
  return (
    <div className="layout">
      <header className="sidebar">
        <p className="brand">ChangeRadar</p>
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
        <Routes>
          {pages.map((page) => (
            <Route key={page.path} path={page.path} element={page.element} />
          ))}
          {/* The home address, or any unknown address, opens the Upload page. */}
          <Route path="*" element={<Navigate to="/upload" replace />} />
        </Routes>
      </main>
    </div>
  )
}
