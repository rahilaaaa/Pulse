
import { Navigate, Route, Routes } from "react-router-dom";

import ProtectedPermissionRoute from "./routes/ProtectedPermissionRoute";
import ProtectedRoute from "./routes/ProtectedRoute";
import ProtectedPlatformAdminRoute from "./routes/ProtectedPlatformAdminRoute";
import GuestRoute from "./routes/GuestRoute";

import AcceptInvitationPage from "./pages/AcceptInvitationPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import VerifyEmailPage from "./pages/VerifyEmailPage";
import RegistrationSuccessPage from "./pages/RegistrationSuccessPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";

import DashboardLayout from "./layouts/DashboardLayout";
import PlatformAdminLayout from "./layouts/PlatformAdminLayout";
import OnboardingLayout from "./layouts/OnboardingLayout";

import DashboardPage from "./pages/DashboardPage";
import CompanySelectPage from "./pages/CompanySelectPage";
import CompanySetupPage from "./pages/CompanySetupPage";
import ModuleSelectionPage from "./pages/WorkspaceSetupPage";
import ModulesPage from "./pages/ModulesPage";
import ModuleLandingPage from "./pages/ModuleLandingPage";
import RolesPage from "./pages/RolesPage";
import UsersPage from "./pages/UsersPage";
import CompanyDetailsPage from "./pages/CompanyDetailsPage";
import ProfilePage from "./pages/ProfilePage";
import BillingPage from "./pages/platform-admin/BillingPage";
// Platform Admin pages
import OverviewPage from "./pages/platform-admin/OverviewPage";
import CompaniesPage from "./pages/platform-admin/CompaniesPage";
import CompanyDetailPage from "./pages/platform-admin/CompanyDetailPage";
import PlatformAdminModulesPage from "./pages/platform-admin/ModulesPage";

import "./App.css";

export default function App() {
  return (
    <Routes>
      {/* Guest-only routes */}
      <Route element={<GuestRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Route>

      {/* Public routes - email links */}
      <Route
        path="/accept-invitation"
        element={<AcceptInvitationPage />}
      />

      <Route
        path="/registration-success"
        element={<RegistrationSuccessPage />}
      />

      <Route
        path="/verify-email"
        element={<VerifyEmailPage />}
      />

      <Route
        path="/reset-password"
        element={<ResetPasswordPage />}
      />

      {/* All authenticated routes */}
      <Route element={<ProtectedRoute />}>
        {/* Company selection */}
        <Route
          path="/companies"
          element={<CompanySelectPage />}
        />

        {/* Company onboarding */}
        <Route element={<OnboardingLayout />}>
          <Route
            path="/company-setup"
            element={<CompanySetupPage />}
          />

          <Route
            path="/workspace-setup"
            element={<ModuleSelectionPage />}
          />
        </Route>

        {/* Platform Admin workspace */}
        <Route element={<ProtectedPlatformAdminRoute />}>
          <Route element={<PlatformAdminLayout />}>
            <Route
              path="/platform-admin"
              element={
                <Navigate
                  to="/platform-admin/overview"
                  replace
                />
              }
            />

            <Route
              path="/platform-admin/overview"
              element={<OverviewPage />}
            />

            <Route
              path="/platform-admin/companies"
              element={<CompaniesPage />}
            />

            <Route
              path="/platform-admin/companies/:id"
              element={<CompanyDetailPage />}
            />

            <Route
              path="/platform-admin/modules"
              element={<PlatformAdminModulesPage />}
            />


            <Route
              path="/platform-admin/billing"
              element={<BillingPage />}
            />
          </Route>
        </Route>

        {/* Company workspace */}
        <Route element={<DashboardLayout />}>
          {/* Dashboard */}
          <Route
            element={
              <ProtectedPermissionRoute permission="dashboard.view" />
            }
          >
            <Route
              path="/dashboard"
              element={<DashboardPage />}
            />
          </Route>

          {/* Module management */}
          <Route
            element={
              <ProtectedPermissionRoute permission="modules.view" />
            }
          >
            <Route
              path="/modules"
              element={<ModulesPage />}
            />
          </Route>

          {/* Roles and permissions */}
          <Route
            element={
              <ProtectedPermissionRoute permission="roles.view" />
            }
          >
            <Route
              path="/roles"
              element={<RolesPage />}
            />
          </Route>

          {/* User management */}
          <Route
            element={
              <ProtectedPermissionRoute permission="users.view" />
            }
          >
            <Route
              path="/users"
              element={<UsersPage />}
            />
          </Route>

          {/* Company details */}
          <Route
            path="/company-details"
            element={<CompanyDetailsPage />}
          />

          {/* User profile */}
          <Route
            path="/profile"
            element={<ProfilePage />}
          />

          {/* Dynamic module landing page */}
          <Route
            path="/workspace-modules/:moduleKey"
            element={<ModuleLandingPage />}
          />
        </Route>
      </Route>

      {/* Default routes */}
      <Route
        path="/"
        element={<Navigate to="/dashboard" replace />}
      />

      <Route
        path="*"
        element={<Navigate to="/" replace />}
      />
    </Routes>
  );
}
