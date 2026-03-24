import React, { useState, useEffect } from 'react';
import { 
    ClipboardList, X, CheckCircle, Clock, 
    Loader2, RefreshCw
} from 'lucide-react';
import api from '../lib/api';

export interface CargueTurnoData {
    cargue_unico: string;
    horno: string;
    tipo_cargue: string;
    operario_id: string;
    operario_nombre: string;
    piezas: number;
    ordenes: string[];
    sap_enviado: boolean;
    fecha_sap: string | null;
    fecha_registro: string | null;
}

export const CarguesTurnoPanel: React.FC = () => {
    const [isOpen, setIsOpen] = useState(false);
    const [cargues, setCargues] = useState<CargueTurnoData[]>([]);
    const [loading, setLoading] = useState(false);
    const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

    const fetchCargues = async (showLoader = false) => {
        if (showLoader) setLoading(true);
        try {
            const { data } = await api.get('/buffer/smart/cargues-turno');
            setCargues(data || []);
            setLastUpdate(new Date());
        } catch (error) {
            console.error("Error fetching cargues del turno", error);
        } finally {
            if (showLoader) setLoading(false);
        }
    };

    // Refrescar cada 2 minutos automáticamente
    useEffect(() => {
        fetchCargues(true);
        const inter = setInterval(() => fetchCargues(false), 2 * 60 * 1000);
        return () => clearInterval(inter);
    }, []);

    const togglePanel = () => {
        setIsOpen(!isOpen);
        if (!isOpen) { fetchCargues(true); }
    };

    return (
        <>
            {/* FLOATING ACTION BUTTON */}
            <div className="fixed bottom-6 right-6 z-40 flex flex-col items-end gap-2 text-sm">
                {lastUpdate && (
                    <span className="text-[10px] text-gray-400 bg-white/80 px-2 py-0.5 rounded shadow-sm">
                        {'Actualizado ' + lastUpdate.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}
                    </span>
                )}
                <button
                    onClick={togglePanel}
                    className="relative flex items-center justify-center p-4 bg-indigo-600 text-white rounded-full shadow-lg hover:shadow-xl hover:bg-indigo-700 hover:-translate-y-1 transition-all duration-200 group focus:outline-none focus:ring-4 focus:ring-indigo-300"
                    title="Cargues registrados en este turno"
                >
                    <ClipboardList className="w-6 h-6" />
                    
                    {cargues.length > 0 && (
                        <span className="absolute -top-1 -right-1 bg-red-500 text-white text-[10px] font-bold w-5 h-5 flex items-center justify-center rounded-full border-2 border-white shadow-sm">
                            {cargues.length}
                        </span>
                    )}
                </button>
            </div>

            {/* OVERLAY */}
            <div 
                className={`fixed inset-0 bg-gray-900/20 backdrop-blur-sm z-50 transition-opacity duration-300 ${isOpen ? 'opacity-100' : 'opacity-0 pointer-events-none'}`}
                onClick={() => setIsOpen(false)}
            />

            {/* SLIDE-OUT PANEL */}
            <div className={`fixed top-0 right-0 bottom-0 w-full md:w-[480px] bg-white shadow-2xl z-50 transform transition-transform duration-300 ease-in-out ${isOpen ? 'translate-x-0' : 'translate-x-full'} flex flex-col`}>
                
                {/* HEADER */}
                <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 bg-gray-50/80">
                    <div className="flex items-center gap-3">
                        <div className="p-2 bg-indigo-100 text-indigo-600 rounded-lg">
                            <ClipboardList className="w-5 h-5" />
                        </div>
                        <div>
                            <h2 className="text-lg font-bold text-gray-800">Cargues del Turno</h2>
                            <p className="text-xs text-gray-500 font-medium tracking-wide">
                                Turno lógico actual local
                            </p>
                        </div>
                    </div>
                    
                    <div className="flex items-center gap-2">
                        <button 
                            onClick={() => fetchCargues(true)}
                            disabled={loading}
                            className="p-1.5 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-md transition"
                            title="Actualizar ahora"
                        >
                            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-indigo-400' : ''}`} />
                        </button>
                        <button 
                            onClick={() => setIsOpen(false)}
                            className="p-1.5 text-gray-400 hover:text-gray-700 hover:bg-gray-200 rounded-md transition"
                        >
                            <X className="w-5 h-5" />
                        </button>
                    </div>
                </div>

                {/* CONTENT */}
                <div className="flex-1 overflow-y-auto bg-gray-50/30 p-4 space-y-3">
                    {loading && cargues.length === 0 ? (
                        <div className="flex flex-col items-center justify-center h-40 text-gray-400 gap-3">
                            <Loader2 className="w-6 h-6 animate-spin text-indigo-400" />
                            <p className="text-sm font-medium">Buscando cargues del turno...</p>
                        </div>
                    ) : cargues.length === 0 ? (
                        <div className="flex flex-col items-center justify-center h-40 text-gray-400 gap-3 bg-white rounded-xl border border-dashed border-gray-200 p-6">
                            <div className="p-3 bg-gray-50 rounded-full">
                                <ClipboardList className="w-6 h-6 text-gray-300" />
                            </div>
                            <div className="text-center">
                                <p className="text-sm font-bold text-gray-600">Sin registros</p>
                                <p className="text-xs mt-1">No hay cargues registrados en el turno actual.</p>
                            </div>
                        </div>
                    ) : (
                        cargues.map((cargue) => (
                            <div key={cargue.cargue_unico} className="bg-white rounded-xl border border-gray-200 shadow-sm p-4 hover:shadow-md transition-shadow group">
                                <div className="flex items-start justify-between mb-3">
                                    <div>
                                        <h3 className="text-sm font-bold text-gray-800 flex items-center gap-2">
                                            {cargue.horno}
                                            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-gray-100 text-gray-600 tracking-wide uppercase">
                                                {cargue.tipo_cargue}
                                            </span>
                                        </h3>
                                        <p className="text-xs text-gray-400 font-mono mt-1" title={cargue.cargue_unico}>
                                            {cargue.cargue_unico.split('-').slice(0, 2).join('-')}…
                                        </p>
                                    </div>
                                    <div className="text-right">
                                        <p className="text-xs font-bold text-gray-700">{cargue.operario_nombre}</p>
                                        <p className="text-[10px] text-gray-400 font-mono">{cargue.operario_id}</p>
                                    </div>
                                </div>
                                
                                {/* OPs List */}
                                {cargue.ordenes && cargue.ordenes.length > 0 && (
                                    <div className="my-2 flex flex-wrap gap-1">
                                        {cargue.ordenes.map((op) => (
                                            <span key={op} className="font-mono text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 px-1.5 py-0.5 rounded">
                                                {op}
                                            </span>
                                        ))}
                                    </div>
                                )}

                                <div className="flex items-center justify-between pt-3 border-t border-gray-100">
                                    <p className="text-xs text-gray-500 font-medium">
                                        Subido: {cargue.fecha_registro}
                                    </p>
                                    {cargue.sap_enviado ? (
                                        <span className="flex items-center gap-1 text-[10px] font-bold text-green-700 bg-green-50 px-2 py-1 rounded-full border border-green-200">
                                            <CheckCircle className="w-3 h-3" />
                                            En SAP ({cargue.fecha_sap})
                                        </span>
                                    ) : (
                                        <span className="flex items-center gap-1 text-[10px] font-bold text-amber-700 bg-amber-50 px-2 py-1 rounded-full border border-amber-200">
                                            <Clock className="w-3 h-3" /> 
                                            Pendiente MACRO
                                        </span>
                                    )}
                                </div>
                            </div>
                        ))
                    )}
                </div>
                
                {/* FOOTER */}
                <div className="px-6 py-4 bg-gray-50 border-t border-gray-200 text-center">
                    <p className="text-[10px] text-gray-400 font-medium leading-relaxed">
                        Actualización de registros cada 2 min. La MACRO de SAP corre típicamente 
                        a las <span className="font-bold">:00, :15, :30, :45</span> de cada hora.
                    </p>
                </div>
            </div>
        </>
    );
};
