import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../lib/auth";

export default function Protected() {
  const { session } = useAuth();
  const location = useLocation();

  if (!session) {
    return <Navigate to="/accedi" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
