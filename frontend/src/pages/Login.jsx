import { useState } from "react";
import { useAuth } from "../App";

export default function Login() {
  const { login } = useAuth();
  const [username, setUsername] = useState("analyst");
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(username, password);
    } catch (err) {
      setError("Invalid username or password");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-left">
        <div className="login-brand">
          <div className="brand-logo">breathe<span>ESG</span></div>
          <p className="brand-tagline">
            Enterprise emissions data — ingested, normalized, audit-ready.
          </p>
        </div>
        <div className="login-decoration">
          <div className="deco-circle c1" />
          <div className="deco-circle c2" />
          <div className="deco-circle c3" />
        </div>
      </div>
      <div className="login-right">
        <div className="login-card">
          <h1 className="login-title">Analyst Sign In</h1>
          <p className="login-sub">Sign in to review and approve emissions data</p>
          {error && <div className="login-error">{error}</div>}
          <form onSubmit={handleSubmit} className="login-form">
            <div className="form-group">
              <label>Username</label>
              <input
                type="text"
                value={username}
                onChange={e => setUsername(e.target.value)}
                placeholder="analyst"
                autoFocus
              />
            </div>
            <div className="form-group">
              <label>Password</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>
            <button type="submit" className="login-btn" disabled={loading}>
              {loading ? "Signing in…" : "Sign in →"}
            </button>
          </form>
          <div className="demo-hint">
            <span className="demo-badge">DEMO</span>
            Default: <code>analyst</code> / <code>demo1234</code>
          </div>
        </div>
      </div>
    </div>
  );
}
