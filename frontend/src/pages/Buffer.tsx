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
    ChevronRight
} from 'lucide-react'
import api from '../lib/api'

// Interfaces
interface KPIs {
    total_pieces: number
    critical_pieces: number
    avg_wait_hours: number
    max_wait_hours: number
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
    es_compleja?: boolean
    cargue_tipo_compleja?: string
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
    setRejectError
}: SmartBufferTabProps) {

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

                    <div className="flex items-center gap-4">
                        {smartLoading && (
                            <div className="flex items-center gap-3">
                                <div className="animate-spin rounded-full h-5 w-5 border-t-2 border-b-2 border-blue-500" />
                                <span className="text-sm text-gray-500">Calculando...</span>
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
                            <div className="p-4 border-b border-red-100 flex items-center gap-2">
                                <XCircle className="w-4 h-4 text-red-500" />
                                <h3 className="font-semibold text-red-700">
                                    Piezas No Efectivas ({smartResult.piezas_excluidas.length})
                                </h3>
                                <span className="ml-2 text-xs text-gray-400">— excluidas del armado. Marca el checkbox para re-habilitarlas.</span>
                            </div>
                            <div className="overflow-auto max-h-56">
                                <table className="w-full text-sm">
                                    <thead className="bg-red-50 sticky top-0 z-10">
                                        <tr className="text-left text-xs text-red-700 uppercase">
                                            <th className="px-4 py-3 w-8"></th>
                                            <th className="px-4 py-3">Orden</th>
                                            <th className="px-4 py-3">TOC</th>
                                            <th className="px-4 py-3">Vehículo</th>
                                            <th className="px-4 py-3">Tipo Pieza</th>
                                            <th className="px-4 py-3">Motivo</th>
                                            <th className="px-4 py-3">Rechazada el</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {smartResult.piezas_excluidas.map((p, i) => (
                                            <tr key={i} className="border-t border-red-50 hover:bg-red-50 transition">
                                                <td className="px-4 py-2 text-center">
                                                    <input
                                                        type="checkbox"
                                                        title="Habilitar esta pieza nuevamente"
                                                        className="w-4 h-4 rounded accent-green-500 cursor-pointer"
                                                        onChange={() => setEnableConfirm(p)}
                                                        checked={false}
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
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    {/* ─── Cargues: Programado hoy + Cola futura ─── */}
                    {[
                        {
                            label: 'Cargues del Día',
                            emoji: '🗓️',
                            items: smartResult.cargues.filter(c => c.estado === 'Programado hoy'),
                            headerCls: 'bg-green-50 border-green-200 text-green-800',
                        },
                        {
                            label: 'Cola Futura',
                            emoji: '⏳',
                            items: smartResult.cargues.filter(c => c.estado === 'Pendiente'),
                            headerCls: 'bg-amber-50 border-amber-200 text-amber-800',
                        },
                        {
                            label: 'Falta Molde',
                            emoji: '🛑',
                            items: smartResult.cargues.filter(c => c.estado === 'Falta Molde'),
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
                                            <th className="px-4 py-3"></th>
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
                                                    <td className="px-4 py-2">
                                                        <span className={`text-xs px-2 py-0.5 rounded-full ${c.composicion === 'CON_BORO' ? 'bg-orange-100 text-orange-700' : 'bg-gray-100 text-gray-600'}`}>{c.composicion || 'N/A'}</span>
                                                    </td>
                                                    <td className="px-4 py-2" onClick={(e) => e.stopPropagation()}>
                                                        <button
                                                            onClick={() => openRejectModal(c)}
                                                            className="flex items-center gap-1 px-3 py-1.5 text-xs font-semibold rounded-lg bg-red-50 text-red-600 border border-red-200 hover:bg-red-100 transition"
                                                        >
                                                            <XCircle className="w-3.5 h-3.5" />
                                                            Rechazar
                                                        </button>
                                                    </td>
                                                </tr>
                                                {expandedCargue === c.carro_id && (
                                                    <tr key={`exp-${c.carro_id}`}>
                                                        <td colSpan={9} className="bg-slate-50 border-b">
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
                                                                    <p className="text-xs font-semibold text-gray-500 uppercase mb-2">Órdenes de Producción</p>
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
                                                                                            <td className="px-3 py-1.5 text-gray-500 max-w-[150px] truncate" title={pieza.molde_curvado || ''}>
                                                                                                {pieza.molde_curvado && pieza.molde_curvado !== 'N/A'
                                                                                                    ? <span className="bg-purple-50 text-purple-700 px-1.5 py-0.5 rounded text-[10px] font-medium">{pieza.molde_curvado}</span>
                                                                                                    : <span className="text-gray-300">—</span>}
                                                                                            </td>
                                                                                            <td className="px-3 py-1.5 font-mono">{pieza.set_area.toFixed(3)}</td>
                                                                                        </>
                                                                                    ) : (
                                                                                        <td colSpan={7} className="px-3 py-1.5 text-gray-400 italic">Posición vacía</td>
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
                                <h3 className="font-semibold text-gray-700">Piezas Sin Asignar ({smartResult.piezas_no_asignadas.length})</h3>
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
                                        {smartResult.piezas_no_asignadas.slice(0, 100).map((p, i) => (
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
                                {smartResult.piezas_no_asignadas.length > 100 && (
                                    <p className="text-center text-xs text-gray-400 py-3 font-medium bg-gray-50 sticky bottom-0 border-t">
                                        Mostrando 100 de {smartResult.piezas_no_asignadas.length} piezas sin asignar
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
                    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
                        <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[90vh] flex flex-col">
                            {/* Header */}
                            <div className="p-5 border-b flex items-center justify-between">
                                <div>
                                    <h3 className="font-bold text-lg text-gray-800 flex items-center gap-2">
                                        <XCircle className="w-5 h-5 text-red-500" />
                                        Rechazar Cargue #{rejectModal.cargue.carro_id}
                                    </h3>
                                    <p className="text-sm text-gray-500 mt-0.5">
                                        {rejectModal.cargue.nombre} · Horno <span className="font-semibold">{rejectModal.cargue.horno?.toUpperCase()}</span>
                                    </p>
                                </div>
                                <button onClick={() => setRejectModal(null)} className="text-gray-400 hover:text-gray-700 transition p-1">
                                    <XCircle className="w-5 h-5" />
                                </button>
                            </div>

                            {/* Body (scrollable) */}
                            <div className="overflow-y-auto flex-1 p-5 space-y-5">
                                {/* Comentario general */}
                                <div>
                                    <label className="block text-sm font-semibold text-gray-700 mb-1">
                                        Comentario general del cargue
                                        <span className="text-gray-400 font-normal ml-1">(deja las piezas sin marcar para rechazo total)</span>
                                    </label>
                                    <textarea
                                        value={rejectModal.comentarioGeneral}
                                        onChange={e => setRejectModal(prev => prev ? { ...prev, comentarioGeneral: e.target.value } : prev)}
                                        rows={3}
                                        placeholder="Ej: No está disponible el molde / Mantenimiento del horno / Restricción operativa temporal..."
                                        className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm resize-none focus:outline-none focus:border-blue-400 focus:ring-1 focus:ring-blue-300"
                                    />
                                </div>

                                {/* Piezas */}
                                <div>
                                    <p className="text-sm font-semibold text-gray-700 mb-2">
                                        Piezas del cargue
                                        <span className="text-gray-400 font-normal ml-1">— marca las que son inválidas específicamente</span>
                                    </p>
                                    <div className="border rounded-lg overflow-hidden">
                                        <table className="w-full text-xs">
                                            <thead className="bg-gray-100">
                                                <tr className="text-left text-gray-600 uppercase text-[11px]">
                                                    <th className="px-3 py-2 w-8"></th>
                                                    <th className="px-3 py-2">Pos.</th>
                                                    <th className="px-3 py-2">Orden</th>
                                                    <th className="px-3 py-2">Tipo</th>
                                                    <th className="px-3 py-2">TOC</th>
                                                    <th className="px-3 py-2">Vehículo</th>
                                                    <th className="px-3 py-2 min-w-[160px]">Motivo de rechazo</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {Object.entries(rejectModal.cargue.posiciones).map(([pos, pieza]) => {
                                                    if (!pieza) return null
                                                    const sel = rejectModal.piezasSeleccionadas[pieza.orden]
                                                    return (
                                                        <tr key={pos} className={`border-t ${sel?.checked ? 'bg-red-50' : 'bg-white'}`}>
                                                            <td className="px-3 py-2 text-center">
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
                                                                    className="rounded accent-red-500 w-4 h-4"
                                                                />
                                                            </td>
                                                            <td className="px-3 py-2 font-bold text-blue-700">{pos}</td>
                                                            <td className="px-3 py-2 font-mono font-semibold">{pieza.orden}</td>
                                                            <td className="px-3 py-2 text-gray-600 max-w-[120px] truncate" title={pieza.tipo}>{pieza.tipo}</td>
                                                            <td className="px-3 py-2">
                                                                <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${getTOCColorClass(pieza.color_toc)}`}>
                                                                    {pieza.color_toc || 'N/A'}
                                                                </span>
                                                            </td>
                                                            <td className="px-3 py-2 max-w-[140px] truncate text-gray-600" title={typeof pieza.vehiculo === 'string' ? pieza.vehiculo : ''}>
                                                                {pieza.vehiculo}
                                                            </td>
                                                            <td className="px-3 py-2">
                                                                <input
                                                                    type="text"
                                                                    disabled={!sel?.checked}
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
                                                                    placeholder="Ej: sin molde, dañada..."
                                                                    className="w-full border border-gray-200 rounded px-2 py-1 text-xs disabled:bg-gray-50 disabled:text-gray-300 focus:outline-none focus:border-red-300"
                                                                />
                                                            </td>
                                                        </tr>
                                                    )
                                                })}
                                            </tbody>
                                        </table>
                                    </div>
                                    <p className="text-xs text-gray-400 mt-1">
                                        Si no seleccionas ninguna pieza → rechazo <strong>TOTAL</strong> del cargue (todas las piezas se excluyen).
                                    </p>
                                </div>

                                {/* Error */}
                                {rejectError && (
                                    <div className="bg-red-50 border border-red-200 rounded-lg p-3 flex items-start gap-2">
                                        <XCircle className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
                                        <p className="text-xs text-red-600">{rejectError}</p>
                                    </div>
                                )}
                            </div>

                            {/* Footer */}
                            <div className="p-4 border-t flex items-center justify-end gap-3 bg-gray-50 rounded-b-2xl">
                                <button
                                    onClick={() => setRejectModal(null)}
                                    disabled={rejectLoading}
                                    className="px-4 py-2 text-sm font-semibold text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-100 transition disabled:opacity-50"
                                >
                                    Cancelar
                                </button>
                                <button
                                    onClick={handleConfirmRechazo}
                                    disabled={rejectLoading}
                                    className="flex items-center gap-2 px-5 py-2 text-sm font-semibold text-white bg-red-600 hover:bg-red-700 rounded-lg transition shadow-sm disabled:opacity-60"
                                >
                                    {rejectLoading ? (
                                        <>
                                            <div className="animate-spin rounded-full h-4 w-4 border-t-2 border-b-2 border-white" />
                                            Recalculando...
                                        </>
                                    ) : (
                                        <>
                                            <XCircle className="w-4 h-4" />
                                            Confirmar Rechazo y Recalcular
                                        </>
                                    )}
                                </button>
                            </div>
                        </div>
                    </div>
                )
            }
        </div >
    )
}

// ============================================================

export default function Buffer() {
    const [data, setData] = useState<BufferData | null>(null)
    const [loading, setLoading] = useState(true)
    const [searchTerm, setSearchTerm] = useState('')
    const [activeTab, setActiveTab] = useState<'status' | 'smart'>('status')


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

    // --- Smart Buffer State (Lifted) ---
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
                .map(([, p]) => p!)

            const body = {
                carro_id: cargue.carro_id,
                id_cargue: cargue.id_cargue,
                horno: cargue.horno,
                comentario_general: comentarioGeneral,
                piezas_cargue: piezasCargue,
                piezas_rechazadas: piezasRechazadas,
            }
            const response = await api.post('/buffer/smart/reject', body, { timeout: 180000 })
            setSmartResult(response.data)
            setRejectLog(response.data.log_rechazos || [])
            setRejectModal(null)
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
                />
            )}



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
        </div>
    )
}
