import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { useNavigate, useLocation } from 'react-router-dom';
import { Flame, Loader2, AlertCircle } from 'lucide-react';
import api from '../lib/api';
import { useAuth, User } from '../context/AuthContext';

interface LoginResponse {
  success: boolean;
  data: User;
  token: string;
}

export default function Login() {
  const [nombre, setNombre] = useState('');
  const [clave, setClave] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();

  const from = (location.state as any)?.from?.pathname || null;

  const loginMutation = useMutation({
    mutationFn: async (): Promise<LoginResponse> => {
      const res = await api.post('/auth/login', { nombre, clave });
      return res.data;
    },
    onSuccess: (data) => {
      login(data.token, data.data);
      
      // Determine redirection based on intended route or role
      if (from && from !== '/login') {
        navigate(from, { replace: true });
      } else {
        if (data.data.rol === 'ADMINISTRATIVO') {
          navigate('/', { replace: true });
        } else {
          navigate('/operativo', { replace: true });
        }
      }
    },
    onError: (err: any) => {
      console.error('Login error', err);
      const msg = err.response?.data?.detail || 'Error de conexión con el servidor.';
      setErrorMsg(msg);
    }
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!nombre.trim() || !clave.trim()) {
      setErrorMsg('Por favor ingresa nombre y clave.');
      return;
    }
    setErrorMsg('');
    loginMutation.mutate();
  };

  return (
    <div className="min-h-screen bg-[hsl(var(--color-bg-primary))] flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="flex justify-center">
          <div className="w-16 h-16 bg-[hsl(var(--color-primary))] bg-opacity-10 rounded-full flex items-center justify-center">
            <Flame className="w-8 h-8 text-[hsl(var(--color-primary))]" />
          </div>
        </div>
        <h2 className="mt-6 text-center text-3xl font-extrabold text-[hsl(var(--color-text-primary))]">
          SmartBending Control
        </h2>
        <p className="mt-2 text-center text-sm text-[hsl(var(--color-text-secondary))]">
          Inicia sesión para continuar
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-[hsl(var(--color-bg-secondary))] py-8 px-4 shadow sm:rounded-lg sm:px-10 border border-[hsl(var(--color-border))]">
          <form className="space-y-6" onSubmit={handleSubmit}>
            
            {errorMsg && (
              <div className="bg-[hsl(var(--color-danger))] bg-opacity-10 border border-[hsl(var(--color-danger))] text-[hsl(var(--color-danger))] px-4 py-3 rounded-md flex items-start gap-3">
                <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                <span className="text-sm font-medium">{errorMsg}</span>
              </div>
            )}

            <div>
              <label htmlFor="nombre" className="block text-sm font-medium text-[hsl(var(--color-text-primary))]">
                Usuario / Horno
              </label>
              <div className="mt-1">
                <input
                  id="nombre"
                  name="nombre"
                  type="text"
                  required
                  value={nombre}
                  onChange={(e) => setNombre(e.target.value)}
                  className="appearance-none block w-full px-3 py-2 border border-[hsl(var(--color-border))] rounded-md shadow-sm placeholder-[hsl(var(--color-text-muted))] focus:outline-none focus:ring-[hsl(var(--color-primary))] focus:border-[hsl(var(--color-primary))] bg-[hsl(var(--color-bg-primary))] text-[hsl(var(--color-text-primary))] sm:text-sm"
                  placeholder="Ej. ADMIN o HORNO 2"
                />
              </div>
            </div>

            <div>
              <label htmlFor="clave" className="block text-sm font-medium text-[hsl(var(--color-text-primary))]">
                Contraseña
              </label>
              <div className="mt-1">
                <input
                  id="clave"
                  name="clave"
                  type="password"
                  required
                  value={clave}
                  onChange={(e) => setClave(e.target.value)}
                  className="appearance-none block w-full px-3 py-2 border border-[hsl(var(--color-border))] rounded-md shadow-sm placeholder-[hsl(var(--color-text-muted))] focus:outline-none focus:ring-[hsl(var(--color-primary))] focus:border-[hsl(var(--color-primary))] bg-[hsl(var(--color-bg-primary))] text-[hsl(var(--color-text-primary))] sm:text-sm"
                  placeholder="••••••••"
                />
              </div>
            </div>

            <div>
              <button
                type="submit"
                disabled={loginMutation.isPending}
                className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-[hsl(var(--color-primary))] hover:bg-opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-[hsl(var(--color-primary))] disabled:opacity-50 transition-colors"
                style={{ backgroundColor: 'hsl(var(--color-primary))' }} // Ensure visibility regardless of tailwind extraction issues
              >
                {loginMutation.isPending ? (
                  <span className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin" /> Validando...
                  </span>
                ) : (
                  "Iniciar sesión"
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
