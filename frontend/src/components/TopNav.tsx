import { Link, useNavigate } from "react-router-dom";
import { setToken } from "../api/client";

export function TopNav() {
  const nav = useNavigate();
  const role = localStorage.getItem("estateops_role") || "";
  const org = localStorage.getItem("estateops_org") || "";

  return (
    <div className="sticky top-0 z-10 border-b border-neutral-900 bg-neutral-950/80 backdrop-blur">
      <div className="mx-auto max-w-6xl px-4 py-3 flex items-center justify-between">
        <Link to="/" className="font-semibold tracking-tight">
          EstateOps <span className="text-neutral-400">v1</span>
        </Link>

        <div className="flex items-center gap-3 text-sm">
          <div className="hidden md:block text-neutral-400">{org}</div>
          <div className="px-3 py-1 rounded-full border border-neutral-800 text-neutral-300">{role}</div>
          <button
            className="px-3 py-1 rounded-xl bg-neutral-100 text-neutral-900 font-semibold"
            onClick={() => {
              setToken(null);
              localStorage.removeItem("estateops_role");
              localStorage.removeItem("estateops_org");
              nav("/login");
            }}
          >
            Logout
          </button>
        </div>
      </div>
    </div>
  );
}
