import { Navigate, NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, getToken, setToken } from "../api/client";
import type { User } from "../api/types";

export function Layout() {
  const token = getToken();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<User>("/api/auth/me"),
    enabled: Boolean(token),
    retry: false,
  });

  if (!token) return <Navigate to="/login" replace />;

  return (
    <div className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Interview prep</p>
          <strong>DSA Prep Tracker</strong>
        </div>
        <nav>
          <NavLink to="/questions">Questions</NavLink>
          <NavLink to="/due">Due</NavLink>
          <NavLink to="/roadmap">Roadmaps</NavLink>
          <NavLink to="/dashboard">Dashboard</NavLink>
        </nav>
        <div className="who">
          <span>{me.data?.email}</span>
          <button
            type="button"
            className="ghost"
            onClick={() => {
              setToken(null);
              window.location.href = "/login";
            }}
          >
            Log out
          </button>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
