import { useState } from 'react'
import {
    Database,
    Search,
    FileSearch,
    Grid3x3,
    Loader2,
    AlertCircle,
    PackageSearch
} from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import api from '../lib/api'

// Types
interface SearchRequest {
    value: number
    search_type: 'op' | 'zfer' | 'auto'
}

interface SearchResponse {
    success: boolean
    search_type: string
    search_value: number
    dataframes: Record<string, any[]>
    drawing_base64: string | null
    message: string | null
}

export default function ConsultaSAP() {
    const [searchType, setSearchType] = useState<'op' | 'zfer'>('zfer')
    const [searchValue, setSearchValue] = useState('')
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [searchResult, setSearchResult] = useState<SearchResponse | null>(null)
    const [selectedDataframe, setSelectedDataframe] = useState<string | null>(null)

    const handleSearch = async () => {
        if (!searchValue.trim()) {
            setError('Por favor ingresa un valor para buscar')
            return
        }

        setLoading(true)
        setError(null)
        setSearchResult(null)
        setSelectedDataframe(null)

        try {
            const response = await api.post('/sap/search', {
                value: parseInt(searchValue),
                search_type: searchType
            } as SearchRequest)

            const data: SearchResponse = response.data
            setSearchResult(data)

            // Si no hay datos, mostrar mensaje
            if (!data.dataframes || Object.keys(data.dataframes).length === 0) {
                setError(data.message || 'No se encontraron datos')
            }
        } catch (err: any) {
            setError(err.response?.data?.detail || err.message || 'Error al realizar la búsqueda')
        } finally {
            setLoading(false)
        }
    }

    const handleKeyPress = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter') {
            handleSearch()
        }
    }

    const dataframeKeys = searchResult?.dataframes ? Object.keys(searchResult.dataframes) : []

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Consulta SAP</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Consulta de información del sistema SAP por ORDEN o ZFER
                    </p>
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-500/10 border border-blue-500/20">
                    <Database className="w-5 h-5 text-blue-400" />
                    <span className="text-sm font-medium text-blue-400">Sistema ERP</span>
                </div>
            </div>

            {/* Search Section */}
            <div className="card p-6">
                <div className="space-y-4">
                    {/* Search Type Toggle */}
                    <div>
                        <label className="text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2 block">
                            Tipo de Consulta
                        </label>
                        <div className="flex gap-2">
                            <button
                                onClick={() => setSearchType('op')}
                                className={`flex-1 px-4 py-3 rounded-lg font-medium transition-all ${searchType === 'op'
                                    ? 'bg-[hsl(var(--color-primary))] text-white shadow-lg'
                                    : 'bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-elevated))]'
                                    }`}
                            >
                                <div className="flex items-center justify-center gap-2">
                                    <PackageSearch className="w-5 h-5" />
                                    <span>ORDEN</span>
                                </div>
                            </button>
                            <button
                                onClick={() => setSearchType('zfer')}
                                className={`flex-1 px-4 py-3 rounded-lg font-medium transition-all ${searchType === 'zfer'
                                    ? 'bg-[hsl(var(--color-primary))] text-white shadow-lg'
                                    : 'bg-[hsl(var(--color-bg-tertiary))] text-[hsl(var(--color-text-secondary))] hover:bg-[hsl(var(--color-bg-elevated))]'
                                    }`}
                            >
                                <div className="flex items-center justify-center gap-2">
                                    <FileSearch className="w-5 h-5" />
                                    <span>ZFER</span>
                                </div>
                            </button>
                        </div>
                    </div>

                    {/* Search Input */}
                    <div>
                        <label className="text-sm font-medium text-[hsl(var(--color-text-secondary))] mb-2 block">
                            Número de {searchType === 'op' ? 'Orden' : 'ZFER'}
                        </label>
                        <div className="flex gap-3">
                            <input
                                type="number"
                                value={searchValue}
                                onChange={(e) => setSearchValue(e.target.value)}
                                onKeyPress={handleKeyPress}
                                placeholder={`Ingresa el número de ${searchType === 'op' ? 'orden' : 'ZFER'}`}
                                className="flex-1 px-4 py-3 rounded-lg bg-[hsl(var(--color-bg-tertiary))] border border-[hsl(var(--color-border))] focus:border-[hsl(var(--color-primary))] focus:outline-none transition-colors"
                            />
                            <button
                                onClick={handleSearch}
                                disabled={loading}
                                className="btn btn-primary px-8 flex items-center gap-2"
                            >
                                {loading ? (
                                    <>
                                        <Loader2 className="w-5 h-5 animate-spin" />
                                        <span>Buscando...</span>
                                    </>
                                ) : (
                                    <>
                                        <Search className="w-5 h-5" />
                                        <span>Buscar</span>
                                    </>
                                )}
                            </button>
                        </div>
                    </div>

                    {/* Error Message */}
                    <AnimatePresence>
                        {error && (
                            <motion.div
                                initial={{ opacity: 0, y: -10 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, y: -10 }}
                                className="flex items-center gap-2 p-4 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400"
                            >
                                <AlertCircle className="w-5 h-5 flex-shrink-0" />
                                <span>{error}</span>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </div>
            </div>

            {/* Results Section */}
            <AnimatePresence mode="wait">
                {searchResult && !error && (
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -20 }}
                        className="space-y-6"
                    >
                        {/* Drawing Section */}
                        {searchResult.drawing_base64 && (
                            <motion.div
                                initial={{ opacity: 0, scale: 0.95 }}
                                animate={{ opacity: 1, scale: 1 }}
                                className="card p-6"
                            >
                                <h2 className="text-xl font-semibold mb-4">Plano Técnico</h2>
                                <div className="rounded-lg overflow-hidden bg-[hsl(var(--color-bg-tertiary))] p-4">
                                    <img
                                        src={`data:image/png;base64,${searchResult.drawing_base64}`}
                                        alt="Plano Técnico"
                                        className="w-full h-auto"
                                    />
                                </div>
                            </motion.div>
                        )}

                        {/* DataFrames Tiles */}
                        {dataframeKeys.length > 0 && (
                            <div className="card p-6">
                                <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
                                    <Grid3x3 className="w-5 h-5" />
                                    Datos Disponibles
                                </h2>
                                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                                    {dataframeKeys.map((key, index) => (
                                        <motion.button
                                            key={key}
                                            initial={{ opacity: 0, scale: 0.9 }}
                                            animate={{ opacity: 1, scale: 1 }}
                                            transition={{ delay: index * 0.05 }}
                                            onClick={() => setSelectedDataframe(key)}
                                            className={`p-4 rounded-lg text-left transition-all ${selectedDataframe === key
                                                ? 'bg-gradient-to-br from-blue-500 to-blue-600 text-white shadow-lg scale-105'
                                                : 'bg-[hsl(var(--color-bg-tertiary))] hover:bg-[hsl(var(--color-bg-elevated))] border border-[hsl(var(--color-border))] hover:border-[hsl(var(--color-primary))]'
                                                }`}
                                        >
                                            <div className="flex items-center gap-2 mb-1">
                                                <Database className="w-4 h-4" />
                                                <span className="text-xs opacity-80">
                                                    {searchResult.dataframes[key].length} registros
                                                </span>
                                            </div>
                                            <p className="font-medium text-sm line-clamp-2">{key}</p>
                                        </motion.button>
                                    ))}
                                </div>
                            </div>
                        )}

                        {/* Selected DataFrame Table */}
                        <AnimatePresence mode="wait">
                            {selectedDataframe && searchResult.dataframes[selectedDataframe] && (
                                <motion.div
                                    key={selectedDataframe}
                                    initial={{ opacity: 0, y: 20 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    exit={{ opacity: 0, y: -20 }}
                                    className="card p-6"
                                >
                                    <h2 className="text-xl font-semibold mb-4">{selectedDataframe}</h2>
                                    <div className="overflow-x-auto">
                                        <DataFrameTable data={searchResult.dataframes[selectedDataframe]} />
                                    </div>
                                </motion.div>
                            )}
                        </AnimatePresence>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Empty State */}
            {!searchResult && !loading && !error && (
                <div className="card p-12">
                    <div className="text-center">
                        <div className="w-20 h-20 rounded-full bg-blue-500/10 flex items-center justify-center mx-auto mb-6">
                            <Database className="w-10 h-10 text-blue-400" />
                        </div>
                        <h3 className="text-xl font-semibold mb-2">Consulta SAP</h3>
                        <p className="text-[hsl(var(--color-text-secondary))]">
                            Selecciona el tipo de consulta e ingresa el número para comenzar
                        </p>
                    </div>
                </div>
            )}
        </div>
    )
}

// DataFrameTable Component
interface DataFrameTableProps {
    data: any[]
}

function DataFrameTable({ data }: DataFrameTableProps) {
    if (!data || data.length === 0) {
        return (
            <div className="text-center py-8 text-[hsl(var(--color-text-secondary))]">
                No hay datos disponibles
            </div>
        )
    }

    const columns = Object.keys(data[0])

    return (
        <div className="min-w-full">
            <table className="w-full">
                <thead>
                    <tr className="border-b border-[hsl(var(--color-border))]">
                        {columns.map((col) => (
                            <th
                                key={col}
                                className="px-4 py-3 text-left text-xs font-semibold text-[hsl(var(--color-text-secondary))] uppercase tracking-wider bg-[hsl(var(--color-bg-tertiary))] first:rounded-tl-lg last:rounded-tr-lg"
                            >
                                {col}
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {data.map((row, rowIndex) => (
                        <motion.tr
                            key={rowIndex}
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            transition={{ delay: rowIndex * 0.02 }}
                            className="border-b border-[hsl(var(--color-border))] hover:bg-[hsl(var(--color-bg-tertiary))] transition-colors"
                        >
                            {columns.map((col) => (
                                <td
                                    key={col}
                                    className="px-4 py-3 text-sm text-[hsl(var(--color-text-primary))]"
                                >
                                    {row[col] !== null && row[col] !== undefined
                                        ? String(row[col])
                                        : '-'}
                                </td>
                            ))}
                        </motion.tr>
                    ))}
                </tbody>
            </table>
        </div>
    )
}
