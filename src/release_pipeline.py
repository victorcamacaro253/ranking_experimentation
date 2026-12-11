import random
import numpy as np
from src.bandits import ejecutar_bandit_rollout
from src.offline_eval import ejecutar_evaluacion_offline
from src.online_experiments import ejecutar_ab_test, ejecutar_interleaving
from src.simulator import modelo_v1_actual, modelo_v2_candidato


def correr_protocolo_release():
    np.random.seed(42)
    random.seed(42)

    # Gate 1
    if not ejecutar_evaluacion_offline(modelo_v1_actual, modelo_v2_candidato, umbral_mejora=0.05):
        return

    rank_v1 = modelo_v1_actual()
    rank_v2 = modelo_v2_candidato()

    # Gate 2 (sigue usando las listas)
    if not ejecutar_interleaving(rank_v1, rank_v2, usuarios=500):
        return

     # Gate 3: Usa las funciones (para medir latencia y margen en cada petición)
    if not ejecutar_ab_test(modelo_v1_actual, modelo_v2_candidato, tasa_base_historica=0.06, mde=0.35):
        return

     # Gate 4: Usa las funciones (para medir latencia y margen en el Circuit Breaker)
    ejecutar_bandit_rollout(modelo_v1_actual, modelo_v2_candidato, usuarios=1000, umbral_trafico=0.80)


if __name__ == "__main__":
    correr_protocolo_release()
