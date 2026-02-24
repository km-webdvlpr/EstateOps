import { Suspense, lazy } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import RequireAuth from "./RequireAuth";

const Dashboard = lazy(() => import("../pages/Dashboard"));
const CaseDetail = lazy(() => import("../pages/CaseDetail"));
const Cases = lazy(() => import("../pages/Cases"));
const Login = lazy(() => import("../pages/Login"));
const Forbidden = lazy(() => import("../pages/Forbidden"));
const Admin = lazy(() => import("../pages/Admin"));
const TrackPage = lazy(() => import("../pages/Track"));

const INTERNAL_ROLES = [
  "ADMIN",
  "ANALYST",
  "CASE",
  "CASE_MANAGER",
  "EXEC",
  "EXECUTIVE",
  "OPS",
  "OPS_MANAGER",
  "REVIEW",
  "REVIEWER",
  "VIEWER",
];

function AppShell({ children }: { children: JSX.Element }) {
  const role = (localStorage.getItem("estateops_role") ?? "").toUpperCase();

  function logout() {
    localStorage.removeItem("estateops_token");
    localStorage.removeItem("estateops_role");
    localStorage.removeItem("estateops_org");
    window.location.assign("/login");
  }

  return (
    <div className="app-shell">
      <header className="shell-header">
        <div>
          <p className="shell-kicker">EstateOps Intelligence Platform</p>
          <h1 className="shell-title">Operations Dashboard</h1>
        </div>
        <p className="shell-description">Synthetic estate administration workflow insights</p>
      </header>

      <nav className="shell-nav">
        <NavLink to="/" end className={({ isActive }) => `shell-nav-link ${isActive ? "active" : ""}`}>
          Portfolio
        </NavLink>
        <NavLink to="/cases" className={({ isActive }) => `shell-nav-link ${isActive ? "active" : ""}`}>
          Cases
        </NavLink>
        {role === "ADMIN" && (
          <NavLink to="/admin" className={({ isActive }) => `shell-nav-link ${isActive ? "active" : ""}`}>
            Admin
          </NavLink>
        )}
        <button type="button" className="shell-nav-link" onClick={logout}>
          Sign out
        </button>
      </nav>

      <main className="app-main">{children}</main>
    </div>
  );
}

export default function App() {
  return (
    <Suspense fallback={<p className="muted">Loading page...</p>}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/forbidden" element={<Forbidden />} />
        <Route path="/track" element={<TrackPage />} />

        <Route
          path="/"
          element={
            <RequireAuth allowedRoles={INTERNAL_ROLES}>
              <AppShell>
                <Dashboard />
              </AppShell>
            </RequireAuth>
          }
        />
        <Route
          path="/cases"
          element={
            <RequireAuth allowedRoles={INTERNAL_ROLES}>
              <AppShell>
                <Cases />
              </AppShell>
            </RequireAuth>
          }
        />
        <Route
          path="/cases/:caseRef"
          element={
            <RequireAuth allowedRoles={INTERNAL_ROLES}>
              <AppShell>
                <CaseDetail />
              </AppShell>
            </RequireAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireAuth allowedRoles={["ADMIN"]}>
              <AppShell>
                <Admin />
              </AppShell>
            </RequireAuth>
          }
        />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
