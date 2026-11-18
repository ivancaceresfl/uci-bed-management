import { Navigate, Route, Routes } from 'react-router-dom'
import HomePage from './features/accounts/HomePage.jsx'
import LoginPage from './features/accounts/LoginPage.jsx'
import ProtectedRoute from './routes/ProtectedRoute.jsx'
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
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
