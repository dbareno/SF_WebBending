# -*- coding: utf-8 -*-
"""
Gemini Service - Cliente para Google Gemini 2.0 Flash
=====================================================
Servicio para integración con Gemini-2.0-Flash para toma de decisiones
inteligentes en el sistema de automatización industrial.
"""

import google.generativeai as genai
from typing import Dict, List, Optional, Any
import json
import time
from datetime import datetime

from backend.config import get_settings
from backend.utils.logger import gemini_logger


class GeminiService:
    """
    Cliente para interactuar con Gemini-2.0-Flash
    
    Funcionalidades:
    - Prompt engineering para decisiones industriales
    - Rate limiting y manejo de cuotas
    - Fallback a reglas heurísticas si API no disponible
    - Logging de todas las interacciones
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = gemini_logger
        
        # Configurar API key
        genai.configure(api_key=self.settings.GOOGLE_API_KEY)
        
        # Configuración del modelo
        self.generation_config = {
            "temperature": self.settings.GEMINI_TEMPERATURE,
            "top_p": 0.95,
            "top_k": 64,
            "max_output_tokens": self.settings.GEMINI_MAX_TOKENS,
        }
        
        # Inicializar modelo
        self.model = genai.GenerativeModel(
            model_name=self.settings.GEMINI_MODEL,
            generation_config=self.generation_config
        )
        
        # Sistema de prompts
        self.system_prompt = self._build_system_prompt()
        
        # Rate limiting
        self._last_call_time = 0
        self._min_interval = 1.0  # Mínimo 1 segundo entre llamadas
        
        self.logger.info(f"GeminiService inicializado con modelo: {self.settings.GEMINI_MODEL}")
    
    def _build_system_prompt(self) -> str:
        """Construye el prompt del sistema para contexto industrial"""
        return """Eres un asistente de IA especializado en automatización industrial para un sistema de curvado de vidrio.

Tu rol es ayudar en la toma de decisiones para:
1. Gestión de buffer y asignación de cargas al horno
2. Control térmico y ajuste de recetas
3. Análisis de calidad y detección de anomalías
4. Optimización de throughput y eficiencia

IMPORTANTE:
- Todas tus respuestas deben ser en formato JSON válido
- Prioriza SIEMPRE la seguridad industrial
- Si no tienes suficiente información, solicítala en lugar de adivinar
- Proporciona un campo 'confidence' (0-1) indicando tu nivel de certeza
- Incluye siempre un campo 'reasoning' explicando tu decisión

Restricciones de seguridad:
- Temperatura máxima del horno: 700°C
- Gradiente máximo de temperatura: 50°C/min
- No sugerir acciones que puedan comprometer la integridad del equipo"""
    
    def _wait_rate_limit(self):
        """Implementa rate limiting básico"""
        current_time = time.time()
        elapsed = current_time - self._last_call_time
        
        if elapsed < self._min_interval:
            wait_time = self._min_interval - elapsed
            time.sleep(wait_time)
        
        self._last_call_time = time.time()
    
    def generate_response(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
        retry_count: int = 3
    ) -> Optional[Dict[str, Any]]:
        """
        Genera respuesta de Gemini con contexto estructurado
        
        Args:
            prompt: Pregunta o instrucción
            context: Contexto adicional (estado del sistema, datos, etc.)
            retry_count: Número de reintentos en caso de falla
        
        Returns:
            Dict con la respuesta parseada o None si falla
        """
        # Construir prompt completo con contexto
        full_prompt = self._build_full_prompt(prompt, context)
        
        # Log del prompt
        self.logger.info(f"Generando respuesta Gemini | Prompt: {prompt[:100]}...")
        
        # Rate limiting
        self._wait_rate_limit()
        
        # Intentar generar respuesta
        for attempt in range(retry_count):
            try:
                # Llamar a Gemini
                response = self.model.generate_content(full_prompt)
                
                # Parsear respuesta
                result = self._parse_response(response)
                
                if result:
                    self.logger.info(
                        f"Respuesta Gemini exitosa | Confidence: {result.get('confidence', 'N/A')}"
                    )
                    return result
                
            except Exception as e:
                self.logger.error(f"Error en llamada a Gemini (intento {attempt + 1}/{retry_count}): {e}")
                
                if attempt < retry_count - 1:
                    time.sleep(2 ** attempt)  # Backoff exponencial
        
        self.logger.warning("Fallando a heurística tras fallos en Gemini")
        return self._fallback_heuristic(prompt, context)
    
    def _build_full_prompt(self, prompt: str, context: Optional[Dict]) -> str:
        """Construye prompt completo con contexto"""
        parts = [self.system_prompt, "\n\n"]
        
        if context:
            parts.append("CONTEXTO DEL SISTEMA:\n")
            parts.append(json.dumps(context, indent=2, ensure_ascii=False))
            parts.append("\n\n")
        
        parts.append("INSTRUCCIÓN:\n")
        parts.append(prompt)
        parts.append("\n\nResponde SOLO con un objeto JSON válido siguiendo el formato especificado.")
        
        return "".join(parts)
    
    def _parse_response(self, response) -> Optional[Dict]:
        """Parsea respuesta de Gemini a dict"""
        try:
            text = response.text.strip()
            
            # Buscar JSON en la respuesta
            if "```json" in text:
                # Extraer JSON de bloque de código
                start = text.find("```json") + 7
                end = text.find("```", start)
                text = text[start:end].strip()
            elif "```" in text:
                # Extraer de bloque genérico
                start = text.find("```") + 3
                end = text.find("```", start)
                text = text[start:end].strip()
            
            # Parsear JSON
            result = json.loads(text)
            return result
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Error parseando JSON de Gemini: {e}")
            self.logger.debug(f"Respuesta raw: {response.text}")
            return None
        except Exception as e:
            self.logger.error(f"Error procesando respuesta de Gemini: {e}")
            return None
    
    def _fallback_heuristic(self, prompt: str, context: Optional[Dict]) -> Dict:
        """
        Lógica heurística de respaldo cuando Gemini no está disponible
        
        Returns:
            Respuesta básica con baja confianza
        """
        return {
            "action": "wait",
            "reasoning": "API Gemini no disponible - usando heurística de seguridad",
            "confidence": 0.3,
            "fallback": True,
            "timestamp": datetime.now().isoformat()
        }
    
    # ========== PROMPTS ESPECIALIZADOS ==========
    
    def decide_buffer_assignment(
        self,
        buffer_pieces: List[Dict],
        furnace_state: Dict,
        constraints: Dict
    ) -> Dict:
        """
        Decide qué pieza del buffer asignar al horno
        
        Args:
            buffer_pieces: Lista de piezas en buffer
            furnace_state: Estado actual del horno
            constraints: Restricciones (capacidad, temp actual, etc.)
        
        Returns:
            Decisión con formato {piece_id, go_no_go, reasoning, confidence}
        """
        prompt = f"""Analiza el buffer de piezas y el estado del horno para decidir qué pieza cargar.

Criterios a considerar:
1. Prioridad de la orden de producción
2. Compatibilidad de receta con temperatura actual
3. Minimizar cambios de configuración
4. Maximizar throughput

Responde con:
{{
  "piece_id": "<ID de la pieza seleccionada>",
  "go_no_go": true/false,
  "reasoning": "<explicación de la decisión>",
  "confidence": 0.0-1.0,
  "estimated_cycle_time": <minutos>,
  "required_actions": ["acción1", "acción2"]
}}"""
        
        context = {
            "buffer_pieces": buffer_pieces,
            "furnace_state": furnace_state,
            "constraints": constraints,
            "timestamp": datetime.now().isoformat()
        }
        
        return self.generate_response(prompt, context) or self._fallback_heuristic(prompt, context)
    
    def analyze_thermal_deviation(
        self,
        current_temp: float,
        setpoint: float,
        zone: str,
        history: List[float]
    ) -> Dict:
        """
        Analiza desviación térmica y sugiere acciones correctivas
        
        Args:
            current_temp: Temperatura actual
            setpoint: Temperatura objetivo
            zone: Zona del horno
            history: Histórico de temperaturas
        
        Returns:
            Análisis con sugerencias de ajuste
        """
        deviation = current_temp - setpoint
        
        prompt = f"""Analiza la siguiente desviación térmica en zona {zone}:

Temperatura actual: {current_temp}°C
Setpoint: {setpoint}°C
Desviación: {deviation}°C

Histórico reciente: {history[-10:]}

¿Se requiere ajuste de la rampa térmica? ¿Qué acción recomiendas?

Responde con:
{{
  "action": "maintain|adjust|alert",
  "adjustment_value": <nuevo setpoint si aplica>,
  "urgency": "low|medium|high",
  "reasoning": "<análisis>",
  "confidence": 0.0-1.0
}}"""
        
        context = {
            "current_temp": current_temp,
            "setpoint": setpoint,
            "zone": zone,
            "deviation": deviation,
            "history": history
        }
        
        return self.generate_response(prompt, context) or self._fallback_heuristic(prompt, context)
    
    def detect_anomaly(
        self,
        sensor_data: Dict[str, float],
        thresholds: Dict[str, tuple]
    ) -> Dict:
        """
        Detecta anomalías en datos de sensores
        
        Args:
            sensor_data: Datos actuales de sensores
            thresholds: Umbrales (min, max) para cada sensor
        
        Returns:
            Análisis de anomalías
        """
        prompt = """Analiza los siguientes datos de sensores para detectar anomalías:

Responde con:
{
  "has_anomaly": true/false,
  "anomaly_type": "<tipo de anomalía>",
  "affected_sensors": ["sensor1", "sensor2"],
  "severity": "low|medium|high|critical",
  "recommended_action": "<acción recomendada>",
  "confidence": 0.0-1.0
}"""
        
        context = {
            "sensor_data": sensor_data,
            "thresholds": thresholds
        }
        
        return self.generate_response(prompt, context) or self._fallback_heuristic(prompt, context)


# ========== SINGLETON ==========

_gemini_service: Optional[GeminiService] = None

def get_gemini_service() -> GeminiService:
    """Obtiene instancia singleton del servicio"""
    global _gemini_service
    if _gemini_service is None:
        _gemini_service = GeminiService()
    return _gemini_service


if __name__ == "__main__":
    # Test del servicio
    print("=== Test Gemini Service ===\n")
    
    service = get_gemini_service()
    
    # Test 1: Decisión de buffer
    print("1. Test de decisión de buffer...")
    decision = service.decide_buffer_assignment(
        buffer_pieces=[
            {"id": "P001", "material": "VB-0400", "priority": "high"},
            {"id": "P002", "material": "VB-0300", "priority": "medium"}
        ],
        furnace_state={"temp": 650, "available": True},
        constraints={"max_temp": 700, "capacity": 1}
    )
    print(f"   Decisión: {decision.get('piece_id', 'N/A')}")
    print(f"   Confidence: {decision.get('confidence', 0):.2f}")
    
    # Test 2: Análisis térmico
    print("\n2. Test de análisis térmico...")
    analysis = service.analyze_thermal_deviation(
        current_temp=645,
        setpoint=660,
        zone="E1",
        history=[640, 642, 643, 644, 645]
    )
    print(f"   Acción: {analysis.get('action', 'N/A')}")
    print(f"   Urgencia: {analysis.get('urgency', 'N/A')}")
