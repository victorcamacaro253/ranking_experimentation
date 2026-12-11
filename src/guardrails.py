import numpy as np

class OnlineGuardrailMonitor:
    def __init__(self, max_latencia_p95: float = 50.0, max_caida_margen: float = 0.05):
        self.max_latencia_p95 = max_latencia_p95
        self.max_caida_margen = max_caida_margen

    def verificar(self, logs_v1: list[dict], logs_v2: list[dict]) -> tuple[bool, str]:
        if len(logs_v2) < 30:
            return True, "Muestra aún pequeña para guardrails."

        p95_v2 = float(np.percentile([x["latencia_ms"] for x in logs_v2], 95))
        margen_v1 = float(np.mean([x["margen"] for x in logs_v1])) if logs_v1 else 0.0
        margen_v2 = float(np.mean([x["margen"] for x in logs_v2]))

        if p95_v2 > self.max_latencia_p95:
            return False, f"Latencia p95 excedida en v2: {p95_v2:.2f}ms > {self.max_latencia_p95}ms"

        limite_margen = margen_v1 * (1.0 - self.max_caida_margen)
        if margen_v1 > 0 and margen_v2 < limite_margen:
            return False, f"Margen/usuario cayó en v2: ${margen_v2:.2f} < ${limite_margen:.2f}"

        return True, f"Latencia p95 v2: {p95_v2:.2f}ms | Margen/usuario v2: ${margen_v2:.2f}"
