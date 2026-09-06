
function Home() {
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

          <button className="hero-button">
            Upload Statement
          </button>

          <p className="hero-note">
            Supports CSV statements • Your data stays private
          </p>
        </div>
      </section>

      <section className="stats">
  <div className="stat-card">
    <p className="stat-label">MONTHLY RECURRING SPEND</p>
    <h2>₹2,438</h2>
    <p className="stat-description">Across detected subscriptions</p>
  </div>

  <div className="stat-card">
    <p className="stat-label">ANNUAL RECURRING SPEND</p>
    <h2>₹29,256</h2>
    <p className="stat-description">Estimated yearly subscription cost</p>
  </div>

  <div className="stat-card">
    <p className="stat-label">SUBSCRIPTIONS DETECTED</p>
    <h2>11</h2>
    <p className="stat-description">Recurring payments found</p>
  </div>

  <div className="stat-card savings-card">
    <p className="stat-label">POTENTIAL MONTHLY SAVINGS</p>
    <h2>₹1,449</h2>
    <p className="stat-description">
      From subscriptions worth reviewing
    </p>
  </div>
</section>

      <section className="leaks">
  <div className="section-heading">
    <div>
      <p className="section-label">ACTION REQUIRED</p>
      <h2>Potential spending leaks</h2>
    </div>

    <span className="leak-count">3 to review</span>
  </div>

  <div className="subscription">
    <div className="subscription-info">
      <div className="subscription-title">
        <h3>Netflix</h3>
        <span className="status-badge">Potentially unused</span>
      </div>

      <p>Recurring monthly payment · No recent spending activity detected</p>
    </div>

    <div className="subscription-action">
      <strong>₹649/mo</strong>
      <button>Review</button>
    </div>
  </div>

  <div className="subscription">
    <div className="subscription-info">
      <div className="subscription-title">
        <h3>Adobe</h3>
        <span className="status-badge">Price increased</span>
      </div>

      <p>Your recurring charge increased from ₹1,349 to ₹1,675</p>
    </div>

    <div className="subscription-action">
      <strong>₹1,675/mo</strong>
      <button>Investigate</button>
    </div>
  </div>

  <div className="subscription">
    <div className="subscription-info">
      <div className="subscription-title">
        <h3>Notion</h3>
        <span className="status-badge">Review</span>
      </div>

      <p>Recurring payment detected · Consider whether you still need it</p>
    </div>

    <div className="subscription-action">
      <strong>₹300/mo</strong>
      <button>Review</button>
    </div>
  </div>
</section>
    </main>
  );
}

export default Home;