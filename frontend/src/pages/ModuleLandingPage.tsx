
import { useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";

import { getCompanyModules } from "../api/companyModules";
import { useAuth } from "../contexts/AuthContext";

import type { CompanyModule } from "../types/companyModules";

function formatModuleName(moduleKey: string): string {
  return moduleKey
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

const descriptions: Record<string, string> = {
  hrms: "Manage employees, attendance, leave and HR operations.",
  project_management: "Manage projects, tasks and team activities.",
};

export default function ModuleLandingPage() {
  const { moduleKey } = useParams<{ moduleKey: string }>();
  const { activeCompany } = useAuth();

  const [modules, setModules] = useState<CompanyModule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;

    setModules([]);
    setLoading(true);
    setError(false);

    getCompanyModules()
      .then((result) => {
        if (active) {
          setModules(result);
        }
      })
      .catch(() => {
        if (active) {
          setError(true);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [activeCompany?.id]);

  if (loading) {
    return (
      <div className="page-loading">
        <span className="spinner" />
        <p>Loading module...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="message error-message" role="alert">
        Unable to verify module access. Please try again.
      </div>
    );
  }

  const module = modules.find(
    (item) =>
      item.module_key === moduleKey &&
      item.status === "installed" &&
      item.is_enabled,
  );

  if (!module) {
    return <Navigate to="/dashboard" replace />;
  }

  const name = formatModuleName(module.module_key);

  return (
    <section className="dashboard-page">
      <div className="page-heading dashboard-heading">
        <div>
          <span className="modules-eyebrow">
            WORKSPACE MODULE
          </span>

          <h1>{name}</h1>

          <p>
            {descriptions[module.module_key] ??
              `Welcome to the ${name} workspace.`}
          </p>
        </div>
      </div>

      <div className="dashboard-card">
        <div className="dashboard-section-heading">
          <div>
            <h2>{name} overview</h2>

            <p>
              This module is installed and enabled for{" "}
              {activeCompany?.name || "your company"}.
            </p>
          </div>

          <span className="dashboard-module-status">
            Active
          </span>
        </div>

        <p>
          The module landing page is ready. Its dedicated
          management features can be added here.
        </p>

        <Link to="/modules">
          Manage modules
        </Link>
      </div>
    </section>
  );
}
