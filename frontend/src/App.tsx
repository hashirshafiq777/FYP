import { lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import AuthGate from "./auth/AuthGate";
import ProtectedRoute from "./auth/ProtectedRoute";
import PublicOnlyRoute from "./auth/PublicOnlyRoute";
import { useAuth } from "./auth/useAuth";
import AdminLoginPage from "./features/admin/AdminLoginPage";
import AdminRoute from "./features/admin/AdminRoute";
import AppShell from "./layouts/AppShell";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";
import SignUp from "./pages/SignUp";

// The signed-in sections are split into their own bundles, so the first paint
// (the login page) does not download the chat, the documents page and the
// agreement editor. AppShell shows a placeholder while a section's code loads.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Documents = lazy(() => import("./pages/Documents"));
const Chat = lazy(() => import("./pages/Chat"));
const History = lazy(() => import("./pages/History"));
const Premium = lazy(() => import("./pages/Premium"));
const AdminPanelPage = lazy(() => import("./features/admin/AdminPanelPage"));
const AgreementsPage = lazy(() => import("./features/agreements/AgreementsPage"));
const AgreementEditorPage = lazy(() => import("./features/agreements/AgreementEditorPage"));

/** `/` goes wherever the visitor belongs. */
function RootRedirect() {
  const { isAuthenticated } = useAuth();
  return <Navigate to={isAuthenticated ? "/dashboard" : "/login"} replace />;
}

export default function App() {
  return (
    <AuthGate>
      <Routes>
        <Route path="/" element={<RootRedirect />} />

        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<SignUp />} />
        </Route>

        <Route element={<ProtectedRoute />}>
          <Route element={<AppShell />}>
            <Route path="/dashboard" element={<Dashboard />} />
            {/* Optional segment for the same reason as chat: selecting a document does not remount. */}
            <Route path="/documents/:documentId?" element={<Documents />} />
            {/* One route with an optional segment, so opening a thread does not remount the page. */}
            <Route path="/chat/:conversationId?" element={<Chat />} />
            {/* Agreement generator: see specs/agreement-generator/. */}
            <Route path="/agreements" element={<AgreementsPage />} />
            <Route path="/agreements/new/:templateId" element={<AgreementEditorPage />} />
            <Route path="/agreements/:agreementId" element={<AgreementEditorPage />} />
            <Route path="/history" element={<History />} />
            <Route path="/premium" element={<Premium />} />
          </Route>
        </Route>

        {/* Administrators have their own sign-in page and their own area. */}
        <Route path="/admin/login" element={<AdminLoginPage />} />
        <Route element={<AdminRoute />}>
          <Route element={<AppShell />}>
            <Route path="/admin" element={<AdminPanelPage />} />
          </Route>
        </Route>

        <Route path="*" element={<NotFound />} />
      </Routes>
    </AuthGate>
  );
}
