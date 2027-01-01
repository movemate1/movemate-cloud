
import { useEffect, useState } from "react";

function Subscriptions() {
  const [subscriptions, setSubscriptions] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updating, setUpdating] = useState("");

  const getAuthHeaders = () => ({
    Authorization: `Bearer ${localStorage.getItem("token")}`
  });

  const fetchSubscriptions = async () => {
    try {
      const response = await fetch(
        "http://localhost:5000/api/subscriptions",
        { headers: getAuthHeaders() }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Failed to load subscriptions");
      }

      setSubscriptions(data);
      setError("");

      // Fetch price increase alerts separately.
      try {
        const alertResponse = await fetch(
          "http://localhost:5000/api/subscriptions/price-alerts",
          { headers: getAuthHeaders() }
        );

        const alertData = await alertResponse.json();

        if (alertResponse.ok) {
          setAlerts(alertData.alerts || []);
        }
      } catch (alertError) {
        console.error("Price alerts could not be loaded:", alertError);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSubscriptions();
  }, []);

  const handleReview = async (name) => {
    setUpdating(name);

    try {
      const response = await fetch(
        `http://localhost:5000/api/subscriptions/${encodeURIComponent(name)}/review`,
        {
          method: "PUT",
          headers: getAuthHeaders()
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Update failed");
      }

      await fetchSubscriptions();
    } catch (err) {
      alert(err.message);
    } finally {
      setUpdating("");
    }
  };

  const formatCurrency = (amount) =>
    `₹${Number(amount).toLocaleString("en-IN", {
      maximumFractionDigits: 2
    })}`;

  const monthlyTotal = subscriptions
    .filter((sub) => sub.billing_cycle === "monthly")
    .reduce((sum, sub) => sum + Number(sub.amount || 0), 0);

  return (
    <>
      <header>
        <h1>Subscriptions</h1>
        <p>Manage and review your recurring payments.</p>
      </header>

      <main>
        {loading && <p>Loading subscriptions...</p>}
        {error && <p style={{ color: "red" }}>{error}</p>}

        {!loading && !error && (
          <>
            <section className="stats">
              <div className="stat-card">
                <p className="stat-label">DETECTED SUBSCRIPTIONS</p>
                <h2>{subscriptions.length}</h2>
              </div>

              <div className="stat-card">
                <p className="stat-label">MONTHLY RECURRING SPEND</p>
                <h2>{formatCurrency(monthlyTotal)}</h2>
              </div>

              <div className="stat-card">
                <p className="stat-label">PRICE INCREASE ALERTS</p>
                <h2>{alerts.length}</h2>
              </div>
            </section>

            {/* Price increase alerts */}
            <section style={{ marginTop: "30px" }}>
              <h2>Price Increase Alerts</h2>

              {alerts.length === 0 ? (
                <p>No possible subscription price increases detected.</p>
              ) : (
                alerts.map((alert) => (
                  <article
                    key={alert.merchant}
                    style={{
                      background: "#fff7ed",
                      border: "1px solid #fed7aa",
                      borderRadius: "12px",
                      padding: "18px",
                      marginBottom: "12px"
                    }}
                  >
                    <h3 style={{ color: "#c2410c" }}>
                      ⚠ Price increase: {alert.merchant}
                    </h3>

                    <p>
                      Previous average:{" "}
                      {formatCurrency(alert.previousAmount)}
                    </p>

                    <p>
                      Latest payment:{" "}
                      {formatCurrency(alert.currentAmount)}
                    </p>

                    <p>
                      Increase:{" "}
                      {formatCurrency(alert.increaseAmount)}
                    </p>

                    <strong>
                      {alert.increasePercent.toFixed(2)}% increase
                    </strong>

                    <p>
                      Billing cycle: {alert.billingCycle}
                    </p>

                    <p>
                      Review this payment to check whether the change is
                      expected.
                    </p>
                  </article>
                ))
              )}
            </section>

            {/* Existing subscriptions */}
            <section style={{ marginTop: "30px" }}>
              <h2>Your Recurring Payments</h2>

              {subscriptions.length === 0 && (
                <p>
                  No subscriptions detected yet. Upload a bank statement
                  to get started.
                </p>
              )}

              {subscriptions.map((subscription) => (
                <article
                  key={subscription.name}
                  style={{
                    padding: "16px",
                    marginBottom: "12px",
                    background: "white",
                    borderRadius: "10px"
                  }}
                >
                  <h3>
                    {subscription.name.charAt(0).toUpperCase() +
                      subscription.name.slice(1)}
                  </h3>

                  <p>
                    {formatCurrency(subscription.amount)} /{" "}
                    {subscription.billing_cycle}
                  </p>

                  <p>
                    Detection confidence:{" "}
                    {Number(subscription.detection_confidence).toFixed(0)}%
                  </p>

                  <p>
                    Review status: {subscription.review_status}
                  </p>

                  {subscription.review_status !== "reviewed" ? (
                    <button
                      onClick={() => handleReview(subscription.name)}
                      disabled={updating === subscription.name}
                    >
                      {updating === subscription.name
                        ? "Updating..."
                        : "Mark as Reviewed"}
                    </button>
                  ) : (
                    <p>✓ Reviewed</p>
                  )}
                </article>
              ))}
            </section>
          </>
        )}
      </main>

      <footer>
        <p>SpendWise</p>
      </footer>
    </>
  );
}

export default Subscriptions;
