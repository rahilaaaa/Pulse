import { useCallback, useEffect, useState } from "react";
import { isAxiosError } from "axios";

import {
  getPlatformAdminModulePricing,
  updatePlatformAdminModulePricing,
} from "../../api/platformAdmin";

import type {
  PlatformAdminModulePricing,
  ModulePricingUpdatePayload,
} from "../../types/platformAdmin";

import "./PlatformAdminPages.css";
import "./BillingPage.css";

interface PricingDraft {
  requires_subscription: boolean;
  monthly_price: string;
  yearly_price: string;
}

function formatPrice(
  value: string | null,
  currency: string,
): string {
  if (value === null || value === "") {
    return "Not configured";
  }

  const amount = Number(value);

  if (!Number.isFinite(amount)) {
    return "Invalid price";
  }

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(amount);
}

function getStatusLabel(status: string): string {
  return status.replaceAll("_", " ");
}

function getPricingErrorMessage(
  error: unknown,
  moduleName: string,
): string {
  if (isAxiosError(error)) {
    const responseData = error.response?.data as
      | Record<string, unknown>
      | undefined;

    if (responseData) {
      const messages = Object.entries(responseData).flatMap(
        ([field, value]) => {
          const values = Array.isArray(value) ? value : [value];

          return values
            .filter((item): item is string => typeof item === "string")
            .map((message) =>
              field === "detail"
                ? message
                : `${field.replaceAll("_", " ")}: ${message}`,
            );
        },
      );

      if (messages.length > 0) {
        return `${moduleName}: ${messages.join(" ")}`;
      }
    }
  }

  return `Unable to update pricing for ${moduleName}. Please try again.`;
}

export default function BillingPage() {
  const [pricing, setPricing] = useState<PlatformAdminModulePricing[]>([]);
  const [drafts, setDrafts] = useState<Record<string, PricingDraft>>({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [savingModule, setSavingModule] = useState<string | null>(null);

  const loadPricing = useCallback(async () => {
    const result = await getPlatformAdminModulePricing();

    setPricing(result);

    setDrafts(
      Object.fromEntries(
        result.map((item) => [
          item.module_key,
          {
            monthly_price: item.monthly_price ?? "",
            yearly_price: item.yearly_price ?? "",
            requires_subscription: item.requires_subscription,
          },
        ]),
      ),
    );
  }, []);

  useEffect(() => {
    let active = true;

    getPlatformAdminModulePricing()
      .then((result) => {
        if (!active) return;

        setPricing(result);
        setDrafts(
          Object.fromEntries(
            result.map((item) => [
              item.module_key,
              {
                monthly_price: item.monthly_price ?? "",
                yearly_price: item.yearly_price ?? "",
                requires_subscription: item.requires_subscription,
              },
            ]),
          ),
        );
      })
      .catch(() => {
        if (active) {
          setError("Unable to load module pricing. Please try again.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  function updateDraft(
    moduleKey: string,
    field: keyof PricingDraft,
    value: string | boolean,
  ) {
    setDrafts((current) => ({
      ...current,
      [moduleKey]: {
        ...current[moduleKey],
        [field]: value,
      },
    }));

    setError("");
    setSuccess("");
  }

  function validateDraft(draft: PricingDraft): string | null {
    if (!draft.requires_subscription) {
      return null;
    }

    const monthly = draft.monthly_price.trim();
    const yearly = draft.yearly_price.trim();

    if (!monthly || !yearly) {
      return "Both monthly and yearly prices are required.";
    }

    const monthlyNumber = Number(monthly);
    const yearlyNumber = Number(yearly);

    if (
      !Number.isFinite(monthlyNumber) ||
      !Number.isFinite(yearlyNumber) ||
      monthlyNumber < 0 ||
      yearlyNumber < 0
    ) {
      return "Prices must be valid non-negative numbers.";
    }

    return null;
  }

  async function handleSave(module: PlatformAdminModulePricing) {
    const draft = drafts[module.module_key];

    if (!draft || savingModule !== null) return;

    const validationError = validateDraft(draft);

    if (validationError) {
      setError(`${module.module_name}: ${validationError}`);
      setSuccess("");
      return;
    }

    const payload: ModulePricingUpdatePayload = {
      requires_subscription: draft.requires_subscription,
      monthly_price: draft.monthly_price.trim() || "0",
      yearly_price: draft.yearly_price.trim() || "0",
    };

    setSavingModule(module.module_key);
    setError("");
    setSuccess("");

    try {
      const updated = await updatePlatformAdminModulePricing(
        module.module_key,
        payload,
      );

      setPricing((current) =>
        current.map((item) =>
          item.module_key === module.module_key ? updated : item,
        ),
      );

      setDrafts((current) => ({
        ...current,
        [module.module_key]: {
          monthly_price: updated.monthly_price ?? "",
          yearly_price: updated.yearly_price ?? "",
          requires_subscription: updated.requires_subscription,
        },
      }));

      setSuccess(`Pricing updated for ${module.module_name}.`);
    } catch (error) {
      setError(getPricingErrorMessage(error, module.module_name));
    } finally {
      setSavingModule(null);
    }
  }

  async function handleRefresh() {
    setRefreshing(true);
    setError("");
    setSuccess("");

    try {
      await loadPricing();
    } catch {
      setError("Unable to refresh module pricing.");
    } finally {
      setRefreshing(false);
    }
  }

  const configuredCount = pricing.filter(
    (item) =>
      item.monthly_price !== null &&
      item.yearly_price !== null,
  ).length;

  if (loading) {
    return <div className="pa-state">Loading module pricing...</div>;
  }

  return (
    <div className="pa-page pab-page">
      <div className="pa-page-heading">
        <div>
          <span className="pa-eyebrow">PLATFORM MANAGEMENT</span>
          <h1>Billing &amp; Subscriptions</h1>
          <p>
            Configure monthly and yearly subscription prices for
            available ERP modules.
          </p>
        </div>

        <button
          type="button"
          className="pa-button pa-button-secondary"
          disabled={refreshing || savingModule !== null}
          onClick={() => void handleRefresh()}
        >
          {refreshing ? "Refreshing..." : "Refresh pricing"}
        </button>
      </div>

      <div className="pa-stat-grid">
        <div className="pa-stat-card">
          <span className="pa-stat-label">Total modules</span>
          <strong className="pa-stat-value">{pricing.length}</strong>
        </div>

        <div className="pa-stat-card">
          <span className="pa-stat-label">Configured pricing</span>
          <strong className="pa-stat-value">{configuredCount}</strong>
        </div>

        <div className="pa-stat-card">
          <span className="pa-stat-label">Missing pricing</span>
          <strong className="pa-stat-value">
            {pricing.length - configuredCount}
          </strong>
        </div>

        <div className="pa-stat-card">
          <span className="pa-stat-label">Currency</span>
          <strong className="pa-stat-value pa-stat-text">INR (₹)</strong>
        </div>
      </div>

      {error && (
        <div className="pa-alert pa-alert-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="pa-alert pa-alert-success" role="status">
          {success}
        </div>
      )}

      <section className="pa-panel pab-pricing-panel">
        <div className="pa-section-heading">
          <div>
            <h2>Module subscription pricing</h2>
            <p>
              Set the amount companies pay when subscribing to each module.
            </p>
          </div>

          <span className="pa-muted">
            {pricing.length} modules
          </span>
        </div>

        {pricing.length === 0 ? (
          <div className="pa-empty">
            No modules are available in the pricing catalogue.
          </div>
        ) : (
          <div className="pab-pricing-list">
            {pricing.map((module) => {
              const draft = drafts[module.module_key] ?? {
                requires_subscription: module.requires_subscription,
                monthly_price: "",
                yearly_price: "",
              };

              const isSaving = savingModule === module.module_key;

              const hasChanges =
                draft.requires_subscription !==
                  module.requires_subscription ||
                draft.monthly_price !== (module.monthly_price ?? "") ||
                draft.yearly_price !== (module.yearly_price ?? "");

              return (
                <article
                  className="pab-pricing-card"
                  key={module.module_key}
                >
                  <div className="pab-module-heading">
                    <div>
                      <h3>{module.module_name}</h3>
                      <span className="pab-module-key">
                        {module.module_key}
                      </span>
                    </div>

                    <span
                      className={`pab-module-status pab-status-${module.module_status}`}
                    >
                      {getStatusLabel(module.module_status)}
                    </span>
                  </div>

                  <div className="pab-subscription-setting">
                    <div>
                      <span className="pab-setting-label">Module access model</span>
                      <p>
                        Choose whether companies need an active subscription to install this module.
                      </p>
                    </div>

                    <div
                      className="pab-subscription-options"
                      role="radiogroup"
                      aria-label={`${module.module_name} access model`}
                    >
                      <label
                        className={`pab-subscription-option ${
                          !draft.requires_subscription ? "selected" : ""
                        }`}
                      >
                        <input
                          type="radio"
                          name={`${module.module_key}-subscription-setting`}
                          checked={!draft.requires_subscription}
                          disabled={savingModule !== null}
                          onChange={() =>
                            updateDraft(
                              module.module_key,
                              "requires_subscription",
                              false,
                            )
                          }
                        />
                        <span>
                          <strong>Free</strong>
                          <small>No subscription payment required.</small>
                        </span>
                      </label>

                      <label
                        className={`pab-subscription-option ${
                          draft.requires_subscription ? "selected" : ""
                        }`}
                      >
                        <input
                          type="radio"
                          name={`${module.module_key}-subscription-setting`}
                          checked={draft.requires_subscription}
                          disabled={savingModule !== null}
                          onChange={() =>
                            updateDraft(
                              module.module_key,
                              "requires_subscription",
                              true,
                            )
                          }
                        />
                        <span>
                          <strong>Paid</strong>
                          <small>Requires an active subscription.</small>
                        </span>
                      </label>
                    </div>
                  </div>

                  <div className="pab-current-prices">
                    <div>
                      <span>Current monthly price</span>
                      <strong>
                        {formatPrice(
                          module.monthly_price,
                          module.currency,
                        )}
                      </strong>
                    </div>

                    <div>
                      <span>Current yearly price</span>
                      <strong>
                        {formatPrice(
                          module.yearly_price,
                          module.currency,
                        )}
                      </strong>
                    </div>
                  </div>

                  {!draft.requires_subscription && (
                    <div className="pab-free-pricing-note" role="status">
                      This module is free. The stored price values are not used
                      for access or payment while Free is selected.
                    </div>
                  )}

                  <div className="pab-edit-pricing">
                    <label className="pa-field">
                      <span>Monthly price (₹)</span>
                      <input
                        className="pa-input"
                        type="number"
                        min="0"
                        step="0.01"
                        value={draft.monthly_price}
                        disabled={!draft.requires_subscription || savingModule !== null}
                        onChange={(event) =>
                          updateDraft(
                            module.module_key,
                            "monthly_price",
                            event.target.value,
                          )
                        }
                      />
                    </label>

                    <label className="pa-field">
                      <span>Yearly price (₹)</span>
                      <input
                        className="pa-input"
                        type="number"
                        min="0"
                        step="0.01"
                        value={draft.yearly_price}
                        disabled={!draft.requires_subscription || savingModule !== null}
                        onChange={(event) =>
                          updateDraft(
                            module.module_key,
                            "yearly_price",
                            event.target.value,
                          )
                        }
                      />
                    </label>

                    <button
                      type="button"
                      className="pa-button pa-button-primary pab-save-button"
                      disabled={!hasChanges || savingModule !== null}
                      onClick={() => void handleSave(module)}
                    >
                      {isSaving ? "Saving..." : "Save pricing"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      <div className="pab-pricing-note">
        <strong>Pricing policy</strong>
        <p>
          Updated prices apply to new subscriptions. Existing subscriptions
          should retain the price agreed when they were purchased.
          Subscription activation and payment verification are handled
          separately from this pricing configuration.
        </p>
      </div>
    </div>
  );
}
