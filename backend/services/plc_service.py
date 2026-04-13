# -*- coding: utf-8 -*-
"""
PLC Service — Control de Puertas Multi-Horno (Modbus/TCP)
==========================================================
Consolida configuración, controlador de puerta y manager de puertas
en un único servicio escalable.

Basado en la lógica validada de horno_control/core/door_controller.py
y horno_control/config/puertas.py.
"""

import time
import logging
import threading
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ConnectionException, ModbusIOException

log = logging.getLogger("plc.hornos")


# ═══════════════════════════════════════════════════════════════════════════════
# Dataclasses de configuración
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ConfigPuerta:
    """Configuración Modbus de una puerta individual."""
    nombre: str
    coil_lectura_arriba: int
    coil_lectura_abajo: int
    coil_cmd_subir: int
    coil_cmd_bajar: int


@dataclass
class HornoConfig:
    """Configuración completa de un horno."""
    id: str
    nombre: str
    plc_ip: str
    plc_port: int
    puertas: List[ConfigPuerta]
    operativo: bool = True
    extra_params: Dict = field(default_factory=dict)


# ═══════════════════════════════════════════════════════════════════════════════
# Constantes de estado
# ═══════════════════════════════════════════════════════════════════════════════

class Estado:
    ARRIBA = "Arriba"
    ABAJO = "Abajo"
    EN_MOVIMIENTO = "En movimiento"
    ERROR = "Error sensor"
    DESCONOCIDO = "Desconocido"
    SIN_CONEXION = "Sin conexión"


@dataclass
class ResultadoOperacion:
    exito: bool
    mensaje: str
    estado_final: str = Estado.DESCONOCIDO


# ═══════════════════════════════════════════════════════════════════════════════
# Registro central de hornos
# ═══════════════════════════════════════════════════════════════════════════════

HORNOS_REGISTRY: Dict[str, HornoConfig] = {
    "horno_2": HornoConfig(
        id="horno_2",
        nombre="Horno 2",
        plc_ip="192.168.2.228",
        plc_port=502,
        operativo=True,
        puertas=[
            ConfigPuerta(
                nombre="Puerta 1 - PC1",
                coil_lectura_arriba=61,
                coil_lectura_abajo=63,
                coil_cmd_subir=1032,
                coil_cmd_bajar=1033,
            ),
            ConfigPuerta(
                nombre="Puerta 2 - PC2",
                coil_lectura_arriba=65,
                coil_lectura_abajo=67,
                coil_cmd_subir=1034,
                coil_cmd_bajar=1035,
            ),
            ConfigPuerta(
                nombre="Puerta 3 - PC3",
                coil_lectura_arriba=69,
                coil_lectura_abajo=71,
                coil_cmd_subir=1036,
                coil_cmd_bajar=1037,
            ),
            ConfigPuerta(
                nombre="Puerta 4 - CURV",
                coil_lectura_arriba=73,
                coil_lectura_abajo=75,
                coil_cmd_subir=1038,
                coil_cmd_bajar=1039,
            ),
            ConfigPuerta(
                nombre="Puerta 5 - ENF1",
                coil_lectura_arriba=77,
                coil_lectura_abajo=79,
                coil_cmd_subir=1040,
                coil_cmd_bajar=1041,
            ),
            ConfigPuerta(
                nombre="Puerta 6 - ENF2",
                coil_lectura_arriba=81,
                coil_lectura_abajo=83,
                coil_cmd_subir=1042,
                coil_cmd_bajar=1043,
            ),
            ConfigPuerta(
                nombre="Puerta 7 - ENF3",
                coil_lectura_arriba=85,
                coil_lectura_abajo=87,
                coil_cmd_subir=1044,
                coil_cmd_bajar=1045,
            ),
            ConfigPuerta(
                nombre="Puerta 8 - ENF4",
                coil_lectura_arriba=89,
                coil_lectura_abajo=91,
                coil_cmd_subir=1046,
                coil_cmd_bajar=1047,
            ),
            ConfigPuerta(
                nombre="Puerta 9 - SALIDA",
                coil_lectura_arriba=93,
                coil_lectura_abajo=95,
                coil_cmd_subir=1048,
                coil_cmd_bajar=1049,
            ),
        ],
        extra_params={
            "Arrastre PC2 adelante": {
                "addr": 1050,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 2 Adelante",
            },
            "Arrastre PC2 atras": {
                "addr": 1051,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 2 atras",
            },
            "Arrastre PC3 adelante": {
                "addr": 1052,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 3 Adelante",
            },
            "Arrastre PC3 atras": {
                "addr": 1053,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 3 atras",
            },
            "Arrastre CURV adelante": {
                "addr": 1054,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 4 Adelante",
            },
            "Arrastre CURV atras": {
                "addr": 1055,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 4 atras",
            },
            "Arrastre ENF1 adelante": {
                "addr": 1056,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 5 Adelante",
            },
            "Arrastre ENF1 atras": {
                "addr": 1057,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 5 atras",
            },
            "Arrastre ENF2 adelante": {
                "addr": 1058,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 6 Adelante",
            },
            "Arrastre ENF2 atras": {
                "addr": 1059,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 6 atras",
            },
            "Arrastre ENF3 adelante": {
                "addr": 1060,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 7 Adelante",
            },
            "Arrastre ENF3 atras": {
                "addr": 1061,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 7 atras",
            },
            "Arrastre ENF4 adelante": {
                "addr": 1062,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 8 Adelante",
            },
            "Arrastre ENF4 atras": {
                "addr": 1063,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 8 atras",
            },
            "Arrastre SALH adelante": {
                "addr": 1064,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 9 Adelante",
            },
            "Arrastre SALH atras": {
                "addr": 1065,
                "type": "coil",
                "mode": "write",
                "label": "Arrastre 9 atras",
            },
            "SF Registro M sf_on_off": {
                "addr": 759,
                "type": "coil",
                "mode": "write",
                "label": "SF Registro M sf_on_off",
            },
            "SF Registro M sf_block_p1abajo": {
                "addr": 760,
                "type": "coil",
                "mode": "read",
                "label": "SF Registro M sf_block_p1abajo",
            },
            "SF Registro M py_block_p1": {
                "addr": 761,
                "type": "coil",
                "mode": "write",
                "label": "SF Registro M py_block_p1",
            },
            "SF Registro M sf_aux_on": {
                "addr": 765,
                "type": "coil",
                "mode": "write",
                "label": "SF Registro M sf_aux_on",
            },
            "SF Registro M sf_aux_off": {
                "addr": 766,
                "type": "coil",
                "mode": "write",
                "label": "SF Registro M sf_aux_off",
            },
            "SF Registro M sf_aux_prueba": {
                "addr": 767,
                "type": "coil",
                "mode": "write",
                "label": "SF Registro M sf_aux_prueba",
            },
            "SF Registro M sf_aux_salida_prueba": {
                "addr": 768,
                "type": "coil",
                "mode": "read",
                "label": "SF Registro M sf_aux_salida_prueba",
            },
        },
    ),
    # ── Hornos futuros (no operativos aún) ────────────────────────────
    "horno_1": HornoConfig(
        id="horno_1",
        nombre="Horno 1",
        plc_ip="192.168.2.227",
        plc_port=502,
        operativo=False,
        puertas=[],
    ),
    "horno_3": HornoConfig(
        id="horno_3",
        nombre="Horno 3",
        plc_ip="192.168.2.229",
        plc_port=502,
        operativo=False,
        puertas=[],
    ),
}


# ═══════════════════════════════════════════════════════════════════════════════
# Controlador de una puerta individual
# ═══════════════════════════════════════════════════════════════════════════════

class ControladorPuerta:
    """
    Maneja una puerta industrial sobre Modbus TCP.
    Comandos: toggle ON/OFF directo.
    El PLC corta el motor al llegar al sensor límite.
    Thread-safe.
    """

    def __init__(self, config: ConfigPuerta, client: Optional[ModbusTcpClient]):
        self.config = config
        self._client = client
        self._lock = threading.Lock()
        self._ultimo_estado = Estado.DESCONOCIDO
        self._log_eventos: List[dict] = []

        # Estado ON/OFF de cada coil de comando (para toggle UI)
        self._subir_activo: bool = False
        self._bajar_activo: bool = False

    # ── Registro ──────────────────────────────────────────────────────

    def _registrar_evento(self, nivel: str, mensaje: str):
        entrada = {
            "ts": time.strftime("%H:%M:%S"),
            "nivel": nivel,
            "puerta": self.config.nombre,
            "msg": mensaje,
        }
        self._log_eventos.append(entrada)
        if len(self._log_eventos) > 200:
            self._log_eventos.pop(0)
        getattr(log, nivel.lower(), log.info)("[%s] %s", self.config.nombre, mensaje)

    # ── Lectura de estado ─────────────────────────────────────────────

    def leer_estado(self) -> str:
        with self._lock:
            if self._client is None or not self._client.is_socket_open():
                self._ultimo_estado = Estado.SIN_CONEXION
                return Estado.SIN_CONEXION
            try:
                res_arriba = self._client.read_coils(
                    address=self.config.coil_lectura_arriba, count=1
                )
                res_abajo = self._client.read_coils(
                    address=self.config.coil_lectura_abajo, count=1
                )
                if res_arriba.isError() or res_abajo.isError():
                    self._registrar_evento("error", "Error leyendo coils de estado.")
                    self._ultimo_estado = Estado.ERROR
                    return Estado.ERROR

                s_arriba = res_arriba.bits[0]
                s_abajo = res_abajo.bits[0]

                if s_arriba and not s_abajo:
                    estado = Estado.ARRIBA
                elif s_abajo and not s_arriba:
                    estado = Estado.ABAJO
                elif not s_arriba and not s_abajo:
                    estado = Estado.EN_MOVIMIENTO
                else:
                    self._registrar_evento(
                        "error",
                        f"Estado físico inválido: arriba={s_arriba} abajo={s_abajo}.",
                    )
                    estado = Estado.ERROR

                if estado != self._ultimo_estado:
                    self._registrar_evento(
                        "info", f"Estado: {self._ultimo_estado} → {estado}"
                    )
                self._ultimo_estado = estado
                return estado

            except (ConnectionException, ModbusIOException) as e:
                self._registrar_evento("error", f"Excepción leyendo estado: {e}")
                self._ultimo_estado = Estado.SIN_CONEXION
                return Estado.SIN_CONEXION

    # ── Escritura de coil ─────────────────────────────────────────────

    def _escribir_coil(self, coil: int, valor: bool, etiqueta: str) -> bool:
        """FC05 con fallback a FC15 si el PLC Delta rechaza."""
        with self._lock:
            if self._client is None or not self._client.is_socket_open():
                self._registrar_evento("error", f"Sin conexión. {etiqueta} abortado.")
                return False
            try:
                res = self._client.write_coil(coil, valor)
                if hasattr(res, "isError") and res.isError():
                    self._registrar_evento(
                        "warning", f"FC05 falló ({etiqueta}), intentando FC15…"
                    )
                    res2 = self._client.write_coils(coil, [valor])
                    if hasattr(res2, "isError") and res2.isError():
                        self._registrar_evento(
                            "error", f"FC15 también falló ({etiqueta}): {res2}"
                        )
                        return False
                estado_str = "ON" if valor else "OFF"
                self._registrar_evento("info", f"{etiqueta} → {estado_str} OK")
                return True
            except (ConnectionException, ModbusIOException) as e:
                self._registrar_evento(
                    "error", f"Excepción escribiendo {etiqueta}: {e}"
                )
                return False

    # ── API pública: toggle ON/OFF ────────────────────────────────────

    def toggle_subir(self) -> ResultadoOperacion:
        """Alterna coil SUBIR. Si BAJAR activo, lo apaga primero."""
        if self._bajar_activo:
            self._escribir_coil(self.config.coil_cmd_bajar, False, "BAJAR")
            self._bajar_activo = False
            self._registrar_evento(
                "warning", "BAJAR apagado por seguridad antes de SUBIR."
            )
        nuevo_valor = not self._subir_activo
        ok = self._escribir_coil(self.config.coil_cmd_subir, nuevo_valor, "SUBIR")
        if ok:
            self._subir_activo = nuevo_valor
        estado = self.leer_estado()
        accion = "activado" if nuevo_valor else "desactivado"
        return ResultadoOperacion(ok, f"Comando SUBIR {accion}.", estado)

    def toggle_bajar(self) -> ResultadoOperacion:
        """Alterna coil BAJAR. Si SUBIR activo, lo apaga primero."""
        if self._subir_activo:
            self._escribir_coil(self.config.coil_cmd_subir, False, "SUBIR")
            self._subir_activo = False
            self._registrar_evento(
                "warning", "SUBIR apagado por seguridad antes de BAJAR."
            )
        nuevo_valor = not self._bajar_activo
        ok = self._escribir_coil(self.config.coil_cmd_bajar, nuevo_valor, "BAJAR")
        if ok:
            self._bajar_activo = nuevo_valor
        estado = self.leer_estado()
        accion = "activado" if nuevo_valor else "desactivado"
        return ResultadoOperacion(ok, f"Comando BAJAR {accion}.", estado)

    def apagar_coils(self):
        """Apaga ambos coils de comando."""
        with self._lock:
            if self._client and self._client.is_socket_open():
                try:
                    self._client.write_coil(self.config.coil_cmd_subir, False)
                    self._client.write_coil(self.config.coil_cmd_bajar, False)
                except Exception:
                    pass
        self._subir_activo = False
        self._bajar_activo = False
        self._registrar_evento("info", "Coils apagados.")

    @property
    def log_eventos(self) -> List[dict]:
        return list(self._log_eventos)

    @property
    def ultimo_estado(self) -> str:
        return self._ultimo_estado

    @property
    def subir_activo(self) -> bool:
        return self._subir_activo

    @property
    def bajar_activo(self) -> bool:
        return self._bajar_activo


# ═══════════════════════════════════════════════════════════════════════════════
# Manager de puertas para un horno
# ═══════════════════════════════════════════════════════════════════════════════

class ManagerPuertas:
    def __init__(self, plc_ip: str, plc_port: int = 502, extra_params: Dict = None):
        self.plc_ip = plc_ip
        self.plc_port = plc_port
        self._client: Optional[ModbusTcpClient] = None
        self._puertas: Dict[str, ControladorPuerta] = {}
        self._extra_params_config = extra_params or {}
        self._extra_params_estado: Dict[str, Any] = {}
        self._conectado = False
        self._lock = threading.Lock()

    def conectar(self) -> bool:
        try:
            self._client = ModbusTcpClient(self.plc_ip, port=self.plc_port, timeout=5)
            if self._client.connect():
                log.info("Conexión Modbus OK → %s:%s", self.plc_ip, self.plc_port)
                self._conectado = True
                for p in self._puertas.values():
                    p._client = self._client
                return True
            self._conectado = False
            return False
        except Exception as e:
            log.error("Error conectando al PLC: %s", e)
            self._conectado = False
            return False

    def desconectar(self):
        for p in self._puertas.values():
            p.apagar_coils()
        if self._client:
            self._client.close()
        self._conectado = False
        log.info("PLC desconectado: %s:%s", self.plc_ip, self.plc_port)

    def registrar_puerta(self, config: ConfigPuerta):
        ctrl = ControladorPuerta(config, self._client)
        self._puertas[config.nombre] = ctrl
        log.info("Puerta registrada: %s", config.nombre)

    def puerta(self, nombre: str) -> Optional[ControladorPuerta]:
        return self._puertas.get(nombre)

    def nombres_puertas(self) -> List[str]:
        return list(self._puertas.keys())

    def leer_todos_estados(self) -> Dict[str, str]:
        return {nombre: ctrl.leer_estado() for nombre, ctrl in self._puertas.items()}

    def leer_extras(self) -> Dict[str, Any]:
        """Lee el estado actual de los extra_params desde el PLC."""
        if not self.conectado:
            return {}

        resultado = {}
        for key, cfg in self._extra_params_config.items():
            addr = cfg.get("addr")
            tipo = cfg.get("type", "coil")
            
            try:
                if tipo == "coil":
                    res = self._client.read_coils(addr, 1)
                    if not res.isError():
                        resultado[key] = res.bits[0]
                elif tipo == "register":
                    res = self._client.read_holding_registers(addr, 1)
                    if not res.isError():
                        resultado[key] = res.registers[0]
            except Exception as e:
                log.error("Error leyendo extra %s (addr:%s): %s", key, addr, e)
        
        self._extra_params_estado = resultado
        return resultado

    def escribir_extra_param(self, key: str, valor: Any) -> bool:
        """Escribe un valor en un extra_param específico."""
        if not self.conectado:
            return False
            
        cfg = self._extra_params_config.get(key)
        if not cfg or cfg.get("mode") != "write":
            log.warning("Intento de escritura en parámetro no permitido o inexistente: %s", key)
            return False
            
        addr = cfg.get("addr")
        tipo = cfg.get("type", "coil")
        
        try:
            with self._lock:
                if tipo == "coil":
                    res = self._client.write_coil(addr, bool(valor))
                    return not res.isError()
                elif tipo == "register":
                    res = self._client.write_register(addr, int(valor))
                    return not res.isError()
        except Exception as e:
            log.error("Error escribiendo extra %s (addr:%s): %s", key, addr, e)
        
        return False

    def apagar_todo(self):
        """Apaga todos los coils de todas las puertas."""
        for ctrl in self._puertas.values():
            ctrl.apagar_coils()

    @property
    def conectado(self) -> bool:
        if not self._conectado or self._client is None:
            return False
        # Verificar socket real y reconectar si es necesario
        if not self._client.is_socket_open():
            log.warning("Socket cerrado, intentando reconexión…")
            try:
                if self._client.connect():
                    log.info("Reconexión exitosa.")
                    return True
            except Exception:
                pass
            self._conectado = False
            return False
        return True

    @property
    def puertas(self) -> Dict[str, ControladorPuerta]:
        return self._puertas

    @property
    def todos_log_eventos(self) -> List[dict]:
        eventos: List[dict] = []
        for ctrl in self._puertas.values():
            eventos.extend(ctrl.log_eventos)
        return sorted(eventos, key=lambda e: e["ts"])


# ═══════════════════════════════════════════════════════════════════════════════
# PLCService — Singleton por horno
# ═══════════════════════════════════════════════════════════════════════════════

class PLCService:
    """
    Servicio centralizado para gestión de hornos.
    Crea y cachea un ManagerPuertas por horno.
    """

    def __init__(self):
        self._managers: Dict[str, ManagerPuertas] = {}
        self._lock = threading.Lock()

    def get_manager(self, horno_id: str) -> Optional[ManagerPuertas]:
        """Obtiene (o crea) el ManagerPuertas para un horno."""
        config = HORNOS_REGISTRY.get(horno_id)
        if config is None:
            return None
        if not config.operativo:
            return None

        with self._lock:
            if horno_id not in self._managers:
                mgr = ManagerPuertas(config.plc_ip, config.plc_port, config.extra_params)
                for puerta_cfg in config.puertas:
                    mgr.registrar_puerta(puerta_cfg)
                self._managers[horno_id] = mgr
            return self._managers[horno_id]

    def list_hornos(self) -> List[dict]:
        """Retorna lista resumida de todos los hornos registrados."""
        result = []
        for horno_id, cfg in HORNOS_REGISTRY.items():
            result.append(
                {
                    "id": cfg.id,
                    "nombre": cfg.nombre,
                    "disponible": cfg.operativo,
                    "plc_ip": cfg.plc_ip,
                }
            )
        return result


# ── Singleton global ──────────────────────────────────────────────────────────

_plc_hornos_service: Optional[PLCService] = None


def get_plc_hornos_service() -> PLCService:
    global _plc_hornos_service
    if _plc_hornos_service is None:
        _plc_hornos_service = PLCService()
    return _plc_hornos_service


# ═══════════════════════════════════════════════════════════════════════════════
# Backward-compatible legacy PLCService (usado por orchestrator_agent)
# ═══════════════════════════════════════════════════════════════════════════════

class PLCServiceLegacy:
    """
    Wrapper legacy para mantener compatibilidad con orchestrator_agent.py.
    Proporciona set_anomaly_flag / get_anomaly_status / set_break_signal
    usando la misma interfaz que el PLCService original.
    """

    def __init__(self):
        try:
            from backend.config import get_settings
            settings = get_settings()
            self._client: Optional[ModbusTcpClient] = None
            self._lock = threading.Lock()
            self._connected = False
            self.plc_ip = settings.PLC_IP
            self.plc_port = settings.PLC_PORT
            self.timeout = settings.PLC_TIMEOUT
            self.ADDR_ANOMALY = settings.PLC_MODBUS_ANOMALY_ADDRESS
            self.ADDR_BREAK = settings.PLC_MODBUS_BREAK_ADDRESS
            self.connect()
        except Exception as e:
            log.warning("PLCServiceLegacy: No se pudo inicializar — %s", e)
            self._connected = False
            self._client = None
            self._lock = threading.Lock()

    def connect(self) -> bool:
        with self._lock:
            try:
                if self._client:
                    self._client.close()
                self._client = ModbusTcpClient(
                    host=self.plc_ip, port=self.plc_port, timeout=self.timeout
                )
                self._connected = self._client.connect()
                return self._connected
            except Exception:
                self._connected = False
                return False

    def disconnect(self):
        with self._lock:
            if self._client:
                self._client.close()
                self._connected = False

    def is_connected(self) -> bool:
        return self._connected and self._client is not None

    def set_anomaly_flag(self, has_anomaly: bool) -> bool:
        value_to_write = not has_anomaly
        return self._write_coil(self.ADDR_ANOMALY, value_to_write)

    def get_anomaly_status(self) -> Optional[bool]:
        values = self._read_coils(self.ADDR_ANOMALY, 1)
        if values is None:
            return None
        return not values[0]

    def set_break_signal(self, activate: bool) -> bool:
        return self._write_coil(self.ADDR_BREAK, activate)

    def _read_coils(self, address: int, count: int = 1):
        if not self.is_connected():
            return None
        try:
            with self._lock:
                result = self._client.read_coils(address, count)
                if result.isError():
                    return None
                return result.bits[:count]
        except Exception:
            return None

    def _write_coil(self, address: int, value: bool) -> bool:
        if not self.is_connected():
            return False
        try:
            with self._lock:
                result = self._client.write_coil(address, value)
                return not (hasattr(result, 'isError') and result.isError())
        except Exception:
            return False


_plc_service_legacy: Optional[PLCServiceLegacy] = None


def get_plc_service() -> PLCServiceLegacy:
    """Backward-compatible singleton — usado por orchestrator_agent."""
    global _plc_service_legacy
    if _plc_service_legacy is None:
        _plc_service_legacy = PLCServiceLegacy()
    return _plc_service_legacy

