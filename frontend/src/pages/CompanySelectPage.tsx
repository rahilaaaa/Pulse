
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../contexts/AuthContext";

export default function CompanySelectPage() {
  const navigate = useNavigate();

  const {
    companies,
    loadCompanies,
    chooseCompany,
    refreshOnboardingStatus,
    logout,
  } = useAuth();

  const [loading, setLoading] = useState(true);
  const [selectingId, setSelectingId] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;

    const initialize = async () => {
      try {
        const memberships = await loadCompanies();

        if (!mounted) return;

        // No active memberships: the user can start company setup.
        if (memberships.length === 0) {
          navigate("/company-setup", { replace: true });
          return;
        }

        // Automatically open only one active company.
        if (memberships.length === 1) {
          const membership = memberships[0];

          if (membership.company_status === "active") {
            await openCompany(membership.company);
          }
        }
      } catch {
        if (mounted) {
          setError("Unable to load your companies. Please try again.");
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    };

    const openCompany = async (companyId: number) => {
      await chooseCompany(companyId);

      const onboarding = await refreshOnboardingStatus();

      if (!mounted) return;

      navigate(
        onboarding.step === "module_selection" ||
          onboarding.step === "company_onboarding_incomplete"
          ? "/onboarding/modules"
          : onboarding.step === "dashboard"
            ? "/dashboard"
            : "/companies",
        { replace: true },
      );
    };

    void initialize();

    return () => {
      mounted = false;
    };
  }, [loadCompanies, chooseCompany, refreshOnboardingStatus, navigate]);

  const handleSelect = async (companyId: number) => {
    setError("");
    setSelectingId(companyId);

    try {
      await chooseCompany(companyId);

      const onboarding = await refreshOnboardingStatus();

      navigate(
        onboarding.step === "module_selection" ||
          onboarding.step === "company_onboarding_incomplete"
          ? "/onboarding/modules"
          : onboarding.step === "dashboard"
            ? "/dashboard"
            : "/companies",
        { replace: true },
      );
    } catch {
      setError(
        "Unable to open this company. It may be suspended or unavailable. Please refresh and try again.",
      );
    } finally {
      setSelectingId(null);
    }
  };

  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch {
      setError("Unable to sign out. Please try again.");
    }
  };

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Loading your companies...</p>
      </div>
    );
  }

  const suspendedCompanies = companies.filter(
    (company) => company.company_status === "suspended",
  );

  const activeCompanies = companies.filter(
    (company) => company.company_status === "active",
  );

  const pendingCompanies = companies.filter(
    (company) => company.company_status === "pending",
  );

  // Dedicated suspended screen when no active company is available.
  if (activeCompanies.length === 0 && suspendedCompanies.length > 0) {
    return (
      <main className="company-suspended-page">
        <section className="company-suspended-card">
          <div className="company-suspended-icon">
            <span>!</span>
          </div>

          <span className="company-suspended-eyebrow">
            COMPANY ACCESS RESTRICTED
          </span>

          <h1>Company access suspended</h1>

          <p className="company-suspended-description">
            Your company's access to Pulse has temporarily been suspended.
            You cannot access its workspace or services at this time.
          </p>

          <div className="company-suspended-details">
            <span>Company</span>
            <strong>{suspendedCompanies[0].company_name}</strong>

            <span>Account status</span>
            <span className="company-suspended-status">
              Suspended
            </span>
          </div>

          <div className="company-suspended-information">
            <strong>What happens next?</strong>
            <p>
              Your company information and existing data remain preserved.
              Contact your platform administrator for assistance.
              Access will be restored when the company is reactivated.
            </p>
          </div>

          <button
            type="button"
            className="company-suspended-signout"
            onClick={handleLogout}
          >
            Sign out
          </button>
        </section>
      </main>
    );
  }

  return (
    <main className="company-selection-page">
      <section className="company-selection-card">
        <div className="brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        <div className="company-selection-heading">
          <h1>Select your workspace</h1>
          <p>Choose an active company to continue to your workspace.</p>
        </div>

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}

        <div className="company-list">
          {companies.map((company) => {
            const suspended =
              company.company_status === "suspended";

            const pending =
              company.company_status === "pending";

            const disabled =
              suspended || pending || selectingId !== null;

            return (
              <button
                key={company.id}
                type="button"
                className={`company-option ${
                  disabled ? "company-option-disabled" : ""
                }`}
                onClick={() => {
                  if (!disabled) {
                    void handleSelect(company.company);
                  }
                }}
                disabled={disabled}
              >
                <span className="company-option-info">
                  <strong>{company.company_name}</strong>
                  <small>
                    {company.company_industry} · {company.role}
                  </small>
                </span>

                {selectingId === company.company ? (
                  <span>Opening...</span>
                ) : suspended ? (
                  <span className="company-status-suspended">
                    Suspended
                  </span>
                ) : pending ? (
                  <span className="company-status-pending">
                    Pending
                  </span>
                ) : (
                  <span className="company-status-active">
                    Open workspace →
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {suspendedCompanies.length > 0 && activeCompanies.length > 0 && (
          <p className="company-selection-note">
            {suspendedCompanies.length} company access restriction(s).
            You can continue using your active workspace.
          </p>
        )}

        {pendingCompanies.length > 0 && (
          <p className="company-selection-note">
            Some company memberships are awaiting activation.
          </p>
        )}

        <button
          type="button"
          className="company-selection-signout"
          onClick={handleLogout}
        >
          Sign out
        </button>
      </section>
    </main>
  );
}
