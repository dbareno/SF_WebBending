import React, { useState, useMemo, useEffect } from 'react';
import {
  X,
  Search,
  Filter,
  AlertTriangle,
  AlertCircle,
  CheckCircle2,
  ArrowUpDown,
  Loader2,
  ShieldAlert,
  Download
} from 'lucide-react';
import { motion } from 'framer-motion';
import * as XLSX from 'xlsx';
import api from '../lib/api';

// --- Types ---
export interface MoldData {
  codHer: string;
  codHerNorm: string;
  version: string;
  pieza: string;
  repeticion: string;
  clave: string;
  tipoMant: string | null;
  cantidadUsos: number;
  limiteUsos: number;
  fechaReleaseMant: string | null;
  ultimaFechaUso: string | null;
  estadoContador: 'ALERTA' | 'PRECAUCION' | 'OK';
  alertaNivelAlto: boolean;
  usosNivelAlto: number;
  ultimoUsoNivel: 'ALTO' | 'BAJO';
  ubicacion?: string | null;
  puesto?: string | null;
  lote?: string | null;
}

// --- Helper Functions ---
type StatusFilter = 'Todos' | 'ALERTA' | 'PRECAUCION' | 'OK';

const formatDate = (dateStr: string | null) => {
  if (!dateStr) return 'N/A';
  const date = new Date(dateStr);
  return date.toLocaleString('es-CO', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit'
  });
};

type SortOption =
  | 'molde_desc_rep_asc' | 'molde_asc_rep_asc' | 'usos_desc' | 'usos_asc'
  | 'rep_asc' | 'mto_desc' | 'uso_desc' | 'nivel_alto';

interface MoldsReviewContentProps {
  onClose?: () => void;
  onDataLoaded?: (data: MoldData[]) => void;
  isEmbedded?: boolean;
}

export function MoldsReviewContent({ onClose, onDataLoaded, isEmbedded = false }: MoldsReviewContentProps) {
  const [data, setData] = useState<MoldData[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [sortBy, setSortBy] = useState<SortOption>('molde_desc_rep_asc');
  const [filterStatus, setFilterStatus] = useState<StatusFilter>('Todos');

  useEffect(() => {
    setIsLoading(true);
    api.get('/buffer/molds')
      .then(res => {
        const fetchedData = res.data || [];
        setData(fetchedData);
        if (onDataLoaded) onDataLoaded(fetchedData);
      })
      .catch(err => {
        console.error('Error fetching molds data:', err);
        setData([]);
      })
      .finally(() => setIsLoading(false));
  }, [onDataLoaded]);

  // --- Descarga XLSX ---
  const downloadAsXlsx = () => {
    const rows = processedData.map(item => ({
      'Molde':          item.codHer,
      'Clave':          item.clave,
      'Versión':        item.version,
      'Pieza':          item.pieza,
      'Repetición':     item.repeticion,
      'Componente':     item.lote      ?? '—',
      'Ubicación':      item.ubicacion ?? '—',
      'Puesto':         item.puesto    ?? '—',
      'Usos':           item.cantidadUsos,
      'Límite':         item.limiteUsos,
      'Estado Uso':     item.estadoContador,
      'Alerta Nivel':   item.alertaNivelAlto ? `Sí (${item.usosNivelAlto} usos ≥ Niv.5)` : 'No',
      'Último Nivel':   item.ultimoUsoNivel,
      'Último Mto.':    item.fechaReleaseMant ?? '',
      'Último Uso':     item.ultimaFechaUso   ?? '',
    }));

    const ws = XLSX.utils.json_to_sheet(rows);

    // Ancho de columnas
    ws['!cols'] = [
      { wch: 12 }, { wch: 24 }, { wch: 8 }, { wch: 8 }, { wch: 8 },
      { wch: 18 }, { wch: 18 }, { wch: 18 }, { wch: 7 }, { wch: 7 }, { wch: 12 },
      { wch: 26 }, { wch: 12 }, { wch: 18 }, { wch: 18 },
    ];

    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'Herramentales M');

    const fecha = new Date().toLocaleDateString('es-CO', {
      day: '2-digit', month: '2-digit', year: 'numeric',
    }).replace(/\//g, '-');
    XLSX.writeFile(wb, `Reporte_Herramentales_${fecha}.xlsx`);
  };

  // Process data (Search, Filter, Sort)
  const processedData = useMemo(() => {
    let result = [...data];

    // 1. Search (codHer or clave)
    if (searchTerm) {
      const lowerSearch = searchTerm.toLowerCase();
      result = result.filter(item => 
        item.codHer.toLowerCase().includes(lowerSearch) || 
        item.clave.toLowerCase().includes(lowerSearch)
      );
    }

    // 2. Filter by status
    if (filterStatus !== 'Todos') {
      result = result.filter(item => item.estadoContador === filterStatus);
    }

    // 3. Sort
    result.sort((a, b) => {
      switch (sortBy) {
        case 'nivel_alto': {
           // Prioritize molds with alert level HIGH
           if (a.alertaNivelAlto && !b.alertaNivelAlto) return -1;
           if (!a.alertaNivelAlto && b.alertaNivelAlto) return 1;
           // Secondary sort
           return b.cantidadUsos - a.cantidadUsos;
        }
        case 'usos_desc':
          return b.cantidadUsos - a.cantidadUsos;
        case 'usos_asc':
          return a.cantidadUsos - b.cantidadUsos;
        case 'molde_desc_rep_asc': {
          const moldeCompare = b.codHer.localeCompare(a.codHer);
          return moldeCompare !== 0 ? moldeCompare : parseInt(a.repeticion) - parseInt(b.repeticion);
        }
        case 'molde_asc_rep_asc': {
          const moldeCompare = a.codHer.localeCompare(b.codHer);
          return moldeCompare !== 0 ? moldeCompare : parseInt(a.repeticion) - parseInt(b.repeticion);
        }
        case 'rep_asc':
          return parseInt(a.repeticion) - parseInt(b.repeticion);
        case 'mto_desc':
          const mA = a.fechaReleaseMant ? new Date(a.fechaReleaseMant).getTime() : 0;
          const mB = b.fechaReleaseMant ? new Date(b.fechaReleaseMant).getTime() : 0;
          return mB - mA;
        case 'uso_desc':
          const dateA = a.ultimaFechaUso ? new Date(a.ultimaFechaUso).getTime() : 0;
          const dateB = b.ultimaFechaUso ? new Date(b.ultimaFechaUso).getTime() : 0;
          return dateB - dateA;
        default:
          return 0;
      }
    });

    return result;
  }, [data, searchTerm, sortBy, filterStatus]);

  return (
    <div className={`flex flex-col h-full bg-white ${!isEmbedded ? 'rounded-2xl shadow-2xl border border-gray-200 overflow-hidden' : ''}`}>
      {/* Header */}
      {!isEmbedded && (
        <div className="flex items-center justify-between p-6 border-b border-gray-100 bg-gray-50/50">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-indigo-50 rounded-xl border border-indigo-100">
              <AlertTriangle className="w-6 h-6 text-indigo-600" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-800">Herramentales Tipo M</h2>
              <p className="text-sm text-gray-500">Usos desde último mantenimiento • {processedData.length} de {data.length}</p>
            </div>
          </div>
          {onClose && (
            <button 
              onClick={onClose}
              className="p-2 text-gray-400 transition-colors rounded-lg hover:text-gray-700 hover:bg-gray-100"
            >
              <X className="w-6 h-6" />
            </button>
          )}
        </div>
      )}

      {/* Controls */}
      <div className={`p-6 border-b border-gray-100 bg-white ${isEmbedded ? 'rounded-t-2xl' : ''}`}>
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          
          {/* Search & Sort */}
          <div className="flex flex-1 gap-4">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input 
                type="text"
                placeholder="Buscar por código o clave..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full py-2.5 pl-10 pr-4 bg-gray-50 border border-gray-200 rounded-xl text-gray-800 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent transition-all shadow-sm"
              />
            </div>
            
            <div className="relative shadow-sm rounded-xl">
              <div className="absolute left-3 top-1/2 -translate-y-1/2 flex items-center gap-1.5 text-gray-400">
                <ArrowUpDown className="w-4 h-4" />
              </div>
              <select 
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as SortOption)}
                className="appearance-none py-2.5 pl-10 pr-10 bg-gray-50 border border-gray-200 rounded-xl text-gray-700 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all cursor-pointer font-medium text-sm"
              >
                <option value="molde_desc_rep_asc">Molde (Z-A) + Rep. asc</option>
                <option value="nivel_alto">Alertas de Nivel Alto Primero</option>
                <option value="molde_asc_rep_asc">Molde (A-Z) + Rep. asc</option>
                <option value="usos_desc">Usos: mayor a menor</option>
                <option value="usos_asc">Usos: menor a mayor</option>
                <option value="rep_asc">Repetición ascendente</option>
                <option value="mto_desc">Último mto. más reciente</option>
                <option value="uso_desc">Último uso más reciente</option>
              </select>
            </div>
          </div>

          {/* Status Filters + Download */}
          <div className="flex items-center gap-2 flex-wrap">
            <FilterButton 
              active={filterStatus === 'Todos'} 
              onClick={() => setFilterStatus('Todos')}
              label="Todos"
              icon={<Filter className="w-4 h-4" />}
            />
            <FilterButton 
              active={filterStatus === 'ALERTA'} 
              onClick={() => setFilterStatus('ALERTA')}
              label="Alerta"
              colorClass="text-red-400 bg-red-400/10 border-red-400/20 hover:bg-red-400/20"
              activeClass="bg-red-500 text-white border-red-500 hover:bg-red-600"
              icon={<AlertCircle className="w-4 h-4" />}
            />
            <FilterButton 
              active={filterStatus === 'PRECAUCION'} 
              onClick={() => setFilterStatus('PRECAUCION')}
              label="Precaución"
              colorClass="text-amber-400 bg-amber-400/10 border-amber-400/20 hover:bg-amber-400/20"
              activeClass="bg-amber-500 text-white border-amber-500 hover:bg-amber-600"
              icon={<AlertTriangle className="w-4 h-4" />}
            />
            <FilterButton 
              active={filterStatus === 'OK'} 
              onClick={() => setFilterStatus('OK')}
              label="OK"
              colorClass="text-emerald-400 bg-emerald-400/10 border-emerald-400/20 hover:bg-emerald-400/20"
              activeClass="bg-emerald-500 text-white border-emerald-500 hover:bg-emerald-600"
              icon={<CheckCircle2 className="w-4 h-4" />}
            />

            {/* Separador visual */}
            <div className="w-px h-7 bg-gray-200 mx-1" />

            {/* Botón Descargar XLSX */}
            <button
              onClick={downloadAsXlsx}
              disabled={processedData.length === 0}
              title={`Descargar ${processedData.length} herramentales como Excel`}
              className="flex items-center gap-2 px-4 py-2 border rounded-xl text-sm font-semibold transition-all shadow-sm
                         bg-white text-emerald-700 border-emerald-200 hover:bg-emerald-50 hover:border-emerald-400
                         disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <Download className="w-4 h-4" />
              Exportar
            </button>
          </div>

        </div>
      </div>

      {/* Table */}
      <div className={`flex-1 overflow-auto bg-white custom-scrollbar ${isEmbedded ? 'rounded-b-2xl' : ''}`} style={{ minHeight: isEmbedded ? '500px' : 'auto' }}>
        <table className="w-full text-sm text-left align-middle border-collapse">
          <thead className="sticky top-0 z-10 text-xs text-gray-500 uppercase bg-gray-50/90 backdrop-blur-md shadow-sm">
            <tr>
              <th className="px-5 py-4 font-bold shrink-0">Molde</th>
              <th className="px-5 py-4 font-bold text-center">Ver.</th>
              <th className="px-5 py-4 font-bold text-center">Pieza</th>
              <th className="px-5 py-4 font-bold text-center">Rep.</th>
              <th className="px-5 py-4 font-bold">Ubicación / Puesto</th>
              <th className="px-5 py-4 font-bold text-center">Usos / Límite</th>
              <th className="px-5 py-4 font-bold text-center">Estado Uso</th>
              <th className="px-5 py-4 font-bold text-center">Alertas (Nivel)</th>
              <th className="px-5 py-4 font-bold">Último Mto.</th>
              <th className="px-5 py-4 font-bold">Último Uso</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <tr>
                <td colSpan={10} className="px-6 py-20 text-center">
                  <div className="flex flex-col items-center justify-center gap-3 text-indigo-500">
                    <Loader2 className="w-8 h-8 animate-spin" />
                    <p className="font-semibold text-gray-500">Cargando herramentales desde SAP...</p>
                  </div>
                </td>
              </tr>
            ) : processedData.length > 0 ? (
              processedData.map((item, idx) => {
                const status = item.estadoContador;
                
                return (
                  <motion.tr 
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: Math.min(idx * 0.05, 0.3) }}
                    key={item.clave} 
                    className="transition-colors hover:bg-gray-50/80 group"
                  >
                    <td className="px-5 py-4 font-bold text-gray-800 font-mono">
                      {item.codHer}
                      <div className="text-[10px] text-gray-400 font-normal mt-0.5" title={item.clave}>{item.clave}</div>
                    </td>
                    <td className="px-5 py-4 text-center text-gray-600 font-medium">{item.version}</td>
                    <td className="px-5 py-4 text-center text-gray-600 font-medium">{item.pieza}</td>
                    <td className="px-5 py-4 text-center text-gray-600 font-medium">{item.repeticion}</td>

                    {/* Ubicación / Puesto */}
                    <td className="px-5 py-4 text-xs">
                      {item.ubicacion ? (
                        <div>
                          <div className="font-medium text-gray-700 leading-tight">{item.ubicacion}</div>
                          {item.puesto && (
                            <div className="text-gray-400 mt-0.5">{item.puesto}</div>
                          )}
                        </div>
                      ) : (
                        <span className="text-gray-300 italic">—</span>
                      )}
                    </td>

                    <td className="px-5 py-4 text-center">
                      <div className="flex items-center justify-center gap-1.5">
                        <span className={`font-bold ${
                          status === 'ALERTA' ? 'text-red-600' :
                          status === 'PRECAUCION' ? 'text-amber-600' :
                          'text-emerald-600'
                        }`}>
                          {item.cantidadUsos}
                        </span>
                        <span className="text-gray-300">/</span>
                        <span className="text-gray-500 font-medium">{item.limiteUsos}</span>
                      </div>
                    </td>

                    <td className="px-5 py-4 text-center">
                      <div className="flex flex-col items-center gap-1">
                        <StatusBadge status={status as any} />
                        {item.lote && (
                          <span className="text-[10px] text-gray-400 leading-tight max-w-[100px] truncate" title={item.lote}>
                            {item.lote}
                          </span>
                        )}
                      </div>
                    </td>
                    
                    <td className="px-5 py-4 text-center">
                       {item.alertaNivelAlto ? (
                          <div className="flex flex-col items-center gap-1 tooltip-group">
                             <div className={`px-2 py-1 rounded-md text-[10px] font-bold inline-flex items-center gap-1 uppercase tracking-wide
                                ${item.ultimoUsoNivel === 'ALTO' ? 'bg-red-100 text-red-700 border border-red-200 shadow-sm' : 'bg-orange-100 text-orange-700 border border-orange-200 shadow-sm'}`}>
                                <ShieldAlert className="w-3.5 h-3.5" />
                                {item.ultimoUsoNivel === 'ALTO' ? 'Revisión Nivel' : 'Hist. Nivel Alto'}
                             </div>
                             <span className="text-[10px] text-gray-500">
                                {item.usosNivelAlto} usos ≥ Nivel 5
                             </span>
                          </div>
                       ) : (
                          <span className="text-gray-400 text-xs italic">—</span>
                       )}
                    </td>

                    <td className="px-5 py-4 text-gray-600 whitespace-nowrap text-xs">{formatDate(item.fechaReleaseMant)}</td>
                    <td className="px-5 py-4 text-gray-600 whitespace-nowrap text-xs">{formatDate(item.ultimaFechaUso)}</td>
                  </motion.tr>
                );
              })
            ) : (
              <tr>
                <td colSpan={10} className="px-6 py-12 text-center text-gray-400">
                  <div className="flex flex-col items-center justify-center gap-3">
                    <Search className="w-8 h-8 opacity-20" />
                    <p>No se encontraron herramentales con los filtros actuales.</p>
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// --- Subcomponents ---

const FilterButton = ({ 
  active, 
  onClick, 
  label, 
  icon,
  colorClass = "text-slate-300 bg-slate-800/50 border-slate-700 hover:bg-slate-700",
  activeClass = "bg-indigo-500 text-white border-indigo-500 hover:bg-indigo-600"
}: { 
  active: boolean, 
  onClick: () => void, 
  label: string, 
  icon?: React.ReactNode,
  colorClass?: string,
  activeClass?: string
}) => {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-4 py-2 border rounded-xl text-sm font-semibold transition-all shadow-sm ${
        active 
          ? `${activeClass} shadow-md` 
          : `${colorClass} hover:shadow bg-white text-gray-600 border-gray-200 hover:border-gray-300 hover:bg-gray-50`
      }`}
    >
      {icon}
      {label}
    </button>
  );
};

const StatusBadge = ({ status }: { status: 'ALERTA' | 'PRECAUCION' | 'OK' }) => {
  switch (status) {
    case 'ALERTA':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-red-100 text-red-700 border border-red-200 shadow-sm">
          <AlertCircle className="w-3.5 h-3.5" />
          Alerta
        </span>
      );
    case 'PRECAUCION':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-700 border border-amber-200 shadow-sm">
          <AlertTriangle className="w-3.5 h-3.5" />
          Precaución
        </span>
      );
    case 'OK':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700 border border-emerald-200 shadow-sm">
          <CheckCircle2 className="w-3.5 h-3.5" />
          OK
        </span>
      );
    default:
      return null;
  }
};
