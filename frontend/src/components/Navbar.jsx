function Navbar() {
  return (
    <nav className="navbar">
      <div className="logo">
        SpendWise
      </div>

      <div className="nav-links">
        <a href="/">Dashboard</a>
        
        <a href="/">About</a>
      </div>

      <button className="nav-button">
        Get Started
      </button>
    </nav>
  );
}

export default Navbar;