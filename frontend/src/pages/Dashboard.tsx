import { useState } from 'react'
import {
    Activity,
    TrendingUp,
    AlertTriangle,
    Zap,
    Package,
    Flame,
    BarChart3,
    Clock
} from 'lucide-react'
import { motion } from 'framer-motion'

export default function Dashboard() {
    const [stats] = useState({
        production: { current: 145, target: 200, unit: 'pzas/día' },
        efficiency: { value: 87.5, trend: '+5.2%' },
        alerts: { count: 3, severity: 'warning' },
        energy: { current: 245, unit: 'kWh' },
    })

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Dashboard de Control</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Monitoreo en tiempo real del sistema SmartBending AI
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    <div className="px-4 py-2 rounded-lg bg-green-500/10 border border-green-500/20 flex items-center gap-2">
                        <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse"></div>
                        <span className="text-sm font-medium text-green-400">Sistema Operativo</span>
                    </div>
                </div>
            </div>

            {/* Stats Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <StatCard
                    title="Producción Actual"
                    value={stats.production.current}
                    total={stats.production.target}
                    unit={stats.production.unit}
                    icon={Activity}
                    color="blue"
                />
                <StatCard
                    title="Eficiencia Global"
                    value={stats.efficiency.value}
                    unit="%"
                    trend={stats.efficiency.trend}
                    icon={TrendingUp}
                    color="green"
                />
                <StatCard
                    title="Alertas Activas"
                    value={stats.alerts.count}
                    icon={AlertTriangle}
                    color="yellow"
                    badge={stats.alerts.severity}
                />
                <StatCard
                    title="Consumo Energético"
                    value={stats.energy.current}
                    unit={stats.energy.unit}
                    icon={Zap}
                    color="purple"
                />
            </div>

            {/* Main Content Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Production Chart */}
                <div className="lg:col-span-2 card p-6">
                    <div className="flex items-center justify-between mb-6">
                        <div>
                            <h2 className="text-xl font-semibold">Producción en Tiempo Real</h2>
                            <p className="text-sm text-[hsl(var(--color-text-muted))] mt-1">
                                Últimas 24 horas
                            </p>
                        </div>
                        <BarChart3 className="w-6 h-6 text-blue-400" />
                    </div>
                    <div className="h-64 flex items-center justify-center bg-[hsl(var(--color-bg-tertiary))] rounded-lg border border-[hsl(var(--color-border))]">
                        <p className="text-[hsl(var(--color-text-muted))]">Gráfico de producción (integrar con recharts)</p>
                    </div>
                </div>

                {/* System Status */}
                <div className="card p-6">
                    <div className="flex items-center justify-between mb-6">
                        <h2 className="text-xl font-semibold">Estado del Sistema</h2>
                        <Activity className="w-6 h-6 text-green-400" />
                    </div>
                    <div className="space-y-4">
                        <SystemStatus
                            name="Horno Principal"
                            status="active"
                            temp="685°C"
                            icon={Flame}
                        />
                        <SystemStatus
                            name="Buffer Inteligente"
                            status="active"
                            value="12/20 posiciones"
                            icon={Package}
                        />
                        <SystemStatus
                            name="Sistema de Visión"
                            status="active"
                            value="100% precisión"
                            icon={Activity}
                        />
                        <SystemStatus
                            name="Agentes IA"
                            status="active"
                            value="4 activos"
                            icon={Zap}
                        />
                    </div>
                </div>
            </div>

            {/* Alerts Panel */}
            <div className="card p-6">
                <div className="flex items-center justify-between mb-6">
                    <div>
                        <h2 className="text-xl font-semibold">Alertas Recientes</h2>
                        <p className="text-sm text-[hsl(var(--color-text-muted))] mt-1">
                            Últimas notificaciones del sistema
                        </p>
                    </div>
                    <AlertTriangle className="w-6 h-6 text-yellow-400" />
                </div>
                <div className="flex flex-col items-center justify-center p-8 bg-[hsl(var(--color-bg-tertiary))] rounded-lg border border-dashed border-[hsl(var(--color-border))] text-center">
                    <div className="w-12 h-12 rounded-full bg-yellow-500/10 flex items-center justify-center mb-4">
                        <AlertTriangle className="w-6 h-6 text-yellow-500" />
                    </div>
                    <p className="text-lg font-semibold text-[hsl(var(--color-text))]">Servicio de Alertas en Desarrollo</p>
                    <p className="text-sm text-[hsl(var(--color-text-muted))] mt-2 max-w-sm">
                        Estamos trabajando en la integración de alertas inteligentes en tiempo real. Los datos históricos y críticos aparecerán aquí próximamente.
                    </p>
                </div>
            </div>
        </div>
    )
}

// StatCard Component
interface StatCardProps {
    title: string
    value: number
    total?: number
    unit?: string
    trend?: string
    icon: React.ElementType
    color: 'blue' | 'green' | 'yellow' | 'purple'
    badge?: string
}

function StatCard({ title, value, total, unit, trend, icon: Icon, color, badge }: StatCardProps) {
    const colorClasses = {
        blue: 'from-blue-500 to-blue-600',
        green: 'from-green-500 to-green-600',
        yellow: 'from-yellow-500 to-yellow-600',
        purple: 'from-purple-500 to-purple-600',
    }

    return (
        <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="stat-card group"
        >
            <div className="flex items-start justify-between mb-4">
                <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colorClasses[color]} flex items-center justify-center shadow-lg`}>
                    <Icon className="w-6 h-6 text-white" />
                </div>
                {badge && (
                    <span className="badge badge-warning">{badge}</span>
                )}
            </div>

            <h3 className="text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                {title}
            </h3>

            <div className="flex items-baseline gap-2">
                <span className="text-3xl font-bold">
                    {value}{unit && <span className="text-xl ml-1">{unit}</span>}
                </span>
                {total && (
                    <span className="text-sm text-[hsl(var(--color-text-muted))]">
                        / {total}
                    </span>
                )}
            </div>

            {trend && (
                <div className="mt-2 flex items-center gap-1 text-sm text-green-400">
                    <TrendingUp className="w-4 h-4" />
                    <span>{trend}</span>
                </div>
            )}
        </motion.div>
    )
}

// SystemStatus Component
interface SystemStatusProps {
    name: string
    status: 'active' | 'warning' | 'error'
    temp?: string
    value?: string
    icon: React.ElementType
}

function SystemStatus({ name, status, temp, value, icon: Icon }: SystemStatusProps) {
    const statusColors = {
        active: 'bg-green-400',
        warning: 'bg-yellow-400',
        error: 'bg-red-400',
    }

    return (
        <div className="flex items-center justify-between p-3 rounded-lg bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-border-hover))] transition-colors">
            <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-[hsl(var(--color-bg-secondary))] flex items-center justify-center">
                    <Icon className="w-5 h-5 text-blue-400" />
                </div>
                <div>
                    <p className="font-medium text-sm">{name}</p>
                    {(temp || value) && (
                        <p className="text-xs text-[hsl(var(--color-text-muted))]">{temp || value}</p>
                    )}
                </div>
            </div>
            <div className={`w-2 h-2 rounded-full ${statusColors[status]} animate-pulse`}></div>
        </div>
    )
}

// Alert Component
interface AlertProps {
    type: 'info' | 'warning' | 'error'
    message: string
    time: string
}

function Alert({ type, message, time }: AlertProps) {
    const typeStyles = {
        info: 'border-blue-500/20 bg-blue-500/5',
        warning: 'border-yellow-500/20 bg-yellow-500/5',
        error: 'border-red-500/20 bg-red-500/5',
    }

    const iconColors = {
        info: 'text-blue-400',
        warning: 'text-yellow-400',
        error: 'text-red-400',
    }

    return (
        <div className={`p-4 rounded-lg border ${typeStyles[type]} flex items-start gap-3`}>
            <AlertTriangle className={`w-5 h-5 ${iconColors[type]} mt-0.5 flex-shrink-0`} />
            <div className="flex-1">
                <p className="text-sm font-medium">{message}</p>
                <div className="flex items-center gap-1.5 mt-1 text-xs text-[hsl(var(--color-text-muted))]">
                    <Clock className="w-3 h-3" />
                    <span>{time}</span>
                </div>
            </div>
        </div>
    )
}
