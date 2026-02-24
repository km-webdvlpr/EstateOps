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
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-2xl border border-neutral-800 bg-neutral-900 p-6 shadow">
        <div className="text-2xl font-semibold tracking-tight">Sign in</div>
        {allowDemoUsers && (
          <div className="mt-1 text-sm text-neutral-400">
            Local demo password: <span className="font-mono">Password123!</span>
          </div>
        )}

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div>
            <label className="text-sm text-neutral-300">Username</label>
            <input
              className="mt-1 w-full rounded-xl bg-neutral-950 border border-neutral-800 px-3 py-2 outline-none focus:border-neutral-600"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>

          <div>
            <label className="text-sm text-neutral-300">Password</label>
            <input
              type="password"
              className="mt-1 w-full rounded-xl bg-neutral-950 border border-neutral-800 px-3 py-2 outline-none focus:border-neutral-600"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {err && <div className="text-sm text-red-400">{err}</div>}

          <button
            disabled={loading}
            className="w-full rounded-xl bg-neutral-100 text-neutral-900 font-semibold py-2 disabled:opacity-60"
          >
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>

        {allowDemoUsers && <div className="mt-4 text-xs text-neutral-500">Local demo users include analyst and admin.</div>}
        <div className="mt-2 text-xs text-neutral-500">
          Family case updates: <Link to="/track">Track a case</Link>
        </div>
      </div>
    </div>
  );
}
