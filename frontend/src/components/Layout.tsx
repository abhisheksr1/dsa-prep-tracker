import { Navigate, NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, getToken, setToken } from "../api/client";
import type { User } from "../api/types";
import { ThemeToggle } from "../theme";

const NAV = [
  { to: "/questions", label: "Problems", icon: ListIcon },
  { to: "/due", label: "Due today", icon: ClockIcon },
  { to: "/roadmap", label: "Study plans", icon: PathIcon },
  { to: "/dashboard", label: "Progress", icon: ChartIcon },
  { to: "/account", label: "Account", icon: KeyIcon },
];

export function Layout() {
  const token = getToken();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<User>("/api/auth/me"),
    enabled: Boolean(token),
    retry: false,
  });

  if (!token) return <Navigate to="/login" replace />;

  const email = me.data?.email ?? "";
  const initial = email ? email[0].toUpperCase() : "?";

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="logo-mark" aria-hidden="true">
            {"</>"}
          </span>
          <span>
            <strong>DSA Prep</strong>
            <small>Practice tracker</small>
          </span>
        </div>
        <nav className="side-nav">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to}>
              <item.icon />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <ThemeToggle />
          <div className="who">
            <span className="avatar" aria-hidden="true">
              {initial}
            </span>
            <span className="email" title={email}>
              {email || "Signed in"}
            </span>
          </div>
          <button
            type="button"
            className="ghost logout"
            onClick={() => {
              setToken(null);
              window.location.href = "/login";
            }}
          >
            Log out
          </button>
        </div>
      </aside>
      <div className="workspace">
        <main>
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function ListIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M8 6h13M8 12h13M8 18h13" />
      <path d="M3.5 6h.01M3.5 12h.01M3.5 18h.01" />
    </svg>
  );
}

function ClockIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

function PathIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4 19V5M4 19h4a4 4 0 0 0 4-4V9a4 4 0 0 1 4-4h4" />
      <path d="M16 5l4 0 0 4" />
    </svg>
  );
}

function KeyIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="8" cy="15" r="4" />
      <path d="M11 12l9-9M16 7l3 3M14 5l2 2" />
    </svg>
  );
}

function ChartIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4 19V5M4 19h16" />
      <path d="M8 16v-4M12 16V8M16 16v-6" />
    </svg>
  );
}
