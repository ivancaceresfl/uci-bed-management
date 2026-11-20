import { Navigate, Route, Routes } from 'react-router-dom'
import HomePage from './features/accounts/HomePage.jsx'
import LoginPage from './features/accounts/LoginPage.jsx'
import UserFormPage from './features/accounts/UserFormPage.jsx'
import UsersPage from './features/accounts/UsersPage.jsx'
import BedsPage from './features/beds/BedsPage.jsx'
import ProtectedRoute from './routes/ProtectedRoute.jsx'
import UsersAccess from './routes/UsersAccess.jsx'
import './App.css'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <HomePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/beds"
        element={
          <ProtectedRoute>
            <BedsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/users"
        element={
          <ProtectedRoute>
            <UsersAccess>
              <UsersPage />
            </UsersAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/users/new"
        element={
          <ProtectedRoute>
            <UsersAccess>
              <UserFormPage />
            </UsersAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/users/:id/edit"
        element={
          <ProtectedRoute>
            <UsersAccess>
              <UserFormPage />
            </UsersAccess>
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
