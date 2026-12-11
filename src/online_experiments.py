import math
import random
import numpy as np
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize,proportions_ztest
from src.simulator import simular_interaccion_usuario
from src.simulator import simular_peticion_completa
from src.guardrails import OnlineGuardrailMonitor

def calcular_muestra_minima(tasa_base=0.04, mejora_relativa_esperada=0.30, alpha=0.05, power=0.80):
    """Calcula el tamaño de muestra mínimo por grupo usando Power Analysis."""
    tasa_objetivo = tasa_base * (1 + mejora_relativa_esperada)
    effect_size = proportion_effectsize(tasa_base, tasa_objetivo)
    analysis = NormalIndPower()
    n_requerido = analysis.solve_power(
        effect_size=effect_size, power=power, alpha=alpha, ratio=1.0
    )
    return math.ceil(n_requerido)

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

def ejecutar_interleaving(rank_v1, rank_v2, usuarios=500):
    print("\n" + "=" * 60)
    print(f"FASE 2: INTERLEAVING ONLINE ({usuarios} usuarios)")
    print("=" * 60)

    puntos = {"v1": 0, "v2": 0}
    for _ in range(usuarios):
        lista_mezclada, origen = team_draft_interleaving(rank_v1, rank_v2, limite=5)
        compra = simular_interaccion_usuario(lista_mezclada)
        if compra:
            puntos[origen[compra]] += 1

    print(f"Conversiones atribuidas a v1: {puntos['v1']}")
    print(f"Conversiones atribuidas a v2: {puntos['v2']}")

    if puntos["v2"] > puntos["v1"]:
        print("✅ GATE 2 SUPERADO: v2 gana en preferencias directas. Pasa a A/B Test.")
        return True
    print("❌ GATE 2 FALLIDO: v2 no superó a v1 en interleaving.")
    return False


def ejecutar_ab_test(modelo_v1_fn, modelo_v2_fn, tasa_base_historica=0.06, mde=0.35):
    # 1. Cálculo de muestra mínima con Power Analysis (igual que tu versión original)
    tasa_objetivo = tasa_base_historica * (1 + mde)
    effect_size = proportion_effectsize(tasa_objetivo, tasa_base_historica)
    power_analysis = NormalIndPower()
    n_usuarios = int(np.ceil(power_analysis.solve_power(
        effect_size=effect_size,
        power=0.80,
        alpha=0.05,
        ratio=1.0
    )))

    print("\n" + "=" * 60)
    print(f"FASE 3: A/B TESTING (Power Analysis: {n_usuarios} usuarios/grupo)")
    print("=" * 60)

    # 2. Simulación de tráfico por grupo midiendo conversión, latencia y margen
    logs_v1 = [simular_peticion_completa(modelo_v1_fn) for _ in range(n_usuarios)]
    logs_v2 = [simular_peticion_completa(modelo_v2_fn) for _ in range(n_usuarios)]

    # 3. Evaluación de Guardrails de negocio y sistema
    monitor = OnlineGuardrailMonitor(max_latencia_p95=50.0, max_caida_margen=0.05)
    ok_guardrails, msg_guardrails = monitor.verificar(logs_v1, logs_v2)
    print(f"[Guardrail] {msg_guardrails}")

    if not ok_guardrails:
        print("❌ GATE 3 BLOQUEADO: v2 incumplió los guardrails de latencia o margen.")
        return False

    # 4. Cálculo de tasas de conversión y significancia estadística (Z-test)
    conv_v1 = sum(x["conversion"] for x in logs_v1)
    conv_v2 = sum(x["conversion"] for x in logs_v2)

    tasa_v1 = conv_v1 / n_usuarios
    tasa_v2 = conv_v2 / n_usuarios

    _, p_value = proportions_ztest(
        count=[conv_v2, conv_v1],
        nobs=[n_usuarios, n_usuarios],
        alternative="larger"
    )

    print(f"Tasa de conversión Grupo Control (v1):     {tasa_v1:.2%}")
    print(f"Tasa de conversión Grupo Tratamiento (v2): {tasa_v2:.2%}")
    print(f"P-Value estadístico:                       {p_value:.5f}")

    if p_value < 0.05 and tasa_v2 > tasa_v1:
        print("✅ GATE 3 SUPERADO: Guardrails OK, muestra suficiente y mejora significativa (p < 0.05).")
        return True

    print("❌ GATE 3 FALLIDO: La mejora no es estadísticamente significativa.")
    return False