import {
  Navigate,
  Outlet,
  useSearchParams,
} from "react-router-dom";

import { useAuth } from "../contexts/AuthContext";

export default function GuestRoute() {
  const { isAuthenticated, loading } = useAuth();
  const [searchParams] = useSearchParams();

  const isInvitationFlow = Boolean(
    searchParams.get("invitation_token"),
  );

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Restoring your session...</p>
      </div>
    );
  }

  if (isAuthenticated && !isInvitationFlow) {
    return <Navigate to="/companies" replace />;
  }

  return <Outlet />;
}