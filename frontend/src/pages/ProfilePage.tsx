
import { useAuth } from "../contexts/AuthContext";

export default function ProfilePage() {
  const { user, activeCompany } = useAuth();

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.email ||
    "User";

  const initials = displayName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  const roleLabels: Record<string, string> = {
    owner: "Company Owner",
    admin: "Company Admin",
    member: "Member",
  };

  const roleName = activeCompany?.role
    ? roleLabels[activeCompany.role] || "Member"
    : "Company Member";

  const emailVerified = user?.email_verified === true;

  return (
    <section className="profile-page">
      {/* Page heading */}
      <div className="page-heading profile-page-heading">
        <div>
          <span className="profile-eyebrow">
            ACCOUNT SETTINGS
          </span>

          <h1>My Profile</h1>

          <p>
            Manage and view your personal account information.
          </p>
        </div>
      </div>

      {/* Profile overview */}
      <div className="profile-overview">
        <div className="profile-overview-main">
          <div className="profile-large-avatar" aria-hidden="true">
            {initials || "U"}
          </div>

          <div className="profile-overview-details">
            <h2>{displayName}</h2>

            <p>{user?.email || "No email available"}</p>

            <div className="profile-overview-badges">
              <span className="profile-role-badge">
                {roleName}
              </span>

              <span
                className={`profile-verification-badge ${
                  emailVerified ? "verified" : "unverified"
                }`}
              >
                <span className="profile-status-dot" />

                {emailVerified
                  ? "Email verified"
                  : "Email not verified"}
              </span>
            </div>
          </div>
        </div>

        <div className="profile-overview-label">
          <span className="profile-status-dot active" />
          Account information
        </div>
      </div>

      {/* Information cards */}
      <div className="profile-sections">
        {/* Personal information */}
        <article className="profile-section-card">
          <div className="profile-section-heading">
            <div className="profile-section-icon">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <circle cx="12" cy="8" r="3.5" />
                <path d="M5 20c.5-3.5 3.2-5.5 7-5.5s6.5 2 7 5.5" />
              </svg>
            </div>

            <div>
              <h3>Personal information</h3>
              <p>Your personal account details.</p>
            </div>
          </div>

          <div className="profile-information-grid">
            <div className="profile-information-item">
              <span>First name</span>
              <strong>
                {user?.first_name || "Not provided"}
              </strong>
            </div>

            <div className="profile-information-item">
              <span>Last name</span>
              <strong>
                {user?.last_name || "Not provided"}
              </strong>
            </div>

            <div className="profile-information-item">
              <span>Email address</span>
              <strong className="profile-break-text">
                {user?.email || "Not available"}
              </strong>
            </div>

            <div className="profile-information-item">
              <span>Email verification</span>
              <strong
                className={
                  emailVerified
                    ? "profile-text-success"
                    : "profile-text-warning"
                }
              >
                {emailVerified ? "Verified" : "Not verified"}
              </strong>
            </div>
          </div>
        </article>

        {/* Company information */}
        <article className="profile-section-card">
          <div className="profile-section-heading">
            <div className="profile-section-icon">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <rect x="3" y="4" width="18" height="16" rx="2" />
                <path d="M9 20V9h6v11M7 8h.01M17 8h.01M7 12h.01M17 12h.01" />
              </svg>
            </div>

            <div>
              <h3>Company information</h3>
              <p>
                Your current workspace and membership details.
              </p>
            </div>
          </div>

          <div className="profile-information-grid">
            <div className="profile-information-item">
              <span>Company name</span>
              <strong>
                {activeCompany?.name || "No company selected"}
              </strong>
            </div>

            <div className="profile-information-item">
              <span>Your role</span>
              <strong>{roleName}</strong>
            </div>

            <div className="profile-information-item">
              <span>Workspace</span>
              <strong>
                {activeCompany
                  ? "Active workspace"
                  : "No active workspace"}
              </strong>
            </div>
          </div>
        </article>
      </div>

      {/* Information note */}
      <div className="profile-information-note">
        <span className="profile-note-icon">i</span>

        <p>
          Your profile displays the account and company information
          associated with your current session.
        </p>
      </div>
    </section>
  );
}
