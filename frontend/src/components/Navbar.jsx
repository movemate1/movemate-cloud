import { Link } from "react-router-dom";

function Navbar() {
  return (
    <nav className="navbar">
      <div className="logo">
        SpendWise
      </div>

      <div className="nav-links">
        <Link to="/">Dashboard</Link>
        <Link to="/subscriptions">Subscriptions</Link>
        <Link to="/analysis">Analysis</Link>
        <Link to="/settings">Settings</Link>
        <Link to="/about">About</Link>
      </div>
    </nav>
  );
}

export default Navbar;