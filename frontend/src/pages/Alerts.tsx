import { useState } from 'react'
import { AlertTriangle, Hammer, Droplets, Database } from 'lucide-react'
import { motion } from 'framer-motion'
import { format } from 'date-fns'
import { MoldsReviewContent, MoldData } from '../components/MoldsReviewContent'
import { HornosReconciliationContent } from '../components/HornosReconciliationContent'

type AlertTab = 'moldes' | 'agua' | 'hornos'

export default function Alerts() {
    const [activeTab, setActiveTab] = useState<AlertTab>('moldes')
    const [moldsAlertCount, setMoldsAlertCount] = useState<number>(0)
    const [hornosAlertCount, setHornosAlertCount] = useState<number>(0)

    const handleMoldsDataLoaded = (data: MoldData[]) => {
        const alts = data.filter(d => d.estadoContador === 'ALERTA').length
        setMoldsAlertCount(alts)
    }

    return (
        <div className="space-y-6">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold gradient-text">Alertas del Sistema</h1>
                    <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                        Centro de monitoreo de alertas y notificaciones de planta
                    </p>
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-yellow-500/10 border border-yellow-500/20">
                    <AlertTriangle className="w-5 h-5 text-yellow-500" />
                    <span className="text-sm font-medium text-yellow-600">Centro de Alertas</span>
                </div>
            </div>

            {/* Dashboard General */}
            <div className="card p-6">
                <div className="flex items-center justify-between mb-6">
                    <h2 className="text-xl font-semibold">Dashboard General de Alertas - {format(new Date(), 'dd/MM/yyyy')}</h2>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    {/* Alertas Moldes */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="bg-red-500/10 border border-red-500/20 rounded-lg p-4"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center">
                                <Hammer className="w-6 h-6 text-red-500" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Total Alertas Moldes</p>
                                <p className="text-2xl font-bold text-red-500">{moldsAlertCount}</p>
                                <p className="text-xs text-red-400">Herramentales en estado Alerta</p>
                            </div>
                        </div>
                    </motion.div>

                    {/* Alertas Prueba de Agua */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.1 }}
                        className="bg-blue-500/10 border border-blue-500/20 rounded-lg p-4 opacity-70"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-blue-500/20 flex items-center justify-center">
                                <Droplets className="w-6 h-6 text-blue-400" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Alertas Prueba de Agua</p>
                                <p className="text-2xl font-bold text-blue-400">0</p>
                                <p className="text-xs text-blue-300">🚧 Próximamente</p>
                            </div>
                        </div>
                    </motion.div>

                    {/* Alertas Hornos */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.2 }}
                        className="bg-orange-500/10 border border-orange-500/20 rounded-lg p-4"
                    >
                        <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-full bg-orange-500/20 flex items-center justify-center">
                                <Database className="w-6 h-6 text-orange-500" />
                            </div>
                            <div>
                                <p className="text-sm text-[hsl(var(--color-text-muted))]">Alerta registro de piezas</p>
                                <p className="text-2xl font-bold text-orange-500">{hornosAlertCount}</p>
                                <p className="text-xs text-orange-400">Piezas no registradas hoy</p>
                            </div>
                        </div>
                    </motion.div>
                </div>
            </div>

            {/* Selector de Pestañas */}
            <div className="flex gap-4 border-b border-[hsl(var(--color-border))] mb-6">
                <button
                    onClick={() => setActiveTab('moldes')}
                    className={`pb-3 px-1 border-b-2 transition-all ${activeTab === 'moldes'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Alertas de Moldes
                </button>
                <button
                    onClick={() => setActiveTab('agua')}
                    className={`pb-3 px-1 border-b-2 transition-all ${activeTab === 'agua'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Prueba de Agua
                </button>
                <button
                    onClick={() => setActiveTab('hornos')}
                    className={`pb-3 px-1 border-b-2 transition-all ${activeTab === 'hornos'
                        ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                        : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                        }`}
                >
                    Alerta registro de piezas
                </button>
            </div>

            {/* Contenido según Pestaña */}
            <div className="min-h-[500px]">
                <div className={activeTab === 'moldes' ? "block" : "hidden"}>
                    <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="card h-[700px] flex flex-col overflow-hidden"
                    >
                        <MoldsReviewContent 
                            isEmbedded={true}
                            onDataLoaded={handleMoldsDataLoaded} 
                        />
                    </motion.div>
                </div>

                <div className={activeTab === 'hornos' ? "block" : "hidden"}>
                    <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="card h-[700px] flex flex-col overflow-hidden"
                    >
                        <HornosReconciliationContent 
                            isEmbedded={true}
                            onDataLoaded={setHornosAlertCount}
                        />
                    </motion.div>
                </div>

                {activeTab === 'agua' && (
                    <div className="flex flex-col items-center justify-center py-20 text-center card h-[500px]">
                        <motion.div 
                            initial={{ scale: 0.8, opacity: 0 }}
                            animate={{ scale: 1, opacity: 1 }}
                            className="relative w-24 h-24 mb-6"
                        >
                            <div className="absolute inset-0 rounded-full border-4 border-yellow-500/20" />
                            <div className="absolute inset-0 flex items-center justify-center">
                                <AlertTriangle className="w-12 h-12 text-yellow-500 animate-pulse" />
                            </div>
                        </motion.div>
                        <h2 className="text-2xl font-bold mb-4 text-[hsl(var(--color-text))]">🚧 EN CONSTRUCCIÓN 🚧</h2>
                        <p className="text-[hsl(var(--color-text-secondary))] max-w-md">
                            Estamos trabajando para integrar esta funcionalidad. Estará disponible en futuras actualizaciones.
                        </p>
                    </div>
                )}
            </div>
        </div>
    )
}
