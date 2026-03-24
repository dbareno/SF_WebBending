import { useState, useEffect, useMemo } from 'react'
import { format } from 'date-fns'
import { RefreshCw, DollarSign, Box, Target, Search } from 'lucide-react'
import Plot from 'react-plotly.js'
import api from '../lib/api'

// Interfaces 
interface RyRRecord {
    ORDEN: number
    ZFER: number | string
    DESC_MATERIAL: string
    PIEZA: string
    PUESTO_TRABAJO: string
    CLAVE_MODELO: string
    FECHA_RECHAZO: string
    NumeroSemana: number
    HORA_RECHAZO: string
    DESC_EMPLEADO: string
    TIPO: string
    DESC_DEFECTO: string
    DESC_ORIGEN: string
    DESC_CAUSA: string
    SET_AREA: string
    NIVEL_AGP: string
    DESC_GEOMETRIA: string
    CostoRechazo: number
    CostoRechazoUSD: number
    FORMU: string
    MERCADO: string
    DESC_CLIENTE: string
    VehCode: string
    VehModel: string
    "Datetime rechazo": string
    Turno: string
    CapitanHornos: string
}

export default function RyRPlanta() {
    const [data, setData] = useState<RyRRecord[]>([])
    const [loading, setLoading] = useState(true)
    const [lastUpdated, setLastUpdated] = useState<string>('')
    const [error, setError] = useState<string | null>(null)

    // Table state
    const [globalFilter, setGlobalFilter] = useState('')
    
    const fetchData = async () => {
        setLoading(true)
        setError(null)
        try {
            const response = await api.get('/ryr/data')
            if (response.data.success) {
                setData(response.data.data)
                setLastUpdated(response.data.last_updated)
            } else {
                setError(response.data.error || 'Error al obtener datos')
            }
        } catch (err: any) {
            const detail = err.response?.data?.detail || err.message || 'Error de conexión'
            setError(detail)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        fetchData()
    }, [])

    // Filter state
    const [selectedColumn, setSelectedColumn] = useState<keyof RyRRecord | ''>('')
    const [selectedValues, setSelectedValues] = useState<string[]>([])
    const [isValueDropdownOpen, setIsValueDropdownOpen] = useState(false)

    // Time filters
    const [selectedMonths, setSelectedMonths] = useState<string[]>([])
    const [selectedWeeks, setSelectedWeeks] = useState<string[]>([])
    const [selectedDays, setSelectedDays] = useState<string[]>([])
    const [activeTimeDropdown, setActiveTimeDropdown] = useState<'month' | 'week' | 'day' | null>(null)

    // Combined filtering logic
    const filteredData = useMemo(() => {
        let result = data

        // 1. Apply column-specific multi-select filter
        if (selectedColumn && selectedValues.length > 0) {
            result = result.filter(row => 
                selectedValues.includes(String(row[selectedColumn]))
            )
        }

        // 2. Apply Time Filters
        if (selectedMonths.length > 0) {
            result = result.filter(row => {
                const month = row.FECHA_RECHAZO ? new Date(row.FECHA_RECHAZO).toLocaleString('es-ES', { month: 'long' }) : 'Desconocido'
                return selectedMonths.includes(month.charAt(0).toUpperCase() + month.slice(1))
            })
        }
        if (selectedWeeks.length > 0) {
            result = result.filter(row => selectedWeeks.includes(String(row.NumeroSemana)))
        }
        if (selectedDays.length > 0) {
            result = result.filter(row => selectedDays.includes(row.FECHA_RECHAZO))
        }

        // 3. Apply global search filter
        if (globalFilter) {
            const term = globalFilter.toLowerCase()
            result = result.filter(row => {
                return Object.values(row).some(val => 
                    String(val).toLowerCase().includes(term)
                )
            })
        }

        return result
    }, [data, selectedColumn, selectedValues, selectedMonths, selectedWeeks, selectedDays, globalFilter])

    // Memoized KPIs - use filteredData instead of raw data
    const kpis = useMemo(() => {
        const totalRegistros = filteredData.length
        const totalCostoUSD = filteredData.reduce((acc, row) => acc + (Number(row.CostoRechazoUSD) || 0), 0)
        
        const costoPorDefecto = filteredData.reduce((acc, row) => {
            acc[row.DESC_DEFECTO] = (acc[row.DESC_DEFECTO] || 0) + (Number(row.CostoRechazoUSD) || 0)
            return acc
        }, {} as Record<string, number>)
        
        let topDefectoNombre = 'N/A'
        let topDefectoCosto = 0
        Object.entries(costoPorDefecto).forEach(([defecto, costo]) => {
            if (costo > topDefectoCosto) {
                topDefectoCosto = costo
                topDefectoNombre = defecto
            }
        })
        
        return {
            totalRegistros,
            totalCostoUSD: totalCostoUSD.toLocaleString('en-US', { style: 'currency', currency: 'USD' }),
            topDefectoNombre,
            topDefectoCosto: topDefectoCosto.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
        }
    }, [filteredData])

    // List of keys to show Paretos for
    const paretoKeys: { key: keyof RyRRecord, title: string }[] = [
        { key: 'FORMU', title: 'Formu' },
        { key: 'MERCADO', title: 'Mercado' },
        { key: 'VehModel', title: 'Modelo Vehículo' },
        { key: 'NIVEL_AGP', title: 'Nivel AGP' },
        { key: 'DESC_ORIGEN', title: 'Origen' },
        { key: 'DESC_DEFECTO', title: 'Defecto' },
        { key: 'TIPO', title: 'Tipo' },
        { key: 'PUESTO_TRABAJO', title: 'Puesto de Trabajo' },
        { key: 'PIEZA', title: 'Pieza' },
        { key: 'DESC_MATERIAL', title: 'Material' },
        { key: 'Turno', title: 'Turno' },
        { key: 'CapitanHornos', title: 'Capitán Hornos' },
    ]

    // Pareto generation helper
    const generateParetoData = (categoryField: keyof RyRRecord) => {
        const grouped = filteredData.reduce((acc, row) => {
            const val = String(row[categoryField] || 'Desconocido')
            acc[val] = (acc[val] || 0) + (Number(row.CostoRechazoUSD) || 0)
            return acc
        }, {} as Record<string, number>)
        
        const sorted = Object.entries(grouped)
            .sort((a, b) => b[1] - a[1]) // Descending
            .filter(item => item[1] > 0)
            .slice(0, 20) // Top 20 max to avoid clutter
            
        const xStr = sorted.map(item => item[0])
        const yBars = sorted.map(item => item[1])
        
        // Calculating Pareto Curve
        let sum = 0;
        const totalSum = yBars.reduce((a,b) => a+b, 0)
        const yPareto = yBars.map(val => {
            sum += val;
            return totalSum > 0 ? (sum / totalSum) * 100 : 0
        })

        return { xStr, yBars, yPareto }
    }

    // Options for time filters
    const timeOptions = useMemo(() => {
        const months = new Set<string>()
        const weeks = new Set<string>()
        const days = new Set<string>()

        data.forEach(row => {
            if (row.FECHA_RECHAZO) {
                const date = new Date(row.FECHA_RECHAZO)
                const month = date.toLocaleString('es-ES', { month: 'long' })
                months.add(month.charAt(0).toUpperCase() + month.slice(1))
                days.add(row.FECHA_RECHAZO)
            }
            if (row.NumeroSemana) weeks.add(String(row.NumeroSemana))
        })

        return {
            months: Array.from(months).sort((a, b) => {
                const monthOrder = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']
                return monthOrder.indexOf(a) - monthOrder.indexOf(b)
            }),
            weeks: Array.from(weeks).sort((a, b) => Number(a) - Number(b)),
            days: Array.from(days).sort().reverse()
        }
    }, [data])

    // Get unique values for the selected column
    const availableValues = useMemo(() => {
        if (!selectedColumn) return []
        const values = new Set<string>()
        data.forEach(row => {
            const val = String(row[selectedColumn] || '')
            if (val) values.add(val)
        })
        return Array.from(values).sort()
    }, [data, selectedColumn])

    const handleValueToggle = (val: string) => {
        setSelectedValues(prev => 
            prev.includes(val) 
                ? prev.filter(v => v !== val) 
                : [...prev, val]
        )
    }

    const clearFilters = () => {
        setSelectedColumn('')
        setSelectedValues([])
        setSelectedMonths([])
        setSelectedWeeks([])
        setSelectedDays([])
        setGlobalFilter('')
    }

    // Current Day Statistics
    const { todayData, todayKPIs } = useMemo(() => {
        const todayStr = format(new Date(), 'yyyy-MM-dd')
        const items = data.filter(row => row.FECHA_RECHAZO === todayStr)
        const totalCosto = items.reduce((acc, row) => acc + (Number(row.CostoRechazoUSD) || 0), 0)
        
        return {
            todayData: items,
            todayKPIs: {
                count: items.length,
                totalCosto: totalCosto.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
            }
        }
    }, [data])

    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">RyR Planta Dashboard</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Análisis de Rechazos y Reprocesos
                    </p>
                </div>
                <div className="flex items-center gap-4">
                    {lastUpdated && (
                        <div className="text-sm text-[hsl(var(--color-text-muted))] text-right">
                            Última actualización: <br/> {format(new Date(lastUpdated), 'dd/MM/yyyy HH:mm:ss')}
                        </div>
                    )}
                    <button
                        onClick={fetchData}
                        disabled={loading}
                        className="btn btn-primary bg-purple-600 hover:bg-purple-700 text-white flex items-center gap-2 px-4 py-2 rounded-lg shadow-md transition-all font-medium"
                    >
                        <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
                        Actualizar
                    </button>
                </div>
            </div>

            {error && (
                <div className="bg-red-500/10 border border-red-500/20 text-red-500 p-4 rounded-lg">
                    {error}
                </div>
            )}

            {/* KPIs Generales */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-6 flex items-center gap-4 shadow-sm">
                    <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center">
                        <Box className="w-6 h-6 text-red-400" />
                    </div>
                    <div>
                        <p className="text-sm text-[hsl(var(--color-text-muted))]">Total Eventos RyR</p>
                        <p className="text-2xl font-bold text-red-400">{kpis.totalRegistros}</p>
                    </div>
                </div>
                <div className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-6 flex items-center gap-4 shadow-sm">
                    <div className="w-12 h-12 rounded-full bg-orange-500/20 flex items-center justify-center">
                        <DollarSign className="w-6 h-6 text-orange-400" />
                    </div>
                    <div>
                        <p className="text-sm text-[hsl(var(--color-text-muted))]">Costo Histórico USD</p>
                        <p className="text-2xl font-bold text-orange-400">{kpis.totalCostoUSD}</p>
                    </div>
                </div>
                <div className="bg-blue-500/10 border border-blue-500/20 rounded-lg p-6 flex items-center gap-4 lg:col-span-2 shadow-sm">
                    <div className="w-12 h-12 rounded-full bg-blue-500/20 flex items-center justify-center shrink-0">
                        <Target className="w-6 h-6 text-blue-400" />
                    </div>
                    <div className="min-w-0">
                        <p className="text-sm text-[hsl(var(--color-text-muted))]">Principal Defecto por Costo</p>
                        <p className="text-xl font-bold text-blue-400 truncate">{kpis.topDefectoNombre}</p>
                        <p className="text-sm text-blue-300">Costo: {kpis.topDefectoCosto}</p>
                    </div>
                </div>
            </div>

            {/* Sección Resumen del Día */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Tabla registros del día */}
                <div className="lg:col-span-2 card p-5 border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))]/20">
                    <h3 className="text-lg font-bold mb-4 flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                        Registros del Día de Hoy ({format(new Date(), 'dd/MM/yyyy')})
                    </h3>
                    <div className="overflow-x-auto max-h-[200px] custom-scrollbar">
                        <table className="w-full text-xs">
                            <thead className="bg-[hsl(var(--color-bg-tertiary))] sticky top-0">
                                <tr>
                                    <th className="text-left p-2">Orden</th>
                                    <th className="text-left p-2">Material</th>
                                    <th className="text-left p-2">Defecto</th>
                                    <th className="text-right p-2">Costo (USD)</th>
                                </tr>
                            </thead>
                            <tbody>
                                {todayData.length === 0 ? (
                                    <tr>
                                        <td colSpan={4} className="p-4 text-center text-[hsl(var(--color-text-muted))] italic">
                                            No hay registros el día de hoy
                                        </td>
                                    </tr>
                                ) : (
                                    todayData.map((row, i) => (
                                        <tr key={i} className="border-b border-[hsl(var(--color-border))]/30 hover:bg-white/5">
                                            <td className="p-2 font-mono text-xs">{row.ORDEN}</td>
                                            <td className="p-2 truncate max-w-[150px]">{row.DESC_MATERIAL}</td>
                                            <td className="p-2 truncate max-w-[150px] text-blue-300">{row.DESC_DEFECTO}</td>
                                            <td className="p-2 text-right font-medium text-orange-400">
                                                {Number(row.CostoRechazoUSD || 0).toLocaleString('en-US', { style: 'currency', currency: 'USD' })}
                                            </td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                </div>

                {/* Tiles del día */}
                <div className="flex flex-col gap-4">
                    <div className="flex-1 bg-gradient-to-br from-green-500/10 to-emerald-500/10 border border-green-500/20 rounded-xl p-6 flex flex-col justify-center shadow-lg relative overflow-hidden group">
                        <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:scale-110 transition-transform">
                            <Box className="w-16 h-16" />
                        </div>
                        <p className="text-sm font-semibold text-green-400/80 uppercase tracking-wider mb-1">Eventos del Día</p>
                        <p className="text-4xl font-black text-green-400">{todayKPIs.count}</p>
                    </div>
                    <div className="flex-1 bg-gradient-to-br from-orange-500/10 to-yellow-500/10 border border-orange-500/20 rounded-xl p-6 flex flex-col justify-center shadow-lg relative overflow-hidden group">
                        <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:scale-110 transition-transform">
                            <DollarSign className="w-16 h-16" />
                        </div>
                        <p className="text-sm font-semibold text-orange-400/80 uppercase tracking-wider mb-1">Costo del Día</p>
                        <p className="text-3xl font-black text-orange-400">{todayKPIs.totalCosto}</p>
                    </div>
                </div>
            </div>

            {/* Fltros Dinámicos */}
            <div className="card p-6 border border-[hsl(var(--color-border))] bg-[hsl(var(--color-bg-secondary))]/30 space-y-6">
                {/* Row 1: Administrative Filters */}
                <div className="flex flex-col lg:flex-row items-end gap-6 pb-2 border-b border-[hsl(var(--color-border))]/30">
                    <div className="flex-1 w-full space-y-2">
                        <label className="text-sm font-semibold text-purple-400">Filtrar por Columna</label>
                        <select 
                            value={selectedColumn}
                            onChange={(e) => {
                                setSelectedColumn(e.target.value as keyof RyRRecord)
                                setSelectedValues([])
                            }}
                            className="w-full bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg p-2.5 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
                        >
                            <option value="">-- Seleccionar columna --</option>
                            {paretoKeys.map(pk => (
                                <option key={pk.key} value={pk.key}>{pk.title}</option>
                            ))}
                        </select>
                    </div>

                    <div className="flex-1 w-full space-y-2 relative">
                        <label className="text-sm font-medium text-[hsl(var(--color-text-muted))]">Valores ({selectedValues.length})</label>
                        <div 
                            className={`w-full bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg p-2.5 flex justify-between items-center cursor-pointer hover:border-purple-500 transition-colors ${!selectedColumn ? 'opacity-50 cursor-not-allowed' : ''}`}
                            onClick={() => selectedColumn && setIsValueDropdownOpen(!isValueDropdownOpen)}
                        >
                            <span className="truncate">
                                {selectedValues.length === 0 
                                    ? 'Seleccionar...' 
                                    : `${selectedValues.length} seleccionados`}
                            </span>
                            <Search className="w-4 h-4 text-[hsl(var(--color-text-muted))]" />
                        </div>
                        
                        {isValueDropdownOpen && selectedColumn && (
                            <>
                                <div className="fixed inset-0 z-20" onClick={() => setIsValueDropdownOpen(false)} />
                                <div className="absolute top-full left-0 w-full mt-2 bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg shadow-xl z-30 max-h-64 overflow-y-auto p-2">
                                    {availableValues.length === 0 ? (
                                        <div className="p-2 text-sm text-[hsl(var(--color-text-muted))]">No hay valores</div>
                                    ) : (
                                        availableValues.map(val => (
                                            <label key={val} className="flex items-center gap-3 p-2 hover:bg-purple-500/10 rounded cursor-pointer transition-colors group">
                                                <input 
                                                    type="checkbox"
                                                    checked={selectedValues.includes(val)}
                                                    onChange={() => handleValueToggle(val)}
                                                    className="w-4 h-4 rounded border-gray-300 text-purple-600 focus:ring-purple-500"
                                                />
                                                <span className="text-sm truncate group-hover:text-purple-300">{val}</span>
                                            </label>
                                        ))
                                    )}
                                </div>
                            </>
                        )}
                    </div>
                </div>

                {/* Row 2: Time Filters */}
                <div className="flex flex-col lg:flex-row items-end gap-6">
                    {/* Month Filter */}
                    <div className="flex-1 w-full space-y-2 relative">
                        <label className="text-sm font-semibold text-blue-400">Filtrar por Mes</label>
                        <div 
                            className="w-full bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg p-2.5 flex justify-between items-center cursor-pointer hover:border-blue-500 transition-colors"
                            onClick={() => setActiveTimeDropdown(activeTimeDropdown === 'month' ? null : 'month')}
                        >
                            <span className="truncate">{selectedMonths.length === 0 ? 'Todos los meses' : `${selectedMonths.length} meses`}</span>
                            <Search className="w-4 h-4 text-[hsl(var(--color-text-muted))]" />
                        </div>
                        {activeTimeDropdown === 'month' && (
                            <>
                                <div className="fixed inset-0 z-20" onClick={() => setActiveTimeDropdown(null)} />
                                <div className="absolute top-full left-0 w-full mt-2 bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg shadow-xl z-30 max-h-64 overflow-y-auto p-2">
                                    {timeOptions.months.map(m => (
                                        <label key={m} className="flex items-center gap-3 p-2 hover:bg-blue-500/10 rounded cursor-pointer transition-colors group">
                                            <input type="checkbox" checked={selectedMonths.includes(m)} onChange={() => setSelectedMonths(prev => prev.includes(m) ? prev.filter(v => v !== m) : [...prev, m])} className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                                            <span className="text-sm truncate group-hover:text-blue-300">{m}</span>
                                        </label>
                                    ))}
                                </div>
                            </>
                        )}
                    </div>

                    {/* Week Filter */}
                    <div className="flex-1 w-full space-y-2 relative">
                        <label className="text-sm font-semibold text-blue-400">Filtrar por Semana</label>
                        <div 
                            className="w-full bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg p-2.5 flex justify-between items-center cursor-pointer hover:border-blue-500 transition-colors"
                            onClick={() => setActiveTimeDropdown(activeTimeDropdown === 'week' ? null : 'week')}
                        >
                            <span className="truncate">{selectedWeeks.length === 0 ? 'Todas las semanas' : `${selectedWeeks.length} semanas`}</span>
                            <Search className="w-4 h-4 text-[hsl(var(--color-text-muted))]" />
                        </div>
                        {activeTimeDropdown === 'week' && (
                            <>
                                <div className="fixed inset-0 z-20" onClick={() => setActiveTimeDropdown(null)} />
                                <div className="absolute top-full left-0 w-full mt-2 bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg shadow-xl z-30 max-h-64 overflow-y-auto p-2">
                                    {timeOptions.weeks.map(w => (
                                        <label key={w} className="flex items-center gap-3 p-2 hover:bg-blue-500/10 rounded cursor-pointer transition-colors group">
                                            <input type="checkbox" checked={selectedWeeks.includes(w)} onChange={() => setSelectedWeeks(prev => prev.includes(w) ? prev.filter(v => v !== w) : [...prev, w])} className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                                            <span className="text-sm truncate group-hover:text-blue-300">Semana {w}</span>
                                        </label>
                                    ))}
                                </div>
                            </>
                        )}
                    </div>

                    {/* Day Filter */}
                    <div className="flex-1 w-full space-y-2 relative">
                        <label className="text-sm font-semibold text-blue-400">Filtrar por Día</label>
                        <div 
                            className="w-full bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg p-2.5 flex justify-between items-center cursor-pointer hover:border-blue-500 transition-colors"
                            onClick={() => setActiveTimeDropdown(activeTimeDropdown === 'day' ? null : 'day')}
                        >
                            <span className="truncate">{selectedDays.length === 0 ? 'Todos los días' : `${selectedDays.length} días`}</span>
                            <Search className="w-4 h-4 text-[hsl(var(--color-text-muted))]" />
                        </div>
                        {activeTimeDropdown === 'day' && (
                            <>
                                <div className="fixed inset-0 z-20" onClick={() => setActiveTimeDropdown(null)} />
                                <div className="absolute top-full left-0 w-full mt-2 bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg shadow-xl z-30 max-h-64 overflow-y-auto p-2">
                                    {timeOptions.days.map(d => (
                                        <label key={d} className="flex items-center gap-3 p-2 hover:bg-blue-500/10 rounded cursor-pointer transition-colors group">
                                            <input type="checkbox" checked={selectedDays.includes(d)} onChange={() => setSelectedDays(prev => prev.includes(d) ? prev.filter(v => v !== d) : [...prev, d])} className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                                            <span className="text-sm truncate group-hover:text-blue-300">{d}</span>
                                        </label>
                                    ))}
                                </div>
                            </>
                        )}
                    </div>

                    <button 
                        onClick={clearFilters}
                        className="px-6 py-2.5 rounded-lg border border-[hsl(var(--color-border))] hover:bg-red-500/10 hover:text-red-400 hover:border-red-500/50 transition-all font-bold whitespace-nowrap h-[46px]"
                    >
                        Limpiar Filtros
                    </button>
                </div>
            </div>

            {/* Charts Section */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {!loading && paretoKeys.map((item) => {
                    const { xStr, yBars, yPareto } = generateParetoData(item.key)
                    if (yBars.length === 0) return null;

                    return (
                        <div key={item.key} className="card p-4 hover:shadow-lg transition-shadow border border-[hsl(var(--color-border))]">
                            <h3 className="text-lg font-semibold mb-2">Costos por {item.title}</h3>
                            <Plot
                                data={[
                                    {
                                        x: xStr,
                                        y: yBars,
                                        type: 'bar',
                                        name: 'Costo (USD)',
                                        marker: { color: '#a855f7' }, // Purple-500
                                        yaxis: 'y1'
                                    },
                                    {
                                        x: xStr,
                                        y: yPareto,
                                        type: 'scatter',
                                        mode: 'lines+markers',
                                        name: 'Acumulado %',
                                        marker: { color: '#f97316' }, // Orange-500
                                        line: { width: 3 },
                                        yaxis: 'y2'
                                    }
                                ]}
                                layout={{
                                    autosize: true,
                                    margin: { l: 50, r: 50, t: 30, b: 120 },
                                    showlegend: false,
                                    xaxis: { tickangle: 45 },
                                    yaxis: { title: { text: 'USD' }, rangemode: 'tozero' },
                                    yaxis2: { 
                                        title: { text: 'Porcentaje %' },
                                        overlaying: 'y', 
                                        side: 'right', 
                                        range: [0, 105] 
                                    },
                                    paper_bgcolor: 'transparent',
                                    plot_bgcolor: 'transparent',
                                    font: { color: 'hsl(var(--color-text))' }
                                }}
                                useResizeHandler={true}
                                style={{ width: '100%', height: '400px' }}
                                config={{ displayModeBar: false }}
                            />
                        </div>
                    )
                })}
            </div>

            {/* Data Table */}
            <div className="card p-6 overflow-hidden">
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-4 gap-4">
                    <h2 className="text-xl font-semibold">Detalle de Registros RyR</h2>
                    <div className="relative">
                        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-[hsl(var(--color-text-muted))] w-4 h-4" />
                        <input 
                            type="text" 
                            placeholder="Buscar en la tabla..." 
                            value={globalFilter}
                            onChange={e => setGlobalFilter(e.target.value)}
                            className="pl-10 pr-4 py-2 w-full md:w-64 bg-[hsl(var(--color-bg-secondary))] border border-[hsl(var(--color-border))] rounded-lg focus:outline-none focus:ring-2 focus:ring-[hsl(var(--color-primary))]"
                        />
                    </div>
                </div>

                <div className="overflow-x-auto rounded-lg border border-[hsl(var(--color-border))]">
                    <table className="w-full text-sm">
                        <thead className="bg-[hsl(var(--color-bg-secondary))] sticky top-0 z-10">
                            <tr className="border-b border-[hsl(var(--color-border))]">
                                <th className="text-left p-3 whitespace-nowrap">Fecha Rechazo</th>
                                <th className="text-left p-3 whitespace-nowrap">Hora Rechazo</th>
                                <th className="text-left p-3 whitespace-nowrap">Orden</th>
                                <th className="text-left p-3 whitespace-nowrap">Material</th>
                                <th className="text-left p-3 whitespace-nowrap">Pieza</th>
                                <th className="text-left p-3 whitespace-nowrap">Puesto Trabajo</th>
                                <th className="text-left p-3 whitespace-nowrap">Modelo</th>
                                <th className="text-left p-3 whitespace-nowrap">Defecto</th>
                                <th className="text-left p-3 whitespace-nowrap">Origen</th>
                                <th className="text-left p-3 whitespace-nowrap">Tipo</th>
                                <th className="text-left p-3 whitespace-nowrap">Formu</th>
                                <th className="text-left p-3 whitespace-nowrap">Turno</th>
                                <th className="text-left p-3 whitespace-nowrap">Capitán Hornos</th>
                                <th className="text-right p-3 whitespace-nowrap">Costo USD</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loading ? (
                                <tr>
                                    <td colSpan={14} className="p-8 text-center text-[hsl(var(--color-text-muted))]">
                                        Cargando datos...
                                    </td>
                                </tr>
                            ) : filteredData.length === 0 ? (
                                <tr>
                                    <td colSpan={14} className="p-8 text-center text-[hsl(var(--color-text-muted))]">
                                        No se encontraron resultados
                                    </td>
                                </tr>
                            ) : (
                                filteredData.map((row, i) => (
                                    <tr key={i} className="border-b border-[hsl(var(--color-border))]/50 hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors">
                                        <td className="p-3 whitespace-nowrap">{row.FECHA_RECHAZO}</td>
                                        <td className="p-3 whitespace-nowrap">{row.HORA_RECHAZO}</td>
                                        <td className="p-3 whitespace-nowrap">{row.ORDEN}</td>
                                        <td className="p-3 min-w-[300px]">{row.ZFER} - {row.DESC_MATERIAL}</td>
                                        <td className="p-3 whitespace-nowrap">{row.PIEZA}</td>
                                        <td className="p-3 whitespace-nowrap">{row.PUESTO_TRABAJO}</td>
                                        <td className="p-3 whitespace-nowrap">{row.VehModel} ({row.CLAVE_MODELO})</td>
                                        <td className="p-3 whitespace-nowrap">{row.DESC_DEFECTO}</td>
                                        <td className="p-3 whitespace-nowrap">{row.DESC_ORIGEN}</td>
                                        <td className="p-3 whitespace-nowrap">{row.TIPO}</td>
                                        <td className="p-3 whitespace-nowrap">{row.FORMU}</td>
                                        <td className="p-3 whitespace-nowrap">{row.Turno}</td>
                                        <td className="p-3 whitespace-nowrap">{row.CapitanHornos}</td>
                                        <td className="p-3 text-right font-medium text-orange-400 whitespace-nowrap">
                                            {Number(row.CostoRechazoUSD || 0).toLocaleString('en-US', { style: 'currency', currency: 'USD' })}
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
            </div>
            
        </div>
    )
}
