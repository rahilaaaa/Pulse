import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../contexts/AuthContext";

import "./PlatformAdminLayout.css";

export default function PlatformAdminLayout() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch {
      // AuthContext handles local authentication cleanup.
    }
  };

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.email ||
    "Platform Administrator";

  return (
    <div className="pa-shell">
      <aside className="pa-sidebar">
        <div className="pa-brand">
          <div className="pa-brand-mark">P</div>

          <div>
            <strong>Pulse</strong>
            <small>Platform Console</small>
          </div>
        </div>

        <div className="pa-workspace">
          <span>ADMINISTRATION</span>
          <strong>Platform Admin</strong>
        </div>

        <nav className="pa-navigation">
          <span className="pa-nav-label">WORKSPACE</span>

          <NavLink
            to="/platform-admin/overview"
            className={({ isActive }) =>
              `pa-nav-link ${isActive ? "active" : ""}`
            }
          >
            <span className="pa-nav-icon">▦</span>
            Overview
          </NavLink>

          <NavLink
            to="/platform-admin/companies"
            className={({ isActive }) =>
              `pa-nav-link ${isActive ? "active" : ""}`
            }
          >
            <span className="pa-nav-icon">▤</span>
            Companies
          </NavLink>

          <NavLink
            to="/platform-admin/modules"
            className={({ isActive }) =>
              `pa-nav-link ${isActive ? "active" : ""}`
            }
          >
            <span className="pa-nav-icon">▧</span>
            Modules
          </NavLink>




          <NavLink
            to="/platform-admin/billing"
            className={({ isActive }) =>
              `pa-nav-link ${isActive ? "active" : ""}`
            }
          >
            <span className="pa-nav-icon">₹</span>
            Billing &amp; Subscriptions
          </NavLink>
        </nav>

        

        <div className="pa-sidebar-bottom">
          <div className="pa-user">
            <div className="pa-avatar">
              {displayName.charAt(0).toUpperCase()}
            </div>

            <div className="pa-user-details">
              <strong>{displayName}</strong>
              <small>{user?.email}</small>
            </div>
          </div>

          <button
            type="button"
            className="pa-logout"
            onClick={handleLogout}
          >
            Sign out
          </button>
        </div>
      </aside>

      <main className="pa-main">
        <header className="pa-topbar">
          <span>Platform Administration</span>
          <span className="pa-topbar-user">{user?.email}</span>
        </header>

        <div className="pa-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}