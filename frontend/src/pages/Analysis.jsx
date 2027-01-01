
import { useEffect, useMemo, useState } from "react";

function Analysis() {
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const getAuthHeaders = () => ({
    Authorization: `Bearer ${localStorage.getItem("token")}`
  });

  useEffect(() => {
    const fetchTransactions = async () => {
      try {
        const response = await fetch(
          "http://localhost:5000/api/transactions",
          { headers: getAuthHeaders() }
        );

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.message || "Failed to load transactions");
        }

        setTransactions(Array.isArray(data) ? data : []);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchTransactions();
  }, []);

  const formatCurrency = (amount) =>
    `₹${Number(amount || 0).toLocaleString("en-IN", {
      maximumFractionDigits: 2
    })}`;

  const formatDate = (date) => {
    if (!date) return "—";

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) return date;

    return parsedDate.toLocaleDateString("en-IN");
  };

  const getCategory = (transaction) => {
    const category = transaction.category?.trim();

    return category || "Uncategorized";
  };

  const debitTransactions = transactions.filter(
    (t) => String(t.transaction_type).toLowerCase() === "debit"
  );

  const creditTransactions = transactions.filter(
    (t) => String(t.transaction_type).toLowerCase() === "credit"
  );

  const totalSpending = debitTransactions.reduce(
    (sum, t) => sum + Number(t.amount || 0),
    0
  );

  const totalIncome = creditTransactions.reduce(
    (sum, t) => sum + Number(t.amount || 0),
    0
  );

  const categoryData = useMemo(() => {
    const totals = {};

    debitTransactions.forEach((transaction) => {
      const category = getCategory(transaction);

      totals[category] =
        (totals[category] || 0) + Number(transaction.amount || 0);
    });

    return Object.entries(totals)
      .map(([category, amount]) => ({ category, amount }))
      .sort((a, b) => b.amount - a.amount);
  }, [transactions]);

  const topMerchants = useMemo(() => {
    const totals = {};

    debitTransactions.forEach((transaction) => {
      const merchant =
        transaction.merchant_raw || "Unknown Merchant";

      totals[merchant] =
        (totals[merchant] || 0) + Number(transaction.amount || 0);
    });

    return Object.entries(totals)
      .map(([merchant, amount]) => ({ merchant, amount }))
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 5);
  }, [transactions]);

  const cardStyle = {
    background: "#ffffff",
    border: "1px solid #e5e7eb",
    borderRadius: "12px",
    padding: "20px",
    marginBottom: "20px"
  };

  const tableStyle = {
    width: "100%",
    borderCollapse: "collapse",
    minWidth: "650px"
  };

  const cellStyle = {
    padding: "13px 12px",
    textAlign: "left",
    borderBottom: "1px solid #e5e7eb",
    fontSize: "14px"
  };

  if (loading) {
    return <main style={{ padding: "24px" }}>Loading analysis...</main>;
  }

  if (error) {
    return (
      <main style={{ padding: "24px" }}>
        <h2>Analysis</h2>
        <p style={{ color: "red" }}>{error}</p>
      </main>
    );
  }

  return (
    <main style={{ padding: "24px", maxWidth: "1200px", margin: "auto" }}>
      <header style={{ marginBottom: "24px" }}>
        <h1>Spending Analysis</h1>
        <p>Understand your income, spending and transaction categories.</p>
      </header>

      {/* SUMMARY CARDS */}
      <section
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
          gap: "16px"
        }}
      >
        <div style={cardStyle}>
          <p>Total Spending</p>
          <h2>{formatCurrency(totalSpending)}</h2>
        </div>

        <div style={cardStyle}>
          <p>Total Income</p>
          <h2>{formatCurrency(totalIncome)}</h2>
        </div>

        <div style={cardStyle}>
          <p>Total Transactions</p>
          <h2>{transactions.length}</h2>
        </div>

        <div style={cardStyle}>
          <p>Spending Categories</p>
          <h2>{categoryData.length}</h2>
        </div>
      </section>

      {/* CATEGORY BREAKDOWN */}
      <section style={cardStyle}>
        <h2>Spending by Category</h2>

        {categoryData.length === 0 ? (
          <p>No spending data available.</p>
        ) : (
          categoryData.map((item) => {
            const percentage =
              totalSpending > 0
                ? (item.amount / totalSpending) * 100
                : 0;

            return (
              <div key={item.category} style={{ marginBottom: "18px" }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    gap: "12px",
                    marginBottom: "6px"
                  }}
                >
                  <strong>{item.category}</strong>
                  <span>{formatCurrency(item.amount)}</span>
                </div>

                <div
                  style={{
                    height: "10px",
                    background: "#e5e7eb",
                    borderRadius: "10px",
                    overflow: "hidden"
                  }}
                >
                  <div
                    style={{
                      width: `${percentage}%`,
                      height: "100%",
                      background: "#4f46e5",
                      borderRadius: "10px"
                    }}
                  />
                </div>

                <small>{percentage.toFixed(1)}% of spending</small>
              </div>
            );
          })
        )}
      </section>

      {/* TOP MERCHANTS */}
      <section style={cardStyle}>
        <h2>Top Spending Merchants</h2>

        {topMerchants.length === 0 ? (
          <p>No merchant spending available.</p>
        ) : (
          topMerchants.map((item) => (
            <div
              key={item.merchant}
              style={{
                display: "flex",
                justifyContent: "space-between",
                padding: "12px 0",
                borderBottom: "1px solid #e5e7eb"
              }}
            >
              <span>{item.merchant}</span>
              <strong>{formatCurrency(item.amount)}</strong>
            </div>
          ))
        )}
      </section>

      {/* COMPLETE TRANSACTION HISTORY */}
      <section style={cardStyle}>
        <h2>Transaction History</h2>
        <p>All transactions and their automatically assigned categories.</p>

        {transactions.length === 0 ? (
          <p>No transactions found. Upload a CSV statement to get started.</p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table style={tableStyle}>
              <thead>
                <tr>
                  {[
                    "Date",
                    "Merchant",
                    "Category",
                    "Type",
                    "Amount"
                  ].map((heading) => (
                    <th
                      key={heading}
                      style={{
                        ...cellStyle,
                        background: "#f3f4f6",
                        fontWeight: "bold"
                      }}
                    >
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {transactions.map((transaction) => (
                  <tr key={transaction.id}>
                    <td style={cellStyle}>
                      {formatDate(transaction.transaction_date)}
                    </td>

                    <td style={cellStyle}>
                      {transaction.merchant_raw || "Unknown Merchant"}
                    </td>

                    <td style={cellStyle}>
                      <span
                        style={{
                          display: "inline-block",
                          padding: "5px 9px",
                          borderRadius: "6px",
                          background: "#eef2ff",
                          color: "#3730a3"
                        }}
                      >
                        {getCategory(transaction)}
                      </span>
                    </td>

                    <td style={cellStyle}>
                      {transaction.transaction_type}
                    </td>

                    <td style={cellStyle}>
                      {formatCurrency(transaction.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}

export default Analysis;
