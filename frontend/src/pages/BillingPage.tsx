import { useEffect, useState } from "react";
import { cancelSubscription, getSubscriptions, renewSubscription } from "../api/billing";
import type { CompanySubscription } from "../types/billing";

import "./BillingPage.css";

function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString() : "—";
}

export default function BillingPage() {
  const [subscriptions, setSubscriptions] = useState<CompanySubscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");

  async function load() {
    setLoading(true);
    try {
      setSubscriptions(await getSubscriptions());
    } catch {
      setMessage("Billing information could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  async function renew(subscription: CompanySubscription) {
    setMessage("");
    try {
      const order = await renewSubscription(subscription.id);
      setMessage(`Renewal payment order ${order.razorpay_order_id} is ready. Complete payment from Modules.`);
    } catch {
      setMessage("Renewal could not be started.");
    }
  }

  async function cancel(subscription: CompanySubscription) {
    try {
      await cancelSubscription(subscription.id);
      await load();
    } catch {
      setMessage("Cancellation could not be completed.");
    }
  }

  return (
    <section className="company-billing-page">
      <div className="page-heading"><h1>Billing &amp; Subscriptions</h1></div>
      {message && <div className="company-billing-message">{message}</div>}
      <div className="company-billing-card">
        {loading ? <p>Loading...</p> : subscriptions.length === 0 ? <p>No subscriptions.</p> : (
          <div className="company-billing-table-wrap">
            <table className="company-billing-table">
              <thead><tr><th>Module</th><th>Cycle</th><th>Amount</th><th>Status</th><th>Payment</th><th>Expires</th><th /></tr></thead>
              <tbody>{subscriptions.map((subscription) => (
                <tr key={subscription.id}>
                  <td>{subscription.module_name}</td>
                  <td>{subscription.billing_cycle}</td>
                  <td>{subscription.currency} {subscription.price_amount}</td>
                  <td>{subscription.status}</td>
                  <td>{subscription.payment_status}</td>
                  <td>{formatDate(subscription.expires_at)}</td>
                  <td className="company-billing-actions">
                    {(subscription.status === "active" || subscription.status === "expired") && <button onClick={() => void renew(subscription)}>Renew</button>}
                    {subscription.status === "active" && <button className="secondary" onClick={() => void cancel(subscription)}>Cancel</button>}
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </div>
      {!loading && subscriptions.some((subscription) => subscription.payments.length > 0) && (
        <div className="company-billing-card"><h2>Payment history</h2><div className="company-payment-history">
          {subscriptions.flatMap((subscription) => subscription.payments.map((payment) => (
            <div key={payment.reference}><span>{subscription.module_name}</span><span>{payment.status}</span><span>{payment.currency} {payment.amount}</span><span>{formatDate(payment.paid_at || payment.created_at)}</span></div>
          )))}
        </div></div>
      )}
    </section>
  );
}
