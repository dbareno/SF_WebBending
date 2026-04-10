import { useState, useEffect, useCallback } from 'react'
import { Loader2, X, ChevronRight, ShieldCheck, RefreshCw, XCircle, AlertTriangle, LayoutList, Lightbulb, Flame, CheckCircle, Send, User } from 'lucide-react'
import api from '../lib/api'

// ─── Types ────────────────────────────────────────────────────────────────────

interface Operario {
    id: string
    nombre: string
}

interface TipoCargue {
    id_cargue: number
    nombre: string
    posiciones: string[]
    tipos_por_posicion: Record<string, string[]>
}

interface DatosPieza {
    encontrada: boolean
    orden: string
    zfer: string
    tipo_pieza: string
    tipo_pieza_cod: string
    nivel: number | null
    cliente: string
    vehiculo: string
    molde_curvado: string
    set_area: number | null
    color_toc: string
}

interface PosicionState {
    orden: string
    repeticion: string
    datos: DatosPieza | null
    buscando: boolean
    error: string | null
}

type ModalPhase = 'select_horno' | 'select_tipo' | 'fill_ops'
type ValPhase = 'idle' | 'registering' | 'validating' | 'ok' | 'error' | 'correcting' | 'max_intentos'

interface MoldCacheData {
    codHer: string
    codHerNorm: string
    version: string
    pieza: string
    repeticion: string
    estadoContador: 'OK' | 'Precaución' | 'Alerta'
    alertaNivelAlto: boolean
    cantidadUsos: number
    limiteUsos: number
}

interface ValPieza {
    orden: string
    posicion: string
    validador: number
    razon_ajuste: string
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const HORNOS = [
    { codigo: '01-HCV001', label: 'HCV001 — Horno de Curvado 1' },
    { codigo: '01-HCV002', label: 'HCV002 — Horno de Curvado 2' },
    { codigo: '01-HCV009', label: 'HCV009 — Horno de Curvado 9' },
    { codigo: '01-HCV010', label: 'HCV010 — Horno de Curvado 10' },
    { codigo: '01-HCS01', label: 'HCS01  — Horno de Secado 1' },
    { codigo: '01-HCS02', label: 'HCS02  — Horno de Secado 2' },
    { codigo: '01-HCS03', label: 'HCS03  — Horno de Secado 3' },
]

function getTOCColorClass(toc?: string) {
    if (!toc) return 'bg-gray-100 text-gray-700 border border-gray-200'
    const t = toc.toUpperCase()
    if (t.includes('VERDE')) return 'bg-emerald-100 text-emerald-800 border-emerald-200'
    if (t.includes('GRIS')) return 'bg-slate-200 text-slate-800 border-slate-300'
    if (t.includes('BRONC')) return 'bg-amber-100 text-amber-800 border-amber-200'
    if (t.includes('AZUL')) return 'bg-sky-100 text-sky-800 border-sky-200'
    if (t.includes('PRIV')) return 'bg-zinc-800 text-zinc-100 border-zinc-700'
    if (t.includes('CLR') || t.includes('CLEAR')) return 'bg-white text-gray-800 border-gray-300'
    return 'bg-gray-100 text-gray-700 border-gray-200'
}

function normalizeMoldStr(base?: string): string {
    if (!base) return ''
    const match = base.match(/\d+/g)
    if (!match) return ''
    return match.map(n => parseInt(n, 10).toString()).join('-')
}

// ─── Componente Principal ─────────────────────────────────────────────────────

interface ManualCargueModalProps {
    operarios: Operario[]
    onClose: () => void
    onSuccess: () => void
}

export function ManualCargueModal({ operarios, onClose, onSuccess }: ManualCargueModalProps) {
    const [phase, setPhase] = useState<ModalPhase>('select_horno')

    // Paso 1
    const [hornoSeleccionado, setHornoSeleccionado] = useState('')

    // Paso 2
    const [tiposCargue, setTiposCargue] = useState<TipoCargue[]>([])
    const [loadingTipos, setLoadingTipos] = useState(false)
    const [tipoCargue, setTipoCargue] = useState<TipoCargue | null>(null)

    // Paso 3
    const [posiciones, setPosiciones] = useState<Record<string, PosicionState>>({})
    const [idOperario, setIdOperario] = useState('')
    const [operarioError, setOperarioError] = useState<string | null>(null)

    // Masa
    const [masaTotal, setMasaTotal] = useState<number | null>(null)
    const [loadingMasa, setLoadingMasa] = useState(false)

    // Validación
    const [cargueUnico, setCargueUnico] = useState<string | null>(null)
    const [valPiezas, setValPiezas] = useState<ValPieza[]>([])
    const [submitError, setSubmitError] = useState<string | null>(null)
    const [loadingSubmit, setLoadingSubmit] = useState(false)
    const [ordenesEdit, setOrdenesEdit] = useState<Record<string, string>>({})

    // Molds cache
    const [moldsCache, setMoldsCache] = useState<MoldCacheData[]>([])
    const [loadingMolds, setLoadingMolds] = useState(false)

    // ── Estado de Validación Interactiva ────────────────────────────────────────
    const [valPhase, setValPhase] = useState<ValPhase>('idle')
    const [intentosRestantes, setIntentosRestantes] = useState(3)
    const [sugerencias, setSugerencias] = useState<Record<string, any[]>>({})
    const [sugerenciasCargando, setSugerenciasCargando] = useState<Record<string, boolean>>({})
    const [sugerenciasAbierto, setSugerenciasAbierto] = useState<Record<string, boolean>>({})

    // ── 1. Cargar tipos de cargue al seleccionar horno ────────────────────────
    const cargarTiposCargue = useCallback(async (horno: string) => {
        setLoadingTipos(true)
        setTiposCargue([])
        try {
            const { data } = await api.get(`/buffer/smart/cargue-template?horno=${encodeURIComponent(horno)}`)
            setTiposCargue(data)
            setPhase('select_tipo')
        } catch (e) {
            console.error(e)
        } finally {
            setLoadingTipos(false)
        }
    }, [])

    // ── 2. Inicializar posiciones al seleccionar tipo ──────────────────────────
    const seleccionarTipo = useCallback((tipo: TipoCargue) => {
        setTipoCargue(tipo)
        const init: Record<string, PosicionState> = {}
        for (const pos of tipo.posiciones) {
            init[pos] = { orden: '', repeticion: '', datos: null, buscando: false, error: null }
        }
        setPosiciones(init)
        setValPhase('idle')
        setPhase('fill_ops')
        setLoadingMolds(true)
        api.get('/buffer/smart/molds-cache')
            .then(r => setMoldsCache(r.data ?? []))
            .catch(() => { })
            .finally(() => setLoadingMolds(false))
    }, [])

    // ── 3. Buscar datos de OP ─────────────────────────────────────────────────
    const buscarOrden = useCallback(async (pos: string, ordenVal: string) => {
        const orden = ordenVal.trim()
        if (!orden) return
        setPosiciones(prev => ({
            ...prev,
            [pos]: { ...prev[pos], buscando: true, error: null, datos: null }
        }))
        try {
            const { data } = await api.post('/buffer/smart/buscar-orden', { orden })
            if (!data.encontrada) {
                setPosiciones(prev => ({
                    ...prev,
                    [pos]: { ...prev[pos], buscando: false, error: 'OP no encontrada en la base de datos', datos: null }
                }))
            } else {
                setPosiciones(prev => ({
                    ...prev,
                    [pos]: { ...prev[pos], buscando: false, error: null, datos: data }
                }))
            }
        } catch {
            setPosiciones(prev => ({
                ...prev,
                [pos]: { ...prev[pos], buscando: false, error: 'Error al buscar la OP', datos: null }
            }))
        }
    }, [])

    // ── 4. Calcular masa ──────────────────────────────────────────────────────
    useEffect(() => {
        if (phase !== 'fill_ops') return
        const piezasCompletas = Object.values(posiciones).filter(p => p.datos?.encontrada && p.datos.zfer)
        if (!piezasCompletas.length) { setMasaTotal(null); return }
        const zfers = piezasCompletas.map(p => p.datos!.zfer).filter(Boolean)
        setLoadingMasa(true)
        api.post('/buffer/smart/calcular-masa', { zfers })
            .then(r => {
                const masas: Record<string, number> = r.data?.masas_por_zfer ?? {}
                const total = zfers.reduce((acc, z) => acc + (masas[z] ?? 0), 0)
                setMasaTotal(Math.round(total * 1000) / 1000)
            })
            .catch(() => setMasaTotal(null))
            .finally(() => setLoadingMasa(false))
    }, [posiciones, phase])

    // ── 5. Validar operario ───────────────────────────────────────────────────
    const validarOperario = useCallback((val: string) => {
        const op = operarios.find(o => o.id.trim() === val.trim())
        setOperarioError(op ? null : 'ID de operario no válido')
    }, [operarios])

    // ── 6. Guardar & validar cargue ───────────────────────────────────────────
    const todasEncontradas = Object.values(posiciones).every(p => p.datos?.encontrada && !p.error)
    const todasConRep = Object.values(posiciones).every(p => {
        const n = parseInt(p.repeticion, 10)
        return Number.isInteger(n) && n > 0
    })
    const puedeRegistrar = todasEncontradas && todasConRep && idOperario && !operarioError && valPhase === 'idle'

    const handleRegistrar = useCallback(async () => {
        setLoadingSubmit(true)
        setSubmitError(null)
        setValPhase('registering')
        try {
            const piezasPayload = Object.entries(posiciones).map(([pos, estado]) => ({
                posicion: pos,
                orden: estado.orden.trim(),
                repeticion: parseInt(estado.repeticion, 10),
                zfer: estado.datos?.zfer ?? '',
                molde_curvado: estado.datos?.molde_curvado ?? '',
                set_area: estado.datos?.set_area ?? 0,
            }))
            const { data: regData } = await api.post('/buffer/smart/registrar-manual', {
                horno: hornoSeleccionado,
                id_cargue: tipoCargue!.id_cargue,
                id_operario: idOperario,
                piezas: piezasPayload,
            })
            setCargueUnico(regData.cargue_unico)
            setValPhase('validating')
            const { data: valData } = await api.post('/buffer/smart/orquestar', {
                cargue_unico: regData.cargue_unico,
            })
            setValPiezas(valData.piezas ?? [])
            setValPhase(valData.rego === 1 ? 'ok' : 'error')
        } catch (err: any) {
            setSubmitError(err?.response?.data?.detail ?? 'Error al registrar el cargue')
            setValPhase('idle')
        } finally {
            setLoadingSubmit(false)
        }
    }, [posiciones, hornoSeleccionado, tipoCargue, idOperario])

    // ── 7. Cerrar con éxito ───────────────────────────────────────────────────
    const handleConfirmarExito = useCallback(async () => {
        try { await api.post('/buffer/smart/cerrar-cargue', { cargue_unico: cargueUnico }) }
        catch { /* best effort */ }
        onSuccess()
    }, [cargueUnico, onSuccess])

    const handleRestart = useCallback(() => {
        setPhase('select_horno')
        setValPhase('idle')
        setIntentosRestantes(3)
        setCargueUnico(null)
        setValPiezas([])
        setOrdenesEdit({})
        setSugerencias({})
        setSugerenciasAbierto({})
        setSugerenciasCargando({})
        setSubmitError(null)
    }, [])

    // ── 8. Corrección inline ──────────────────────────────────────────────────
    const piezasFallidas = valPiezas.filter(v => v.validador === 0)

    const handleRevalidar = useCallback(async () => {
        setLoadingSubmit(true)
        setSubmitError(null)
        try {
            for (const pf of piezasFallidas) {
                const ordenOriginal = pf.orden
                const posicion = pf.posicion
                const ordenNueva = (ordenesEdit[posicion] ?? ordenOriginal).trim()
                const estadoPosicion = Object.values(posiciones).find(p => p.orden === ordenOriginal)
                const repVal = estadoPosicion?.repeticion
                const repNum = repVal ? parseInt(repVal, 10) : null
                const cambioOrden = ordenNueva && ordenNueva !== ordenOriginal
                const cambioRep = repNum != null && Number.isInteger(repNum)
                if (cambioOrden || cambioRep) {
                    await api.post('/buffer/smart/actualizar-pieza', {
                        cargue_unico: cargueUnico,
                        posicion,
                        orden_original: ordenOriginal,
                        orden_nueva: cambioOrden ? ordenNueva : ordenOriginal,
                        repeticion_nueva: cambioRep ? repNum : null,
                    })
                }
            }
            setValPhase('validating')
            const { data: valData } = await api.post('/buffer/smart/orquestar', { cargue_unico: cargueUnico })
            setValPiezas(valData.piezas ?? [])
            setOrdenesEdit({})
            
            if (valData.rego === 1) {
                setValPhase('ok')
            } else {
                if (intentosRestantes <= 1) {
                    setValPhase('max_intentos')
                    setIntentosRestantes(0)
                } else {
                    setValPhase('error')
                    setIntentosRestantes(prev => prev - 1)
                }
            }
        } catch (err: any) {
            setSubmitError(err?.response?.data?.detail ?? 'Error al re-validar')
            setValPhase('correcting')
        } finally {
            setLoadingSubmit(false)
        }
    }, [piezasFallidas, ordenesEdit, posiciones, cargueUnico, intentosRestantes])

    const fetchSugerencias = async (pf: ValPieza, veh_original?: string, tipo_original?: string) => {
        const p = pf.posicion
        setSugerenciasAbierto(prev => ({ ...prev, [p]: !prev[p] }))
        if (sugerenciasAbierto[p] || sugerencias[p]) return

        setSugerenciasCargando(prev => ({ ...prev, [p]: true }))
        try {
            const zferRef = posiciones[p]?.datos?.zfer || ''
            const res = await api.post('/buffer/smart/sugerir-ordenes', {
                horno: hornoSeleccionado || '',
                vehiculo: veh_original || '',
                tipo_pieza_cod: tipo_original || '',
                zfer_ref: zferRef
            })
            setSugerencias(prev => ({ ...prev, [p]: res.data.sugerencias || [] }))
        } catch (err) {
            console.error('Error sugerencias', err)
        } finally {
            setSugerenciasCargando(prev => ({ ...prev, [p]: false }))
        }
    }

    const aplicarSugerencia = (posicion: string, ordenSug: string) => {
        setOrdenesEdit(prev => ({ ...prev, [posicion]: ordenSug }))
        setSugerenciasAbierto(prev => ({ ...prev, [posicion]: false }))
    }

    // ── Breadcrumb helpers ────────────────────────────────────────────────────
    const STEPS = ['Horno', 'Tipo', 'OPs']
    const stepIndex = phase === 'select_horno' ? 0
        : phase === 'select_tipo' ? 1
            : 2

    // ─────────────────────────────────────────────────────────────────────────
    // RENDER
    // ─────────────────────────────────────────────────────────────────────────
    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-gray-900/60 backdrop-blur-sm">
            <div
                className="bg-white rounded-2xl shadow-xl w-full max-w-5xl flex flex-col overflow-hidden border border-gray-200"
                style={{ maxHeight: '95vh' }}
                onClick={e => e.stopPropagation()}
            >
                {/* ── HEADER ── */}
                <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-gradient-to-r from-slate-700 to-slate-900 flex-shrink-0">
                    <div>
                        <h2 className="text-lg font-bold text-white flex items-center gap-2">
                            <LayoutList className="w-5 h-5 text-indigo-300" />
                            Iniciar Cargue Distinto
                        </h2>
                        <p className="text-xs text-slate-300 mt-0.5">Cargue manual generado por operario</p>
                    </div>

                    {/* Breadcrumb */}
                    <div className="flex items-center gap-1 text-[11px] text-slate-300">
                        {STEPS.map((step, idx) => {
                            const done = idx < stepIndex
                            const active = idx === stepIndex
                            return (
                                <span key={step} className="flex items-center gap-1">
                                    <span className={`px-2 py-0.5 rounded-full font-semibold ${done ? 'bg-green-500 text-white' :
                                        active ? 'bg-indigo-400 text-white' :
                                            'bg-slate-600 text-slate-300'
                                        }`}>{step}</span>
                                    {idx < 2 && <ChevronRight className="w-3 h-3" />}
                                </span>
                            )
                        })}
                    </div>

                    <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-700 transition ml-4">
                        <X className="w-5 h-5 text-slate-300" />
                    </button>
                </div>

                {/* ── BODY ── */}
                <div className="flex-1 overflow-y-auto px-6 py-5 min-h-0">

                    {/* ── PASO 1: SELECCIÓN HORNO ── */}
                    {phase === 'select_horno' && (
                        <div className="space-y-4">
                            <p className="text-sm text-gray-600 font-medium flex items-center gap-2">
                                <Flame className="w-4 h-4 text-orange-500" />
                                Selecciona el horno de destino:
                            </p>
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                {HORNOS.map(h => (
                                    <button
                                        key={h.codigo}
                                        onClick={() => {
                                            setHornoSeleccionado(h.codigo)
                                            cargarTiposCargue(h.codigo)
                                        }}
                                        className="flex items-center gap-3 px-4 py-3 rounded-xl border-2 border-gray-200 hover:border-indigo-400 hover:bg-indigo-50 text-left transition group"
                                    >
                                        <Flame className="w-5 h-5 text-gray-400 group-hover:text-indigo-500" />
                                        <div>
                                            <p className="text-sm font-bold text-gray-700 group-hover:text-indigo-700">{h.codigo}</p>
                                            <p className="text-xs text-gray-400">{h.label.split('—')[1]?.trim()}</p>
                                        </div>
                                    </button>
                                ))}
                            </div>
                            {loadingTipos && (
                                <div className="flex items-center gap-2 text-sm text-gray-500">
                                    <Loader2 className="w-4 h-4 animate-spin" />
                                    Cargando tipos de cargue...
                                </div>
                            )}
                        </div>
                    )}

                    {/* ── PASO 2: GALERÍA VISUAL DE TIPOS DE CARGUE ── */}
                    {phase === 'select_tipo' && (
                        <div className="space-y-4">
                            <div className="flex items-center gap-2">
                                <button
                                    onClick={() => setPhase('select_horno')}
                                    className="text-xs text-indigo-600 hover:underline"
                                >← Cambiar horno</button>
                                <span className="text-xs text-gray-400">|</span>
                                <span className="text-xs font-semibold text-gray-500">Horno: {hornoSeleccionado}</span>
                            </div>

                            <p className="text-sm text-gray-600 font-medium flex items-center gap-2">
                                <LayoutList className="w-4 h-4 text-indigo-500" />
                                Selecciona el tipo de cargue — haz clic en la tarjeta que represente tu configuración:
                            </p>

                            {tiposCargue.length === 0 && (
                                <p className="text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-4 py-3">
                                    No hay tipos de cargue definidos para este horno.
                                </p>
                            )}

                            {/* Galería horizontal con scroll */}
                            <div
                                className="flex gap-4 overflow-x-auto pb-4 pt-1"
                                style={{ scrollbarWidth: 'auto' as const, scrollbarColor: '#6366f1 #e5e7eb' }}
                            >
                                {tiposCargue.map(tc => {
                                    const imgSrc = `/cargues_img/Cargue${tc.id_cargue}_comp.jpg`
                                    return (
                                        <button
                                            key={tc.id_cargue}
                                            onClick={() => seleccionarTipo(tc)}
                                            className="flex-none w-64 flex flex-col items-stretch rounded-2xl border-2 border-gray-200 hover:border-indigo-500 hover:shadow-xl transition-all duration-200 overflow-hidden bg-white group focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-offset-1"
                                        >
                                            {/* Imagen */}
                                            <div className="relative h-56 bg-slate-50 overflow-hidden border-b border-gray-100">
                                                <img
                                                    src={imgSrc}
                                                    alt={tc.nombre}
                                                    className="w-full h-full object-contain transition-transform duration-300 group-hover:scale-105 p-2"
                                                />
                                                <div className="absolute inset-0 bg-indigo-600/0 group-hover:bg-indigo-600/8 transition-colors duration-200 pointer-events-none" />
                                            </div>

                                            {/* Info */}
                                            <div className="px-3 py-2.5 group-hover:bg-indigo-50 transition-colors duration-200">
                                                <p className="text-sm font-bold text-indigo-700 group-hover:text-indigo-900 leading-tight text-left">
                                                    {tc.nombre}
                                                </p>
                                                <p className="text-[10px] text-gray-400 mt-0.5 font-mono leading-snug truncate text-left">
                                                    {tc.posiciones.join(' · ')}
                                                </p>
                                                <div className="mt-2 flex items-center gap-1">
                                                    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded-full bg-indigo-100 text-indigo-700 border border-indigo-200">
                                                        {tc.posiciones.length} pieza{tc.posiciones.length !== 1 ? 's' : ''}
                                                    </span>
                                                </div>
                                            </div>
                                        </button>
                                    )
                                })}
                            </div>

                            {tiposCargue.length > 4 && (
                                <p className="text-[10px] text-gray-400 text-center">
                                    ← Desliza la barra para ver más tipos de cargue →
                                </p>
                            )}
                        </div>
                    )}

                    {/* ── PASO 3: LLENADO DE OPs (layout dos columnas) ── */}
                    {(phase === 'fill_ops' || ['registering', 'validating', 'ok', 'error', 'correcting'].includes(phase)) && tipoCargue && (
                        <div className="flex gap-5" style={{ minHeight: 0 }}>

                            {/* ── Columna Izquierda: imagen fija ── */}
                            <div className="flex-none w-52 flex flex-col gap-3">
                                {/* Imagen */}
                                <div className="rounded-xl overflow-hidden border border-gray-200 shadow-sm bg-slate-50">
                                    <img
                                        src={`/cargues_img/Cargue${tipoCargue.id_cargue}_comp.jpg`}
                                        alt={tipoCargue.nombre}
                                        className="w-full object-contain p-3"
                                        style={{ maxHeight: '200px' }}
                                    />
                                </div>

                                {/* Ficha de info */}
                                <div className="rounded-xl border border-indigo-100 bg-indigo-50 px-4 py-3 space-y-2">
                                    <p className="text-[10px] font-bold text-indigo-800 uppercase tracking-widest">Cargue seleccionado</p>
                                    <p className="text-base font-extrabold text-indigo-700">{tipoCargue.nombre}</p>
                                    <p className="text-[10px] text-indigo-500 font-mono">
                                        {tipoCargue.posiciones.join(' · ')}
                                    </p>
                                    <div className="pt-2 border-t border-indigo-200 space-y-0.5">
                                        <p className="text-[10px] text-gray-500 font-semibold">Horno:</p>
                                        <p className="text-[11px] text-gray-700 font-mono">{hornoSeleccionado}</p>
                                    </div>
                                    {masaTotal !== null && (
                                        <div className="pt-2 border-t border-indigo-200">
                                            <p className="text-[10px] text-gray-500 font-semibold">Masa estimada:</p>
                                            <p className="text-sm font-extrabold text-indigo-700 flex items-center gap-1">
                                                {loadingMasa
                                                    ? <Loader2 className="w-3 h-3 animate-spin" />
                                                    : <>{masaTotal.toFixed(3)} <span className="text-xs font-normal text-indigo-400">kg</span></>
                                                }
                                            </p>
                                        </div>
                                    )}
                                </div>

                                {/* Volver a galería */}
                                {valPhase === 'idle' && (
                                    <button
                                        onClick={() => {
                                            setPhase('select_tipo')
                                            setPosiciones({})
                                        }}
                                        className="text-xs text-indigo-500 hover:text-indigo-700 hover:underline text-left transition"
                                    >
                                        ← Cambiar tipo de cargue
                                    </button>
                                )}
                            </div>

                            {/* ── Columna Derecha: formulario con scroll ── */}
                            <div className="flex-1 flex flex-col gap-4 overflow-y-auto pr-1">

                                {/* ── Bloque Superior: ID Operario ── */}
                                {valPhase === 'idle' && (
                                    <div className="bg-indigo-50/50 border border-indigo-100 rounded-xl p-4 flex flex-col gap-2 relative overflow-hidden">
                                        <div className="absolute top-0 left-0 w-1 h-full bg-indigo-400"></div>
                                        <label className="text-sm font-bold text-indigo-900 flex items-center gap-2">
                                            <User className="w-4 h-4 text-indigo-500" />
                                            ID Operario
                                        </label>
                                        <div className="flex gap-3 items-start">
                                            <div className="flex-1 max-w-[200px]">
                                                <input
                                                    type="text"
                                                    placeholder="Ej: 100723"
                                                    value={idOperario}
                                                    onChange={e => {
                                                        setIdOperario(e.target.value)
                                                        validarOperario(e.target.value)
                                                    }}
                                                    className={`w-full px-3 py-2 text-sm font-semibold text-gray-700 bg-white border rounded-lg shadow-sm focus:outline-none focus:ring-2 transition ${idOperario && !operarioError
                                                        ? 'border-indigo-200 focus:ring-indigo-400'
                                                        : idOperario && operarioError
                                                            ? 'border-red-300 focus:ring-red-400'
                                                            : 'border-gray-200 focus:ring-indigo-300'
                                                        }`}
                                                />
                                                {operarioError && (
                                                    <p className="text-[10px] text-red-600 mt-1 font-semibold">{operarioError}</p>
                                                )}
                                                {idOperario && !operarioError && (
                                                    <p className="text-[10px] text-indigo-700 mt-1 font-bold">
                                                        {operarios.find(o => o.id === idOperario)?.nombre}
                                                    </p>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                )}

                                <div>
                                    <h3 className="text-[11px] font-bold text-gray-400 uppercase tracking-wider mb-2">
                                        Órdenes a procesar e ingreso de repeticiones
                                    </h3>

                                    {/* Tabla de posiciones */}
                                    <div className="overflow-x-auto rounded-xl border border-gray-200 shadow-sm bg-white">
                                        <table className="w-full text-sm">
                                            <thead className="bg-slate-50 border-b border-slate-200">
                                                <tr className="text-[10px] text-gray-500 uppercase font-extrabold tracking-wider">
                                                    <th className="px-3 py-3 text-center w-10">Pos.</th>
                                                    <th className="px-3 py-3 text-left">Orden</th>
                                                    <th className="px-3 py-3 text-center">Cód. Tipo</th>
                                                    <th className="px-3 py-3 text-center">TOC</th>
                                                    <th className="px-3 py-3 text-left">Vehículo</th>
                                                    <th className="px-3 py-3 text-center">Nivel</th>
                                                    <th className="px-3 py-3 text-left min-w-[80px]">
                                                        Molde
                                                        {loadingMolds && <span className="ml-1 text-indigo-400">⟳</span>}
                                                    </th>
                                                    <th className="px-3 py-3 text-center w-24">Repetición</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {tipoCargue.posiciones.map((pos, idx) => {
                                                    const estado = posiciones[pos]
                                                    if (!estado) return null
                                                    const valRow = valPiezas.find(v => v.posicion === pos)
                                                    const tieneFallo = !!valRow && valRow.validador === 0
                                                    const enEdicion = (valPhase === 'error' || valPhase === 'correcting') && tieneFallo

                                                    const moldeNorm = normalizeMoldStr(estado.datos?.molde_curvado)
                                                    const moldeCacheEntry = moldeNorm
                                                        ? moldsCache.find(m => {
                                                            const norm = normalizeMoldStr([m.codHer, m.version, m.pieza].filter(Boolean).join(' '))
                                                            return norm === moldeNorm
                                                        })
                                                        : undefined

                                                    const repFilled = parseInt(estado.repeticion, 10) > 0
                                                    const moldeMatch = repFilled && moldeCacheEntry && moldeCacheEntry.repeticion
                                                        ? parseInt(moldeCacheEntry.repeticion, 10) === parseInt(estado.repeticion, 10)
                                                        : null

                                                    return (
                                                        <tr
                                                            key={pos}
                                                            className={`border-t transition-colors ${tieneFallo ? 'bg-red-50' :
                                                                idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/30'
                                                                }`}
                                                        >
                                                            {/* Posición */}
                                                            <td className="px-3 py-3 font-bold text-indigo-700 text-center">{pos}</td>

                                                            {/* OP input */}
                                                            <td className="px-3 py-3">
                                                                {enEdicion ? (
                                                                    <input
                                                                        type="text"
                                                                        value={ordenesEdit[pos] !== undefined ? ordenesEdit[pos] : estado.orden}
                                                                        onChange={e => setOrdenesEdit(prev => ({ ...prev, [pos]: e.target.value }))}
                                                                        className="w-28 px-2 py-1.5 text-xs font-bold border border-indigo-300 rounded focus:ring-2 focus:ring-indigo-400 focus:outline-none"
                                                                    />
                                                                ) : (
                                                                    <div className="flex flex-col gap-0.5">
                                                                        <input
                                                                            type="text"
                                                                            placeholder="Ej: 123456"
                                                                            value={estado.orden}
                                                                            disabled={valPhase === 'registering' || valPhase === 'validating'}
                                                                            onChange={e => {
                                                                                const val = e.target.value
                                                                                setPosiciones(prev => ({
                                                                                    ...prev,
                                                                                    [pos]: { ...prev[pos], orden: val, datos: null, error: null }
                                                                                }))
                                                                            }}
                                                                            onBlur={e => buscarOrden(pos, e.target.value)}
                                                                            onKeyDown={e => { if (e.key === 'Enter') buscarOrden(pos, estado.orden) }}
                                                                            className={`w-28 px-2 py-1.5 text-xs font-bold rounded-lg border shadow-sm focus:outline-none focus:ring-2 transition ${estado.error
                                                                                ? 'border-red-400 bg-red-50 text-red-900 focus:ring-red-300'
                                                                                : estado.datos?.encontrada
                                                                                    ? 'border-gray-200 bg-white text-gray-800 focus:ring-indigo-300'
                                                                                    : 'border-gray-300 bg-white focus:ring-indigo-300'
                                                                                }`}
                                                                        />
                                                                        {estado.buscando && (
                                                                            <span className="flex items-center gap-1 text-[9px] text-indigo-500">
                                                                                <Loader2 className="w-2.5 h-2.5 animate-spin" /> Buscando...
                                                                            </span>
                                                                        )}
                                                                        {estado.error && (
                                                                            <span className="text-[9px] text-red-600 font-bold">{estado.error}</span>
                                                                        )}
                                                                    </div>
                                                                )}
                                                            </td>

                                                            {/* Tipo pieza */}
                                                            <td className="px-3 py-3 text-center">
                                                                {estado.datos?.encontrada ? (
                                                                    <span className="bg-indigo-50 text-indigo-600 px-2 py-1 rounded-md text-[10px] font-extrabold border border-indigo-100">
                                                                        {estado.datos.tipo_pieza_cod || '—'}
                                                                    </span>
                                                                ) : estado.buscando ? (
                                                                    <span className="text-gray-300 text-xs">...</span>
                                                                ) : <span className="text-gray-300">—</span>}
                                                            </td>

                                                            {/* TOC */}
                                                            <td className="px-3 py-3 text-center">
                                                                {estado.datos?.color_toc ? (
                                                                    <span className={`px-2 py-1 rounded-md text-[10px] font-bold whitespace-nowrap shadow-sm min-w-[50px] inline-block text-center ${getTOCColorClass(estado.datos.color_toc)}`}>
                                                                        {estado.datos.color_toc}
                                                                    </span>
                                                                ) : <span className="text-gray-300">—</span>}
                                                            </td>

                                                            {/* Vehículo */}
                                                            <td className="px-3 py-3 text-[11px] font-medium text-gray-600 uppercase tracking-wide truncate max-w-[120px]" title={estado.datos?.vehiculo}>
                                                                {estado.datos?.vehiculo || <span className="text-gray-300">—</span>}
                                                            </td>

                                                            {/* Nivel */}
                                                            <td className="px-3 py-3 text-center">
                                                                {estado.datos?.nivel != null ? (
                                                                    <span className="bg-gray-200 text-gray-700 px-2 py-1 rounded-md text-[10px] font-bold border border-gray-300 shadow-sm relative overflow-hidden inline-block">
                                                                        <span className="absolute top-0 left-0 w-1 h-full bg-gray-400"></span>
                                                                        <span className="ml-1">Nvl {estado.datos.nivel}</span>
                                                                    </span>
                                                                ) : <span className="text-gray-300">—</span>}
                                                            </td>

                                                            {/* Molde */}
                                                            <td className="px-3 py-3">
                                                                {estado.datos?.molde_curvado ? (
                                                                    <div className="flex flex-col gap-1 items-start">
                                                                        <span className="bg-purple-100 text-purple-800 px-2 py-1 rounded-md text-[10px] font-bold border border-purple-200 shadow-sm">
                                                                            {estado.datos.molde_curvado}
                                                                        </span>
                                                                        {moldeMatch === false && repFilled && (
                                                                            <span className="text-[9px] text-amber-600 font-semibold">
                                                                                Rep. esperada: {moldeCacheEntry?.repeticion}
                                                                            </span>
                                                                        )}
                                                                    </div>
                                                                ) : <span className="text-gray-300">—</span>}
                                                            </td>

                                                            {/* Repetición */}
                                                            <td className="px-3 py-3 text-center">
                                                                <div className="flex flex-col items-center gap-1.5">
                                                                    <input
                                                                        type="number"
                                                                        min={1}
                                                                        placeholder="Nº"
                                                                        value={estado.repeticion}
                                                                        disabled={valPhase === 'validating' || valPhase === 'registering'}
                                                                        onChange={e => setPosiciones(prev => ({
                                                                            ...prev,
                                                                            [pos]: { ...prev[pos], repeticion: e.target.value }
                                                                        }))}
                                                                        className={`w-16 px-2 py-1.5 text-xs font-bold text-center rounded-lg border shadow-sm focus:outline-none focus:ring-2 transition ${estado.repeticion && parseInt(estado.repeticion, 10) > 0
                                                                            ? 'border-gray-200 bg-white text-gray-800 focus:ring-indigo-300'
                                                                            : 'border-gray-300 bg-white focus:ring-indigo-300'
                                                                            }`}
                                                                    />
                                                                    
                                                                    {/* Estado del molde si coincide la repetición */}
                                                                    {valPhase === 'idle' && moldeCacheEntry && moldeMatch && (
                                                                        <div className="mt-1">
                                                                            <span className={`text-[9px] font-bold px-2 py-0.5 rounded border leading-tight flex items-center justify-center text-center ${
                                                                                moldeCacheEntry.estadoContador === 'Alerta'
                                                                                    ? 'bg-red-100 text-red-800 border-red-300 shadow-sm'
                                                                                    : moldeCacheEntry.estadoContador === 'Precaución'
                                                                                        ? 'bg-amber-100 text-amber-800 border-amber-300 shadow-sm'
                                                                                        : 'bg-green-50 text-green-700 border-green-200'
                                                                            }`}>
                                                                                {moldeCacheEntry.estadoContador}: {moldeCacheEntry.cantidadUsos}/{moldeCacheEntry.limiteUsos}
                                                                            </span>
                                                                        </div>
                                                                    )}
                                                                </div>
                                                            </td>
                                                        </tr>
                                                    )
                                                })}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>

                                {/* Paneles de estado */}
                                {(valPhase === 'registering' || valPhase === 'validating') && (
                                    <div className="flex items-center gap-3 bg-indigo-50 border border-indigo-200 rounded-xl p-4">
                                        <Loader2 className="w-5 h-5 text-indigo-600 animate-spin flex-shrink-0" />
                                        <p className="text-sm font-semibold text-indigo-800">
                                            {valPhase === 'registering'
                                                ? 'Registrando cargue en la base de datos...'
                                                : 'Validando reglas de negocio...'}
                                        </p>
                                    </div>
                                )}

                                {valPhase === 'ok' && (
                                    <div className="flex items-center gap-3 bg-green-50 border border-green-300 rounded-xl p-4">
                                        <ShieldCheck className="w-5 h-5 text-green-600 flex-shrink-0" />
                                        <div>
                                            <p className="font-bold text-green-800 text-sm">Validación exitosa</p>
                                            <p className="text-xs text-green-700 mt-0.5">
                                                Todas las piezas cumplen las reglas. Presiona "Confirmar" para finalizar.
                                            </p>
                                        </div>
                                    </div>
                                )}

                                {(valPhase === 'error' || valPhase === 'correcting') && piezasFallidas.length > 0 && (
                                    <div className="bg-red-50 border border-red-200 rounded-xl p-4 space-y-3">
                                        <p className="font-bold text-red-800 flex items-center gap-2 text-sm">
                                            <AlertTriangle className="w-4 h-4" />
                                            {piezasFallidas.length} pieza(s) con restricción — edita la OP o la repetición en la tabla
                                        </p>
                                        {piezasFallidas.map(pf => (
                                            <div key={pf.posicion} className="bg-white border border-red-200 rounded-lg p-3 text-xs space-y-2">
                                                <div className="flex items-center justify-between">
                                                    <div className="flex-1">
                                                        <span className="font-bold text-red-700">Pos. {pf.posicion} (OP {pf.orden}):</span>
                                                        <span className="ml-2 text-red-600 font-mono">{pf.razon_ajuste || 'Sin detalle'}</span>
                                                    </div>
                                                    {valPhase === 'correcting' && (
                                                        <button
                                                            onClick={() => fetchSugerencias(pf, posiciones[pf.posicion]?.datos?.vehiculo, posiciones[pf.posicion]?.datos?.tipo_pieza_cod)}
                                                            disabled={sugerenciasCargando[pf.posicion]}
                                                            className="ml-3 flex items-center gap-1.5 px-3 py-1.5 bg-yellow-50 text-yellow-700 hover:bg-yellow-100 border border-yellow-200 rounded-lg font-semibold transition disabled:opacity-50"
                                                        >
                                                            {sugerenciasCargando[pf.posicion] ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Lightbulb className="w-3.5 h-3.5" />}
                                                            Sugerir
                                                        </button>
                                                    )}
                                                </div>
                                                {valPhase === 'correcting' && sugerenciasAbierto[pf.posicion] && (
                                                    <div className="mt-2 pt-2 border-t border-red-100">
                                                        <p className="font-semibold text-gray-700 mb-2">Órdenes Sugeridas (Score / Vehículo / Molde):</p>
                                                        {sugerencias[pf.posicion]?.length > 0 ? (
                                                            <div className="flex flex-col gap-1.5 max-h-[150px] overflow-y-auto pr-1 custom-scrollbar">
                                                                {sugerencias[pf.posicion].map((s: any) => (
                                                                    <div key={s.orden} onClick={() => aplicarSugerencia(pf.posicion, s.orden)} className="flex items-center justify-between p-2 hover:bg-indigo-50 border border-gray-100 hover:border-indigo-200 rounded-md cursor-pointer transition">
                                                                        <div className="flex flex-col gap-0.5">
                                                                            <span className="font-bold text-gray-800">OP: {s.orden}</span>
                                                                            <span className="text-[10px] text-gray-500">{s.vehiculo} | {s.tipo_pieza_cod} | Molde: {s.molde_curvado || 'N/A'}</span>
                                                                        </div>
                                                                        <div className="flex items-center gap-2">
                                                                            <span className={`px-1.5 py-0.5 rounded font-bold text-[9px] ${s.color_toc === 'Rojo' || s.color_toc === 'Negro' ? 'bg-red-100 text-red-700' : 'bg-gray-100 text-gray-600'}`}>{s.color_toc || 'S/C'}</span>
                                                                            <span className="px-2 py-1 bg-indigo-100 text-indigo-700 rounded-md font-bold text-[10px]">Score {s.prioridad}</span>
                                                                        </div>
                                                                    </div>
                                                                ))}
                                                            </div>
                                                        ) : (
                                                            <p className="text-gray-500 italic">No hay sugerencias con Molde sano para esta combinación.</p>
                                                        )}
                                                    </div>
                                                )}
                                            </div>
                                        ))}
                                    </div>
                                )}

                                {submitError && valPhase !== 'max_intentos' && (
                                    <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800">
                                        <AlertTriangle className="w-5 h-5 flex-shrink-0 text-red-600" />
                                        <span className="font-semibold">{submitError}</span>
                                    </div>
                                )}

                                {valPhase === 'max_intentos' && (
                                    <div className="bg-orange-50 border border-orange-300 rounded-xl p-5 text-center space-y-2 shadow-sm mt-4">
                                        <AlertTriangle className="w-8 h-8 text-orange-500 mx-auto" />
                                        <h3 className="text-orange-800 font-bold text-lg">Límite de Intentos Alcanzado</h3>
                                        <p className="text-orange-700 text-sm">
                                            Has excedido la cantidad máxima de intentos para este cargue manual. Debes iniciar un cargue distinto.
                                        </p>
                                    </div>
                                )}
                            </div>
                        </div>
                    )}
                </div>

                {/* ── FOOTER ── */}
                <div className="px-6 py-4 bg-gray-50 border-t border-gray-200 flex items-center justify-between gap-3 flex-shrink-0">
                    <button
                        onClick={onClose}
                        className="px-4 py-2 text-sm font-semibold text-gray-600 bg-white border border-gray-300 rounded-xl hover:bg-gray-50 transition"
                    >
                        Cancelar
                    </button>

                    <div className="flex items-center gap-2">
                        {/* Errores / Max Intentos */}
                        {(valPhase === 'error' || valPhase === 'max_intentos') && (
                            <>
                                {valPhase === 'max_intentos' ? (
                                    <button
                                        onClick={handleRestart}
                                        className="px-5 py-2.5 text-sm font-bold text-white bg-orange-600 border border-orange-700 rounded-xl hover:bg-orange-700 shadow-sm transition"
                                    >
                                        Forzar Nuevo Cargue
                                    </button>
                                ) : (
                                    <button
                                        onClick={handleRestart}
                                        className="px-4 py-2.5 text-sm font-semibold text-gray-700 bg-white border border-gray-300 rounded-xl hover:bg-gray-50 flex items-center gap-2 transition"
                                    >
                                        <XCircle className="w-4 h-4" /> Descartar y empezar de nuevo
                                    </button>
                                )}

                                {valPhase === 'error' && (
                                    <button
                                        onClick={() => setValPhase('correcting')}
                                        className="px-6 py-2.5 text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-sm transition flex items-center gap-2"
                                    >
                                        <RefreshCw className="w-4 h-4" /> Corregir Piezas ({intentosRestantes} restantes)
                                    </button>
                                )}
                            </>
                        )}

                        {valPhase === 'correcting' && (
                            <button
                                onClick={handleRevalidar}
                                disabled={loadingSubmit}
                                className="flex items-center gap-2 px-4 py-2 text-sm font-bold text-amber-800 bg-amber-50 border border-amber-300 rounded-xl hover:bg-amber-100 transition disabled:opacity-50"
                            >
                                {loadingSubmit ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                                Re-Validar
                            </button>
                        )}

                        {valPhase === 'ok' && (
                            <button
                                onClick={handleConfirmarExito}
                                className="flex items-center gap-2 px-5 py-2 text-sm font-bold text-white bg-green-600 hover:bg-green-700 rounded-xl shadow-sm transition"
                            >
                                <CheckCircle className="w-4 h-4" />
                                Confirmar e Ingresar
                            </button>
                        )}

                        {valPhase === 'idle' && phase === 'fill_ops' && (
                            <button
                                onClick={handleRegistrar}
                                disabled={!puedeRegistrar || loadingSubmit}
                                className="flex items-center gap-2 px-5 py-2 text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-sm transition disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {loadingSubmit ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                                Registrar y Validar
                            </button>
                        )}
                    </div>
                </div>
            </div>
        </div>
    )
}
