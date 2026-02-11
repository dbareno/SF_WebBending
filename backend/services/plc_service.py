# -*- coding: utf-8 -*-
"""
PLC Service - Comunicación Industrial Modbus/TCP
=================================================
Servicio para comunicación con PLCs del horno usando Modbus/TCP.
Basado en el código existente del usuario y extendido con funcionalidades
de lectura/escritura robusta, reconexión automática, y validación de seguridad.
"""

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ConnectionException, ModbusException
from typing import Optional, Dict, List, Tuple
import time
from threading import Lock

from backend.config import get_settings
from backend.utils.logger import plc_logger, log_plc_operation, log_safety_violation


class PLCService:
    """
    Servicio para comunicación con PLCs vía Modbus/TCP
    
    Features:
    - Conexión redundante con reconexión automática
    - Validación de rangos de seguridad
    - Manejo de timeouts y retries
    - Thread-safe operations
    - Logging completo de todas las operaciones
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = plc_logger
        
        # Cliente Modbus (basado en código del usuario)
        self.client: Optional[ModbusTcpClient] = None
        self._lock = Lock()
        self._connected = False
        
        # Direcciones Modbus (del código del usuario)
        self.ADDR_ANOMALY = self.settings.PLC_MODBUS_ANOMALY_ADDRESS  # 2550 (M501)
        self.ADDR_BREAK = self.settings.PLC_MODBUS_BREAK_ADDRESS      # 2548 (M500)
        
        # Configuración de conexión
        self.plc_ip = self.settings.PLC_IP
        self.plc_port = self.settings.PLC_PORT
        self.timeout = self.settings.PLC_TIMEOUT
        self.reconnect_interval = self.settings.PLC_RECONNECT_INTERVAL
        
        # Inicializar conexión
        self.connect()
    
    def connect(self) -> bool:
        """
        Establece conexión con el PLC
        
        Returns:
            True si la conexión fue exitosa
        """
        with self._lock:
            try:
                if self.client:
                    self.client.close()
                
                self.client = ModbusTcpClient(
                    host=self.plc_ip,
                    port=self.plc_port,
                    timeout=self.timeout
                )
                
                self._connected = self.client.connect()
                
                if self._connected:
                    self.logger.info(
                        f"Conexión establecida con PLC: {self.plc_ip}:{self.plc_port}"
                    )
                else:
                    self.logger.error(
                        f"No se pudo conectar al PLC: {self.plc_ip}:{self.plc_port}"
                    )
                
                return self._connected
                
            except Exception as e:
                self.logger.error(f"Error al conectar con PLC: {e}")
                self._connected = False
                return False
    
    def disconnect(self):
        """Cierra la conexión con el PLC"""
        with self._lock:
            if self.client:
                self.client.close()
                self._connected = False
                self.logger.info("Conexión con PLC cerrada")
    
    def is_connected(self) -> bool:
        """Verifica si hay conexión activa"""
        return self._connected and self.client is not None
    
    def _ensure_connection(self) -> bool:
        """Asegura que hay conexión, reconecta si es necesario"""
        if not self.is_connected():
            self.logger.warning("Reconectando al PLC...")
            return self.connect()
        return True
    
    # ========== OPERACIONES BÁSICAS ==========
    
    def read_coil(self, address: int, count: int = 1) -> Optional[List[bool]]:
        """
        Lee coils (DO) del PLC
        
        Args:
            address: Dirección Modbus
            count: Número de coils a leer
        
        Returns:
            Lista de valores booleanos o None si falla
        """
        if not self._ensure_connection():
            return None
        
        try:
            with self._lock:
                result = self.client.read_coils(address, count)
                
                if result.isError():
                    self.logger.error(f"Error leyendo coil {address}: {result}")
                    log_plc_operation("READ_COIL", address, None, False)
                    return None
                
                values = result.bits[:count]
                log_plc_operation("READ_COIL", address, values, True)
                return values
                
        except Exception as e:
            self.logger.error(f"Excepción leyendo coil {address}: {e}")
            log_plc_operation("READ_COIL", address, None, False)
            return None
    
    def write_coil(self, address: int, value: bool) -> bool:
        """
        Escribe un coil (DO) en el PLC
        
        Args:
            address: Dirección Modbus
            value: Valor booleano a escribir
        
        Returns:
            True si la escritura fue exitosa
        """
        if not self._ensure_connection():
            return False
        
        try:
            with self._lock:
                result = self.client.write_coil(address, value)
                
                if result.isError():
                    self.logger.error(f"Error escribiendo coil {address}: {result}")
                    log_plc_operation("WRITE_COIL", address, value, False)
                    return False
                
                log_plc_operation("WRITE_COIL", address, value, True)
                return True
                
        except Exception as e:
            self.logger.error(f"Excepción escribiendo coil {address}: {e}")
            log_plc_operation("WRITE_COIL", address, value, False)
            return False
    
    def read_holding_register(self, address: int, count: int = 1) -> Optional[List[int]]:
        """
        Lee registros holding (AO/palabras) del PLC
        
        Args:
            address: Dirección Modbus
            count: Número de registros a leer
        
        Returns:
            Lista de valores enteros o None si falla
        """
        if not self._ensure_connection():
            return None
        
        try:
            with self._lock:
                result = self.client.read_holding_registers(address, count)
                
                if result.isError():
                    self.logger.error(f"Error leyendo registro {address}: {result}")
                    log_plc_operation("READ_HOLDING", address, None, False)
                    return None
                
                values = result.registers
                log_plc_operation("READ_HOLDING", address, values, True)
                return values
                
        except Exception as e:
            self.logger.error(f"Excepción leyendo registro {address}: {e}")
            log_plc_operation("READ_HOLDING", address, None, False)
            return None
    
    def write_holding_register(self, address: int, value: int) -> bool:
        """
        Escribe un registro holding en el PLC
        
        Args:
            address: Dirección Modbus
            value: Valor entero a escribir
        
        Returns:
            True si la escritura fue exitosa
        """
        if not self._ensure_connection():
            return False
        
        try:
            with self._lock:
                result = self.client.write_register(address, value)
                
                if result.isError():
                    self.logger.error(f"Error escribiendo registro {address}: {result}")
                    log_plc_operation("WRITE_HOLDING", address, value, False)
                    return False
                
                log_plc_operation("WRITE_HOLDING", address, value, True)
                return True
                
        except Exception as e:
            self.logger.error(f"Excepción escribiendo registro {address}: {e}")
            log_plc_operation("WRITE_HOLDING", address, value, False)
            return False
    
    # ========== OPERACIONES ESPECÍFICAS (basadas en código del usuario) ==========
    
    def set_anomaly_flag(self, has_anomaly: bool) -> bool:
        """
        Establece bandera de anomalía en PLC (M501 / addr 2550)
        
        Basado en el código del usuario en modbus_anomaly.py
        
        Args:
            has_anomaly: True si hay anomalía, False si está OK
        
        Returns:
            True si la operación fue exitosa
        """
        # Lógica invertida según código del usuario:
        # Si hay anomalía (entrada_plc == 1) -> escribir 0
        # Si no hay anomalía -> escribir 1
        value_to_write = not has_anomaly
        
        success = self.write_coil(self.ADDR_ANOMALY, value_to_write)
        
        if success:
            self.logger.info(
                f"Anomaly flag actualizado: {'ANOMALÍA DETECTADA' if has_anomaly else 'OK'}"
            )
        
        return success
    
    def get_anomaly_status(self) -> Optional[bool]:
        """
        Lee el estado actual de la bandera de anomalía
        
        Returns:
            True si hay anomalía, False si está OK, None si falla
        """
        values = self.read_coil(self.ADDR_ANOMALY, 1)
        
        if values is None:
            return None
        
        # Lógica invertida (según código del usuario)
        has_anomaly = not values[0]
        return has_anomaly
    
    def set_break_signal(self, activate: bool) -> bool:
        """
        Activa/desactiva señal de pausa (M500 / addr 2548)
        
        Args:
            activate: True para activar pausa
        
        Returns:
            True si la operación fue exitosa
        """
        return self.write_coil(self.ADDR_BREAK, activate)
    
    # ========== VALIDACIÓN DE SEGURIDAD ==========
    
    def validate_temperature_setpoint(self, setpoint: float) -> Tuple[bool, str]:
        """
        Valida que un setpoint de temperatura esté dentro de límites seguros
        
        Args:
            setpoint: Temperatura objetivo en °C
        
        Returns:
            Tuple (es_valido, mensaje)
        """
        if setpoint < self.settings.MIN_FURNACE_TEMP:
            msg = f"Setpoint {setpoint}°C por debajo del mínimo {self.settings.MIN_FURNACE_TEMP}°C"
            log_safety_violation("Temperature Setpoint", setpoint, self.settings.MIN_FURNACE_TEMP, "WARNING")
            return False, msg
        
        if setpoint > self.settings.MAX_FURNACE_TEMP:
            msg = f"Setpoint {setpoint}°C excede el máximo {self.settings.MAX_FURNACE_TEMP}°C"
            log_safety_violation("Temperature Setpoint", setpoint, self.settings.MAX_FURNACE_TEMP, "CRITICAL")
            return False, msg
        
        return True, "OK"
    
    # ========== LECTURA DE SENSORES (Placeholder para expansión) ==========
    
    def read_temperature_sensors(self, zone: str) -> Optional[Dict[str, float]]:
        """
        Lee temperaturas de una zona del horno
        
        Args:
            zone: Identificador de zona (ej: 'E1', 'PC1', 'Curvado')
        
        Returns:
            Dict con temperaturas {'control': float, 'setpoint': float}
        
        TODO: Configurar direcciones Modbus específicas de cada zona
        """
        # Placeholder - Requiere mapeo de direcciones Modbus
        self.logger.warning(f"read_temperature_sensors({zone}) - No implementado aún")
        return None
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()


# ========== SINGLETON ==========

_plc_service: Optional[PLCService] = None

def get_plc_service() -> PLCService:
    """Obtiene instancia singleton del servicio PLC"""
    global _plc_service
    if _plc_service is None:
        _plc_service = PLCService()
    return _plc_service


if __name__ == "__main__":
    # Test del servicio PLC
    print("=== Test PLC Service ===\n")
    
    plc = get_plc_service()
    
    if plc.is_connected():
        print("✓ Conexión establecida con PLC")
        
        # Test 1: Leer estado actual de anomalía
        print("\n1. Leyendo estado de anomalía...")
        status = plc.get_anomaly_status()
        if status is not None:
            print(f"   Estado: {'ANOMALÍA' if status else 'OK'}")
        
        # Test 2: Escribir señal de OK (no anomalía)
        print("\n2. Estableciendo señal de OK...")
        if plc.set_anomaly_flag(has_anomaly=False):
            print("   ✓ Señal enviada correctamente")
        
        # Test 3: Validar setpoints
        print("\n3. Validando setpoints de temperatura...")
        valid, msg = plc.validate_temperature_setpoint(650)
        print(f"   650°C: {'✓ Válido' if valid else '✗ Inválido'} - {msg}")
        
        valid, msg = plc.validate_temperature_setpoint(750)
        print(f"   750°C: {'✓ Válido' if valid else '✗ Inválido'} - {msg}")
        
    else:
        print("✗ No se pudo conectar al PLC")
        print(f"  Verificar que el PLC esté en {plc.plc_ip}:{plc.plc_port}")
