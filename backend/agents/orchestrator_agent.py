# -*- coding: utf-8 -*-
"""
Orchestrator Agent - Coordinador Principal del Sistema Multi-Agente
====================================================================
Este agente coordina todos los demás agentes y gestiona el estado global
del sistema de automatización de curvado.

Responsabilidades:
- Gestionar state machine del proceso completo
- Coordinar decisiones entre agentes
- Resolver conflictos de prioridades
- Integración con Gemini-2.0-Flash para decisiones complejas
- Recovery ante fallos
"""

from enum import Enum
from typing import Dict, Optional, List, Any
from datetime import datetime
import time
import asyncio

from backend.services.gemini_service import get_gemini_service
from backend.services.plc_service import get_plc_service
from backend.utils.logger import orchestrator_logger, log_decision


class ProcessState(Enum):
    """Estados del proceso de curvado"""
    IDLE = "idle"
    LOADING = "loading"
    HEATING = "heating"
    BENDING = "bending"
    COOLING = "cooling"
    UNLOADING = "unloading"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class Priority(Enum):
    """Niveles de prioridad para decisiones"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class OrchestratorAgent:
    """
    Agente orquestador que coordina el sistema completo
    
    Features:
    - State Machine para transiciones de proceso
    - Integración con Gemini para decisiones complejas
    - Sistema de prioridades
    - Manejo de errores y recovery
    - Logging detallado de decisiones
    """
    
    def __init__(self):
        self.logger = orchestrator_logger
        self.gemini = get_gemini_service()
        self.plc = get_plc_service()
        
        # Estado actual del sistema
        self.current_state = ProcessState.IDLE
        self.previous_state = ProcessState.IDLE
        
        # Contexto global del sistema
        self.system_context = {
            'start_time': datetime.now(),
            'current_piece': None,
            'furnace_temp': 0.0,
            'errors': [],
            'cycle_count': 0
        }
        
        # Registro de agentes subordinados
        self.agents = {}
        
        # Control de ejecución
        self._running = False
        self._retry_count = 0
        self._max_retries = 3
        
        self.logger.info("OrchestratorAgent inicializado")
    
    def register_agent(self, agent_name: str, agent_instance):
        """Registra un agente subordinado"""
        self.agents[agent_name] = agent_instance
        self.logger.info(f"Agente registrado: {agent_name}")
    
    # ========== STATE MACHINE ==========
    
    def transition_to(self, new_state: ProcessState, reason: str = "") -> bool:
        """
        Transición de estado con validación
        
        Args:
            new_state: Nuevo estado objetivo
            reason: Razón de la transición
        
        Returns:
            True si la transición es válida y se ejecutó
        """
        if not self._is_valid_transition(self.current_state, new_state):
            self.logger.warning(
                f"Transición inválida: {self.current_state.value} -> {new_state.value}"
            )
            return False
        
        self.previous_state = self.current_state
        self.current_state = new_state
        
        self.logger.info(
            f"Transición de estado: {self.previous_state.value} -> {new_state.value} | "
            f"Razón: {reason}"
        )
        
        # Ejecutar acciones de entrada del nuevo estado
        self._on_state_entry(new_state)
        
        return True
    
    def _is_valid_transition(self, from_state: ProcessState, to_state: ProcessState) -> bool:
        """Valida si una transición de estado es permitida"""
        # Matriz de transiciones válidas
        valid_transitions = {
            ProcessState.IDLE: [ProcessState.LOADING, ProcessState.MAINTENANCE],
            ProcessState.LOADING: [ProcessState.HEATING, ProcessState.ERROR, ProcessState.IDLE],
            ProcessState.HEATING: [ProcessState.BENDING, ProcessState.ERROR],
            ProcessState.BENDING: [ProcessState.COOLING, ProcessState.ERROR],
            ProcessState.COOLING: [ProcessState.UNLOADING, ProcessState.ERROR],
            ProcessState.UNLOADING: [ProcessState.IDLE, ProcessState.ERROR],
            ProcessState.ERROR: [ProcessState.IDLE, ProcessState.MAINTENANCE],
            ProcessState.MAINTENANCE: [ProcessState.IDLE]
        }
        
        return to_state in valid_transitions.get(from_state, [])
    
    def _on_state_entry(self, state: ProcessState):
        """Ejecuta acciones al entrar a un estado"""
        entry_actions = {
            ProcessState.IDLE: self._on_idle_entry,
            ProcessState.LOADING: self._on_loading_entry,
            ProcessState.HEATING: self._on_heating_entry,
            ProcessState.BENDING: self._on_bending_entry,
            ProcessState.COOLING: self._on_cooling_entry,
            ProcessState.UNLOADING: self._on_unloading_entry,
            ProcessState.ERROR: self._on_error_entry,
        }
        
        action = entry_actions.get(state)
        if action:
            action()
    
    def _on_idle_entry(self):
        """Acciones al entrar a IDLE"""
        self.logger.info("Sistema en reposo - Esperando nueva pieza")
        self.system_context['current_piece'] = None
        self._retry_count = 0
    
    def _on_loading_entry(self):
        """Acciones al entrar a LOADING"""
        self.logger.info("Iniciando carga de pieza al horno")
        # Aquí se comunicaría con ProductionAgent
        if 'production' in self.agents:
            piece_data = self.agents['production'].get_next_piece()
            self.system_context['current_piece'] = piece_data
    
    def _on_heating_entry(self):
        """Acciones al entrar a HEATING"""
        self.logger.info("Iniciando rampa de calentamiento")
        # Aquí se comunicaría con ThermalAgent
        if 'thermal' in self.agents:
            self.agents['thermal'].start_heating_cycle(
                self.system_context.get('current_piece')
            )
    
    def _on_bending_entry(self):
        """Acciones al entrar a BENDING"""
        self.logger.info("Proceso de curvado en progreso")
    
    def _on_cooling_entry(self):
        """Acciones al entrar a COOLING"""
        self.logger.info("Iniciando enfriamiento controlado")
        if 'thermal' in self.agents:
            self.agents['thermal'].start_cooling_cycle()
    
    def _on_unloading_entry(self):
        """Acciones al entrar a UNLOADING"""
        self.logger.info("Descargando pieza del horno")
        self.system_context['cycle_count'] += 1
    
    def _on_error_entry(self):
        """Acciones al entrar a ERROR"""
        self.logger.error("Sistema en estado de error - Aplicando recovery")
        self.plc.set_anomaly_flag(has_anomaly=True)
        self._attempt_recovery()
    
    # ========== DECISION MAKING ==========
    
    async def make_decision(self, decision_context: Dict) -> Dict[str, Any]:
        """
        Toma una decisión usando Gemini o reglas heurísticas
        
        Args:
            decision_context: Contexto de la decisión
        
        Returns:
            Dict con la decisión tomada
        """
        prompt = f"""Analiza el siguiente contexto del sistema de curvado y recomienda la siguiente acción:

Estado actual: {self.current_state.value}
Contexto: {decision_context}

¿Cuál debe ser la siguiente acción? Considera:
1. Seguridad del proceso
2. Optimización de throughput
3. Calidad del producto

Responde con:
{{
  "action": "<acción recomendada>",
  "next_state": "<próximo estado si aplica>",
  "reasoning": "<justificación>",
  "confidence": 0.0-1.0,
  "risks": ["riesgo1", "riesgo2"]
}}"""
        
        # Usar Gemini para decisión
        decision = self.gemini.generate_response(
            prompt=prompt,
            context={
                'system_context': self.system_context,
                'decision_context': decision_context
            }
        )
        
        # Log de la decisión
        confidence = decision.get('confidence', 0.5)
        log_decision('orchestrator', decision, confidence)
        
        return decision
    
    # ========== CONFLICT RESOLUTION ==========
    
    def resolve_conflict(self, conflicts: List[Dict]) -> Dict:
        """
        Resuelve conflictos entre agentes usando sistema de prioridades
        
        Args:
            conflicts: Lista de decisiones conflictivas
        
        Returns:
            Decisión final
        """
        if not conflicts:
            return {}
        
        # Ordenar por prioridad
        sorted_conflicts = sorted(
            conflicts,
            key=lambda x: x.get('priority', Priority.LOW.value),
            reverse=True
        )
        
        winner = sorted_conflicts[0]
        
        self.logger.info(
            f"Conflicto resuelto: {len(conflicts)} opciones, "
            f"ganador: {winner.get('agent', 'unknown')}"
        )
        
        return winner
    
    # ========== ERROR RECOVERY ==========
    
    def _attempt_recovery(self):
        """Intenta recuperarse de un estado de error"""
        if self._retry_count >= self._max_retries:
            self.logger.critical(
                f"Recovery fallido tras {self._max_retries} intentos - "
                "Se requiere intervención manual"
            )
            return
        
        self._retry_count += 1
        self.logger.info(f"Intento de recovery #{self._retry_count}")
        
        # Estrategia de recovery: volver a IDLE
        time.sleep(5 * self._retry_count)  # Backoff exponencial
        
        if self.transition_to(ProcessState.IDLE, "Recovery automático"):
            self.plc.set_anomaly_flag(has_anomaly=False)
            self.logger.info("Recovery exitoso")
    
    # ========== MAIN LOOP ==========
    
    async def run(self):
        """Loop principal del orquestador"""
        self._running = True
        self.logger.info("Orchestrator loop iniciado")
        
        while self._running:
            try:
                # Ejecutar lógica según estado actual
                await self._execute_state_logic()
                
                # Verificar condiciones de error
                if await self._check_error_conditions():
                    self.transition_to(ProcessState.ERROR, "Condición de error detectada")
                
                await asyncio.sleep(1)  # Ciclo de 1 segundo
                
            except Exception as e:
                self.logger.error(f"Error en loop del orchestrator: {e}")
                self.transition_to(ProcessState.ERROR, f"Excepción: {str(e)}")
    
    async def _execute_state_logic(self):
        """Ejecuta lógica específica del estado actual"""
        # Placeholder - cada estado tendría su lógica específica
        pass
    
    async def _check_error_conditions(self) -> bool:
        """Verifica condiciones de error del sistema"""
        # Placeholder - verificar temperaturas, PLCs, etc.
        return False
    
    def stop(self):
        """Detiene el loop del orquestador"""
        self._running = False
        self.logger.info("Orchestrator detenido")
    
    def get_status(self) -> Dict:
        """Obtiene estado actual del orquestador"""
        return {
            'current_state': self.current_state.value,
            'previous_state': self.previous_state.value,
            'system_context': self.system_context,
            'registered_agents': list(self.agents.keys()),
            'running': self._running,
            'retry_count': self._retry_count
        }


# Singleton
_orchestrator: Optional[OrchestratorAgent] = None

def get_orchestrator() -> OrchestratorAgent:
    """Obtiene instancia singleton del orquestador"""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = OrchestratorAgent()
    return _orchestrator


if __name__ == "__main__":
    # Test del orchestrator
    orchestrator = get_orchestrator()
    
    print("=== Test Orchestrator Agent ===\n")
    
    # Test 1: Transiciones de estado
    print("1. Probando transiciones de estado...")
    print(f"   Estado inicial: {orchestrator.current_state.value}")
    
    orchestrator.transition_to(ProcessState.LOADING, "Test de carga")
    print(f"   Tras LOADING: {orchestrator.current_state.value}")
    
    orchestrator.transition_to(ProcessState.HEATING, "Test de calentamiento")
    print(f"   Tras HEATING: {orchestrator.current_state.value}")
    
    # Test 2: Transición inválida
    print("\n2. Probando transición inválida...")
    invalid = orchestrator.transition_to(ProcessState.IDLE, "Debería fallar")
    print(f"   Resultado: {'Falló correctamente' if not invalid else 'ERROR'}")
    
    # Test 3: Get status
    print("\n3. Estado del orchestrator...")
    status = orchestrator.get_status()
    print(f"   Estado: {status['current_state']}")
    print(f"   Ciclos completados: {status['system_context']['cycle_count']}")
