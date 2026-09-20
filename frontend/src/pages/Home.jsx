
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

    </main>
  );
}

export default Home;