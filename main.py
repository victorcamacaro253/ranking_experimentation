import random
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import ndcg_score

np.random.seed(42)
random.seed(42)

# ==============================================================================
# ENTORNO SIMULADO DE TU TIENDA (Catálogo y comportamiento real del usuario)
# ==============================================================================
# Tenemos 10 productos con una probabilidad real oculta de que el usuario los compre
CATALOGO = {
    f"prod_{i}": prob
    for i, prob in enumerate(
        [0.02, 0.03, 0.05, 0.04, 0.15, 0.02, 0.18, 0.03, 0.12, 0.01]
    )
}
ITEMS = list(CATALOGO.keys())

# Sesgo de posición: el usuario presta más atención a los primeros lugares
SESGO_POSICION = [1.0, 0.7, 0.5, 0.3, 0.2]


def modelo_v1_actual():
    """Modelo viejo: pone productos mediocres arriba por culpa del sesgo histórico."""
    return [
        "prod_0",
        "prod_1",
        "prod_3",
        "prod_2",
        "prod_4",
        "prod_5",
        "prod_6",
        "prod_7",
        "prod_8",
        "prod_9",
    ]


def modelo_v2_candidato():
    """Modelo nuevo (entrenado sin sesgo): detectó que prod_6, prod_4 y prod_8 son los mejores."""
    return [
        "prod_6",
        "prod_4",
        "prod_8",
        "prod_2",
        "prod_3",
        "prod_1",
        "prod_0",
        "prod_7",
        "prod_5",
        "prod_9",
    ]


def simular_interaccion_usuario(ranking_mostrado):
    """Simula a un usuario mirando el Top 5. Devuelve qué ítem compró (o None)."""
    for pos, item in enumerate(ranking_mostrado[:5]):
        prob_ver = SESGO_POSICION[pos]
        prob_gustar = CATALOGO[item]
        if np.random.random() < (prob_ver * prob_gustar):
            return item  # El usuario compró este producto
    return None


# ==============================================================================
# FASE 1: PROTOCOLO DE EVALUACIÓN OFFLINE (Gate 1)
# ==============================================================================
def ejecutar_evaluacion_offline(umbral_mejora=0.02):
    print("\n" + "=" * 60)
    print("FASE 1: EVALUACIÓN OFFLINE (Con logs históricos)")
    print("=" * 60)

    # Relevancia real histórica de cada producto (del 0 al 1)
    relevancia_real = [[CATALOGO[item] for item in ITEMS]]

    # Puntajes que asigna cada modelo (inverso a su posición en el ranking)
    rank_v1 = modelo_v1_actual()
    rank_v2 = modelo_v2_candidato()

    scores_v1 = [[10 - rank_v1.index(item) for item in ITEMS]]
    scores_v2 = [[10 - rank_v2.index(item) for item in ITEMS]]

    ndcg_v1 = ndcg_score(relevancia_real, scores_v1, k=5)
    ndcg_v2 = ndcg_score(relevancia_real, scores_v2, k=5)
    mejora = (ndcg_v2 - ndcg_v1) / ndcg_v1

    print(f"NDCG@5 Modelo Actual (v1):    {ndcg_v1:.4f}")
    print(f"NDCG@5 Modelo Candidato (v2): {ndcg_v2:.4f}")
    print(f"Mejora relativa:              {mejora:+.2%}")

    if mejora >= umbral_mejora:
        print("✅ GATE 1 SUPERADO: El modelo pasa a pruebas online.")
        return True
    print("❌ GATE 1 FALLIDO: Release cancelado.")
    return False


# ==============================================================================
# FASE 2: EXPERIMENTO ONLINE - INTERLEAVING (Gate 2 - Filtro rápido)
# ==============================================================================
def team_draft_interleaving(rank_a, rank_b, limite=5):
    lista_final, atribucion = [], {}
    idx_a, idx_b = 0, 0
    turno_a = random.choice([True, False])

    while len(lista_final) < limite and (idx_a < len(rank_a) or idx_b < len(rank_b)):
        if turno_a and idx_a < len(rank_a):
            item = rank_a[idx_a]
            idx_a += 1
            if item not in lista_final:
                lista_final.append(item)
                atribucion[item] = "v1"
            turno_a = False
        elif idx_b < len(rank_b):
            item = rank_b[idx_b]
            idx_b += 1
            if item not in lista_final:
                lista_final.append(item)
                atribucion[item] = "v2"
            turno_a = True
    return lista_final, atribucion


def ejecutar_interleaving(usuarios=500):
    print("\n" + "=" * 60)
    print(f"FASE 2: INTERLEAVING ONLINE ({usuarios} usuarios)")
    print("=" * 60)

    puntos = {"v1": 0, "v2": 0}
    for _ in range(usuarios):
        lista_mezclada, origen = team_draft_interleaving(
            modelo_v1_actual(), modelo_v2_candidato(), limite=5
        )
        compra = simular_interaccion_usuario(lista_mezclada)
        if compra:
            modelo_ganador = origen[compra]
            puntos[modelo_ganador] += 1

    print(f"Conversiones atribuidas a v1: {puntos['v1']}")
    print(f"Conversiones atribuidas a v2: {puntos['v2']}")

    if puntos["v2"] > puntos["v1"]:
        print("✅ GATE 2 SUPERADO: v2 gana en preferencias directas. Pasa a A/B Test.")
        return True
    print("❌ GATE 2 FALLIDO: v2 no superó a v1 en interleaving.")
    return False


# ==============================================================================
# FASE 3: EXPERIMENTO ONLINE - A/B TESTING (Gate 3 - Validación estadística)
# ==============================================================================
def ejecutar_ab_test(usuarios_por_grupo=1000):
    print("\n" + "=" * 60)
    print(f"FASE 3: A/B TESTING ({usuarios_por_grupo} usuarios por grupo)")
    print("=" * 60)

    resultados_v1 = [
        1 if simular_interaccion_usuario(modelo_v1_actual()) else 0
        for _ in range(usuarios_por_grupo)
    ]
    resultados_v2 = [
        1 if simular_interaccion_usuario(modelo_v2_candidato()) else 0
        for _ in range(usuarios_por_grupo)
    ]

    tasa_v1 = np.mean(resultados_v1)
    tasa_v2 = np.mean(resultados_v2)

    # Prueba estadística T-Test para asegurar que la mejora no es casualidad
    _, p_value = stats.ttest_ind(resultados_v2, resultados_v1)

    print(f"Tasa de conversión Grupo Control (v1):     {tasa_v1:.2%}")
    print(f"Tasa de conversión Grupo Tratamiento (v2): {tasa_v2:.2%}")
    print(f"P-Value estadístico:                       {p_value:.5f}")

    if tasa_v2 > tasa_v1 and p_value < 0.05:
        print("✅ GATE 3 SUPERADO: Mejora estadísticamente significativa (p < 0.05).")
        return True
    print("❌ GATE 3 FALLIDO: La diferencia no es estadísticamente significativa.")
    return False


# ==============================================================================
# FASE 4: DESPLIEGUE DINÁMICO - MULTI-ARMED BANDIT (Thompson Sampling)
# ==============================================================================
def ejecutar_bandit_rollout(usuarios=1000):
    print("\n" + "=" * 60)
    print(f"FASE 4: ROLLOUT CON MULTI-ARMED BANDIT ({usuarios} usuarios)")
    print("=" * 60)

    stats_bandit = {"v1": {"exitos": 1, "fallos": 1}, "v2": {"exitos": 1, "fallos": 1}}
    trafico = {"v1": 0, "v2": 0}

    for _ in range(usuarios):
        # Thompson Sampling: muestreamos de la distribución Beta
        muestra_v1 = np.random.beta(
            stats_bandit["v1"]["exitos"], stats_bandit["v1"]["fallos"]
        )
        muestra_v2 = np.random.beta(
            stats_bandit["v2"]["exitos"], stats_bandit["v2"]["fallos"]
        )

        elegido = "v2" if muestra_v2 > muestra_v1 else "v1"
        trafico[elegido] += 1

        ranking = modelo_v2_candidato() if elegido == "v2" else modelo_v1_actual()
        hubo_compra = simular_interaccion_usuario(ranking) is not None

        if hubo_compra:
            stats_bandit[elegido]["exitos"] += 1
        else:
            stats_bandit[elegido]["fallos"] += 1

    pct_v2 = trafico["v2"] / usuarios
    print(f"Tráfico asignado a v1: {trafico['v1']} ({1 - pct_v2:.1%})")
    print(f"Tráfico asignado a v2: {trafico['v2']} ({pct_v2:.1%})")

    if pct_v2 >= 0.80:
        print("🚀 RELEASE AUTORIZADO AL 100%: v2 se convierte en el nuevo modelo oficial.")
    else:
        print("⚠️ ROLLOUT EN PAUSA: El bandit aún no converge al 80%.")


# ==============================================================================
# EJECUCIÓN DEL PIPELINE DE AUTORIZACIÓN COMPLETO
# ==============================================================================
if __name__ == "__main__":
    if ejecutar_evaluacion_offline(umbral_mejora=0.02):
        if ejecutar_interleaving(usuarios=500):
            if ejecutar_ab_test(usuarios_por_grupo=1000):
                ejecutar_bandit_rollout(usuarios=1000)
