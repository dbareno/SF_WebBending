import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Calendar, Flame, TrendingDown, Snowflake, Loader2, Play, AlertTriangle, ThermometerSun, Clock, Settings } from 'lucide-react'
import { motion } from 'framer-motion'
import { format, addHours } from 'date-fns'
import api from '../lib/api'
import Plot from 'react-plotly.js'

// Types
interface Furnace {
    id: string
    name: string
    type: string
}

interface GradientRow {
    señal: string
    tiempo_inicio: string
    tiempo_fin: string
    temp_inicial: number
    temp_final: number
    delta_temp: number
    gradiente_C_min: number
}

interface AlertRow {
    tipo: string
    tiempo: string
    temp_ejecutada: number
    temp_limite: string
    limite_numerico: number
    delta: number
    severidad: string
}

interface ResultadoSeñal {
    gradientes_5min: any[]
    temp_10min: any[]
    gradiente_promedio: number | null
    gradiente_max: number | null
    num_gradientes: number
    es_señal_critica: boolean
}

interface AnalysisResult {
    success: boolean
    horno: string
    resultados: Record<string, ResultadoSeñal>
    grafico_base64?: string
    series: any[]
    ciclo_series: any[]
    alertas_curvado: AlertRow[]
    alertas_enf1: AlertRow[]
    gradientes_tabla: GradientRow[]
    resumen: {
        total_alertas_curvado: number
        total_alertas_enf1: number
        total_alertas: number
        total_gradientes: number
    }
    error?: string
}

export default function Cooling() {
    const navigate = useNavigate()
    const [selectedFurnace, setSelectedFurnace] = useState<string>('01-HCV001')
    const [startDate, setStartDate] = useState<string>(
        format(new Date(), 'yyyy-MM-dd')
    )
    const [startTime, setStartTime] = useState<string>(
        format(new Date(), 'HH:mm')
    )
    const [hoursToAnalyze, setHoursToAnalyze] = useState<number>(24)
    const [loading, setLoading] = useState(false)
    const [result, setResult] = useState<AnalysisResult | null>(null)
    const [expandedSignals, setExpandedSignals] = useState<Record<string, boolean>>({})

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
            // Calculate end time from the selected date/time
            const endDateTime = new Date(`${startDate}T${startTime}:00`)
            // Calculate start time by subtracting the hours (retrospective)
            const startDateTime = addHours(endDateTime, -hoursToAnalyze)

            const start_time = format(startDateTime, 'yyyy-MM-dd HH:mm:ss')
            const end_time = format(endDateTime, 'yyyy-MM-dd HH:mm:ss')

            const response = await api.post('/furnace/analyze-cooling', {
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
                resultados: {},
                series: [],
                ciclo_series: [],
                alertas_curvado: [],
                alertas_enf1: [],
                gradientes_tabla: [],
                resumen: { total_alertas_curvado: 0, total_alertas_enf1: 0, total_alertas: 0, total_gradientes: 0 },
                error: error.response?.data?.detail || 'Error al analizar enfriamiento'
            })
        } finally {
            setLoading(false)
        }
    }

    const toggleSignal = (signal: string) => {
        setExpandedSignals(prev => ({
            ...prev,
            [signal]: !prev[signal]
        }))
    }

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Control de Enfriamiento</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Análisis de curvas de enfriamiento con validación de estándares
                    </p>
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-500/10 border border-blue-500/20">
                    <Snowflake className="w-5 h-5 text-blue-400" />
                    <span className="text-sm font-medium text-blue-400">Sistema de Enfriamiento</span>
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

                    {/* Analysis Type - Navigation buttons */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            Tipo de Análisis
                        </label>
                        <div className="flex gap-3">
                            <button
                                onClick={() => navigate('/process-control')}
                                className="flex-1 px-4 py-3 rounded-lg font-medium transition-all bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-elevated))]"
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
                                className="flex-1 px-4 py-3 rounded-lg font-medium transition-all bg-[hsl(var(--color-primary))] text-white"
                            >
                                <TrendingDown className="w-4 h-4 inline mr-2" />
                                Enfriamiento
                            </button>
                        </div>
                    </div>

                    {/* Date and Time Selection */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            <Calendar className="w-4 h-4 inline mr-1" />
                            Fecha y Hora Final (Actual)
                        </label>
                        <div className="flex gap-2">
                            <input
                                type="date"
                                value={startDate}
                                onChange={(e) => setStartDate(e.target.value)}
                                className="flex-1 px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                            />
                            <input
                                type="time"
                                value={startTime}
                                onChange={(e) => setStartTime(e.target.value)}
                                className="px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                            />
                        </div>
                    </div>

                    {/* Hours to Analyze */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            <Clock className="w-4 h-4 inline mr-1" />
                            Horas Hacia Atrás
                        </label>
                        <input
                            type="number"
                            min={1}
                            max={500}
                            value={hoursToAnalyze}
                            onChange={(e) => setHoursToAnalyze(parseInt(e.target.value) || 24)}
                            className="w-full px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                        />
                    </div>

                    {/* Action Button */}
                    <div className="lg:col-span-2">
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
                                    Ejecutar Análisis de Enfriamiento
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
                            {/* Summary Metrics */}
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                                <div className="card p-6">
                                    <div className="flex items-center gap-3">
                                        <div className="w-12 h-12 rounded-full bg-red-500/10 flex items-center justify-center">
                                            <AlertTriangle className="w-6 h-6 text-red-400" />
                                        </div>
                                        <div>
                                            <p className="text-sm text-[hsl(var(--color-text-muted))]">Alertas Curvado</p>
                                            <p className="text-2xl font-bold text-red-400">{result.resumen.total_alertas_curvado}</p>
                                            <p className="text-xs text-[hsl(var(--color-text-muted))]">
                                                {result.resumen.total_alertas_curvado > 0 ? 'Incumplimientos' : 'Cumple'}
                                            </p>
                                        </div>
                                    </div>
                                </div>

                                <div className="card p-6">
                                    <div className="flex items-center gap-3">
                                        <div className="w-12 h-12 rounded-full bg-orange-500/10 flex items-center justify-center">
                                            <ThermometerSun className="w-6 h-6 text-orange-400" />
                                        </div>
                                        <div>
                                            <p className="text-sm text-[hsl(var(--color-text-muted))]">Alertas ENF1</p>
                                            <p className="text-2xl font-bold text-orange-400">{result.resumen.total_alertas_enf1}</p>
                                            <p className="text-xs text-[hsl(var(--color-text-muted))]">
                                                {result.resumen.total_alertas_enf1 > 0 ? 'Incumplimientos' : 'Cumple'}
                                            </p>
                                        </div>
                                    </div>
                                </div>

                                <div className="card p-6">
                                    <div className="flex items-center gap-3">
                                        <div className="w-12 h-12 rounded-full bg-yellow-500/10 flex items-center justify-center">
                                            <AlertTriangle className="w-6 h-6 text-yellow-400" />
                                        </div>
                                        <div>
                                            <p className="text-sm text-[hsl(var(--color-text-muted))]">Total Alertas</p>
                                            <p className="text-2xl font-bold text-yellow-400">{result.resumen.total_alertas}</p>
                                            <p className="text-xs text-[hsl(var(--color-text-muted))]">
                                                {result.resumen.total_alertas} incumplimientos detectados
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Ciclo Completo Chart */}
                            {result.ciclo_series && result.ciclo_series.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">🔄 Ciclo Analizado - Vista General</h2>
                                    <Plot
                                        data={result.ciclo_series.map((serie: any) => ({
                                            ...serie,
                                            line: { ...serie.line, width: 2.5 }
                                        })) as Plotly.Data[]}
                                        layout={{
                                            title: { text: `Ciclo Analizado - ${result.horno}` },
                                            xaxis: { title: { text: 'Tiempo' } },
                                            yaxis: { title: { text: 'Temperatura (°C)' } },
                                            height: 500,
                                            hovermode: 'x unified',
                                            showlegend: true,
                                            legend: { orientation: 'h', y: -0.2 },
                                            shapes: [
                                                {
                                                    type: 'line',
                                                    x0: 0, x1: 1, xref: 'paper',
                                                    y0: 450, y1: 450,
                                                    line: { color: 'red', width: 2, dash: 'dash' }
                                                }
                                            ],
                                            annotations: [
                                                {
                                                    x: 1, xref: 'paper', xanchor: 'left',
                                                    y: 450, yanchor: 'middle',
                                                    text: 'Límite 450°C',
                                                    showarrow: false,
                                                    font: { color: 'red', size: 10 }
                                                }
                                            ]
                                        }}
                                        config={{ responsive: true }}
                                        style={{ width: '100%' }}
                                    />
                                </div>
                            )}

                            {/* Alertas Chart */}
                            {(result.alertas_curvado.length > 0 || result.alertas_enf1.length > 0) && result.ciclo_series && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">⚠️ Alertas de Incumplimiento de Estándares</h2>
                                    <Plot
                                        data={[
                                            ...result.ciclo_series.map((serie: any) => ({
                                                ...serie,
                                                line: { ...serie.line, width: 2 }
                                            })),
                                            // Alertas Curvado
                                            ...(result.alertas_curvado.length > 0 ? [{
                                                x: result.alertas_curvado.map(a => a.tiempo),
                                                y: result.alertas_curvado.map(a => a.temp_ejecutada),
                                                mode: 'markers',
                                                name: '⚠️ Alertas Curvado',
                                                marker: { color: 'red', size: 15, symbol: 'circle', line: { color: 'darkred', width: 2 } },
                                                type: 'scatter'
                                            }] : []),
                                            // Alertas ENF1
                                            ...(result.alertas_enf1.length > 0 ? [{
                                                x: result.alertas_enf1.map(a => a.tiempo),
                                                y: result.alertas_enf1.map(a => a.temp_ejecutada),
                                                mode: 'markers',
                                                name: '⚠️ Alertas ENF1',
                                                marker: { color: 'orange', size: 15, symbol: 'diamond', line: { color: 'darkorange', width: 2 } },
                                                type: 'scatter'
                                            }] : [])
                                        ] as Plotly.Data[]}
                                        layout={{
                                            title: { text: 'Alertas de Incumplimiento de Estándares' },
                                            xaxis: { title: { text: 'Tiempo' } },
                                            yaxis: { title: { text: 'Temperatura (°C)' } },
                                            height: 500,
                                            hovermode: 'x unified',
                                            showlegend: true,
                                            legend: { orientation: 'h', y: -0.2 },
                                            shapes: [
                                                ...(result.alertas_curvado && result.alertas_curvado.length > 0 ? [{
                                                    type: 'line' as any, x0: 0, x1: 1, xref: 'paper' as any, 
                                                    y0: result.alertas_curvado[0].limite_numerico, y1: result.alertas_curvado[0].limite_numerico, 
                                                    line: { color: 'red', width: 1.5, dash: 'dash' as any }
                                                }] : []),
                                                ...(result.alertas_enf1 && result.alertas_enf1.length > 0 ? [{
                                                    type: 'line' as any, x0: 0, x1: 1, xref: 'paper' as any, 
                                                    y0: result.alertas_enf1[0].limite_numerico, y1: result.alertas_enf1[0].limite_numerico, 
                                                    line: { color: 'orange', width: 1.5, dash: 'dash' as any }
                                                }] : []),
                                                { type: 'line' as any, x0: 0, x1: 1, xref: 'paper' as any, y0: 450, y1: 450, line: { color: 'gray', width: 1, dash: 'dot' as any } }
                                            ],
                                            annotations: [
                                                ...(result.alertas_curvado && result.alertas_curvado.length > 0 ? [{
                                                    x: 0, xref: 'paper' as any, y: result.alertas_curvado[0].limite_numerico, 
                                                    text: `Curvado: ${result.alertas_curvado[0].temp_limite}`, 
                                                    showarrow: false, font: { color: 'red', size: 10 }
                                                }] : []),
                                                ...(result.alertas_enf1 && result.alertas_enf1.length > 0 ? [{
                                                    x: 1, xref: 'paper' as any, y: result.alertas_enf1[0].limite_numerico, 
                                                    text: `ENF1: ${result.alertas_enf1[0].temp_limite}`, 
                                                    showarrow: false, font: { color: 'orange', size: 10 }
                                                }] : [])
                                            ]
                                        }}
                                        config={{ responsive: true }}
                                        style={{ width: '100%' }}
                                    />
                                </div>
                            )}

                            {/* Interactive Temperature and Gradients Chart */}
                            {result.series && result.series.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">📊 Análisis Interactivo de Temperatura y Gradientes</h2>
                                    <Plot
                                        data={result.series as Plotly.Data[]}
                                        layout={{
                                            title: { text: `Análisis de Enfriamiento - ${result.horno}` },
                                            xaxis: { title: { text: 'Tiempo' } },
                                            yaxis: { title: { text: 'Temperatura (°C) / Gradiente (°C/min)' } },
                                            height: 600,
                                            hovermode: 'x unified',
                                            showlegend: true,
                                            legend: { orientation: 'v', y: 0.99, x: 1.02 },
                                            shapes: [
                                                { type: 'line', x0: 0, x1: 1, xref: 'paper', y0: 450, y1: 450, line: { color: 'red', width: 2, dash: 'dash' } }
                                            ]
                                        }}
                                        config={{ responsive: true }}
                                        style={{ width: '100%' }}
                                    />
                                </div>
                            )}

                            {/* Gradients Table */}
                            {result.gradientes_tabla && result.gradientes_tabla.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">📋 Detalle de Gradientes cada 5 minutos</h2>
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left py-3 px-4 font-semibold">Señal</th>
                                                    <th className="text-left py-3 px-4 font-semibold">Inicio</th>
                                                    <th className="text-left py-3 px-4 font-semibold">Fin</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Temp1 (°C)</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Temp2 (°C)</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Delta Temp</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Gradiente (°C/min)</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {result.gradientes_tabla.slice(0, 50).map((row, idx) => (
                                                    <tr key={idx} className="border-b border-[hsl(var(--color-border))] hover:bg-[hsl(var(--color-bg-tertiary))]">
                                                        <td className="py-2 px-4 truncate max-w-[200px]" title={row.señal}>{row.señal}</td>
                                                        <td className="py-2 px-4">{row.tiempo_inicio}</td>
                                                        <td className="py-2 px-4">{row.tiempo_fin}</td>
                                                        <td className="py-2 px-4 text-right">{row.temp_inicial}</td>
                                                        <td className="py-2 px-4 text-right">{row.temp_final}</td>
                                                        <td className="py-2 px-4 text-right">{row.delta_temp}</td>
                                                        <td className={`py-2 px-4 text-right font-semibold ${row.gradiente_C_min < 0 ? 'text-blue-400' : 'text-orange-400'}`}>
                                                            {row.gradiente_C_min}
                                                        </td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                        {result.gradientes_tabla.length > 50 && (
                                            <p className="text-sm text-[hsl(var(--color-text-muted))] mt-2 text-center">
                                                Mostrando 50 de {result.gradientes_tabla.length} registros
                                            </p>
                                        )}
                                    </div>
                                </div>
                            )}

                            {/* Alertas Curvado Table */}
                            {result.alertas_curvado && result.alertas_curvado.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4 text-red-400">🔴 Alertas de Curvado ({result.alertas_curvado[0]?.temp_limite || 'Límite no definido'})</h2>
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left py-3 px-4 font-semibold">Fecha/Hora</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Temp Ejecutada (°C)</th>
                                                    <th className="text-center py-3 px-4 font-semibold">Temp Límite</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Delta (°C)</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {result.alertas_curvado.slice(0, 20).map((row, idx) => (
                                                    <tr key={idx} className="border-b border-[hsl(var(--color-border))] hover:bg-red-500/5">
                                                        <td className="py-2 px-4">{new Date(row.tiempo).toLocaleString()}</td>
                                                        <td className="py-2 px-4 text-right text-red-400 font-semibold">{row.temp_ejecutada}</td>
                                                        <td className="py-2 px-4 text-center">{row.temp_limite}</td>
                                                        <td className="py-2 px-4 text-right">{row.delta}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            )}

                            {/* Alertas ENF1 Table */}
                            {result.alertas_enf1 && result.alertas_enf1.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4 text-orange-400">🟠 Alertas de Enfriamiento ({result.alertas_enf1[0]?.temp_limite || 'Límite no definido'})</h2>
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left py-3 px-4 font-semibold">Fecha/Hora</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Temp Ejecutada (°C)</th>
                                                    <th className="text-center py-3 px-4 font-semibold">Temp Límite</th>
                                                    <th className="text-right py-3 px-4 font-semibold">Delta (°C)</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {result.alertas_enf1.slice(0, 20).map((row, idx) => (
                                                    <tr key={idx} className="border-b border-[hsl(var(--color-border))] hover:bg-orange-500/5">
                                                        <td className="py-2 px-4">{new Date(row.tiempo).toLocaleString()}</td>
                                                        <td className="py-2 px-4 text-right text-orange-400 font-semibold">{row.temp_ejecutada}</td>
                                                        <td className="py-2 px-4 text-center">{row.temp_limite}</td>
                                                        <td className="py-2 px-4 text-right">{row.delta}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            )}

                            {/* Detailed Results by Signal */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4">📋 Resumen Detallado de Resultados</h2>
                                <div className="space-y-3">
                                    {Object.entries(result.resultados).map(([señal, datos]) => (
                                        <div key={señal} className="border border-[hsl(var(--color-border))] rounded-lg overflow-hidden">
                                            <button
                                                onClick={() => toggleSignal(señal)}
                                                className="w-full px-4 py-3 flex items-center justify-between bg-[hsl(var(--color-bg-tertiary))] hover:bg-[hsl(var(--color-bg-elevated))] transition-colors"
                                            >
                                                <span className="flex items-center gap-2">
                                                    <span>{datos.es_señal_critica ? '✓' : '○'}</span>
                                                    <span className="font-medium">{señal}</span>
                                                    {datos.es_señal_critica && (
                                                        <span className="text-xs bg-orange-500/20 text-orange-400 px-2 py-0.5 rounded">
                                                            SEÑAL CRÍTICA
                                                        </span>
                                                    )}
                                                </span>
                                                <span className="text-[hsl(var(--color-text-muted))]">
                                                    {expandedSignals[señal] ? '▼' : '▶'}
                                                </span>
                                            </button>
                                            {expandedSignals[señal] && (
                                                <div className="p-4 bg-[hsl(var(--color-bg-secondary))]">
                                                    <p className="text-sm mb-3">
                                                        <strong>Tipo:</strong> {datos.es_señal_critica ? '🔥 SEÑAL CRÍTICA' : '📊 Señal secundaria'}
                                                    </p>
                                                    {datos.num_gradientes > 0 && (
                                                        <div className="grid grid-cols-3 gap-4 mb-4">
                                                            <div className="text-center p-3 bg-[hsl(var(--color-bg-tertiary))] rounded-lg">
                                                                <p className="text-xs text-[hsl(var(--color-text-muted))]">Gradiente promedio</p>
                                                                <p className="text-lg font-semibold">{datos.gradiente_promedio} °C/min</p>
                                                            </div>
                                                            <div className="text-center p-3 bg-[hsl(var(--color-bg-tertiary))] rounded-lg">
                                                                <p className="text-xs text-[hsl(var(--color-text-muted))]">Gradiente máximo</p>
                                                                <p className="text-lg font-semibold">{datos.gradiente_max} °C/min</p>
                                                            </div>
                                                            <div className="text-center p-3 bg-[hsl(var(--color-bg-tertiary))] rounded-lg">
                                                                <p className="text-xs text-[hsl(var(--color-text-muted))]">Mediciones (5 min)</p>
                                                                <p className="text-lg font-semibold">{datos.num_gradientes}</p>
                                                            </div>
                                                        </div>
                                                    )}
                                                    {datos.gradientes_5min && datos.gradientes_5min.length > 0 && (
                                                        <div className="text-sm">
                                                            <p className="font-medium mb-2">Primeras mediciones de gradiente:</p>
                                                            {datos.gradientes_5min.slice(0, 3).map((grad: any, i: number) => (
                                                                <p key={i} className="text-[hsl(var(--color-text-muted))]">
                                                                    {i + 1}. {new Date(grad.tiempo_inicio).toLocaleTimeString()} → {grad.gradiente_C_min} °C/min ({grad.temp_inicial}°C → {grad.temp_final}°C)
                                                                </p>
                                                            ))}
                                                        </div>
                                                    )}
                                                </div>
                                            )}
                                        </div>
                                    ))}
                                </div>
                            </div>

                            {/* Static Matplotlib Chart */}
                            {result.grafico_base64 && (
                                <details className="card p-6">
                                    <summary className="cursor-pointer text-xl font-semibold mb-4">📈 Ver gráfico Matplotlib (versión estática)</summary>
                                    <div className="mt-4 bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <img
                                            src={`data:image/png;base64,${result.grafico_base64}`}
                                            alt="Análisis de Enfriamiento"
                                            className="w-full h-auto"
                                        />
                                    </div>
                                </details>
                            )}
                        </>
                    ) : (
                        <div className="card p-6">
                            <div className="text-center py-12">
                                <div className="w-16 h-16 rounded-full bg-red-500/10 flex items-center justify-center mx-auto mb-4">
                                    <Snowflake className="w-8 h-8 text-red-400" />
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
                        <div className="w-20 h-20 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center mx-auto mb-6">
                            <Snowflake className="w-10 h-10 text-white" />
                        </div>
                        <h3 className="text-xl font-semibold mb-2">Análisis de Enfriamiento</h3>
                        <p className="text-[hsl(var(--color-text-secondary))] mb-6 max-w-md mx-auto">
                            Configura el horno, la fecha de inicio y la duración para analizar las curvas de enfriamiento con validación de estándares
                        </p>
                        <div className="flex items-center justify-center gap-8 text-sm text-[hsl(var(--color-text-muted))]">
                            <div className="flex items-center gap-2">
                                <TrendingDown className="w-4 h-4" />
                                <span>Curvas de Enfriamiento</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <AlertTriangle className="w-4 h-4" />
                                <span>Validación de Estándares</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <Calendar className="w-4 h-4" />
                                <span>Gradientes cada 5 min</span>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}
