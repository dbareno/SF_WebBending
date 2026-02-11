import { useState } from 'react'
import { BarChart2, PieChart, Activity, Layers } from 'lucide-react'
import { motion } from 'framer-motion'

type ReportType = 'informe_hornos' | 'piezas_planta' | 'oee_hornos' | 'yield_ryr'

export default function PowerBI() {
    const [activeTab, setActiveTab] = useState<ReportType>('informe_hornos')

    const reports = {
        informe_hornos: {
            title: 'Informe Hornos',
            url: 'https://app.powerbi.com/reportEmbed?reportId=15f46180-e2c2-405e-a981-b211d1e93468&autoAuth=true&ctid=10f1df46-3600-406b-8233-aa54d28fe447',
            icon: BarChart2
        },
        piezas_planta: {
            title: 'Piezas Planta',
            url: 'https://app.powerbi.com/reportEmbed?reportId=b8382481-0048-4d2a-bf74-288398ff3782&autoAuth=true&ctid=10f1df46-3600-406b-8233-aa54d28fe447',
            icon: Layers
        },
        oee_hornos: {
            title: 'OEE Hornos',
            url: 'https://app.powerbi.com/reportEmbed?reportId=d0bc78f3-293f-4f0e-b7a5-1041da58cfaa&autoAuth=true&ctid=10f1df46-3600-406b-8233-aa54d28fe447',
            icon: Activity
        },
        yield_ryr: {
            title: 'Yield RyR',
            url: 'https://app.powerbi.com/reportEmbed?reportId=913a8fec-99ae-4721-9acd-7f58a091b19e&autoAuth=true&ctid=10f1df46-3600-406b-8233-aa54d28fe447',
            icon: PieChart
        }
    }

    return (
        <div className="space-y-6 h-[calc(100vh-100px)] flex flex-col">
            {/* Header */}
            <div>
                <h1 className="text-3xl font-bold gradient-text">Reportes Power BI</h1>
                <p className="text-[hsl(var(--color-text-secondary))] mt-1">
                    Visualización de indicadores clave de desempeño
                </p>
            </div>

            {/* Tabs */}
            <div className="flex gap-4 border-b border-[hsl(var(--color-border))]">
                {Object.entries(reports).map(([key, report]) => {
                    const Icon = report.icon
                    const isActive = activeTab === key
                    return (
                        <button
                            key={key}
                            onClick={() => setActiveTab(key as ReportType)}
                            className={`pb-3 px-4 border-b-2 transition-all flex items-center gap-2 ${isActive
                                    ? 'border-[hsl(var(--color-primary))] text-[hsl(var(--color-primary))] font-medium'
                                    : 'border-transparent text-[hsl(var(--color-text-muted))] hover:text-[hsl(var(--color-text))]'
                                }`}
                        >
                            <Icon className="w-4 h-4" />
                            {report.title}
                        </button>
                    )
                })}
            </div>

            {/* Report Container */}
            <motion.div
                key={activeTab}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3 }}
                className="flex-1 bg-white rounded-lg shadow-sm overflow-hidden border border-[hsl(var(--color-border))]"
            >
                <iframe
                    title={reports[activeTab].title}
                    width="100%"
                    height="100%"
                    src={reports[activeTab].url}
                    frameBorder="0"
                    allowFullScreen={true}
                ></iframe>
            </motion.div>
        </div>
    )
}
