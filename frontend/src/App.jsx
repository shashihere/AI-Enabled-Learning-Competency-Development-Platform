import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import PortalLayout from "./layouts/PortalLayout";
import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import EmployeeDashboardPage from "./pages/employee/EmployeeDashboardPage";
import CompetenciesPage from "./pages/employee/CompetenciesPage";
import RecommendationsPage from "./pages/employee/RecommendationsPage";
import IGOTCatalogPage from "./pages/employee/IGOTCatalogPage";
import ProfilePage from "./pages/employee/ProfilePage";
import NotificationsPage from "./pages/employee/NotificationsPage";
import AssessmentsListPage from "./pages/assessments/AssessmentsListPage";
import TakeAssessmentPage from "./pages/assessments/TakeAssessmentPage";
import AssessmentResultsPage from "./pages/assessments/AssessmentResultsPage";
import AdminDashboardPage from "./pages/admin/AdminDashboardPage";
import DocumentsPage from "./pages/admin/DocumentsPage";
import AIGeneratorPage from "./pages/admin/AIGeneratorPage";
import QuestionBankPage from "./pages/admin/QuestionBankPage";
import AssessmentBuilderPage from "./pages/admin/AssessmentBuilderPage";
import VerificationsPage from "./pages/admin/VerificationsPage";
import OrgManagementPage from "./pages/admin/OrgManagementPage";

function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-8 text-sm text-slate-500">Loading session...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

function AppRoutes() {
  const { user } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/dashboard" replace /> : <LoginPage />} />
      <Route path="/register" element={user ? <Navigate to="/dashboard" replace /> : <RegisterPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <PortalLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<EmployeeDashboardPage />} />
        <Route path="competencies" element={<CompetenciesPage />} />
        <Route path="recommendations" element={<RecommendationsPage />} />
        <Route path="igot" element={<IGOTCatalogPage />} />
        <Route path="assessments" element={<AssessmentsListPage />} />
        <Route path="assessments/:id/take" element={<TakeAssessmentPage />} />
        <Route path="assessments/:id/results" element={<AssessmentResultsPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="notifications" element={<NotificationsPage />} />

        {/* Admin Routes */}
        <Route
          path="admin/dashboard"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <AdminDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin/documents"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <DocumentsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin/ai-generator"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <AIGeneratorPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin/question-bank"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <QuestionBankPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin/assessments"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <AssessmentBuilderPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin/verifications"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <VerificationsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin/management"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <OrgManagementPage />
            </ProtectedRoute>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
