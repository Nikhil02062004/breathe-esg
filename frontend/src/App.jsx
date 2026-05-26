import { useState, useEffect, createContext, useContext } from "react";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Upload from "./pages/Upload";
import RowDetail from "./pages/RowDetail";

// ─── Auth Context ──────────────────────────────────────────────────────────────
const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function apiRequest(path, options = {}) {
  const token = localStorage.getItem("access_token");
  return fetch(`${API}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });
}

export function apiUpload(path, formData) {
  const token = localStorage.getItem("access_token");
  return fetch(`${API}${path}`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  });
}

// ─── Simple hash-based router ──────────────────────────────────────────────────
function useRoute() {
  const [route, setRoute] = useState(window.location.hash || "#/");
  useEffect(() => {
    const handler = () => setRoute(window.location.hash || "#/");
    window.addEventListener("hashchange", handler);
    return () => window.removeEventListener("hashchange", handler);
  }, []);
  return route;
}

export function navigate(hash) {
  window.location.hash = hash;
}

// ─── Root App ─────────────────────────────────────────────────────────────────
export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const route = useRoute();

  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) { setLoading(false); return; }
    apiRequest("/api/tenants/me/")
      .then(r => r.ok ? r.json() : null)
      .then(data => { if (data) setUser(data); })
      .finally(() => setLoading(false));
  }, []);

  const login = async (username, password) => {
    const r = await fetch(`${API}/api/auth/login/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!r.ok) throw new Error("Invalid credentials");
    const data = await r.json();
    localStorage.setItem("access_token", data.access);
    localStorage.setItem("refresh_token", data.refresh);
    const me = await apiRequest("/api/tenants/me/").then(r => r.json());
    setUser(me);
  };

  const logout = () => {
    localStorage.clear();
    setUser(null);
    navigate("#/");
  };

  if (loading) return (
    <div className="loading-screen">
      <div className="loading-logo">breathe<span>ESG</span></div>
      <div className="loading-dots"><span /><span /><span /></div>
    </div>
  );

  if (!user) return (
    <AuthContext.Provider value={{ user, login, logout }}>
      <Login />
    </AuthContext.Provider>
  );

  // Parse route
  const rowMatch = route.match(/#\/rows\/([a-f0-9-]+)/);
  const rowId = rowMatch ? rowMatch[1] : null;

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      <div className="app">
        <Sidebar route={route} logout={logout} user={user} />
        <main className="main-content">
          {route === "#/upload" ? <Upload /> :
           rowId ? <RowDetail rowId={rowId} /> :
           <Dashboard />}
        </main>
      </div>
    </AuthContext.Provider>
  );
}

function Sidebar({ route, logout, user }) {
  const links = [
    { hash: "#/", label: "Dashboard", icon: "⬡" },
    { hash: "#/upload", label: "Upload Data", icon: "⬆" },
  ];
  return (
    <aside className="sidebar">
      <div className="sidebar-logo">breathe<span>ESG</span></div>
      <nav className="sidebar-nav">
        {links.map(l => (
          <a
            key={l.hash}
            href={l.hash}
            className={`nav-link ${route === l.hash ? "active" : ""}`}
          >
            <span className="nav-icon">{l.icon}</span>
            {l.label}
          </a>
        ))}
      </nav>
      <div className="sidebar-footer">
        <div className="user-pill">
          <span className="user-avatar">{user?.username?.[0]?.toUpperCase()}</span>
          <div className="user-info">
            <div className="user-name">{user?.username}</div>
            <div className="user-role">{user?.role}</div>
          </div>
        </div>
        <button className="logout-btn" onClick={logout}>Sign out</button>
      </div>
    </aside>
  );
}
