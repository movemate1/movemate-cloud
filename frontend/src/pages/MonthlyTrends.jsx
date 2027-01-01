
import { useEffect, useState } from "react";

function MonthlyTrends() {
  const [trends, setTrends] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchTrends = async () => {
      try {
        const token = localStorage.getItem("token");

        const response = await fetch(
          "http://localhost:5000/api/analytics/monthly-trends",
          {
            headers: {
              Authorization: `Bearer ${token}`
            }
          }
        );

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.message || "Failed to load analytics");
        }

        setTrends(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchTrends();
  }, []);

  const formatCurrency = (amount) =>
    `₹${Number(amount).toLocaleString("en-IN", {
      maximumFractionDigits: 2
    })}`;

  const highestSpending = Math.max(
    ...trends.map((item) => item.spending),
    0
  );

  const formatMonth = (month) => {
    const [year, monthNumber] = month.split("-");
    return new Date(
      Number(year),
      Number(monthNumber) - 1
    ).toLocaleDateString("en-IN", {
      month: "short",
      year: "numeric"
    });
  };

  return (
    <>
      <header>
        <h1>Monthly Spending Trends</h1>
        <p>Track how your spending and income change over time.</p>
      </header>

      <main>
        {loading && <p>Loading monthly analytics...</p>}

        {error && <p>{error}</p>}

        {!loading && !error && trends.length === 0 && (
          <p>No transaction history available yet. Upload a CSV statement.</p>
        )}

        {!loading && !error && trends.length > 0 && (
          <section>
            <h2>Monthly Overview</h2>

            {trends.map((item) => (
              <article key={item.month}>
                <h3>{formatMonth(item.month)}</h3>

                <p>Spending: {formatCurrency(item.spending)}</p>

                <p>Income: {formatCurrency(item.income)}</p>

                <p>Transactions: {item.transactionCount}</p>

                <div
                  style={{
                    background: "#e5e7eb",
                    height: "12px",
                    borderRadius: "10px",
                    overflow: "hidden",
                    marginBottom: "15px"
                  }}
                >
                  <div
                    style={{
                      width: `${
                        highestSpending > 0
                          ? (item.spending / highestSpending) * 100
                          : 0
                      }%`,
                      background: "#2563eb",
                      height: "100%",
                      borderRadius: "10px"
                    }}
                  />
                </div>
              </article>
            ))}
          </section>
        )}
      </main>
    </>
  );
}

export default MonthlyTrends;
