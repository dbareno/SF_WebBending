import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Calendar, Flame, TrendingDown, Settings, Play, Loader2 } from 'lucide-react'
import { motion } from 'framer-motion'
import { format } from 'date-fns'
import api from '../lib/api'

import ThermalCycleChart from '../components/ThermalCycleChart'

// Types
interface Furnace {
    id: string
    name: string
    type: string
}

interface ProcessControlResult {
    success: boolean
    horno: string
    data?: Record<string, any>
    grafico_base64?: string
    series?: any[]
    error?: string
}

export default function ProcessControl() {
    const navigate = useNavigate()
    const [selectedFurnace, setSelectedFurnace] = useState<string>('01-HCV001')
    const [startDate, setStartDate] = useState<string>(
        format(new Date(new Date().setDate(new Date().getDate() - 1)), 'yyyy-MM-dd')
    )
    const [startTime, setStartTime] = useState<string>('00:00')
    const [endDate, setEndDate] = useState<string>(format(new Date(), 'yyyy-MM-dd'))
    const [endTime, setEndTime] = useState<string>('23:59')
    const [loading, setLoading] = useState(false)
    const [result, setResult] = useState<ProcessControlResult | null>(null)

    const furnaces: Furnace[] = [
        { id: '01-HCV001', name: 'Horno de Curvado 1', type: 'Curvado' },
        { id: '01-HCV002', name: 'Horno de Curvado 2', type: 'Curvado' },
        { id: '01-HCV10', name: 'Horno de Curvado 10', type: 'Curvado' },
        { id: '01-HCS01', name: 'Horno de Schoot S1', type: 'Schoot' },
        { id: '01-HCS02', name: 'Horno de Schoot S2', type: 'Schoot' },
        { id: '01-HCS03', name: 'Horno de Schoot S3', type: 'Schoot' },
    ]

    const handleAnalyze = async () => {
        setLoading(true)
        setResult(null)

        try {
            const start_time = `${startDate} ${startTime}:00`
            const end_time = `${endDate} ${endTime}:59`

            const endpoint = '/furnace/analyze-process-control'

            const response = await api.post(endpoint, {
                horno: selectedFurnace,
                start_time,
                end_time,
            })

            setResult(response.data)
        } catch (error: any) {
            console.error('Error analyzing:', error)
            setResult({
                success: false,
                horno: selectedFurnace,
                data: {},
                error: error.response?.data?.detail || 'Error al analizar control de proceso'
            })
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Control de Proceso</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Monitoreo y análisis del proceso de curvado
                    </p>
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-green-500/10 border border-green-500/20">
                    <Settings className="w-5 h-5 text-green-400" />
                    <span className="text-sm font-medium text-green-400">Control de Proceso</span>
                </div>
            </div>

            {/* Analysis Configuration */}
            <div className="card p-6">
                <h2 className="text-xl font-semibold mb-6">Configuración del Análisis</h2>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Furnace Selection */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            Seleccionar Horno
                        </label>
                        <select
                            value={selectedFurnace}
                            onChange={(e) => setSelectedFurnace(e.target.value)}
                            className="w-full px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                        >
                            {furnaces.map((furnace) => (
                                <option key={furnace.id} value={furnace.id}>
                                    {furnace.name} ({furnace.type})
                                </option>
                            ))}
                        </select>
                    </div>

                    {/* Analysis Type */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            Tipo de Análisis
                        </label>
                        <div className="flex gap-3">
                            <button
                                className="flex-1 px-4 py-3 rounded-lg font-medium transition-all bg-[hsl(var(--color-primary))] text-white"
                            >
                                <Settings className="w-4 h-4 inline mr-2" />
                                Control Proceso
                            </button>
                            <button
                                onClick={() => navigate('/furnace')}
                                className="flex-1 px-4 py-3 rounded-lg font-medium transition-all bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-elevated))]"
                            >
                                <Flame className="w-4 h-4 inline mr-2" />
                                Ciclos Térmicos
                            </button>
                            <button
                                onClick={() => navigate('/cooling')}
                                className="flex-1 px-4 py-3 rounded-lg font-medium transition-all bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-elevated))]"
                            >
                                <TrendingDown className="w-4 h-4 inline mr-2" />
                                Enfriamiento
                            </button>
                        </div>
                    </div>

                    {/* Date Range */}
                    <div className="lg:col-span-2">
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            Rango de Tiempo
                        </label>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {/* Start DateTime */}
                            <div className="space-y-2">
                                <label className="text-xs text-[hsl(var(--color-text-muted))]">Inicio</label>
                                <div className="flex gap-2">
                                    <input
                                        type="date"
                                        value={startDate}
                                        onChange={(e) => setStartDate(e.target.value)}
                                        className="flex-1 px-4 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                                    />
                                    <input
                                        type="time"
                                        value={startTime}
                                        onChange={(e) => setStartTime(e.target.value)}
                                        className="px-4 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                                    />
                                </div>
                            </div>

                            {/* End DateTime */}
                            <div className="space-y-2">
                                <label className="text-xs text-[hsl(var(--color-text-muted))]">Fin</label>
                                <div className="flex gap-2">
                                    <input
                                        type="date"
                                        value={endDate}
                                        onChange={(e) => setEndDate(e.target.value)}
                                        className="flex-1 px-4 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                                    />
                                    <input
                                        type="time"
                                        value={endTime}
                                        onChange={(e) => setEndTime(e.target.value)}
                                        className="px-4 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                                    />
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* Action Buttons */}
                    <div className="lg:col-span-2 flex gap-3">
                        <button
                            onClick={handleAnalyze}
                            disabled={loading}
                            className="btn btn-primary flex items-center gap-2"
                        >
                            {loading ? (
                                <>
                                    <Loader2 className="w-4 h-4 animate-spin" />
                                    Analizando...
                                </>
                            ) : (
                                <>
                                    <Play className="w-4 h-4" />
                                    Ejecutar Análisis
                                </>
                            )}
                        </button>
                    </div>
                </div>
            </div>

            {/* Results */}
            {result && (
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-6"
                >
                    {result.success ? (
                        <>
                            {/* Chart */}
                            <div className="card p-6">
                                <div className="flex items-center justify-between mb-4">
                                    <h2 className="text-xl font-semibold">Gráfico de Análisis</h2>
                                </div>

                                {result.series ? (
                                    <ThermalCycleChart
                                        data={result.series}
                                        title={`Control de Proceso - ${result.horno}`}
                                    />
                                ) : result.grafico_base64 ? (
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <img
                                            src={`data:image/png;base64,${result.grafico_base64}`}
                                            alt="Control de Proceso"
                                            className="w-full h-auto"
                                        />
                                    </div>
                                ) : null}
                            </div>

                            {/* Process Data */}
                            {result.data && Object.keys(result.data).length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">Datos del Proceso</h2>
                                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                                        {Object.entries(result.data).map(([key, value]: [string, any]) => (
                                            <div key={key} className="p-4 rounded-lg bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-border-hover))] transition-all">
                                                <h3 className="font-semibold text-sm mb-3 truncate" title={key}>
                                                    {key}
                                                </h3>
                                                <div className="text-sm text-[hsl(var(--color-text-muted))]">
                                                    {typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)}
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}
                        </>
                    ) : (
                        <div className="card p-6">
                            <div className="text-center py-12">
                                <div className="w-16 h-16 rounded-full bg-red-500/10 flex items-center justify-center mx-auto mb-4">
                                    <Settings className="w-8 h-8 text-red-400" />
                                </div>
                                <h3 className="text-lg font-semibold mb-2">Error en el Análisis</h3>
                                <p className="text-[hsl(var(--color-text-secondary))]">
                                    {result.error || 'No se pudo completar el análisis'}
                                </p>
                            </div>
                        </div>
                    )}
                </motion.div>
            )}

            {/* Empty State */}
            {!result && !loading && (
                <div className="card p-12">
                    <div className="text-center">
                        <div className="w-20 h-20 rounded-full bg-gradient-to-br from-green-500 to-emerald-500 flex items-center justify-center mx-auto mb-6">
                            <Settings className="w-10 h-10 text-white" />
                        </div>
                        <h3 className="text-xl font-semibold mb-2">Control de Proceso</h3>
                        <p className="text-[hsl(var(--color-text-secondary))] mb-6 max-w-md mx-auto">
                            Configura el horno y el rango de tiempo para analizar el control del proceso de curvado
                        </p>
                        <div className="flex items-center justify-center gap-8 text-sm text-[hsl(var(--color-text-muted))]">
                            <div className="flex items-center gap-2">
                                <Settings className="w-4 h-4" />
                                <span>Monitoreo Continuo</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <Flame className="w-4 h-4" />
                                <span>Control de Temperatura</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <Calendar className="w-4 h-4" />
                                <span>Análisis Histórico</span>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}
