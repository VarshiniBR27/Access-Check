import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth";
import { LoadingScreen } from "./UI";

export default function ProtectedRoute({ children, admin = false }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <LoadingScreen />;
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  if (admin && !user.admin) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}
