import { useState, useEffect } from 'react'
import { Camera, Settings, Maximize2, ShieldAlert, ArrowLeft, Power, Cpu, Flame, ZoomIn, X, RefreshCcw, Scan } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area, LineChart, Line, Legend, ReferenceLine } from 'recharts'
import api from '../lib/api'
import { format, subHours, parseISO } from 'date-fns'

// Resistors layout from oven_config.json
const OVEN_RESISTORS = [
    { id: "IZQ_TECHO_A", name: "Techo Izq A", x: [0, 400], z: [0, 2337] },
    { id: "IZQ_TECHO_B", name: "Techo Izq B", x: [400, 800], z: [0, 2337] },
    { id: "IZQ_TECHO_C", name: "Techo Izq C", x: [800, 1200], z: [0, 2337] },
    { id: "CEN_TECHO", name: "Techo Centro", x: [1200, 1700], z: [0, 2337] },
    { id: "DER_TECHO_C", name: "Techo Der C", x: [1700, 2100], z: [0, 2337] },
    { id: "DER_TECHO_B", name: "Techo Der B", x: [2100, 2500], z: [0, 2337] },
    { id: "DER_TECHO_A", name: "Techo Der A", x: [2500, 2900], z: [0, 2337] },
    { id: "IZQ_FRENTE", name: "Frente Izquierdo", x: [0, 966], z: [0, 300] },
    { id: "CEN_FRENTE", name: "Frente Centro", x: [966, 1934], z: [0, 300] },
    { id: "DER_FRENTE", name: "Frente Derecho", x: [1934, 2900], z: [0, 300] },
    { id: "IZQ_FONDO", name: "Fondo Izquierdo", x: [0, 966], z: [2037, 2337] },
    { id: "CEN_FONDO", name: "Fondo Centro", x: [966, 1934], z: [2037, 2337] },
    { id: "DER_FONDO", name: "Fondo Derecho", x: [1934, 2900], z: [2037, 2337] },
    { id: "IZQ_PUERTA", name: "Puerta Izq", x: [0, 300], z: [0, 2337] },
    { id: "DER_PUERTA", name: "Puerta Der", x: [2600, 2900], z: [0, 2337] }
]

// Furnaces available in the plant
const FURNACES = [
    { id: '01-HCV001', name: 'Horno de Curvado 1', type: 'Curvado', active: false },
    { id: '01-HCV002', name: 'Horno de Curvado 2', type: 'Curvado', active: true },
    { id: '01-HCV09', name: 'Horno de Curvado 9', type: 'Curvado', active: false },
    { id: '01-HCV10', name: 'Horno de Curvado 10', type: 'Curvado', active: false },
    { id: '01-S01', name: 'Horno Schott 1', type: 'Curvado', active: false },
    { id: '01-S02', name: 'Horno Schott 2', type: 'Curvado', active: false },
    { id: '01-S03', name: 'Horno Schott 3', type: 'Curvado', active: false },
]

// --- Componentes de Monitoreo Térmico (Reutilizables) ---
function ThermalChartLayout({ 
    title, data, loading, yDomain, 
    referenceX, referenceLabel, durationLabel,
    durationColor = 'teal'
}: { 
    title: string, data: any[], loading: boolean, yDomain: [number, number],
    referenceX?: string, referenceLabel?: string, durationLabel?: string | null,
    durationColor?: 'teal' | 'orange' | 'blue'
}) {
    const colorClasses = {
        teal: 'text-teal-600 bg-teal-500/10 border-teal-500/20',
        orange: 'text-orange-600 bg-orange-500/10 border-orange-500/20',
        blue: 'text-blue-600 bg-blue-500/10 border-blue-500/20'
    };

    return (
        <div className="card p-6 h-[460px] flex flex-col shadow-xl border-teal-500/10 relative">
            <h3 className="text-[11px] font-bold text-[hsl(var(--color-text-muted))] uppercase tracking-widest mb-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                    {title}
                    {durationLabel && (
                        <span className={`ml-2 px-2 py-0.5 rounded border font-mono text-[9px] font-bold uppercase ${colorClasses[durationColor]}`}>
                            {durationLabel}
                        </span>
                    )}
                </div>
                {loading && <RefreshCcw className="w-3 h-3 animate-spin text-teal-500" />}
            </h3>

            <div className="flex-1 w-full h-full">
                <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data} margin={{ top: 20, right: 30, left: 0, bottom: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--color-border))" strokeOpacity={0.5} />
                        <XAxis
                            dataKey="time"
                            fontSize={11}
                            tick={{ fill: 'hsl(var(--color-text-muted))' }}
                            axisLine={false}
                            tickLine={false}
                            dy={10}
                        />
                        <YAxis
                            fontSize={11}
                            tick={{ fill: 'hsl(var(--color-text-muted))' }}
                            axisLine={false}
                            tickLine={false}
                            domain={yDomain}
                        />
                        <Tooltip
                            contentStyle={{ backgroundColor: 'hsl(var(--color-bg-secondary))', borderColor: 'hsl(var(--color-border))', fontSize: '12px', borderRadius: '12px', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                            itemStyle={{ fontSize: '11px', padding: '2px 0' }}
                        />
                        <Legend 
                            verticalAlign="top" 
                            align="right"
                            height={40} 
                            iconType="circle" 
                            wrapperStyle={{ fontSize: '11px', paddingBottom: '20px' }} 
                        />
                        {referenceX && (
                            <ReferenceLine 
                                x={referenceX} 
                                stroke="#64748b" 
                                strokeWidth={2}
                                strokeDasharray="5 5"
                                label={{ 
                                    value: referenceLabel, 
                                    position: 'insideBottomRight', 
                                    fill: '#64748b', 
                                    fontSize: 9, 
                                    fontWeight: 'bold',
                                    offset: 10
                                }} 
                            />
                        )}
                        <Line name="Control" type="monotone" dataKey="control" stroke="#f97316" strokeWidth={3} dot={false} activeDot={{ r: 6, strokeWidth: 0 }} />
                        <Line name="Setpoint" type="monotone" dataKey="setpoint" stroke="#3b82f6" strokeWidth={3} strokeDasharray="6 4" dot={false} />
                    </LineChart>
                </ResponsiveContainer>
            </div>
        </div>
    )
}

function SynchronizedOvenMonitoring({ furnaceId }: { furnaceId: string }) {
    const [curvadoData, setCurvadoData] = useState<any[]>([])
    const [pc3Data, setPc3Data] = useState<any[]>([])
    const [pc3Duration, setPc3Duration] = useState<string | null>(null)
    const [bendingElapsed, setBendingElapsed] = useState<string | null>(null)
    const [loading, setLoading] = useState(true)
    const [pieceStart, setPieceStart] = useState<string | null>(null)
    const [cycleEndTime, setCycleEndTime] = useState<number | null>(null)

    const fetchSyncData = async () => {
        setLoading(true)
        // Utilidad para normalizacion de valores industriales (sensores con comas o ceros ruidosos)
        const parseValue = (v: any): number | null => {
            if (v === null || v === undefined || v === 0 || v === '0') return null
            const cleaned = parseFloat(String(v).replace(',', '.'))
            return isNaN(cleaned) ? null : cleaned
        }

        try {
            const now = new Date()
            const fmt = (d: Date) => format(d, 'yyyy-MM-dd HH:mm:ss.000')

            const curvadoRes = await api.post('/furnace/analyze-cycles', {
                horno: furnaceId,
                start_time: fmt(new Date(now.getTime() - 150 * 60000)), // 2.5 horas de historial (150 min)
                end_time: fmt(now),
                señales_seleccionadas: ['Curvado_TemperaturaControl', 'Curvado_TemperaturaSetpoint']
            })

            let lastJumpTime: string | null = null

            if (curvadoRes.data.series) {
                const pointsMap: Record<number, any> = {}
                curvadoRes.data.series.forEach((serie: any) => {
                    // Unificacion de señales por nombre: 'Setpoint' -> llave setpoint | 'Control' -> llave control
                    const isSetpoint = serie.name.toLowerCase().includes('setpoint')
                    const key = isSetpoint ? 'setpoint' : 'control'
                    
                    serie.x.forEach((tiempoSQL: string, idx: number) => {
                        const isoStr = tiempoSQL.replace(' ', 'T')
                        const dObj = new Date(isoStr)
                        // Normalizacion a segundos para asegurar el merge ante desincronias milisegundales
                        const tKey = Math.floor(dObj.getTime() / 1000) * 1000
                        
                        if (!pointsMap[tKey]) {
                            // Creacion de objeto base unificado con las llaves que espera Recharts
                            pointsMap[tKey] = {
                                timestamp: tKey,
                                time: format(dObj, 'HH:mm'),
                                timeISO: isoStr,
                                control: null,
                                setpoint: null
                            }
                        }
                        const datoSQL = serie.y[idx]
                        const val = (datoSQL === 0 || datoSQL === '0' || datoSQL === null) ? null : Number(String(datoSQL).replace(',', '.'))
                        pointsMap[tKey][key] = val
                    })
                })

                // Conversion del diccionario a array ordenado por tiempo
                let unificadoArray = Object.values(pointsMap).sort((a: any, b: any) => a.timestamp - b.timestamp)

                // --- Lógica de Interpolación (Relleno de Datos) ---
                let lastControl: number | null = null
                let lastSetpoint: number | null = null

                unificadoArray = unificadoArray.map((p: any) => {
                    if (p.control === null) p.control = lastControl
                    else lastControl = p.control
                    
                    if (p.setpoint === null) p.setpoint = lastSetpoint
                    else lastSetpoint = p.setpoint
                    
                    return p
                })

                const fullCurvado = unificadoArray

                // Busqueda inteligente mediante barrido inverso para detectar el flanco de subida real
                let potentialJumps: { idx: number, trend: number, timeISO: string }[] = [];
                
                for (let i = fullCurvado.length - 1; i >= 1; i--) {
                    const currentSP = fullCurvado[i].setpoint;
                    const prevSP = fullCurvado[i - 1]?.setpoint;
                    
                    if (currentSP !== null && prevSP !== null && currentSP >= 585 && prevSP <= 550) {
                        let pointsAhead = fullCurvado.slice(i, i + 4);
                        const isStable = pointsAhead.length >= 3 && pointsAhead.every(p => (p.setpoint || 0) >= 580);
                        
                        if (!isStable) continue;

                        const startTemp = fullCurvado[i].control || 0;
                        const endIdx = Math.min(i + 10, fullCurvado.length - 1);
                        const endTemp = fullCurvado[endIdx]?.control || startTemp;
                        const trend = endTemp - startTemp;

                        potentialJumps.push({ idx: i, trend, timeISO: fullCurvado[i].timeISO });
                    }
                }

                // Para "Pieza Actual" siempre priorizamos el salto estable mas reciente.
                // Esto asegura que si hubo un ciclo previo hace mas de 30-50 min, se ignore
                // y el cronometro refleje solo la pieza que esta actualmente en proceso.
                if (potentialJumps.length > 0) {
                    lastJumpTime = potentialJumps[0].timeISO;
                }

                if (!lastJumpTime && fullCurvado.length > 0) {
                    const lastP = fullCurvado[fullCurvado.length - 1] as any;
                    if ((parseValue(lastP.setpoint) || 0) > 590) {
                        lastJumpTime = fullCurvado[0].timeISO;
                    }
                }

                // Determinacion del fin de ciclo para congelar el cronometro
                if (lastJumpTime) {
                    const cyclePoints = fullCurvado.filter(p => p.timeISO >= lastJumpTime!);
                    // Se busca el ULTIMO punto donde el setpoint estuvo en rango de trabajo (>= 550)
                    // Esto evita que el cronometro se congele en valles temporales si el setpoint vuelve a subir.
                    const lastHighPoint = [...cyclePoints].reverse().find(p => (p.setpoint || 0) >= 550);
                    
                    // Si el ultimo punto recibido del buffer sigue siendo alto, el ciclo esta activo en tiempo real.
                    const isCurrentlyActive = (fullCurvado[fullCurvado.length - 1].setpoint || 0) >= 550;

                    if (isCurrentlyActive) {
                        setCycleEndTime(null);
                    } else if (lastHighPoint) {
                        // El ciclo termino en el ultimo descenso definitivo detectado
                        setCycleEndTime(lastHighPoint.timestamp);
                    } else {
                        setCycleEndTime(null);
                    }
                } else {
                    setCycleEndTime(null);
                }

                const filtered = lastJumpTime 
                    ? fullCurvado.filter(p => p.timeISO >= lastJumpTime!)
                    : fullCurvado

                const displayCurvado = filtered.length > 5 ? filtered : fullCurvado
                setCurvadoData([...displayCurvado])
            }

            setPieceStart(lastJumpTime)
            // ... resto de logica PC3 ...

            const pc3Signals = ['PC3_TemperaturaControl', 'PC3_TemperaturaSetpoint']
            let pc3Start: string, pc3End: string

            // Sincronizacion: el end_time de PC3 coincide exactamente con el inicio del curvado
            if (lastJumpTime) {
                const xTime = parseISO(lastJumpTime)
                pc3End = lastJumpTime 
                // Se solicita un buffer inicial amplio para buscar el punto minimo de entrada
                pc3Start = format(new Date(xTime.getTime() - 180 * 60000), 'yyyy-MM-dd HH:mm:ss.000')
            } else {
                pc3End = fmt(now)
                pc3Start = fmt(subHours(now, 2.5))
            }

            const pc3Res = await api.post('/furnace/analyze-cycles', {
                horno: furnaceId,
                start_time: pc3Start,
                end_time: pc3End,
                señales_seleccionadas: pc3Signals
            })

            if (pc3Res.data.series) {
                const pointsMap: Record<number, any> = {}
                pc3Res.data.series.forEach((serie: any) => {
                    // Verificación flexible de setpoint para admitir variaciones en el nombre de la señal
                    const isSetpoint = serie.name.toLowerCase().includes('set') || serie.name.toLowerCase().includes('consigna')
                    const key = isSetpoint ? 'setpoint' : 'control'

                    serie.x.forEach((t: string, idx: number) => {
                        const isoStr = t.replace(' ', 'T')
                        const dObj = new Date(isoStr)
                        const tKey = Math.floor(dObj.getTime() / 1000) * 1000
                        if (!pointsMap[tKey]) {
                            pointsMap[tKey] = {
                                timestamp: tKey,
                                time: format(dObj, 'HH:mm'),
                                timeISO: isoStr,
                                control: null,
                                setpoint: null
                            }
                        }
                        const datoSQL = serie.y[idx]
                        // Unificacion de llaves control y setpoint tras limpieza de valores nulos o ruidosos
                        pointsMap[tKey][key] = (datoSQL === 0 || datoSQL === '0' || datoSQL === null) ? null : Number(String(datoSQL).replace(',', '.'))
                    })
                })

                let unificadoPC3 = Object.values(pointsMap).sort((a: any, b: any) => a.timestamp - b.timestamp)
                
                // Proceso de interpolacion para asegurar continuidad en las series temporales
                let lastControlPC3: number | null = null
                let lastSetpointPC3: number | null = null

                unificadoPC3 = unificadoPC3.map((p: any) => {
                    if (p.control === null) p.control = lastControlPC3
                    else lastControlPC3 = p.control
                    
                    if (p.setpoint === null) p.setpoint = lastSetpointPC3
                    else lastSetpointPC3 = p.setpoint
                    return p
                })

                // Logica de deteccion de inicioRealPC3 buscando el punto donde la temperatura cayo a un minimo
                let displayPC3 = unificadoPC3
                let startIdx = -1
                if (lastJumpTime) {
                    const bendStartTS = parseISO(lastJumpTime).getTime()
                    
                    // Se busca hacia atras el punto donde el control fue menor o igual a 395 grados
                    for (let i = displayPC3.length - 1; i >= 0; i--) {
                        const temp = displayPC3[i].control
                        if (temp !== null && temp <= 395) {
                            startIdx = i
                            break
                        }
                    }

                    if (startIdx !== -1) {
                        // Se recorta el array desde el inicioRealPC3 detectado
                        displayPC3 = displayPC3.slice(startIdx)
                    } else {
                        // Resiliencia: en caso de no detectar el minimo se aplica ventana default de 90 minutos
                        const limitTS = bendStartTS - (90 * 60000)
                        displayPC3 = displayPC3.filter(p => p.timestamp >= limitTS)
                    }

                    // Calculo de la diferencia de tiempo en minutos y segundos
                    if (displayPC3.length > 0) {
                        const startTS = displayPC3[0].timestamp;
                        const endTS = bendStartTS;
                        const diffMs = Math.max(0, endTS - startTS);
                        
                        const mins = Math.floor(diffMs / 60000);
                        const secs = Math.floor((diffMs % 60000) / 1000);
                        setPc3Duration(`${mins}:${secs.toString().padStart(2, '0')}`);
                    } else {
                        setPc3Duration(null);
                    }
                } else {
                    setPc3Duration(null);
                }

                setPc3Data([...displayPC3])
                console.log("DEBUG PC3: Primer punto del array final:", displayPC3[0]);
            } else {
                setPc3Data([])
                setPc3Duration(null)
            }
        } catch (error) {
            console.error("Error in sync thermal monitoring:", error)
        } finally {
            setLoading(false)
        }
    }

    // Timer dedicado para el cronometro de curvado (actualizacion cada segundo)
    useEffect(() => {
        if (!pieceStart) {
            setBendingElapsed(null)
            return
        }

        const updateTimer = () => {
            const startTS = parseISO(pieceStart).getTime()
            // Si el ciclo ya termino, el cronometro se congela en cycleEndTime
            const endTS = cycleEndTime || Date.now()
            const diffMs = Math.max(0, endTS - startTS)
            
            const totalSecs = Math.floor(diffMs / 1000)
            const h = Math.floor(totalSecs / 3600)
            const m = Math.floor((totalSecs % 3600) / 60)
            const s = totalSecs % 60
            
            const hStr = h > 0 ? `${h}:` : ''
            const mStr = m.toString().padStart(2, '0')
            const sStr = s.toString().padStart(2, '0')
            
            setBendingElapsed(`${hStr}${mStr}:${sStr}`)
        }

        updateTimer()
        const timerId = setInterval(updateTimer, 1000)
        return () => clearInterval(timerId)
    }, [pieceStart, cycleEndTime])

    useEffect(() => {
        fetchSyncData()
        // Reduccion de intervalo a 10s para una supervision termica mas agil
        const interval = setInterval(fetchSyncData, 10000)
        return () => clearInterval(interval)
    }, [])

    return (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-4 w-full md:col-span-2">
            <ThermalChartLayout
                title="CABINA CURVADO - PIEZA ACTUAL"
                data={curvadoData}
                loading={loading}
                yDomain={[450, 700]}
                durationLabel={bendingElapsed ? `TIEMPO EN PROCESO: ${bendingElapsed}` : null}
                durationColor="orange"
            />
            <ThermalChartLayout
                title={pieceStart ? "PRECALENTAMIENTO 3 - HISTÓRICO DE ESTA PIEZA" : "PRECALENTAMIENTO 3 - TIEMPO REAL"}
                data={pc3Data}
                loading={loading && pc3Data.length === 0}
                yDomain={[380, 550]}
                referenceX={pc3Data.length > 0 && pc3Duration ? pc3Data[0].time : undefined}
                referenceLabel="Entrada Pieza"
                durationLabel={pc3Duration ? `DURACION PC3: ${pc3Duration}` : null}
            />
        </div>
    )
}

export default function AutonomousBending() {
    const [selectedFurnace, setSelectedFurnace] = useState<string | null>(null)
    const [isAutoControl, setIsAutoControl] = useState(true)
    const [zoomedCamera, setZoomedCamera] = useState<string | null>(null)
    const [imageTimestamp, setImageTimestamp] = useState<number>(Date.now())
    const [showConfig, setShowConfig] = useState(false)
    const [visionData, setVisionData] = useState<any>(null)
    const [telemetry, setTelemetry] = useState<any[]>([])
    const [, setConfig] = useState<any>({
        thermal_thresholds: { min: 580, max: 620 },
        inertia: 0.1,
        safety_distances: { min_fall: 5, max_fall: 30 }
    })
    const [isWatchdogActive, setIsWatchdogActive] = useState(false)
    const [activeCameras, setActiveCameras] = useState(['izq', 'cen', 'der'])
    const [visibleStreams, setVisibleStreams] = useState<string[]>(['original', 'reflections', 'depth'])

    const toggleCamera = (id: string) => {
        setActiveCameras(prev => 
            prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
        )
    }

    const toggleStream = (id: string) => {
        setVisibleStreams(prev =>
            prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
        )
    }

    // Poll latest metrics and status
    useEffect(() => {
        if (!selectedFurnace) return

        let frameCount = 0
        const fetchData = async () => {
            try {
                const [latestRes, statusRes] = await Promise.all([
                    api.get('/vision/latest'),
                    api.get('/vision/status')
                ])

                setVisionData(latestRes.data)

                const now = Date.now() / 1000
                if (now - statusRes.data.heartbeat > 5) {
                    setIsWatchdogActive(true)
                } else {
                    setIsWatchdogActive(false)
                }

                setTelemetry(prev => {
                    const newData = [...prev, {
                        time: new Date().toLocaleTimeString(),
                        fall: latestRes.data.metrics.fall_distance,
                        inertia: latestRes.data.metrics.inertia_speed
                    }]
                    return newData.slice(-30)
                })

                if (isAutoControl && latestRes.data.off_list.length > 0) {
                    await api.post('/vision/command', {
                        action: "set_resistances",
                        target: "off_list",
                        value: latestRes.data.off_list
                    })
                }

                frameCount++
                if (frameCount % 2 === 0) {
                    await api.post('/vision/ping')
                    setImageTimestamp(Date.now())
                }

            } catch (error) {
                console.error("Error fetching vision data:", error)
                setIsWatchdogActive(true)
            }
        }

        const interval = setInterval(fetchData, 1000)
        return () => clearInterval(interval)
    }, [selectedFurnace, isAutoControl])

    // Load config on mount
    useEffect(() => {
        const loadConfig = async () => {
            try {
                const res = await api.get('/vision/config')
                setConfig(res.data)
            } catch (error) {
                console.error("Error loading config:", error)
            }
        }
        loadConfig()
    }, [])


    if (!selectedFurnace) {
        return (
            <div className="space-y-6">
                <div className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold gradient-text">Curvado Autónomo</h1>
                        <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                            Seleccione un horno para monitoreo de cámaras y análisis de inteligencia artificial
                        </p>
                    </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {FURNACES.map((furnace) => (
                        <motion.div
                            key={furnace.id}
                            whileHover={furnace.active ? { scale: 1.02 } : {}}
                            whileTap={furnace.active ? { scale: 0.98 } : {}}
                            onClick={() => furnace.active && setSelectedFurnace(furnace.id)}
                            className={`relative overflow-hidden rounded-2xl border ${furnace.active
                                ? 'border-teal-500/50 bg-[hsl(var(--color-bg-secondary))] cursor-pointer shadow-lg shadow-teal-500/10'
                                : 'border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-tertiary))] opacity-60 cursor-not-allowed'
                                } p-6 transition-all`}
                        >
                            <div className="absolute top-4 right-4 flex items-center gap-2">
                                {furnace.active ? (
                                    <span className="flex items-center gap-2 text-xs font-medium text-teal-600 bg-teal-600/10 px-2 py-1 rounded-full">
                                        <div className="w-2 h-2 rounded-full bg-teal-500 animate-pulse"></div>
                                        Cámaras Activas
                                    </span>
                                ) : (
                                    <span className="flex items-center gap-2 text-xs font-medium text-[hsl(var(--color-text-muted))] bg-[hsl(var(--color-border))] px-2 py-1 rounded-full">
                                        <div className="w-2 h-2 rounded-full bg-red-400/50"></div>
                                        Fuera de línea
                                    </span>
                                )}
                            </div>

                            <div className={`w-12 h-12 rounded-xl flex items-center justify-center mb-4 ${furnace.active ? 'bg-teal-500/10 text-teal-600' : 'bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-muted))]'
                                }`}>
                                <Cpu className="w-6 h-6" />
                            </div>

                            <h3 className={`text-xl font-bold mb-1 ${furnace.active ? 'text-[hsl(var(--color-text-primary))]' : 'text-[hsl(var(--color-text-muted))]'}`}>
                                {furnace.name}
                            </h3>
                            <p className="text-sm text-[hsl(var(--color-text-muted))] text-teal-600/70">{furnace.type}</p>
                        </motion.div>
                    ))}
                </div>
            </div>
        )
    }

    const furnaceConfig = FURNACES.find(f => f.id === selectedFurnace)
    const currentState = visionData?.state || 'En Espera'

    return (
        <div className="relative space-y-4">
            {/* Watchdog Overlay */}
            <AnimatePresence>
                {isWatchdogActive && (
                    <motion.div
                        initial={{ opacity: 0, y: -20 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -20 }}
                        className="fixed top-20 left-1/2 -translate-x-1/2 z-[100] bg-red-600 text-white px-6 py-3 rounded-full flex items-center gap-3 shadow-2xl border border-white/20"
                    >
                        <ShieldAlert className="w-6 h-6 animate-bounce" />
                        <div className="font-bold">CRITICAL: Watchdog Offline</div>
                    </motion.div>
                )}
            </AnimatePresence>

            <div className="flex items-center justify-between bg-[hsl(var(--color-bg-secondary))] p-4 rounded-xl border border-[hsl(var(--color-border))] shadow-sm">
                <div className="flex items-center gap-4">
                    <button
                        onClick={() => setSelectedFurnace(null)}
                        className="p-2 hover:bg-[hsl(var(--color-bg-tertiary))] rounded-lg transition-colors text-[hsl(var(--color-text-secondary))]"
                    >
                        <ArrowLeft className="w-5 h-5" />
                    </button>
                    <div>
                        <h1 className="text-xl font-bold text-[hsl(var(--color-text-primary))] flex items-center gap-3">
                            <Flame className="w-5 h-5 text-teal-600" />
                            {furnaceConfig?.name}
                        </h1>
                        <div className="text-xs text-teal-600 flex items-center gap-2 mt-1 font-medium">
                            <div className={`w-1.5 h-1.5 rounded-full ${isWatchdogActive ? 'bg-red-500' : 'bg-teal-500 animate-pulse'}`}></div>
                            Backend detección: {isWatchdogActive ? 'DESCONECTADO' : 'ACTIVO'}
                        </div>
                    </div>
                </div>

                <div className="flex items-center gap-4">
                    {/* Filtros de Cámaras Activas */}
                    <div className="hidden md:flex items-center gap-2 px-3 py-1.5 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-xl shadow-inner mr-2">
                        <span className="text-[9px] font-bold text-[hsl(var(--color-text-muted))] uppercase tracking-tighter mr-2">Cámaras:</span>
                        {[
                            { id: 'izq', label: 'IZQ' },
                            { id: 'cen', label: 'CEN' },
                            { id: 'der', label: 'DER' },
                        ].map((cam) => (
                            <button
                                key={cam.id}
                                onClick={() => toggleCamera(cam.id)}
                                className={`px-2 py-1 rounded-lg text-[9px] font-bold transition-all ${
                                    activeCameras.includes(cam.id)
                                        ? 'bg-orange-500/10 text-orange-600 border border-orange-500/30'
                                        : 'text-[hsl(var(--color-text-muted))] grayscale border border-transparent opacity-40'
                                }`}
                            >
                                {cam.label}
                            </button>
                        ))}
                    </div>

                    {/* Filtros de Capas de Cámara */}
                    <div className="hidden md:flex items-center gap-2 px-3 py-1.5 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] rounded-xl shadow-inner mr-2">
                        <span className="text-[9px] font-bold text-[hsl(var(--color-text-muted))] uppercase tracking-tighter mr-2">Capas:</span>
                        {[
                            { id: 'original', label: 'Original', color: 'teal', icon: Camera },
                            { id: 'reflections', label: 'Reflejos', color: 'blue', icon: Cpu },
                            { id: 'depth', label: 'Profundidad', color: 'purple', icon: Maximize2 },
                        ].map((filter) => (
                            <button
                                key={filter.id}
                                onClick={() => toggleStream(filter.id)}
                                className={`flex items-center gap-1.5 px-2 py-1 rounded-lg text-[9px] font-bold transition-all ${
                                    visibleStreams.includes(filter.id)
                                        ? `bg-${filter.color}-500/10 text-${filter.color}-600 border border-${filter.color}-500/30`
                                        : 'text-[hsl(var(--color-text-muted))] grayscale border border-transparent opacity-60'
                                }`}
                            >
                                <filter.icon className="w-3 h-3" />
                                {filter.label.toUpperCase()}
                            </button>
                        ))}
                    </div>

                    <div className="flex items-center gap-2 bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] p-1 rounded-lg">
                        <span className={`text-[10px] font-bold px-2 py-1 rounded ${isAutoControl ? 'bg-teal-500/20 text-teal-600' : 'text-[hsl(var(--color-text-muted))]'}`}>AUTO</span>
                        <button
                            onClick={() => setIsAutoControl(!isAutoControl)}
                            className={`relative w-12 h-6 rounded-full transition-colors ${isAutoControl ? 'bg-teal-500' : 'bg-slate-300'}`}
                        >
                            <div className={`absolute top-1 w-4 h-4 rounded-full bg-white transition-all shadow-sm ${isAutoControl ? 'left-7' : 'left-1'}`}></div>
                        </button>
                        <span className={`text-[10px] font-bold px-2 py-1 rounded ${!isAutoControl ? 'bg-amber-500/20 text-amber-600' : 'text-[hsl(var(--color-text-muted))]'}`}>MANUAL</span>
                    </div>

                    <button
                        onClick={() => setShowConfig(!showConfig)}
                        className="p-2 hover:bg-teal-500/10 rounded-lg text-teal-600 border border-teal-500/30 transition-all active:scale-95 shadow-sm"
                    >
                        <Settings className="w-5 h-5" />
                    </button>
                </div>
            </div>

            {/* Master Grid Structure: Left Column (Vision + Telemetry) | Right Column (Furnace Control) */}
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
                <div className="lg:col-span-3 flex flex-col gap-6">
                    {/* Camera Visions con layout dinamico segun seleccion activa */}
                    <div className={`grid grid-cols-1 ${
                        activeCameras.length === 3 ? 'md:grid-cols-3' : 
                        activeCameras.length === 2 ? 'md:grid-cols-2' : 
                        'md:grid-cols-1'
                    } gap-6`}>
                        {['izq', 'cen', 'der'].filter(id => activeCameras.includes(id)).map((camId) => {
                            const camName = camId === 'izq' ? 'Izquierda' : camId === 'cen' ? 'Central' : 'Derecha';
                            return (
                                <div key={camId} className="flex flex-col gap-4">
                                    <div className="flex items-center gap-2 px-1">
                                        <div className="w-2 h-2 rounded-full bg-teal-500 shadow-[0_0_8px_rgba(20,184,166,0.5)]"></div>
                                        <h3 className="text-xs font-bold tracking-wider text-[hsl(var(--color-text-secondary))] uppercase font-mono">
                                            Cámara {camName}
                                        </h3>
                                    </div>

                                    <AnimatePresence mode="popLayout">
                                        {[
                                            { id: `cam_${camId}`, filterId: 'original', label: 'ORIGINAL', icon: Camera, color: 'teal' },
                                            { id: `detections_${camId}`, filterId: 'reflections', label: 'IA REFLEJOS', icon: Cpu, color: 'blue' },
                                            { id: `depth_${camId}`, filterId: 'depth', label: 'IA PROFUNDIDAD', icon: Maximize2, color: 'purple' }
                                        ].filter(s => visibleStreams.includes(s.filterId)).map((stream) => (
                                            <motion.div
                                                key={stream.id}
                                                layout
                                                initial={{ opacity: 0, scale: 0.95 }}
                                                animate={{ opacity: 1, scale: 1 }}
                                                exit={{ opacity: 0, scale: 0.95 }}
                                                transition={{ duration: 0.2 }}
                                                className="bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-xl overflow-hidden relative aspect-video group shadow-sm hover:shadow-md transition-all"
                                            >
                                                <div className="absolute top-2 left-2 z-20 text-[8px] font-bold font-mono bg-white/90 px-1.5 py-0.5 rounded text-[hsl(var(--color-text-primary))] border border-[hsl(var(--color-border))] flex items-center gap-1.5 shadow-sm">
                                                    <stream.icon className={`w-2.5 h-2.5 text-${stream.color}-600`} />
                                                    {stream.label}
                                                </div>
                                                <div className="w-full h-full bg-[hsl(var(--color-bg-tertiary))] relative flex items-center justify-center overflow-hidden">
                                                    <img
                                                        src={visionData?.images_b64?.[stream.id]
                                                            ? `data:image/jpeg;base64,${visionData.images_b64[stream.id]}`
                                                            : `${import.meta.env.VITE_API_URL || 'http://localhost:8310'}/api/vision/stream/${stream.id}?t=${imageTimestamp}`
                                                        }
                                                        alt={stream.label}
                                                        className="w-full h-full object-cover relative z-10"
                                                        onError={(e) => {
                                                            (e.target as HTMLImageElement).src = `data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="100" fill="%23222"/></svg>`
                                                        }}
                                                    />
                                                    <div className="flex flex-col items-center justify-center text-slate-500/20 absolute inset-0 z-0">
                                                        <Scan className="w-8 h-8 opacity-20" />
                                                        <p className="mt-2 text-[8px] font-mono tracking-widest uppercase opacity-30">No signal</p>
                                                    </div>
                                                </div>
                                                <div className="absolute bottom-2 right-2 z-20 opacity-0 group-hover:opacity-100 transition-opacity">
                                                    <button onClick={() => setZoomedCamera(stream.id)} className="p-1.5 bg-white/80 rounded border border-[hsl(var(--color-border))] text-teal-600 hover:bg-teal-50 shadow-md">
                                                        <ZoomIn className="w-4 h-4" />
                                                    </button>
                                                </div>
                                            </motion.div>
                                        ))}
                                    </AnimatePresence>
                                </div>
                            )
                        })}
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        <motion.div layout className="card p-5">
                            <h3 className="text-[10px] font-bold text-[hsl(var(--color-text-muted))] uppercase tracking-widest mb-4">Distancia de Separación (mm)</h3>
                            <div className="h-[150px]">
                                <ResponsiveContainer width="100%" height="100%">
                                    <AreaChart data={telemetry}>
                                        <Area type="monotone" dataKey="fall" stroke="#0d9488" fill="#0d948822" strokeWidth={2} isAnimationActive={false} />
                                        <XAxis dataKey="time" hide />
                                        <YAxis hide domain={['auto', 'auto']} />
                                    </AreaChart>
                                </ResponsiveContainer>
                            </div>
                        </motion.div>
                        <motion.div layout className="card p-5">
                            <h3 className="text-[10px] font-bold text-[hsl(var(--color-text-muted))] uppercase tracking-widest mb-4">Velocidad Inercia (mm/s)</h3>
                            <div className="h-[150px]">
                                <ResponsiveContainer width="100%" height="100%">
                                    <AreaChart data={telemetry}>
                                        <Area type="monotone" dataKey="inertia" stroke="#ea580c" fill="#ea580c22" strokeWidth={2} isAnimationActive={false} />
                                        <XAxis dataKey="time" hide />
                                        <YAxis hide domain={['auto', 'auto']} />
                                    </AreaChart>
                                </ResponsiveContainer>
                            </div>
                        </motion.div>
                    </div>

                    {/* Integrated Monitoring (Bending & Preheating) - Positioned at bottom as requested */}
                    {selectedFurnace === '01-HCV002' && (
                        <SynchronizedOvenMonitoring furnaceId="01-HCV002" />
                    )}
                </div>

                {/* Right Column: Furnace Lifecycle & Status */}
                <div className="flex flex-col gap-6">
                    <div className="card p-6">
                        <div className="flex items-center gap-4 mb-6">
                            <div className="w-10 h-10 rounded-full bg-teal-500/10 flex items-center justify-center text-teal-600">
                                <Power className="w-5 h-5" />
                            </div>
                            <div>
                                <h3 className="text-[10px] font-bold text-[hsl(var(--color-text-muted))] uppercase tracking-widest">Estado Horno</h3>
                                <p className="text-sm font-bold text-teal-600 uppercase">{currentState}</p>
                            </div>
                        </div>
                        <div className="grid grid-cols-2 gap-2">
                            {['Trabajo', 'Frenado', 'Arribo', 'Enfriamiento'].map((state) => (
                                <div key={state} className={`p-3 rounded-lg border text-[10px] font-bold flex items-center gap-2 ${currentState === state ? 'bg-teal-500/10 border-teal-500/50 text-teal-600' : 'bg-[hsl(var(--color-bg-tertiary))] opacity-40'}`}>
                                    <div className={`w-1.5 h-1.5 rounded-full ${currentState === state ? 'bg-teal-500 animate-pulse' : 'bg-current'}`}></div>
                                    {state.toUpperCase()}
                                </div>
                            ))}
                        </div>
                    </div>

                    <div className="card p-5 flex flex-col h-[400px]">
                        <h3 className="font-bold text-[hsl(var(--color-text-primary))] flex items-center gap-2 mb-4 text-sm">
                            <Cpu className="w-4 h-4 text-purple-600" />
                            RESISTENCIAS (ESTADO HORNO)
                        </h3>
                        <div className="flex-1 bg-[hsl(var(--color-bg-tertiary))] rounded-xl p-3 flex items-center justify-center relative overflow-hidden shadow-inner">
                            <svg viewBox="0 0 2900 2337" className="w-full h-full drop-shadow-2xl">
                                {OVEN_RESISTORS.map(res => {
                                    const isOff = visionData?.off_list?.includes(res.id)
                                    const w = res.x[1] - res.x[0]
                                    const h = res.z[1] - res.z[0]
                                    return (
                                        <g key={res.id}>
                                            <rect
                                                x={res.x[0]} y={res.z[0]} width={w} height={h}
                                                fill={isOff ? 'rgba(239, 68, 68, 0.4)' : 'rgba(34, 197, 94, 0.15)'}
                                                stroke={isOff ? '#f87171' : '#4ade80'}
                                                strokeWidth={25}
                                            />
                                            {w > 300 && (
                                                <text x={res.x[0] + w / 2} y={res.z[0] + h / 2} fill={isOff ? "#ef4444" : "#16a34a"} fontSize="80" fontWeight="bold" textAnchor="middle" alignmentBaseline="central">
                                                    {res.id.split('_').pop()}
                                                </text>
                                            )}
                                        </g>
                                    )
                                })}
                            </svg>
                        </div>
                    </div>
                </div>
            </div>

            {/* Overlays */}
            <AnimatePresence>
                {zoomedCamera && (
                    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-[200] bg-black/90 backdrop-blur-xl flex items-center justify-center p-8">
                        <div className="relative w-full max-w-5xl aspect-video rounded-3xl overflow-hidden shadow-2xl border border-white/10">
                            <button onClick={() => setZoomedCamera(null)} className="absolute top-6 right-6 z-30 p-2 bg-white/10 rounded-full text-white"><X className="w-6 h-6" /></button>
                            <img src={`${import.meta.env.VITE_API_URL || 'http://localhost:8310'}/api/vision/stream/${zoomedCamera}`} alt="Zoomed" className="w-full h-full object-contain bg-black" />
                        </div>
                    </motion.div>
                )}
            </AnimatePresence>

            <AnimatePresence>
                {showConfig && (
                    <>
                        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setShowConfig(false)} className="fixed inset-0 bg-black/40 backdrop-blur-sm z-[150]" />
                        <motion.div initial={{ x: '100%' }} animate={{ x: 0 }} exit={{ x: '100%' }} className="fixed top-0 right-0 h-full w-full max-w-md bg-[hsl(var(--color-bg-secondary))] border-l border-[hsl(var(--color-border))] z-[160] p-8 shadow-2xl overflow-y-auto">
                            <h2 className="text-xl font-bold flex items-center gap-3 mb-8"><Settings className="w-6 h-6 text-teal-600" /> Configuración</h2>
                            <button onClick={() => setShowConfig(false)} className="w-full bg-teal-600 text-white p-4 rounded-xl font-bold mt-4">Cerrar</button>
                        </motion.div>
                    </>
                )}
            </AnimatePresence>
        </div>
    )
}
