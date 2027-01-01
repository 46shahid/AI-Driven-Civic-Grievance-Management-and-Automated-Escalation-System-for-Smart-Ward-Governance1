import React, { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import { ProtectedRoute } from "./layouts/ProtectedRoute";
import { AppLayout } from "./layouts/AppLayout";
import { ROLE_HOME } from "./utils/roleHome";
import type { UserRole } from "./types";
import { LandingPage } from "./pages/LandingPage";

/** Each page is its own download, so maps and charts load only where they are used. */
const page = (load: () => Promise<Record<string, unknown>>, name: string) =>
  lazy(async () => ({ default: (await load())[name] as React.ComponentType<any> }));

const LoginPage = page(() => import("./pages/auth/LoginPage"), "LoginPage");
const RegisterPage = page(() => import("./pages/auth/RegisterPage"), "RegisterPage");
const ForgotPasswordPage = page(() => import("./pages/auth/ForgotPasswordPage"), "ForgotPasswordPage");
const ResetPasswordPage = page(() => import("./pages/auth/ResetPasswordPage"), "ResetPasswordPage");
const EmailLinkPage = page(() => import("./pages/auth/EmailLinkPage"), "EmailLinkPage");
const CitizenDashboard = page(() => import("./pages/citizen/CitizenDashboard"), "CitizenDashboard");
const ComplaintsPage = page(() => import("./pages/ComplaintsPage"), "ComplaintsPage");
const NewComplaintPage = page(() => import("./pages/citizen/NewComplaintPage"), "NewComplaintPage");
const ComplaintDetailPage = page(() => import("./pages/ComplaintDetailPage"), "ComplaintDetailPage");
const NotificationsPage = page(() => import("./pages/NotificationsPage"), "NotificationsPage");
const ProfilePage = page(() => import("./pages/ProfilePage"), "ProfilePage");
const OfficerDashboard = page(() => import("./pages/officer/OfficerDashboard"), "OfficerDashboard");
const HeadDashboard = page(() => import("./pages/head/HeadDashboard"), "HeadDashboard");
const EscalationsPage = page(() => import("./pages/EscalationsPage"), "EscalationsPage");
const AnalyticsPage = page(() => import("./pages/AnalyticsPage"), "AnalyticsPage");
const EquityPage = page(() => import("./pages/EquityPage"), "EquityPage");
const AdminDashboard = page(() => import("./pages/admin/AdminDashboard"), "AdminDashboard");
const UsersPage = page(() => import("./pages/admin/UsersPage"), "UsersPage");
const DepartmentsPage = page(() => import("./pages/admin/DepartmentsPage"), "DepartmentsPage");
const SettingsPage = page(() => import("./pages/admin/SettingsPage"), "SettingsPage");
const AuditLogsPage = page(() => import("./pages/admin/AuditLogsPage"), "AuditLogsPage");

const Home: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) return null;
  return user ? <Navigate to={ROLE_HOME[user.role]} replace /> : <LandingPage />;
};

const only = (role: UserRole, el: React.ReactNode) => <ProtectedRoute roles={[role]}>{el}</ProtectedRoute>;

const App: React.FC = () => (
  <BrowserRouter>
    <Suspense fallback={null}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/confirm-email" element={<EmailLinkPage kind="confirm" />} />
        <Route path="/stop-emails" element={<EmailLinkPage kind="stop" />} />

        <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/complaints/:id" element={<ComplaintDetailPage />} />

          <Route path="/dashboard" element={only("CITIZEN", <CitizenDashboard />)} />
          <Route path="/complaints" element={only("CITIZEN", <ComplaintsPage />)} />
          <Route path="/complaints/new" element={only("CITIZEN", <NewComplaintPage />)} />

          <Route path="/officer/dashboard" element={only("OFFICER", <OfficerDashboard />)} />
          <Route path="/officer/complaints" element={only("OFFICER", <ComplaintsPage />)} />
          <Route path="/officer/complaints/:id" element={only("OFFICER", <ComplaintDetailPage />)} />

          <Route path="/head/dashboard" element={only("DEPARTMENT_HEAD", <HeadDashboard />)} />
          <Route path="/head/complaints" element={only("DEPARTMENT_HEAD", <ComplaintsPage />)} />
          <Route path="/head/escalations" element={only("DEPARTMENT_HEAD", <EscalationsPage />)} />
          <Route path="/head/analytics" element={only("DEPARTMENT_HEAD", <AnalyticsPage />)} />
          <Route path="/head/equity" element={only("DEPARTMENT_HEAD", <EquityPage />)} />

          <Route path="/admin/dashboard" element={only("ADMIN", <AdminDashboard />)} />
          <Route path="/admin/complaints" element={only("ADMIN", <ComplaintsPage />)} />
          <Route path="/admin/escalations" element={only("ADMIN", <EscalationsPage />)} />
          <Route path="/admin/analytics" element={only("ADMIN", <AnalyticsPage />)} />
          <Route path="/admin/equity" element={only("ADMIN", <EquityPage />)} />
          <Route path="/admin/users" element={only("ADMIN", <UsersPage />)} />
          <Route path="/admin/departments" element={only("ADMIN", <DepartmentsPage />)} />
          <Route path="/admin/settings" element={only("ADMIN", <SettingsPage />)} />
          <Route path="/admin/audit-logs" element={only("ADMIN", <AuditLogsPage />)} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  </BrowserRouter>
);

export default App;
