import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ClipboardCheck, AlertTriangle, CheckCircle, XCircle, Flame, Calendar, Clock, Loader2, Download, Play } from 'lucide-react'
import { motion } from 'framer-motion'
import { format, addHours } from 'date-fns'
import * as XLSX from 'xlsx'
import Plot from 'react-plotly.js'
import api from '../lib/api'
import ThermalCycleChart from '../components/ThermalCycleChart'

// Types
interface DashboardStats {
    totalViolations: number
    activeAlerts: number
    compliantProcesses: number
    pendingReviews: number
}

interface AuditResult {
    success: boolean
    horno: string
    start_time: string
    end_time: string
    tipo_cabinas: string
    tiempo_total_curvado_min: number
    tiempo_total_curvado_h: string
    total_señales: number
    grafico_base64?: string
    series?: any[]
    axhlines?: any[]
    resultados_señales?: Record<string, SignalResult>
    grafico_alertas_base64?: string
    alertas_series?: any[]
    total_alertas_agrupadas?: number
    total_alertas_puntos?: number
}

interface SignalResult {
    ciclos_detectados: number
    duracion_promedio: number
    gradiente_promedio: number
    max_temperatura: number
    min_temperatura: number
    tendencia_pendiente: number
    tendencia_r2: number
    duraciones: number[]
    gradientes: number[]
}

interface DowntimeResult {
    success: boolean
    horno: string
    start_time: string
    global_inactive_minutes: number
    signals_analysis: Record<string, {
        total_min: number
        episodios: Array<{
            start: string
            end: string
            duration_min: number
            temp_avg: number
        }>
    }>
    grafico_series: any[]
    error?: string
}

interface BatchDowntimeResult {
    success: boolean
    start_time: string
    end_time: string
    hornos: Record<string, any>
    error?: string
}

interface StalledPiece {
    Orden: string
    tipoPieza: string
    Vehiculo: string
    Nivel: string
    KeyModel?: string
    Horas: number
    ColorTOC: string
}

interface StalledPiecesStats {
    total: number
    critical: number
    avg_hours: number
}

interface StalledPiecesResult {
    success: boolean
    furnaces: StalledPiece[]
    empalme: StalledPiece[]
    stats: {
        furnaces: StalledPiecesStats
        empalme: StalledPiecesStats
    }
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

interface ResultadoSeñalEnfriamiento {
    gradientes_5min: any[]
    temp_10min: any[]
    gradiente_promedio: number | null
    gradiente_max: number | null
    num_gradientes: number
    es_señal_critica: boolean
}

interface CoolingResult {
    success: boolean
    horno: string
    resultados: Record<string, ResultadoSeñalEnfriamiento>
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

const FURNACES = [
    { id: '01-HCV001', name: 'Horno de Curvado 1' },
    { id: '01-HCV002', name: 'Horno de Curvado 2' },
    { id: '01-HCV10', name: 'Horno de Curvado 10' },
    { id: '01-HCS01', name: 'Horno de Secado S1' },
    { id: '01-HCS02', name: 'Horno de Secado S2' },
    { id: '01-HCS03', name: 'Horno de Secado S3' },
    { id: '01-HCV09', name: 'Horno de Curvado 9' },
]

type AuditType = 'recipes' | 'cooling' | 'downtime' | 'stalled_pieces' | 'spc_variables' | 'consulta_rampa'

export default function Auditor() {
    const navigate = useNavigate()
    const [auditType, setAuditType] = useState<AuditType>('recipes')
    const [selectedFurnace, setSelectedFurnace] = useState('')
    const [startTime, setStartTime] = useState(format(new Date(), 'yyyy-MM-dd\'T\'HH:mm'))
    const [hoursDuration, setHoursDuration] = useState(24)
    const [tipoCabinas, setTipoCabinas] = useState<'Precalentamientos' | 'Enfriamientos'>('Precalentamientos')
    const [loading, setLoading] = useState(false)
    const [auditResult, setAuditResult] = useState<AuditResult | null>(null)
    const [downtimeResult, setDowntimeResult] = useState<DowntimeResult | null>(null)
    const [batchDowntimeResult, setBatchDowntimeResult] = useState<BatchDowntimeResult | null>(null)
    const [batchCauses, setBatchCauses] = useState<Record<string, Record<number, string>>>({})
    const [coolingResult, setCoolingResult] = useState<CoolingResult | null>(null)
    const [stalledPiecesResult, setStalledPiecesResult] = useState<StalledPiecesResult | null>(null)
    const [expandedSignals, setExpandedSignals] = useState<Record<string, boolean>>({})

    // SPC Variables state
    const [selectedTable, setSelectedTable] = useState('')
    const [selectedColumn, setSelectedColumn] = useState('')
    const [orderQuery, setOrderQuery] = useState('')
    const [spcAnalysisResult, setSpcAnalysisResult] = useState<any>(null)
    const [spcOrderResult, setSpcOrderResult] = useState<any>(null)

    // Consulta Rampa state
    const [rampStartDate, setRampStartDate] = useState(format(new Date(new Date().setDate(new Date().getDate() - 1)), 'yyyy-MM-dd'))
    const [rampStartTime, setRampStartTime] = useState('00:00')
    const [rampEndDate, setRampEndDate] = useState(format(new Date(), 'yyyy-MM-dd'))
    const [rampEndTime, setRampEndTime] = useState('23:59')
    const [rampFurnace, setRampFurnace] = useState('')
    const [availableSignals, setAvailableSignals] = useState<string[]>([])
    const [selectedSignals, setSelectedSignals] = useState<string[]>([])
    const [loadingSignals, setLoadingSignals] = useState(false)
    const [rampResult, setRampResult] = useState<any>(null)
    const [rampLoading, setRampLoading] = useState(false)

    // Estadísticas del día actual
    const [dashboardStats] = useState<DashboardStats>({
        totalViolations: 5,
        activeAlerts: 3,
        compliantProcesses: 12,
        pendingReviews: 2
    })

    const handleAnalyze = async () => {
        // Para piezas quietas, no necesitamos seleccionar horno
        if (auditType !== 'stalled_pieces' && !selectedFurnace) {
            alert('Por favor selecciona un horno')
            return
        }

        setLoading(true)
        setAuditResult(null)
        setDowntimeResult(null)
        setBatchDowntimeResult(null)
        setCoolingResult(null)
        setStalledPiecesResult(null)

        try {
            if (auditType === 'stalled_pieces') {
                // Llamada a la API de piezas quietas
                const response = await api.get('/stalled-pieces/analyze')
                setStalledPiecesResult(response.data)
            } else {
                const formattedStartTime = startTime.replace('T', ' ') + ':00'
                const payload = {
                    horno: selectedFurnace,
                    start_time: formattedStartTime,
                    hours_duration: hoursDuration,
                    tipo_cabinas: tipoCabinas
                }

                if (auditType === 'recipes') {
                    const response = await api.post('/furnace/analyze-recipe-audit', payload)
                    setAuditResult(response.data)
                } else if (auditType === 'cooling') {
                    // Cooling usa lógica retrospectiva: Fecha Input = Fecha Final
                    const endDt = new Date(formattedStartTime)
                    const startDt = addHours(endDt, -hoursDuration)
                    const formattedRealStartTime = format(startDt, 'yyyy-MM-dd HH:mm:ss')

                    const response = await api.post('/furnace/analyze-cooling', {
                        horno: selectedFurnace,
                        start_time: formattedRealStartTime,
                        end_time: formattedStartTime
                    })
                    setCoolingResult(response.data)
                } else if (auditType === 'downtime') {
                    if (selectedFurnace === 'BATCH') {
                        const response = await api.post('/furnace/analyze-batch-downtime', payload)
                        setBatchDowntimeResult(response.data)
                        setBatchCauses({})
                    } else {
                        const response = await api.post('/furnace/analyze-downtime', payload)
                        setDowntimeResult(response.data)
                    }
                }
            }

        } catch (error: any) {
            console.error('Error en análisis:', error)
            alert('Error al procesar auditoría: ' + (error.response?.data?.detail || error.message))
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

    const loadSignalsForHorno = async (horno: string) => {
        if (!horno) {
            setAvailableSignals([])
            setSelectedSignals([])
            return
        }
        setLoadingSignals(true)
        try {
            const response = await api.get(`/furnace/signals/${horno}`)
            const signals: string[] = response.data.signals || []
            setAvailableSignals(signals)
            setSelectedSignals(signals) // Seleccionar todas por defecto
        } catch (error) {
            console.error('Error cargando señales:', error)
            setAvailableSignals([])
            setSelectedSignals([])
        } finally {
            setLoadingSignals(false)
        }
    }

    const handleRampAnalyze = async () => {
        if (!rampFurnace) {
            alert('Por favor selecciona un horno')
            return
        }
        setRampLoading(true)
        setRampResult(null)
        try {
            const start_time = `${rampStartDate} ${rampStartTime}:00`
            const end_time = `${rampEndDate} ${rampEndTime}:59`
            const response = await api.post('/furnace/analyze-cycles', {
                horno: rampFurnace,
                start_time,
                end_time,
                señales_seleccionadas: selectedSignals.length > 0 ? selectedSignals : null
            })
            setRampResult(response.data)
        } catch (error: any) {
            console.error('Error en análisis de rampa:', error)
            alert('Error al procesar análisis: ' + (error.response?.data?.detail || error.message))
        } finally {
            setRampLoading(false)
        }
    }

    const toggleSignalSelection = (signal: string) => {
        setSelectedSignals(prev =>
            prev.includes(signal)
                ? prev.filter(s => s !== signal)
                : [...prev, signal]
        )
    }



    const handleCopyBatchReport = () => {
        if (!batchDowntimeResult) return

        const hoy = new Date(startTime).toLocaleDateString()
        const semanaStr = 'Semana Actual'

        let report = `*TIEMPOS MUERTOS HORNOS BATCH*\n`
        report += `${semanaStr} - ${hoy}\n\n`
        report += `*Tiempo muerto registrado:*\n`
        
        const hornos = Object.entries(batchDowntimeResult.hornos)
        for(const [name, data] of hornos) {
            if (data && data.success) {
                const total = data.total_inactive_time_minutes
                report += `  Horno ${name}: ${total > 0 ? total.toFixed(2) + ' min' : 'sin tiempo muerto registrado'}\n`
            } else {
                report += `  Horno ${name}: error al consultar\n`
            }
        }

        report += `------------------\n*Pareto Causas:*\n`
        
        let causaTotales: Record<string, number> = {}
        let hasAnyTimes = false
        for(const [name, data] of hornos) {
            if (data && data.success && data.episodios) {
                data.episodios.forEach((ep: any, index: number) => {
                    if (ep.duration_min > 0) {
                        const causa = (batchCauses[name] && batchCauses[name][index]) || '(vacio)'
                        causaTotales[causa] = (causaTotales[causa] || 0) + ep.duration_min
                        hasAnyTimes = true
                    }
                })
            }
        }
        
        if (hasAnyTimes) {
            Object.entries(causaTotales)
                .sort((a,b) => b[1] - a[1])
                .forEach(([c, mins]) => {
                    report += `  ${c}: ${mins.toFixed(2)} min\n`
                })
        } else {
            report += `  Sin tiempos muertos registrados en el periodo\n`
        }

        report += `-------------------\n\n*Detalle:*\n\n`

        for(const [name, data] of hornos) {
            report += `*Horno ${name}*\n`
            if (!data || !data.success) {
                report += `  Error al consultar la base de datos.\n\n`
                continue
            }
            if (!data.episodios || data.episodios.length === 0) {
                report += `  Episodios con tiempo muerto registrado: 0\n\n`
            } else {
                report += `  Episodios con tiempo muerto registrado: ${data.episodios.length}\n`
                data.episodios.forEach((ep: any, index: number) => {
                    report += `   Inicio: ${ep.start} - Fin: ${ep.end} | tiempo muerto: ${ep.duration_min.toFixed(2)} min\n`
                    const causa = (batchCauses[name] && batchCauses[name][index]) || ''
                    report += `   causa: ${causa}\n`
                })
                report += `\n`
            }
        }

        // Intenta usar Clipboard API primero (HTTPS/localhost), fallback a método antiguo (HTTP)
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(report).then(() => {
                alert('Reporte copiado al portapapeles')
            }).catch(err => {
                copyToClipboardFallback(report)
            })
        } else {
            copyToClipboardFallback(report)
        }
    }

    const copyToClipboardFallback = (text: string) => {
        const textarea = document.createElement('textarea')
        textarea.value = text
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.select()
        try {
            document.execCommand('copy')
            alert('Reporte copiado al portapapeles')
        } catch (err) {
            alert('Error copiando al portapapeles: ' + err)
        } finally {
            document.body.removeChild(textarea)
        }
    }

    const exportToExcel = (data: any[], fileName: string) => {
        const worksheet = XLSX.utils.json_to_sheet(data)
        const workbook = XLSX.utils.book_new()
        XLSX.utils.book_append_sheet(workbook, worksheet, "Datos")
        XLSX.writeFile(workbook, `${fileName}_${format(new Date(), 'yyyyMMdd_HHmm')}.xlsx`)
    }

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Auditor de Recetas</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Sistema de auditoría y control de calidad de procesos térmicos
                    </p>
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-purple-500/10 border border-purple-500/20">
                    <ClipboardCheck className="w-5 h-5 text-purple-400" />
                    <span className="text-sm font-medium text-purple-400">Auditoría de Recetas</span>
                </div>
            </div>

            {/* Botón hacia RyR Planta */}
            <div className="flex justify-end mb-4">
                <button
                    onClick={() => navigate('/ryr-planta')}
                    className="btn btn-primary bg-blue-600 hover:bg-blue-700 text-white flex items-center gap-2 px-6 py-2 rounded-lg shadow-md transition-all"
                >
                    <ClipboardCheck className="w-5 h-5" />
                    RyR planta
                </button>
            </div>

            {/* Dashboard de Incumplimientos y Alertas Activas */}
            <div className="card p-6">
                <div className="flex items-center justify-between mb-6">
                    <h2 className="text-xl font-semibold">Dashboard del Día - {format(new Date(), 'dd/MM/yyyy')}</h2>
                    <div className="text-sm text-[hsl(var(--color-text-muted))]">
                        Última actualización: {format(new Date(), 'HH:mm:ss')}
                    </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                    {/* Incumplimientos Totales */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="bg-red-500/10 border border-red-500/20 rounded-lg p-4"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center">
                                <XCircle className="w-6 h-6 text-red-400" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Incumplimientos</p>
                                <p className="text-2xl font-bold text-red-400">{dashboardStats.totalViolations}</p>
                                <p className="text-xs text-red-300">Detectados hoy</p>
                            </div>
                        </div>
                    </motion.div>

                    {/* Alertas Activas */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.1 }}
                        className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-4"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-orange-500/20 flex items-center justify-center">
                                <AlertTriangle className="w-6 h-6 text-orange-400" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Alertas Activas</p>
                                <p className="text-2xl font-bold text-orange-400">{dashboardStats.activeAlerts}</p>
                                <p className="text-xs text-orange-300">Requieren atención</p>
                            </div>
                        </div>
                    </motion.div>

                    {/* Procesos Conformes */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.2 }}
                        className="bg-green-500/10 border border-green-500/20 rounded-lg p-4"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-green-500/20 flex items-center justify-center">
                                <CheckCircle className="w-6 h-6 text-green-400" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Procesos Conformes</p>
                                <p className="text-2xl font-bold text-green-400">{dashboardStats.compliantProcesses}</p>
                                <p className="text-xs text-green-300">Sin incidencias</p>
                            </div>
                        </div>
                    </motion.div>

                    {/* Revisiones Pendientes */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.3 }}
                        className="bg-blue-500/10 border border-blue-500/20 rounded-lg p-4"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-blue-500/20 flex items-center justify-center">
                                <ClipboardCheck className="w-6 h-6 text-blue-400" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Revisiones Pendientes</p>
                                <p className="text-2xl font-bold text-blue-400">{dashboardStats.pendingReviews}</p>
                                <p className="text-xs text-blue-300">Por revisar</p>
                            </div>
                        </div>
                    </motion.div>
                </div>
            </div>

            {/* Selector de Tipo de Auditoría */}
            <div className="flex gap-4 border-b border-[hsl(var(--color-border))] mb-6">
                <button
                    onClick={() => setAuditType('recipes')}
                    className={`pb-3 px-1 border-b-2 transition-all ${auditType === 'recipes'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Auditoría de Recetas
                </button>
                <button
                    onClick={() => setAuditType('cooling')}
                    className={`pb-3 px-1 border-b-2 transition-all ${auditType === 'cooling'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Enfriamiento
                </button>
                <button
                    onClick={() => setAuditType('downtime')}
                    className={`pb-3 px-1 border-b-2 transition-all ${auditType === 'downtime'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Tiempos Muertos
                </button>
                <button
                    onClick={() => setAuditType('stalled_pieces')}
                    className={`pb-3 px-1 border-b-2 transition-all ${auditType === 'stalled_pieces'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Piezas Quietas
                </button>
                <button
                    onClick={() => setAuditType('spc_variables')}
                    className={`pb-3 px-1 border-b-2 transition-all ${auditType === 'spc_variables'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Variables SALH
                </button>
                <button
                    onClick={() => setAuditType('consulta_rampa')}
                    className={`pb-3 px-1 border-b-2 transition-all ${auditType === 'consulta_rampa'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Consulta Rampa
                </button>
            </div>

            {/* Contenido según Tipo de Auditoría */}
            {(auditType === 'recipes' || auditType === 'downtime' || auditType === 'cooling') && (
                <>
                    {/* Formulario de Parámetros de Auditoría */}
                    <div className="card p-6">
                        <h2 className="text-xl font-semibold mb-6">Parámetros de Auditoría</h2>

                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                            {/* Horno */}
                            <div>
                                <label className="block text-sm font-medium mb-2">
                                    <Flame className="w-4 h-4 inline mr-2" />
                                    Horno
                                </label>
                                <select
                                    value={selectedFurnace}
                                    onChange={(e) => setSelectedFurnace(e.target.value)}
                                    className="w-full px-4 py-2 rounded-lg border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))] focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]"
                                >
                                    <option value="">Seleccionar horno...</option>
                                    {auditType === 'downtime' ? (
                                        <>
                                            <option value="01-HCV001">Horno 1</option>
                                            <option value="01-HCV002">Horno 2</option>
                                            <option value="01-HCV09">Horno 9</option>
                                            <option value="BATCH">Hornos Batch</option>
                                        </>
                                    ) : (
                                        FURNACES.map(f => (
                                            <option key={f.id} value={f.id}>{f.name}</option>
                                        ))
                                    )}
                                </select>
                            </div>

                            {/* Fecha/Hora */}
                            <div>
                                <label className="block text-sm font-medium mb-2">
                                    <Calendar className="w-4 h-4 inline mr-2" />
                                    {auditType === 'cooling' ? 'Fecha y Hora Final (Referencia)' : 'Fecha y Hora de Inicio'}
                                </label>
                                <input
                                    type="datetime-local"
                                    value={startTime}
                                    onChange={(e) => setStartTime(e.target.value)}
                                    className="w-full px-4 py-2 rounded-lg border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))] focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]"
                                />
                            </div>

                            {/* Duración / Horas Atrás */}
                            <div>
                                <label className="block text-sm font-medium mb-2">
                                    <Clock className="w-4 h-4 inline mr-2" />
                                    {auditType === 'cooling' ? 'Horas Hacia Atrás' : 'Duración (Horas)'}
                                </label>
                                <input
                                    type="number"
                                    min="1"
                                    max="72"
                                    value={hoursDuration}
                                    onChange={(e) => setHoursDuration(parseInt(e.target.value))}
                                    className="w-full px-4 py-2 rounded-lg border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))] focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]"
                                />
                            </div>

                            {/* Tipo de Cabinas (Oculto para Cooling) */}
                            {auditType !== 'cooling' && (
                                <div>
                                    <label className="block text-sm font-medium mb-2">
                                        Tipo de Cabinas
                                    </label>
                                    <div className="flex gap-2">
                                        <button
                                            onClick={() => setTipoCabinas('Precalentamientos')}
                                            className={`flex-1 px-4 py-2 rounded-lg border-2 transition-all ${tipoCabinas === 'Precalentamientos'
                                                ? 'border-[hsl(var(--color-primary))] bg-[hsl(var(--color-primary))]/10 text-[hsl(var(--color-primary))]'
                                                : 'border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-border-hover))]'
                                                }`}
                                        >
                                            PC
                                        </button>
                                        <button
                                            onClick={() => setTipoCabinas('Enfriamientos')}
                                            className={`flex-1 px-4 py-2 rounded-lg border-2 transition-all ${tipoCabinas === 'Enfriamientos'
                                                ? 'border-[hsl(var(--color-primary))] bg-[hsl(var(--color-primary))]/10 text-[hsl(var(--color-primary))]'
                                                : 'border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-border-hover))]'
                                                }`}
                                        >
                                            ENF
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>

                        <div className="mt-6 flex justify-end">
                            <button
                                onClick={handleAnalyze}
                                disabled={loading || !selectedFurnace}
                                className="btn btn-primary flex items-center gap-2"
                            >
                                {loading ? (
                                    <>
                                        <Loader2 className="w-4 h-4 animate-spin" />
                                        Analizando...
                                    </>
                                ) : (
                                    <>
                                        <ClipboardCheck className="w-4 h-4" />
                                        Ejecutar Auditoría
                                    </>
                                )}
                            </button>
                        </div>
                    </div>

                    {/* Resultados */}
                    {auditResult && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="space-y-6"
                        >
                            {/* Resumen */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4">Resumen de Auditoría</h2>
                                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Tipo</p>
                                        <p className="font-semibold">{auditResult.tipo_cabinas}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Señales Analizadas</p>
                                        <p className="font-semibold">{auditResult.total_señales}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Tiempo Total</p>
                                        <p className="font-semibold">{auditResult.tiempo_total_curvado_h}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Periodo</p>
                                        <p className="font-semibold text-xs">{auditResult.start_time} - {auditResult.end_time.split(' ')[1]}</p>
                                    </div>
                                </div>
                            </div>

                            {/* Contador de Alertas */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4">Resumen de Alertas</h2>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-6">
                                        <div className="flex items-center gap-3">
                                            <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center">
                                                <AlertTriangle className="w-6 h-6 text-red-400" />
                                            </div>
                                            <div>
                                                <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Alertas Agrupadas (1h)</p>
                                                <p className="text-3xl font-bold text-red-400">{auditResult.total_alertas_agrupadas || 0}</p>
                                                <p className="text-xs text-red-300">Ventanas de 1 hora con incumplimientos</p>
                                            </div>
                                        </div>
                                    </div>
                                    <div className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-6">
                                        <div className="flex items-center gap-3">
                                            <div className="w-12 h-12 rounded-full bg-orange-500/20 flex items-center justify-center">
                                                <XCircle className="w-6 h-6 text-orange-400" />
                                            </div>
                                            <div>
                                                <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Total Puntos de Alerta</p>
                                                <p className="text-3xl font-bold text-orange-400">{auditResult.total_alertas_puntos || 0}</p>
                                                <p className="text-xs text-orange-300">Puntos fuera de límites</p>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Gráfico de Alertas */}
                            {auditResult.alertas_series && auditResult.alertas_series.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4 text-red-600">Gráfico de Alertas (Incumplimientos)</h2>
                                    <div className="bg-white rounded-lg p-4">
                                        <Plot
                                            data={[
                                                ...auditResult.alertas_series as Plotly.Data[],
                                                ...(auditResult.axhlines || []).filter(line => line.label).map(line => ({
                                                    type: 'scatter' as const,
                                                    mode: 'lines' as const,
                                                    x: auditResult.alertas_series?.[0]?.x || [],
                                                    y: Array(auditResult.alertas_series?.[0]?.x?.length || 0).fill(line.y),
                                                    name: line.label,
                                                    line: {
                                                        color: line.color,
                                                        dash: 'dash' as const,
                                                        width: 1.5
                                                    },
                                                    showlegend: true
                                                }))
                                            ]}
                                            layout={{
                                                title: { text: `Alertas - ${auditResult.horno} - ${auditResult.tipo_cabinas}`, font: { color: 'red' } },
                                                xaxis: { title: { text: 'Tiempo' } },
                                                yaxis: { title: { text: 'Temperatura (°C)' }, range: [0, 700] },
                                                hovermode: 'closest',
                                                showlegend: true,
                                                legend: { orientation: 'h', y: -0.2 },
                                                margin: { t: 50, b: 100, l: 60, r: 40 }
                                            }}
                                            config={{ responsive: true, displayModeBar: true }}
                                            className="w-full"
                                            style={{ width: '100%', height: '600px' }}
                                        />
                                    </div>
                                </div>
                            )}

                            {/* Gráfico Interactivo */}
                            {auditResult.series && auditResult.series.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">Análisis Temporal</h2>
                                    <div className="bg-white rounded-lg p-4">
                                        <Plot
                                            data={[
                                                ...auditResult.series as Plotly.Data[],
                                                ...(auditResult.axhlines || []).filter(line => line.label).map(line => ({
                                                    type: 'scatter' as const,
                                                    mode: 'lines' as const,
                                                    x: auditResult.series?.[0]?.x || [],
                                                    y: Array(auditResult.series?.[0]?.x?.length || 0).fill(line.y),
                                                    name: line.label,
                                                    line: {
                                                        color: line.color,
                                                        dash: 'dash' as const,
                                                        width: 1.5
                                                    },
                                                    showlegend: true
                                                }))
                                            ]}
                                            layout={{
                                                title: { text: `Auditoría de Recetas - ${auditResult.horno} - ${auditResult.tipo_cabinas}` },
                                                xaxis: { title: { text: 'Tiempo' } },
                                                yaxis: { title: { text: 'Temperatura (°C)' }, range: [0, 700] },
                                                hovermode: 'closest',
                                                showlegend: true,
                                                legend: { orientation: 'h', y: -0.2 },
                                                margin: { t: 50, b: 100, l: 60, r: 40 }
                                            }}
                                            config={{ responsive: true, displayModeBar: true }}
                                            className="w-full"
                                            style={{ width: '100%', height: '600px' }}
                                        />
                                    </div>
                                </div>
                            )}

                            {/* Tabla de Resultados por Señal */}
                            {auditResult.resultados_señales && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">Resultados por Señal</h2>
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left p-3">Señal</th>
                                                    <th className="text-right p-3">Ciclos</th>
                                                    <th className="text-right p-3">Duración Prom (min)</th>
                                                    <th className="text-right p-3">Gradiente Prom (°C/min)</th>
                                                    <th className="text-right p-3">Temp Max (°C)</th>
                                                    <th className="text-right p-3">Temp Min (°C)</th>
                                                    <th className="text-right p-3">Tendencia</th>
                                                    <th className="text-right p-3">R²</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {Object.entries(auditResult.resultados_señales).map(([señal, datos]) => (
                                                    <tr key={señal} className="border-b border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))]">
                                                        <td className="p-3 font-medium">{señal}</td>
                                                        <td className="p-3 text-right">{datos.ciclos_detectados}</td>
                                                        <td className="p-3 text-right">{datos.duracion_promedio}</td>
                                                        <td className="p-3 text-right">{datos.gradiente_promedio}</td>
                                                        <td className="p-3 text-right">{datos.max_temperatura}</td>
                                                        <td className="p-3 text-right">{datos.min_temperatura}</td>
                                                        <td className="p-3 text-right">{datos.tendencia_pendiente}</td>
                                                        <td className="p-3 text-right">{datos.tendencia_r2}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            )}

                        </motion.div>
                    )}
                </>
            )}

            {/* Resultados de Enfriamiento */}
            {auditType === 'cooling' && coolingResult && (
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-6"
                >
                    {coolingResult.success ? (
                        <>
                            {/* Métricas de Resumen */}
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                                <div className="card p-6">
                                    <div className="flex items-center gap-3">
                                        <div className="w-12 h-12 rounded-full bg-red-500/10 flex items-center justify-center">
                                            <AlertTriangle className="w-6 h-6 text-red-400" />
                                        </div>
                                        <div>
                                            <p className="text-sm text-[hsl(var(--color-text-muted))]">Alertas Curvado</p>
                                            <p className="text-2xl font-bold text-red-400">{coolingResult.resumen.total_alertas_curvado}</p>
                                            <p className="text-xs text-[hsl(var(--color-text-muted))]">
                                                {coolingResult.resumen.total_alertas_curvado > 0 ? 'Incumplimientos' : 'Cumple'}
                                            </p>
                                        </div>
                                    </div>
                                </div>

                                <div className="card p-6">
                                    <div className="flex items-center gap-3">
                                        <div className="w-12 h-12 rounded-full bg-orange-500/10 flex items-center justify-center">
                                            <AlertTriangle className="w-6 h-6 text-orange-400" />
                                        </div>
                                        <div>
                                            <p className="text-sm text-[hsl(var(--color-text-muted))]">Alertas ENF1</p>
                                            <p className="text-2xl font-bold text-orange-400">{coolingResult.resumen.total_alertas_enf1}</p>
                                            <p className="text-xs text-[hsl(var(--color-text-muted))]">
                                                {coolingResult.resumen.total_alertas_enf1 > 0 ? 'Incumplimientos' : 'Cumple'}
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
                                            <p className="text-2xl font-bold text-yellow-400">{coolingResult.resumen.total_alertas}</p>
                                            <p className="text-xs text-[hsl(var(--color-text-muted))]">
                                                {coolingResult.resumen.total_alertas} incumplimientos
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Gráfico Ciclo Completo */}
                            {coolingResult.ciclo_series && coolingResult.ciclo_series.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">🔄 Ciclo Analizado - Vista General</h2>
                                    <div className="bg-white rounded-lg p-4">
                                        <Plot
                                            data={coolingResult.ciclo_series as any[]}
                                            layout={{
                                                title: { text: `Ciclo Analizado - ${coolingResult.horno}` },
                                                xaxis: { title: { text: 'Tiempo' } },
                                                yaxis: { title: { text: 'Temperatura (°C)' } },
                                                height: 500,
                                                hovermode: 'x unified' as any,
                                                showlegend: true,
                                                legend: { orientation: 'h' as any, y: -0.2 },
                                                shapes: [{
                                                    type: 'line' as any,
                                                    x0: 0, x1: 1, xref: 'paper' as any,
                                                    y0: 450, y1: 450,
                                                    line: { color: 'red', width: 2, dash: 'dash' as any }
                                                }],
                                                annotations: [{
                                                    x: 1, xref: 'paper' as any, xanchor: 'left' as any,
                                                    y: 450, yanchor: 'middle' as any,
                                                    text: 'Límite 450°C',
                                                    showarrow: false,
                                                    font: { color: 'red', size: 10 }
                                                }]
                                            }}
                                            config={{ responsive: true, displayModeBar: true }}
                                            style={{ width: '100%' }}
                                        />
                                    </div>
                                </div>
                            )}

                            {/* Gráfico de Alertas */}
                            {(coolingResult.alertas_curvado.length > 0 || coolingResult.alertas_enf1.length > 0) && coolingResult.ciclo_series && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">⚠️ Alertas de Incumplimiento de Estándares</h2>
                                    <div className="bg-white rounded-lg p-4">
                                        <Plot
                                            data={[
                                                ...coolingResult.ciclo_series,
                                                ...(coolingResult.alertas_curvado.length > 0 ? [{
                                                    x: coolingResult.alertas_curvado.map(a => a.tiempo),
                                                    y: coolingResult.alertas_curvado.map(a => a.temp_ejecutada),
                                                    mode: 'markers',
                                                    name: '⚠️ Alertas Curvado',
                                                    marker: { color: 'red', size: 15, symbol: 'circle', line: { color: 'darkred', width: 2 } },
                                                    type: 'scatter'
                                                }] : []),
                                                ...(coolingResult.alertas_enf1.length > 0 ? [{
                                                    x: coolingResult.alertas_enf1.map(a => a.tiempo),
                                                    y: coolingResult.alertas_enf1.map(a => a.temp_ejecutada),
                                                    mode: 'markers',
                                                    name: '⚠️ Alertas ENF1',
                                                    marker: { color: 'orange', size: 15, symbol: 'diamond', line: { color: 'darkorange', width: 2 } },
                                                    type: 'scatter'
                                                }] : [])
                                            ] as any[]}
                                            layout={{
                                                title: { text: 'Alertas de Incumplimiento de Estándares' },
                                                xaxis: { title: { text: 'Tiempo' } },
                                                yaxis: { title: { text: 'Temperatura (°С)' } },
                                                height: 500,
                                                hovermode: 'x unified' as any,
                                                showlegend: true,
                                                legend: { orientation: 'h' as any, y: -0.2 },
                                                shapes: [
                                                    ...(coolingResult.alertas_curvado && coolingResult.alertas_curvado.length > 0 ? [{
                                                        type: 'line' as any, x0: 0, x1: 1, xref: 'paper' as any, 
                                                        y0: coolingResult.alertas_curvado[0].limite_numerico, y1: coolingResult.alertas_curvado[0].limite_numerico, 
                                                        line: { color: 'red', width: 1.5, dash: 'dash' as any }
                                                    }] : []),
                                                    ...(coolingResult.alertas_enf1 && coolingResult.alertas_enf1.length > 0 ? [{
                                                        type: 'line' as any, x0: 0, x1: 1, xref: 'paper' as any, 
                                                        y0: coolingResult.alertas_enf1[0].limite_numerico, y1: coolingResult.alertas_enf1[0].limite_numerico, 
                                                        line: { color: 'orange', width: 1.5, dash: 'dash' as any }
                                                    }] : []),
                                                    { type: 'line' as any, x0: 0, x1: 1, xref: 'paper' as any, y0: 450, y1: 450, line: { color: 'gray', width: 1, dash: 'dot' as any } }
                                                ],
                                                annotations: [
                                                    ...(coolingResult.alertas_curvado && coolingResult.alertas_curvado.length > 0 ? [{
                                                        x: 0, xref: 'paper' as any, y: coolingResult.alertas_curvado[0].limite_numerico, 
                                                        text: `Curvado: ${coolingResult.alertas_curvado[0].temp_limite}`, 
                                                        showarrow: false, font: { color: 'red', size: 10 }
                                                    }] : []),
                                                    ...(coolingResult.alertas_enf1 && coolingResult.alertas_enf1.length > 0 ? [{
                                                        x: 1, xref: 'paper' as any, y: coolingResult.alertas_enf1[0].limite_numerico, 
                                                        text: `ENF1: ${coolingResult.alertas_enf1[0].temp_limite}`, 
                                                        showarrow: false, font: { color: 'orange', size: 10 }
                                                    }] : [])
                                                ]
                                            }}
                                            config={{ responsive: true, displayModeBar: true }}
                                            style={{ width: '100%' }}
                                        />
                                    </div>
                                </div>
                            )}

                            {/* Tabla de Gradientes */}
                            {coolingResult.gradientes_tabla && coolingResult.gradientes_tabla.length > 0 && (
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
                                                {coolingResult.gradientes_tabla.slice(0, 50).map((row, idx) => (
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
                                        {coolingResult.gradientes_tabla.length > 50 && (
                                            <p className="text-sm text-[hsl(var(--color-text-muted))] mt-2 text-center">
                                                Mostrando 50 de {coolingResult.gradientes_tabla.length} registros
                                            </p>
                                        )}
                                    </div>
                                </div>
                            )}

                            {/* Tabla de Alertas Curvado */}
                            {coolingResult.alertas_curvado && coolingResult.alertas_curvado.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4 text-red-400">🔴 Alertas de Curvado ({coolingResult.alertas_curvado[0]?.temp_limite || 'Límite no definido'})</h2>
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
                                                {coolingResult.alertas_curvado.slice(0, 20).map((row, idx) => (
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

                            {/* Tabla de Alertas ENF1 */}
                            {coolingResult.alertas_enf1 && coolingResult.alertas_enf1.length > 0 && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4 text-orange-400">🟠 Alertas de Enfriamiento 1 ({coolingResult.alertas_enf1[0]?.temp_limite || 'Límite no definido'})</h2>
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
                                                {coolingResult.alertas_enf1.slice(0, 20).map((row, idx) => (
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
                                    {Object.entries(coolingResult.resultados).map(([señal, datos]) => (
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
                        </>
                    ) : (
                        <div className="card p-6">
                            <div className="text-center py-12">
                                <div className="w-16 h-16 rounded-full bg-red-500/10 flex items-center justify-center mx-auto mb-4">
                                    <AlertTriangle className="w-8 h-8 text-red-400" />
                                </div>
                                <h3 className="text-lg font-semibold mb-2">Error en el Análisis</h3>
                                <p className="text-[hsl(var(--color-text-secondary))]">
                                    {coolingResult.error || 'No se pudo completar el análisis'}
                                </p>
                            </div>
                        </div>
                    )}
                </motion.div>
            )}

            {/* Resultados Tiempos Muertos */}
            {auditType === 'downtime' && downtimeResult && (
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-6"
                >
                    {/* Resumen */}
                    <div className="card p-6">
                        <h2 className="text-xl font-semibold mb-4">Resumen de Tiempos Muertos</h2>
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                            <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Horno / Cabinas</p>
                                <p className="font-semibold">{downtimeResult.horno} ({tipoCabinas})</p>
                            </div>
                            <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Periodo Analizado</p>
                                <p className="font-semibold text-xs">{downtimeResult.start_time}</p>
                            </div>
                            <div className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-4">
                                <p className="text-sm text-[hsl(var(--color-text-muted))] mb-1">Tiempo Total Inactivo</p>
                                <p className="text-2xl font-bold text-orange-400">{downtimeResult.global_inactive_minutes} min</p>
                            </div>
                        </div>
                    </div>

                    {/* Gráfico */}
                    {downtimeResult.grafico_series && (
                        <div className="card p-6">
                            <h2 className="text-xl font-semibold mb-4">Análisis Visual</h2>
                            <div className="bg-white rounded-lg p-4">
                                <Plot
                                    data={downtimeResult.grafico_series}
                                    layout={{
                                        title: { text: 'Detección de Inactividad' },
                                        xaxis: { title: { text: 'Tiempo' } },
                                        yaxis: { title: { text: 'Temperatura (°C)' } },
                                        hovermode: 'closest',
                                        showlegend: true,
                                        legend: { orientation: 'h', y: -0.2 }
                                    }}
                                    config={{ responsive: true }}
                                    style={{ width: '100%', height: '500px' }}
                                />
                            </div>
                        </div>
                    )}

                    {/* Tabla de Episodios por Señal */}
                    <div className="card p-6">
                        <h2 className="text-xl font-semibold mb-4">Detalle por Señal</h2>
                        {Object.entries(downtimeResult.signals_analysis).map(([signal, data]) => (
                            <div key={signal} className="mb-6 last:mb-0">
                                <div className="flex items-center justify-between mb-2 p-2 bg-[hsl(var(--color-bg-tertiary))] rounded">
                                    <h3 className="font-medium text-lg">{signal}</h3>
                                    <span className="text-orange-400 font-bold">{data.total_min} min perdidos</span>
                                </div>
                                {data.episodios.length > 0 ? (
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left p-2">Inicio</th>
                                                    <th className="text-left p-2">Fin</th>
                                                    <th className="text-right p-2">Duración (min)</th>
                                                    <th className="text-right p-2">Temp Prom (°C)</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {data.episodios.map((ep, idx) => (
                                                    <tr key={idx} className="border-b border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))]">
                                                        <td className="p-2">{ep.start}</td>
                                                        <td className="p-2">{ep.end}</td>
                                                        <td className="p-2 text-right font-medium">{ep.duration_min}</td>
                                                        <td className="p-2 text-right">{ep.temp_avg}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                ) : (
                                    <p className="text-sm text-[hsl(var(--color-text-muted))] pl-2">No se detectaron tiempos muertos.</p>
                                )}
                            </div>
                        ))}
                    </div>
                </motion.div>
            )}

            {/* Resultados Batch Tiempos Muertos */}
            {auditType === 'downtime' && batchDowntimeResult && (
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-6"
                >
                    <div className="card p-6">
                        <div className="flex items-center justify-between mb-4">
                            <h2 className="text-xl font-semibold">Resumen de Tiempos Muertos - Hornos Batch</h2>
                            <button
                                onClick={handleCopyBatchReport}
                                className="btn btn-secondary flex items-center gap-2"
                            >
                                <ClipboardCheck className="w-4 h-4" />
                                Copiar al Portapapeles
                            </button>
                        </div>
                        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                            {Object.entries(batchDowntimeResult.hornos).map(([hornoName, hornoData]: [string, any]) => (
                                <div key={hornoName} className="bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg p-6 flex flex-col gap-4">
                                    <h3 className="font-semibold text-xl border-b border-[hsl(var(--color-border))] pb-2">{hornoName}</h3>
                                    {hornoData.success ? (
                                        <>
                                            <div className="flex gap-6 mb-2">
                                                <p className="text-sm">
                                                    <span className="text-[hsl(var(--color-text-muted))]">T. Inactivo: </span>
                                                    <span className="font-bold text-orange-400 text-lg">{hornoData.total_inactive_time_minutes} min</span>
                                                </p>
                                                <p className="text-sm">
                                                    <span className="text-[hsl(var(--color-text-muted))]">Ciclos: </span>
                                                    <span className="font-medium text-lg">{hornoData.cycle_count}</span>
                                                </p>
                                            </div>

                                            {/* Gráfico */}
                                            {hornoData.grafico_series && hornoData.grafico_series.length > 0 && (
                                                <div className="w-full h-64 bg-white rounded-lg p-2 shadow-inner">
                                                    <Plot
                                                        data={hornoData.grafico_series}
                                                        layout={{
                                                            margin: { t: 10, r: 10, l: 40, b: 30 },
                                                            xaxis: { title: { text: '' } },
                                                            yaxis: { title: { text: 'Temp (°C)' } },
                                                            showlegend: false,
                                                            hovermode: 'closest'
                                                        }}
                                                        config={{ responsive: true, displayModeBar: false }}
                                                        style={{ width: '100%', height: '100%' }}
                                                    />
                                                </div>
                                            )}

                                            {/* Detalle de Episodios */}
                                            <div className="mt-2">
                                                <h4 className="font-medium mb-2 text-sm text-[hsl(var(--color-text-muted))]">Detalle de Episodios:</h4>
                                                {hornoData.episodios && hornoData.episodios.length > 0 ? (
                                                    <div className="flex flex-col gap-3">
                                                        {hornoData.episodios.map((ep: any, idx: number) => (
                                                            <div key={idx} className="bg-[hsl(var(--color-bg-tertiary))] p-3 rounded text-sm grid grid-cols-2 gap-2">
                                                                <div className="col-span-2 sm:col-span-1">
                                                                    <p><span className="text-[hsl(var(--color-text-muted))]">Inicio:</span> {ep.start}</p>
                                                                    <p><span className="text-[hsl(var(--color-text-muted))]">Fin:</span> {ep.end}</p>
                                                                </div>
                                                                <div className="col-span-2 sm:col-span-1 flex flex-col justify-center">
                                                                    <p className="ml-auto font-bold text-orange-400">{ep.duration_min} min</p>
                                                                </div>
                                                                <div className="col-span-2 mt-1">
                                                                    <input
                                                                        type="text"
                                                                        value={(batchCauses[hornoName] && batchCauses[hornoName][idx]) || ''}
                                                                        onChange={(e) => setBatchCauses(prev => ({
                                                                            ...prev,
                                                                            [hornoName]: {
                                                                                ...(prev[hornoName] || {}),
                                                                                [idx]: e.target.value
                                                                            }
                                                                        }))}
                                                                        placeholder="Causa (Ej: falta de carga...)"
                                                                        className="w-full px-2 py-1 text-xs rounded bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] focus:outline-none focus:ring-1 focus:ring-[hsl(var(--color-primary))]"
                                                                    />
                                                                </div>
                                                            </div>
                                                        ))}
                                                    </div>
                                                ) : (
                                                    <p className="text-xs italic text-[hsl(var(--color-text-muted))]">Sin tiempos muertos registrados</p>
                                                )}
                                            </div>
                                        </>
                                    ) : (
                                        <div className="p-4 bg-red-500/10 rounded-lg text-red-500 text-sm">
                                            <strong>Error:</strong> {hornoData.error || 'Fallo de consulta'}
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                </motion.div>
            )}

            {/* Interfaz de Piezas Quietas */}
            {auditType === 'stalled_pieces' && (
                <>
                    {/* Formulario para ejecutar análisis */}
                    <div className="card p-6">
                        <h2 className="text-xl font-semibold mb-4">Análisis de Piezas Quietas</h2>
                        <p className="text-[hsl(var(--color-text-muted))] mb-6">
                            Este análisis identifica piezas que han estado esperando en producción por períodos prolongados,
                            tanto en hornos (ENTH, CURV) como en la estación de empalme.
                        </p>

                        <div className="flex justify-end">
                            <button
                                onClick={handleAnalyze}
                                disabled={loading}
                                className="btn btn-primary flex items-center gap-2"
                            >
                                {loading ? (
                                    <>
                                        <Loader2 className="w-4 h-4 animate-spin" />
                                        Consultando...
                                    </>
                                ) : (
                                    <>
                                        <ClipboardCheck className="w-4 h-4" />
                                        Consultar Piezas Quietas
                                    </>
                                )}
                            </button>
                        </div>
                    </div>

                    {/* Resultados de Piezas Quietas */}
                    {stalledPiecesResult && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="space-y-6"
                        >
                            {/* Estadísticas Generales */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-6">Resumen General</h2>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                    {/* Estadísticas de Hornos */}
                                    <div className="bg-gradient-to-br from-orange-500/10 to-red-500/10 border border-orange-500/20 rounded-lg p-6">
                                        <div className="flex items-center gap-3 mb-4">
                                            <div className="w-12 h-12 rounded-full bg-orange-500/20 flex items-center justify-center">
                                                <Flame className="w-6 h-6 text-orange-400" />
                                            </div>
                                            <h3 className="text-lg font-semibold">Hornos (ENTH, CURV)</h3>
                                        </div>
                                        <div className="space-y-2">
                                            <div className="flex justify-between">
                                                <span className="text-[hsl(var(--color-text-muted))]">Total de piezas:</span>
                                                <span className="font-bold text-orange-400">{stalledPiecesResult.stats.furnaces.total}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span className="text-[hsl(var(--color-text-muted))]">Críticas (Rojo/Negro):</span>
                                                <span className="font-bold text-red-400">{stalledPiecesResult.stats.furnaces.critical}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span className="text-[hsl(var(--color-text-muted))]">Promedio de horas:</span>
                                                <span className="font-bold">{stalledPiecesResult.stats.furnaces.avg_hours.toFixed(1)}h</span>
                                            </div>
                                        </div>
                                    </div>

                                    {/* Estadísticas de Empalme */}
                                    <div className="bg-gradient-to-br from-purple-500/10 to-pink-500/10 border border-purple-500/20 rounded-lg p-6">
                                        <div className="flex items-center gap-3 mb-4">
                                            <div className="w-12 h-12 rounded-full bg-purple-500/20 flex items-center justify-center">
                                                <AlertTriangle className="w-6 h-6 text-purple-400" />
                                            </div>
                                            <h3 className="text-lg font-semibold">Empalme (05EMPAL)</h3>
                                        </div>
                                        <div className="space-y-2">
                                            <div className="flex justify-between">
                                                <span className="text-[hsl(var(--color-text-muted))]">Total de piezas:</span>
                                                <span className="font-bold text-purple-400">{stalledPiecesResult.stats.empalme.total}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span className="text-[hsl(var(--color-text-muted))]">Críticas (Rojo/Negro):</span>
                                                <span className="font-bold text-red-400">{stalledPiecesResult.stats.empalme.critical}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span className="text-[hsl(var(--color-text-muted))]">Promedio de horas:</span>
                                                <span className="font-bold">{stalledPiecesResult.stats.empalme.avg_hours.toFixed(1)}h</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Tabla de Piezas en Hornos */}
                            {stalledPiecesResult.furnaces.length > 0 && (
                                <div className="card p-6">
                                    <div className="flex items-center justify-between mb-4">
                                        <div>
                                            <h2 className="text-xl font-semibold inline-block mr-3">Piezas en Hornos (≥12h)</h2>
                                            <span className="text-sm text-[hsl(var(--color-text-muted))]">
                                                {stalledPiecesResult.furnaces.length} piezas
                                            </span>
                                        </div>
                                        <button
                                            onClick={() => exportToExcel(stalledPiecesResult.furnaces, 'Piezas_Quietas_Hornos')}
                                            className="btn btn-secondary flex items-center gap-2 text-sm py-1.5 px-3"
                                            title="Exportar a Excel"
                                        >
                                            <Download className="w-4 h-4" />
                                            Exportar
                                        </button>
                                    </div>
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left p-3">Orden</th>
                                                    <th className="text-left p-3">Tipo Pieza</th>
                                                    <th className="text-left p-3">Vehículo</th>
                                                    <th className="text-left p-3">Nivel</th>
                                                    <th className="text-left p-3">Horno</th>
                                                    <th className="text-right p-3">Horas Quietas</th>
                                                    <th className="text-center p-3">TOC</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {stalledPiecesResult.furnaces.map((piece, idx) => (
                                                    <tr
                                                        key={idx}
                                                        className="border-b border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))]"
                                                    >
                                                        <td className="p-3 font-medium">{piece.Orden}</td>
                                                        <td className="p-3">{piece.tipoPieza}</td>
                                                        <td className="p-3">{piece.Vehiculo}</td>
                                                        <td className="p-3">{piece.Nivel}</td>
                                                        <td className="p-3">{piece.KeyModel || '-'}</td>
                                                        <td className="p-3 text-right font-bold">{piece.Horas}h</td>
                                                        <td className="p-3 text-center">
                                                            <span
                                                                className={`px-3 py-1 rounded-full text-xs font-medium ${piece.ColorTOC === 'Negro'
                                                                    ? 'bg-gray-900 text-white'
                                                                    : piece.ColorTOC === 'Rojo'
                                                                        ? 'bg-red-500 text-white'
                                                                        : piece.ColorTOC === 'Amarillo'
                                                                            ? 'bg-yellow-500 text-black'
                                                                            : piece.ColorTOC === 'Verde'
                                                                                ? 'bg-green-500 text-white'
                                                                                : 'bg-blue-500 text-white'
                                                                    }`}
                                                            >
                                                                {piece.ColorTOC}
                                                            </span>
                                                        </td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            )}

                            {/* Tabla de Piezas en Empalme */}
                            {stalledPiecesResult.empalme.length > 0 && (
                                <div className="card p-6">
                                    <div className="flex items-center justify-between mb-4">
                                        <div>
                                            <h2 className="text-xl font-semibold inline-block mr-3">Piezas en Empalme (≥10h, Críticas)</h2>
                                            <span className="text-sm text-[hsl(var(--color-text-muted))]">
                                                {stalledPiecesResult.empalme.length} piezas
                                            </span>
                                        </div>
                                        <button
                                            onClick={() => exportToExcel(stalledPiecesResult.empalme, 'Piezas_Quietas_Empalme')}
                                            className="btn btn-secondary flex items-center gap-2 text-sm py-1.5 px-3"
                                            title="Exportar a Excel"
                                        >
                                            <Download className="w-4 h-4" />
                                            Exportar
                                        </button>
                                    </div>
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left p-3">Orden</th>
                                                    <th className="text-left p-3">Tipo Pieza</th>
                                                    <th className="text-left p-3">Vehículo</th>
                                                    <th className="text-left p-3">Nivel</th>
                                                    <th className="text-right p-3">Horas Quietas</th>
                                                    <th className="text-center p-3">TOC</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {stalledPiecesResult.empalme.map((piece, idx) => (
                                                    <tr
                                                        key={idx}
                                                        className="border-b border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))]"
                                                    >
                                                        <td className="p-3 font-medium">{piece.Orden}</td>
                                                        <td className="p-3">{piece.tipoPieza}</td>
                                                        <td className="p-3">{piece.Vehiculo}</td>
                                                        <td className="p-3">{piece.Nivel}</td>
                                                        <td className="p-3 text-right font-bold">{piece.Horas}h</td>
                                                        <td className="p-3 text-center">
                                                            <span
                                                                className={`px-3 py-1 rounded-full text-xs font-medium ${piece.ColorTOC === 'Negro'
                                                                    ? 'bg-gray-900 text-white'
                                                                    : piece.ColorTOC === 'Rojo'
                                                                        ? 'bg-red-500 text-white'
                                                                        : 'bg-yellow-500 text-black'
                                                                    }`}
                                                            >
                                                                {piece.ColorTOC}
                                                            </span>
                                                        </td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            )}

                            {/* Mensaje cuando no hay datos */}
                            {stalledPiecesResult.furnaces.length === 0 && stalledPiecesResult.empalme.length === 0 && (
                                <div className="card p-12 text-center">
                                    <CheckCircle className="w-16 h-16 text-green-400 mx-auto mb-4" />
                                    <p className="text-xl text-[hsl(var(--color-text))]">
                                        ¡Excelente! No hay piezas estancadas en este momento.
                                    </p>
                                    <p className="text-sm text-[hsl(var(--color-text-muted))] mt-2">
                                        Todos los procesos están fluyendo normalmente.
                                    </p>
                                </div>
                            )}
                        </motion.div>
                    )}
                </>
            )}

            {/* Interfaz de Variables SALH (SPC) */}
            {auditType === 'spc_variables' && (
                <>
                    {/* Formulario de análisis SPC */}
                    <div className="card p-6">
                        <h2 className="text-xl font-semibold mb-6">Control Estadístico de Procesos (SPC)</h2>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
                            {/* Selector de Tabla */}
                            <div>
                                <label className="block text-sm font-medium mb-2">Tabla de Análisis</label>
                                <select
                                    value={selectedTable}
                                    onChange={(e) => {
                                        setSelectedTable(e.target.value)
                                        setSelectedColumn('')
                                        setSpcAnalysisResult(null)
                                    }}
                                    className="w-full px-4 py-2 rounded-lg border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))] focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]"
                                >
                                    <option value="">Seleccionar tabla...</option>
                                    <option value="agua">SF_Pruebas_Agua</option>
                                    <option value="gasp">SF_Esfuerzos_GASP</option>
                                    <option value="curvbomb">AppLiberacionSalidaHornos</option>
                                </select>
                            </div>

                            {/* Selector de Columna */}
                            <div>
                                <label className="block text-sm font-medium mb-2">Columna/Zona</label>
                                <select
                                    value={selectedColumn}
                                    onChange={(e) => setSelectedColumn(e.target.value)}
                                    disabled={!selectedTable}
                                    className="w-full px-4 py-2 rounded-lg border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))] focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))] disabled:opacity-50"
                                >
                                    <option value="">Seleccionar columna...</option>
                                    {selectedTable && <option value="Todas">📊 Todas (Análisis Combinado)</option>}
                                    {selectedTable === 'agua' && ['Zona_1', 'Zona_2', 'Zona_3', 'Zona_4', 'Zona_5', 'Zona_6', 'Zona_7', 'Zona_8'].map(col => (
                                        <option key={col} value={col}>{col}</option>
                                    ))}
                                    {selectedTable === 'gasp' && ['Zona_A', 'Zona_B', 'Zona_C', 'Zona_D', 'Zona_E', 'Zona_F', 'Zona_G', 'Zona_H', 'Zona_Extra', 'Zona_I'].map(col => (
                                        <option key={col} value={col}>{col}</option>
                                    ))}
                                    {selectedTable === 'curvbomb' && ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T'].map(col => (
                                        <option key={col} value={col}>{col}</option>
                                    ))}
                                </select>
                            </div>

                            {/* Botón de Análisis */}
                            <div className="flex items-end">
                                <button
                                    onClick={async () => {
                                        if (!selectedTable || !selectedColumn) {
                                            alert('Selecciona tabla y columna')
                                            return
                                        }
                                        setLoading(true)
                                        setSpcAnalysisResult(null)
                                        try {
                                            const response = await api.post('/spc/analyze', {
                                                tabla: selectedTable,
                                                columna: selectedColumn
                                            })
                                            setSpcAnalysisResult(response.data)
                                        } catch (error: any) {
                                            alert('Error: ' + (error.response?.data?.detail || error.message))
                                        } finally {
                                            setLoading(false)
                                        }
                                    }}
                                    disabled={loading || !selectedTable || !selectedColumn}
                                    className="btn btn-primary w-full flex items-center justify-center gap-2"
                                >
                                    {loading ? (
                                        <>
                                            <Loader2 className="w-4 h-4 animate-spin" />
                                            Analizando...
                                        </>
                                    ) : (
                                        <>
                                            <ClipboardCheck className="w-4 h-4" />
                                            Analizar
                                        </>
                                    )}
                                </button>
                            </div>
                        </div>

                        {/* Consulta por Orden */}
                        <div className="border-t border-[hsl(var(--color-border))] pt-6 mt-6">
                            <h3 className="text-lg font-semibold mb-4">Consulta por Orden/OP</h3>
                            <div className="flex gap-4">
                                <input
                                    type="text"
                                    value={orderQuery}
                                    onChange={(e) => setOrderQuery(e.target.value)}
                                    placeholder="Ingrese número de orden..."
                                    className="flex-1 px-4 py-2 rounded-lg border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))] focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]"
                                />
                                <button
                                    onClick={async () => {
                                        if (!orderQuery.trim()) {
                                            alert('Ingrese un número de orden')
                                            return
                                        }
                                        setLoading(true)
                                        setSpcOrderResult(null)
                                        try {
                                            const response = await api.post('/spc/query-order', {
                                                numero_orden: orderQuery
                                            })
                                            setSpcOrderResult(response.data)
                                        } catch (error: any) {
                                            alert('Error: ' + (error.response?.data?.detail || error.message))
                                        } finally {
                                            setLoading(false)
                                        }
                                    }}
                                    disabled={loading}
                                    className="btn btn-secondary flex items-center gap-2"
                                >
                                    {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ClipboardCheck className="w-4 h-4" />}
                                    Consultar
                                </button>
                            </div>
                        </div>
                    </div>

                    {/* Resultados de Análisis SPC */}
                    {spcAnalysisResult && spcAnalysisResult.success && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="space-y-6"
                        >
                            {/* Estadísticos Descriptivos */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4">📊 Estadísticos Descriptivos - {spcAnalysisResult.columna}</h2>
                                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Registros</p>
                                        <p className="text-xl font-bold">{spcAnalysisResult.limites_estadisticos.count}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Media</p>
                                        <p className="text-xl font-bold">{spcAnalysisResult.limites_estadisticos.media?.toFixed(4)}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Mediana</p>
                                        <p className="text-xl font-bold">{spcAnalysisResult.limites_estadisticos.mediana?.toFixed(4)}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Desv. Est.</p>
                                        <p className="text-xl font-bold">{spcAnalysisResult.limites_estadisticos.desv_est?.toFixed(4)}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Mínimo</p>
                                        <p className="text-xl font-bold">{spcAnalysisResult.limites_estadisticos.min?.toFixed(4)}</p>
                                    </div>
                                    <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Máximo</p>
                                        <p className="text-xl font-bold">{spcAnalysisResult.limites_estadisticos.max?.toFixed(4)}</p>
                                    </div>
                                </div>
                            </div>

                            {/* Límites de Control */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4">📈 Límites de Control</h2>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                    {/* Límites Estadísticos */}
                                    <div className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-6">
                                        <h3 className="font-semibold mb-4 text-orange-400">Límites Estadísticos (I-MR Robusto)</h3>
                                        <div className="space-y-2">
                                            <div className="flex justify-between">
                                                <span>LSC (Superior):</span>
                                                <span className="font-bold">{spcAnalysisResult.limites_estadisticos.LSC?.toFixed(6)}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span>Línea Central:</span>
                                                <span className="font-bold">{spcAnalysisResult.limites_estadisticos.mediana?.toFixed(6)}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span>LIC (Inferior):</span>
                                                <span className="font-bold">{spcAnalysisResult.limites_estadisticos.LIC?.toFixed(6)}</span>
                                            </div>
                                        </div>
                                    </div>

                                    {/* Límites de Proceso */}
                                    <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-6">
                                        <h3 className="font-semibold mb-4 text-red-400">Límites de Especificación (Proceso)</h3>
                                        <div className="space-y-2">
                                            {spcAnalysisResult.limites_proceso.USL !== null && (
                                                <div className="flex justify-between">
                                                    <span>USL (Superior):</span>
                                                    <span className="font-bold">{spcAnalysisResult.limites_proceso.USL?.toFixed(6)}</span>
                                                </div>
                                            )}
                                            {spcAnalysisResult.limites_proceso.LSL !== null && (
                                                <div className="flex justify-between">
                                                    <span>LSL (Inferior):</span>
                                                    <span className="font-bold">{spcAnalysisResult.limites_proceso.LSL?.toFixed(6)}</span>
                                                </div>
                                            )}
                                            <div className="flex justify-between">
                                                <span>Tipo:</span>
                                                <span className="font-bold">{spcAnalysisResult.limites_proceso.tipo}</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Resumen de Violaciones */}
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4">⚠️ Alertas y Violaciones</h2>
                                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                                    <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Proceso Superior</p>
                                        <p className="text-2xl font-bold text-red-400">{spcAnalysisResult.violaciones.proceso_superior.length}</p>
                                    </div>
                                    <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Proceso Inferior</p>
                                        <p className="text-2xl font-bold text-red-400">{spcAnalysisResult.violaciones.proceso_inferior.length}</p>
                                    </div>
                                    <div className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Estadístico Superior</p>
                                        <p className="text-2xl font-bold text-orange-400">{spcAnalysisResult.violaciones.estadistico_superior.length}</p>
                                    </div>
                                    <div className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-4">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))] mb-1">Estadístico Inferior</p>
                                        <p className="text-2xl font-bold text-orange-400">{spcAnalysisResult.violaciones.estadistico_inferior.length}</p>
                                    </div>
                                </div>

                                {spcAnalysisResult.total_violaciones === 0 ? (
                                    <div className="text-center py-8">
                                        <CheckCircle className="w-16 h-16 text-green-400 mx-auto mb-4" />
                                        <p className="text-lg font-semibold">✓ Proceso bajo control</p>
                                        <p className="text-sm text-[hsl(var(--color-text-muted))]">No se detectaron violaciones</p>
                                    </div>
                                ) : (
                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-[hsl(var(--color-border))]">
                                                    <th className="text-left p-3">Fecha/Hora</th>
                                                    <th className="text-right p-3">Valor</th>
                                                    <th className="text-right p-3">Límite</th>
                                                    <th className="text-left p-3">Tipo</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {spcAnalysisResult.violaciones.todas.slice(0, 20).map((v: any, idx: number) => (
                                                    <tr key={idx} className="border-b border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))]">
                                                        <td className="p-3">{new Date(v.fecha).toLocaleString()}</td>
                                                        <td className="p-3 text-right font-bold text-red-400">{v.valor.toFixed(6)}</td>
                                                        <td className="p-3 text-right">{v.limite.toFixed(6)}</td>
                                                        <td className="p-3">{v.tipo}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                        {spcAnalysisResult.violaciones.todas.length > 20 && (
                                            <p className="text-sm text-[hsl(var(--color-text-muted))] mt-2 text-center">
                                                Mostrando 20 de {spcAnalysisResult.violaciones.todas.length} violaciones
                                            </p>
                                        )}
                                    </div>
                                )}
                            </div>

                            {/* Gráfico Interactivo */}
                            {spcAnalysisResult.grafico_data && (
                                <div className="card p-6">
                                    <h2 className="text-xl font-semibold mb-4">📊 Gráfico de Control</h2>
                                    <div className="bg-white rounded-lg p-4">
                                        <Plot
                                            data={spcAnalysisResult.grafico_data.series as any[]}
                                            layout={{
                                                title: { text: `Control Estadístico - ${spcAnalysisResult.tabla_nombre} - ${spcAnalysisResult.columna}` },
                                                xaxis: { title: { text: 'Fecha' } },
                                                yaxis: { title: { text: 'Valor' } },
                                                hovermode: 'closest',
                                                showlegend: true,
                                                legend: { orientation: 'h', y: -0.2 },
                                                shapes: spcAnalysisResult.grafico_data.shapes,
                                                annotations: [
                                                    ...(spcAnalysisResult.limites_estadisticos.LSC ? [{
                                                        x: 1, xref: 'paper' as const, xanchor: 'left' as const,
                                                        y: spcAnalysisResult.limites_estadisticos.LSC, yanchor: 'middle' as const,
                                                        text: `LSC: ${spcAnalysisResult.limites_estadisticos.LSC.toFixed(4)}`,
                                                        showarrow: false,
                                                        font: { color: 'orange', size: 10 }
                                                    }] : []),
                                                    ...(spcAnalysisResult.limites_proceso.USL ? [{
                                                        x: 0, xref: 'paper' as const, xanchor: 'right' as const,
                                                        y: spcAnalysisResult.limites_proceso.USL, yanchor: 'middle' as const,
                                                        text: `USL: ${spcAnalysisResult.limites_proceso.USL.toFixed(4)}`,
                                                        showarrow: false,
                                                        font: { color: 'red', size: 10 }
                                                    }] : [])
                                                ]
                                            }}
                                            config={{ responsive: true, displayModeBar: true }}
                                            style={{ width: '100%', height: '600px' }}
                                        />
                                    </div>
                                </div>
                            )}
                        </motion.div>
                    )}

                    {/* Resultados de Consulta por Orden */}
                    {spcOrderResult && spcOrderResult.success && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="card p-6"
                        >
                            <h2 className="text-xl font-semibold mb-4">📋 Resultados para Orden: {spcOrderResult.numero_orden}</h2>
                            <p className="text-sm text-[hsl(var(--color-text-muted))] mb-6">
                                Encontrados en {spcOrderResult.total_tablas_con_datos} tabla(s)
                            </p>

                            {/* Resultados por tabla */}
                            <div className="space-y-6">
                                {/* Tabla Agua */}
                                {spcOrderResult.resultados.agua && (
                                    <div className="border border-[hsl(var(--color-border))] rounded-lg p-4">
                                        <h3 className="font-semibold mb-3 text-blue-400">SF_Pruebas_Agua</h3>
                                        <div className="overflow-x-auto">
                                            <table className="w-full text-sm">
                                                <thead>
                                                    <tr className="border-b border-[hsl(var(--color-border))]">
                                                        <th className="text-left p-2">Fecha</th>
                                                        <th className="text-left p-2">Tipo Pieza</th>
                                                        {['Zona_1', 'Zona_2', 'Zona_3', 'Zona_4', 'Zona_5', 'Zona_6', 'Zona_7', 'Zona_8'].map(z => (
                                                            <th key={z} className="text-right p-2">{z}</th>
                                                        ))}
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {spcOrderResult.resultados.agua.map((row: any, idx: number) => (
                                                        <tr key={idx} className="border-b border-[hsl(var(--color-border))]/50">
                                                            <td className="p-2">{new Date(row.Date).toLocaleDateString()}</td>
                                                            <td className="p-2">{row.Tipo_Pieza}</td>
                                                            {['Zona_1', 'Zona_2', 'Zona_3', 'Zona_4', 'Zona_5', 'Zona_6', 'Zona_7', 'Zona_8'].map(z => (
                                                                <td key={z} className={`p-2 text-right ${row[z] > 0.35 ? 'text-red-400 font-bold' : ''}`}>
                                                                    {row[z] !== null && row[z] !== undefined ? Number(row[z]).toFixed(4) : '-'}
                                                                </td>
                                                            ))}
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
                                    </div>
                                )}

                                {/* Tabla GASP */}
                                {spcOrderResult.resultados.gasp && (
                                    <div className="border border-[hsl(var(--color-border))] rounded-lg p-4">
                                        <h3 className="font-semibold mb-3 text-green-400">SF_Esfuerzos_GASP</h3>
                                        <div className="overflow-x-auto">
                                            <table className="w-full text-sm">
                                                <thead>
                                                    <tr className="border-b border-[hsl(var(--color-border))]">
                                                        <th className="text-left p-2">Fecha</th>
                                                        <th className="text-left p-2">Modelo</th>
                                                        {['Zona_A', 'Zona_B', 'Zona_C', 'Zona_D', 'Zona_E', 'Zona_F', 'Zona_G', 'Zona_H', 'Zona_I'].map(z => (
                                                            <th key={z} className="text-right p-2">{z}</th>
                                                        ))}
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {spcOrderResult.resultados.gasp.map((row: any, idx: number) => (
                                                        <tr key={idx} className="border-b border-[hsl(var(--color-border))]/50">
                                                            <td className="p-2">{new Date(row.Date).toLocaleDateString()}</td>
                                                            <td className="p-2">{row.ClaveModelo}</td>
                                                            {['Zona_A', 'Zona_B', 'Zona_C', 'Zona_D', 'Zona_E', 'Zona_F', 'Zona_G', 'Zona_H', 'Zona_I'].map(z => (
                                                                <td key={z} className={`p-2 text-right ${row[z] <= 0 ? 'text-red-400 font-bold' : ''}`}>
                                                                    {row[z] !== null && row[z] !== undefined ? Number(row[z]).toFixed(4) : '-'}
                                                                </td>
                                                            ))}
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
                                    </div>
                                )}

                                {/* Tabla CurvBomb */}
                                {spcOrderResult.resultados.curvbomb && (
                                    <div className="border border-[hsl(var(--color-border))] rounded-lg p-4">
                                        <h3 className="font-semibold mb-3 text-purple-400">AppLiberacionSalidaHornos</h3>
                                        <div className="overflow-x-auto">
                                            <table className="w-full text-sm">
                                                <thead>
                                                    <tr className="border-b border-[hsl(var(--color-border))]">
                                                        <th className="text-left p-2">Fecha</th>
                                                        <th className="text-left p-2">Pieza</th>
                                                        <th className="text-left p-2">Estado</th>
                                                        {['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T'].map(z => (
                                                            <th key={z} className="text-right p-2">{z}</th>
                                                        ))}
                                                        <th className="text-right p-2 text-blue-300 border-l border-[hsl(var(--color-border))]">B.Arriba</th>
                                                        <th className="text-right p-2 text-blue-300">B.Abajo</th>
                                                        <th className="text-right p-2 text-blue-300">B.A</th>
                                                        <th className="text-right p-2 text-blue-300">B.BCentral</th>
                                                        <th className="text-right p-2 text-blue-300">B.C</th>
                                                        <th className="text-right p-2 text-blue-300">B.DCentral</th>
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {spcOrderResult.resultados.curvbomb.map((row: any, idx: number) => (
                                                        <tr key={idx} className="border-b border-[hsl(var(--color-border))]/50">
                                                            <td className="p-2">{new Date(row.FechaRegistro).toLocaleDateString()}</td>
                                                            <td className="p-2">{row.Pieza}</td>
                                                            <td className="p-2">{row.Estado}</td>
                                                            {['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T'].map(z => (
                                                                <td key={z} className={`p-2 text-right ${row[z] > 2.0 ? 'text-red-400 font-bold' : ''}`}>
                                                                    {row[z] !== null && row[z] !== undefined ? Number(row[z]).toFixed(4) : '-'}
                                                                </td>
                                                            ))}
                                                            <td className="p-2 text-right border-l border-[hsl(var(--color-border))]">{row.BombaArriba !== null && row.BombaArriba !== undefined ? Number(row.BombaArriba).toFixed(4) : '-'}</td>
                                                            <td className="p-2 text-right">{row.BombaAbajo !== null && row.BombaAbajo !== undefined ? Number(row.BombaAbajo).toFixed(4) : '-'}</td>
                                                            <td className="p-2 text-right">{row.BombaA !== null && row.BombaA !== undefined ? Number(row.BombaA).toFixed(4) : '-'}</td>
                                                            <td className="p-2 text-right">{row.BombaBCentral !== null && row.BombaBCentral !== undefined ? Number(row.BombaBCentral).toFixed(4) : '-'}</td>
                                                            <td className="p-2 text-right">{row.BombaC !== null && row.BombaC !== undefined ? Number(row.BombaC).toFixed(4) : '-'}</td>
                                                            <td className="p-2 text-right">{row.BombaDCentral !== null && row.BombaDCentral !== undefined ? Number(row.BombaDCentral).toFixed(4) : '-'}</td>
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
                                    </div>
                                )}

                                {spcOrderResult.total_tablas_con_datos === 0 && (
                                    <div className="text-center py-12">
                                        <AlertTriangle className="w-16 h-16 text-orange-400 mx-auto mb-4" />
                                        <p className="text-lg">No se encontraron registros para esta orden</p>
                                    </div>
                                )}
                            </div>
                        </motion.div>
                    )}
                </>
            )}

            {/* ===== CONSULTA RAMPA ===== */}
            {auditType === 'consulta_rampa' && (
                <>
                    {/* Configuración */}
                    <div className="card p-6">
                        <h2 className="text-xl font-semibold mb-6">Consulta de Rampa Térmica</h2>

                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                            {/* Selector de Horno */}
                            <div>
                                <label className="block text-sm font-medium mb-2">
                                    <Flame className="w-4 h-4 inline mr-2" />
                                    Seleccionar Horno
                                </label>
                                <select
                                    value={rampFurnace}
                                    onChange={(e) => {
                                        setRampFurnace(e.target.value)
                                        setRampResult(null)
                                        loadSignalsForHorno(e.target.value)
                                    }}
                                    className="w-full px-4 py-3 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]/50"
                                >
                                    <option value="">Seleccionar horno...</option>
                                    {FURNACES.map(f => (
                                        <option key={f.id} value={f.id}>{f.name}</option>
                                    ))}
                                </select>
                            </div>

                            {/* Rango de Tiempo */}
                            <div className="lg:col-span-1">
                                <label className="block text-sm font-medium mb-2">
                                    <Calendar className="w-4 h-4 inline mr-2" />
                                    Rango de Tiempo
                                </label>
                                <div className="grid grid-cols-2 gap-3">
                                    {/* Inicio */}
                                    <div className="space-y-1">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))]">Inicio</p>
                                        <div className="flex gap-2">
                                            <input
                                                type="date"
                                                value={rampStartDate}
                                                onChange={(e) => setRampStartDate(e.target.value)}
                                                className="flex-1 px-3 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]/50"
                                            />
                                            <input
                                                type="time"
                                                value={rampStartTime}
                                                onChange={(e) => setRampStartTime(e.target.value)}
                                                className="px-3 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]/50"
                                            />
                                        </div>
                                    </div>
                                    {/* Fin */}
                                    <div className="space-y-1">
                                        <p className="text-xs text-[hsl(var(--color-text-muted))]">Fin</p>
                                        <div className="flex gap-2">
                                            <input
                                                type="date"
                                                value={rampEndDate}
                                                onChange={(e) => setRampEndDate(e.target.value)}
                                                className="flex-1 px-3 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]/50"
                                            />
                                            <input
                                                type="time"
                                                value={rampEndTime}
                                                onChange={(e) => setRampEndTime(e.target.value)}
                                                className="px-3 py-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]/50"
                                            />
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Selector de Señales */}
                            {availableSignals.length > 0 && (
                                <div className="lg:col-span-2">
                                    <div className="flex items-center justify-between mb-3">
                                        <label className="block text-sm font-medium">
                                            <Clock className="w-4 h-4 inline mr-2" />
                                            Señales a Visualizar
                                            <span className="ml-2 text-xs text-[hsl(var(--color-text-muted))]">
                                                ({selectedSignals.length}/{availableSignals.length} seleccionadas)
                                            </span>
                                        </label>
                                        <div className="flex gap-2">
                                            <button
                                                onClick={() => setSelectedSignals([...availableSignals])}
                                                className="text-xs px-3 py-1 rounded border border-[hsl(var(--color-border))] hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors"
                                            >
                                                Todas
                                            </button>
                                            <button
                                                onClick={() => setSelectedSignals([])}
                                                className="text-xs px-3 py-1 rounded border border-[hsl(var(--color-border))] hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors"
                                            >
                                                Ninguna
                                            </button>
                                        </div>
                                    </div>
                                    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2 p-4 bg-[hsl(var(--color-bg-tertiary))] rounded-lg border border-[hsl(var(--color-border))]">
                                        {availableSignals.map(signal => (
                                            <label
                                                key={signal}
                                                className={`flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer transition-all text-sm ${
                                                    selectedSignals.includes(signal)
                                                        ? 'bg-[hsl(var(--color-primary))]/20 border border-[hsl(var(--color-primary))]/40 text-[hsl(var(--color-primary))]'
                                                        : 'hover:bg-[hsl(var(--color-bg-elevated))] border border-transparent'
                                                }`}
                                            >
                                                <input
                                                    type="checkbox"
                                                    checked={selectedSignals.includes(signal)}
                                                    onChange={() => toggleSignalSelection(signal)}
                                                    className="w-4 h-4 accent-[hsl(var(--color-primary))]"
                                                />
                                                <span className="truncate" title={signal}>{signal}</span>
                                            </label>
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Loading de señales */}
                            {loadingSignals && (
                                <div className="lg:col-span-2 flex items-center gap-3 text-[hsl(var(--color-text-muted))]">
                                    <Loader2 className="w-4 h-4 animate-spin" />
                                    <span className="text-sm">Cargando señales del horno...</span>
                                </div>
                            )}

                            {/* Mensaje cuando no hay horno seleccionado */}
                            {!rampFurnace && !loadingSignals && (
                                <div className="lg:col-span-2 text-center py-4 text-[hsl(var(--color-text-muted))] text-sm">
                                    Selecciona un horno para ver las señales disponibles
                                </div>
                            )}

                            {/* Botón Ejecutar */}
                            <div className="lg:col-span-2 flex justify-end">
                                <button
                                    onClick={handleRampAnalyze}
                                    disabled={rampLoading || !rampFurnace || selectedSignals.length === 0}
                                    className="btn btn-primary flex items-center gap-2"
                                >
                                    {rampLoading ? (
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

                    {/* Resultados */}
                    {rampResult && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="space-y-6"
                        >
                            {rampResult.success ? (
                                <>
                                    {/* Gráfico interactivo */}
                                    <div className="card p-6">
                                        <div className="flex items-center justify-between mb-4">
                                            <h2 className="text-xl font-semibold">Gráfico de Análisis</h2>
                                            <span className="text-sm text-[hsl(var(--color-text-muted))]">
                                                {rampFurnace} · {selectedSignals.length} señale{selectedSignals.length !== 1 ? 's' : ''}
                                            </span>
                                        </div>
                                        {rampResult.series ? (
                                            <ThermalCycleChart
                                                data={rampResult.series}
                                                title={`Consulta Rampa - ${rampResult.horno}`}
                                            />
                                        ) : rampResult.grafico_base64 ? (
                                            <div className="bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4">
                                                <img
                                                    src={`data:image/png;base64,${rampResult.grafico_base64}`}
                                                    alt="Análisis Térmico"
                                                    className="w-full h-auto"
                                                />
                                            </div>
                                        ) : null}
                                    </div>

                                    {/* Tabla de datos de ciclos */}
                                    {rampResult.ciclos && Object.keys(rampResult.ciclos).length > 0 && (
                                        <div className="card p-6">
                                            <h2 className="text-xl font-semibold mb-4">Datos de Ciclos por Señal</h2>
                                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                                                {Object.entries(rampResult.ciclos).map(([senal, datos]: [string, any]) => (
                                                    <div
                                                        key={senal}
                                                        className="p-4 rounded-lg bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-border-hover))] transition-all"
                                                    >
                                                        <h3 className="font-semibold text-sm mb-3 truncate" title={senal}>{senal}</h3>
                                                        <div className="space-y-2 text-sm">
                                                            <div className="flex justify-between">
                                                                <span className="text-[hsl(var(--color-text-muted))]">Temp. Máx:</span>
                                                                <span className="font-semibold text-orange-400">{datos.max_temp?.toFixed(1)}°C</span>
                                                            </div>
                                                            <div className="flex justify-between">
                                                                <span className="text-[hsl(var(--color-text-muted))]">Temp. Mín:</span>
                                                                <span className="font-semibold text-blue-400">{datos.min_temp?.toFixed(1)}°C</span>
                                                            </div>
                                                            <div className="flex justify-between">
                                                                <span className="text-[hsl(var(--color-text-muted))]">Ciclos:</span>
                                                                <span className="font-semibold">{datos.duraciones?.length ?? 0}</span>
                                                            </div>
                                                            <div className="flex justify-between">
                                                                <span className="text-[hsl(var(--color-text-muted))]">Tendencia:</span>
                                                                <span className="font-semibold">{datos.tendencia_pendiente?.toFixed(4)}</span>
                                                            </div>
                                                            <div className="flex justify-between">
                                                                <span className="text-[hsl(var(--color-text-muted))]">R²:</span>
                                                                <span className="font-semibold">{datos.tendencia_r2?.toFixed(3)}</span>
                                                            </div>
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
                                            <Flame className="w-8 h-8 text-red-400" />
                                        </div>
                                        <h3 className="text-lg font-semibold mb-2">Error en el Análisis</h3>
                                        <p className="text-[hsl(var(--color-text-secondary))]">
                                            {rampResult.error || 'No se pudo completar el análisis'}
                                        </p>
                                    </div>
                                </div>
                            )}
                        </motion.div>
                    )}

                    {/* Empty state */}
                    {!rampResult && !rampLoading && (
                        <div className="card p-12">
                            <div className="text-center">
                                <div className="w-20 h-20 rounded-full bg-gradient-to-br from-orange-500 to-red-500 flex items-center justify-center mx-auto mb-6">
                                    <Flame className="w-10 h-10 text-white" />
                                </div>
                                <h3 className="text-xl font-semibold mb-2">Consulta de Rampa Térmica</h3>
                                <p className="text-[hsl(var(--color-text-secondary))] mb-4 max-w-md mx-auto">
                                    Selecciona el horno, el rango de fechas y las señales que deseas visualizar,
                                    luego presiona <strong>Ejecutar Análisis</strong>.
                                </p>
                                <div className="flex items-center justify-center gap-8 text-sm text-[hsl(var(--color-text-muted))]">
                                    <div className="flex items-center gap-2">
                                        <Flame className="w-4 h-4" />
                                        <span>Ciclos Térmicos</span>
                                    </div>
                                    <div className="flex items-center gap-2">
                                        <Calendar className="w-4 h-4" />
                                        <span>Análisis Histórico</span>
                                    </div>
                                    <div className="flex items-center gap-2">
                                        <Clock className="w-4 h-4" />
                                        <span>Filtro de Señales</span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    )}
                </>
            )}

        </div>
    )
}
