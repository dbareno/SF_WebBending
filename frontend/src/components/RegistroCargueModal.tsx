import { useState, useEffect, useCallback, useMemo } from 'react'
import { Send, User, AlertTriangle, CheckCircle, Loader2, X, RefreshCw, Scale } from 'lucide-react'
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
    inventarioMoldes,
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
    const [submitSuccess, setSubmitSuccess] = useState<{ cargueUnico: string; masaTotal: number } | null>(null)

    // ── Obtener Masa y Caché de Moldes al Montar ────────────────────────────────────────────────
    useEffect(() => {
        const fetchData = async () => {
            setLoadingMasa(true)
            setLoadingCache(true)
            try {
                const zfers = Array.from(new Set(piezasList.map(p => p.zfer).filter(Boolean) as string[]))
                const reqMasa = zfers.length > 0 ? api.post('/buffer/smart/calcular-masa', { zfers }) : Promise.resolve({ data: { masa_total: 0 } })
                const reqMolds = api.get('/buffer/smart/molds-cache')
                
                const [resMasa, resMolds] = await Promise.all([reqMasa, reqMolds])
                
                setMasaTotal(resMasa.data.masa_total_estimada ?? resMasa.data.masa_total ?? 0)
                setMoldsCache(resMolds.data)
            } catch (err: any) {
                console.error("Error al obtener masa o caché", err)
                if (masaTotal === null) setMasaTotal(0) 
            } finally {
                setLoadingMasa(false)
                setLoadingCache(false)
            }
        }
        fetchData()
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
    const repeticionValida = (pieza: SmartPosicion, repVal: string): boolean => {
        const repNum = parseInt(repVal, 10)
        if (!Number.isInteger(repNum) || repNum < 1) return false
        
        // Si no empieza con R (Molde Anillo), validar contra el total inventario
        if (pieza.molde_curvado && pieza.molde_curvado !== 'N/A' && !pieza.molde_curvado.startsWith('R') && inventarioMoldes) {
            const inv = inventarioMoldes[pieza.molde_curvado]
            if (inv && repNum > inv.total) {
                return false
            }
        }
        return true
    }

    const operarioValido = nombreOperario !== null
    const todasRepeticionesValidas = piezasList.every(p => repeticionValida(p, piezasForm[p.orden]?.repeticion ?? ''))
    const puedeEnviar = operarioValido && todasRepeticionesValidas && !loadingSubmit && !loadingMasa

    // ── Envío ─────────────────────────────────────────────────────────────────
    const handleSubmit = async () => {
        if (!puedeEnviar) return
        setLoadingSubmit(true)
        setSubmitError(null)

        try {
            const payload = {
                carro_id:     cargue.carro_id,
                id_cargue:    cargue.id_cargue,
                horno:        cargue.horno,
                id_operario:  idOperario.trim(),
                piezas: piezasList.map(p => ({
                    ...p,
                    posicion:      p.posicion ?? '',
                    zfer:          p.zfer ?? '',
                    molde_curvado: p.molde_curvado ?? '',
                    repeticion:    parseInt(piezasForm[p.orden].repeticion, 10),
                })),
            }

            const { data } = await api.post('/buffer/smart/registrar', payload)
            setSubmitSuccess({ cargueUnico: data.cargue_unico, masaTotal: data.masa_total })
            
            // Esperar un momento para mostrar el mensaje de éxito antes de cerrar y remover
            setTimeout(() => {
                onSuccess(cargue.carro_id)
            }, 1500)
            
        } catch (err: any) {
            const msg = err?.response?.data?.detail ?? 'Error al registrar el cargue'
            setSubmitError(msg)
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
                        disabled={!!submitSuccess}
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
                                        disabled={!!submitSuccess}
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
                                <p className="text-xs font-bold text-gray-500 uppercase mb-2">Órdenes a procesar e ingreso de repeticiones</p>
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
                                                const maxTotal = (!pieza.molde_curvado?.startsWith('R') && inventarioMoldes && pieza.molde_curvado) 
                                                                    ? inventarioMoldes[pieza.molde_curvado]?.total : null

                                                return (
                                                    <tr key={pieza.orden} className={idx % 2 === 0 ? 'bg-white' : 'bg-slate-50/50'}>
                                                        <td className="px-3 py-2.5 font-bold text-indigo-700 text-center">{pieza.posicion}</td>
                                                        <td className="px-3 py-2.5 font-mono font-bold text-gray-800">{pieza.orden}</td>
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
                                                                    max={maxTotal ?? undefined}
                                                                    placeholder="Nº"
                                                                    value={repVal}
                                                                    disabled={!!submitSuccess}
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
                                                                {!isValida && hasInput && maxTotal != null && (
                                                                    <span className="text-[9px] font-bold text-red-600 mt-1 leading-tight">
                                                                        Max: {maxTotal} (inv. físico)
                                                                    </span>
                                                                )}
                                                                {/* BADGE DE MANTENIMIENTO MOLDES */}
                                                                {isValida && hasInput && !loadingCache && (() => {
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
                    
                    {/* MENSAJES ESTADO */}
                    {submitError && (
                        <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800 shadow-sm">
                            <AlertTriangle className="w-5 h-5 flex-shrink-0 text-red-600" />
                            <div className="font-semibold">{submitError}</div>
                        </div>
                    )}

                    {submitSuccess && (
                        <div className="flex items-start gap-3 bg-green-50 border border-green-200 rounded-xl p-4 text-sm text-green-800 shadow-sm">
                            <CheckCircle className="w-6 h-6 flex-shrink-0 text-green-600" />
                            <div>
                                <p className="font-bold text-base text-green-900">¡Cargue registrado exitosamente!</p>
                                <p className="text-xs text-green-700 mt-1 font-medium">
                                    El cargue ha sido registrado (Unique ID: <span className="font-mono font-bold">{submitSuccess.cargueUnico}</span>) y desaparecerá de la lista.
                                </p>
                            </div>
                        </div>
                    )}
                </div>

                {/* ── FOOTER ── */}
                <div className="px-6 py-4 bg-gray-50 border-t border-gray-200 flex items-center justify-end gap-3 z-10">
                    <button
                        onClick={onClose}
                        disabled={!!submitSuccess}
                        className="px-5 py-2.5 text-sm font-semibold text-gray-600 hover:text-gray-900 bg-white border border-gray-300 rounded-xl shadow-sm hover:bg-gray-50 transition"
                    >
                        Cancelar
                    </button>
                    {!submitSuccess && (
                        <div className="flex items-center gap-3">
                            <button
                                onClick={handleSubmit}
                                disabled={!puedeEnviar}
                                className={`flex items-center justify-center min-w-[160px] gap-2 px-6 py-2.5 text-sm font-bold rounded-xl shadow-sm transition
                                    ${puedeEnviar
                                        ? 'bg-indigo-600 text-white hover:bg-indigo-700 shadow-indigo-200 hover:shadow-lg'
                                        : 'bg-gray-200 text-gray-400 cursor-not-allowed border border-gray-300'
                                    }`}
                            >
                                {loadingSubmit ? (
                                    <><RefreshCw className="w-4 h-4 animate-spin" /> Registrando…</>
                                ) : (
                                    <><Send className="w-4 h-4" /> Confirmar Registro</>
                                )}
                            </button>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}
