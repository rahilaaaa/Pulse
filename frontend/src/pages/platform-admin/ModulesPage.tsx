
import { useEffect, useState } from "react";
import {
  getPlatformAdminModules,
  getPlatformAdminModuleCompanies,
} from "../../api/platformAdmin";
import type {
  PaginatedResponse,
  PlatformAdminModule,
  PlatformAdminModuleCompany,
} from "../../types/platformAdmin";
import "./PlatformAdminPages.css";

const PAGE_SIZE = 20;

export default function ModulesPage() {
  const [modules, setModules] = useState<PlatformAdminModule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedModule, setExpandedModule] = useState<string | null>(null);

  const [companyData, setCompanyData] = useState<
    Record<string, PaginatedResponse<PlatformAdminModuleCompany>>
  >({});
  const [companyPages, setCompanyPages] = useState<Record<string, number>>({});
  const [companyLoading, setCompanyLoading] = useState<string | null>(null);
  const [companyErrors, setCompanyErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    let active = true;

    getPlatformAdminModules()
      .then((result) => {
        if (active) setModules(result);
      })
      .catch(() => {
        if (active) setError("Unable to load registered modules.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function loadModuleCompanies(moduleKey: string, page = 1) {
    setCompanyLoading(moduleKey);
    setCompanyErrors((current) => ({ ...current, [moduleKey]: "" }));

    try {
      const result = await getPlatformAdminModuleCompanies(
        moduleKey,
        page,
        PAGE_SIZE,
      );

      setCompanyData((current) => ({
        ...current,
        [moduleKey]: result,
      }));

      setCompanyPages((current) => ({
        ...current,
        [moduleKey]: page,
      }));
    } catch {
      setCompanyErrors((current) => ({
        ...current,
        [moduleKey]: "Unable to load installed companies.",
      }));
    } finally {
      setCompanyLoading(null);
    }
  }

  async function toggleModule(moduleKey: string) {
    if (expandedModule === moduleKey) {
      setExpandedModule(null);
      return;
    }

    setExpandedModule(moduleKey);

    if (!companyData[moduleKey]) {
      await loadModuleCompanies(moduleKey);
    }
  }

  if (loading) {
    return <div className="pa-state">Loading registered modules...</div>;
  }

  if (error) {
    return <div className="pa-alert pa-alert-error">{error}</div>;
  }

  return (
    <div className="pa-page">
      <div className="pa-page-heading">
        <div>
          <span className="pa-eyebrow">PLATFORM MANAGEMENT</span>
          <h1>Modules</h1>
          <p>View registered modules and their company installations.</p>
        </div>
        <div className="pa-heading-count">
          <strong>{modules.length}</strong>
          <span>Registered modules</span>
        </div>
      </div>

      {!modules.length ? (
        <div className="pa-panel pa-empty">
          <h3>No registered modules</h3>
          <p>There are currently no modules registered in the platform.</p>
        </div>
      ) : (
        <div className="pa-module-list">
          {modules.map((module) => {
            const expanded = expandedModule === module.key;
            const companies = companyData[module.key];
            const page = companyPages[module.key] ?? 1;

            return (
              <section className="pa-panel pa-module-card" key={module.key}>
                <div className="pa-module-header">
                  <div className="pa-module-info">
                    <div className="pa-module-icon">
                      {module.name.charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <h2>{module.name}</h2>
                      <p>{module.description || "No description available."}</p>
                      <span className="pa-module-key">
                        {module.key} · Version {module.version}
                      </span>
                    </div>
                  </div>

                  <button
                    className="pa-button pa-button-secondary"
                    onClick={() => void toggleModule(module.key)}
                  >
                    {expanded ? "Hide companies" : "View companies"}
                  </button>
                </div>

                <div className="pa-module-stats">
                  <div>
                    <span>Installed companies</span>
                    <strong>{module.installed_companies}</strong>
                  </div>
                  <div>
                    <span>Uninstalled companies</span>
                    <strong>{module.uninstalled_companies}</strong>
                  </div>
                </div>

                {expanded && (
                  <div className="pa-module-companies">
                    <div className="pa-section-heading">
                      <div>
                        <h3>Installed companies</h3>
                        <p>Companies currently using this module.</p>
                      </div>
                    </div>

                    {companyLoading === module.key ? (
                      <div className="pa-state">Loading companies...</div>
                    ) : companyErrors[module.key] ? (
                      <div className="pa-alert pa-alert-error">
                        {companyErrors[module.key]}
                        <button
                          className="pa-text-button"
                          onClick={() => void loadModuleCompanies(module.key, page)}
                        >
                          Retry
                        </button>
                      </div>
                    ) : !companies?.results.length ? (
                      <div className="pa-empty">
                        No companies have this module installed.
                      </div>
                    ) : (
                      <>
                        <div className="pa-table-wrapper">
                          <table className="pa-table">
                            <thead>
                              <tr>
                                <th>Company</th>
                                <th>Industry</th>
                                <th>Business email</th>
                                <th>Company status</th>
                                <th>Installation date</th>
                              </tr>
                            </thead>
                            <tbody>
                              {companies.results.map((company) => (
                                <tr key={company.company_id}>
                                  <td>
                                    <strong>{company.company_name}</strong>
                                  </td>
                                  <td>{company.industry || "—"}</td>
                                  <td>{company.business_email || "—"}</td>
                                  <td>
                                    <span className={`pa-status pa-status-${company.company_status}`}>
                                      {company.company_status}
                                    </span>
                                  </td>
                                  <td>
                                    {company.installed_at
                                      ? new Date(company.installed_at).toLocaleDateString()
                                      : "—"}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>

                        <div className="pa-pagination">
                          <span>
                            {companies.count} installed companies
                          </span>
                          <div className="pa-pagination-actions">
                            <button
                              className="pa-button pa-button-secondary"
                              disabled={!companies.previous || companyLoading === module.key}
                              onClick={() => void loadModuleCompanies(module.key, page - 1)}
                            >
                              Previous
                            </button>
                            <span>Page {page}</span>
                            <button
                              className="pa-button pa-button-secondary"
                              disabled={!companies.next || companyLoading === module.key}
                              onClick={() => void loadModuleCompanies(module.key, page + 1)}
                            >
                              Next
                            </button>
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}