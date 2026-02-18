import { useState, useEffect } from 'react'
import Plot from 'react-plotly.js'
import {
    RefreshCw,
    AlertTriangle,
    Clock,
    Package,
    LayoutList,
    Search,
    Wrench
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
                    {activeTab === 'status' && (
                        <button
                            onClick={fetchData}
                            disabled={loading}
                            className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition disabled:opacity-50"
                        >
                            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                            Refrescar Datos
                        </button>
                    )}
                </div>
            </div>

            {/* Buffer Smart Placeholder */}
            {activeTab === 'smart' && (
                <div className="flex flex-col items-center justify-center bg-white rounded-xl shadow-sm p-16 text-center space-y-6">
                    <div className="p-6 bg-blue-50 rounded-full">
                        <Wrench className="w-16 h-16 text-blue-400" />
                    </div>
                    <div>
                        <h2 className="text-2xl font-bold text-gray-700 mb-2">Buffer Smart</h2>
                        <p className="text-gray-500 text-lg">Se está trabajando en este servicio. 🙂</p>
                    </div>
                    <span className="inline-block bg-yellow-100 text-yellow-800 text-sm font-medium px-4 py-1.5 rounded-full border border-yellow-200">
                        Próximamente
                    </span>
                </div>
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
