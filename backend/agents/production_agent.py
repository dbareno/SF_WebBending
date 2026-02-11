# -*- coding: utf-8 -*-
"""
Production Agent - Gestión Inteligente de Buffer
=================================================
Agente responsable de la gestión del buffer de piezas entrantes y
asignación automática de cargas al horno.

Funcionalidades:
- Algoritmo de asignación automática basado en criterios múltiples
- Valid ación Go/No Go multi-criterio
- Optimización de throughput
- Secuenciación para minimizar cambios
"""

from typing import List, Dict, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
import pandas as pd

from backend.services.database_service import get_database_service
from backend.services.gemini_service import get_gemini_service
from backend.utils.logger import production_logger, log_decision


@dataclass
class Piece:
    """Representa una pieza en el buffer"""
    id: str
    op: str  # Orden de producción
    material: str
    priority: str  # 'low', 'medium', 'high', 'critical'
    entry_time: datetime
    recipe_required: str
    estimated_cycle_time: int  # minutos
    special_requirements: List[str]


class ProductionAgent:
    """
    Agente de producción para gestión de buffer y asignación
    
    Criterios de asignación:
    1. Prioridad de orden
    2. Compatibilidad de material
    3. Temperatura actual vs requerida
    4. Minimizar cambios de configuración
    5. Maximizar throughput
    """
    
    def __init__(self):
        self.logger = production_logger
        self.db = get_database_service()
        self.gemini = get_gemini_service()
        
        # Buffer de piezas entrantes
        self.buffer: List[Piece] = []
        
        # Historial de asignaciones
        self.assignment_history = []
        
        # Configuración actual del horno
        self.current_config = {
            'temperature': 0,
            'recipe': None,
            'last_material': None
        }
        
        self.logger.info("ProductionAgent inicializado")
    
    def load_buffer_from_db(self, limit: int = 50) -> int:
        """
        Carga piezas desde la base de datos al buffer
        
        Returns:
            Número de piezas cargadas
        """
        try:
            # Obtener piezas pendientes (asumiendo tabla de órdenes)
            # Este es un placeholder - ajustar según estructura real de BD
            df = self.db.execute_query(
                """
                SELECT TOP {} op, material, priority, entry_time 
                FROM production_queue 
                WHERE status = 'pending'
                ORDER BY priority DESC, entry_time ASC
                """.format(limit),
                self.db._get_engine(self.db.db_configs.planta)
            )
            
            self.buffer = [
                Piece(
                    id=f"P{idx:04d}",
                    op=row['op'],
                    material=row['material'],
                    priority=row['priority'],
                    entry_time=row['entry_time'],
                    recipe_required=self._get_recipe_for_material(row['material']),
                    estimated_cycle_time=self._estimate_cycle_time(row['material']),
                    special_requirements=[]
                )
                for idx, row in df.iterrows()
            ]
            
            self.logger.info(f"Buffer cargado: {len(self.buffer)} piezas")
            return len(self.buffer)
            
        except Exception as e:
            self.logger.error(f"Error cargando buffer: {e}")
            return 0
    
    def get_next_piece(self) -> Optional[Dict]:
        """
        Obtiene la siguiente pieza a cargar usando algoritmo de asignación
        
        Returns:
            Dict con datos de la pieza o None si no hay piezas válidas
        """
        if not self.buffer:
            self.logger.info("Buffer vacío")
            return None
        
        # Aplicar algoritmo de asignación
        piece, score = self._assign_piece()
        
        if piece is None:
            self.logger.warning("No hay piezas asignables en este momento")
            return None
        
        # Validar Go/No Go
        go_no_go, reasons = self.validate_go_no_go(piece)
        
        if not go_no_go:
            self.logger.warning(
                f"Pieza {piece.id} falló validación Go/No Go: {reasons}"
            )
            return None
        
        # Registrar asignación
        self.assignment_history.append({
            'piece_id': piece.id,
            'timestamp': datetime.now(),
            'score': score,
            'reasons': reasons
        })
        
        self.logger.info(
            f"Pieza asignada: {piece.id} | Material: {piece.material} | "
            f"Score: {score:.2f}"
        )
        
        return {
            'id': piece.id,
            'op': piece.op,
            'material': piece.material,
            'recipe': piece.recipe_required,
            'estimated_time': piece.estimated_cycle_time
        }
    
    def _assign_piece(self) -> Tuple[Optional[Piece], float]:
        """
        Algoritmo de asignación automática
        
        Returns:
            Tuple (pieza_seleccionada, score)
        """
        scores = []
        
        for piece in self.buffer:
            score = self._calculate_assignment_score(piece)
            scores.append((piece, score))
        
        # Ordenar por score descendente
        scores.sort(key=lambda x: x[1], reverse=True)
        
        if scores:
            return scores[0]
        return None, 0.0
    
    def _calculate_assignment_score(self, piece: Piece) -> float:
        """
        Calcula score de asignación basado en múltiples criterios
        
        Score range: 0-100
        """
        score = 0.0
        
        # 1. Prioridad de orden (0-30 puntos)
        priority_scores = {
            'critical': 30,
            'high': 20,
            'medium': 10,
            'low': 0
        }
        score += priority_scores.get(piece.priority, 0)
        
        # 2. Compatibilidad de receta (0-25 puntos)
        if piece.recipe_required == self.current_config['recipe']:
            score += 25  # Misma receta, sin cambio
        else:
            score += 10  # Requiere cambio de receta
        
        # 3. Compatibilidad de material (0-20 puntos)
        if piece.material == self.current_config['last_material']:
            score += 20  # Mismo material, optimiza proceso
        else:
            score += 5
        
        # 4. Tiempo de espera (0-15 puntos)
        wait_time = (datetime.now() - piece.entry_time).total_seconds() / 3600  # horas
        score += min(wait_time * 2, 15)  # Max 15 puntos
        
        # 5. Eficiencia de ciclo (0-10 puntos)
        if piece.estimated_cycle_time < 120:  # Ciclos cortos
            score += 10
        else:
            score += 5
        
        return score
    
    def validate_go_no_go(self, piece: Piece) -> Tuple[bool, List[str]]:
        """
        Validación Go/No Go multi-criterio
        
        Returns:
            Tuple (go/no_go, razones)
        """
        reasons = []
        go = True
        
        # 1. Disponibilidad de espacio en horno
        if not self._check_furnace_available():
            go = False
            reasons.append("Horno no disponible - ocupado")
        
        # 2. Compatibilidad de receta
        if not self._check_recipe_compatible(piece.recipe_required):
            go = False
            reasons.append(f"Receta {piece.recipe_required} no compatible con config actual")
        
        # 3. Temperatura actual
        temp_ok, temp_msg = self._check_temperature_ready(piece)
        if not temp_ok:
            go = False
            reasons.append(temp_msg)
        
        # 4. Recursos energéticos (placeholder)
        if not self._check_energy_available():
            go = False
            reasons.append("Recursos energéticos insuficientes")
        
        # Si todo OK
        if go:
            reasons.append("Todas las validaciones pasadas")
        
        return go, reasons
    
    def _check_furnace_available(self) -> bool:
        """Verifica disponibilidad del horno"""
        # Placeholder - verificar con orchestrator o PLC
        return True
    
    def _check_recipe_compatible(self, recipe: str) -> bool:
        """Verifica compatibilidad de receta"""
        # Placeholder - lógica de compatibilidad
        return True
    
    def _check_temperature_ready(self, piece: Piece) -> Tuple[bool, str]:
        """Verifica si temperatura está lista"""
        # Placeholder - verificar temperatura actual vs requerida
        current_temp = self.current_config['temperature']
        
        # Asumiendo que cada receta tiene una temp requerida
        required_temp = 650  # Placeholder
        
        if abs(current_temp - required_temp) < 30:
            return True, "Temperatura adecuada"
        else:
            return False, f"Temperatura no lista: actual={current_temp}°C, req={required_temp}°C"
    
    def _check_energy_available(self) -> bool:
        """Verifica recursos energéticos"""
        # Placeholder - verificar disponibilidad energética
        return True
    
    def _get_recipe_for_material(self, material: str) -> str:
        """Obtiene receta para un material"""
        # Placeholder - mapeo material -> receta
        return "recipe_default"
    
    def _estimate_cycle_time(self, material: str) -> int:
        """Estima tiempo de ciclo en minutos"""
        # Placeholder - estimación basada en material
        return 180  # 3 horas default
    
    def update_current_config(self, config: Dict):
        """Actualiza configuración actual del horno"""
        self.current_config.update(config)
        self.logger.info(f"Configuración actualizada: {config}")
    
    def get_buffer_status(self) -> Dict:
        """Obtiene estado actual del buffer"""
        return {
            'total_pieces': len(self.buffer),
            'by_priority': self._count_by_priority(),
            'oldest_piece': min([p.entry_time for p in self.buffer]) if self.buffer else None,
            'estimated_total_time': sum([p.estimated_cycle_time for p in self.buffer])
        }
    
    def _count_by_priority(self) -> Dict[str, int]:
        """Cuenta piezas por prioridad"""
        counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
        for piece in self.buffer:
            counts[piece.priority] = counts.get(piece.priority, 0) + 1
        return counts


# Singleton
_production_agent: Optional[ProductionAgent] = None

def get_production_agent() -> ProductionAgent:
    """Obtiene instancia singleton"""
    global _production_agent
    if _production_agent is None:
        _production_agent = ProductionAgent()
    return _production_agent
