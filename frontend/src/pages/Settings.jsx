
function Settings() {
  return (
    <>
      <header>
        <h1>Settings</h1>
        <p>Manage your SpendWise preferences.</p>
      </header>

      <main>
        <section>
          <h2>Application</h2>
          <p>Application name: SpendWise</p>
          <p>Purpose: Subscription and spending analysis</p>
          <p>Currency: INR (₹)</p>
        </section>

        <section>
          <h2>Data and Privacy</h2>
          <p>
            SpendWise processes uploaded CSV bank statements to identify
            recurring payments and spending patterns.
          </p>
          <p>
            Your project currently uses a local PostgreSQL database.
          </p>
        </section>

        <section>
          <h2>About</h2>
          <p>SpendWise — Subscription & Spending Leak Detector.</p>
          <p>Project version: 1.0</p>
        </section>
      </main>

      <footer>
        <p>SpendWise</p>
      </footer>
    </>
  );
}

export default Settings;
