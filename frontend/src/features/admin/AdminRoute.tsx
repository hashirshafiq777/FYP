import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";

/**
 * Gate for the admin panel.
 *
 * Signed out: to the admin login. Signed in but not an admin: to their own
 * dashboard. This only decides what to show; the server checks the role again
 * on every admin request.
 */
export default function AdminRoute() {
  const { user, isAuthenticated } = useAuth();
  if (!isAuthenticated) return <Navigate to="/admin/login" replace />;
  if (user?.role !== "admin") return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}
