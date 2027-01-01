import React, { useEffect, useRef } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import type { UserRole } from "../types";
import { rememberPage } from "../utils/returnTo";

export const ProtectedRoute: React.FC<{ roles?: UserRole[]; children: React.ReactNode }> = ({ roles, children }) => {
  const { user, loading } = useAuth();
  const { pathname, search } = useLocation();
  const wanted = useRef(pathname + search).current; // the first page: the address has changed by the time the effect runs
  const wasSignedIn = useRef(false);
  useEffect(() => {
    if (user) wasSignedIn.current = true;
    else if (!loading && !wasSignedIn.current) rememberPage(wanted); // not after signing out
  }, [user, loading, wanted]);
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return <>{children}</>;
};
