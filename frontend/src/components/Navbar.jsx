
import { Link, useNavigate } from "react-router-dom";

function Navbar() {
  const navigate = useNavigate();

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    navigate("/login", { replace: true });
  };

  return (
    <nav className="navbar">
      <div className="logo">SpendWise</div>

      <div className="nav-links">
        <Link to="/">Dashboard</Link>
        <Link to="/subscriptions">Subscriptions</Link>
        <Link to="/analysis">Analysis</Link>
        <Link to="/monthly-trends">Monthly Trends</Link>
        <Link to="/settings">Settings</Link>
        <Link to="/about">About</Link>

        <button onClick={handleLogout} className="logout-button">
          Logout
        </button>
      </div>
    </nav>
  );
}

export default Navbar;
