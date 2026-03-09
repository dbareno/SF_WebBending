import { Settings } from 'lucide-react'

export default function Production() {
    return (
        <div className="flex flex-col items-center justify-center min-h-[70vh] gap-6 text-center">
            <div className="relative w-24 h-24">
                <div className="absolute inset-0 rounded-full border-4 border-[hsl(var(--color-border))]" />
                <div className="absolute inset-0 flex items-center justify-center">
                    <Settings className="w-8 h-8 text-[hsl(var(--color-text-muted))] animate-spin-slow" />
                </div>
            </div>
            <div className="max-w-md">
                <h1 className="text-3xl font-bold gradient-text mb-4">Producción</h1>
                <div className="bg-[hsl(var(--color-bg-tertiary))] p-6 rounded-xl border border-[hsl(var(--color-border))]">
                    <p className="text-xl font-medium text-[hsl(var(--color-text))]">
                        🚧 Funcionalidad en construcción 🚧
                    </p>
                    <p className="text-sm mt-3 text-[hsl(var(--color-text-secondary))]">
                        Se está trabajando en esta funcionalidad. Próximamente el dashboard de producción en línea estará disponible.
                    </p>
                </div>
            </div>
        </div>
    )
}
