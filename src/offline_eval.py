import time
import numpy as np
from src.simulator import generar_logs_historicos

def evaluar_guardrails_tecnicos(funcion_modelo, max_latencia_ms=50.0, min_unicos=5):
    """Métricas de guardia: verifica latencia y ausencia de duplicados."""
    tiempos = []
    for _ in range(20):
        inicio = time.perf_counter()
        ranking = funcion_modelo()
        fin = time.perf_counter()
        tiempos.append((fin - inicio) * 1000)

    latencia_p95 = np.percentile(tiempos, 95)
    items_unicos = len(set(ranking[:5]))

    print(f"[Guardrail] Latencia p95: {latencia_p95:.2f}ms (Máx: {max_latencia_ms}ms)")
    print(f"[Guardrail] Diversidad Top 5: {items_unicos} ítems únicos")

    if latencia_p95 > max_latencia_ms:
        print("❌ GUARDRAIL FALLIDO: Latencia excede el límite permitido.")
        return False
    if items_unicos < min_unicos:
        print("❌ GUARDRAIL FALLIDO: El ranking contiene ítems repetidos.")
        return False
    return True

def ejecutar_evaluacion_offline(func_v1, func_v2, umbral_mejora=0.05):
    print("\n" + "=" * 60)
    print("FASE 1: EVALUACIÓN CONTRAFACTUAL (IPS) + GUARDRAILS")
    print("=" * 60)

    # 1. Verificar Métricas de Guardia antes de evaluar calidad
    if not evaluar_guardrails_tecnicos(func_v2, max_latencia_ms=50.0):
        return False

    # 2. Evaluación Contrafactual (Off-Policy Evaluation) con logs históricos
    logs = generar_logs_historicos(n_sesiones=3000)
    top5_v1 = set(func_v1()[:5])
    top5_v2 = set(func_v2()[:5])

    # Filtramos interacciones donde los productos elegidos por cada modelo estuvieron expuestos
    logs_v1 = logs[logs["item_id"].isin(top5_v1)].copy()
    logs_v2 = logs[logs["item_id"].isin(top5_v2)].copy()

    # Aplicamos peso inverso (IPS) para eliminar el sesgo de posición del pasado
    logs_v1["ips_reward"] = logs_v1["hubo_orden"] / logs_v1["propensity_score"]
    logs_v2["ips_reward"] = logs_v2["hubo_orden"] / logs_v2["propensity_score"]

    valor_estimado_v1 = logs_v1["ips_reward"].mean()
    valor_estimado_v2 = logs_v2["ips_reward"].mean()
    mejora = (valor_estimado_v2 - valor_estimado_v1) / valor_estimado_v1

    print(f"Recompensa IPS Estimada (v1): {valor_estimado_v1:.4f}")
    print(f"Recompensa IPS Estimada (v2): {valor_estimado_v2:.4f}")
    print(f"Mejora contrafactual:         {mejora:+.2%}")

    if mejora >= umbral_mejora:
        print("✅ GATE 1 SUPERADO: Guardrails OK y mejora IPS confirmada.")
        return True
    print("❌ GATE 1 FALLIDO: No supera el umbral contrafactual.")
    return False
