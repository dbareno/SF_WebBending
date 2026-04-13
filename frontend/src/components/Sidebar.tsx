import { NavLink } from 'react-router-dom'
import {
    LayoutDashboard,
    Activity,
    AlertTriangle,
    Settings,
    Flame,
    Package,
    Database,
    ClipboardCheck,
    PieChart,
    Camera,
    ShieldCheck
} from 'lucide-react'

const navigation = [
    { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
    { name: 'Producción', href: '/production', icon: Activity },
    { name: 'Hornos en Línea', href: '/furnace', icon: Flame },
    { name: 'Auditor', href: '/auditor', icon: ClipboardCheck },
    { name: 'Consulta SAP', href: '/sap', icon: Database },
    { name: 'Buffer', href: '/buffer', icon: Package },
    { name: 'Alertas', href: '/alerts', icon: AlertTriangle },
    { name: 'Power BI', href: '/powerbi', icon: PieChart },
    { name: 'Curvado Autónomo', href: '/autonomous-bending', icon: Camera },
    { name: 'Admin Hornos', href: '/admin-hornos', icon: ShieldCheck },
    { name: 'Configuración', href: '/settings', icon: Settings },
]

export default function Sidebar() {
    return (
        <aside className="w-64 bg-white/95 backdrop-blur-md border-r border-[hsl(var(--color-border))] flex flex-col shadow-lg">
            {/* Logo */}
            <div className="h-20 flex items-center px-4 border-b border-[hsl(var(--color-border))]">
                <div className="flex items-center gap-3">
                    <img
                        src="/imgs/logo_agp.jpg"
                        alt="AGP Logo"
                        className="w-12 h-12 rounded-lg object-contain shadow-sm"
                    />
                    <div>
                        <h1 className="text-lg font-bold text-[hsl(var(--color-primary))]">SmartBending</h1>
                        <p className="text-xs text-[hsl(var(--color-text-muted))]">AI Control</p>
                    </div>
                </div>
            </div>

            {/* Navigation */}
            <nav className="flex-1 px-3 py-6 space-y-1 overflow-y-auto scrollbar-thin">
                {navigation.map((item) => (
                    <NavLink
                        key={item.name}
                        to={item.href}
                        className={({ isActive }) =>
                            `flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-200 ${isActive
                                ? 'bg-[hsl(var(--color-primary))] text-white shadow-lg shadow-blue-500/20'
                                : 'text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-tertiary))] hover:text-[hsl(var(--color-text-primary))]'
                            }`
                        }
                    >
                        <item.icon className="w-5 h-5" />
                        <span className="font-medium">{item.name}</span>
                    </NavLink>
                ))}
            </nav>

            {/* Footer */}
            <div className="p-4 border-t border-[hsl(var(--color-border))]">
                <div className="flex items-center gap-3 px-3 py-2">
                    <div className="w-8 h-8 rounded-full bg-gradient-to-br from-[hsl(189,41%,68%)] to-[hsl(189,45%,50%)] flex items-center justify-center text-xs font-bold text-white">
                        AI
                    </div>
                    <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate">Sistema Activo</p>
                        <div className="flex items-center gap-1.5">
                            <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse"></div>
                            <p className="text-xs text-[hsl(var(--color-text-muted))]">En línea</p>
                        </div>
                    </div>
                </div>
            </div>
        </aside>
    )
}
