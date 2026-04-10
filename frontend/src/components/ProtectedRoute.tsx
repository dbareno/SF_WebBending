import React from 'react';
import { Navigate, useLocation, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface ProtectedRouteProps {
  allowedRole?: 'ADMINISTRATIVO' | 'OPERATIVO';
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ allowedRole }) => {
  const { isAuthenticated, user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-[hsl(var(--color-bg-primary))]">
        <div className="text-[hsl(var(--color-text-primary))] text-xl font-semibold animate-pulse">
          Validando sesión...
        </div>
      </div>
    );
  }

  // 1. Si no está autenticado, siempre al login guardando la ruta intentada
  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // 2. Si se especifica un rol requerido y el usuario no lo tiene, rebotarlo
  if (allowedRole && user.rol !== allowedRole) {
    // Redirigir a sus respectivas vistas por defecto según su rol real
    if (user.rol === 'ADMINISTRATIVO') {
      return <Navigate to="/" replace />;
    } else if (user.rol === 'OPERATIVO') {
      return <Navigate to="/operativo" replace />;
    }
  }

  // 3. Usuario está autenticado y cumple requisito de rol
  return <Outlet />;
};
