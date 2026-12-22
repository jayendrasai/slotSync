import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { SocketProvider } from './context/SocketContext';
import { ToastProvider } from './context/ToastContext';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { LandingPage } from './pages/LandingPage';
import { CitizenAuthPage } from './pages/CitizenAuthPage';
import { OfficerAuthPage } from './pages/OfficerAuthPage';
import { CitizenHomePage } from './pages/CitizenHomePage';
import { DepartmentServicesPage } from './pages/DepartmentServicesPage';
import { ServiceDetailsPage } from './pages/ServiceDetailsPage';
import { SlotBookingPage } from './pages/SlotBookingPage';
import { MyBookingsPage } from './pages/MyBookingsPage';
import { UserInfoPage } from './pages/UserInfoPage';
import { SettingsPage } from './pages/SettingsPage';
import { OfficerDashboardPage } from './pages/OfficerDashboardPage';
import { AdminDashboardPage } from './pages/AdminDashboardPage';

export function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <SocketProvider>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/citizen/auth" element={<CitizenAuthPage />} />
              <Route path="/officer/auth" element={<OfficerAuthPage />} />

              {/* Citizen Routes */}
              <Route
                path="/app"
                element={
                  <ProtectedRoute allowedRoles={['citizen']}>
                    <CitizenHomePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/app/departments/:deptId"
                element={
                  <ProtectedRoute allowedRoles={['citizen']}>
                    <DepartmentServicesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/app/services/:serviceId"
                element={
                  <ProtectedRoute allowedRoles={['citizen']}>
                    <ServiceDetailsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/app/services/:serviceId/book"
                element={
                  <ProtectedRoute allowedRoles={['citizen']}>
                    <SlotBookingPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/app/bookings"
                element={
                  <ProtectedRoute allowedRoles={['citizen']}>
                    <MyBookingsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/app/profile"
                element={
                  <ProtectedRoute allowedRoles={['citizen', 'admin']}>
                    <UserInfoPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/app/settings"
                element={
                  <ProtectedRoute allowedRoles={['citizen']}>
                    <SettingsPage />
                  </ProtectedRoute>
                }
              />

              {/* Officer Route */}
              <Route
                path="/officer"
                element={
                  <ProtectedRoute allowedRoles={['officer']}>
                    <OfficerDashboardPage />
                  </ProtectedRoute>
                }
              />

              {/* Admin Route */}
              <Route
                path="/admin"
                element={
                  <ProtectedRoute allowedRoles={['admin']}>
                    <AdminDashboardPage />
                  </ProtectedRoute>
                }
              />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </SocketProvider>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}

export default App;
