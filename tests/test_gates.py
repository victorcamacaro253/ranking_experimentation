import time
import unittest
from src.offline_eval import ejecutar_evaluacion_offline
from src.online_experiments import calcular_muestra_minima, team_draft_interleaving
from src.simulator import modelo_v1_actual, modelo_v2_candidato

class TestReleaseGates(unittest.TestCase):

    def test_gate_offline_aprueba_buen_modelo(self):
        aprobado = ejecutar_evaluacion_offline(
            modelo_v1_actual, modelo_v2_candidato, umbral_mejora=0.05
        )
        self.assertTrue(aprobado)

    def test_gate_offline_rechaza_modelo_lento_guardrail(self):
        """Verifica que el Guardrail bloquee un modelo que tarde más de 50ms."""
        def modelo_lento():
            time.sleep(0.06)  # 60ms -> excede el límite de 50ms
            return modelo_v2_candidato()

        aprobado = ejecutar_evaluacion_offline(
            modelo_v1_actual, modelo_lento, umbral_mejora=0.05
        )
        self.assertFalse(aprobado)

    def test_power_analysis_muestra_minima(self):
        """Verifica que detectar mejoras pequeñas exija más usuarios."""
        muestra_mejora_grande = calcular_muestra_minima(tasa_base=0.05, mejora_relativa_esperada=0.30)
        muestra_mejora_pequena = calcular_muestra_minima(tasa_base=0.05, mejora_relativa_esperada=0.05)
        self.assertGreater(muestra_mejora_pequena, muestra_mejora_grande)

    def test_interleaving_sin_duplicados(self):
        lista_mezclada, atribucion = team_draft_interleaving(
            modelo_v1_actual(), modelo_v2_candidato(), limite=5
        )
        self.assertEqual(len(lista_mezclada), 5)
        self.assertEqual(len(set(lista_mezclada)), 5)
