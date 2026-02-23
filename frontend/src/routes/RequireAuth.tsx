import { Navigate } from "react-router-dom";

type RequireAuthProps = {
  children: JSX.Element;
  allowedRoles?: string[];
};

export default function RequireAuth({ children, allowedRoles }: RequireAuthProps) {
  const token = localStorage.getItem("estateops_token");
  const role = (localStorage.getItem("estateops_role") ?? "").toUpperCase();

  if (!token) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.map((item) => item.toUpperCase()).includes(role)) {
    return <Navigate to="/forbidden" replace />;
  }

  return children;
}
