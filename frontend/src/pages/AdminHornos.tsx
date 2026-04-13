import { useState, useEffect, useCallback, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
    Lock,
    LogIn,
    LogOut,
    Wifi,
    WifiOff,
    ChevronUp,
    ChevronDown,
    Square,
    Power,
    AlertTriangle,
    CheckCircle2,
    XCircle,
    Info,
    ChevronRight,
    Wrench,
    Flame,
    Loader2,
    X,
    Radio,
    Eye,
    Pencil,
} from 'lucide-react'
import {
    listarHornos,
    getEstadoHorno,
    conectarHorno,
    desconectarHorno,
    toggleSubir,
    toggleBajar,
    apagarPuerta,
    apagarTodo,
    toggleExtraParam,
    writeExtraParam,
    getLogs,
    type HornoResumen,
    type EstadoHorno,
    type PuertaEstado,
    type LogEntry,
    type ExtraParamConfig,
} from '../services/hornosService'

// ═══════════════════════════════════════════════════════════════════════════════
// Toast notification system
// ═══════════════════════════════════════════════════════════════════════════════

interface ToastMessage {
    id: number
    type: 'success' | 'error' | 'info' | 'warning'
    text: string
}

let toastId = 0

function ToastContainer({ toasts, onDismiss }: { toasts: ToastMessage[]; onDismiss: (id: number) => void }) {
    return (
        <div className="fixed top-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
            <AnimatePresence>
                {toasts.map((t) => (
                    <motion.div
                        key={t.id}
                        initial={{ opacity: 0, x: 80, scale: 0.95 }}
                        animate={{ opacity: 1, x: 0, scale: 1 }}
                        exit={{ opacity: 0, x: 80, scale: 0.95 }}
                        className={`flex items-start gap-3 px-4 py-3 rounded-xl shadow-xl border backdrop-blur-md ${
                            t.type === 'success'
                                ? 'bg-green-50/90 border-green-200 text-green-800'
                                : t.type === 'error'
                                ? 'bg-red-50/90 border-red-200 text-red-800'
                                : t.type === 'warning'
                                ? 'bg-yellow-50/90 border-yellow-200 text-yellow-800'
                                : 'bg-blue-50/90 border-blue-200 text-blue-800'
                        }`}
                    >
                        {t.type === 'success' && <CheckCircle2 className="w-5 h-5 text-green-500 shrink-0 mt-0.5" />}
                        {t.type === 'error' && <XCircle className="w-5 h-5 text-red-500 shrink-0 mt-0.5" />}
                        {t.type === 'warning' && <AlertTriangle className="w-5 h-5 text-yellow-500 shrink-0 mt-0.5" />}
                        {t.type === 'info' && <Info className="w-5 h-5 text-blue-500 shrink-0 mt-0.5" />}
                        <p className="text-sm font-medium flex-1">{t.text}</p>
                        <button onClick={() => onDismiss(t.id)} className="shrink-0 mt-0.5 hover:opacity-70">
                            <X className="w-4 h-4" />
                        </button>
                    </motion.div>
                ))}
            </AnimatePresence>
        </div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// PIN Access Screen
// ═══════════════════════════════════════════════════════════════════════════════

function PinScreen({ onSuccess }: { onSuccess: () => void }) {
    const [pin, setPin] = useState('')
    const [error, setError] = useState(false)
    const [shake, setShake] = useState(false)

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault()
        if (pin === 'admincol123') {
            sessionStorage.setItem('adminHornosAuth', 'true')
            onSuccess()
        } else {
            setError(true)
            setShake(true)
            setTimeout(() => setShake(false), 500)
        }
    }

    return (
        <div className="flex items-center justify-center min-h-[70vh]">
            <motion.div
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                className={`card p-8 w-full max-w-md ${shake ? 'animate-[shake_0.5s_ease-in-out]' : ''}`}
            >
                <div className="flex flex-col items-center mb-8">
                    <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[hsl(189,41%,68%)] to-[hsl(189,45%,50%)] flex items-center justify-center mb-4 shadow-lg shadow-[hsl(189,41%,68%)]/30">
                        <Lock className="w-8 h-8 text-white" />
                    </div>
                    <h2 className="text-2xl font-bold text-[hsl(var(--color-text-primary))]">Admin Hornos</h2>
                    <p className="text-sm text-[hsl(var(--color-text-muted))] mt-1">
                        Ingrese el código de acceso para continuar
                    </p>
                </div>

                <form onSubmit={handleSubmit} className="space-y-4">
                    <div>
                        <input
                            id="admin-hornos-pin"
                            type="password"
                            value={pin}
                            onChange={(e) => {
                                setPin(e.target.value)
                                setError(false)
                            }}
                            placeholder="Código de acceso"
                            autoFocus
                            className={`w-full px-4 py-3 rounded-lg border text-center text-lg tracking-[0.3em] font-mono transition-all duration-200
                                bg-[hsl(var(--color-bg-tertiary))]
                                ${error
                                    ? 'border-red-400 focus:ring-red-400/50'
                                    : 'border-[hsl(var(--color-border))] focus:ring-[hsl(var(--color-primary))]/50'
                                }
                                focus:outline-none focus:ring-2`}
                        />
                        {error && (
                            <motion.p
                                initial={{ opacity: 0, y: -5 }}
                                animate={{ opacity: 1, y: 0 }}
                                className="text-red-500 text-sm mt-2 text-center"
                            >
                                Código incorrecto. Intente de nuevo.
                            </motion.p>
                        )}
                    </div>
                    <button
                        type="submit"
                        className="btn btn-primary w-full py-3 flex items-center justify-center gap-2 text-base"
                    >
                        <LogIn className="w-5 h-5" />
                        Ingresar
                    </button>
                </form>
            </motion.div>
        </div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// Cabin Visualization (SVG)
// ═══════════════════════════════════════════════════════════════════════════════

const TOTAL_CABINS = 9

interface CabinProps {
    index: number
    puerta?: PuertaEstado
    connected: boolean
}

function CabinVisualization({ index, puerta, connected }: CabinProps) {
    const hasDatos = puerta !== undefined && connected
    const estado = puerta?.estado || 'Desconocido'

    // Door position: 0 = top (arriba), 1 = bottom (abajo), 0.5 = middle (moving)
    let doorY = 20
    if (hasDatos) {
        if (estado === 'Arriba') doorY = 8
        else if (estado === 'Abajo') doorY = 52
        else if (estado === 'En movimiento') doorY = 30
        else doorY = 30
    }

    const estadoColor = !hasDatos
        ? 'bg-gray-100 text-gray-400 border-gray-200'
        : estado === 'Arriba'
        ? 'bg-green-50 text-green-600 border-green-200'
        : estado === 'Abajo'
        ? 'bg-blue-50 text-blue-600 border-blue-200'
        : estado === 'En movimiento'
        ? 'bg-amber-50 text-amber-600 border-amber-200'
        : estado === 'Error sensor'
        ? 'bg-red-50 text-red-600 border-red-200'
        : 'bg-gray-100 text-gray-500 border-gray-200'

    const label = puerta?.nombre || `Cabina ${index + 1}`

    return (
        <div className="flex flex-col items-center">
            <svg width="80" height="100" viewBox="0 0 80 100" className="drop-shadow-md">
                {/* Cabin body */}
                <rect
                    x="4" y="4" width="72" height="92" rx="6"
                    fill={hasDatos ? '#f8fafc' : '#f1f5f9'}
                    stroke={hasDatos ? '#94a3b8' : '#cbd5e1'}
                    strokeWidth="2"
                />

                {/* Inner rails */}
                <line x1="14" y1="8" x2="14" y2="92" stroke="#e2e8f0" strokeWidth="1.5" />
                <line x1="66" y1="8" x2="66" y2="92" stroke="#e2e8f0" strokeWidth="1.5" />

                {/* Sensor ARRIBA (top) */}
                <circle
                    cx="40" cy="14" r="5"
                    fill={hasDatos && estado === 'Arriba' ? '#22c55e' : '#d1d5db'}
                    stroke={hasDatos && estado === 'Arriba' ? '#16a34a' : '#9ca3af'}
                    strokeWidth="1.5"
                >
                    {hasDatos && estado === 'Arriba' && (
                        <animate attributeName="opacity" values="1;0.5;1" dur="2s" repeatCount="indefinite" />
                    )}
                </circle>

                {/* Sensor ABAJO (bottom) */}
                <circle
                    cx="40" cy="86" r="5"
                    fill={hasDatos && estado === 'Abajo' ? '#3b82f6' : '#d1d5db'}
                    stroke={hasDatos && estado === 'Abajo' ? '#2563eb' : '#9ca3af'}
                    strokeWidth="1.5"
                >
                    {hasDatos && estado === 'Abajo' && (
                        <animate attributeName="opacity" values="1;0.5;1" dur="2s" repeatCount="indefinite" />
                    )}
                </circle>

                {/* Door (animated rect) */}
                <rect
                    x="18" width="44" height="30" rx="3"
                    fill={
                        !hasDatos ? '#e2e8f0'
                            : estado === 'Error sensor' ? '#fecaca'
                            : '#8FC5CF'
                    }
                    fillOpacity={hasDatos ? 0.7 : 0.5}
                    stroke={
                        !hasDatos ? '#cbd5e1'
                            : estado === 'Error sensor' ? '#f87171'
                            : '#6ba8b3'
                    }
                    strokeWidth="1.5"
                    style={{
                        transform: `translateY(${doorY}px)`,
                        transition: 'transform 0.4s ease',
                    }}
                />

                {/* Moving animation */}
                {hasDatos && estado === 'En movimiento' && (
                    <g>
                        <line x1="30" y1={doorY + 10} x2="50" y2={doorY + 10} stroke="#f59e0b" strokeWidth="2" strokeDasharray="4 2">
                            <animate attributeName="stroke-dashoffset" values="0;12" dur="0.6s" repeatCount="indefinite" />
                        </line>
                    </g>
                )}
            </svg>

            {/* Label */}
            <p className="text-xs font-medium mt-1 text-[hsl(var(--color-text-secondary))] text-center max-w-[90px] truncate" title={label}>
                {label}
            </p>

            {/* Status badge */}
            <span className={`mt-0.5 px-2 py-0.5 rounded-full text-[10px] font-semibold border ${estadoColor}`}>
                {hasDatos ? estado : 'Sin configurar'}
            </span>
        </div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// Door Control Card
// ═══════════════════════════════════════════════════════════════════════════════

interface DoorControlProps {
    hornoId: string
    puerta: PuertaEstado
    connected: boolean
    onToast: (type: ToastMessage['type'], text: string) => void
    onRefresh: () => void
}

function DoorControlCard({ hornoId, puerta, connected, onToast, onRefresh }: DoorControlProps) {
    const [loading, setLoading] = useState<string | null>(null)

    const handleToggleSubir = async () => {
        setLoading('subir')
        try {
            const res = await toggleSubir(hornoId, puerta.nombre)
            onToast(res.exito ? 'success' : 'error', res.mensaje)
            onRefresh()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoading(null)
        }
    }

    const handleToggleBajar = async () => {
        setLoading('bajar')
        try {
            const res = await toggleBajar(hornoId, puerta.nombre)
            onToast(res.exito ? 'success' : 'error', res.mensaje)
            onRefresh()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoading(null)
        }
    }

    const handleApagar = async () => {
        setLoading('apagar')
        try {
            const res = await apagarPuerta(hornoId, puerta.nombre)
            onToast(res.exito ? 'info' : 'error', res.mensaje)
            onRefresh()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoading(null)
        }
    }

    const estadoBadge = (() => {
        switch (puerta.estado) {
            case 'Arriba':
                return 'badge-success'
            case 'Abajo':
                return 'badge-info'
            case 'En movimiento':
                return 'badge-warning'
            case 'Error sensor':
                return 'badge-danger'
            default:
                return 'bg-gray-100 text-gray-500 border border-gray-200'
        }
    })()

    const disabled = !connected

    return (
        <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`card p-4 transition-all duration-200 ${disabled ? 'opacity-60' : 'hover:shadow-lg'}`}
        >
            {/* Header */}
            <div className="flex items-center justify-between mb-3">
                <div>
                    <h4 className="font-semibold text-sm text-[hsl(var(--color-text-primary))]">{puerta.nombre}</h4>
                    <p className="text-[10px] text-[hsl(var(--color-text-muted))] font-mono mt-0.5">
                        R: {puerta.coils.lectura_arriba}/{puerta.coils.lectura_abajo}
                        {' · '}W: {puerta.coils.cmd_subir}/{puerta.coils.cmd_bajar}
                    </p>
                </div>
                <span className={`badge ${estadoBadge}`}>{puerta.estado}</span>
            </div>

            {/* Toggle buttons */}
            <div className="flex gap-2 mb-2">
                <button
                    onClick={handleToggleSubir}
                    disabled={disabled || loading !== null}
                    className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 rounded-lg font-medium text-sm transition-all duration-200 border
                        ${puerta.subir_activo
                            ? 'bg-green-500 text-white border-green-600 shadow-md shadow-green-500/20 hover:bg-green-600'
                            : 'bg-white text-[hsl(var(--color-text-secondary))] border-[hsl(var(--color-border))] hover:border-green-400 hover:text-green-600'
                        }
                        disabled:opacity-50 disabled:cursor-not-allowed`}
                >
                    {loading === 'subir' ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                        <ChevronUp className="w-4 h-4" />
                    )}
                    SUBIR
                </button>
                <button
                    onClick={handleToggleBajar}
                    disabled={disabled || loading !== null}
                    className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 rounded-lg font-medium text-sm transition-all duration-200 border
                        ${puerta.bajar_activo
                            ? 'bg-green-500 text-white border-green-600 shadow-md shadow-green-500/20 hover:bg-green-600'
                            : 'bg-white text-[hsl(var(--color-text-secondary))] border-[hsl(var(--color-border))] hover:border-green-400 hover:text-green-600'
                        }
                        disabled:opacity-50 disabled:cursor-not-allowed`}
                >
                    {loading === 'bajar' ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                        <ChevronDown className="w-4 h-4" />
                    )}
                    BAJAR
                </button>
            </div>

            {/* Stop button */}
            <button
                onClick={handleApagar}
                disabled={disabled || loading !== null}
                className="w-full flex items-center justify-center gap-1.5 py-2 rounded-lg text-sm font-medium
                    bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))]
                    border border-[hsl(var(--color-border))] hover:bg-red-50 hover:text-red-600 hover:border-red-300
                    transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
            >
                {loading === 'apagar' ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                    <Square className="w-3.5 h-3.5" />
                )}
                Apagar
            </button>
        </motion.div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// Extra Controls (Arrastres — 2 columns)
// ═══════════════════════════════════════════════════════════════════════════════

interface ExtraControlsProps {
    hornoId: string
    extras: Record<string, any>
    config: Record<string, ExtraParamConfig>
    connected: boolean
    onToast: (type: ToastMessage['type'], text: string) => void
    onRefresh: () => void
}

function ExtraControlsCard({ hornoId, extras, config, connected, onToast, onRefresh }: ExtraControlsProps) {
    const [loadingKey, setLoadingKey] = useState<string | null>(null)

    const handleToggle = async (key: string) => {
        setLoadingKey(key)
        try {
            const res = await toggleExtraParam(hornoId, key)
            onToast(res.exito ? 'success' : 'error', res.mensaje)
            onRefresh()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoadingKey(null)
        }
    }

    if (!config || Object.keys(config).length === 0) return null

    // ── Agrupa por base: "Arrastre PC2 adelante" / "Arrastre PC2 atras" → grupo "Arrastre PC2"
    const groupMap = new Map<string, { key: string; cfg: ExtraParamConfig; dir: 'adelante' | 'atras' | 'other' }[]>()

    for (const [key, cfg] of Object.entries(config)) {
        const isAdelante = key.endsWith(' adelante')
        const isAtras = key.endsWith(' atras')
        const base = isAdelante
            ? key.slice(0, -' adelante'.length)
            : isAtras
            ? key.slice(0, -' atras'.length)
            : key
        const dir: 'adelante' | 'atras' | 'other' = isAdelante ? 'adelante' : isAtras ? 'atras' : 'other'
        if (!groupMap.has(base)) groupMap.set(base, [])
        groupMap.get(base)!.push({ key, cfg, dir })
    }

    // Ordenar: primero adelante, luego atras dentro de cada grupo
    const groups = Array.from(groupMap.entries()).map(([base, items]) => ({
        base,
        items: items.sort((a, b) => {
            const order = { adelante: 0, atras: 1, other: 2 }
            return order[a.dir] - order[b.dir]
        }),
    }))

    // Partir en 2 columnas: mitad izquierda, mitad derecha
    const half = Math.ceil(groups.length / 2)
    const col1 = groups.slice(0, half)
    const col2 = groups.slice(half)

    const renderGroup = (base: string, items: typeof groups[0]['items']) => (
        <div key={base} className="rounded-xl border border-[hsl(var(--color-border))] overflow-hidden">
            {/* Título del arrastre */}
            <div className="px-3 py-1.5 bg-[hsl(var(--color-bg-tertiary))] border-b border-[hsl(var(--color-border))]">
                <span className="text-[10px] font-bold uppercase text-[hsl(var(--color-text-secondary))] tracking-wide">
                    {base}
                </span>
            </div>
            {/* Filas adelante / atras */}
            <div className="divide-y divide-[hsl(var(--color-border))]">
                {items.map(({ key, cfg, dir }) => {
                    const value = extras[key] ?? false
                    const isWrite = cfg.mode === 'write'
                    const isLoading = loadingKey === key
                    const dirLabel = dir === 'adelante' ? '▶ Adelante' : dir === 'atras' ? '◀ Atrás' : cfg.label || key

                    return (
                        <div key={key} className={`flex items-center justify-between px-3 py-2 transition-colors ${value ? 'bg-green-50/40' : ''}`}>
                            {/* Dirección + LED */}
                            <div className="flex items-center gap-2 min-w-0">
                                <div className={`w-2 h-2 rounded-full shrink-0 transition-all duration-300 ${
                                    !connected ? 'bg-gray-300'
                                    : value ? 'bg-green-500 shadow-sm shadow-green-500/50'
                                    : 'bg-gray-200'
                                }`} />
                                <span className={`text-[11px] font-semibold truncate ${value ? 'text-green-700' : 'text-[hsl(var(--color-text-secondary))]'}`}>
                                    {dirLabel}
                                </span>
                            </div>

                            {/* Botón toggle */}
                            {isWrite && (
                                <button
                                    onClick={() => handleToggle(key)}
                                    disabled={!connected || loadingKey !== null}
                                    className={`shrink-0 ml-2 px-2.5 py-1 rounded-md text-[10px] font-bold border transition-all duration-200
                                        ${value
                                            ? 'bg-green-500 text-white border-green-600 shadow-sm shadow-green-500/30 hover:bg-green-600'
                                            : 'bg-white text-[hsl(var(--color-text-secondary))] border-[hsl(var(--color-border))] hover:border-green-400 hover:text-green-600'
                                        }
                                        disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1`}
                                >
                                    {isLoading
                                        ? <Loader2 className="w-3 h-3 animate-spin" />
                                        : value
                                        ? <Square className="w-2.5 h-2.5" />
                                        : <Power className="w-2.5 h-2.5" />
                                    }
                                    {value ? 'ON' : 'OFF'}
                                </button>
                            )}
                        </div>
                    )
                })}
            </div>
        </div>
    )

    return (
        <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`card p-4 mb-4 border-l-4 border-l-[hsl(189,45%,50%)] ${!connected ? 'opacity-60' : ''}`}
        >
            <h4 className="font-bold text-sm text-[hsl(var(--color-text-primary))] mb-3 flex items-center gap-2">
                <Wrench className="w-4 h-4 text-[hsl(189,45%,50%)]" />
                Control de Arrastres
            </h4>

            {/* 2 columnas */}
            <div className="grid grid-cols-2 gap-3">
                {/* Columna 1 */}
                <div className="space-y-2">
                    {col1.map(({ base, items }) => renderGroup(base, items))}
                </div>
                {/* Columna 2 */}
                <div className="space-y-2">
                    {col2.map(({ base, items }) => renderGroup(base, items))}
                </div>
            </div>
        </motion.div>
    )
}



// ═══════════════════════════════════════════════════════════════════════════════
// SF Registros Modal
// ═══════════════════════════════════════════════════════════════════════════════

interface SFModalProps {
    hornoId: string
    hornoNombre: string
    extras: Record<string, any>
    config: Record<string, ExtraParamConfig>
    connected: boolean
    onToast: (type: 'success' | 'error' | 'info' | 'warning', text: string) => void
    onRefresh: () => void
    onClose: () => void
}

function SFRegistrosModal({ hornoId, hornoNombre, extras, config, connected, onToast, onRefresh, onClose }: SFModalProps) {
    const [loadingKey, setLoadingKey] = useState<string | null>(null)

    const handleWrite = async (key: string, valor: boolean) => {
        setLoadingKey(key)
        try {
            const res = await writeExtraParam(hornoId, key, valor)
            onToast(res.exito ? 'success' : 'error', res.mensaje)
            onRefresh()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoadingKey(null)
        }
    }

    const sfEntries = Object.entries(config).filter(([key]) => key.startsWith('SF Registro'))

    return (
        <motion.div
            key="sf-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4"
            onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
        >
            <motion.div
                key="sf-modal"
                initial={{ opacity: 0, scale: 0.92, y: 30 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.92, y: 30 }}
                transition={{ type: 'spring', damping: 20, stiffness: 300 }}
                className="bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-2xl shadow-2xl w-full max-w-2xl max-h-[85vh] flex flex-col overflow-hidden"
            >
                {/* Header */}
                <div className="flex items-center justify-between px-6 py-4 border-b border-[hsl(var(--color-border))] bg-gradient-to-r from-[hsl(189,45%,50%)]/10 to-transparent">
                    <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-xl bg-[hsl(189,45%,50%)]/15 flex items-center justify-center">
                            <Radio className="w-5 h-5 text-[hsl(189,45%,50%)]" />
                        </div>
                        <div>
                            <h3 className="font-bold text-base text-[hsl(var(--color-text-primary))]">
                                Marcas SF — {hornoNombre}
                            </h3>
                            <p className="text-[11px] text-[hsl(var(--color-text-muted))]">
                                {sfEntries.length} registros configurados
                                {!connected && <span className="text-amber-500 ml-2">⚠ Sin conexión PLC</span>}
                            </p>
                        </div>
                    </div>
                    <button
                        onClick={onClose}
                        className="w-8 h-8 flex items-center justify-center rounded-lg text-[hsl(var(--color-text-muted))] hover:bg-[hsl(var(--color-bg-tertiary))] hover:text-[hsl(var(--color-text-primary))] transition-all"
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* Content */}
                <div className="overflow-y-auto scrollbar-thin flex-1 p-5 space-y-3">
                    {sfEntries.length === 0 ? (
                        <p className="text-center text-sm text-[hsl(var(--color-text-muted))] py-8">
                            No hay registros SF configurados.
                        </p>
                    ) : (
                        sfEntries.map(([key, cfg]) => {
                            const value = extras[key] ?? false
                            const isWrite = cfg.mode === 'write'
                            const isLoading = loadingKey === key

                            return (
                                <div
                                    key={key}
                                    className={`flex items-center justify-between p-4 rounded-xl border transition-all duration-200 ${
                                        value
                                            ? 'bg-green-50/60 border-green-200'
                                            : 'bg-[hsl(var(--color-bg-tertiary))] border-[hsl(var(--color-border))]'
                                    }`}
                                >
                                    {/* Label & meta */}
                                    <div className="flex items-start gap-3 min-w-0">
                                        <div className={`mt-0.5 w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                                            isWrite
                                                ? 'bg-blue-50 text-blue-500'
                                                : 'bg-purple-50 text-purple-500'
                                        }`}>
                                            {isWrite ? <Pencil className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                                        </div>
                                        <div className="min-w-0">
                                            <p className="text-xs font-semibold text-[hsl(var(--color-text-primary))] truncate">
                                                {cfg.label || key}
                                            </p>
                                            <p className="text-[10px] text-[hsl(var(--color-text-muted))] font-mono mt-0.5">
                                                Addr: {cfg.addr} · {cfg.type} · {isWrite ? 'escritura' : 'lectura'}
                                            </p>
                                        </div>
                                    </div>

                                    {/* Controls */}
                                    <div className="flex items-center gap-2 shrink-0 ml-3">
                                        {/* Estado visual LED */}
                                        <div className="flex items-center gap-1.5">
                                            <div className={`w-3 h-3 rounded-full shadow-sm transition-all duration-300 ${
                                                !connected
                                                    ? 'bg-gray-300'
                                                    : value
                                                    ? 'bg-green-500 shadow-green-400/50 animate-pulse'
                                                    : 'bg-gray-300'
                                            }`} />
                                            <span className={`text-[11px] font-black uppercase ${
                                                value ? 'text-green-600' : 'text-[hsl(var(--color-text-muted))]'
                                            }`}>
                                                {value ? 'ON' : 'OFF'}
                                            </span>
                                        </div>

                                        {/* Botones ON/OFF para escritura */}
                                        {isWrite && (
                                            <div className="flex gap-1.5">
                                                <button
                                                    onClick={() => handleWrite(key, true)}
                                                    disabled={!connected || isLoading}
                                                    className={`px-3 py-1.5 rounded-lg text-[11px] font-bold border transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1 ${
                                                        value && !isLoading
                                                            ? 'bg-green-500 text-white border-green-600 shadow-md shadow-green-500/30'
                                                            : 'bg-white text-green-600 border-green-300 hover:bg-green-50'
                                                    }`}
                                                >
                                                    {isLoading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Power className="w-3 h-3" />}
                                                    ON
                                                </button>
                                                <button
                                                    onClick={() => handleWrite(key, false)}
                                                    disabled={!connected || isLoading}
                                                    className={`px-3 py-1.5 rounded-lg text-[11px] font-bold border transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1 ${
                                                        !value && !isLoading
                                                            ? 'bg-gray-500 text-white border-gray-600 shadow-md shadow-gray-500/30'
                                                            : 'bg-white text-gray-500 border-gray-300 hover:bg-gray-50'
                                                    }`}
                                                >
                                                    {isLoading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Square className="w-3 h-3" />}
                                                    OFF
                                                </button>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            )
                        })
                    )}
                </div>

                {/* Footer */}
                <div className="px-6 py-3 border-t border-[hsl(var(--color-border))] flex items-center justify-between bg-[hsl(var(--color-bg-tertiary))]/50">
                    <p className="text-[10px] text-[hsl(var(--color-text-muted))]">
                        Los estados se actualizan automáticamente cada 2s
                    </p>
                    <button
                        onClick={onClose}
                        className="px-4 py-1.5 text-xs font-semibold rounded-lg bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors"
                    >
                        Cerrar
                    </button>
                </div>
            </motion.div>
        </motion.div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// Event Log Panel
// ═══════════════════════════════════════════════════════════════════════════════

function EventLog({ logs }: { logs: LogEntry[] }) {
    const [expanded, setExpanded] = useState(false)
    const displayedLogs = logs.slice(-50).reverse()

    const nivelColor = (nivel: string) => {
        switch (nivel.toLowerCase()) {
            case 'error':
                return 'text-red-600 bg-red-50'
            case 'warning':
                return 'text-amber-600 bg-amber-50'
            default:
                return 'text-blue-600 bg-blue-50'
        }
    }

    return (
        <div className="card mt-6 overflow-hidden">
            <button
                onClick={() => setExpanded(!expanded)}
                className="w-full flex items-center justify-between px-5 py-3 hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors"
            >
                <span className="font-semibold text-sm text-[hsl(var(--color-text-primary))]">
                    📋 Log de Eventos ({displayedLogs.length})
                </span>
                <ChevronRight
                    className={`w-4 h-4 text-[hsl(var(--color-text-muted))] transition-transform ${expanded ? 'rotate-90' : ''}`}
                />
            </button>

            <AnimatePresence>
                {expanded && (
                    <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: 'auto', opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        className="overflow-hidden"
                    >
                        <div className="max-h-64 overflow-y-auto scrollbar-thin border-t border-[hsl(var(--color-border))]">
                            {displayedLogs.length === 0 ? (
                                <p className="p-4 text-sm text-[hsl(var(--color-text-muted))] text-center">
                                    No hay eventos registrados aún.
                                </p>
                            ) : (
                                <table className="w-full text-xs">
                                    <thead className="bg-[hsl(var(--color-bg-tertiary))] sticky top-0">
                                        <tr>
                                            <th className="px-3 py-2 text-left font-semibold">Hora</th>
                                            <th className="px-3 py-2 text-left font-semibold">Nivel</th>
                                            <th className="px-3 py-2 text-left font-semibold">Puerta</th>
                                            <th className="px-3 py-2 text-left font-semibold">Mensaje</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {displayedLogs.map((log, i) => (
                                            <tr key={i} className="border-t border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))]/50">
                                                <td className="px-3 py-1.5 font-mono text-[hsl(var(--color-text-muted))]">{log.ts}</td>
                                                <td className="px-3 py-1.5">
                                                    <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${nivelColor(log.nivel)}`}>
                                                        {log.nivel}
                                                    </span>
                                                </td>
                                                <td className="px-3 py-1.5 text-[hsl(var(--color-text-secondary))]">{log.puerta}</td>
                                                <td className="px-3 py-1.5 text-[hsl(var(--color-text-primary))]">{log.msg}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            )}
                        </div>
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// Horno Panel (main control panel for an active horno)
// ═══════════════════════════════════════════════════════════════════════════════

interface HornoPanelProps {
    hornoId: string
    onToast: (type: ToastMessage['type'], text: string) => void
}

function HornoPanel({ hornoId, onToast }: HornoPanelProps) {
    const [estado, setEstado] = useState<EstadoHorno | null>(null)
    const [logs, setLogs] = useState<LogEntry[]>([])
    const [loadingConn, setLoadingConn] = useState(false)
    const [initialLoading, setInitialLoading] = useState(true)
    const [showSFModal, setShowSFModal] = useState(false)
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

    const fetchEstado = useCallback(async () => {
        try {
            const data = await getEstadoHorno(hornoId)
            setEstado(data)
        } catch {
            // silently fail during polling
        } finally {
            setInitialLoading(false)
        }
    }, [hornoId])

    const fetchLogs = useCallback(async () => {
        try {
            const data = await getLogs(hornoId)
            setLogs(data)
        } catch {
            // silent
        }
    }, [hornoId])

    // Start polling
    useEffect(() => {
        fetchEstado()
        fetchLogs()
        pollRef.current = setInterval(() => {
            fetchEstado()
            fetchLogs()
        }, 2000)
        return () => {
            if (pollRef.current) clearInterval(pollRef.current)
        }
    }, [fetchEstado, fetchLogs])

    const handleConectar = async () => {
        setLoadingConn(true)
        try {
            const res = await conectarHorno(hornoId)
            onToast(res.exito ? 'success' : 'error', res.mensaje)
            await fetchEstado()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoadingConn(false)
        }
    }

    const handleDesconectar = async () => {
        setLoadingConn(true)
        try {
            const res = await desconectarHorno(hornoId)
            onToast(res.exito ? 'success' : 'error', res.mensaje)
            await fetchEstado()
        } catch (err: any) {
            onToast('error', err.message)
        } finally {
            setLoadingConn(false)
        }
    }

    const handleApagarTodo = async () => {
        try {
            const res = await apagarTodo(hornoId)
            onToast(res.exito ? 'info' : 'error', res.mensaje)
            await fetchEstado()
        } catch (err: any) {
            onToast('error', err.message)
        }
    }

    if (initialLoading) {
        return (
            <div className="flex flex-col items-center justify-center py-20">
                <Loader2 className="w-10 h-10 animate-spin text-[hsl(var(--color-primary))]" />
                <p className="mt-3 text-sm text-[hsl(var(--color-text-muted))]">Cargando estado del horno…</p>
            </div>
        )
    }

    const connected = estado?.conectado ?? false
    const puertas = estado?.puertas ?? []

    return (
        <div className="space-y-6">
            {/* Connection bar */}
            <div className={`flex items-center justify-between p-4 rounded-xl border ${
                connected
                    ? 'bg-green-50/50 border-green-200'
                    : 'bg-amber-50/50 border-amber-200'
            }`}>
                <div className="flex items-center gap-3">
                    {connected ? (
                        <Wifi className="w-5 h-5 text-green-500" />
                    ) : (
                        <WifiOff className="w-5 h-5 text-amber-500" />
                    )}
                    <div>
                        <p className="font-semibold text-sm">
                            {connected ? 'PLC Conectado' : 'PLC Desconectado'}
                        </p>
                        <p className="text-xs text-[hsl(var(--color-text-muted))]">
                            {hornoId.replace('_', ' ').toUpperCase()}
                        </p>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    {connected ? (
                        <>
                            <button
                                onClick={handleApagarTodo}
                                className="btn text-sm px-3 py-1.5 bg-red-50 text-red-600 border border-red-200 hover:bg-red-100 transition-colors flex items-center gap-1.5"
                            >
                                <Power className="w-4 h-4" />
                                Apagar Todo
                            </button>
                            <button
                                onClick={handleDesconectar}
                                disabled={loadingConn}
                                className="btn text-sm px-3 py-1.5 bg-white text-[hsl(var(--color-text-secondary))] border border-[hsl(var(--color-border))] hover:bg-gray-50 transition-colors flex items-center gap-1.5"
                            >
                                {loadingConn ? <Loader2 className="w-4 h-4 animate-spin" /> : <WifiOff className="w-4 h-4" />}
                                Desconectar
                            </button>
                        </>
                    ) : (
                        <button
                            onClick={handleConectar}
                            disabled={loadingConn}
                            className="btn btn-primary text-sm px-4 py-1.5 flex items-center gap-1.5"
                        >
                            {loadingConn ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wifi className="w-4 h-4" />}
                            Conectar al PLC
                        </button>
                    )}
                </div>
            </div>

            {/* Disconnected warning */}
            {!connected && (
                <div className="flex items-center gap-3 p-4 rounded-xl bg-amber-50 border border-amber-200">
                    <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0" />
                    <p className="text-sm text-amber-800">
                        El PLC no está conectado. Conéctese para ver el estado de las puertas y enviar comandos.
                    </p>
                </div>
            )}

            {/* Main grid: Cabins + Controls */}
            <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
                {/* SF Registro button — encima de cabinas */}
                {estado?.extras_config && Object.keys(estado.extras_config).some(k => k.startsWith('SF Registro')) && (
                    <div className="flex justify-end mb-3">
                        <button
                            onClick={() => setShowSFModal(true)}
                            className="flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold border transition-all duration-200
                                bg-[hsl(189,45%,50%)]/10 text-[hsl(189,45%,45%)] border-[hsl(189,45%,50%)]/30
                                hover:bg-[hsl(189,45%,50%)]/20 hover:border-[hsl(189,45%,50%)]/60 hover:shadow-md"
                        >
                            <Radio className="w-4 h-4" />
                            Marcas SF Horno
                        </button>
                    </div>
                )}

                {/* Cabins visualization */}
                <div className="xl:col-span-3 card p-5">
                    <h3 className="text-base font-semibold mb-4 text-[hsl(var(--color-text-primary))]">
                        Visualización de Cabinas
                    </h3>
                    <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-5 gap-4 justify-items-center">
                        {Array.from({ length: TOTAL_CABINS }, (_, i) => (
                            <CabinVisualization
                                key={i}
                                index={i}
                                puerta={puertas[i]}
                                connected={connected}
                            />
                        ))}
                    </div>
                </div>

                {/* Control panels */}
                <div className="xl:col-span-2 space-y-3">
                    {/* Extra Params: solo arrastres (no SF) */}
                    {estado?.extras_config && Object.keys(estado.extras_config).some(k => !k.startsWith('SF Registro')) && (
                        <ExtraControlsCard
                            hornoId={hornoId}
                            extras={estado.extras || {}}
                            config={Object.fromEntries(
                                Object.entries(estado.extras_config).filter(([k]) => !k.startsWith('SF Registro'))
                            )}
                            connected={connected}
                            onToast={onToast}
                            onRefresh={fetchEstado}
                        />
                    )}

                    <h3 className="text-base font-semibold text-[hsl(var(--color-text-primary))]">
                        Control de Puertas
                    </h3>
                    <div className="max-h-[520px] overflow-y-auto scrollbar-thin space-y-3 pr-1">
                        {puertas.length === 0 ? (
                            <div className="card p-8 text-center">
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">
                                    {connected ? 'No hay puertas configuradas.' : 'Conéctese al PLC para ver las puertas.'}
                                </p>
                            </div>
                        ) : (
                            puertas.map((p) => (
                                <DoorControlCard
                                    key={p.nombre}
                                    hornoId={hornoId}
                                    puerta={p}
                                    connected={connected}
                                    onToast={onToast}
                                    onRefresh={fetchEstado}
                                />
                            ))
                        )}
                    </div>
                </div>
            </div>

            {/* Event log */}
            <EventLog logs={logs} />

            {/* SF Registros Modal */}
            <AnimatePresence>
                {showSFModal && estado?.extras_config && (
                    <SFRegistrosModal
                        hornoId={hornoId}
                        hornoNombre={hornoId.replace('_', ' ').toUpperCase()}
                        extras={estado.extras || {}}
                        config={estado.extras_config}
                        connected={connected}
                        onToast={onToast}
                        onRefresh={fetchEstado}
                        onClose={() => setShowSFModal(false)}
                    />
                )}
            </AnimatePresence>
        </div>
    )
}

// ═══════════════════════════════════════════════════════════════════════════════
// Main Page
// ═══════════════════════════════════════════════════════════════════════════════

export default function AdminHornos() {
    const [authed, setAuthed] = useState(() => sessionStorage.getItem('adminHornosAuth') === 'true')
    const [hornos, setHornos] = useState<HornoResumen[]>([])
    const [selected, setSelected] = useState<string | null>(null)
    const [loadingHornos, setLoadingHornos] = useState(true)
    const [toasts, setToasts] = useState<ToastMessage[]>([])

    const addToast = (type: ToastMessage['type'], text: string) => {
        const id = ++toastId
        setToasts((prev) => [...prev, { id, type, text }])
        setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000)
    }

    const dismissToast = (id: number) => {
        setToasts((prev) => prev.filter((t) => t.id !== id))
    }

    const handleLogout = () => {
        sessionStorage.removeItem('adminHornosAuth')
        setAuthed(false)
    }

    // Fetch hornos list
    useEffect(() => {
        if (!authed) return
        const fetchHornos = async () => {
            try {
                const data = await listarHornos()
                setHornos(data)
                // Auto-select first available horno
                const first = data.find((h) => h.disponible)
                if (first) setSelected(first.id)
            } catch (err: any) {
                addToast('error', err.message)
            } finally {
                setLoadingHornos(false)
            }
        }
        fetchHornos()
    }, [authed])

    if (!authed) {
        return (
            <>
                <ToastContainer toasts={toasts} onDismiss={dismissToast} />
                <PinScreen onSuccess={() => setAuthed(true)} />
            </>
        )
    }

    const selectedHorno = hornos.find((h) => h.id === selected)

    return (
        <>
            <ToastContainer toasts={toasts} onDismiss={dismissToast} />

            <div className="space-y-6">
                {/* Page Header */}
                <div className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold gradient-text">Admin Hornos</h1>
                        <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                            Control de puertas industriales vía Modbus/TCP
                        </p>
                    </div>
                    <button
                        onClick={handleLogout}
                        className="btn btn-secondary text-sm flex items-center gap-2"
                    >
                        <LogOut className="w-4 h-4" />
                        Cerrar sesión
                    </button>
                </div>

                {/* Horno selector tabs */}
                {loadingHornos ? (
                    <div className="flex items-center gap-3 py-4">
                        <Loader2 className="w-5 h-5 animate-spin text-[hsl(var(--color-primary))]" />
                        <span className="text-sm text-[hsl(var(--color-text-muted))]">Cargando hornos…</span>
                    </div>
                ) : (
                    <div className="flex gap-3 overflow-x-auto pb-1 scrollbar-thin">
                        {hornos.map((horno) => (
                            <button
                                key={horno.id}
                                onClick={() => setSelected(horno.id)}
                                className={`flex items-center gap-2.5 px-5 py-3 rounded-xl border transition-all duration-200 whitespace-nowrap shrink-0
                                    ${selected === horno.id
                                        ? 'bg-[hsl(var(--color-primary))] text-white border-[hsl(var(--color-primary))] shadow-lg shadow-[hsl(var(--color-primary))]/20'
                                        : horno.disponible
                                        ? 'bg-white text-[hsl(var(--color-text-primary))] border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-primary))] hover:shadow-md'
                                        : 'bg-gray-50 text-gray-400 border-gray-200 cursor-default'
                                    }`}
                            >
                                <Flame className={`w-5 h-5 ${selected === horno.id ? 'text-white' : horno.disponible ? 'text-[hsl(var(--color-primary))]' : 'text-gray-300'}`} />
                                <div className="text-left">
                                    <p className="font-semibold text-sm">{horno.nombre}</p>
                                    <p className={`text-[10px] ${selected === horno.id ? 'text-white/70' : 'text-[hsl(var(--color-text-muted))]'}`}>
                                        {horno.plc_ip}
                                    </p>
                                </div>
                                {!horno.disponible && (
                                    <Wrench className="w-4 h-4 text-gray-300 ml-1" />
                                )}
                            </button>
                        ))}
                    </div>
                )}

                {/* Content area */}
                {selected && selectedHorno && !selectedHorno.disponible && (
                    <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="card p-10 flex flex-col items-center text-center"
                    >
                        <div className="w-16 h-16 rounded-2xl bg-amber-50 flex items-center justify-center mb-4">
                            <Wrench className="w-8 h-8 text-amber-400" />
                        </div>
                        <h3 className="text-xl font-bold text-[hsl(var(--color-text-primary))]">
                            🔧 Se está trabajando en esta configuración
                        </h3>
                        <p className="text-sm text-[hsl(var(--color-text-muted))] mt-2 max-w-md">
                            El {selectedHorno.nombre} aún no está configurado para control remoto.
                            Próximamente estará disponible.
                        </p>
                    </motion.div>
                )}

                {selected && selectedHorno && selectedHorno.disponible && (
                    <HornoPanel
                        key={selected}
                        hornoId={selected}
                        onToast={addToast}
                    />
                )}
            </div>
        </>
    )
}
