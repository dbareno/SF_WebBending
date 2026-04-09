/**
 * Servicio de Hornos — Comunicación con el backend de control PLC
 * ================================================================
 */

import api from '../lib/api'

// ═══════════════════════════════════════════════════════════════════
// Tipos
// ═══════════════════════════════════════════════════════════════════

export interface HornoResumen {
    id: string
    nombre: string
    disponible: boolean
    plc_ip: string
}

export interface CoilsInfo {
    lectura_arriba: number
    lectura_abajo: number
    cmd_subir: number
    cmd_bajar: number
}

export interface PuertaEstado {
    nombre: string
    estado: 'Arriba' | 'Abajo' | 'En movimiento' | 'Error sensor' | 'Sin conexión' | 'Desconocido'
    subir_activo: boolean
    bajar_activo: boolean
    coils: CoilsInfo
}

export interface ExtraParamConfig {
    addr: number
    type: 'coil' | 'register'
    mode: 'read' | 'write'
    label: string
}

export interface EstadoHorno {
    disponible: boolean
    mensaje?: string
    conectado?: boolean
    puertas?: PuertaEstado[]
    extras?: Record<string, any>
    extras_config?: Record<string, ExtraParamConfig>
}

export interface OperacionResponse {
    exito: boolean
    mensaje: string
}

export interface ToggleResponse {
    exito: boolean
    mensaje: string
    estado_final: string
    subir_activo?: boolean
    bajar_activo?: boolean
}

export interface LogEntry {
    ts: string
    nivel: string
    puerta: string
    msg: string
}

// ═══════════════════════════════════════════════════════════════════
// Funciones de servicio
// ═══════════════════════════════════════════════════════════════════

/**
 * Lista todos los hornos registrados.
 */
export async function listarHornos(): Promise<HornoResumen[]> {
    try {
        const { data } = await api.get<HornoResumen[]>('/hornos')
        return data
    } catch (error: any) {
        console.error('Error listando hornos:', error)
        throw new Error(error?.response?.data?.detail || 'Error al obtener lista de hornos')
    }
}

/**
 * Obtiene el estado actual de un horno y sus puertas.
 */
export async function getEstadoHorno(hornoId: string): Promise<EstadoHorno> {
    try {
        const { data } = await api.get<EstadoHorno>(`/hornos/${hornoId}/estado`)
        return data
    } catch (error: any) {
        console.error(`Error obteniendo estado de ${hornoId}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al obtener estado del horno')
    }
}

/**
 * Conecta al PLC del horno especificado.
 */
export async function conectarHorno(hornoId: string): Promise<OperacionResponse> {
    try {
        const { data } = await api.post<OperacionResponse>(`/hornos/${hornoId}/conectar`)
        return data
    } catch (error: any) {
        console.error(`Error conectando ${hornoId}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al conectar al PLC')
    }
}

/**
 * Desconecta del PLC del horno.
 */
export async function desconectarHorno(hornoId: string): Promise<OperacionResponse> {
    try {
        const { data } = await api.post<OperacionResponse>(`/hornos/${hornoId}/desconectar`)
        return data
    } catch (error: any) {
        console.error(`Error desconectando ${hornoId}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al desconectar del PLC')
    }
}

/**
 * Toggle del coil SUBIR de una puerta.
 */
export async function toggleSubir(hornoId: string, puertaNombre: string): Promise<ToggleResponse> {
    try {
        const { data } = await api.post<ToggleResponse>(
            `/hornos/${hornoId}/puertas/${encodeURIComponent(puertaNombre)}/toggle_subir`
        )
        return data
    } catch (error: any) {
        console.error(`Error toggle subir ${puertaNombre}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al enviar comando SUBIR')
    }
}

/**
 * Toggle del coil BAJAR de una puerta.
 */
export async function toggleBajar(hornoId: string, puertaNombre: string): Promise<ToggleResponse> {
    try {
        const { data } = await api.post<ToggleResponse>(
            `/hornos/${hornoId}/puertas/${encodeURIComponent(puertaNombre)}/toggle_bajar`
        )
        return data
    } catch (error: any) {
        console.error(`Error toggle bajar ${puertaNombre}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al enviar comando BAJAR')
    }
}

/**
 * Apaga ambos coils de una puerta.
 */
export async function apagarPuerta(hornoId: string, puertaNombre: string): Promise<OperacionResponse> {
    try {
        const { data } = await api.post<OperacionResponse>(
            `/hornos/${hornoId}/puertas/${encodeURIComponent(puertaNombre)}/apagar`
        )
        return data
    } catch (error: any) {
        console.error(`Error apagando ${puertaNombre}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al apagar puerta')
    }
}

/**
 * Apaga todos los coils de todas las puertas del horno.
 */
export async function apagarTodo(hornoId: string): Promise<OperacionResponse> {
    try {
        const { data } = await api.post<OperacionResponse>(`/hornos/${hornoId}/apagar_todo`)
        return data
    } catch (error: any) {
        console.error(`Error apagando todo:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al apagar todas las puertas')
    }
}

/**
 * Obtiene los últimos 100 eventos del log del horno.
 */
export async function getLogs(hornoId: string): Promise<LogEntry[]> {
    try {
        const { data } = await api.get<LogEntry[]>(`/hornos/${hornoId}/logs`)
        return data
    } catch (error: any) {
        console.error(`Error obteniendo logs de ${hornoId}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al obtener logs')
    }
}

/**
 * Toggle de un parámetro extra (coil/write).
 */
export async function toggleExtraParam(hornoId: string, key: string): Promise<OperacionResponse> {
    try {
        const { data } = await api.post<OperacionResponse>(`/hornos/${hornoId}/extras/${key}/toggle`)
        return data
    } catch (error: any) {
        console.error(`Error toggling extra param ${key}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al actualizar parámetro')
    }
}

/**
 * Escribe un valor específico (true/false) en un extra_param de tipo write.
 */
export async function writeExtraParam(hornoId: string, key: string, valor: boolean): Promise<OperacionResponse> {
    try {
        const { data } = await api.post<OperacionResponse>(
            `/hornos/${hornoId}/extras/${encodeURIComponent(key)}/write`,
            { valor }
        )
        return data
    } catch (error: any) {
        console.error(`Error writing extra param ${key}:`, error)
        throw new Error(error?.response?.data?.detail || 'Error al escribir parámetro')
    }
}


