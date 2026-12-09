import { NavLink, Navigate, Outlet, useNavigate } from "react-router";
import { currentUser, logOut } from "../api.js";
import Icon from "./Icon.jsx";

const LINKS = [
  { to: "/", label: "Dashboard", icon: "grid" },
  { to: "/applications", label: "Applications", icon: "briefcase" },
  { to: "/postings", label: "Postings", icon: "list" },
];

// "Alex Demo" -> "AD"
const initials = (name) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

// The sidebar around every logged-in page. <Outlet /> is where the current page renders.
export default function Layout() {
  const navigate = useNavigate();
  const user = currentUser();

  // These pages need a login, so a logged-out visitor goes to the login page instead.
  // That's only for convenience: the API checks the token on every call, which is what protects the data.
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  function handleLogOut() {
    logOut();
    navigate("/login");
  }

  return (
    <div className="layout">
      <nav className="sidebar" aria-label="Main">
        <NavLink to="/" className="brand">
          <span className="brand-mark">
            <Icon name="trail" size={20} strokeWidth={2.2} />
          </span>
          JobTrail
        </NavLink>

        <div className="nav-links">
          {LINKS.map((link) => (
            // NavLink marks the current page with the "active" class and aria-current.
            <NavLink key={link.to} to={link.to} end={link.to === "/"} className="nav-link">
              <Icon name={link.icon} />
              {link.label}
            </NavLink>
          ))}
        </div>

        <div className="user">
          <span className="avatar" aria-hidden="true">
            {initials(user.name)}
          </span>
          <div className="user-text">
            <div className="user-name">{user.name}</div>
            <div className="user-email">{user.email}</div>
          </div>
          <button type="button" className="icon-button" aria-label="Log out" onClick={handleLogOut}>
            <Icon name="logout" />
          </button>
        </div>
      </nav>

      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
