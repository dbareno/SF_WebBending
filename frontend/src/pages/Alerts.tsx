import { AlertTriangle, Hammer } from 'lucide-react'
import { motion } from 'framer-motion'

export default function Alerts() {
    return (
        <div className="flex flex-col items-center justify-center min-h-[70vh] gap-6 text-center">
            <motion.div 
                initial={{ scale: 0.8, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                className="relative w-24 h-24"
            >
                <div className="absolute inset-0 rounded-full border-4 border-yellow-500/20" />
                <div className="absolute inset-0 flex items-center justify-center">
                    <AlertTriangle className="w-12 h-12 text-yellow-500 animate-pulse" />
                </div>
                <motion.div 
                    animate={{ rotate: [0, -20, 0] }}
                    transition={{ repeat: Infinity, duration: 1 }}
                    className="absolute -top-2 -right-2 bg-[hsl(var(--color-bg-secondary))] p-2 rounded-lg border border-[hsl(var(--color-border))] shadow-lg"
                >
                    <Hammer className="w-6 h-6 text-purple-400" />
                </motion.div>
            </motion.div>

            <div className="max-w-md">
                <h1 className="text-3xl font-bold gradient-text mb-4 text-yellow-500">Alertas del Sistema</h1>
                <div className="bg-[hsl(var(--color-bg-tertiary))] p-8 rounded-2xl border border-[hsl(var(--color-border))] shadow-xl backdrop-blur-sm relative overflow-hidden">
                    <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-yellow-500 via-purple-500 to-yellow-500" />
                    <p className="text-2xl font-black text-[hsl(var(--color-text))] mb-2">
                        🚧 EN CONSTRUCCIÓN 🚧
                    </p>
                    <p className="text-[hsl(var(--color-text-secondary))] leading-relaxed">
                        Estamos integrando el motor de inteligencia artificial con los sensores de planta para generar alertas proactivas en tiempo real. 
                    </p>
                    <div className="mt-6 pt-6 border-t border-[hsl(var(--color-border))]/50">
                        <p className="text-sm font-medium text-yellow-500/80 italic">
                            Próximamente disponible para todos los usuarios.
                        </p>
                    </div>
                </div>
            </div>
        </div>
    )
}
