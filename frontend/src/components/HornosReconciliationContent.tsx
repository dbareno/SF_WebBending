import { useState, useEffect } from 'react';
import {
  Download,
  AlertTriangle,
  Loader2,
  AlertCircle,
  Database,
  Search
} from 'lucide-react';
import { motion } from 'framer-motion';
import * as XLSX from 'xlsx';
import api from '../lib/api';

// --- Types ---
export interface ExcepcionHorno {
  empleado: string;
  txt_material: string;
  orden: string;
  horno: string;
  fecha_hora: string;
  turno: string;
}

export interface HornosReconciliationData {
  fecha_inicio: string;
  fecha_fin: string;
  dia_inicio: string;
  dia_fin: string;
  total_origen_a: number;
  total_registrados_en_b: number;
  cumplimiento_label: string;
  porcentaje_cumplimiento: number;
  resumen_por_turno: any[];
  excepciones: ExcepcionHorno[];
}

interface HornosReconciliationContentProps {
  onDataLoaded?: (excepcionesCount: number) => void;
  isEmbedded?: boolean;
}

// --- Helper Functions ---
const formatDate = (dateStr: string | null) => {
  if (!dateStr) return 'N/A';
  const date = new Date(dateStr);
  return date.toLocaleString('es-CO', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit'
  });
};

const getToday = () => { const d = new Date(); return d.toISOString().split('T')[0]; };
const getYesterday = () => { const d = new Date(); d.setDate(d.getDate() - 1); return d.toISOString().split('T')[0]; };
const getLastWeek = () => { const d = new Date(); d.setDate(d.getDate() - 7); return d.toISOString().split('T')[0]; };

type DateFilterType = 'hoy' | 'ayer' | 'semana' | 'custom';

export function HornosReconciliationContent({ onDataLoaded, isEmbedded = false }: HornosReconciliationContentProps) {
  const [data, setData] = useState<HornosReconciliationData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  
  const [dateType, setDateType] = useState<DateFilterType>('hoy');
  const [customDate, setCustomDate] = useState(getToday());

  useEffect(() => {
    setIsLoading(true);
    let qInicio = getToday();
    let qFin = getToday();
    
    if (dateType === 'ayer') {
      qInicio = getYesterday();
      qFin = getYesterday();
    } else if (dateType === 'semana') {
      qInicio = getLastWeek();
      qFin = getToday();
    } else if (dateType === 'custom') {
      qInicio = customDate;
      qFin = customDate;
    }

    api.get(`/buffer/smart/hornos-reconciliacion?inicio=${qInicio}&fin=${qFin}`)
      .then(res => {
        const fetchedData = res.data;
        setData(fetchedData);
        if (onDataLoaded) {
          onDataLoaded(fetchedData.excepciones?.length || 0);
        }
      })
      .catch(err => {
        console.error('Error fetching hornos reconciliation data:', err);
        setData(null);
        if (onDataLoaded && dateType === 'hoy') onDataLoaded(0);
      })
      .finally(() => setIsLoading(false));
  }, [dateType, customDate, onDataLoaded]);

  // Handle Export XLSX
  const handleExportXlsx = () => {
    if (!data?.excepciones || data.excepciones.length === 0) return;

    const fecha = new Date().toLocaleDateString('es-CO', {
      day: '2-digit', month: '2-digit', year: 'numeric',
    }).replace(/\//g, '-');

    const wb = XLSX.utils.book_new();

    // ── Hoja 1: Excepciones (filas filtradas visibles) ──────────────────────
    const rowsExc = filteredExcepciones.map(e => ({
      'Orden (OP)':  e.orden,
      'Material':    e.txt_material,
      'Empleado':    e.empleado || 'No registrado',
      'Turno':       e.turno   || 'N/A',
      'Horno':       e.horno   || '-',
      'Fecha / Hora': e.fecha_hora,
    }));
    const wsExc = XLSX.utils.json_to_sheet(rowsExc);
    wsExc['!cols'] = [
      { wch: 14 }, { wch: 34 }, { wch: 30 }, { wch: 7 }, { wch: 8 }, { wch: 18 },
    ];
    XLSX.utils.book_append_sheet(wb, wsExc, 'Excepciones');

    // ── Hoja 2: Resumen por Turno ───────────────────────────────────────────
    if (data.resumen_por_turno && data.resumen_por_turno.length > 0) {
      const rowsRes = data.resumen_por_turno.map((t: any) => ({
        'Turno':        t.turno,
        'Total SAP':    t.total,
        'Registradas':  t.registrados,
        'Excepciones':  t.excepciones ?? (t.total - t.registrados),
        'Cumplimiento': t.total > 0
          ? `${Math.round((t.registrados / t.total) * 100)}%`
          : 'N/A',
      }));
      // Fila resumen global
      rowsRes.push({
        'Turno':        'TOTAL',
        'Total SAP':    data.total_origen_a,
        'Registradas':  data.total_registrados_en_b,
        'Excepciones':  data.total_origen_a - data.total_registrados_en_b,
        'Cumplimiento': `${data.porcentaje_cumplimiento}%`,
      });
      const wsRes = XLSX.utils.json_to_sheet(rowsRes);
      wsRes['!cols'] = [{ wch: 10 }, { wch: 12 }, { wch: 12 }, { wch: 12 }, { wch: 14 }];
      XLSX.utils.book_append_sheet(wb, wsRes, 'Resumen por Turno');
    }

    XLSX.writeFile(wb, `Alerta_RegistroPiezas_${data.fecha_inicio}_${data.fecha_fin || fecha}.xlsx`);
  };

  // Process data (Search)
  const filteredExcepciones = (data?.excepciones || []).filter(item => {
    if (!searchTerm) return true;
    const lowerSearch = searchTerm.toLowerCase();
    return (
      item.orden.toLowerCase().includes(lowerSearch) ||
      item.txt_material.toLowerCase().includes(lowerSearch) ||
      item.empleado.toLowerCase().includes(lowerSearch)
    );
  });

  return (
    <div className={`flex flex-col h-full bg-white ${!isEmbedded ? 'rounded-2xl shadow-2xl border border-gray-200 overflow-hidden' : ''}`}>
      {/* Header */}
      {!isEmbedded && (
        <div className="flex items-center justify-between p-6 border-b border-gray-100 bg-gray-50/50">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-red-50 rounded-xl border border-red-100">
              <AlertTriangle className="w-6 h-6 text-red-600" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-800">Alerta registro de piezas</h2>
              <p className="text-sm text-gray-500">Piezas no registradas en SmartBuffer</p>
            </div>
          </div>
        </div>
      )}

      {/* Controls & Summary */}
      <div className={`p-6 border-b border-gray-100 bg-white ${isEmbedded ? 'rounded-t-2xl' : ''}`}>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between mb-4">
          
          {/* Summary KPI */}
          <div className="flex items-center gap-4">
            <div className="flex flex-col">
              <span className="text-sm text-gray-500 font-medium">Cumplimiento General</span>
              <div className="flex items-end gap-2">
                <span className="text-2xl font-bold text-gray-800">
                  {data?.porcentaje_cumplimiento !== undefined ? `${data.porcentaje_cumplimiento}%` : '--%'}
                </span>
                <span className="text-sm text-gray-500 mb-1">
                  ({data?.cumplimiento_label || '0 de 0 registradas'})
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
             <button
              onClick={handleExportXlsx}
              disabled={!data?.excepciones || data.excepciones.length === 0}
              className="flex items-center gap-2 px-4 py-2 border rounded-xl text-sm font-semibold transition-all shadow-sm bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100 hover:border-emerald-300 disabled:opacity-50 disabled:cursor-not-allowed"
              title={`Exportar ${filteredExcepciones.length} excepci${filteredExcepciones.length !== 1 ? 'ones' : 'ón'} como Excel`}
             >
                <Download className="w-4 h-4" />
                Exportar Excel
             </button>
          </div>
        </div>

        {/* Date Filters & Search */}
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          <div className="flex flex-col sm:flex-row flex-1 gap-4 items-center">
            
            <div className="flex bg-gray-100 p-1 rounded-xl shadow-inner overflow-x-auto w-full sm:w-auto">
              <button
                onClick={() => setDateType('hoy')}
                className={`flex-1 sm:flex-none px-4 py-1.5 text-sm font-medium rounded-lg transition-all ${dateType === 'hoy' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
              >
                Hoy
              </button>
              <button
                onClick={() => setDateType('ayer')}
                className={`flex-1 sm:flex-none px-4 py-1.5 text-sm font-medium rounded-lg transition-all ${dateType === 'ayer' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
              >
                Ayer
              </button>
              <button
                onClick={() => setDateType('semana')}
                className={`flex-1 sm:flex-none px-4 py-1.5 text-sm font-medium rounded-lg transition-all ${dateType === 'semana' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
              >
                Última Sem.
              </button>
            </div>

            <div className="flex items-center gap-2 w-full sm:w-auto">
              <input 
                type="date"
                value={dateType === 'custom' ? customDate : ''}
                onChange={(e) => {
                   if(e.target.value) {
                     setCustomDate(e.target.value);
                     setDateType('custom');
                   }
                }}
                className={`py-1.5 px-3 bg-gray-50 border rounded-lg text-sm text-gray-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all ${dateType === 'custom' ? 'border-indigo-300 ring-2 ring-indigo-100' : 'border-gray-200'}`}
              />
            </div>

            <div className="relative flex-1 max-w-md w-full ml-auto">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
              <input 
                type="text"
                placeholder="Filtrar por OP, Material o Operario..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full py-1.5 pl-9 pr-3 bg-gray-50 border border-gray-200 rounded-lg text-sm text-gray-800 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Table */}
      <div className={`flex-1 overflow-auto bg-white custom-scrollbar ${isEmbedded ? 'rounded-b-2xl' : ''}`} style={{ minHeight: isEmbedded ? '400px' : 'auto' }}>
        <table className="w-full text-sm text-left align-middle border-collapse">
          <thead className="sticky top-0 z-10 text-xs text-gray-500 uppercase bg-gray-50/90 backdrop-blur-md shadow-sm">
            <tr>
              <th className="px-5 py-4 font-bold shrink-0">Orden (OP)</th>
              <th className="px-5 py-4 font-bold">Material</th>
              <th className="px-5 py-4 font-bold text-center">Turno</th>
              <th className="px-5 py-4 font-bold text-center">Horno</th>
              <th className="px-5 py-4 font-bold text-left">Empleado (Operario)</th>
              <th className="px-5 py-4 font-bold">Fecha / Hora</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-6 py-20 text-center">
                  <div className="flex flex-col items-center justify-center gap-3 text-red-500">
                    <Loader2 className="w-8 h-8 animate-spin" />
                    <p className="font-semibold text-gray-500">Consultando base de datos comercial...</p>
                  </div>
                </td>
              </tr>
            ) : filteredExcepciones.length > 0 ? (
              filteredExcepciones.map((item, idx) => (
                <motion.tr 
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(idx * 0.05, 0.3) }}
                  key={`${item.orden}-${item.horno}-${idx}`} 
                  className="transition-colors hover:bg-gray-50/80 group"
                >
                  <td className="px-5 py-4 font-bold text-gray-800 font-mono">
                    {item.orden}
                  </td>
                  <td className="px-5 py-4 text-gray-600 font-medium">
                    {item.txt_material}
                  </td>
                  <td className="px-5 py-4 text-center">
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-slate-100 text-slate-700 border border-slate-200">
                      {item.turno || 'N/A'}
                    </span>
                  </td>
                  <td className="px-5 py-4 text-center font-semibold text-gray-700">
                     {item.horno || '-'}
                  </td>
                  <td className="px-5 py-4 text-gray-600">
                    {item.empleado || 'No registrado'}
                  </td>
                  <td className="px-5 py-4 text-gray-600 font-medium text-xs whitespace-nowrap">
                    {formatDate(item.fecha_hora)}
                  </td>
                </motion.tr>
              ))
            ) : (
              <tr>
                <td colSpan={6} className="px-6 py-12 text-center text-gray-400">
                  {data && data.excepciones.length === 0 ? (
                    <div className="flex flex-col items-center justify-center gap-3">
                      <div className="w-16 h-16 bg-emerald-100 text-emerald-500 rounded-full flex items-center justify-center mb-2">
                        <Database className="w-8 h-8" />
                      </div>
                      <p className="text-lg font-semibold text-emerald-600">¡Conciliación Perfecta!</p>
                      <p>Todas las piezas del día han sido registradas correctamente.</p>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center gap-3">
                      <AlertCircle className="w-8 h-8 opacity-20" />
                      <p>No se encontraron discrepancias con los filtros actuales.</p>
                    </div>
                  )}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
