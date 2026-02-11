import { useState } from 'react'
import {
    Activity,
    Clock,
    CheckCircle2,
    PlayCircle,
    PauseCircle,
    Package,
    TrendingUp,
    Calendar,
    Filter,
    Download
} from 'lucide-react'
import { motion } from 'framer-motion'
import { format } from 'date-fns'
import { es } from 'date-fns/locale/es'

// Types
interface ProductionOrder {
    id: string
    orderNumber: string
    product: string
    quantity: number
    completed: number
    status: 'running' | 'paused' | 'completed' | 'pending'
    priority: 'high' | 'medium' | 'low'
    startTime: Date
    estimatedCompletion: Date
    currentPhase: string
}

export default function Production() {
    const [filter, setFilter] = useState<'all' | 'running' | 'completed' | 'pending'>('all')

    // Mock data - in real app, this would come from API
    const [orders] = useState<ProductionOrder[]>([
        {
            id: '1',
            orderNumber: 'ORD-2024-001',
            product: 'Vidrio Templado 6mm',
            quantity: 150,
            completed: 87,
            status: 'running',
            priority: 'high',
            startTime: new Date(2025, 10, 27, 8, 0),
            estimatedCompletion: new Date(2025, 10, 27, 16, 30),
            currentPhase: 'Curvado'
        },
        {
            id: '2',
            orderNumber: 'ORD-2024-002',
            product: 'Vidrio Laminado 8mm',
            quantity: 100,
            completed: 45,
            status: 'running',
            priority: 'medium',
            startTime: new Date(2025, 10, 27, 9, 30),
            estimatedCompletion: new Date(2025, 10, 27, 18, 0),
            currentPhase: 'Enfriamiento'
        },
        {
            id: '3',
            orderNumber: 'ORD-2024-003',
            product: 'Vidrio Curvo 10mm',
            quantity: 80,
            completed: 0,
            status: 'pending',
            priority: 'low',
            startTime: new Date(2025, 10, 27, 14, 0),
            estimatedCompletion: new Date(2025, 10, 27, 22, 0),
            currentPhase: 'En espera'
        },
        {
            id: '4',
            orderNumber: 'ORD-2024-000',
            product: 'Vidrio Templado 5mm',
            quantity: 200,
            completed: 200,
            status: 'completed',
            priority: 'high',
            startTime: new Date(2025, 10, 27, 6, 0),
            estimatedCompletion: new Date(2025, 10, 27, 14, 0),
            currentPhase: 'Completado'
        }
    ])

    const stats = {
        totalOrders: orders.length,
        activeOrders: orders.filter(o => o.status === 'running').length,
        completedToday: orders.filter(o => o.status === 'completed').length,
        totalProduced: orders.reduce((acc, o) => acc + o.completed, 0),
        efficiency: 87.5,
        avgCycleTime: 245
    }

    const filteredOrders = filter === 'all'
        ? orders
        : orders.filter(o => o.status === filter)

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Control de Producción</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Gestión y monitoreo de órdenes de producción
                    </p>
                </div>
                <div className="flex items-center gap-3">
                    <button className="btn btn-secondary flex items-center gap-2">
                        <Download className="w-4 h-4" />
                        Exportar Reporte
                    </button>
                    <button className="btn btn-primary flex items-center gap-2">
                        <PlayCircle className="w-4 h-4" />
                        Nueva Orden
                    </button>
                </div>
            </div>

            {/* Stats Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <ProductionStat
                    label="Órdenes Totales"
                    value={stats.totalOrders}
                    icon={Package}
                    color="blue"
                />
                <ProductionStat
                    label="Órdenes Activas"
                    value={stats.activeOrders}
                    icon={Activity}
                    color="green"
                    pulse
                />
                <ProductionStat
                    label="Completadas Hoy"
                    value={stats.completedToday}
                    icon={CheckCircle2}
                    color="purple"
                />
                <ProductionStat
                    label="Piezas Producidas"
                    value={stats.totalProduced}
                    icon={TrendingUp}
                    color="yellow"
                />
            </div>

            {/* Production Metrics */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="card p-6">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-semibold">Eficiencia Global</h3>
                        <TrendingUp className="w-5 h-5 text-green-400" />
                    </div>
                    <div className="flex items-end gap-2">
                        <span className="text-4xl font-bold">{stats.efficiency}%</span>
                        <span className="text-sm text-green-400 mb-1">+3.2%</span>
                    </div>
                    <div className="mt-4 h-2 bg-[hsl(var(--color-bg-tertiary))] rounded-full overflow-hidden">
                        <motion.div
                            initial={{ width: 0 }}
                            animate={{ width: `${stats.efficiency}%` }}
                            transition={{ duration: 1, ease: 'easeOut' }}
                            className="h-full bg-gradient-to-r from-green-500 to-emerald-400"
                        />
                    </div>
                </div>

                <div className="card p-6">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-semibold">Tiempo Promedio</h3>
                        <Clock className="w-5 h-5 text-blue-400" />
                    </div>
                    <div className="flex items-end gap-2">
                        <span className="text-4xl font-bold">{stats.avgCycleTime}</span>
                        <span className="text-sm text-[hsl(var(--color-text-muted))] mb-1">min/pieza</span>
                    </div>
                    <p className="text-sm text-[hsl(var(--color-text-secondary))] mt-2">
                        Ciclo de producción completo
                    </p>
                </div>

                <div className="card p-6">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-semibold">Producción del Día</h3>
                        <Calendar className="w-5 h-5 text-purple-400" />
                    </div>
                    <div className="flex items-end gap-2">
                        <span className="text-4xl font-bold">{stats.totalProduced}</span>
                        <span className="text-sm text-[hsl(var(--color-text-muted))] mb-1">piezas</span>
                    </div>
                    <p className="text-sm text-[hsl(var(--color-text-secondary))] mt-2">
                        Objetivo: 500 piezas
                    </p>
                </div>
            </div>

            {/* Filters */}
            <div className="flex items-center gap-3">
                <Filter className="w-5 h-5 text-[hsl(var(--color-text-muted))]" />
                <div className="flex gap-2">
                    {(['all', 'running', 'completed', 'pending'] as const).map((status) => (
                        <button
                            key={status}
                            onClick={() => setFilter(status)}
                            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${filter === status
                                ? 'bg-[hsl(var(--color-primary))] text-white'
                                : 'bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-elevated))]'
                                }`}
                        >
                            {status === 'all' ? 'Todas' : status === 'running' ? 'En Proceso' : status === 'completed' ? 'Completadas' : 'Pendientes'}
                        </button>
                    ))}
                </div>
            </div>

            {/* Orders List */}
            <div className="card p-6">
                <h2 className="text-xl font-semibold mb-6">Órdenes de Producción</h2>
                <div className="space-y-4">
                    {filteredOrders.map((order, index) => (
                        <motion.div
                            key={order.id}
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: index * 0.1 }}
                        >
                            <OrderCard order={order} />
                        </motion.div>
                    ))}
                    {filteredOrders.length === 0 && (
                        <div className="text-center py-12">
                            <Package className="w-16 h-16 text-[hsl(var(--color-text-muted))] mx-auto mb-4" />
                            <p className="text-[hsl(var(--color-text-secondary))]">
                                No hay órdenes con el filtro seleccionado
                            </p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}

// ProductionStat Component
interface ProductionStatProps {
    label: string
    value: number
    icon: React.ElementType
    color: 'blue' | 'green' | 'purple' | 'yellow'
    pulse?: boolean
}

function ProductionStat({ label, value, icon: Icon, color, pulse }: ProductionStatProps) {
    const colorClasses = {
        blue: 'from-blue-500 to-blue-600',
        green: 'from-green-500 to-green-600',
        purple: 'from-purple-500 to-purple-600',
        yellow: 'from-yellow-500 to-yellow-600',
    }

    return (
        <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card p-6 hover:shadow-xl transition-shadow"
        >
            <div className="flex items-center justify-between mb-4">
                <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colorClasses[color]} flex items-center justify-center shadow-lg ${pulse ? 'animate-pulse' : ''}`}>
                    <Icon className="w-6 h-6 text-white" />
                </div>
            </div>
            <p className="text-sm text-[hsl(var(--color-text-secondary))] mb-1">{label}</p>
            <p className="text-3xl font-bold">{value}</p>
        </motion.div>
    )
}

// OrderCard Component
interface OrderCardProps {
    order: ProductionOrder
}

function OrderCard({ order }: OrderCardProps) {
    const progress = (order.completed / order.quantity) * 100

    const statusConfig = {
        running: {
            icon: PlayCircle,
            color: 'text-green-400',
            bg: 'bg-green-500/10',
            border: 'border-green-500/20',
            label: 'En Proceso'
        },
        paused: {
            icon: PauseCircle,
            color: 'text-yellow-400',
            bg: 'bg-yellow-500/10',
            border: 'border-yellow-500/20',
            label: 'Pausado'
        },
        completed: {
            icon: CheckCircle2,
            color: 'text-blue-400',
            bg: 'bg-blue-500/10',
            border: 'border-blue-500/20',
            label: 'Completado'
        },
        pending: {
            icon: Clock,
            color: 'text-gray-400',
            bg: 'bg-gray-500/10',
            border: 'border-gray-500/20',
            label: 'Pendiente'
        }
    }

    const priorityConfig = {
        high: { color: 'text-red-400', label: 'Alta', dot: 'bg-red-400' },
        medium: { color: 'text-yellow-400', label: 'Media', dot: 'bg-yellow-400' },
        low: { color: 'text-gray-400', label: 'Baja', dot: 'bg-gray-400' }
    }

    const config = statusConfig[order.status]
    const priority = priorityConfig[order.priority]
    const StatusIcon = config.icon

    return (
        <div className="p-5 rounded-xl bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-border-hover))] transition-all">
            <div className="flex items-start justify-between mb-4">
                <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                        <h3 className="text-lg font-semibold">{order.orderNumber}</h3>
                        <span className={`px-3 py-1 rounded-full text-xs font-semibold ${config.bg} ${config.color} border ${config.border} flex items-center gap-1.5`}>
                            <StatusIcon className="w-3.5 h-3.5" />
                            {config.label}
                        </span>
                        <div className="flex items-center gap-1.5">
                            <div className={`w-2 h-2 rounded-full ${priority.dot}`}></div>
                            <span className={`text-xs font-medium ${priority.color}`}>
                                Prioridad {priority.label}
                            </span>
                        </div>
                    </div>
                    <p className="text-[hsl(var(--color-text-secondary))]">{order.product}</p>
                </div>
                <div className="text-right">
                    <p className="text-2xl font-bold">{order.completed}/{order.quantity}</p>
                    <p className="text-xs text-[hsl(var(--color-text-muted))]">piezas</p>
                </div>
            </div>

            {/* Progress Bar */}
            <div className="mb-4">
                <div className="flex items-center justify-between text-sm mb-2">
                    <span className="text-[hsl(var(--color-text-secondary))]">Progreso</span>
                    <span className="font-semibold">{progress.toFixed(1)}%</span>
                </div>
                <div className="h-2.5 bg-[hsl(var(--color-bg-secondary))] rounded-full overflow-hidden">
                    <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${progress}%` }}
                        transition={{ duration: 0.8, ease: 'easeOut' }}
                        className={`h-full ${order.status === 'completed'
                            ? 'bg-gradient-to-r from-blue-500 to-blue-400'
                            : 'bg-gradient-to-r from-green-500 to-emerald-400'
                            }`}
                    />
                </div>
            </div>

            {/* Details Grid */}
            <div className="grid grid-cols-3 gap-4 pt-4 border-t border-[hsl(var(--color-border))]">
                <div>
                    <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Inicio</p>
                    <p className="text-sm font-medium">{format(order.startTime, 'HH:mm', { locale: es })}</p>
                </div>
                <div>
                    <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Estimado</p>
                    <p className="text-sm font-medium">{format(order.estimatedCompletion, 'HH:mm', { locale: es })}</p>
                </div>
                <div>
                    <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Fase Actual</p>
                    <p className="text-sm font-medium">{order.currentPhase}</p>
                </div>
            </div>
        </div>
    )
}
