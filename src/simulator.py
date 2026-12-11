import numpy as np
import time
import pandas as pd

CATALOGO = {
    f"prod_{i}": prob
    for i, prob in enumerate(
        [0.02, 0.03, 0.05, 0.04, 0.15, 0.02, 0.18, 0.03, 0.12, 0.01]
    )
}

MARGENES = {
    "prod_0": 15.0, "prod_1": 18.0, "prod_2": 22.0, "prod_3": 20.0, "prod_4": 25.0,
    "prod_5": 12.0, "prod_6": 24.0, "prod_7": 16.0, "prod_8": 28.0, "prod_9": 10.0,
}

ITEMS = list(CATALOGO.keys())
SESGO_POSICION = [1.0, 0.7, 0.5, 0.3, 0.2]


def modelo_v1_actual():
    return [
        "prod_0", "prod_1", "prod_3", "prod_2", "prod_4",
        "prod_5", "prod_6", "prod_7", "prod_8", "prod_9",
    ]


def modelo_v2_candidato():
    time.sleep(0.012)
    return [
        "prod_6", "prod_4", "prod_8", "prod_2", "prod_3",
        "prod_1", "prod_0", "prod_7", "prod_5", "prod_9",
    ]


def simular_interaccion_usuario(ranking_mostrado):
    for pos, item in enumerate(ranking_mostrado[:5]):
        prob_ver = SESGO_POSICION[pos]
        prob_gustar = CATALOGO[item]
        if np.random.random() < (prob_ver * prob_gustar):
            return item
    return None


def simular_peticion_completa(modelo_fn):
    """Ejecuta el modelo midiendo su latencia real y simula compra + margen."""
    inicio = time.perf_counter()
    ranking = modelo_fn()
    latencia_ms = (time.perf_counter() - inicio) * 1000.0

    item_comprado = simular_interaccion_usuario(ranking)
    margen = MARGENES[item_comprado] if item_comprado else 0.0

    return {
        "item": item_comprado,
        "conversion": 1 if item_comprado else 0,
        "latencia_ms": latencia_ms,
        "margen": margen,
    }


def generar_logs_historicos(n_sesiones=2000):
    registros = []
    rank_v1 = modelo_v1_actual()

    for req_id in range(n_sesiones):
        if np.random.random() < 0.10:
            ranking = list(np.random.permutation(ITEMS))
            propensity = 0.10
        else:
            ranking = rank_v1
            propensity = 0.90

        compra = simular_interaccion_usuario(ranking)
        for pos, item in enumerate(ranking[:5]):
            registros.append(
                {
                    "request_id": req_id,
                    "item_id": item,
                    "position": pos + 1,
                    "propensity_score": propensity * SESGO_POSICION[pos],
                    "hubo_orden": 1 if compra == item else 0,
                }
            )
    return pd.DataFrame(registros)
