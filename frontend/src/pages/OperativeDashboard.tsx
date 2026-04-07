import React from 'react';
import { useAuth } from '../context/AuthContext';
import { LogOut, Flame } from 'lucide-react';

export default function OperativeDashboard() {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen w-full bg-[hsl(var(--color-bg-primary))] flex flex-col">
      {/* Navbar Operativa */}
      <header className="h-16 bg-[hsl(var(--color-bg-secondary))] border-b border-[hsl(var(--color-border))] flex items-center justify-between px-6">
        <div className="flex items-center gap-3">
          <Flame className="text-[hsl(var(--color-primary))] w-6 h-6" />
          <h1 className="text-[hsl(var(--color-text-primary))] font-bold text-xl">
            SmartBending Operaciones
          </h1>
        </div>
        <button
          onClick={logout}
          className="flex items-center gap-2 px-4 py-2 text-[hsl(var(--color-text-secondary))] hover:text-[hsl(var(--color-danger))] hover:bg-[hsl(var(--color-bg-primary))] rounded-md transition-colors"
        >
          <LogOut size={18} />
          <span>Salir</span>
        </button>
      </header>

      {/* Main Content */}
      <main className="flex-1 flex flex-col items-center justify-center p-6">
        <div className="bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-xl p-10 max-w-2xl w-full text-center space-y-6 shadow-sm">
          
          <div className="w-20 h-20 mx-auto bg-[hsl(var(--color-primary))] bg-opacity-10 rounded-full flex items-center justify-center">
             <Flame className="text-[hsl(var(--color-primary))] w-10 h-10" />
          </div>

          <h2 className="text-3xl font-bold text-[hsl(var(--color-text-primary))]">
            Bienvenido operario {user?.nombre}
          </h2>
          
          <p className="text-[hsl(var(--color-text-secondary))] text-lg max-w-md mx-auto">
            El sistema de control autónomo está actualmente monitoreando tu equipo.
          </p>
          
          {/* Aquí se pueden montar futuras expansiones modulares */}
          <div className="grid grid-cols-2 gap-4 mt-8 pt-8 border-t border-[hsl(var(--color-border))]">
             <div className="bg-[hsl(var(--color-bg-primary))] p-4 rounded-lg border border-[hsl(var(--color-border))]">
                 <p className="text-[hsl(var(--color-text-muted))] text-sm uppercase tracking-wider font-semibold mb-1">Estado</p>
                 <p className="text-[hsl(var(--color-success))] font-medium flex items-center justify-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-[hsl(var(--color-success))] animate-pulse"></span>
                    En línea
                 </p>
             </div>
             <div className="bg-[hsl(var(--color-bg-primary))] p-4 rounded-lg border border-[hsl(var(--color-border))]">
                 <p className="text-[hsl(var(--color-text-muted))] text-sm uppercase tracking-wider font-semibold mb-1">Rol</p>
                 <p className="text-[hsl(var(--color-text-primary))] font-medium">{user?.rol}</p>
             </div>
          </div>
        </div>
      </main>
    </div>
  );
}
