import { Bell, Search, User } from 'lucide-react'
import { format } from 'date-fns'
import { es } from 'date-fns/locale/es'
import { useState, useEffect } from 'react'

export default function Header() {
    const [currentTime, setCurrentTime] = useState(new Date())

    useEffect(() => {
        const timer = setInterval(() => setCurrentTime(new Date()), 1000)
        return () => clearInterval(timer)
    }, [])

    return (
        <header className="h-16 bg-white/95 backdrop-blur-md border-b border-[hsl(var(--color-border))] flex items-center justify-between px-6 shadow-sm">
            {/* Search */}
            <div className="flex-1 max-w-xl">
                <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[hsl(var(--color-text-muted))]" />
                    <input
                        type="text"
                        placeholder="Buscar en el sistema..."
                        className="w-full pl-10 pr-4 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 transition-all"
                    />
                </div>
            </div>

            {/* Right Section */}
            <div className="flex items-center gap-4 ml-6">
                {/* Time */}
                <div className="hidden md:block text-right">
                    <p className="text-sm font-medium">
                        {format(currentTime, "HH:mm:ss", { locale: es })}
                    </p>
                    <p className="text-xs text-[hsl(var(--color-text-muted))]">
                        {format(currentTime, "dd MMM yyyy", { locale: es })}
                    </p>
                </div>

                {/* Notifications */}
                <button className="relative p-2 rounded-lg hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors">
                    <Bell className="w-5 h-5" />
                    <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-red-500 rounded-full"></span>
                </button>

                {/* User */}
                <button className="flex items-center gap-2 px-3 py-1.5 rounded-lg hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors">
                    <div className="w-8 h-8 rounded-full bg-gradient-to-br from-[hsl(189,41%,68%)] to-[hsl(189,45%,50%)] flex items-center justify-center">
                        <User className="w-4 h-4 text-white" />
                    </div>
                    <span className="text-sm font-medium hidden lg:block">Operador</span>
                </button>
            </div>
        </header>
    )
}
