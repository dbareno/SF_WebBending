import { useEffect, useCallback, useState } from 'react'
import { Flame, RefreshCw, Loader2, AlertCircle, Clock } from 'lucide-react'
import { motion } from 'framer-motion'
import { format, subHours } from 'date-fns'
import api from '../lib/api'
import ThermalCycleChart from '../components/ThermalCycleChart'

// ─── Helpers ────────────────────────────────────────────────────────────────

const fmtTime = (d: Date) => format(d, 'yyyy-MM-dd HH:mm:ss')
const fmtLabel = (d: Date) => format(d, 'dd/MM/yyyy HH:mm')

// ─── Types ──────────────────────────────────────────────────────────────────

interface HornoState {
    loading: boolean
    error: string | null
    series: any[] | null
    loadedAt: Date | null
    windowStart: Date | null
    windowEnd: Date | null
}

const emptyState = (): HornoState => ({
    loading: false,
    error: null,
    series: null,
    loadedAt: null,
    windowStart: null,
    windowEnd: null,
})

// ─── Batch furnace IDs ───────────────────────────────────────────────────────

const BATCH_FURNACES = [
    { id: '01-HCS01', name: 'Horno Schoot S1', hoursBack: 28 },
    { id: '01-HCS02', name: 'Horno Schoot S2', hoursBack: 28 },
    { id: '01-HCS03', name: 'Horno Schoot S3', hoursBack: 28 },
    { id: '01-HCV10', name: 'Horno 10',        hoursBack: 28 },
]

const CONTINUOUS_FURNACES = [
    { id: '01-HCV001', name: 'Horno 1', hoursBack: 12 },
    { id: '01-HCV002', name: 'Horno 2', hoursBack: 24 },
    { id: '01-HCV09',  name: 'Horno 9', hoursBack: 24 },
]

// ─── Single-furnace chart card ───────────────────────────────────────────────

function HornoCard({ name, state }: { name: string; state: HornoState }) {
    return (
        <div className="card overflow-hidden">
            {/* Header */}
            <div className="px-5 py-4 border-b border-[hsl(var(--color-border))] flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-orange-500 to-red-600 flex items-center justify-center flex-shrink-0">
                    <Flame className="w-4 h-4 text-white" />
                </div>
                <div>
                    <h3 className="font-semibold text-sm">{name}</h3>
                    {state.loadedAt && (
                        <p className="text-xs text-[hsl(var(--color-text-muted))]">
                            Cargado: {fmtLabel(state.loadedAt)}
                        </p>
                    )}
                </div>
                {state.loading && <Loader2 className="w-4 h-4 animate-spin text-orange-400 ml-auto" />}
            </div>

            {/* Content */}
            <div className="p-4">
                {state.loading && !state.series && (
                    <div className="flex flex-col items-center justify-center h-56 gap-3 text-[hsl(var(--color-text-muted))]">
                        <Loader2 className="w-8 h-8 animate-spin text-orange-400" />
                        <p className="text-sm">Cargando datos...</p>
                    </div>
                )}

                {state.error && !state.series && (
                    <div className="flex flex-col items-center justify-center h-56 gap-3 text-red-400">
                        <AlertCircle className="w-8 h-8" />
                        <p className="text-sm text-center">{state.error}</p>
                    </div>
                )}

                {state.series && (
                    <ThermalCycleChart
                        data={state.series}
                        title={name}
                    />
                )}
            </div>
        </div>
    )
}

// ─── Main component ───────────────────────────────────────────────────────────

export default function Furnace() {
    // State map: horno id → state
    const [hornoData, setHornoData] = useState<Record<string, HornoState>>(() => {
        const init: Record<string, HornoState> = {}
        ;[...BATCH_FURNACES, ...CONTINUOUS_FURNACES].forEach(h => {
            init[h.id] = emptyState()
        })
        return init
    })

    // ── Core fetch function ──────────────────────────────────────────────────
    const fetchHorno = useCallback(async (id: string, hoursBack: number) => {
        const now = new Date()
        const start = subHours(now, hoursBack)

        setHornoData(prev => ({
            ...prev,
            [id]: { ...prev[id], loading: true, error: null, windowStart: start, windowEnd: now },
        }))

        try {
            const res = await api.post('/furnace/analyze-cycles', {
                horno: id,
                start_time: fmtTime(start),
                end_time: fmtTime(now),
            })
            setHornoData(prev => ({
                ...prev,
                [id]: {
                    loading: false,
                    error: null,
                    series: res.data.series ?? null,
                    loadedAt: new Date(),
                    windowStart: start,
                    windowEnd: now,
                },
            }))
        } catch (err: any) {
            setHornoData(prev => ({
                ...prev,
                [id]: {
                    ...prev[id],
                    loading: false,
                    error: err.response?.data?.detail || 'Error al cargar datos',
                },
            }))
        }
    }, [])

    // ── Group refresh helpers ────────────────────────────────────────────────
    const refreshBatch = useCallback(() => {
        BATCH_FURNACES.forEach(h => fetchHorno(h.id, h.hoursBack))
    }, [fetchHorno])

    const refreshContinuous = useCallback((id: string, hoursBack: number) => {
        fetchHorno(id, hoursBack)
    }, [fetchHorno])

    // ── Load on mount (initial render = tab opened) ──────────────────────────
    useEffect(() => {
        refreshBatch()
        CONTINUOUS_FURNACES.forEach(h => fetchHorno(h.id, h.hoursBack))
    }, []) // eslint-disable-line react-hooks/exhaustive-deps

    // ── Helpers ──────────────────────────────────────────────────────────────
    const anyBatchLoading = BATCH_FURNACES.some(h => hornoData[h.id]?.loading)
    const windowNote = (ids: string[]) => {
        const first = hornoData[ids[0]]
        if (!first?.windowStart || !first?.windowEnd) return ''
        return `Ventana de datos: ${fmtLabel(first.windowStart)} → ${fmtLabel(first.windowEnd)}`
    }

    // ─────────────────────────────────────────────────────────────────────────
    return (
        <div className="space-y-10 pb-10">

            {/* ═══ Page title ══════════════════════════════════════════════ */}
            <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex items-center gap-4 pt-2"
            >
                <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-orange-500 to-red-600 flex items-center justify-center shadow-lg shadow-orange-500/20">
                    <Flame className="w-6 h-6 text-white" />
                </div>
                <div>
                    <h1 className="text-2xl font-bold">Dashboard Hornos Tiempo Real</h1>
                    <p className="text-sm text-[hsl(var(--color-text-muted))]">
                        Monitoreo de ciclos térmicos activos
                    </p>
                </div>
            </motion.div>

            {/* ═══ HORNOS BATCH ════════════════════════════════════════════ */}
            <section className="space-y-4">
                {/* Section header */}
                <div className="flex items-center justify-between">
                    <h2 className="text-lg font-semibold flex items-center gap-2">
                        <span className="w-2 h-6 rounded-full bg-gradient-to-b from-orange-400 to-red-500 inline-block" />
                        Hornos Batch
                    </h2>
                    <button
                        onClick={refreshBatch}
                        disabled={anyBatchLoading}
                        className="btn btn-secondary flex items-center gap-2 text-sm"
                    >
                        <RefreshCw className={`w-4 h-4 ${anyBatchLoading ? 'animate-spin' : ''}`} />
                        Actualizar Rampas
                    </button>
                </div>

                {/* 2×2 grid */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                    {BATCH_FURNACES.map((h, idx) => (
                        <motion.div
                            key={h.id}
                            initial={{ opacity: 0, y: 16 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: idx * 0.08 }}
                        >
                            <HornoCard name={h.name} state={hornoData[h.id]} />
                        </motion.div>
                    ))}
                </div>

                {/* Time window note */}
                {windowNote(BATCH_FURNACES.map(h => h.id)) && (
                    <p className="flex items-center gap-2 text-xs text-[hsl(var(--color-text-muted))] bg-[hsl(var(--color-bg-tertiary))] px-4 py-2 rounded-lg border border-[hsl(var(--color-border))]">
                        <Clock className="w-3.5 h-3.5 flex-shrink-0" />
                        {windowNote(BATCH_FURNACES.map(h => h.id))}
                        {' '}· Ventana de 28 horas hacia atrás
                    </p>
                )}
            </section>

            {/* ═══ HORNOS CONTINUOS ════════════════════════════════════════ */}
            <section className="space-y-6">
                <h2 className="text-lg font-semibold flex items-center gap-2">
                    <span className="w-2 h-6 rounded-full bg-gradient-to-b from-blue-400 to-indigo-500 inline-block" />
                    Hornos Continuos
                </h2>

                {CONTINUOUS_FURNACES.map((h, idx) => {
                    const state = hornoData[h.id]
                    return (
                        <motion.div
                            key={h.id}
                            initial={{ opacity: 0, y: 16 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: 0.1 + idx * 0.1 }}
                            className="space-y-2"
                        >
                            {/* Individual refresh button above each continuous furnace */}
                            <div className="flex items-center justify-between">
                                <span className="text-sm font-medium text-[hsl(var(--color-text-muted))]">
                                    {h.name}
                                </span>
                                <button
                                    onClick={() => refreshContinuous(h.id, h.hoursBack)}
                                    disabled={state?.loading}
                                    className="btn btn-secondary flex items-center gap-2 text-sm"
                                >
                                    <RefreshCw className={`w-4 h-4 ${state?.loading ? 'animate-spin' : ''}`} />
                                    Actualizar Rampas
                                </button>
                            </div>

                            {/* Full-width chart */}
                            <HornoCard name={h.name} state={state} />

                            {/* Time window note */}
                            {state?.windowStart && state?.windowEnd && (
                                <p className="flex items-center gap-2 text-xs text-[hsl(var(--color-text-muted))] bg-[hsl(var(--color-bg-tertiary))] px-4 py-2 rounded-lg border border-[hsl(var(--color-border))]">
                                    <Clock className="w-3.5 h-3.5 flex-shrink-0" />
                                    Ventana de datos: {fmtLabel(state.windowStart)} → {fmtLabel(state.windowEnd)}
                                    {' '}· Ventana de {h.hoursBack} horas hacia atrás
                                </p>
                            )}
                        </motion.div>
                    )
                })}
            </section>
        </div>
    )
}
