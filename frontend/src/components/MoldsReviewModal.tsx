import React, { useState, useMemo, useEffect } from 'react';
import {
  X,
  Search,
  Filter,
  AlertTriangle,
  AlertCircle,
  CheckCircle2,
  ArrowUpDown,
  Loader2
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import api from '../lib/api';

// --- Types ---
export interface MoldData {
  codHer: string;
  version: string;
  pieza: string;
  repeticion: string;
  cantidadUsos: number;
  fechaReleaseMant: string;
  ultimaFechaUso: string | null;
  clave: string;
}



// --- Helper Functions ---
const getMoldLimit = (piezaStr: string): number => {
  const p = parseInt(piezaStr, 10);
  // 0 is parabrisas (000), 9 is posteriores (009, 09)
  if (p === 0 || p === 9) {
    return 10;
  }
  // Laterales y demás
  return 25;
};

type MoldStatus = 'Alerta' | 'Precaución' | 'OK';
type StatusFilter = 'Todos' | MoldStatus;

const getMoldStatus = (usos: number, limit: number): MoldStatus => {
  if (usos >= limit) return 'Alerta';
  if (usos >= limit * 0.8) return 'Precaución'; // 80% threshold for caution
  return 'OK';
};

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
  | 'rep_asc' | 'mto_desc' | 'uso_desc';

export function MoldsReviewModal({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const [data, setData] = useState<MoldData[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [sortBy, setSortBy] = useState<SortOption>('molde_desc_rep_asc');
  const [filterStatus, setFilterStatus] = useState<StatusFilter>('Todos');

  useEffect(() => {
    if (isOpen) {
      setIsLoading(true);
      api.get('/buffer/molds')
        .then(res => setData(res.data || []))
        .catch(err => {
          console.error('Error fetching molds data:', err);
          setData([]);
        })
        .finally(() => setIsLoading(false));
    }
  }, [isOpen]);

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
      result = result.filter(item => {
        const limit = getMoldLimit(item.pieza);
        return getMoldStatus(item.cantidadUsos, limit) === filterStatus;
      });
    }

    // 3. Sort
    result.sort((a, b) => {
      switch (sortBy) {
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
          return new Date(b.fechaReleaseMant).getTime() - new Date(a.fechaReleaseMant).getTime();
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

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
        <motion.div 
          initial={{ opacity: 0, scale: 0.95, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 20 }}
          transition={{ duration: 0.2 }}
          className="w-full max-w-6xl overflow-hidden bg-white border border-gray-200 rounded-2xl shadow-2xl flex flex-col max-h-[90vh]"
        >
          {/* Header */}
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
            <button 
              onClick={onClose}
              className="p-2 text-gray-400 transition-colors rounded-lg hover:text-gray-700 hover:bg-gray-100"
            >
              <X className="w-6 h-6" />
            </button>
          </div>

          {/* Controls */}
          <div className="p-6 border-b border-gray-100 bg-white">
            <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
              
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
                    <option value="molde_asc_rep_asc">Molde (A-Z) + Rep. asc</option>
                    <option value="usos_desc">Usos: mayor a menor</option>
                    <option value="usos_asc">Usos: menor a mayor</option>
                    <option value="rep_asc">Repetición ascendente</option>
                    <option value="mto_desc">Último mto. más reciente</option>
                    <option value="uso_desc">Último uso más reciente</option>
                  </select>
                </div>
              </div>

              {/* Status Filters */}
              <div className="flex items-center gap-2">
                <FilterButton 
                  active={filterStatus === 'Todos'} 
                  onClick={() => setFilterStatus('Todos')}
                  label="Todos"
                  icon={<Filter className="w-4 h-4" />}
                />
                <FilterButton 
                  active={filterStatus === 'Alerta'} 
                  onClick={() => setFilterStatus('Alerta')}
                  label="Alerta"
                  colorClass="text-red-400 bg-red-400/10 border-red-400/20 hover:bg-red-400/20"
                  activeClass="bg-red-500 text-white border-red-500 hover:bg-red-600"
                  icon={<AlertCircle className="w-4 h-4" />}
                />
                <FilterButton 
                  active={filterStatus === 'Precaución'} 
                  onClick={() => setFilterStatus('Precaución')}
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
              </div>

            </div>
          </div>

          {/* Table */}
          <div className="flex-1 overflow-auto bg-white custom-scrollbar">
            <table className="w-full text-sm text-left align-middle border-collapse">
              <thead className="sticky top-0 z-10 text-xs text-gray-500 uppercase bg-gray-50/90 backdrop-blur-md shadow-sm">
                <tr>
                  <th className="px-6 py-4 font-bold shrink-0">Molde</th>
                  <th className="px-6 py-4 font-bold text-center">Ver.</th>
                  <th className="px-6 py-4 font-bold text-center">Pieza</th>
                  <th className="px-6 py-4 font-bold text-center">Rep.</th>
                  <th className="px-6 py-4 font-bold text-center">Usos / Límite</th>
                  <th className="px-6 py-4 font-bold text-center">Estado</th>
                  <th className="px-6 py-4 font-bold">Último Mto.</th>
                  <th className="px-6 py-4 font-bold">Último Uso</th>
                  <th className="px-6 py-4 font-bold">Clave</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {isLoading ? (
                  <tr>
                    <td colSpan={9} className="px-6 py-20 text-center">
                      <div className="flex flex-col items-center justify-center gap-3 text-indigo-500">
                        <Loader2 className="w-8 h-8 animate-spin" />
                        <p className="font-semibold text-gray-500">Cargando herramentales desde SAP...</p>
                      </div>
                    </td>
                  </tr>
                ) : processedData.length > 0 ? (
                  processedData.map((item, idx) => {
                    const limit = getMoldLimit(item.pieza);
                    const status = getMoldStatus(item.cantidadUsos, limit);
                    
                    return (
                      <motion.tr 
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: Math.min(idx * 0.05, 0.3) }}
                        key={item.clave} 
                        className="transition-colors hover:bg-gray-50/80 group"
                      >
                        <td className="px-6 py-4 font-bold text-gray-800 font-mono">{item.codHer}</td>
                        <td className="px-6 py-4 text-center text-gray-600 font-medium">{item.version}</td>
                        <td className="px-6 py-4 text-center text-gray-600 font-medium">{item.pieza}</td>
                        <td className="px-6 py-4 text-center text-gray-600 font-medium">{item.repeticion}</td>
                        
                        <td className="px-6 py-4 text-center">
                          <div className="flex items-center justify-center gap-1.5">
                            <span className={`font-bold ${
                              status === 'Alerta' ? 'text-red-600' :
                              status === 'Precaución' ? 'text-amber-600' :
                              'text-emerald-600'
                            }`}>
                              {item.cantidadUsos}
                            </span>
                            <span className="text-gray-300">/</span>
                            <span className="text-gray-500 font-medium">{limit}</span>
                          </div>
                        </td>

                        <td className="px-6 py-4 text-center">
                          <StatusBadge status={status} />
                        </td>

                        <td className="px-6 py-4 text-gray-600 whitespace-nowrap text-xs">{formatDate(item.fechaReleaseMant)}</td>
                        <td className="px-6 py-4 text-gray-600 whitespace-nowrap text-xs">{formatDate(item.ultimaFechaUso)}</td>
                        <td className="px-6 py-4 text-gray-400 font-mono text-[10px] max-w-[150px] truncate" title={item.clave}>
                          {item.clave}
                        </td>
                      </motion.tr>
                    );
                  })
                ) : (
                  <tr>
                    <td colSpan={9} className="px-6 py-12 text-center text-gray-400">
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
        </motion.div>
      </div>
    </AnimatePresence>
  );
};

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

const StatusBadge = ({ status }: { status: MoldStatus }) => {
  switch (status) {
    case 'Alerta':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-red-100 text-red-700 border border-red-200">
          <AlertCircle className="w-3.5 h-3.5" />
          Alerta
        </span>
      );
    case 'Precaución':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-700 border border-amber-200">
          <AlertTriangle className="w-3.5 h-3.5" />
          Precaución
        </span>
      );
    case 'OK':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700 border border-emerald-200">
          <CheckCircle2 className="w-3.5 h-3.5" />
          OK
        </span>
      );
  }
};
