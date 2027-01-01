
import { useEffect, useState } from "react";

function Home() {
  const [stats, setStats] = useState({
    monthlySpend: 0,
    annualSpend: 0,
    subscriptionCount: 0,
    reviewCount: 0
  });

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);

  const getAuthHeaders = () => ({
    Authorization: `Bearer ${localStorage.getItem("token")}`
  });

  const fetchDashboard = async () => {
    try {
      const response = await fetch(
        "http://localhost:5000/api/dashboard",
        { headers: getAuthHeaders() }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Dashboard request failed");
      }

      setStats(data);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard();
  }, []);

  const formatCurrency = (amount) =>
    `₹${Number(amount).toLocaleString("en-IN")}`;

  const handleUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".csv")) {
      alert("Please select a CSV file.");
      event.target.value = "";
      return;
    }

    const formData = new FormData();
    formData.append("statement", file);

    setUploading(true);

    try {
      const uploadResponse = await fetch(
        "http://localhost:5000/api/upload",
        {
          method: "POST",
          headers: getAuthHeaders(),
          body: formData
        }
      );

      const uploadData = await uploadResponse.json();

      if (!uploadResponse.ok) {
        throw new Error(uploadData.message || "Upload failed");
      }

      const detectionResponse = await fetch(
        "http://localhost:5000/api/detect-subscriptions",
        { headers: getAuthHeaders() }
      );

      const detectionData = await detectionResponse.json();

      if (!detectionResponse.ok) {
        throw new Error(
          detectionData.message || "Subscription detection failed"
        );
      }

      alert(
        `Upload successful!\n${uploadData.transactionsSaved} transactions saved.\n${detectionData.count} subscriptions detected.`
      );

      await fetchDashboard();
    } catch (error) {
      alert(error.message);
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  return (
    <main>
      <section className="hero">
        <div className="hero-content">
          <p className="hero-label">SMART SPENDING ANALYSIS</p>

          <h1>
            Find the money
            <br />
            you're losing.
          </h1>

          <p className="hero-description">
            Discover subscriptions, price increases, and spending leaks
            hiding in your bank statement.
          </p>

          <input
            type="file"
            accept=".csv"
            id="csv-upload"
            style={{ display: "none" }}
            onChange={handleUpload}
          />

          <button
            className="hero-button"
            onClick={() =>
              document.getElementById("csv-upload").click()
            }
            disabled={uploading}
          >
            {uploading ? "Processing..." : "Upload Statement"}
          </button>

          <a
            href="/sample-transactions.csv"
            download="SpendWise-Sample-Transactions.csv"
            className="sample-download"
          >
            Download Sample Data
          </a>

          <p className="hero-note">
            Supports CSV statements • Your data stays private
          </p>
        </div>
      </section>

      <section className="stats">
        <div className="stat-card">
          <h3>Monthly Subscription Spend</h3>
          <p>
            {loading ? "Loading..." : formatCurrency(stats.monthlySpend)}
          </p>
        </div>

        <div className="stat-card">
          <h3>Annual Subscription Projection</h3>
          <p>
            {loading ? "Loading..." : formatCurrency(stats.annualSpend)}
          </p>
        </div>

        <div className="stat-card">
          <h3>Detected Subscriptions</h3>
          <p>
            {loading ? "Loading..." : stats.subscriptionCount}
          </p>
        </div>

        <div className="stat-card">
          <h3>Needs Review</h3>
          <p>
            {loading ? "Loading..." : stats.reviewCount}
          </p>
        </div>
      </section>
    </main>
  );
}

export default Home;
