
import { useState } from "react";
import { Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import "./OnboardingLayout.css";

export default function OnboardingLayout() {
  const navigate = useNavigate();
  const { logout } = useAuth();

  const [showLogoutModal, setShowLogoutModal] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const handleLogout = async () => {
    if (loggingOut) return;

    setLoggingOut(true);

    try {
      await logout();
    } catch {
      // AuthContext clears local authentication state.
    } finally {
      navigate("/login", { replace: true });
    }
  };

  return (
    <div className="onboarding-layout">
      <header className="onboarding-header">

        <button
          type="button"
          className="onboarding-signout"
          onClick={() => setShowLogoutModal(true)}
          disabled={loggingOut}
        >
          Sign out
        </button>
      </header>

      <main className="onboarding-content">
        <Outlet />
      </main>

      {showLogoutModal && (
        <div
          className="logout-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !loggingOut) {
              setShowLogoutModal(false);
            }
          }}
        >
          <div
            className="logout-modal"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="logout-modal-title"
            aria-describedby="logout-modal-description"
          >
            <div className="logout-modal-header">
              <h2 id="logout-modal-title">Sign out</h2>

              <button
                type="button"
                className="logout-modal-close"
                aria-label="Close"
                disabled={loggingOut}
                onClick={() => setShowLogoutModal(false)}
              >
                &times;
              </button>
            </div>

            <p id="logout-modal-description">
              Are you sure you want to sign out of your account?
            </p>

            <div className="logout-modal-actions">
              <button
                type="button"
                className="logout-cancel-button"
                disabled={loggingOut}
                onClick={() => setShowLogoutModal(false)}
              >
                Cancel
              </button>

              <button
                type="button"
                className="logout-confirm-button"
                disabled={loggingOut}
                onClick={() => void handleLogout()}
              >
                {loggingOut ? "Signing out..." : "Sign out"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
