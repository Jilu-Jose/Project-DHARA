import { Navigate, useLocation } from 'react-router-dom';
import type { ReactNode } from 'react';
import type { Role } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { Skeleton } from './ui';

export function ProtectedRoute({ children, roles = ['official', 'admin'] }: { children: ReactNode; roles?: Role[] }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <div className="container-x py-10"><Skeleton className="h-10 w-1/3" /><Skeleton className="mt-6 h-64" /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname)}`} replace />;
  if (!roles.includes(user.role)) {
    const label = roles.includes('admin') && !roles.includes('official') ? 'an admin account' : 'an official or admin account';
    return <div className="container-x py-16 text-center"><h1 className="text-2xl font-bold">Access restricted</h1><p className="mt-2 text-ink-soft">This area requires {label}.</p></div>;
  }
  return <>{children}</>;
}
