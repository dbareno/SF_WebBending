import { useState, useEffect, useCallback, useMemo } from 'react'
import { Send, User, AlertTriangle, CheckCircle, Loader2, X, RefreshCw, Scale, ShieldCheck, XCircle, Lightbulb } from 'lucide-react'
import api from '../lib/api'

// ─── Types ────────────────────────────────────────────────────────────────────

interface Operario {
    id: string
    nombre: string
}

interface SmartPosicion {
    orden: string
    tipo: string
    tipo_pieza_cod: string
    nivel: number
    set_area: number
    color_toc?: string
    vehiculo: string
    molde_curvado?: string
    composicion?: string
    posicion?: string
    es_compleja?: boolean
    cargue_tipo_compleja?: string
    molde_disponible?: number
    espesores_concat?: string
    tipos_concat?: string
    posiciones_concat?: string
    zfer?: string
    cliente?: string
}

interface SmartCargue {
    carro_id: number
    id_cargue: number
    horno: string
    estado: string
    nombre: string
    posiciones: Record<string, SmartPosicion | null>
    num_piezas: number
    total_set_area: number
    composicion?: string | null
}

interface InventarioMolde {
    total: number
    disponible: number
}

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

interface RegistroCargueModalProps {
    cargue: SmartCargue | null
    inventarioMoldes: Record<string, InventarioMolde> | undefined
    operarios: Operario[]
    onClose: () => void
    onSuccess: (carroId: number) => void
}

interface PiezaFormState {
    repeticion: string
}

// ─── Tipos de Validación Interactiva ──────────────────────────────────────────
type ValPhase = 'idle' | 'registering' | 'validating' | 'ok' | 'error' | 'correcting' | 'max_intentos'
interface ValPieza {
    orden: string
    posicion: string
    validador: number
    razon_ajuste: string
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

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
}function normalizeMoldStr(base?: string, version?: string, pieza?: string): string {
    const full = [base, version, pieza].filter(Boolean).join(' ')
    const match = full.match(/\d+/g)
    if (!match) return ''
    return match.map(n => parseInt(n, 10).toString()).join('-')
}


// ─── Componente Principal ──────────────────────────────────────────────────────

export function RegistroCargueModal({
    cargue,
    inventarioMoldes: _inventarioMoldes,
    operarios,
    onClose,
    onSuccess,
}: RegistroCargueModalProps) {
    if (!cargue) return null

    const piezasList = useMemo(() => {
        return Object.values(cargue.posiciones)
            .filter((p): p is SmartPosicion => p !== null)
            .map(p => ({
                ...p,
                posicion: p.posicion ?? p.orden
            }))
    }, [cargue])

    const [idOperario, setIdOperario] = useState('')
    const [nombreOperario, setNombreOperario] = useState<string | null>(null)
    const [operarioError, setOperarioError] = useState(false)

    const [piezasForm, setPiezasForm] = useState<Record<string, PiezaFormState>>(() =>
        Object.fromEntries(piezasList.map(p => [p.orden, { repeticion: '' }]))
    )

    const [loadingMasa, setLoadingMasa] = useState(true)
    const [masaTotal, setMasaTotal] = useState<number | null>(null)
    const [moldsCache, setMoldsCache] = useState<MoldCacheData[]>([])
    const [loadingCache, setLoadingCache] = useState(true)
    
    const [loadingSubmit, setLoadingSubmit] = useState(false)
    const [submitError, setSubmitError] = useState<string | null>(null)

    // ── Estado de Validación Interactiva ────────────────────────────────────────
    const [valPhase, setValPhase] = useState<ValPhase>('idle')
    const [intentosRestantes, setIntentosRestantes] = useState(3)
    const [sugerencias, setSugerencias] = useState<Record<string, any[]>>({})
    const [sugerenciasCargando, setSugerenciasCargando] = useState<Record<string, boolean>>({})
    const [sugerenciasAbierto, setSugerenciasAbierto] = useState<Record<string, boolean>>({})

    const [cargueUnicoActivo, setCargueUnicoActivo] = useState<string | null>(null)
    const [valPiezas, setValPiezas] = useState<ValPieza[]>([])
    const [ordenesEdit, setOrdenesEdit] = useState<Record<string, string>>({}) // posicion → nueva orden

    // ── Obtener Masa y Caché de Moldes (fetches independientes al montar) ─────────
    useEffect(() => {
        const zfers = Array.from(new Set(piezasList.map(p => p.zfer).filter(Boolean) as string[]))

        // Masa: actualiza la UI en cuanto responde, independiente de moldes
        setLoadingMasa(true)
        const fetchMasa = async () => {
            try {
                const res = zfers.length > 0
                    ? await api.post('/buffer/smart/calcular-masa', { zfers })
                    : { data: { masa_total: 0 } }
                setMasaTotal(res.data.masa_total_estimada ?? res.data.masa_total ?? 0)
            } catch (err: any) {
                console.error('Error al calcular masa', err)
                setMasaTotal(0)
            } finally {
                setLoadingMasa(false)
            }
        }

        // Moldes: actualiza la UI en cuanto responde, independiente de masa
        setLoadingCache(true)
        const fetchMolds = async () => {
            try {
                const res = await api.get('/buffer/smart/molds-cache')
                setMoldsCache(res.data)
            } catch (err: any) {
                console.error('Error al cargar molds cache', err)
            } finally {
                setLoadingCache(false)
            }
        }

        // Se lanzan en paralelo; cada uno actualiza su slice de estado al terminar
        fetchMasa()
        fetchMolds()
    }, [piezasList])

    // ── Validación del Operario ──────────────────────────────────────────────
    const validarOperario = useCallback((inputVal: string) => {
        const id = inputVal.trim()
        const op = operarios.find(o => o.id === id)
        if (op) {
            setNombreOperario(op.nombre)
            setOperarioError(false)
        } else {
            setNombreOperario(null)
            setOperarioError(id.length > 0)
        }
    }, [operarios])

    useEffect(() => {
        validarOperario(idOperario)
    }, [idOperario, validarOperario])

    // ── Validaciones de Formulario ───────────────────────────────────────────
    const repeticionValida = (_pieza: SmartPosicion, repVal: string): boolean => {
        const repNum = parseInt(repVal, 10)
        if (!Number.isInteger(repNum) || repNum < 1) return false
        return true
    }

    const operarioValido = nombreOperario !== null
    const todasRepeticionesValidas = piezasList.every(p => repeticionValida(p, piezasForm[p.orden]?.repeticion ?? ''))
    const puedeEnviar = operarioValido && todasRepeticionesValidas && !loadingSubmit && !loadingMasa && valPhase === 'idle'

    // ── Helpers de Validación ───────────────────────────────────────────────────
    const piezasFallidas = valPiezas.filter(p => p.validador === 0)

    // ── Flujo Principal: Validar y Registrar ─────────────────────────────────────
    const handleValidar = async () => {
        if (!puedeEnviar) return
        setLoadingSubmit(true)
        setSubmitError(null)
        setValPhase('registering')

        try {
            // PASO 1: Insertar cargue en BD
            const payload = {
                carro_id:    cargue.carro_id,
                id_cargue:   cargue.id_cargue,
                horno:       cargue.horno,
                id_operario: idOperario.trim(),
                piezas: piezasList.map(p => ({
                    ...p,
                    posicion:      p.posicion ?? '',
                    zfer:          p.zfer ?? '',
                    molde_curvado: p.molde_curvado ?? '',
                    repeticion:    parseInt(piezasForm[p.orden].repeticion, 10),
                })),
            }
            const { data: regData } = await api.post('/buffer/smart/registrar', payload)
            const cUnico = regData.cargue_unico
            setCargueUnicoActivo(cUnico)

            // PASO 2: Orquestar validación on-demand
            setValPhase('validating')
            const { data: valData } = await api.post('/buffer/smart/orquestar', { cargue_unico: cUnico })
            setValPiezas(valData.piezas ?? [])
            setValPhase(valData.rego === 1 ? 'ok' : 'error')
        } catch (err: any) {
            setSubmitError(err?.response?.data?.detail ?? 'Error al validar el cargue')
            setValPhase('idle')
        } finally {
            setLoadingSubmit(false)
        }
    }

    const fetchSugerencias = async (pf: ValPieza, veh_original?: string, tipo_original?: string) => {
        const p = pf.posicion
        setSugerenciasAbierto(prev => ({ ...prev, [p]: !prev[p] }))
        if (sugerenciasAbierto[p] || sugerencias[p]) return

        setSugerenciasCargando(prev => ({ ...prev, [p]: true }))
        try {
            const zferRef = piezasList.find(px => String(px.posicion) === String(p))?.zfer || ''
            const res = await api.post('/buffer/smart/sugerir-ordenes', {
                horno: cargue?.horno || '',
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

    const handleConfirmar = async () => {
        if (cargueUnicoActivo && cargue.horno === '01-HCV002') {
            try { await api.post('/buffer/smart/cerrar-cargue', { cargue_unico: cargueUnicoActivo }) }
            catch (e) { console.warn('No se pudo cerrar cargue h2:', e) }
        }
        onSuccess(cargue.carro_id)
    }

    // ── Cancelar: marcar Estado_final=1 y re-armar buffer ────────────────────────
    const handleNuevoCargue = async () => {
        if (!cargueUnicoActivo) { onSuccess(cargue.carro_id); return }
        setLoadingSubmit(true)
        try {
            await api.post('/buffer/smart/cancelar-cargue', {
                carro_id:     cargue.carro_id,
                id_cargue:    cargue.id_cargue,
                horno:        cargue.horno,
                cargue_unico: cargueUnicoActivo,
                piezas_cargue: piezasList,
            })
            onSuccess(cargue.carro_id)
        } catch (err: any) {
            setSubmitError(err?.response?.data?.detail ?? 'Error al cancelar el cargue')
        } finally {
            setLoadingSubmit(false)
        }
    }

    // ── Re-validar tras correcciones ──────────────────────────────────────────────
    const handleRevalidar = async () => {
        if (!cargueUnicoActivo) return
        setLoadingSubmit(true)
        setSubmitError(null)
        try {
            for (const pf of piezasFallidas) {
                const ordenOriginal = pf.orden
                const posicion = pf.posicion
                const ordenNueva = (ordenesEdit[posicion] ?? ordenOriginal).trim()
                
                const repVal = piezasForm[ordenOriginal]?.repeticion
                const repNum = parseInt(repVal, 10)
                const repeticionNueva = (Number.isInteger(repNum) && repNum > 0) ? repNum : null
                
                const piezaListOriginal = piezasList.find(p => p.orden === ordenOriginal && p.posicion === posicion)
                const repeticionOriginal = piezaListOriginal ? parseInt((piezaListOriginal as any).repeticion, 10) : null
                
                const cambioOrden = ordenNueva && ordenNueva !== ordenOriginal
                const cambioRepeticion = repeticionNueva != null && repeticionOriginal != null && repeticionNueva !== repeticionOriginal

                if (cambioOrden || cambioRepeticion) {
                    await api.post('/buffer/smart/actualizar-pieza', {
                        cargue_unico:   cargueUnicoActivo,
                        posicion,
                        orden_original: ordenOriginal,
                        orden_nueva:    ordenNueva || ordenOriginal,
                        repeticion_nueva: repeticionNueva
                    })
                }
            }
            setValPhase('validating')
            const { data: valData } = await api.post('/buffer/smart/orquestar', { cargue_unico: cargueUnicoActivo })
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
    }

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-gray-900/60 backdrop-blur-sm shadow-2xl">
            <div 
                className="bg-white rounded-2xl shadow-xl w-full max-w-5xl flex flex-col overflow-hidden max-h-[95vh] border border-gray-200"
                onClick={e => e.stopPropagation()}
            >
                {/* ── HEADER ── */}
                <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-gray-50/50">
                    <div>
                        <h2 className="text-xl font-bold text-gray-800 flex items-center gap-2">
                            <Send className="w-5 h-5 text-indigo-600" />
                            Registrar Cargue
                        </h2>
                        <p className="text-sm text-gray-500 mt-1">Carro ID: {cargue.carro_id} • Cargue Tipo: {cargue.id_cargue}</p>
                    </div>
                    <button
                        onClick={onClose}
                        className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-full transition"
                        disabled={loadingSubmit}
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* ── BODY ── */}
                <div className="flex-1 overflow-y-auto p-6 space-y-6">
                    
                    {/* INFO Y ESQUEMA */}
                    <div className="flex flex-col md:flex-row gap-6">
                        <div className="flex-shrink-0 bg-slate-50 p-4 rounded-xl border border-slate-100 self-start w-full md:w-auto">
                            <p className="text-xs font-semibold text-gray-500 uppercase mb-3">Esquema – Cargue {cargue.id_cargue}</p>
                            <img
                                src={`/cargues_img/Cargue${cargue.id_cargue}_comp.jpg`}
                                alt={`Esquema Cargue ${cargue.id_cargue}`}
                                className="max-h-56 max-w-xs rounded-lg border border-blue-200 shadow-sm object-contain bg-white mx-auto"
                                onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }}
                            />
                            
                            <div className="mt-4 flex items-center gap-3 bg-white border border-indigo-100 rounded-lg px-3 py-2.5 shadow-sm justify-center">
                                <Scale className="w-4 h-4 text-indigo-400 flex-shrink-0" />
                                <div className="flex flex-col">
                                    <span className="text-[10px] font-semibold text-gray-500 uppercase tracking-wide">Masa Total</span>
                                    {loadingMasa ? (
                                        <span className="text-sm font-bold text-gray-400 flex items-center gap-1">
                                            <Loader2 className="w-3.5 h-3.5 animate-spin" /> Calculando...
                                        </span>
                                    ) : (
                                        <span className="text-base font-black text-indigo-700">
                                            {masaTotal !== null ? `${masaTotal.toFixed(2)} kg` : 'Error'}
                                        </span>
                                    )}
                                </div>
                            </div>
                        </div>

                        <div className="flex-1 min-w-0 flex flex-col space-y-5">
                            {/* CAMPO OPERARIO */}
                            <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100">
                                <label className="block text-sm font-bold text-indigo-900 mb-2 flex items-center gap-1.5">
                                    <User className="w-4 h-4 text-indigo-600" /> ID Operario
                                </label>
                                <div className="flex items-center gap-4">
                                    <input
                                        type="text"
                                        placeholder="Ej: 100723"
                                        value={idOperario}
                                        onChange={e => setIdOperario(e.target.value)}
                                        disabled={valPhase !== 'idle'}
                                        className={`w-48 px-3.5 py-2 text-sm font-semibold rounded-lg border shadow-sm focus:outline-none focus:ring-2 transition
                                            ${operarioError
                                                ? 'border-red-400 focus:ring-red-300 bg-red-50 text-red-900'
                                                : operarioValido
                                                    ? 'border-green-400 focus:ring-green-300 bg-green-50 text-green-900'
                                                    : 'border-gray-300 focus:ring-indigo-300 bg-white'
                                            }`}
                                    />
                                    {operarioValido && (
                                        <span className="text-sm font-bold text-green-700 flex items-center gap-1.5 bg-green-100/50 px-3 py-1.5 rounded-lg border border-green-200">
                                            <CheckCircle className="w-4 h-4" />
                                            {nombreOperario}
                                        </span>
                                    )}
                                    {operarioError && (
                                        <span className="text-sm font-bold text-red-600 flex items-center gap-1.5 bg-red-100/50 px-3 py-1.5 rounded-lg border border-red-200">
                                            <AlertTriangle className="w-4 h-4" />
                                            ID no autorizado
                                        </span>
                                    )}
                                </div>
                            </div>

                            {/* TABLA PIEZAS */}
                            <div className="flex flex-col">
                                <div className="flex items-center justify-between mb-2">
                                    <p className="text-xs font-bold text-gray-500 uppercase">Órdenes a procesar e ingreso de repeticiones</p>
                                    {loadingCache && (
                                        <span className="flex items-center gap-1 text-[10px] text-indigo-400 font-medium animate-pulse">
                                            <Loader2 className="w-3 h-3 animate-spin" /> Cargando datos de herramientas...
                                        </span>
                                    )}
                                </div>
                                <div className="border border-gray-200 rounded-xl overflow-hidden shadow-sm">
                                    <table className="w-full text-xs text-left">
                                        <thead className="bg-gray-100 border-b border-gray-200">
                                            <tr className="text-gray-700 font-bold uppercase text-[10px] tracking-wider">
                                                <th className="px-3 py-2.5">Pos.</th>
                                                <th className="px-3 py-2.5">Orden</th>
                                                <th className="px-3 py-2.5">Cód. Tipo</th>
                                                <th className="px-3 py-2.5">TOC</th>
                                                <th className="px-3 py-2.5">Vehículo</th>
                                                <th className="px-3 py-2.5">Nivel</th>
                                                <th className="px-3 py-2.5">Molde</th>
                                                <th className="px-3 py-2.5 w-32">Repetición</th>
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-gray-100">
                                            {piezasList.map((pieza, idx) => {
                                                const repVal = piezasForm[pieza.orden]?.repeticion ?? ''
                                                const isValida = repeticionValida(pieza, repVal)
                                                const hasInput = repVal.length > 0

                                                const posicion = pieza.posicion ?? pieza.orden
                                                const valRow = valPiezas.find(v => v.posicion === posicion)
                                                const tieneFallo = !!valRow && valRow.validador === 0

                                                return (
                                                    <tr key={pieza.orden} className={`transition-colors ${tieneFallo ? 'bg-red-50' : idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/50'}`}>
                                                        <td className="px-3 py-2.5 font-bold text-indigo-700 text-center">{pieza.posicion}</td>
                                                        <td className="px-3 py-2.5 font-mono font-bold text-gray-800">
                                                            {(valPhase === 'correcting' || valPhase === 'error') && tieneFallo ? (
                                                                <input
                                                                    type="text"
                                                                    value={ordenesEdit[posicion] !== undefined ? ordenesEdit[posicion] : pieza.orden}
                                                                    onChange={e => setOrdenesEdit(prev => ({ ...prev, [posicion]: e.target.value }))}
                                                                    className="w-24 px-2 py-1 text-xs border border-indigo-300 rounded focus:ring-2 focus:ring-indigo-400 focus:outline-none"
                                                                />
                                                            ) : (
                                                                pieza.orden
                                                            )}
                                                        </td>
                                                        <td className="px-3 py-2.5">
                                                            <span className="bg-indigo-100 text-indigo-800 px-1.5 py-0.5 rounded text-[10px] font-bold border border-indigo-200">{pieza.tipo_pieza_cod}</span>
                                                        </td>
                                                        <td className="px-3 py-2.5">
                                                            <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold whitespace-nowrap shadow-sm min-w-[50px] inline-block text-center ${getTOCColorClass(pieza.color_toc)}`}>{pieza.color_toc}</span>
                                                        </td>
                                                        <td className="px-3 py-2.5 font-medium text-gray-700 truncate max-w-[120px]" title={pieza.vehiculo}>{pieza.vehiculo}</td>
                                                        <td className="px-3 py-2.5">
                                                            <span className="bg-gray-200 text-gray-700 px-1.5 py-0.5 rounded text-[10px] font-bold border border-gray-300">Nvl {pieza.nivel}</span>
                                                        </td>
                                                        <td className="px-3 py-2.5">
                                                            <div className="flex flex-col gap-1 items-start">
                                                                {pieza.molde_curvado && pieza.molde_curvado !== 'N/A' ? (
                                                                    <span className="bg-purple-100 text-purple-800 px-1.5 py-0.5 rounded text-[10px] font-bold border border-purple-200">
                                                                        {pieza.molde_curvado}
                                                                    </span>
                                                                ) : <span className="text-gray-300">—</span>}
                                                            </div>
                                                        </td>
                                                        <td className="px-3 py-2.5 align-top">
                                                            <div className="flex flex-col">
                                                                <input
                                                                    type="number"
                                                                    min={1}
                                                                    placeholder="Nº"
                                                                    value={repVal}
                                                                    disabled={valPhase === 'validating' || valPhase === 'registering'}
                                                                    onChange={e =>
                                                                        setPiezasForm(prev => ({
                                                                            ...prev,
                                                                            [pieza.orden]: { repeticion: e.target.value },
                                                                        }))
                                                                    }
                                                                    className={`w-full px-2 py-1.5 text-sm font-bold rounded-lg border shadow-sm focus:outline-none focus:ring-2 transition
                                                                        ${isValida && hasInput
                                                                            ? 'border-green-400 bg-green-50 text-green-900 focus:ring-green-300'
                                                                            : !isValida && hasInput
                                                                                ? 'border-red-400 bg-red-50 text-red-900 focus:ring-red-300'
                                                                                : 'border-gray-300 bg-white focus:ring-indigo-300'
                                                                        }`}
                                                                />
                                                                {/* BADGE DE MANTENIMIENTO MOLDES - solo en estado idle */}
                                                                {valPhase === 'idle' && isValida && hasInput && !loadingCache && (() => {
                                                                    const molde = pieza.molde_curvado
                                                                    if (!molde || molde === 'N/A' || molde.startsWith('R')) return null
                                                                    const repNum = parseInt(repVal, 10)
                                                                    const moldeNorm = normalizeMoldStr(molde)
                                                                    
                                                                    // Extraemos la secuencia de números tanto del stringsucio del cargue como 
                                                                    // de las columnas base+version+pieza del inventario
                                                                    const mdata = moldsCache.find(m => {
                                                                        const invStr1 = normalizeMoldStr(m.codHerNorm, m.version, m.pieza)
                                                                        const invStr2 = normalizeMoldStr(m.codHer, m.version, m.pieza)
                                                                        
                                                                        return (invStr1 === moldeNorm || invStr2 === moldeNorm) && parseInt(m.repeticion, 10) === repNum
                                                                    })
                                                                    if (!mdata) return null
                                                                    
                                                                    let badgeClass = 'bg-gray-100 text-gray-700 border-gray-200'
                                                                    let badgeText = ''
                                                                    let Icon = CheckCircle

                                                                    if (mdata.alertaNivelAlto) {
                                                                        badgeClass = 'bg-red-50 text-red-700 border-red-200'
                                                                        badgeText = `Requiere revisión (Nivel Alto)`
                                                                        Icon = AlertTriangle
                                                                    } else if (mdata.estadoContador.toUpperCase() === 'ALERTA') {
                                                                        badgeClass = 'bg-red-50 text-red-700 border-red-200'
                                                                        badgeText = `Requiere revisión (${mdata.cantidadUsos}/${mdata.limiteUsos})`
                                                                        Icon = AlertTriangle
                                                                    } else if (mdata.estadoContador.toUpperCase() === 'PRECAUCION' || mdata.estadoContador.toUpperCase() === 'PRECAUCIÓN') {
                                                                        badgeClass = 'bg-yellow-50 text-yellow-700 border-yellow-200'
                                                                        badgeText = `Próximo a revisión (${mdata.cantidadUsos}/${mdata.limiteUsos})`
                                                                        Icon = AlertTriangle
                                                                    } else {
                                                                        badgeClass = 'bg-green-50 text-green-700 border-green-200'
                                                                        badgeText = `OK (${mdata.cantidadUsos}/${mdata.limiteUsos})`
                                                                    }
                                                                        
                                                                    return (
                                                                        <span className={`mt-1.5 px-1.5 py-0.5 border rounded flex items-center gap-1 w-fit text-[9px] font-bold shadow-sm ${badgeClass}`}>
                                                                            <Icon className="w-2.5 h-2.5 flex-shrink-0" />
                                                                            <span className="truncate">{badgeText}</span>
                                                                        </span>
                                                                    )
                                                                })()}
                                                            </div>
                                                        </td>
                                                    </tr>
                                                )
                                            })}
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    {/* BANNERS DE ESTADO DE VALIDACIÓN */}
                    {(valPhase === 'registering' || valPhase === 'validating') && (
                        <div className="flex items-center gap-3 bg-indigo-50 border border-indigo-200 rounded-xl p-4 text-sm text-indigo-800">
                            <Loader2 className="w-5 h-5 animate-spin text-indigo-500 flex-shrink-0" />
                            <span className="font-semibold">
                                {valPhase === 'registering' ? 'Guardando cargue en base de datos...' : 'Ejecutando validación de reglas...'}
                            </span>
                        </div>
                    )}

                    {valPhase === 'ok' && (
                        <div className="flex items-center gap-3 bg-green-50 border border-green-300 rounded-xl p-4 text-sm text-green-800">
                            <ShieldCheck className="w-5 h-5 text-green-600 flex-shrink-0" />
                            <div>
                                <p className="font-bold">Validación exitosa — todas las piezas cumplen las reglas</p>
                                <p className="text-xs mt-0.5 text-green-700">Presione “Confirmar e Ingresar” para finalizar el registro.</p>
                            </div>
                        </div>
                    )}

                    {(valPhase === 'error' || valPhase === 'correcting') && piezasFallidas.length > 0 && (
                        <div className="bg-red-50 border border-red-200 rounded-xl p-4 space-y-3">
                            <p className="font-bold text-red-800 flex items-center gap-2 text-sm">
                                <AlertTriangle className="w-4 h-4" />
                                {piezasFallidas.length} pieza(s) con restricción detectada
                                {valPhase === 'correcting' && ' — ingrese la nueva OP para corregir'}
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
                                                onClick={() => fetchSugerencias(pf, piezasList.find(px=>px.posicion===pf.posicion)?.vehiculo, piezasList.find(px=>px.posicion===pf.posicion)?.tipo_pieza_cod)}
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

                    {/* MENSAJE ERROR SISTEMA */}
                    {submitError && valPhase !== 'max_intentos' && (
                        <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800 shadow-sm">
                            <AlertTriangle className="w-5 h-5 flex-shrink-0 text-red-600" />
                            <div className="font-semibold">{submitError}</div>
                        </div>
                    )}

                    {valPhase === 'max_intentos' && (
                        <div className="bg-orange-50 border border-orange-300 rounded-xl p-5 text-center space-y-2 shadow-sm">
                            <AlertTriangle className="w-8 h-8 text-orange-500 mx-auto" />
                            <h3 className="text-orange-800 font-bold text-lg">Límite de Intentos Alcanzado</h3>
                            <p className="text-orange-700 text-sm">
                                Has excedido la cantidad máxima de intentos para este cargue. Las demás piezas de este carro serán retornadas a la cola.
                            </p>
                        </div>
                    )}
                </div>

                {/* ── FOOTER ── */}
                <div className="px-6 py-4 bg-gray-50 border-t border-gray-200 flex items-center justify-end gap-3 z-10">
                    <button
                        onClick={onClose}
                        disabled={loadingSubmit}
                        className="px-5 py-2.5 text-sm font-semibold text-gray-600 hover:text-gray-900 bg-white border border-gray-300 rounded-xl shadow-sm hover:bg-gray-50 transition disabled:opacity-50"
                    >
                        {valPhase === 'idle' ? 'Cancelar' : 'Cerrar'}
                    </button>

                    {/* BOTÓN PRINCIPAL: Validar Cargue (idle) */}
                    {valPhase === 'idle' && (
                        <button
                            onClick={handleValidar}
                            disabled={!puedeEnviar}
                            className={`flex items-center justify-center min-w-[170px] gap-2 px-6 py-2.5 text-sm font-bold rounded-xl shadow-sm transition
                                ${puedeEnviar
                                    ? 'bg-indigo-600 text-white hover:bg-indigo-700 shadow-indigo-200 hover:shadow-lg'
                                    : 'bg-gray-200 text-gray-400 cursor-not-allowed border border-gray-300'
                                }`}
                        >
                            <ShieldCheck className="w-4 h-4" /> Validar y Registrar
                        </button>
                    )}

                    {/* SPINNER durante registro / validación */}
                    {(valPhase === 'registering' || valPhase === 'validating') && (
                        <button disabled className="flex items-center justify-center min-w-[170px] gap-2 px-6 py-2.5 text-sm font-bold rounded-xl bg-indigo-500 text-white opacity-80 cursor-not-allowed">
                            <Loader2 className="w-4 h-4 animate-spin" />
                            {valPhase === 'registering' ? 'Guardando...' : 'Validando...'}
                        </button>
                    )}

                    {/* VALIDACIÓN OK: confirmar e ingresar */}
                    {valPhase === 'ok' && (
                        <button
                            onClick={handleConfirmar}
                            className="flex items-center justify-center min-w-[170px] gap-2 px-6 py-2.5 text-sm font-bold rounded-xl bg-green-600 text-white hover:bg-green-700 shadow-sm shadow-green-200 hover:shadow-lg transition"
                        >
                            <CheckCircle className="w-4 h-4" /> Confirmar e Ingresar
                        </button>
                    )}

                    {/* VALIDACIÓN CON ERRORES O MAX INTENTOS */}
                    {(valPhase === 'error' || valPhase === 'max_intentos') && !loadingSubmit && (
                        <>
                            <button
                                onClick={handleNuevoCargue}
                                className="flex items-center gap-2 px-4 py-2.5 text-sm font-bold rounded-xl border border-orange-300 bg-orange-50 text-orange-700 hover:bg-orange-100 transition"
                            >
                                <XCircle className="w-4 h-4" /> {valPhase === 'max_intentos' ? 'Forzar Nuevo Cargue' : 'Iniciar Nuevo Cargue'}
                            </button>
                            {valPhase === 'error' && (
                                <button
                                    onClick={() => setValPhase('correcting')}
                                    className="flex items-center gap-2 px-5 py-2.5 text-sm font-bold rounded-xl bg-indigo-600 text-white hover:bg-indigo-700 shadow-sm transition"
                                >
                                    <RefreshCw className="w-4 h-4" /> Corregir Piezas ({intentosRestantes} restantes)
                                </button>
                            )}
                        </>
                    )}

                    {/* MODO CORRECCIÓN */}
                    {valPhase === 'correcting' && (
                        <>
                            <button
                                onClick={() => setValPhase('error')}
                                className="px-4 py-2.5 text-sm font-semibold text-gray-600 bg-white border border-gray-300 rounded-xl hover:bg-gray-50 transition"
                            >
                                Volver
                            </button>
                            <button
                                onClick={handleRevalidar}
                                disabled={loadingSubmit || Object.values(ordenesEdit).every(v => !v.trim())}
                                className="flex items-center gap-2 px-6 py-2.5 text-sm font-bold rounded-xl bg-indigo-600 text-white hover:bg-indigo-700 shadow-sm transition disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {loadingSubmit
                                    ? <><Loader2 className="w-4 h-4 animate-spin" /> Re-validando...</>
                                    : <><RefreshCw className="w-4 h-4" /> Re-Validar</>}
                            </button>
                        </>
                    )}
                </div>
            </div>
        </div>
    )
}
