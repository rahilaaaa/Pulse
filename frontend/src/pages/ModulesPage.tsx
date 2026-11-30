
import { useCallback, useEffect, useMemo, useState } from "react";

import {
  getAvailableModules,
  installCompanyModule,
  enableCompanyModule,
  disableCompanyModule,
} from "../api/companyModules";

import { useAuth } from "../contexts/AuthContext";

import type {
  AvailableModule,
  ModuleKey,
  ModuleLifecycleStatus,
} from "../types/companyModules";

type StatusFilter = "all" | ModuleLifecycleStatus;

type ModuleAction = "install" | "enable" | "disable";

const STATUS_OPTIONS: {
  value: StatusFilter;
  label: string;
}[] = [
  { value: "all", label: "All modules" },
  { value: "available", label: "Available" },
  { value: "coming_soon", label: "Coming soon" },
  { value: "maintenance", label: "Maintenance" },
  { value: "disabled", label: "Disabled" },
  { value: "retired", label: "Retired" },
];

function formatStatus(status: ModuleLifecycleStatus): string {
  return status.replaceAll("_", " ");
}

function getStatusDescription(status: ModuleLifecycleStatus): string {
  switch (status) {
    case "available":
      return "Available for installation.";

    case "coming_soon":
      return "This module will be available in a future release.";

    case "disabled":
      return "New installations are currently disabled.";

    case "maintenance":
      return "New installations are temporarily unavailable.";

    case "retired":
      return "This module is no longer available for new installations.";

    default:
      return "Installation is currently unavailable.";
  }
}

function getStatusClass(status: ModuleLifecycleStatus): string {
  return `module-lifecycle-${status}`;
}

export default function ModulesPage() {
  const { activeCompany } = useAuth();

  const [modules, setModules] = useState<AvailableModule[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] =
    useState<StatusFilter>("all");

  const [processingModule, setProcessingModule] =
    useState<ModuleKey | null>(null);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadModules = useCallback(async () => {
    const result = await getAvailableModules();
    setModules(result);
  }, []);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setModules([]);
    setError("");
    setSuccess("");

    getAvailableModules()
      .then((result) => {
        if (active) {
          setModules(result);
        }
      })
      .catch(() => {
        if (active) {
          setError("Unable to load modules. Please try again.");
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

  const statistics = useMemo(() => ({
    total: modules.length,

    available: modules.filter(
      (module) => module.status === "available",
    ).length,

    installed: modules.filter(
      (module) => module.installation_status === "installed",
    ).length,

    enabled: modules.filter(
      (module) => module.is_enabled,
    ).length,

    unavailable: modules.filter(
      (module) => module.status !== "available",
    ).length,
  }), [modules]);

  const filteredModules = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    return modules.filter((module) => {
      const matchesSearch =
        !normalizedSearch ||
        module.name.toLowerCase().includes(normalizedSearch) ||
        module.key.toLowerCase().includes(normalizedSearch) ||
        module.description.toLowerCase().includes(normalizedSearch);

      const matchesStatus =
        statusFilter === "all" ||
        module.status === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [modules, search, statusFilter]);

  async function refreshCatalog() {
    setRefreshing(true);

    try {
      await loadModules();
    } finally {
      setRefreshing(false);
    }
  }

  async function handleAction(
    module: AvailableModule,
    action: ModuleAction,
  ) {
    if (processingModule !== null) {
      return;
    }

    if (action === "install" && !module.can_install) {
      return;
    }

    if (action === "enable" && !module.can_enable) {
      return;
    }

    if (action === "disable" && !module.can_disable) {
      return;
    }

    const actionLabels = {
      install: "installed",
      enable: "enabled",
      disable: "disabled",
    };

    try {
      setProcessingModule(module.key);
      setError("");
      setSuccess("");

      if (action === "install") {
        await installCompanyModule(module.key);
      } else if (action === "enable") {
        await enableCompanyModule(module.key);
      } else {
        await disableCompanyModule(module.key);
      }

      // Notify DashboardLayout to refresh its sidebar.
      // The backend action has succeeded at this point.
      window.dispatchEvent(
        new Event("company-modules-updated"),
      );

      await loadModules();

      setSuccess(
        `${module.name} ${actionLabels[action]} successfully.`,
      );
    } catch {
      setError(
        `Unable to ${action} ${module.name}. Check your permissions and try again.`,
      );

      try {
        await loadModules();
      } catch {
        // Preserve the original action error.
      }
    } finally {
      setProcessingModule(null);
    }
  }

  if (loading) {
    return (
      <div className="page-loading">
        <span className="spinner" />
        <p>Loading modules...</p>
      </div>
    );
  }

  return (
    <section className="modules-page">
      <div className="modules-heading">
        <div>
          <span className="modules-eyebrow">
            WORKSPACE MANAGEMENT
          </span>

          <h1>Modules</h1>

          <p>
            Install and manage the modules available for your company.
          </p>
        </div>

        <button
          type="button"
          className="modules-refresh-button"
          disabled={refreshing || processingModule !== null}
          onClick={() => {
            setError("");
            setSuccess("");

            void refreshCatalog().catch(() => {
              setError("Unable to refresh modules.");
            });
          }}
        >
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && (
        <div className="message error-message" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="message success-message" role="status">
          {success}
        </div>
      )}

      <div className="modules-summary">
        <div className="module-summary-card">
          <span>Total modules</span>
          <strong>{statistics.total}</strong>
          <small>In the module catalog</small>
        </div>

        <div className="module-summary-card">
          <span>Available</span>
          <strong>{statistics.available}</strong>
          <small>Open for new installations</small>
        </div>

        <div className="module-summary-card">
          <span>Installed</span>
          <strong>{statistics.installed}</strong>
          <small>In your workspace</small>
        </div>

        <div className="module-summary-card">
          <span>Enabled</span>
          <strong>{statistics.enabled}</strong>
          <small>Currently accessible</small>
        </div>
      </div>

      <div className="modules-toolbar">
        <div className="modules-search">
          <span aria-hidden="true">⌕</span>

          <input
            type="search"
            value={search}
            placeholder="Search modules by name or key..."
            aria-label="Search modules"
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>

        <div className="modules-filters">
          {STATUS_OPTIONS.map((option) => (
            <button
              type="button"
              key={option.value}
              className={`module-filter-button ${
                statusFilter === option.value ? "active" : ""
              }`}
              onClick={() => setStatusFilter(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="modules-list-heading">
        <div>
          <h2>
            {statusFilter === "all"
              ? "All modules"
              : `${
                  STATUS_OPTIONS.find(
                    (option) => option.value === statusFilter,
                  )?.label
                } modules`}
          </h2>

          <p>
            {filteredModules.length}{" "}
            {filteredModules.length === 1 ? "module" : "modules"} found
          </p>
        </div>
      </div>

      {filteredModules.length > 0 ? (
        <div className="modules-grid">
          {filteredModules.map((module) => {
            const installed =
              module.installation_status === "installed";

            const processing =
              processingModule === module.key;

            const canInstall =
              module.can_install && !installed;

            return (
              <article className="module-card" key={module.key}>
                <div className="module-card-header">
                  <div className="module-identity">
                    <div className="module-icon">
                      {module.name.charAt(0).toUpperCase()}
                    </div>

                    <div className="module-title">
                      <h3>{module.name}</h3>

                      <span className="module-version">
                        {module.key} · Version {module.version || "—"}
                      </span>
                    </div>
                  </div>

                  <span
                    className={`module-lifecycle-badge ${getStatusClass(
                      module.status,
                    )}`}
                  >
                    {formatStatus(module.status)}
                  </span>
                </div>

                <p className="module-description">
                  {module.description || "No description available."}
                </p>

                <div className="module-registration">
                  <span
                    className={`module-registration-indicator ${
                      module.is_registered
                        ? "registered"
                        : "unregistered"
                    }`}
                  />

                  <span>
                    {module.is_registered
                      ? "Plugin registered"
                      : "Plugin not registered"}
                  </span>
                </div>

                <div className="module-installation-state">
                  {installed ? (
                    <div className="module-installed-message">
                      <span className="module-state-dot installed-dot" />

                      <span>
                        {module.is_enabled
                          ? "Installed and enabled."
                          : "Installed but currently disabled."}
                      </span>
                    </div>
                  ) : (
                    <div className="module-availability-message">
                      <span className="module-state-dot unavailable-dot" />

                      <span>
                        {getStatusDescription(module.status)}
                      </span>
                    </div>
                  )}
                </div>

                <div className="module-card-footer">
                  {processing ? (
                    <button
                      type="button"
                      className="module-button installed-button"
                      disabled
                    >
                      Processing...
                    </button>
                  ) : !installed ? (
                    <button
                      type="button"
                      className="module-button primary"
                      disabled={
                        !canInstall || processingModule !== null
                      }
                      onClick={() => {
                        void handleAction(module, "install");
                      }}
                      title={
                        !canInstall
                          ? getStatusDescription(module.status)
                          : `Install ${module.name}`
                      }
                    >
                      Install module
                    </button>
                  ) : module.is_enabled ? (
                    <button
                      type="button"
                      className="module-button secondary"
                      disabled={
                        !module.can_disable ||
                        processingModule !== null
                      }
                      onClick={() => {
                        void handleAction(module, "disable");
                      }}
                    >
                      Disable module
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="module-button primary"
                      disabled={
                        !module.can_enable ||
                        processingModule !== null
                      }
                      onClick={() => {
                        void handleAction(module, "enable");
                      }}
                    >
                      Enable module
                    </button>
                  )}
                </div>

                {installed && !module.is_registered && (
                  <div
                    className="module-access-warning"
                    role="status"
                  >
                    This module is installed, but its plugin is not
                    currently registered in the platform deployment.
                    Contact your platform administrator.
                  </div>
                )}
              </article>
            );
          })}
        </div>
      ) : (
        <div className="modules-empty-state">
          <div className="modules-empty-icon">M</div>

          <h3>
            {modules.length === 0
              ? "No modules found in the catalog"
              : "No matching modules"}
          </h3>

          <p>
            {modules.length === 0
              ? "There are currently no modules registered in the platform."
              : "Try changing your search or selecting another status filter."}
          </p>

          {(search || statusFilter !== "all") && (
            <button
              type="button"
              className="module-button secondary"
              onClick={() => {
                setSearch("");
                setStatusFilter("all");
              }}
            >
              Clear filters
            </button>
          )}
        </div>
      )}
    </section>
  );
}
