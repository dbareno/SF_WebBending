import React, { useState, useEffect } from 'react'
import Plot from 'react-plotly.js'
import {
    RefreshCw,
    AlertTriangle,
    Clock,
    Package,
    LayoutList,
    Search,
    Wrench,
    Play,
    CheckCircle,
    XCircle,
    ChevronDown,
    ChevronRight,
    Send,
    History,
    BarChart3
} from 'lucide-react'
import api from '../lib/api'
import { MoldsReviewModal } from '../components/MoldsReviewModal'
import { RegistroCargueModal } from '../components/RegistroCargueModal'
import { ManualCargueModal } from '../components/ManualCargueModal'
import { CarguesTurnoPanel } from '../components/CarguesTurnoPanel'

// Interfaces
interface KPIs {
    total_pieces: number
    critical_pieces: number
    avg_wait_hours: number
    max_wait_hours: number
}

interface ShiftMetric {
    turno: string
    inicio: string
    fin: string
    set_area: number
}

interface BufferData {
    kpis: KPIs
    charts: {
        toc_distribution: Record<string, number>
        scatter_wait_priority: any[]
        trendline: Array<{ x: number, y: number }>
        top_clients: Record<string, number>
        furnace_load_op1: Record<string, number>
        type_distribution: Record<string, number>
        avg_wait_by_type: Record<string, number>
        market_distribution: Record<string, number>
    }
    table_data: any[]
    generated_at: string
}

// ============================================================
// SmartBufferTab: Subcomponente con sus propios hooks de estado
// ============================================================

interface SmartResumen {
    total_piezas: number
    piezas_asignadas: number
    cargues_generados: number
    cargues_hoy: number
    cargues_futuros: number
    piezas_sin_asignar: number
    set_area_total: number
    hornos_usados: string[]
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
    zfer?: string
}

interface SmartCargue {
    carro_id: number
    id_cargue: number
    nombre: string
    horno: string
    estado: string
    total_set_area: number
    num_piezas: number
    composicion: string | null
    posiciones: Record<string, SmartPosicion | null>
}

interface SmartPieza {
    orden: string
    tipo: string
    nivel: number
    set_area: number
    color_toc?: string
    vehiculo?: string
    motivo?: string
    composicion?: string
    hornos_validos?: string[]
    molde_curvado?: string
}

interface LogRechazoEntry {
    timestamp: string
    carro_id: number
    id_cargue: number
    horno: string
    tipo_rechazo: string
    comentario_general: string
    piezas_rechazadas: { orden: string; motivo: string }[]
}

interface RejectionState {
    cargue: SmartCargue
    comentarioGeneral: string
    piezasSeleccionadas: Record<string, { checked: boolean; motivo: string }>
}

interface SmartResult {
    timestamp: string
    modo_validacion: string
    resumen: SmartResumen
    cargues: SmartCargue[]
    piezas_no_asignadas: SmartPieza[]
    piezas_excluidas: PiezaExcluida[]
    log_rechazos: LogRechazoEntry[]
    inventario_moldes?: Record<string, { total: number; disponible: number }>
}

interface PiezaExcluida {
    orden: string
    vehiculo: string
    tipo_pieza: string
    color_toc: string
    motivo_pieza: string
    comentario_general: string
    timestamp_rechazo: string
}

interface Operario {
    id: string
    nombre: string
}

// ── Nuevas interfaces para los paneles de detalle ───────────────────────────
interface PiezaDetalleCargue {
    orden: string
    vehiculo: string
    pieza: string
    molde: string
    nivel: string
    tipo_cargue: string
    posicion: string
    hora: string | null
    horno: string
    set_area: number
    cargado_sap: number
}

interface CargueDetalle {
    cargue_unico: string
    horno: string
    tipo_cargue: string
    operario_id: string
    operario_nombre: string
    fecha_registro: string | null
    set_area_total: number
    sap_enviado: boolean
    piezas: PiezaDetalleCargue[]
}

interface ProduccionDia {
    fecha: string
    area_m2: number
    piezas: number
}

interface HistorialFilters {
    fechaInicio: string
    fechaFin: string
    turno: string
    horno: string
    orden: string
    vehiculo: string
}

const HORNO_COLORS: Record<string, string> = {
    h1: 'bg-blue-100 text-blue-800',
    h2: 'bg-indigo-100 text-indigo-800',
    h9: 'bg-purple-100 text-purple-800',
    h10: 'bg-violet-100 text-violet-800',
    s1: 'bg-orange-100 text-orange-800',
    s2: 'bg-amber-100 text-amber-800',
    s3: 'bg-yellow-100 text-yellow-800',
}

const getTOCColorClass = (toc: string | undefined) => {
    if (!toc) return 'bg-gray-100 text-gray-600 border border-gray-200'
    const val = toc.trim().toUpperCase()
    if (val.includes('ROJO')) return 'bg-red-100 text-red-700 border border-red-200'
    if (val.includes('AMARILLO') || val.includes('AMRILLO')) return 'bg-yellow-100 text-yellow-700 border border-yellow-200'
    if (val.includes('VERDE')) return 'bg-green-100 text-green-700 border border-green-200'
    if (val.includes('CIAN')) return 'bg-cyan-100 text-cyan-700 border border-cyan-200'
    if (val.includes('X5')) return 'bg-purple-100 text-purple-700 border border-purple-200'
    if (val.includes('NEGRO')) return 'bg-gray-800 text-white'
    return 'bg-gray-100 text-gray-600 border border-gray-200'
}

interface SmartBufferTabProps {
    smartLoading: boolean
    smartResult: SmartResult | null
    smartError: string | null
    runSmartBuffer: () => Promise<void>
    expandedCargue: number | null
    setExpandedCargue: (id: number | null) => void
    rejectModal: RejectionState | null
    setRejectModal: React.Dispatch<React.SetStateAction<RejectionState | null>>
    rejectLoading: boolean
    rejectError: string | null
    setRejectError: (msg: string | null) => void
    handleConfirmRechazo: () => Promise<void>
    enableConfirm: PiezaExcluida | null
    setEnableConfirm: (p: PiezaExcluida | null) => void
    enableLoading: boolean
    handleEnablePieza: () => Promise<void>
    rejectLog: LogRechazoEntry[]
    showRejectLog: boolean
    setShowRejectLog: React.Dispatch<React.SetStateAction<boolean>>
    countdown: string
    categoriaRechazo: string | null
    setCategoriaRechazo: React.Dispatch<React.SetStateAction<string | null>>
    // batch enable
    onSmartResultUpdate: (result: SmartResult) => void
    onOpenMoldsModal: () => void
    runSmartBufferSilently: () => Promise<void>
}

function SmartBufferTab({
    smartLoading,
    smartResult,
    smartError,
    runSmartBuffer: _runSmartBuffer,
    expandedCargue,
    setExpandedCargue,
    rejectModal,
    setRejectModal,
    rejectLoading,
    rejectError,
    handleConfirmRechazo,
    enableConfirm,
    setEnableConfirm,
    enableLoading,
    handleEnablePieza,
    rejectLog,
    showRejectLog,
    setShowRejectLog,
    setRejectError,
    countdown,
    categoriaRechazo,
    setCategoriaRechazo,
    onSmartResultUpdate,
    onOpenMoldsModal,
    runSmartBufferSilently,
}: SmartBufferTabProps) {

    const [selectedHornos, setSelectedHornos] = useState<string[]>([])
    
    // Estados para el filtro avanzado (Cargues)
    const [filterAttr, setFilterAttr] = useState<string>('vehiculo')
    const [filterSearch, setFilterSearch] = useState<string>('')
    const [isDropdownOpen, setIsDropdownOpen] = useState(false)
    const dropdownRef = React.useRef<HTMLDivElement>(null)

    // Estados para el filtro de Piezas Sin Asignar (independientes)
    const [selectedHornosPiezas, setSelectedHornosPiezas] = useState<string[]>([])
    const [filterAttrPiezas, setFilterAttrPiezas] = useState<string>('vehiculo')
    const [filterSearchPiezas, setFilterSearchPiezas] = useState<string>('')
    const [isDropdownPiezasOpen, setIsDropdownPiezasOpen] = useState(false)
    const dropdownPiezasRef = React.useRef<HTMLDivElement>(null)

    // Estados para habilitación masiva
    const [enableBatchSelected, setEnableBatchSelected] = useState<string[]>([])
    const [enableBatchLoading, setEnableBatchLoading] = useState(false)

    const handleEnableBatch = async (ordenes: string[]) => {
        if (!ordenes.length) return
        try {
            setEnableBatchLoading(true)
            const result = await api.post('/buffer/smart/enable-batch', { ordenes })
            onSmartResultUpdate(result.data)
            setEnableBatchSelected([])
        } catch (err) {
            console.error(err)
            alert('Error al restaurar las piezas seleccionadas')
        } finally {
            setEnableBatchLoading(false)
        }
    }

    // ── Lista de operarios válidos (cargada una sola vez) ──────────────────────
    const [operarios, setOperarios] = useState<Operario[]>([])
    React.useEffect(() => {
        api.get('/buffer/smart/operarios')
            .then(res => setOperarios(res.data))
            .catch(err => console.warn('No se pudo cargar lista de operarios:', err))
    }, [])

    // ── Estado del Modal de Registro de Cargue ─────────────────────────────────
    const [registroSelectedCargue, setRegistroSelectedCargue] = useState<SmartCargue | null>(null)
    const [showManualModal, setShowManualModal] = useState(false)

    const handleRegistrationSuccess = (carroId: number) => {
        setRegistroSelectedCargue(null)
        if (smartResult) {
            onSmartResultUpdate({
                ...smartResult,
                cargues: smartResult.cargues.filter((c: any) => c.carro_id !== carroId)
            } as SmartResult)
        }
        // Lanzar regeneración silenciosa del buffer tras registro exitoso
        setTimeout(() => runSmartBufferSilently(), 500)
    }

    const handleManualSuccess = () => {
        setShowManualModal(false)
        // Regenerar el buffer en background sin borrar lo visible
        setTimeout(() => runSmartBufferSilently(), 500)
    }

    React.useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
                setIsDropdownOpen(false)
            }
            if (dropdownPiezasRef.current && !dropdownPiezasRef.current.contains(event.target as Node)) {
                setIsDropdownPiezasOpen(false)
            }
        }
        document.addEventListener('mousedown', handleClickOutside)
        return () => document.removeEventListener('mousedown', handleClickOutside)
    }, [])


    const getUniqueOptions = (attr: string): string[] => {
        if (!smartResult) return [];
        const options = new Set<string>();
        smartResult.cargues.forEach(c => {
            Object.values(c.posiciones).forEach(p => {
                if (!p) return;
                let val = '';
                if (attr === 'orden') val = p.orden;
                else if (attr === 'molde') val = p.molde_curvado || '';
                else if (attr === 'vehiculo') val = p.vehiculo || '';
                else if (attr === 'tipo_pieza') val = String(p.tipo || p.tipo_pieza_cod || '');
                else if (attr === 'nivel') val = String(p.nivel || '');
                
                if (val && val !== 'N/A' && val !== '—') options.add(val);
            });
        });
        return Array.from(options).sort();
    };

    const currentOptions = React.useMemo(() => getUniqueOptions(filterAttr), [filterAttr, smartResult])
    const filteredOptions = React.useMemo(() => {
        if (!filterSearch) return currentOptions;
        const lowerQ = filterSearch.toLowerCase();
        return currentOptions.filter(o => o.toLowerCase().includes(lowerQ));
    }, [currentOptions, filterSearch])

    // --- Opciones y filtrado para Piezas Sin Asignar ---
    const getUniqueOptionsPiezas = (attr: string): string[] => {
        if (!smartResult) return [];
        const options = new Set<string>();
        smartResult.piezas_no_asignadas.forEach(p => {
            let val = '';
            if (attr === 'orden') val = p.orden;
            else if (attr === 'vehiculo') val = p.vehiculo || '';
            else if (attr === 'tipo_pieza') val = p.tipo || '';
            else if (attr === 'nivel') val = String(p.nivel || '');
            else if (attr === 'molde') val = p.molde_curvado || '';
            if (val && val !== 'N/A' && val !== '—') options.add(val);
        });
        return Array.from(options).sort();
    };
    const currentOptionsPiezas = React.useMemo(() => getUniqueOptionsPiezas(filterAttrPiezas), [filterAttrPiezas, smartResult]);
    const filteredOptionsPiezas = React.useMemo(() => {
        if (!filterSearchPiezas) return currentOptionsPiezas;
        return currentOptionsPiezas.filter(o => o.toLowerCase().includes(filterSearchPiezas.toLowerCase()));
    }, [currentOptionsPiezas, filterSearchPiezas]);

    const filteredPiezasNoAsignadas = React.useMemo(() => {
        if (!smartResult) return [];
        return smartResult.piezas_no_asignadas.filter(p => {
            // Filtro de hornos: la pieza debe tener al menos uno de los hornos seleccionados
            if (selectedHornosPiezas.length > 0) {
                const hornos = p.hornos_validos || [];
                if (!selectedHornosPiezas.some(h => hornos.includes(h))) return false;
            }
            // Filtro de atributo de texto
            if (filterSearchPiezas.trim()) {
                const q = filterSearchPiezas.toLowerCase();
                let val = '';
                if (filterAttrPiezas === 'orden') val = p.orden;
                else if (filterAttrPiezas === 'vehiculo') val = p.vehiculo || '';
                else if (filterAttrPiezas === 'tipo_pieza') val = p.tipo || '';
                else if (filterAttrPiezas === 'nivel') val = String(p.nivel || '');
                else if (filterAttrPiezas === 'molde') val = p.molde_curvado || '';
                if (!val.toLowerCase().includes(q)) return false;
            }
            return true;
        });
    }, [smartResult, selectedHornosPiezas, filterSearchPiezas, filterAttrPiezas]);

    const matchesAdvancedFilter = (c: SmartCargue) => {
        if (!filterSearch.trim()) return true;

        const query = filterSearch.toLowerCase();
        
        return Object.values(c.posiciones).some(p => {
            if (!p) return false;
            let val = '';
            if (filterAttr === 'orden') val = p.orden;
            else if (filterAttr === 'molde') val = p.molde_curvado || '';
            else if (filterAttr === 'vehiculo') val = p.vehiculo || '';
            else if (filterAttr === 'tipo_pieza') val = String(p.tipo || p.tipo_pieza_cod || '');
            else if (filterAttr === 'nivel') val = String(p.nivel || '');
            
            return val.toLowerCase().includes(query);
        });
    };

    const toggleHorno = (horno: string) => {
        setSelectedHornos(prev =>
            prev.includes(horno)
                ? prev.filter(h => h !== horno)
                : [...prev, horno]
        )
    }

    const openRejectModal = (cargue: SmartCargue) => {
        const init: Record<string, { checked: boolean; motivo: string }> = {}
        Object.entries(cargue.posiciones).forEach(([_pos, pieza]) => {
            if (pieza) init[pieza.orden] = { checked: false, motivo: '' }
        })
        setRejectModal({ cargue, comentarioGeneral: '', piezasSeleccionadas: init })
        setRejectError(null)
    }

    return (
        <div className="space-y-6">
            {/* Trigger card / Header */}
            {!smartResult ? (
                <div className="bg-white rounded-xl shadow-sm p-8 flex flex-col items-center gap-6">
                    <div className="p-5 bg-blue-50 rounded-full">
                        <Wrench className="w-14 h-14 text-blue-500" />
                    </div>
                    <div className="text-center">
                        <h2 className="text-2xl font-bold text-gray-800 mb-1">Buffer Smart</h2>
                        <p className="text-gray-500 max-w-lg">
                            Genera los cargues óptimos para el día consultando las piezas en <strong>05EMPAL</strong>,
                            aplicando restricciones de negocio configurables (composición, nivel AGP, capacidad de hornos).
                        </p>
                    </div>

                    {smartLoading && (
                        <div className="flex flex-col items-center gap-3">
                            <div className="animate-spin rounded-full h-10 w-10 border-t-2 border-b-2 border-blue-500" />
                            <p className="text-sm text-gray-500">Calculando cargues... esto puede tardar hasta 2 minutos.</p>
                        </div>
                    )}

                    {smartError && (
                        <div className="w-full max-w-2xl bg-red-50 border border-red-200 rounded-lg p-4 flex items-start gap-3">
                            <XCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
                            <div>
                                <p className="font-semibold text-red-700">Error al ejecutar Buffer Smart</p>
                                <p className="text-sm text-red-600 mt-1">{smartError}</p>
                            </div>
                        </div>
                    )}
                </div>
            ) : (
                <div className="bg-white rounded-xl shadow-sm p-4 flex items-center justify-between">
                    <div className="flex items-center gap-4">
                        <div className="p-2 bg-blue-50 rounded-lg">
                            <Wrench className="w-6 h-6 text-blue-500" />
                        </div>
                        <div>
                            <h2 className="text-xl font-bold text-gray-800">Buffer Smart</h2>
                            <p className="text-[10px] text-green-600 flex items-center gap-1">
                                <CheckCircle className="w-3 h-3" /> Resultados cargados
                            </p>
                        </div>
                    </div>

                    <div className="flex items-center gap-6">
                        <button
                            onClick={onOpenMoldsModal}
                            className="flex items-center gap-2 bg-indigo-50 border border-indigo-200 text-indigo-700 px-3 py-1.5 rounded-lg hover:bg-indigo-100 transition shadow-sm"
                            title="Revisar Herramentales Tipo M"
                        >
                            <Wrench className="w-4 h-4" />
                            <span className="text-xs font-semibold">Herramentales M</span>
                        </button>

                        <button
                            onClick={() => setShowManualModal(true)}
                            className="flex items-center gap-2 bg-slate-700 border border-slate-600 text-white px-3 py-1.5 rounded-lg hover:bg-slate-800 transition shadow-sm"
                            title="Crear un cargue manual"
                        >
                            <LayoutList className="w-4 h-4" />
                            <span className="text-xs font-semibold">Iniciar Cargue Distinto</span>
                        </button>
                        
                        {countdown && (
                            <div className="text-sm text-gray-500 font-medium">
                                ⏱ <span className="mr-1">Tiempo restante para próxima actualización de CALENDARIO:</span>
                                <span className="font-bold text-blue-600">{countdown}</span>
                            </div>
                        )}
                        {smartLoading && (
                            <div className="flex items-center gap-3 text-blue-600">
                                <div className="animate-spin rounded-full h-4 w-4 border-t-2 border-b-2 border-current" />
                                <span className="text-sm font-semibold italic">Calculando...</span>
                            </div>
                        )}
                    </div>
                </div>

            )}

            {/* Error display when collapsed */}
            {smartResult && smartError && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-3 flex items-start gap-3">
                    <XCircle className="w-4 h-4 text-red-500 mt-0.5" />
                    <p className="text-xs text-red-600">{smartError}</p>
                </div>
            )}


            {/* Results */}
            {smartResult && (
                <>
                    {/* KPIs */}
                    <div className="grid grid-cols-5 gap-3">
                        <div className="card p-3 border-l-4 border-green-500">
                            <p className="text-xs text-gray-500">Cargues Generados</p>
                            <p className="text-2xl font-bold text-green-600">{smartResult.resumen.cargues_generados}</p>
                        </div>
                        <div className="card p-3 border-l-4 border-blue-500">
                            <p className="text-xs text-gray-500">Piezas Asignadas</p>
                            <p className="text-2xl font-bold text-blue-600">{smartResult.resumen.piezas_asignadas}</p>
                            <p className="text-xs text-gray-400">de {smartResult.resumen.total_piezas} totales</p>
                        </div>
                        <div className="card p-3 border-l-4 border-green-500">
                            <p className="text-xs text-gray-500">Cargues Hoy</p>
                            <p className="text-2xl font-bold text-green-600">{smartResult.resumen.cargues_hoy ?? smartResult.resumen.cargues_generados}</p>
                            <p className="text-xs text-gray-400">Programado hoy</p>
                        </div>
                        <div className="card p-3 border-l-4 border-amber-400">
                            <p className="text-xs text-gray-500">Cola Futura</p>
                            <p className="text-2xl font-bold text-amber-500">{smartResult.resumen.cargues_futuros ?? 0}</p>
                            <p className="text-xs text-gray-400">Cargues pendientes</p>
                        </div>
                        <div className="card p-3 border-l-4 border-gray-400">
                            <p className="text-xs text-gray-500">SetArea Total</p>
                            <p className="text-2xl font-bold">{smartResult.resumen.set_area_total.toFixed(1)}</p>
                            <p className="text-xs text-gray-400">m²</p>
                        </div>
                    </div>

                    {/* Meta info */}
                    <div className="flex items-center gap-3 text-xs text-gray-500 bg-white rounded-lg px-4 py-2 shadow-sm">
                        <CheckCircle className="w-4 h-4 text-green-500" />
                        <span>Modo: <strong>{smartResult.modo_validacion}</strong></span>
                        <span className="mx-2">•</span>
                        <span>Hornos: {smartResult.resumen.hornos_usados.map(h => h.toUpperCase()).join(', ') || 'N/A'}</span>
                        <span className="mx-2">•</span>
                        <span>Ejecución: {new Date(smartResult.timestamp).toLocaleTimeString()}</span>
                    </div>

                    {/* ── Piezas No Efectivas (piezas excluidas/rechazadas) ── */}
                    {(smartResult.piezas_excluidas?.length ?? 0) > 0 && (
                        <div className="bg-white rounded-xl shadow-sm border border-red-200">
                            <div className="p-4 border-b border-red-100 flex items-center justify-between flex-wrap gap-4">
                                <div className="flex items-center gap-2">
                                    <XCircle className="w-5 h-5 text-red-500" />
                                    <h3 className="font-semibold text-red-700">
                                        Piezas No Efectivas ({smartResult.piezas_excluidas.length})
                                    </h3>
                                    <span className="ml-2 text-xs text-gray-500 hidden sm:inline-block">— excluidas del armado. Marca el checkbox para re-habilitarlas.</span>
                                </div>
                                <div className="flex items-center gap-2">
                                    {enableBatchSelected.length > 0 ? (
                                        <button
                                            onClick={() => handleEnableBatch(enableBatchSelected)}
                                            disabled={enableBatchLoading}
                                            className="px-4 py-1.5 text-xs font-bold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm transition disabled:opacity-50 flex items-center gap-2"
                                        >
                                            {enableBatchLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin"/> : <CheckCircle className="w-3.5 h-3.5"/>}
                                            Restaurar Seleccionadas ({enableBatchSelected.length})
                                        </button>
                                    ) : (
                                        <button
                                            onClick={() => handleEnableBatch(smartResult.piezas_excluidas.map(p => p.orden))}
                                            disabled={enableBatchLoading}
                                            className="px-4 py-1.5 text-xs font-semibold text-green-700 bg-green-50 hover:bg-green-100 border border-green-200 rounded-lg transition disabled:opacity-50 flex items-center gap-2"
                                        >
                                            {enableBatchLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin"/> : <RefreshCw className="w-3.5 h-3.5"/>}
                                            Restaurar Todas
                                        </button>
                                    )}
                                </div>
                            </div>
                            <div className="overflow-auto max-h-56 relative">
                                {enableBatchLoading && (
                                    <div className="absolute inset-0 bg-white/50 backdrop-blur-[1px] z-20 flex items-center justify-center">
                                        <RefreshCw className="w-6 h-6 animate-spin text-green-600" />
                                    </div>
                                )}
                                <table className="w-full text-sm">
                                    <thead className="bg-red-50 sticky top-0 z-10 shadow-sm">
                                        <tr className="text-left text-xs text-red-700 uppercase">
                                            <th className="px-4 py-3 w-12 text-center">
                                                <input
                                                    type="checkbox"
                                                    className="w-4 h-4 rounded accent-red-600 cursor-pointer"
                                                    checked={enableBatchSelected.length === smartResult.piezas_excluidas.length && smartResult.piezas_excluidas.length > 0}
                                                    onChange={(e) => {
                                                        if (e.target.checked) {
                                                            setEnableBatchSelected(smartResult.piezas_excluidas.map(p => p.orden))
                                                        } else {
                                                            setEnableBatchSelected([])
                                                        }
                                                    }}
                                                />
                                            </th>
                                            <th className="px-4 py-3">Orden</th>
                                            <th className="px-4 py-3">TOC</th>
                                            <th className="px-4 py-3">Vehículo</th>
                                            <th className="px-4 py-3">Tipo Pieza</th>
                                            <th className="px-4 py-3">Motivo</th>
                                            <th className="px-4 py-3">Rechazada el</th>
                                        </tr>
                                    </thead>
                                    <tbody className={enableBatchLoading ? 'opacity-50 pointer-events-none' : ''}>
                                        {smartResult.piezas_excluidas.map((p, i) => {
                                            const isChecked = enableBatchSelected.includes(p.orden)
                                            return (
                                                <tr key={i} className={`border-t transition ${isChecked ? 'bg-red-100/50 border-red-200' : 'border-red-50 hover:bg-red-50'}`}>
                                                    <td className="px-4 py-2 text-center cursor-pointer" onClick={() => {
                                                        setEnableBatchSelected(prev => 
                                                            prev.includes(p.orden) 
                                                                ? prev.filter(o => o !== p.orden)
                                                                : [...prev, p.orden]
                                                        )
                                                    }}>
                                                        <input
                                                            type="checkbox"
                                                            className="w-4 h-4 rounded accent-red-600 cursor-pointer pointer-events-none"
                                                            checked={isChecked}
                                                            readOnly
                                                        />
                                                    </td>
                                                    <td className="px-4 py-2 font-mono font-bold text-gray-800">{p.orden}</td>
                                                    <td className="px-4 py-2">
                                                        <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold whitespace-nowrap shadow-sm min-w-[50px] inline-block text-center ${getTOCColorClass(p.color_toc)}`}>
                                                            {p.color_toc || 'N/A'}
                                                        </span>
                                                    </td>
                                                    <td className="px-4 py-2 text-gray-600 max-w-[160px] truncate" title={p.vehiculo}>{p.vehiculo || '—'}</td>
                                                    <td className="px-4 py-2 text-gray-600 max-w-[160px] truncate" title={p.tipo_pieza}>{p.tipo_pieza || '—'}</td>
                                                    <td className="px-4 py-2 text-red-600 italic text-xs max-w-[200px] truncate" title={p.motivo_pieza || p.comentario_general}>
                                                        {p.motivo_pieza || p.comentario_general || '—'}
                                                    </td>
                                                    <td className="px-4 py-2 text-gray-400 text-xs whitespace-nowrap">
                                                        {p.timestamp_rechazo
                                                            ? new Date(p.timestamp_rechazo).toLocaleString()
                                                            : '—'}
                                                    </td>
                                                </tr>
                                            )
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    {/* ─── Controles de Filtros ─── */}
                    <div className="flex flex-col xl:flex-row gap-4 justify-between bg-white p-3 rounded-xl shadow-sm border border-gray-100">
                        {/* ── Filtro de Hornos (Izquierda) ── */}
                        <div className="flex flex-wrap gap-2 items-center">
                            <span className="text-sm font-semibold text-gray-600 mr-2 flex items-center gap-1">
                                <LayoutList className="w-4 h-4" /> Filtro por Horno:
                            </span>
                            {Object.keys(HORNO_COLORS).map(horno => {
                                const isSelected = selectedHornos.includes(horno);
                                
                                const baseClasses = HORNO_COLORS[horno] || 'bg-gray-100 text-gray-700';
                                const textClass = baseClasses.split(' ').find(c => c.startsWith('text-')) || 'text-gray-700';
                                const borderClass = textClass.replace('text-', 'border-');
                                
                                return (
                                    <button
                                        key={horno}
                                        onClick={() => toggleHorno(horno)}
                                        className={`px-3 py-1.5 text-[11px] font-bold uppercase rounded-full border-2 transition-all duration-200 ${
                                            isSelected 
                                                ? `${baseClasses} border-transparent shadow-sm scale-110` 
                                                : `bg-white ${textClass} ${borderClass} hover:bg-gray-50 opacity-80 hover:opacity-100`
                                        }`}
                                    >
                                        {horno}
                                    </button>
                                );
                            })}
                            {selectedHornos.length > 0 && (
                                <button
                                    onClick={() => setSelectedHornos([])}
                                    className="ml-auto text-xs font-medium text-gray-500 hover:text-red-500 flex items-center gap-1 transition-colors px-2 py-1"
                                >
                                    <XCircle className="w-3.5 h-3.5" /> Limpiar hornos
                                </button>
                            )}
                        </div>

                        {/* ── Buscador Inteligente de Atributos (Derecha) ── */}
                        <div className="flex items-center gap-2 relative" ref={dropdownRef}>
                            <select
                                value={filterAttr}
                                onChange={(e) => {
                                    setFilterAttr(e.target.value);
                                    setFilterSearch('');
                                }}
                                className="text-sm border-gray-300 rounded-lg shadow-sm focus:border-blue-500 focus:ring-blue-500 py-1.5 pl-3 pr-8 bg-gray-50 font-medium text-gray-700 hover:bg-gray-100 cursor-pointer"
                            >
                                <option value="vehiculo">Vehículo</option>
                                <option value="orden">Nº Orden</option>
                                <option value="molde">Molde</option>
                                <option value="tipo_pieza">Tipo Pieza</option>
                                <option value="nivel">Nivel AGP</option>
                            </select>

                            <div className="relative w-64">
                                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                                <input
                                    type="text"
                                    placeholder={`Buscar ${filterAttr}...`}
                                    className="w-full pl-9 pr-8 py-1.5 text-sm border-gray-300 rounded-lg shadow-sm focus:border-blue-500 focus:ring-blue-500 outline-none"
                                    value={filterSearch}
                                    onChange={(e) => {
                                        setFilterSearch(e.target.value);
                                        setIsDropdownOpen(true);
                                    }}
                                    onFocus={() => setIsDropdownOpen(true)}
                                />
                                {filterSearch && (
                                    <button
                                        onClick={() => {
                                            setFilterSearch('');
                                            setIsDropdownOpen(false);
                                        }}
                                        className="absolute right-2 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 hover:text-red-500"
                                    >
                                        <XCircle className="w-full h-full" />
                                    </button>
                                )}
                            </div>

                            {/* Dropdown de Coincidencias */}
                            {isDropdownOpen && currentOptions.length > 0 && (
                                <div className="absolute top-full left-[110px] right-0 mt-1 bg-white border border-gray-200 rounded-lg shadow-lg z-50 max-h-60 overflow-y-auto">
                                    {filteredOptions.length === 0 ? (
                                        <div className="px-4 py-3 text-sm text-gray-500 text-center">
                                            No hay coincidencias para "{filterSearch}"
                                        </div>
                                    ) : (
                                        filteredOptions.map((opt, idx) => (
                                            <button
                                                key={idx}
                                                className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors focus:bg-blue-50 outline-none"
                                                onClick={() => {
                                                    setFilterSearch(opt);
                                                    setIsDropdownOpen(false);
                                                }}
                                            >
                                                {opt}
                                            </button>
                                        ))
                                    )}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* ─── Cargues: Programado hoy + Cola futura ─── */}
                    {[
                        {
                            label: 'Cargues del Día',
                            emoji: '🗓️',
                            items: smartResult.cargues.filter(c => 
                                c.estado === 'Programado hoy' && 
                                (selectedHornos.length === 0 || selectedHornos.includes(c.horno)) &&
                                matchesAdvancedFilter(c)
                            ),
                            headerCls: 'bg-green-50 border-green-200 text-green-800',
                        },
                        {
                            label: 'Cola Futura',
                            emoji: '⏳',
                            items: smartResult.cargues.filter(c => 
                                c.estado === 'Pendiente' && 
                                (selectedHornos.length === 0 || selectedHornos.includes(c.horno)) &&
                                matchesAdvancedFilter(c)
                            ),
                            headerCls: 'bg-amber-50 border-amber-200 text-amber-800',
                        },
                        {
                            label: 'Falta Molde',
                            emoji: '🛑',
                            items: smartResult.cargues.filter(c => 
                                c.estado === 'Falta Molde' && 
                                (selectedHornos.length === 0 || selectedHornos.includes(c.horno)) &&
                                matchesAdvancedFilter(c)
                            ),
                            headerCls: 'bg-red-50 border-red-200 text-red-800',
                        },
                    ].map(grupo => grupo.items.length === 0 ? null : (
                        <div key={grupo.label} className="bg-white rounded-xl shadow-sm">
                            <div className={`p-4 border-b flex items-center gap-2 rounded-t-xl border ${grupo.headerCls}`}>
                                <LayoutList className="w-4 h-4" />
                                <h3 className="font-semibold flex items-center gap-2">
                                    {grupo.emoji} {grupo.label}
                                    <span className="ml-1 text-xs font-normal opacity-70">({grupo.items.length} cargues)</span>
                                </h3>
                            </div>
                            <div className="overflow-auto max-h-[70vh]">
                                <table className="w-full text-sm">
                                    <thead className="bg-gray-50 sticky top-0 z-10">
                                        <tr className="text-left text-xs text-gray-500 uppercase">
                                            <th className="px-4 py-3 w-8"></th>
                                            <th className="px-4 py-3">Carro</th>
                                            <th className="px-4 py-3">Horno</th>
                                            <th className="px-4 py-3">Estado</th>
                                            <th className="px-4 py-3">Tipo Cargue</th>
                                            <th className="px-4 py-3">Piezas</th>
                                            <th className="px-4 py-3">SetArea</th>
                                            <th className="px-4 py-3">Composición</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {grupo.items.map((c) => (
                                            <React.Fragment key={c.carro_id}>
                                                <tr
                                                    key={c.carro_id}
                                                    className={`border-b cursor-pointer transition ${c.estado === 'Pendiente' ? 'hover:bg-amber-50 bg-amber-50/30' : 'hover:bg-gray-50'}`}
                                                    onClick={() => setExpandedCargue(expandedCargue === c.carro_id ? null : c.carro_id)}
                                                >
                                                    <td className="px-4 py-2 text-gray-400">
                                                        {expandedCargue === c.carro_id ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                                                    </td>
                                                    <td className="px-4 py-2 font-mono font-bold">{c.carro_id}</td>
                                                    <td className="px-4 py-2">
                                                        <span className={`px-2 py-0.5 rounded-full text-xs font-bold uppercase ${HORNO_COLORS[c.horno] || 'bg-gray-100 text-gray-700'}`}>{c.horno}</span>
                                                    </td>
                                                    <td className="px-4 py-2">
                                                        {c.estado === 'Programado hoy'
                                                            ? <span className="text-xs px-2 py-0.5 rounded-full font-semibold bg-green-100 text-green-700">Hoy</span>
                                                            : c.estado === 'Falta Molde'
                                                                ? <span className="text-xs px-2 py-0.5 rounded-full font-semibold bg-red-100 text-red-700">Falta Molde</span>
                                                                : <span className="text-xs px-2 py-0.5 rounded-full font-semibold bg-amber-100 text-amber-700">Pendiente</span>}
                                                    </td>
                                                    <td className="px-4 py-2 text-gray-600">{c.nombre}</td>
                                                    <td className="px-4 py-2 font-semibold">{c.num_piezas}</td>
                                                    <td className="px-4 py-2">{c.total_set_area.toFixed(3)}</td>
                                                    <td className="px-4 py-2 text-gray-500 font-mono text-xs">{c.composicion || '—'}</td>
                                                </tr>
                                                {expandedCargue === c.carro_id && (
                                                    <tr key={`exp-${c.carro_id}`}>
                                                        <td colSpan={8} className="bg-slate-50 border-b">
                                                            <div className="flex gap-6 p-4">
                                                                <div className="flex-shrink-0">
                                                                    <p className="text-xs font-semibold text-gray-500 uppercase mb-2">Esquema – Cargue {c.id_cargue}</p>
                                                                    <img
                                                                        src={`/cargues_img/Cargue${c.id_cargue}_comp.jpg`}
                                                                        alt={`Esquema Cargue ${c.id_cargue}`}
                                                                        className="max-h-56 max-w-xs rounded-lg border border-blue-200 shadow-sm object-contain bg-white"
                                                                        onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }}
                                                                    />
                                                                </div>
                                                                <div className="flex-1 min-w-0">
                                                                    <div className="flex items-center justify-between mb-2">
                                                                        <p className="text-xs font-semibold text-gray-500 uppercase">Órdenes de Producción</p>
                                                                        <div className="flex items-center gap-3">
                                                                            <button
                                                                                onClick={(e) => {
                                                                                    e.stopPropagation()
                                                                                    setRegistroSelectedCargue(c)
                                                                                }}
                                                                                className="flex items-center gap-1.5 px-4 py-2 text-sm font-semibold rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 shadow-sm hover:bg-indigo-100 transition"
                                                                            >
                                                                                <Send className="w-4 h-4" />
                                                                                Registrar Cargue
                                                                            </button>
                                                                            <button
                                                                                onClick={(e) => {
                                                                                    e.stopPropagation()
                                                                                    openRejectModal(c)
                                                                                }}
                                                                                className="flex items-center gap-1.5 px-4 py-2 text-sm font-semibold rounded-lg bg-red-50 text-red-600 border border-red-200 shadow-sm hover:bg-red-100 transition"
                                                                            >
                                                                                <XCircle className="w-4 h-4" />
                                                                                Comenzar Rechazo
                                                                            </button>
                                                                        </div>
                                                                    </div>
                                                                    <table className="w-full text-xs border rounded-lg overflow-hidden">
                                                                        <thead className="bg-blue-100">
                                                                            <tr className="text-left text-blue-800 font-semibold uppercase text-[11px]">
                                                                                <th className="px-3 py-2">Pos.</th>
                                                                                <th className="px-3 py-2">Orden</th>
                                                                                <th className="px-3 py-2">Cód. Tipo</th>
                                                                                <th className="px-3 py-2">TOC</th>
                                                                                <th className="px-3 py-2">Vehículo / Referencia</th>
                                                                                <th className="px-3 py-2">Nivel</th>
                                                                                <th className="px-3 py-2">Molde</th>
                                                                                <th className="px-3 py-2">Disp. Molde</th>
                                                                                <th className="px-3 py-2">SetÁrea m²</th>
                                                                            </tr>
                                                                        </thead>
                                                                        <tbody>
                                                                            {Object.entries(c.posiciones).map(([pos, pieza], idx) => (
                                                                                <tr key={pos} className={`border-t ${idx % 2 === 0 ? 'bg-white' : 'bg-slate-50'} ${!pieza ? 'opacity-40' : ''}`}>
                                                                                    <td className="px-3 py-1.5 font-bold text-blue-700">{pos}</td>
                                                                                    {pieza ? (
                                                                                        <>
                                                                                            <td className="px-3 py-1.5 font-mono font-semibold">{pieza.orden}</td>
                                                                                            <td className="px-3 py-1.5">
                                                                                                <span className="bg-indigo-100 text-indigo-700 px-1.5 py-0.5 rounded text-[10px] font-bold">{pieza.tipo_pieza_cod}</span>
                                                                                                {pieza.es_compleja && (
                                                                                                    <span
                                                                                                        title={`Pieza compleja${pieza.cargue_tipo_compleja ? ` · ${pieza.cargue_tipo_compleja}` : ''}`}
                                                                                                        className="ml-1 bg-amber-100 text-amber-700 border border-amber-300 px-1 py-0.5 rounded text-[9px] font-bold tracking-wide cursor-default"
                                                                                                    >★ C</span>
                                                                                                )}
                                                                                            </td>
                                                                                            <td className="px-3 py-1.5">
                                                                                                <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold whitespace-nowrap shadow-sm min-w-[50px] inline-block text-center ${getTOCColorClass(pieza.color_toc)}`}>{pieza.color_toc}</span>
                                                                                            </td>
                                                                                            <td className="px-3 py-1.5" title={pieza.vehiculo}>{pieza.vehiculo}</td>
                                                                                            <td className="px-3 py-1.5">
                                                                                                <span className="bg-gray-100 text-gray-600 px-1.5 py-0.5 rounded text-[10px]">Nvl {pieza.nivel}</span>
                                                                                            </td>
                                                                                            <td className="px-3 py-1.5 text-gray-500">
                                                                                                {pieza.molde_curvado && pieza.molde_curvado !== 'N/A' ? (
                                                                                                    <span className="bg-purple-50 text-purple-700 px-1.5 py-0.5 rounded text-[10px] font-medium">
                                                                                                        {pieza.molde_curvado}
                                                                                                    </span>
                                                                                                ) : <span className="text-gray-300">—</span>}
                                                                                            </td>
                                                                                            <td className="px-3 py-1.5">
                                                                                                {pieza.molde_curvado && pieza.molde_curvado !== 'N/A' && (
                                                                                                    (() => {
                                                                                                        const inv = smartResult?.inventario_moldes?.[pieza.molde_curvado!];
                                                                                                        if (!inv) return null;
                                                                                                        const colorCls = inv.disponible === 0
                                                                                                            ? 'text-red-600 font-bold'
                                                                                                            : inv.disponible < inv.total
                                                                                                                ? 'text-amber-600 font-semibold'
                                                                                                                : 'text-green-600';
                                                                                                        return (
                                                                                                            <div className={`text-[11px] font-bold ${colorCls}`}>
                                                                                                                {inv.disponible}/{inv.total}
                                                                                                            </div>
                                                                                                        );
                                                                                                    })()
                                                                                                )}
                                                                                            </td>


                                                                                            <td className="px-3 py-1.5 font-mono">{pieza.set_area.toFixed(3)}</td>
                                                                                        </>
                                                                                    ) : (
                                                                                        <td colSpan={8} className="px-3 py-1.5 text-gray-400 italic">Posición vacía</td>
                                                                                    )}
                                                                                </tr>
                                                                            ))}
                                                                        </tbody>
                                                                    </table>
                                                                </div>
                                                            </div>
                                                        </td>
                                                    </tr>
                                                )}
                                            </React.Fragment>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    ))}

                    {/* Piezas no asignadas */}
                    {smartResult.piezas_no_asignadas.length > 0 && (
                        <div className="bg-white rounded-xl shadow-sm">
                            <div className="p-4 border-b flex items-center gap-2">
                                <AlertTriangle className="w-4 h-4 text-yellow-500" />
                                <h3 className="font-semibold text-gray-700">Piezas Sin Asignar ({filteredPiezasNoAsignadas.length}/{smartResult.piezas_no_asignadas.length})</h3>
                            </div>

                            {/* ── Barra de filtros Piezas Sin Asignar ── */}
                            <div className="flex flex-col xl:flex-row gap-3 justify-between bg-gray-50 px-4 py-3 border-b border-gray-100">
                                {/* Filtro por Hornos */}
                                <div className="flex flex-wrap gap-2 items-center">
                                    <span className="text-xs font-semibold text-gray-500 mr-1 flex items-center gap-1"><LayoutList className="w-3.5 h-3.5" /> Hornos:</span>
                                    {Object.keys(HORNO_COLORS).map(horno => {
                                        const isSelected = selectedHornosPiezas.includes(horno);
                                        const baseClasses = HORNO_COLORS[horno] || 'bg-gray-100 text-gray-700';
                                        const textClass = baseClasses.split(' ').find(c => c.startsWith('text-')) || 'text-gray-700';
                                        const borderClass = textClass.replace('text-', 'border-');
                                        return (
                                            <button
                                                key={horno}
                                                onClick={() => setSelectedHornosPiezas(prev =>
                                                    prev.includes(horno) ? prev.filter(h => h !== horno) : [...prev, horno]
                                                )}
                                                className={`px-2.5 py-1 text-[10px] font-bold uppercase rounded-full border-2 transition-all duration-150 ${
                                                    isSelected
                                                        ? `${baseClasses} border-transparent shadow-sm scale-110`
                                                        : `bg-white ${textClass} ${borderClass} opacity-70 hover:opacity-100`
                                                }`}
                                            >{horno}</button>
                                        );
                                    })}
                                    {selectedHornosPiezas.length > 0 && (
                                        <button onClick={() => setSelectedHornosPiezas([])}
                                            className="ml-1 text-[10px] font-medium text-gray-400 hover:text-red-500 flex items-center gap-1">
                                            <XCircle className="w-3 h-3" /> Limpiar
                                        </button>
                                    )}
                                </div>

                                {/* Buscador por Atributo */}
                                <div className="flex items-center gap-2 relative" ref={dropdownPiezasRef}>
                                    <select
                                        value={filterAttrPiezas}
                                        onChange={e => { setFilterAttrPiezas(e.target.value); setFilterSearchPiezas(''); }}
                                        className="text-xs border-gray-300 rounded-lg shadow-sm py-1.5 pl-2 pr-6 bg-white font-medium text-gray-700 cursor-pointer"
                                    >
                                        <option value="vehiculo">Vehículo</option>
                                        <option value="orden">Nº Orden</option>
                                        <option value="molde">Molde</option>
                                        <option value="tipo_pieza">Tipo Pieza</option>
                                        <option value="nivel">Nivel AGP</option>
                                    </select>
                                    <div className="relative w-52">
                                        <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-400" />
                                        <input
                                            type="text"
                                            placeholder={`Buscar ${filterAttrPiezas}...`}
                                            className="w-full pl-7 pr-7 py-1.5 text-xs border-gray-300 rounded-lg shadow-sm outline-none focus:border-blue-400"
                                            value={filterSearchPiezas}
                                            onChange={e => { setFilterSearchPiezas(e.target.value); setIsDropdownPiezasOpen(true); }}
                                            onFocus={() => setIsDropdownPiezasOpen(true)}
                                        />
                                        {filterSearchPiezas && (
                                            <button onClick={() => { setFilterSearchPiezas(''); setIsDropdownPiezasOpen(false); }}
                                                className="absolute right-2 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-400 hover:text-red-500">
                                                <XCircle className="w-full h-full" />
                                            </button>
                                        )}
                                    </div>
                                    {isDropdownPiezasOpen && currentOptionsPiezas.length > 0 && (
                                        <div className="absolute top-full left-[104px] right-0 mt-1 bg-white border border-gray-200 rounded-lg shadow-lg z-50 max-h-52 overflow-y-auto">
                                            {filteredOptionsPiezas.length === 0 ? (
                                                <div className="px-3 py-2 text-xs text-gray-400">Sin coincidencias</div>
                                            ) : filteredOptionsPiezas.map((opt, idx) => (
                                                <button key={idx}
                                                    className="w-full text-left px-3 py-1.5 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700"
                                                    onClick={() => { setFilterSearchPiezas(opt); setIsDropdownPiezasOpen(false); }}
                                                >{opt}</button>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            </div>

                            <div className="overflow-auto max-h-64">
                                <table className="w-full text-xs">
                                    <thead className="bg-gray-50 sticky top-0 z-10 shadow-sm border-b border-gray-100">
                                        <tr className="text-left text-gray-500 uppercase">
                                            <th className="px-4 py-2">Orden</th>
                                            <th className="px-4 py-2">TOC</th>
                                            <th className="px-4 py-2">Vehículo</th>
                                            <th className="px-4 py-2">Tipo</th>
                                            <th className="px-4 py-2">Nivel</th>
                                            <th className="px-4 py-2">Molde</th>
                                            <th className="px-4 py-2">Composición</th>
                                            <th className="px-4 py-2">Hornos</th>
                                            <th className="px-4 py-2 border-l border-gray-100 min-w-[200px]">Motivo</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {filteredPiezasNoAsignadas.slice(0, 100).map((p, i) => (
                                            <tr key={i} className="border-b border-gray-50 hover:bg-gray-50/80 transition">
                                                <td className="px-4 py-2 font-mono font-medium">{p.orden}</td>
                                                <td className="px-4 py-2">
                                                    <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold whitespace-nowrap shadow-sm min-w-[50px] inline-block text-center ${getTOCColorClass(p.color_toc)}`}>{p.color_toc}</span>
                                                </td>
                                                <td className="px-4 py-2 max-w-[150px] truncate text-gray-700" title={p.vehiculo}>{p.vehiculo}</td>
                                                <td className="px-4 py-2 text-gray-600">{p.tipo}</td>
                                                <td className="px-4 py-2 text-gray-600 font-medium text-center">{p.nivel}</td>
                                                <td className="px-4 py-2 text-gray-500" title={p.molde_curvado || ''}>
                                                    {p.molde_curvado && p.molde_curvado !== 'N/A'
                                                        ? <span className="bg-purple-50 text-purple-700 px-1.5 py-0.5 rounded text-[10px] font-medium">{p.molde_curvado}</span>
                                                        : <span className="text-gray-300">—</span>}
                                                </td>
                                                <td className="px-4 py-2 text-gray-500">{p.composicion}</td>
                                                <td className="px-4 py-2">
                                                    <span className="text-[10px] text-gray-500 max-w-[120px] truncate inline-block" title={(p.hornos_validos || []).join(', ')}>
                                                        {(p.hornos_validos || []).length > 0 ? (p.hornos_validos || []).join(', ') : 'Ninguno'}
                                                    </span>
                                                </td>
                                                <td className="px-4 py-2 border-l border-gray-50">
                                                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold flex items-center gap-1 w-max
                                                        ${p.motivo?.includes("composición") ? "bg-red-50 text-red-700 border border-red-100" :
                                                            p.motivo?.includes("forma") ? "bg-orange-50 text-orange-700 border border-orange-100" :
                                                                "bg-yellow-50 text-yellow-700 border border-yellow-100"}`}>
                                                        {p.motivo}
                                                    </span>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                                {filteredPiezasNoAsignadas.length > 100 && (
                                    <p className="text-center text-xs text-gray-400 py-3 font-medium bg-gray-50 sticky bottom-0 border-t">
                                        Mostrando 100 de {filteredPiezasNoAsignadas.length} piezas sin asignar
                                    </p>
                                )}
                            </div>
                        </div>
                    )}

                    {/* ─── Historial de Rechazos ───────────────────────────── */}
                    {rejectLog.length > 0 && (
                        <div className="bg-white rounded-xl shadow-sm border border-red-100">
                            <button
                                onClick={() => setShowRejectLog(v => !v)}
                                className="w-full p-4 flex items-center justify-between text-left hover:bg-red-50 transition rounded-xl"
                            >
                                <span className="flex items-center gap-2 font-semibold text-red-700">
                                    <XCircle className="w-4 h-4" />
                                    Historial de Rechazos ({rejectLog.length})
                                </span>
                                {showRejectLog ? <ChevronDown className="w-4 h-4 text-gray-400" /> : <ChevronRight className="w-4 h-4 text-gray-400" />}
                            </button>
                            {showRejectLog && (
                                <div className="px-4 pb-4 space-y-3">
                                    {rejectLog.map((entry, idx) => (
                                        <div key={idx} className="border border-red-100 rounded-lg p-3 bg-red-50 text-xs">
                                            <div className="flex items-center gap-3 mb-2">
                                                <span className="font-bold text-red-700">Carro #{entry.carro_id}</span>
                                                <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${entry.tipo_rechazo === 'TOTAL' ? 'bg-red-200 text-red-800' : 'bg-orange-100 text-orange-700'}`}>{entry.tipo_rechazo}</span>
                                                <span className="text-gray-500">{entry.horno?.toUpperCase()} &middot; Cargue {entry.id_cargue}</span>
                                                <span className="ml-auto text-gray-400">{new Date(entry.timestamp).toLocaleTimeString()}</span>
                                            </div>
                                            {entry.comentario_general && (
                                                <p className="text-gray-700 mb-1">📝 {entry.comentario_general}</p>
                                            )}
                                            {entry.piezas_rechazadas?.length > 0 && (
                                                <ul className="mt-1 space-y-0.5">
                                                    {entry.piezas_rechazadas.map((p, j) => (
                                                        <li key={j} className="text-gray-600">
                                                            → <span className="font-mono font-semibold">{p.orden}</span>
                                                            {p.motivo && <span className="text-gray-500"> – {p.motivo}</span>}
                                                        </li>
                                                    ))}
                                                </ul>
                                            )}
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}
                </>
            )
            }

            {/* ─── Modal confirmación habilitación ───────────────────────── */}
            {
                enableConfirm && (
                    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
                        <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md flex flex-col">
                            {/* Header */}
                            <div className="p-5 border-b flex items-center gap-3">
                                <div className="p-2 bg-green-50 rounded-full">
                                    <CheckCircle className="w-6 h-6 text-green-500" />
                                </div>
                                <div>
                                    <h3 className="font-bold text-lg text-gray-800">¿Habilitar pieza?</h3>
                                    <p className="text-sm text-gray-500">Esta acción re-incluirá la pieza en el armado de cargues.</p>
                                </div>
                            </div>
                            {/* Body */}
                            <div className="p-5 space-y-3">
                                <p className="text-sm text-gray-700">
                                    ¿Está seguro que quiere incluir nuevamente esta pieza a <strong>piezas efectivas</strong>?
                                </p>
                                <div className="bg-green-50 border border-green-100 rounded-lg p-3 text-xs space-y-1">
                                    <div className="flex gap-2">
                                        <span className="text-gray-500 w-20">Orden:</span>
                                        <span className="font-mono font-bold text-gray-800">{enableConfirm.orden}</span>
                                    </div>
                                    <div className="flex gap-2">
                                        <span className="text-gray-500 w-20">Vehículo:</span>
                                        <span className="text-gray-700">{enableConfirm.vehiculo || '—'}</span>
                                    </div>
                                    <div className="flex gap-2">
                                        <span className="text-gray-500 w-20">Tipo:</span>
                                        <span className="text-gray-700">{enableConfirm.tipo_pieza || '—'}</span>
                                    </div>
                                    {(enableConfirm.motivo_pieza || enableConfirm.comentario_general) && (
                                        <div className="flex gap-2">
                                            <span className="text-gray-500 w-20">Motivo:</span>
                                            <span className="text-red-600 italic">{enableConfirm.motivo_pieza || enableConfirm.comentario_general}</span>
                                        </div>
                                    )}
                                </div>
                                <p className="text-xs text-gray-400">
                                    El sistema recalculará los cargues incluyendo esta pieza y se registrará el evento en el histórico.
                                </p>
                            </div>
                            {/* Footer */}
                            <div className="p-4 border-t bg-gray-50 rounded-b-2xl flex items-center justify-end gap-3">
                                <button
                                    onClick={() => setEnableConfirm(null)}
                                    disabled={enableLoading}
                                    className="px-5 py-2 text-sm font-semibold text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-100 transition disabled:opacity-50"
                                >
                                    No
                                </button>
                                <button
                                    onClick={handleEnablePieza}
                                    disabled={enableLoading}
                                    className="flex items-center gap-2 px-5 py-2 text-sm font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg transition shadow-sm disabled:opacity-60"
                                >
                                    {enableLoading ? (
                                        <>
                                            <div className="animate-spin rounded-full h-4 w-4 border-t-2 border-b-2 border-white" />
                                            Recalculando...
                                        </>
                                    ) : (
                                        <>
                                            <CheckCircle className="w-4 h-4" />
                                            Sí, incluir
                                        </>
                                    )}
                                </button>
                            </div>
                        </div>
                    </div>
                )
            }

            {/* ─── Modal de Rechazo ──────────────────────────────────────── */}
            {
                rejectModal && (
                    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
                        <div className="bg-white rounded-2xl shadow-2xl w-full max-w-5xl h-[85vh] flex flex-col overflow-hidden">
                            {/* Header */}
                            <div className="px-6 py-4 border-b flex items-center justify-between shrink-0 bg-white">
                                <div>
                                    <h3 className="font-bold text-xl text-gray-800 flex items-center gap-2">
                                        <XCircle className="w-6 h-6 text-red-500" />
                                        Rechazar Cargue #{rejectModal.cargue.carro_id}
                                    </h3>
                                    <p className="text-sm text-gray-500 mt-1">
                                        {rejectModal.cargue.nombre} · Horno <span className="font-semibold text-gray-700">{rejectModal.cargue.horno?.toUpperCase()}</span>
                                    </p>
                                </div>
                                <button onClick={() => setRejectModal(null)} className="text-gray-400 hover:text-gray-700 transition p-2 rounded-full hover:bg-gray-100">
                                    <XCircle className="w-6 h-6" />
                                </button>
                            </div>

                            {/* Split Layout Body */}
                            <div className="flex-1 flex overflow-hidden">
                                
                                {/* 📱 LEFT COLUMN: Visual Context (60%) */}
                                <div className="w-[55%] bg-slate-50 border-r border-gray-200 flex flex-col">
                                    <div className="px-6 py-4 border-b border-gray-200 bg-slate-100/50">
                                        <h4 className="text-xs font-bold text-gray-500 uppercase tracking-wider flex items-center gap-2">
                                            <LayoutList className="w-4 h-4" />
                                            Vista Visual del Cargue
                                        </h4>
                                    </div>
                                    <div className="flex-1 overflow-y-auto p-6">
                                        <div className="flex flex-col gap-6">
                                            {/* Imagen del Esquema */}
                                            <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm flex flex-col items-center">
                                                <p className="text-xs font-bold text-gray-500 uppercase mb-3 self-start">Esquema – Cargue {rejectModal.cargue.id_cargue}</p>
                                                <img
                                                    src={`/cargues_img/Cargue${rejectModal.cargue.id_cargue}_comp.jpg`}
                                                    alt={`Esquema Cargue ${rejectModal.cargue.id_cargue}`}
                                                    className="w-full max-h-64 rounded-lg object-contain bg-slate-50"
                                                    onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }}
                                                />
                                            </div>

                                            {/* Tabla de Órdenes */}
                                            <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
                                                <div className="bg-slate-50 px-4 py-3 border-b border-gray-200">
                                                    <p className="text-xs font-bold text-gray-500 uppercase">Órdenes de Producción</p>
                                                </div>
                                                <div className="overflow-x-auto">
                                                    <table className="w-full text-xs text-left">
                                                        <thead className="bg-slate-50/50">
                                                            <tr className="text-slate-500 font-semibold uppercase text-[10px] border-b border-gray-100">
                                                                <th className="px-3 py-2">Pos.</th>
                                                                <th className="px-3 py-2">Orden</th>
                                                                <th className="px-3 py-2">TOC</th>
                                                                <th className="px-3 py-2">Vehículo</th>
                                                                <th className="px-3 py-2">Molde</th>
                                                                <th className="px-3 py-2">Disp.</th>
                                                            </tr>
                                                        </thead>
                                                        <tbody className="divide-y divide-gray-100">
                                                            {Object.entries(rejectModal.cargue.posiciones).map(([pos, pieza]) => {
                                                                const isRejected = pieza ? rejectModal.piezasSeleccionadas[pieza.orden]?.checked : false;
                                                                return (
                                                                    <tr key={pos} className={`${isRejected ? 'bg-red-50/30' : ''} ${!pieza ? 'opacity-40 bg-gray-50' : 'hover:bg-slate-50'} transition-colors`}>
                                                                        <td className={`px-3 py-2 font-bold ${isRejected ? 'text-red-600' : 'text-slate-600'}`}>{pos}</td>
                                                                        {pieza ? (
                                                                            <>
                                                                                <td className="px-3 py-2 font-mono font-semibold">{pieza.orden}</td>
                                                                                <td className="px-3 py-2">
                                                                                    <span className={`px-1.5 py-0.5 rounded text-[9px] uppercase font-bold tracking-wide ${getTOCColorClass(pieza.color_toc)}`}>{pieza.color_toc}</span>
                                                                                </td>
                                                                                <td className="px-3 py-2 max-w-[120px] truncate" title={pieza.vehiculo}>{pieza.vehiculo}</td>
                                                                                <td className="px-3 py-2" title={pieza.molde_curvado || ''}>{pieza.molde_curvado || 'N/A'}</td>
                                                                                <td className="px-3 py-2">
                                                                                    {(() => {
                                                                                        if (!pieza.molde_curvado || pieza.molde_curvado === 'N/A') return <span className="text-slate-300">—</span>;
                                                                                        const inv = smartResult?.inventario_moldes?.[pieza.molde_curvado];
                                                                                        if (!inv) return <span className="text-slate-400">-</span>;
                                                                                        const colorCls = inv.disponible <= 0 
                                                                                            ? 'text-red-500' 
                                                                                            : inv.disponible <= 5 
                                                                                                ? 'text-amber-500' 
                                                                                                : 'text-emerald-500';
                                                                                        return (
                                                                                            <span className={`font-bold ${colorCls}`}>
                                                                                                {inv.disponible > 9000 ? '-' : `${inv.disponible}/${inv.total}`}
                                                                                            </span>
                                                                                        );
                                                                                    })()}
                                                                                </td>
                                                                            </>
                                                                        ) : (
                                                                            <td colSpan={5} className="px-3 py-2 text-slate-400 italic">Posición Vacía</td>
                                                                        )}
                                                                    </tr>
                                                                );
                                                            })}
                                                        </tbody>
                                                    </table>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                </div>

                                {/* ✍️ RIGHT COLUMN: Action Form (45%) */}
                                <div className="w-[45%] flex flex-col bg-white">
                                    <div className="flex-1 overflow-y-auto p-6 space-y-8">
                                        
                                        {/* Step 1: Piece Selection */}
                                        <div className="space-y-4">
                                            <div>
                                                <h4 className="text-sm font-bold text-gray-800 flex items-center gap-2">
                                                    <span className="w-5 h-5 rounded-full bg-slate-800 text-white flex items-center justify-center text-xs shadow-sm">1</span>
                                                    Selección de Piezas
                                                </h4>
                                                <p className="text-xs text-slate-500 mt-1 ml-7">Seleccione si solo quiere rechazar una o varias piezas del cargue, si es el cargue completo deje la selección en blanco.</p>
                                            </div>
                                            
                                            <div className="ml-7 space-y-2.5">
                                                {Object.entries(rejectModal.cargue.posiciones).map(([pos, pieza]) => {
                                                    if (!pieza) return null
                                                    const sel = rejectModal.piezasSeleccionadas[pieza.orden]
                                                    return (
                                                        <label 
                                                            key={pos} 
                                                            className={`flex items-start gap-3 p-3 rounded-xl border transition-all cursor-pointer ${sel?.checked ? 'border-red-400 bg-red-50/50 ring-1 ring-red-200' : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'}`}
                                                        >
                                                            <input
                                                                type="checkbox"
                                                                checked={sel?.checked || false}
                                                                onChange={e => setRejectModal(prev => {
                                                                    if (!prev) return prev
                                                                    return {
                                                                        ...prev,
                                                                        piezasSeleccionadas: {
                                                                            ...prev.piezasSeleccionadas,
                                                                            [pieza.orden]: { ...sel, checked: e.target.checked }
                                                                        }
                                                                    }
                                                                })}
                                                                className="mt-1 w-4 h-4 rounded border-gray-300 text-red-500 focus:ring-red-500 transition-all cursor-pointer accent-red-500"
                                                            />
                                                            <div className="flex-1">
                                                                <div className="flex justify-between items-center">
                                                                    <span className="font-bold text-sm text-gray-800">Posición {pos}</span>
                                                                    <span className="text-xs font-mono font-medium text-gray-500">Ord: {pieza.orden}</span>
                                                                </div>
                                                                
                                                                {/* Optional inline reason when checked */}
                                                                <div className={`overflow-hidden transition-all duration-300 ${sel?.checked ? 'max-h-20 mt-2 opacity-100' : 'max-h-0 opacity-0'}`}>
                                                                    <input
                                                                        type="text"
                                                                        value={sel?.motivo || ''}
                                                                        onChange={e => setRejectModal(prev => {
                                                                            if (!prev) return prev
                                                                            return {
                                                                                ...prev,
                                                                                piezasSeleccionadas: {
                                                                                    ...prev.piezasSeleccionadas,
                                                                                    [pieza.orden]: { ...sel, motivo: e.target.value }
                                                                                }
                                                                            }
                                                                        })}
                                                                        placeholder="Motivo (opcional)..."
                                                                        className="w-full text-xs px-2.5 py-1.5 border border-red-200 rounded-md focus:outline-none focus:border-red-400 focus:ring-1 focus:ring-red-300 bg-white shadow-sm"
                                                                        onClick={e => e.stopPropagation()}
                                                                    />
                                                                </div>
                                                            </div>
                                                        </label>
                                                    )
                                                })}
                                            </div>
                                        </div>

                                        <div className="h-px bg-slate-100 w-full ml-7" />

                                        {/* Step 2: Category Selector */}
                                        <div className="space-y-4">
                                            <div>
                                                <h4 className="text-sm font-bold text-gray-800 flex items-center gap-2">
                                                    <span className="w-5 h-5 rounded-full bg-slate-800 text-white flex items-center justify-center text-xs shadow-sm">2</span>
                                                    Categoría Principal <span className="text-red-500">*</span>
                                                </h4>
                                                <p className="text-xs text-slate-500 mt-1 ml-7">Las opciones cambian según si el rechazo es total o parcial.</p>
                                            </div>

                                            <div className="ml-7">
                                                {(() => {
                                                    const hayPiezasMarcadas = Object.values(rejectModal.piezasSeleccionadas).some(v => v.checked)
                                                    const esParcial = hayPiezasMarcadas
                                                    const opcionesTotal = [
                                                        { value: 'HORNO_INCORRECTO', label: 'Horno incorrecto', desc: 'El cargue es válido pero no en este horno' },
                                                        { value: 'PIEZAS_INCOMPATIBLES', label: 'Piezas incompatibles', desc: 'Dureza, espesor o nivel erróneos' },
                                                        { value: 'TIPO_CARGUE_INCORRECTO', label: 'Tipo cargue erróneo', desc: 'La plantilla/estructura no aplica' },
                                                        { value: 'PRIORIDAD_INCORRECTA', label: 'Prioridad incorrecta', desc: 'Hay otras piezas más urgentes' },
                                                        { value: 'OTRO', label: 'Otro', desc: 'Describe en el comentario' },
                                                    ]
                                                    const opcionesParcial = [
                                                        { value: 'MOLDE_NO_DISPONIBLE', label: 'Molde no disponible', desc: 'Falta molde, en uso o dañado' },
                                                        { value: 'POSICION_INCORRECTA', label: 'Posición incorrecta', desc: 'Pieza válida, pero mala posición' },
                                                        { value: 'PIEZA_FUERA_DE_ESTADO', label: 'Fuera de estado', desc: 'Ya procesada o no debería estar aquí' },
                                                        { value: 'DEFECTO_PIEZA', label: 'Defecto en pieza', desc: 'Problema físico en planta' },
                                                        { value: 'OTRO', label: 'Otro', desc: 'Describe en el comentario' },
                                                    ]
                                                    const opciones = esParcial ? opcionesParcial : opcionesTotal
                                                    
                                                    return (
                                                        <div className="grid grid-cols-1 gap-2">
                                                            {opciones.map(op => (
                                                                <label key={op.value} className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${categoriaRechazo === op.value ? 'border-red-500 ring-1 ring-red-200 bg-red-50/30' : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'}`}>
                                                                    <div className="mt-0.5 relative flex items-center justify-center">
                                                                        <input
                                                                            type="radio"
                                                                            name="categoria_rechazo"
                                                                            value={op.value}
                                                                            checked={categoriaRechazo === op.value}
                                                                            onChange={() => setCategoriaRechazo(op.value)}
                                                                            className="w-4 h-4 text-red-600 focus:ring-red-500 border-gray-300 cursor-pointer accent-red-600"
                                                                        />
                                                                    </div>
                                                                    <div className="flex-1">
                                                                        <span className={`block text-sm font-bold ${categoriaRechazo === op.value ? 'text-red-700' : 'text-gray-800'}`}>{op.label}</span>
                                                                        <span className="block text-xs text-slate-500 mt-0.5">{op.desc}</span>
                                                                    </div>
                                                                </label>
                                                            ))}
                                                        </div>
                                                    )
                                                })()}
                                            </div>
                                        </div>

                                        <div className="h-px bg-slate-100 w-full ml-7" />

                                        {/* Step 3: Global Comment */}
                                        <div className="space-y-3">
                                            <div>
                                                <h4 className="text-sm font-bold text-gray-800 flex items-center gap-2">
                                                    <span className="w-5 h-5 rounded-full bg-slate-800 text-white flex items-center justify-center text-xs shadow-sm">3</span>
                                                    Comentarios Adicionales
                                                    {categoriaRechazo === 'OTRO' && <span className="text-red-500 text-[10px] font-bold rounded bg-red-100 border border-red-200 px-1.5 py-0.5 ml-2">REQUERIDO</span>}
                                                </h4>
                                            </div>
                                            <div className="ml-7">
                                                <textarea
                                                    value={rejectModal.comentarioGeneral}
                                                    onChange={e => setRejectModal(prev => prev ? { ...prev, comentarioGeneral: e.target.value } : prev)}
                                                    rows={3}
                                                    placeholder={categoriaRechazo === 'OTRO'
                                                        ? 'Por favor, describe detalladamente el motivo del rechazo...'
                                                        : 'Detalles adicionales o contexto operativo (opcional)...'}
                                                    className={`w-full border rounded-xl px-4 py-3 text-sm resize-none focus:outline-none focus:ring-2 transition-all shadow-sm ${categoriaRechazo === 'OTRO' && !rejectModal.comentarioGeneral.trim() ? 'border-red-300 focus:border-red-400 focus:ring-red-200 bg-red-50/10' : 'border-gray-200 focus:border-blue-500 focus:ring-blue-100'}`}
                                                />
                                            </div>
                                        </div>

                                        {/* Error Alert */}
                                        {rejectError && (
                                            <div className="ml-7 bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3 shadow-sm">
                                                <XCircle className="w-5 h-5 text-red-500 mt-0.5 shrink-0" />
                                                <p className="text-xs text-red-700 font-medium leading-relaxed">{rejectError}</p>
                                            </div>
                                        )}
                                        
                                        {/* Validation helper message */}
                                        {!categoriaRechazo && (
                                            <div className="ml-7 px-3 py-2 bg-amber-50 rounded-lg border border-amber-200 flex items-center justify-center">
                                                <p className="text-xs text-amber-700 font-medium">👈 Selecciona una categoría para continuar.</p>
                                            </div>
                                        )}

                                    </div>

                                    {/* Action Footer */}
                                    <div className="p-5 border-t border-gray-200 bg-slate-50 flex items-center justify-between shrink-0 rounded-br-2xl">
                                        <button
                                            onClick={() => {
                                                setRejectModal(null)
                                                setCategoriaRechazo(null)
                                            }}
                                            disabled={rejectLoading}
                                            className="px-5 py-2.5 text-sm font-bold text-slate-600 hover:text-slate-900 transition disabled:opacity-50"
                                        >
                                            Cancelar
                                        </button>
                                        <button
                                            onClick={handleConfirmRechazo}
                                            disabled={rejectLoading || !categoriaRechazo || (categoriaRechazo === 'OTRO' && !rejectModal.comentarioGeneral.trim())}
                                            className="flex items-center gap-2 px-6 py-2.5 text-sm font-bold text-white bg-red-600 hover:bg-red-700 rounded-xl transition-all shadow-md active:shadow-sm disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:shadow-md disabled:bg-gray-400"
                                        >
                                            {rejectLoading ? (
                                                <>
                                                    <div className="animate-spin rounded-full h-4 w-4 border-2 border-white/30 border-t-white" />
                                                    Procesando...
                                                </>
                                            ) : (
                                                <>
                                                    Confirmar y Recalcular
                                                    <ChevronRight className="w-4 h-4" />
                                                </>
                                            )}
                                        </button>
                                    </div>
                                </div>

                            </div>
                        </div>
                    </div>
                )
            }

            {registroSelectedCargue && (
                <RegistroCargueModal
                    cargue={registroSelectedCargue}
                    inventarioMoldes={smartResult?.inventario_moldes}
                    operarios={operarios}
                    onClose={() => setRegistroSelectedCargue(null)}
                    onSuccess={handleRegistrationSuccess}
                />
            )}

            {showManualModal && (
                <ManualCargueModal
                    operarios={operarios}
                    onClose={() => setShowManualModal(false)}
                    onSuccess={handleManualSuccess}
                />
            )}
        </div>
    )
}

// ── Sub-componente compartido: Tabla Plana de Piezas con Visor de Layout ───────────────
function FlatPiezasTable({ data }: { data: CargueDetalle[] }) {
    const [layoutRef, setLayoutRef] = useState<{ cargue: CargueDetalle, highlightPieza: string } | null>(null)

    const flatPiezas = React.useMemo(() => {
        return data.flatMap(c => 
            c.piezas.map(p => ({
                ...p,
                _cargue: c
            }))
        )
    }, [data])

    return (
        <div className="border border-gray-100 rounded-xl overflow-hidden shadow-sm bg-white mt-1">
            <div className="overflow-x-auto max-h-[60vh]">
                <table className="w-full text-[11px] text-left">
                    <thead className="bg-gray-50 border-b border-gray-200 sticky top-0 shadow-sm z-10">
                        <tr className="text-gray-500 uppercase text-[9px] font-bold">
                            <th className="px-3 py-2">Horno</th>
                            <th className="px-3 py-2">Fecha/Hora</th>
                            <th className="px-3 py-2">Orden</th>
                            <th className="px-3 py-2">Vehículo</th>
                            <th className="px-3 py-2">Pieza</th>
                            <th className="px-3 py-2">Molde</th>
                            <th className="px-3 py-2">Niv.</th>
                            <th className="px-3 py-2">Set m²</th>
                            <th className="px-3 py-2">SAP</th>
                            <th className="px-3 py-2 text-center">Contexto</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                        {flatPiezas.map((p, i) => (
                            <tr key={`${p.orden}-${i}`} className="hover:bg-indigo-50/40 transition-colors">
                                <td className="px-3 py-2">
                                    <span className="font-bold text-gray-700">{p._cargue.horno.toUpperCase()}</span>
                                    <span className="block text-[8.5px] text-gray-400 font-medium truncate max-w-[80px]" title={p._cargue.operario_nombre}>
                                        {p._cargue.operario_nombre?.split(' ').slice(0, 2).join(' ')}
                                    </span>
                                </td>
                                <td className="px-3 py-2 text-gray-500">
                                    <span className="block">{p.hora || '—'}</span>
                                    {p._cargue.fecha_registro && <span className="text-[9px] text-gray-400 block">{new Date(p._cargue.fecha_registro).toLocaleDateString('es',{day:'2-digit',month:'2-digit'})}</span>}
                                </td>
                                <td className="px-3 py-2 font-mono text-indigo-700">{p.orden}</td>
                                <td className="px-3 py-2 max-w-[120px] truncate" title={p.vehiculo}>{p.vehiculo || '—'}</td>
                                <td className="px-3 py-2 max-w-[80px] truncate" title={p.pieza}>{p.pieza || '—'}</td>
                                <td className="px-3 py-2">{p.molde || '—'}</td>
                                <td className="px-3 py-2">
                                    <span className="bg-purple-50 text-purple-700 px-1.5 py-0.5 rounded font-bold">{p.nivel || '—'}</span>
                                </td>
                                <td className="px-3 py-2 font-semibold text-gray-600">{p.set_area?.toFixed(3)}</td>
                                <td className="px-3 py-2">
                                    <span className={`font-bold ${p.cargado_sap === 1 ? 'text-green-600' : 'text-amber-500'}`}>
                                        {p.cargado_sap === 1 ? '✓' : '—'}
                                    </span>
                                </td>
                                <td className="px-3 py-2 text-center">
                                    <button 
                                        onClick={() => setLayoutRef({ cargue: p._cargue, highlightPieza: p.orden })}
                                        className="inline-flex items-center justify-center p-1.5 bg-indigo-50 hover:bg-indigo-100 border border-indigo-100 rounded text-indigo-600 transition"
                                        title="Ver Layout y Compañeras"
                                    >
                                        🖼️ Ver
                                    </button>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
                {flatPiezas.length === 0 && (
                    <div className="py-8 text-center text-gray-400 text-xs italic">
                        No hay piezas para mostrar.
                    </div>
                )}
            </div>

            {/* Modal de Layout Contextual */}
            {layoutRef && (
                <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4">
                    <div className="bg-white rounded-xl shadow-2xl w-full max-w-sm max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                        <div className="p-3 border-b bg-slate-50 flex items-center justify-between">
                            <h3 className="font-bold text-slate-800 text-sm flex items-center gap-2">
                                🖼️ Contexto del Cargue
                                <span className="bg-white border rounded px-1.5 text-xs font-monotext-gray-600">
                                    {layoutRef.cargue.tipo_cargue || layoutRef.cargue.cargue_unico.slice(0, 8)}
                                </span>
                            </h3>
                            <button onClick={() => setLayoutRef(null)} className="text-gray-400 hover:text-red-500 p-1 rounded-full hover:bg-gray-200 transition">
                                <XCircle className="w-5 h-5" />
                            </button>
                        </div>
                        <div className="p-4 overflow-y-auto space-y-4 bg-slate-50/50">
                            {/* Imagen */}
                            {parseInt((layoutRef.cargue.tipo_cargue || '').replace(/\D/g, ''), 10) ? (
                                <img
                                    src={`/cargues_img/Cargue${parseInt((layoutRef.cargue.tipo_cargue || '').replace(/\D/g, ''), 10)}_comp.jpg`}
                                    alt="Layout del Cargue"
                                    className="w-full max-w-[220px] mx-auto rounded-lg shadow-sm border border-gray-200 bg-white object-contain"
                                    onError={e => { (e.target as HTMLImageElement).style.display = 'none' }}
                                />
                            ) : null}
                            <div className="text-xs text-center text-gray-500 mb-1">
                                <span className="font-bold uppercase text-indigo-700 bg-indigo-50 px-2 rounded-full">{layoutRef.cargue.horno}</span> · Operación por <span className="font-medium text-gray-700 truncate max-w-[120px] inline-flex align-bottom">{(layoutRef.cargue.operario_nombre||'').split(' ').slice(0,2).join(' ')}</span>
                            </div>
                            
                            {/* Lista de compañeras */}
                            <div className="border rounded-lg overflow-hidden line-clamp-none bg-white shadow-sm">
                                <table className="w-full text-xs text-left">
                                    <thead className="bg-slate-100 border-b border-gray-200">
                                        <tr className="text-slate-500 uppercase font-bold text-[9px] tracking-wider">
                                            <th className="px-3 py-2">Pos</th>
                                            <th className="px-3 py-2">OP (Orden)</th>
                                            <th className="px-3 py-2">Pieza</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-gray-100">
                                        {layoutRef.cargue.piezas.map((cp, idx) => {
                                            const isSelected = cp.orden === layoutRef.highlightPieza;
                                            return (
                                                <tr key={idx} className={isSelected ? 'bg-indigo-50 border-l-4 border-indigo-500' : 'bg-white border-l-4 border-transparent'}>
                                                    <td className={`px-3 py-2 font-bold ${isSelected ? 'text-indigo-600' : 'text-slate-400'}`}>{cp.posicion}</td>
                                                    <td className={`px-3 py-2 font-mono ${isSelected ? 'text-indigo-800 font-bold' : 'text-slate-700'}`}>{cp.orden} {isSelected && <span className="ml-1 text-[8px] uppercase tracking-wider bg-indigo-500 text-white px-1 py-0.5 rounded">Tú</span>}</td>
                                                    <td className="px-3 py-2 text-[10px] text-slate-600 truncate max-w-[120px]" title={cp.pieza}>{cp.pieza}</td>
                                                </tr>
                                            )
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}

// ============================================================

export default function Buffer() {
    const [data, setData] = useState<BufferData | null>(null)
    const [loading, setLoading] = useState(true)
    const [searchTerm, setSearchTerm] = useState('')
    const [activeTab, setActiveTab] = useState<'status' | 'smart'>('status')
    
    // Shift Metrics State
    const [shiftMetrics, setShiftMetrics] = useState<ShiftMetric[]>([])
    const [shiftMetricsLoading, setShiftMetricsLoading] = useState(false)

    // Producción últimos días
    const [produccionDias, setProduccionDias] = useState<ProduccionDia[]>([])
    const [produccionDiasLoading, setProduccionDiasLoading] = useState(false)

    // Modal detalle de turno (Unificado usando historicalOpen)

    // Modal histórico
    const [historicalOpen, setHistoricalOpen] = useState(false)
    const [historicalFilters, setHistoricalFilters] = useState<HistorialFilters>({
        fechaInicio: new Date().toISOString().slice(0, 10),
        fechaFin: new Date().toISOString().slice(0, 10),
        turno: '', horno: '', orden: '', vehiculo: ''
    })
    const [historicalData, setHistoricalData] = useState<CargueDetalle[]>([])
    const [historicalLoading, setHistoricalLoading] = useState(false)

    const fetchShiftMetrics = async () => {
        setShiftMetricsLoading(true)
        try {
            const response = await api.get('/buffer/smart/shift-metrics')
            setShiftMetrics(response.data)
        } catch (error) {
            console.error('Error fetching shift metrics:', error)
        } finally {
            setShiftMetricsLoading(false)
        }
    }

    const fetchProduccionDias = async () => {
        setProduccionDiasLoading(true)
        try {
            const response = await api.get('/buffer/smart/produccion-dias?n_dias=3')
            setProduccionDias(response.data)
        } catch (error) {
            console.error('Error fetching produccion dias:', error)
        } finally {
            setProduccionDiasLoading(false)
        }
    }

    const openShiftDetail = async (sm: ShiftMetric) => {
        const d_inicio = sm.inicio.slice(0, 10)
        const d_fin = sm.fin.slice(0, 10)
        
        setHistoricalFilters(f => ({
             ...f,
             fechaInicio: d_inicio,
             fechaFin: d_fin,
             turno: sm.turno,
             horno: '', orden: '', vehiculo: ''
        }))
        setHistoricalOpen(true)
        setHistoricalLoading(true)
        setHistoricalData([])
        
        try {
            const response = await api.get(
                `/buffer/smart/shift-detail?inicio=${sm.inicio}&fin=${sm.fin}`
            )
            setHistoricalData(response.data)
        } catch (error) {
            console.error('Error fetching shift detail:', error)
        } finally {
            setHistoricalLoading(false)
        }
    }

    const fetchHistorial = async () => {
        setHistoricalLoading(true)
        setHistoricalData([])
        try {
            const body: any = {
                fecha_inicio: historicalFilters.fechaInicio,
                fecha_fin: historicalFilters.fechaFin,
            }
            if (historicalFilters.turno) body.turno = historicalFilters.turno
            if (historicalFilters.horno) body.horno = historicalFilters.horno
            if (historicalFilters.orden) body.orden = historicalFilters.orden
            if (historicalFilters.vehiculo) body.vehiculo = historicalFilters.vehiculo
            const response = await api.post('/buffer/smart/historial-cargues', body)
            setHistoricalData(response.data)
        } catch (error) {
            console.error('Error fetching historial:', error)
        } finally {
            setHistoricalLoading(false)
        }
    }

    const fetchData = async () => {
        setLoading(true)
        try {
            const response = await api.get('/buffer/analysis')
            setData(response.data)
        } catch (error) {
            console.error('Error fetching buffer data:', error)
            alert('Error al cargar datos del buffer')
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        fetchData()
        fetchShiftMetrics()
        fetchProduccionDias()
    }, [])

    // Filter table data
    const filteredData = data?.table_data.filter(row =>
        Object.values(row).some(val =>
            String(val).toLowerCase().includes(searchTerm.toLowerCase())
        )
    ) || []

    const TOC_COLORS: Record<string, string> = {
        'Rojo': '#ef4444',
        'Amarillo': '#eab308',
        'Verde': '#22c55e',
        'Azul': '#3b82f6',
        'Cian': '#06b6d4',
        'X5': '#6366f1',
        'Gris': '#9ca3af'
    }

    const [smartLoading, setSmartLoading] = useState(false)
    const [smartResult, setSmartResult] = useState<SmartResult | null>(null)
    const [smartError, setSmartError] = useState<string | null>(null)
    const [expandedCargue, setExpandedCargue] = useState<number | null>(null)
    const [rejectModal, setRejectModal] = useState<RejectionState | null>(null)
    const [rejectLoading, setRejectLoading] = useState(false)
    const [rejectError, setRejectError] = useState<string | null>(null)
    const [rejectLog, setRejectLog] = useState<LogRechazoEntry[]>([])
    const [showRejectLog, setShowRejectLog] = useState(false)
    const [enableConfirm, setEnableConfirm] = useState<PiezaExcluida | null>(null)
    const [enableLoading, setEnableLoading] = useState(false)
    const [categoriaRechazo, setCategoriaRechazo] = useState<string | null>(null)
    const [isMoldsModalOpen, setIsMoldsModalOpen] = useState(false)

    // ── Auto-refresh: ejecuta el buffer cada hora en el minuto :20 ──────────
    const [nextAutoRun, setNextAutoRun] = useState<Date | null>(null)
    const [countdown, setCountdown] = useState('')
    const autoRunRef = React.useRef<ReturnType<typeof setTimeout> | null>(null)
    // Ref para siempre tener la versión más reciente de runSmartBufferSilently sin stale closure
    const silentRunRef = React.useRef<() => void>(() => {})

    // Calcula la fecha del próximo HH:20:00
    const getNextScheduledTime = () => {
        const now = new Date()
        const next = new Date(now)
        next.setSeconds(0, 0)
        next.setMinutes(20)
        if (next <= now) next.setHours(next.getHours() + 1)
        return next
    }

    // Programa la ejecución en cascade (evita drift de setInterval)
    const scheduleNext = React.useCallback((runFn: () => void) => {
        const target = getNextScheduledTime()
        setNextAutoRun(target)
        const delay = target.getTime() - Date.now()
        autoRunRef.current = setTimeout(() => {
            runFn()
            scheduleNext(runFn)   // re-programa para la próxima hora
        }, delay)
    }, [])

    // Lanzar programación al montar; limpiar al desmontar
    useEffect(() => {
        scheduleNext(() => silentRunRef.current())
        return () => { if (autoRunRef.current) clearTimeout(autoRunRef.current) }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [])

    // Countdown visible: actualiza cada 30 segundos
    useEffect(() => {
        const tick = () => {
            if (!nextAutoRun) { setCountdown(''); return }
            const diff = Math.max(0, Math.round((nextAutoRun.getTime() - Date.now()) / 1000))
            const h = Math.floor(diff / 3600)
            const m = Math.floor((diff % 3600) / 60)
            const s = diff % 60
            if (h > 0) setCountdown(`${h}h ${m}m`)
            else if (m > 0) setCountdown(`${m}m ${s}s`)
            else setCountdown(`${s}s`)
        }
        tick()
        const interval = setInterval(tick, 10000)
        return () => clearInterval(interval)
    }, [nextAutoRun])

    const runSmartBufferSilently = async () => {
        // Regeneración silenciosa: actualiza resultados en fondo sin borrar lo visible ni afectar modales abiertos
        try {
            const response = await api.post('/buffer/smart/run', {}, { timeout: 180000 })
            setSmartResult(response.data)
            setRejectLog(response.data.log_rechazos || [])
        } catch (error: any) {
            const msg = error.response?.data?.detail || error.message || 'Error desconocido'
            setSmartError(msg)
        }
    }
    // Mantener el ref actualizado con el closure más reciente (evita stale closure en el scheduler)
    silentRunRef.current = runSmartBufferSilently

    const runSmartBuffer = async () => {
        setSmartLoading(true)
        setSmartError(null)
        setSmartResult(null)
        try {
            const response = await api.post('/buffer/smart/run', {}, { timeout: 180000 })
            setSmartResult(response.data)
            setRejectLog(response.data.log_rechazos || [])
        } catch (error: any) {
            const msg = error.response?.data?.detail || error.message || 'Error desconocido'
            setSmartError(msg)
        } finally {
            setSmartLoading(false)
        }
    }

    const handleRecalcularSmart = async () => {
        setSmartLoading(true)
        setSmartError(null)
        try {
            await api.post('/buffer/smart/reset')
            setRejectLog([])
            const response = await api.post('/buffer/smart/run', {}, { timeout: 180000 })
            setSmartResult(response.data)
            setRejectLog(response.data.log_rechazos || [])
        } catch (error: any) {
            const msg = error.response?.data?.detail || error.message || 'Error desconocido'
            setSmartError(msg)
        } finally {
            setSmartLoading(false)
        }
    }

    const handleConfirmRechazo = async () => {
        if (!rejectModal) return
        setRejectLoading(true)
        setRejectError(null)
        try {
            const { cargue, comentarioGeneral, piezasSeleccionadas } = rejectModal
            const piezasRechazadas = Object.entries(piezasSeleccionadas)
                .filter(([, v]) => v.checked)
                .map(([orden, v]) => ({ orden, motivo: v.motivo }))

            const piezasCargue = Object.entries(cargue.posiciones)
                .filter(([, p]) => p !== null)
                .map(([, p]) => {
                    const pb = p!;
                    const realDisp = smartResult?.inventario_moldes?.[pb.molde_curvado || '']?.disponible ?? pb.molde_disponible;
                    return { ...pb, molde_disponible: realDisp };
                })

            const body = {
                carro_id: cargue.carro_id,
                id_cargue: cargue.id_cargue,
                horno: cargue.horno,
                comentario_general: comentarioGeneral,
                categoria_rechazo: categoriaRechazo,
                piezas_cargue: piezasCargue,
                piezas_rechazadas: piezasRechazadas,
            }
            const response = await api.post('/buffer/smart/reject', body, { timeout: 180000 })
            setSmartResult(response.data)
            setRejectLog(response.data.log_rechazos || [])
            setRejectModal(null)
            setCategoriaRechazo(null)
        } catch (error: any) {
            const msg = error.response?.data?.detail || error.message || 'Error desconocido'
            setRejectError(msg)
        } finally {
            setRejectLoading(false)
        }
    }

    const handleEnablePieza = async () => {
        if (!enableConfirm) return
        setEnableLoading(true)
        try {
            const response = await api.post('/buffer/smart/enable', { orden: enableConfirm.orden }, { timeout: 180000 })
            setSmartResult(response.data)
            setRejectLog(response.data.log_rechazos || [])
            setEnableConfirm(null)
        } catch (error: any) {
            const msg = error.response?.data?.detail || error.message || 'Error desconocido'
            alert(`Error al habilitar pieza: ${msg}`)
        } finally {
            setEnableLoading(false)
        }
    }

    if (!data && loading) return (
        <div className="h-full flex items-center justify-center">
            <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
        </div>
    )

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="flex justify-between items-center bg-white p-4 rounded-lg shadow-sm">
                <div>
                    <h1 className="text-2xl font-bold gradient-text">Buffer de Hornos</h1>
                    <p className="text-gray-500 text-sm">
                        Análisis de prioridades y carga de trabajo
                        {data && activeTab === 'status' && <span className="ml-2 text-xs bg-gray-100 text-gray-800 py-1 px-2 rounded-full">Actualizado: {new Date(data.generated_at).toLocaleTimeString()}</span>}
                    </p>
                </div>
                <div className="flex items-center gap-3">
                    {/* Tab Buttons */}
                    <div className="flex gap-2 bg-gray-100 p-1 rounded-lg">
                        <button
                            onClick={() => setActiveTab('status')}
                            className={`flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-all ${activeTab === 'status'
                                ? 'bg-blue-600 text-white shadow-sm'
                                : 'text-gray-600 hover:bg-gray-200'
                                }`}
                        >
                            Buffer Status
                        </button>
                        <button
                            onClick={() => setActiveTab('smart')}
                            className={`flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-all ${activeTab === 'smart'
                                ? 'bg-blue-600 text-white shadow-sm'
                                : 'text-gray-600 hover:bg-gray-200'
                                }`}
                        >
                            Buffer Smart
                        </button>
                    </div>

                    <div className="min-w-[140px] flex justify-end">
                        {activeTab === 'status' ? (
                            <button
                                onClick={fetchData}
                                disabled={loading}
                                className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition disabled:opacity-50 shadow-sm"
                            >
                                <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                                <span className="text-sm font-semibold">Refrescar Datos</span>
                            </button>
                        ) : (
                            <button
                                onClick={handleRecalcularSmart}
                                disabled={smartLoading}
                                className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition disabled:opacity-50 shadow-sm"
                            >
                                {smartLoading ? (
                                    <RefreshCw className="w-4 h-4 animate-spin" />
                                ) : (
                                    <Play className="w-4 h-4" />
                                )}
                                <span className="text-sm font-semibold">
                                    {smartLoading ? 'Calculando...' : (smartResult ? 'Recalcular' : 'Generar')}
                                </span>
                            </button>
                        )}
                    </div>
                </div>
            </div>

            {/* ── Shift Metrics + Últimos Días ───────────────────────────── */}
            <div className="bg-white rounded-xl shadow-sm p-3 border border-indigo-50">
                {/* Header */}
                <div className="flex items-center justify-between mb-2 pb-2 border-b border-gray-100">
                    <h3 className="text-sm font-bold text-indigo-900 flex items-center gap-1.5">
                        <Clock className="w-3.5 h-3.5 text-indigo-500" />
                        Set Área por Turno
                    </h3>
                    <div className="flex items-center gap-2">
                        <button
                            onClick={() => { setHistoricalFilters(f => ({ ...f, fechaInicio: new Date().toISOString().slice(0,10), fechaFin: new Date().toISOString().slice(0,10) })); setHistoricalOpen(true) }}
                            className="text-xs flex items-center gap-1 text-violet-600 hover:text-violet-800 font-semibold transition border border-violet-200 bg-violet-50 hover:bg-violet-100 rounded-lg px-2 py-1"
                        >
                            <History className="w-3 h-3" />
                            Historial
                        </button>
                        <button
                            onClick={() => { fetchShiftMetrics(); fetchProduccionDias(); }}
                            disabled={shiftMetricsLoading}
                            className="text-xs flex items-center gap-1 text-gray-500 hover:text-indigo-600 transition disabled:opacity-50"
                        >
                            <RefreshCw className={`w-3 h-3 ${shiftMetricsLoading ? 'animate-spin' : ''}`} />
                            Actualizar
                        </button>
                    </div>
                </div>

                {/* Grid compacto: 3 turnos + 1 panel de días */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                    {/* Tarjetas de turno — compactas y clic-ables */}
                    {shiftMetricsLoading && shiftMetrics.length === 0 ? (
                        <div className="col-span-3 text-center text-[11px] text-gray-400 py-3 animate-pulse">
                            Calculando métricas de turno...
                        </div>
                    ) : shiftMetrics.map((sm, i) => {
                        const isCurrent = new Date() >= new Date(sm.inicio) && new Date() < new Date(sm.fin)
                        return (
                            <button
                                key={i}
                                onClick={() => openShiftDetail(sm)}
                                className={`text-left rounded-lg p-2.5 border transition-all relative overflow-hidden group
                                    ${isCurrent
                                        ? 'bg-indigo-50 border-indigo-200 shadow-sm hover:shadow-md hover:bg-indigo-100'
                                        : 'bg-gray-50 border-gray-100 opacity-80 hover:opacity-100 hover:bg-gray-100'
                                    }`}
                            >
                                {isCurrent && <div className="absolute top-0 left-0 w-0.5 h-full bg-indigo-500" />}
                                <div className="flex justify-between items-center">
                                    <div>
                                        <div className="flex items-center gap-1.5">
                                            <span className={`font-black text-sm ${isCurrent ? 'text-indigo-800' : 'text-gray-700'}`}>{sm.turno}</span>
                                            {isCurrent && <span className="bg-indigo-500 text-white text-[8px] font-bold px-1 py-0.5 rounded uppercase">Live</span>}
                                        </div>
                                        <p className="text-[10px] text-gray-400 mt-0.5 font-medium">
                                            {new Date(sm.inicio).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', hour12:false})}–{new Date(sm.fin).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', hour12:false})}
                                        </p>
                                    </div>
                                    <div className="text-right">
                                        <p className={`text-lg font-black leading-none ${isCurrent ? 'text-indigo-600' : 'text-gray-600'}`}>
                                            {sm.set_area > 0 ? sm.set_area.toFixed(2) : '0.00'}
                                        </p>
                                        <p className="text-[9px] text-gray-400 font-bold uppercase tracking-wide mt-0.5">Set m²</p>
                                    </div>
                                </div>
                                <p className="text-[9px] text-indigo-400 mt-1.5 font-medium text-right opacity-0 group-hover:opacity-100 transition">Ver detalle →</p>
                            </button>
                        )
                    })}

                    {/* Panel Últimos 3 Días — 4to recuadro */}
                    <div className="rounded-lg p-2.5 border border-emerald-100 bg-emerald-50/50">
                        <div className="flex items-center gap-1 mb-1.5">
                            <BarChart3 className="w-3 h-3 text-emerald-600" />
                            <span className="text-[10px] font-bold text-emerald-800 uppercase tracking-wide">Últimos 3 Días</span>
                            {produccionDiasLoading && <RefreshCw className="w-2.5 h-2.5 text-emerald-500 animate-spin ml-auto" />}
                        </div>
                        <div className="space-y-1">
                            {produccionDias.length === 0 && !produccionDiasLoading ? (
                                <p className="text-[10px] text-gray-400 italic">Sin datos</p>
                            ) : produccionDias.map((d, i) => {
                                const isHoy = d.fecha === new Date().toISOString().slice(0,10)
                                return (
                                    <div key={i} className="flex justify-between items-center">
                                        <span className={`text-[10px] font-medium ${isHoy ? 'text-emerald-700' : 'text-gray-500'}`}>
                                            {isHoy ? 'Hoy' : new Date(d.fecha + 'T12:00:00').toLocaleDateString('es', {weekday:'short', day:'numeric'})}
                                        </span>
                                        <div className="flex items-center gap-1">
                                            <span className={`text-xs font-black ${isHoy ? 'text-emerald-600' : 'text-gray-600'}`}>{d.area_m2.toFixed(2)}</span>
                                            <span className="text-[9px] text-gray-400">m²</span>
                                        </div>
                                    </div>
                                )
                            })}
                        </div>
                        <p className="text-[9px] text-gray-400 mt-1.5 italic leading-tight">Sin duplicados ni reprocesos</p>
                    </div>
                </div>
            </div>

            {/* ── Modal Detalle de Turno Eliminado (unificado con Historial) ── */}

            {/* ── Modal Historial Histórico ─────────────────────────────── */}
            {historicalOpen && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
                    <div className="bg-white rounded-2xl shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col">
                        {/* Header */}
                        <div className="px-5 py-4 border-b flex items-center justify-between shrink-0">
                            <h3 className="font-bold text-base text-gray-800 flex items-center gap-2">
                                <History className="w-4 h-4 text-violet-500" /> Consulta Histórica de Cargues
                            </h3>
                            <button onClick={() => setHistoricalOpen(false)} className="p-2 rounded-full hover:bg-gray-100 text-gray-400 hover:text-gray-700 transition">
                                <XCircle className="w-5 h-5" />
                            </button>
                        </div>
                        {/* Filtros Compactos */}
                        <div className="px-5 py-2 border-b bg-gray-50 flex flex-col gap-2 shrink-0">
                            <div className="flex flex-wrap items-end gap-2">
                                <div className="w-24">
                                     <label className="text-[9px] font-bold text-gray-500 uppercase">Inicio</label>
                                     <input type="date" value={historicalFilters.fechaInicio}
                                         onChange={e => setHistoricalFilters(f=>({...f, fechaInicio: e.target.value}))}
                                         className="w-full text-[10px] border border-gray-200 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-violet-300" />
                                </div>
                                <div className="w-24">
                                     <label className="text-[9px] font-bold text-gray-500 uppercase">Fin</label>
                                     <input type="date" value={historicalFilters.fechaFin}
                                         onChange={e => setHistoricalFilters(f=>({...f, fechaFin: e.target.value}))}
                                         className="w-full text-[10px] border border-gray-200 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-violet-300" />
                                </div>
                                <div className="w-16">
                                     <label className="text-[9px] font-bold text-gray-500 uppercase">Turno</label>
                                     <select value={historicalFilters.turno}
                                         onChange={e => setHistoricalFilters(f=>({...f, turno: e.target.value}))}
                                         className="w-full text-[10px] border border-gray-200 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-violet-300 bg-white">
                                         <option value="">Todos</option>
                                         <option value="T1">T1</option>
                                         <option value="T2">T2</option>
                                         <option value="T3">T3</option>
                                     </select>
                                </div>
                                <div className="w-20">
                                     <label className="text-[9px] font-bold text-gray-500 uppercase">Horno</label>
                                     <select value={historicalFilters.horno}
                                         onChange={e => setHistoricalFilters(f=>({...f, horno: e.target.value}))}
                                         className="w-full text-[10px] border border-gray-200 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-violet-300 bg-white">
                                         <option value="">Todos</option>
                                         <option value="h1">H1</option>
                                         <option value="h2">H2</option>
                                         <option value="h9">H9</option>
                                         <option value="h10">H10</option>
                                         <option value="s1">S1</option>
                                         <option value="s2">S2</option>
                                         <option value="s3">S3</option>
                                     </select>
                                </div>
                                <div className="w-24">
                                     <label className="text-[9px] font-bold text-gray-500 uppercase">Orden</label>
                                     <input type="text" placeholder="número" value={historicalFilters.orden}
                                         onChange={e => setHistoricalFilters(f=>({...f, orden: e.target.value}))}
                                         className="w-full text-[10px] border border-gray-200 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-violet-300" />
                                </div>
                                <div className="w-32">
                                     <label className="text-[9px] font-bold text-gray-500 uppercase">Vehículo</label>
                                     <input type="text" placeholder="buscar..." value={historicalFilters.vehiculo}
                                         onChange={e => setHistoricalFilters(f=>({...f, vehiculo: e.target.value}))}
                                         className="w-full text-[10px] border border-gray-200 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-violet-300" />
                                </div>
                                
                                <button onClick={fetchHistorial} disabled={historicalLoading}
                                    className="ml-auto flex items-center gap-1 px-3 py-1 text-[11px] font-bold text-white bg-violet-600 hover:bg-violet-700 rounded disabled:opacity-50 transition shadow-sm h-[26px]">
                                    {historicalLoading ? <RefreshCw className="w-3 h-3 animate-spin" /> : <Search className="w-3 h-3" />}
                                    Buscar
                                </button>
                            </div>
                            
                            <div className="flex items-center gap-2">
                                <span className="text-[9px] text-gray-400 font-semibold">Rápidos:</span>
                                {[
                                    { label: 'Hoy', fn: () => { const t = new Date().toISOString().slice(0,10); setHistoricalFilters(f=>({...f, fechaInicio:t, fechaFin:t})) }},
                                    { label: 'Ayer', fn: () => { const y = new Date(Date.now()-86400000).toISOString().slice(0,10); setHistoricalFilters(f=>({...f, fechaInicio:y, fechaFin:y})) }},
                                    { label: 'Últ. 7 días', fn: () => { const t=new Date().toISOString().slice(0,10); const s=new Date(Date.now()-6*86400000).toISOString().slice(0,10); setHistoricalFilters(f=>({...f, fechaInicio:s, fechaFin:t})) }},
                                ].map(q => (
                                    <button key={q.label} onClick={q.fn}
                                        className="text-[9px] font-semibold px-2 py-0.5 rounded border border-violet-200 text-violet-600 hover:bg-violet-50 transition">
                                        {q.label}
                                    </button>
                                ))}
                            </div>
                        </div>
                        {/* Resultados */}
                        <div className="flex-1 overflow-y-auto p-4 space-y-2">
                            {historicalLoading ? (
                                <div className="flex items-center justify-center py-12 text-violet-400">
                                    <RefreshCw className="w-6 h-6 animate-spin mr-2" /> Buscando...
                                </div>
                            ) : historicalData.length === 0 ? (
                                <div className="text-center py-10 text-gray-400 text-sm">
                                    {historicalLoading ? '' : 'Aplica filtros y presiona Buscar.'}
                                </div>
                            ) : (
                                <>
                                    <div className="text-xs text-gray-500 mb-2 font-medium">
                                        {historicalData.length} cargues · {historicalData.reduce((s,c)=>s+c.piezas.length,0)} piezas · {historicalData.reduce((s,c)=>s+c.set_area_total,0).toFixed(3)} m² Set Área
                                    </div>
                                    <FlatPiezasTable data={historicalData} />
                                </>
                            )}
                        </div>
                    </div>
                </div>
            )}

            {/* Buffer Smart UI */}
            {activeTab === 'smart' && (
                <SmartBufferTab
                    smartLoading={smartLoading}
                    smartResult={smartResult}
                    smartError={smartError}
                    runSmartBuffer={runSmartBuffer}
                    expandedCargue={expandedCargue}
                    setExpandedCargue={setExpandedCargue}
                    rejectModal={rejectModal}
                    setRejectModal={setRejectModal}
                    rejectLoading={rejectLoading}
                    rejectError={rejectError}
                    handleConfirmRechazo={handleConfirmRechazo}
                    enableConfirm={enableConfirm}
                    setEnableConfirm={setEnableConfirm}
                    enableLoading={enableLoading}
                    handleEnablePieza={handleEnablePieza}
                    rejectLog={rejectLog}
                    showRejectLog={showRejectLog}
                    setShowRejectLog={setShowRejectLog}
                    setRejectError={setRejectError}
                    countdown={countdown}
                    categoriaRechazo={categoriaRechazo}
                    setCategoriaRechazo={setCategoriaRechazo}
                    onSmartResultUpdate={(data) => {
                        setSmartResult(data)
                        setRejectLog(data.log_rechazos || [])
                    }}
                    onOpenMoldsModal={() => setIsMoldsModalOpen(true)}
                    runSmartBufferSilently={runSmartBufferSilently}
                />
            )}

            <MoldsReviewModal
                isOpen={isMoldsModalOpen}
                onClose={() => setIsMoldsModalOpen(false)}
            />

            {/* Buffer Status Content */}
            {activeTab === 'status' && <>

                {data && (
                    <>
                        {/* KPIs */}
                        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                            <div className="card p-4 flex items-center gap-4 border-l-4 border-blue-500">
                                <div className="p-3 bg-blue-50 rounded-full text-blue-600">
                                    <Package className="w-6 h-6" />
                                </div>
                                <div>
                                    <p className="text-sm text-gray-500">Total Piezas</p>
                                    <p className="text-2xl font-bold">{data.kpis.total_pieces}</p>
                                </div>
                            </div>
                            <div className="card p-4 flex items-center gap-4 border-l-4 border-red-500">
                                <div className="p-3 bg-red-50 rounded-full text-red-600">
                                    <AlertTriangle className="w-6 h-6" />
                                </div>
                                <div>
                                    <p className="text-sm text-gray-500">Piezas Críticas</p>
                                    <p className="text-2xl font-bold text-red-600">{data.kpis.critical_pieces}</p>
                                </div>
                            </div>
                            <div className="card p-4 flex items-center gap-4 border-l-4 border-yellow-500">
                                <div className="p-3 bg-yellow-50 rounded-full text-yellow-600">
                                    <Clock className="w-6 h-6" />
                                </div>
                                <div>
                                    <p className="text-sm text-gray-500">Espera Promedio</p>
                                    <p className="text-2xl font-bold">{data.kpis.avg_wait_hours} h</p>
                                </div>
                            </div>
                            <div className="card p-4 flex items-center gap-4 border-l-4 border-purple-500">
                                <div className="p-3 bg-purple-50 rounded-full text-purple-600">
                                    <Clock className="w-6 h-6" />
                                </div>
                                <div>
                                    <p className="text-sm text-gray-500">Espera Máxima</p>
                                    <p className="text-2xl font-bold">{data.kpis.max_wait_hours} h</p>
                                </div>
                            </div>
                        </div>

                        {/* Main Charts Grid */}
                        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                            {/* 1. TOC Color Distribution (Bar Chart) */}
                            <div className="card p-4">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Distribución por Color TOC</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[{
                                            x: Object.keys(data.charts.toc_distribution),
                                            y: Object.values(data.charts.toc_distribution),
                                            type: 'bar',
                                            marker: {
                                                color: Object.keys(data.charts.toc_distribution).map(c => TOC_COLORS[c] || '#9ca3af')
                                            },
                                            text: Object.values(data.charts.toc_distribution).map(String),
                                            textposition: 'auto'
                                        }]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 10, b: 30, l: 30, r: 10 },
                                            yaxis: { title: { text: 'Cantidad' } }
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>

                            {/* 2. Wait Time vs Priority (Scatter + Trendline) */}
                            <div className="card p-4 lg:col-span-2">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Horas Espera vs Prioridad</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[
                                            {
                                                x: data.charts.scatter_wait_priority.map(d => d.Prioridad),
                                                y: data.charts.scatter_wait_priority.map(d => d.HorasQuietas),
                                                mode: 'markers',
                                                type: 'scatter',
                                                name: 'Piezas',
                                                marker: {
                                                    color: data.charts.scatter_wait_priority.map(d => TOC_COLORS[d.ColorTOC] || '#9ca3af'),
                                                    size: 8,
                                                    opacity: 0.6
                                                },
                                                text: data.charts.scatter_wait_priority.map(d => `Orden: ${d.Orden}`)
                                            },
                                            {
                                                x: data.charts.trendline.map(p => p.x),
                                                y: data.charts.trendline.map(p => p.y),
                                                mode: 'lines',
                                                type: 'scatter',
                                                name: 'Tendencia',
                                                line: { color: 'red', dash: 'dash' }
                                            }
                                        ]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 10, b: 40, l: 40, r: 10 },
                                            xaxis: { title: { text: 'Prioridad' } },
                                            yaxis: { title: { text: 'Horas Quietas' } },
                                            showlegend: true
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>

                            {/* 3. Top 10 Clients (BarH) */}
                            <div className="card p-4">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Top 10 Clientes</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[{
                                            y: Object.keys(data.charts.top_clients).reverse(),
                                            x: Object.values(data.charts.top_clients).reverse(),
                                            type: 'bar',
                                            orientation: 'h',
                                            marker: { color: 'steelblue' },
                                            text: Object.values(data.charts.top_clients).reverse().map(String),
                                            textposition: 'auto'
                                        }]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 10, b: 30, l: 100, r: 10 },
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>

                            {/* 4. Type Distribution (Pie) */}
                            <div className="card p-4">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Distribución por Tipo de Pieza</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[{
                                            labels: Object.keys(data.charts.type_distribution),
                                            values: Object.values(data.charts.type_distribution),
                                            type: 'pie',
                                            hole: 0.4
                                        }]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 0, b: 0, l: 0, r: 0 },
                                            showlegend: true
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>

                            {/* 5. Avg Wait by Type (Bar) */}
                            <div className="card p-4">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Espera Promedio por Tipo</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[{
                                            x: Object.keys(data.charts.avg_wait_by_type),
                                            y: Object.values(data.charts.avg_wait_by_type),
                                            type: 'bar',
                                            marker: { color: 'orange' }
                                        }]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 10, b: 60, l: 40, r: 10 },
                                            xaxis: { tickangle: -45 }
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>

                            {/* 6. Market Distribution (Bar) */}
                            <div className="card p-4">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Distribución por Mercado</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[{
                                            x: Object.keys(data.charts.market_distribution),
                                            y: Object.values(data.charts.market_distribution),
                                            type: 'bar',
                                            marker: { color: ['green', 'blue', 'red'] }
                                        }]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 10, b: 30, l: 30, r: 10 }
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>

                            {/* 7. Furnace Load */}
                            <div className="card p-4 lg:col-span-3">
                                <h3 className="font-semibold mb-4 text-gray-700 border-b pb-2">Carga de Hornos (Opción 1)</h3>
                                <div className="h-[300px]">
                                    <Plot
                                        data={[{
                                            x: Object.keys(data.charts.furnace_load_op1),
                                            y: Object.values(data.charts.furnace_load_op1),
                                            type: 'bar',
                                            marker: { color: '#3b82f6' },
                                            text: Object.values(data.charts.furnace_load_op1).map(String),
                                            textposition: 'auto'
                                        }]}
                                        layout={{
                                            autosize: true,
                                            margin: { t: 10, b: 80, l: 40, r: 10 },
                                            xaxis: { tickangle: -45 }
                                        }}
                                        useResizeHandler={true}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                </div>
                            </div>
                        </div>

                        {/* Data Table */}
                        <div className="card flex flex-col h-[600px]">
                            <div className="p-4 border-b flex justify-between items-center bg-gray-50">
                                <h3 className="font-semibold text-lg flex items-center gap-2">
                                    <LayoutList className="w-5 h-5 text-gray-500" />
                                    Detalle Completo de Piezas
                                </h3>
                                <div className="relative">
                                    <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
                                    <input
                                        type="text"
                                        placeholder="Buscar en todos los campos..."
                                        value={searchTerm}
                                        onChange={(e) => setSearchTerm(e.target.value)}
                                        className="pl-9 pr-4 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 outline-none w-64"
                                    />
                                </div>
                            </div>
                            <div className="flex-1 overflow-auto">
                                <table className="w-full text-xs text-left whitespace-nowrap">
                                    <thead className="text-gray-700 uppercase bg-gray-100 sticky top-0 z-10 shadow-sm">
                                        <tr>
                                            {filteredData.length > 0 && Object.keys(filteredData[0]).map((key) => (
                                                <th key={key} className="px-3 py-3 border-b border-gray-200 font-semibold tracking-wider">
                                                    {key}
                                                </th>
                                            ))}
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {filteredData.slice(0, 100).map((row: any, idx) => (
                                            <tr
                                                key={idx}
                                                className={`border-b hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors ${idx % 2 === 0 ? 'bg-white' : 'bg-gray-50'
                                                    }`}
                                            >
                                                {Object.entries(row).map(([key, value]) => {
                                                    // Special rendering for ColorTOC
                                                    if (key === 'ColorTOC') {
                                                        const colorVal = String(value).trim()
                                                        let badgeClass = 'bg-gray-200 text-gray-800'
                                                        if (colorVal === 'Rojo') badgeClass = 'bg-red-100 text-red-800 border border-red-200'
                                                        if (colorVal === 'Amarillo') badgeClass = 'bg-yellow-100 text-yellow-800 border border-yellow-200'
                                                        if (colorVal === 'Verde') badgeClass = 'bg-green-100 text-green-800 border border-green-200'
                                                        if (colorVal === 'Azul') badgeClass = 'bg-blue-100 text-blue-800 border border-blue-200'
                                                        if (colorVal === 'Cian') badgeClass = 'bg-cyan-100 text-cyan-800 border border-cyan-200'
                                                        if (colorVal === 'X5') badgeClass = 'bg-indigo-100 text-indigo-800 border border-indigo-200'

                                                        return (
                                                            <td key={key} className="px-3 py-2">
                                                                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${badgeClass}`}>
                                                                    {colorVal || 'N/A'}
                                                                </span>
                                                            </td>
                                                        )
                                                    }
                                                    return (
                                                        <td key={key} className="px-3 py-2 border-r border-gray-100 last:border-0 truncate max-w-[200px]" title={String(value)}>
                                                            {value !== 'None' ? String(value) : '-'}
                                                        </td>
                                                    )
                                                })}
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                                {filteredData.length === 0 && (
                                    <div className="text-center py-8 text-gray-500">
                                        No se encontraron resultados
                                    </div>
                                )}
                                {filteredData.length > 100 && (
                                    <div className="p-2 text-center text-xs text-blue-600 bg-blue-50 border-t sticky bottom-0">
                                        Se muestran los primeros 100 registros de {filteredData.length}. Use el buscador para encontrar piezas específicas.
                                    </div>
                                )}
                            </div>
                        </div>
                    </>
                )}
            </>}
        <CarguesTurnoPanel />
        </div>
    )
}
