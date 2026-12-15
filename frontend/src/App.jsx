import { Navigate, Route, Routes } from 'react-router-dom'
import HomePage from './features/accounts/HomePage.jsx'
import LoginPage from './features/accounts/LoginPage.jsx'
import UserFormPage from './features/accounts/UserFormPage.jsx'
import UsersPage from './features/accounts/UsersPage.jsx'
import BedsPage from './features/beds/BedsPage.jsx'
import BedsAdminPage from './features/beds/BedsAdminPage.jsx'
import BedFormPage from './features/beds/BedFormPage.jsx'
import BedHistoryPage from './features/beds/BedHistoryPage.jsx'
import WaitlistPage from './features/waitlist/WaitlistPage.jsx'
import PatientClinicalPage from './features/clinical/PatientClinicalPage.jsx'
import LabTrayPage from './features/lab/LabTrayPage.jsx'
import MedicationChecklistPage from './features/nursing/MedicationChecklistPage.jsx'
import HousekeepingTasksPage from './features/housekeeping/HousekeepingTasksPage.jsx'
import ProtectedRoute from './routes/ProtectedRoute.jsx'
import BedsAdminAccess from './routes/BedsAdminAccess.jsx'
import WaitlistAccess from './routes/WaitlistAccess.jsx'
import UsersAccess from './routes/UsersAccess.jsx'
import ClinicalAccess from './routes/ClinicalAccess.jsx'
import LaboratoryAccess from './routes/LaboratoryAccess.jsx'
import ChecklistAccess from './routes/ChecklistAccess.jsx'
import HousekeepingAccess from './routes/HousekeepingAccess.jsx'
import { NotificationsProvider } from './features/notifications/NotificationsContext.jsx'
import './App.css'

function App() {
  return (
    <NotificationsProvider>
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
        path="/beds/:id/patient"
        element={
          <ProtectedRoute>
            <ClinicalAccess>
              <PatientClinicalPage />
            </ClinicalAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/waitlist"
        element={
          <ProtectedRoute>
            <WaitlistAccess>
              <WaitlistPage />
            </WaitlistAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/lab"
        element={
          <ProtectedRoute>
            <LaboratoryAccess>
              <LabTrayPage />
            </LaboratoryAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/tasks"
        element={
          <ProtectedRoute>
            <HousekeepingAccess>
              <HousekeepingTasksPage />
            </HousekeepingAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/checklist"
        element={
          <ProtectedRoute>
            <ChecklistAccess>
              <MedicationChecklistPage />
            </ChecklistAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/beds/manage"
        element={
          <ProtectedRoute>
            <BedsAdminAccess>
              <BedsAdminPage />
            </BedsAdminAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/beds/new"
        element={
          <ProtectedRoute>
            <BedsAdminAccess>
              <BedFormPage />
            </BedsAdminAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/beds/:id/edit"
        element={
          <ProtectedRoute>
            <BedsAdminAccess>
              <BedFormPage />
            </BedsAdminAccess>
          </ProtectedRoute>
        }
      />
      <Route
        path="/beds/:id/history"
        element={
          <ProtectedRoute>
            <BedsAdminAccess>
              <BedHistoryPage />
            </BedsAdminAccess>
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
    </NotificationsProvider>
  )
}

export default App
