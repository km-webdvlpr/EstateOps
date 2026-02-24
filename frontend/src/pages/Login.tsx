import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Link } from "react-router-dom";

import { ApiError, api, setToken } from "../api/client";
import type { TokenResponse } from "../api/types";

export default function Login() {
  const nav = useNavigate();
  const allowDemoUsers = (import.meta.env.VITE_ALLOW_DEMO_USERS ?? "true") === "true";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      const res = (await api.login(username, password)) as TokenResponse;
      setToken(res.access_token);
      localStorage.setItem("estateops_role", res.role);
      localStorage.setItem("estateops_org", res.org);
      nav("/");
    } catch (error) {
      let msg = "Unable to sign in right now. Please try again.";
      if (error instanceof ApiError) {
        if (error.status === 401) {
          msg = "Incorrect username or password. Please try again.";
        } else if (error.status === 429) {
          msg = "Too many attempts. Please wait a minute and try again.";
        } else {
          msg = "Unable to sign in right now. Please try again.";
        }
      }
      setErr(msg);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-title">Sign in</div>
        {allowDemoUsers && (
          <div className="login-demo-hint">
            Local demo password: <span className="font-mono">Password123!</span>
          </div>
        )}

        <form onSubmit={onSubmit} className="login-form">
          <div>
            <label className="login-label">Username</label>
            <input
              className="login-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>

          <div>
            <label className="login-label">Password</label>
            <input
              type="password"
              className="login-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {err && <div className="login-error">{err}</div>}

          <button
            disabled={loading}
            className="login-submit"
          >
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>

        {allowDemoUsers && <div className="login-footer">Local demo users include analyst and admin.</div>}
        <div className="login-footer">
          Family case updates: <Link to="/track">Track a case</Link>
        </div>
      </div>
    </div>
  );
}
