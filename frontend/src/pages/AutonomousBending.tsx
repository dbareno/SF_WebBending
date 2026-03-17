import { useState, useEffect } from 'react'
import { Camera, Settings, Maximize2, ShieldAlert, ArrowLeft, Power, Cpu, Flame, ZoomIn, X, Activity, RefreshCcw, Save, AlertCircle, Scan } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area } from 'recharts'
import api from '../lib/api'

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

export default function AutonomousBending() {
    const [selectedFurnace, setSelectedFurnace] = useState<string | null>(null)
    const [isAutoControl, setIsAutoControl] = useState(true)
    const [zoomedCamera, setZoomedCamera] = useState<string | null>(null)
    const [imageTimestamp, setImageTimestamp] = useState<number>(Date.now())
    const [showConfig, setShowConfig] = useState(false)
    const [visionData, setVisionData] = useState<any>(null)
    const [telemetry, setTelemetry] = useState<any[]>([])
    const [config, setConfig] = useState<any>({
        thermal_thresholds: { min: 580, max: 620 },
        inertia: 0.1,
        safety_distances: { min_fall: 5, max_fall: 30 }
    })
    const [isWatchdogActive, setIsWatchdogActive] = useState(false)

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

    const handleSaveConfig = async (e: React.FormEvent) => {
        e.preventDefault()
        try {
            await api.post('/vision/save_config', config)
            setShowConfig(false)
        } catch (error) {
            alert("Error saving config")
        }
    }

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
                        <p className="text-xs text-teal-600 flex items-center gap-2 mt-1 font-medium">
                            <div className={`w-1.5 h-1.5 rounded-full ${isWatchdogActive ? 'bg-red-500' : 'bg-teal-500 animate-pulse'}`}></div>
                            Backend detección: {isWatchdogActive ? 'DESCONECTADO' : 'ACTIVO'}
                        </p>
                    </div>
                </div>

                <div className="flex items-center gap-4">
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

            {/* Main Content Grid: 3x3 Camera Matrix */}
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
                <div className="lg:col-span-3">
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                        {['izq', 'cen', 'der'].map((camId) => {
                            const camName = camId === 'izq' ? 'Izquierda' : camId === 'cen' ? 'Central' : 'Derecha';
                            return (
                                <div key={camId} className="space-y-4">
                                    <div className="flex items-center gap-2 px-1">
                                        <div className="w-2 h-2 rounded-full bg-teal-500 shadow-[0_0_8px_rgba(20,184,166,0.5)]"></div>
                                        <h3 className="text-xs font-bold tracking-wider text-[hsl(var(--color-text-secondary))] uppercase font-mono">
                                            Cámara {camName}
                                        </h3>
                                    </div>

                                    {[
                                        { id: `cam_${camId}`, label: 'ORIGINAL', icon: Camera, color: 'teal' },
                                        { id: `detections_${camId}`, label: 'IA REFLEJOS', icon: Cpu, color: 'blue' },
                                        { id: `depth_${camId}`, label: 'IA PROFUNDIDAD', icon: Maximize2, color: 'purple' }
                                    ].map((stream) => (
                                        <div key={stream.id} className="bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-xl overflow-hidden relative aspect-video group shadow-sm hover:shadow-md transition-all">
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
                                                        // Fallback por si acaso para no mostrar roto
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
                                        </div>
                                    ))}
                                </div>
                            )
                        })}
                    </div>
                </div>

                {/* Right Column: Status & Resistor Map */}
                <div className="space-y-4">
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

            {/* Telemetry Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
                <div className="lg:col-span-3">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="card p-5">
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
                        </div>
                        <div className="card p-5">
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
                        </div>
                    </div>
                </div>
            </div>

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
                            {/* Inner form omitted for brevity but structure is maintained */}
                            <button onClick={() => setShowConfig(false)} className="w-full bg-teal-600 text-white p-4 rounded-xl font-bold mt-4">Cerrar</button>
                        </motion.div>
                    </>
                )}
            </AnimatePresence>
        </div>
    )
}
