import numpy as np
from src.simulator import simular_peticion_completa
from src.guardrails import OnlineGuardrailMonitor


def ejecutar_bandit_rollout(modelo_v1_fn, modelo_v2_fn, usuarios=1000, umbral_trafico=0.80):
    print("\n" + "=" * 60)
    print(f"FASE 4: ROLLOUT CON MULTI-ARMED BANDIT ({usuarios} usuarios)")
    print("=" * 60)

    # Parámetros Beta(alpha, beta) para Thompson Sampling
    alpha_v1, beta_v1 = 1, 1
    alpha_v2, beta_v2 = 1, 1

    hist_v1 = []
    hist_v2 = []

    monitor = OnlineGuardrailMonitor(max_latencia_p95=50.0, max_caida_margen=0.05)

    for paso in range(1, usuarios + 1):
        # 1. Muestreo de Thompson para elegir qué modelo atiende al usuario
        muestra_v1 = np.random.beta(alpha_v1, beta_v1)
        muestra_v2 = np.random.beta(alpha_v2, beta_v2)

        if muestra_v2 > muestra_v1:
            res = simular_peticion_completa(modelo_v2_fn)
            hist_v2.append(res)
            if res["conversion"] == 1:
                alpha_v2 += 1
            else:
                beta_v2 += 1
        else:
            res = simular_peticion_completa(modelo_v1_fn)
            hist_v1.append(res)
            if res["conversion"] == 1:
                alpha_v1 += 1
            else:
                beta_v1 += 1

        # 2. Circuit Breaker: revisa guardrails cada 100 usuarios
        if paso % 100 == 0:
            sano, msg = monitor.verificar(hist_v1, hist_v2)
            if not sano:
                print(f"🚨 CIRCUIT BREAKER ACTIVADO en usuario {paso}: {msg}")
                print("↩️ ROLLBACK AUTOMÁTICO: 100% del tráfico devuelto a v1.")
                return False

    # 3. Evaluación final de tráfico asignado
    n_v1 = len(hist_v1)
    n_v2 = len(hist_v2)
    pct_v2 = n_v2 / usuarios

    print(f"Tráfico asignado a v1: {n_v1} ({n_v1 / usuarios:.1%})")
    print(f"Tráfico asignado a v2: {n_v2} ({pct_v2:.1%})")

    if pct_v2 >= umbral_trafico:
        print("🚀 RELEASE AUTORIZADO AL 100%: v2 se convierte en el nuevo modelo oficial.")
        return True

    print("❌ ROLLOUT DETENIDO: v2 no alcanzó el umbral mínimo de tráfico.")
    return False
