import { useState, useEffect } from 'react'
import { Calendar, Factory, Layers, Square, TrendingUp, AlertTriangle, Loader2, Play, CheckSquare } from 'lucide-react'
import { motion } from 'framer-motion'
import { format, subWeeks } from 'date-fns'
import api from '../lib/api'
import Plot from 'react-plotly.js'

interface ProductionTotals {
    piezas: number
    area_m2: number
}

interface DailyProduction {
    Date_Only: string
    piezas: number
    area_m2: number
}

interface ShiftProduction {
    Turno: string
    piezas: number
    area_m2: number
}

interface FurnaceProduction {
    HORNO: string
    piezas: number
    area_m2: number
}

interface DashboardData {
    success: boolean
    totals: ProductionTotals
    daily: DailyProduction[]
    turnos: ShiftProduction[]
    hornos: FurnaceProduction[]
}

export default function Production() {
    // FECHAS (por defecto últimas 4 semanas hasta hoy)
    const [startDate, setStartDate] = useState<string>(
        format(subWeeks(new Date(), 4), 'yyyy-MM-dd')
    )
    const [endDate, setEndDate] = useState<string>(
        format(new Date(), 'yyyy-MM-dd')
    )
    
    // FILTROS CV_REP
    const [filterRegular, setFilterRegular] = useState(true)
    const [filterReprocesos, setFilterReprocesos] = useState(true)
    const [filterDuplicados, setFilterDuplicados] = useState(false)

    // DATA STATE
    const [loading, setLoading] = useState(false)
    const [data, setData] = useState<DashboardData | null>(null)
    const [error, setError] = useState<string | null>(null)

    const fetchDashboard = async () => {
        setLoading(true)
        setError(null)
        try {
            const cv_rep_filters: string[] = []
            if (filterRegular) cv_rep_filters.push("Regular")
            if (filterReprocesos) cv_rep_filters.push("Reprocesos")
            if (filterDuplicados) cv_rep_filters.push("Duplicados")

            if (cv_rep_filters.length === 0) {
                cv_rep_filters.push("NONE") // just to avoid fetching everything
            }

            const response = await api.post('/production/dashboard', {
                start_date: startDate + " 00:00:00",
                end_date: endDate + " 23:59:59",
                cv_rep_filters
            })

            setData(response.data)
        } catch (err: any) {
            console.error('Error fetching production data:', err)
            setError(err.response?.data?.detail || 'Error al cargar el panel de producción')
        } finally {
            setLoading(false)
        }
    }

    // Cargar automáticamente al entrar
    useEffect(() => {
        fetchDashboard()
    }, [])

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Dashboard de Producción</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Análisis general de producción de módulos ENTH/ENTHAL en Curvado
                    </p>
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-green-500/10 border border-green-500/20">
                    <Factory className="w-5 h-5 text-green-400" />
                    <span className="text-sm font-medium text-green-400">Planta Curvado</span>
                </div>
            </div>

            {/* Configuración / Filtros */}
            <div className="card p-6">
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6">
                    {/* Fecha Inicio */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            <Calendar className="w-4 h-4 inline mr-1" />
                            Desde
                        </label>
                        <input
                            type="date"
                            value={startDate}
                            onChange={(e) => setStartDate(e.target.value)}
                            className="w-full px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                        />
                    </div>

                    {/* Fecha Fin */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            <Calendar className="w-4 h-4 inline mr-1" />
                            Hasta
                        </label>
                        <input
                            type="date"
                            value={endDate}
                            onChange={(e) => setEndDate(e.target.value)}
                            className="w-full px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                        />
                    </div>

                    {/* Filtros CV_REP */}
                    <div>
                        <label className="block text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2">
                            <CheckSquare className="w-4 h-4 inline mr-1" />
                            Filtro Tipo Notificación
                        </label>
                        <div className="flex flex-col gap-2 mt-2">
                            <label className="flex items-center gap-2 cursor-pointer group">
                                <input type="checkbox" checked={filterRegular} onChange={e => setFilterRegular(e.target.checked)} className="rounded border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-tertiary))] text-blue-500 focus:ring-blue-500 outline-none w-4 h-4" />
                                <span className="text-sm text-[hsl(var(--color-text))] group-hover:text-white transition-colors">Regular</span>
                            </label>
                            <label className="flex items-center gap-2 cursor-pointer group">
                                <input type="checkbox" checked={filterReprocesos} onChange={e => setFilterReprocesos(e.target.checked)} className="rounded border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-tertiary))] text-blue-500 focus:ring-blue-500 outline-none w-4 h-4" />
                                <span className="text-sm text-[hsl(var(--color-text))] group-hover:text-white transition-colors">Reprocesos</span>
                            </label>
                            <label className="flex items-center gap-2 cursor-pointer group">
                                <input type="checkbox" checked={filterDuplicados} onChange={e => setFilterDuplicados(e.target.checked)} className="rounded border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-tertiary))] text-blue-500 focus:ring-blue-500 outline-none w-4 h-4" />
                                <span className="text-sm text-[hsl(var(--color-text))] group-hover:text-white transition-colors">Duplicados</span>
                            </label>
                        </div>
                    </div>

                    {/* Botón Consultar */}
                    <div className="flex items-end">
                        <button
                            onClick={fetchDashboard}
                            disabled={loading}
                            className="w-full btn btn-primary flex items-center justify-center gap-2 py-3"
                        >
                            {loading ? (
                                <>
                                    <Loader2 className="w-5 h-5 animate-spin" />
                                    Cargando...
                                </>
                            ) : (
                                <>
                                    <Play className="w-5 h-5" />
                                    Actualizar Datos
                                </>
                            )}
                        </button>
                    </div>
                </div>
            </div>

            {/* Error Message */}
            {error && (
                <div className="bg-red-500/10 border border-red-500/20 text-red-400 p-4 rounded-lg flex items-center gap-3">
                    <AlertTriangle className="w-5 h-5 flex-shrink-0" />
                    <p>{error}</p>
                </div>
            )}

            {/* Dashboard Content */}
            {data && data.success && (
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
                    
                    {/* Tiles de Resumen */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="card p-6 flex items-center gap-4 bg-gradient-to-br from-[hsl(var(--color-bg-secondary))] to-[hsl(var(--color-bg-tertiary))]">
                            <div className="w-14 h-14 rounded-full bg-blue-500/10 flex items-center justify-center border border-blue-500/20">
                                <Layers className="w-7 h-7 text-blue-400" />
                            </div>
                            <div>
                                <p className="text-sm font-medium text-[hsl(var(--color-text-muted))]">Cantidad de Órdenes (Piezas)</p>
                                <p className="text-3xl font-bold text-[hsl(var(--color-text))] mt-1">
                                    {data.totals.piezas.toLocaleString()}
                                </p>
                            </div>
                        </div>

                        <div className="card p-6 flex items-center gap-4 bg-gradient-to-br from-[hsl(var(--color-bg-secondary))] to-[hsl(var(--color-bg-tertiary))]">
                            <div className="w-14 h-14 rounded-full bg-emerald-500/10 flex items-center justify-center border border-emerald-500/20">
                                <Square className="w-7 h-7 text-emerald-400" />
                            </div>
                            <div>
                                <p className="text-sm font-medium text-[hsl(var(--color-text-muted))]">Área Total Producida (m²)</p>
                                <p className="text-3xl font-bold text-[hsl(var(--color-text))] mt-1">
                                    {data.totals.area_m2.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} m²
                                </p>
                            </div>
                        </div>
                    </div>

                    {/* Chart 1: Producción Diaria */}
                    <div className="card p-6">
                        <div className="flex items-center gap-2 mb-4">
                            <TrendingUp className="w-5 h-5 text-blue-400" />
                            <h2 className="text-xl font-semibold">Producción Día a Día</h2>
                        </div>
                        {data.daily.length > 0 ? (
                            <Plot
                                data={[
                                    {
                                        x: data.daily.map(d => d.Date_Only),
                                        y: data.daily.map(d => d.area_m2),
                                        type: 'bar',
                                        name: 'Área (m²)',
                                        marker: { color: 'rgba(56, 189, 248, 0.8)', line: { color: 'rgba(56, 189, 248, 1)', width: 1 } },
                                        yaxis: 'y'
                                    },
                                    {
                                        x: data.daily.map(d => d.Date_Only),
                                        y: data.daily.map(d => d.piezas),
                                        type: 'scatter',
                                        mode: 'lines+markers',
                                        name: 'Piezas',
                                        line: { color: '#f59e0b', width: 3 },
                                        marker: { size: 8 },
                                        yaxis: 'y2'
                                    }
                                ]}
                                layout={{
                                    height: 400,
                                    margin: { t: 20, r: 50, l: 50, b: 50 },
                                    xaxis: { 
                                        title: { text: 'Fecha' },
                                        tickangle: -45,
                                        gridcolor: 'rgba(255,255,255,0.05)'
                                    },
                                    yaxis: { 
                                        title: { text: 'Área (m²)' }, 
                                        gridcolor: 'rgba(255,255,255,0.05)',
                                        zerolinecolor: 'rgba(255,255,255,0.1)'
                                    },
                                    yaxis2: {
                                        title: { text: 'Cantidad Piezas' },
                                        overlaying: 'y',
                                        side: 'right',
                                        showgrid: false
                                    },
                                    paper_bgcolor: 'transparent',
                                    plot_bgcolor: 'transparent',
                                    font: { color: '#9ca3af' },
                                    hovermode: 'x unified',
                                    legend: { orientation: 'h', y: 1.1, x: 0.5, xanchor: 'center' }
                                }}
                                config={{ responsive: true, displayModeBar: false }}
                                style={{ width: '100%' }}
                            />
                        ) : (
                            <p className="text-[hsl(var(--color-text-muted))] text-center py-10">No hay datos diarios para mostrar en este rango y filtros.</p>
                        )}
                    </div>

                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {/* Chart 2: Turnos */}
                        <div className="card p-6">
                            <h2 className="text-xl font-semibold mb-4">Producción por Turno</h2>
                            {data.turnos.length > 0 ? (
                                <Plot
                                    data={[
                                        {
                                            x: data.turnos.map(t => t.Turno || 'No Asignado'),
                                            y: data.turnos.map(t => t.area_m2),
                                            type: 'bar',
                                            marker: { 
                                                color: ['rgba(167, 139, 250, 0.8)', 'rgba(52, 211, 153, 0.8)', 'rgba(251, 146, 60, 0.8)'],
                                            },
                                            text: data.turnos.map(t => `${t.area_m2.toFixed(1)} m²`),
                                            textposition: 'auto',
                                        }
                                    ]}
                                    layout={{
                                        height: 350,
                                        margin: { t: 20, r: 20, l: 50, b: 40 },
                                        xaxis: { title: { text: 'Turno' } },
                                        yaxis: { title: { text: 'Área (m²)' }, gridcolor: 'rgba(255,255,255,0.05)' },
                                        paper_bgcolor: 'transparent',
                                        plot_bgcolor: 'transparent',
                                        font: { color: '#9ca3af' }
                                    }}
                                    config={{ responsive: true, displayModeBar: false }}
                                    style={{ width: '100%' }}
                                />
                            ) : (
                                <p className="text-[hsl(var(--color-text-muted))] text-center py-10">No hay datos de turnos.</p>
                            )}
                        </div>

                        {/* Chart 3: Hornos */}
                        <div className="card p-6">
                            <h2 className="text-xl font-semibold mb-4">Producción por Horno</h2>
                            {data.hornos.length > 0 ? (
                                <Plot
                                    data={[
                                        {
                                            y: data.hornos.map(h => h.HORNO),
                                            x: data.hornos.map(h => h.area_m2),
                                            type: 'bar',
                                            orientation: 'h',
                                            marker: { color: 'rgba(236, 72, 153, 0.8)' },
                                            text: data.hornos.map(h => `${Math.round(h.area_m2)} m²`),
                                            textposition: 'auto',
                                        }
                                    ]}
                                    layout={{
                                        height: 350,
                                        margin: { t: 20, r: 20, l: 100, b: 40 },
                                        xaxis: { title: { text: 'Área (m²)' }, gridcolor: 'rgba(255,255,255,0.05)' },
                                        yaxis: { automargin: true, autorange: 'reversed' },
                                        paper_bgcolor: 'transparent',
                                        plot_bgcolor: 'transparent',
                                        font: { color: '#9ca3af' }
                                    }}
                                    config={{ responsive: true, displayModeBar: false }}
                                    style={{ width: '100%' }}
                                />
                            ) : (
                                <p className="text-[hsl(var(--color-text-muted))] text-center py-10">No hay datos de hornos.</p>
                            )}
                        </div>
                    </div>
                </motion.div>
            )}
        </div>
    )
}
