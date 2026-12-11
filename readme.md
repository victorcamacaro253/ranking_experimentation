# Ranking Experimentation & Release Gates Protocol

Este repositorio implementa un protocolo modular de evaluación offline contrafactual y experimentación online con protección de métricas de negocio para autorizar de forma segura el despliegue (*release*) de nuevos modelos de ranking y recomendación.

El sistema garantiza que cada modelo candidato (`v2`) supere 4 compuertas de calidad (**Release Gates**) estadísticas, técnicas y financieras antes de recibir el 100% del tráfico en producción.

---

## Arquitectura del Protocolo (Release Gates)

Todo modelo candidato (`v2`) debe superar 4 fases secuenciales frente al modelo actual en producción (`v1`):

### 1. Gate 1 — Evaluación Contrafactual (IPS) & Guardrails (`src/offline_eval.py`)
* **Metodología:** Evalúa el desempeño sobre logs históricos corrigiendo el sesgo de posición mediante *Inverse Propensity Scoring* (IPS), además de auditar latencia p95 y diversidad en el Top-K.
* **Criterio de aprobación:**
  * Mejora relativa mínima de **+5%** en recompensa IPS frente a `v1`.
  * Latencia p95 dentro del presupuesto operacional (`<= 50 ms`) y diversidad mínima garantizada.
  * Si falla, el despliegue se cancela antes de exponer usuarios reales.

### 2. Gate 2 — Interleaving Online (`src/online_experiments.py`)
* **Metodología:** Ejecuta *Team Draft Interleaving*, mezclando resultados de `v1` y `v2` en una misma lista sin duplicados para medir preferencias directas en sesiones rápidas (`500` usuarios).
* **Criterio de aprobación:** `v2` debe obtener mayor cantidad de conversiones atribuidas que `v1`.

### 3. Gate 3 — A/B Testing con Power Analysis & Guardrails (`src/online_experiments.py`)
* **Metodología:** Calcula dinámicamente el tamaño de muestra mínimo necesario mediante *Power Analysis* (`alpha = 0.05`, `power = 0.80`) y divide el tráfico en Grupo Control (`v1`) y Grupo Tratamiento (`v2`).
* **Criterio de aprobación:**
  * Incremento positivo en tasa de conversión con significancia estadística (**p-value < 0.05** mediante prueba Z de proporciones).
  * Cumplimiento de **Guardrails de negocio y sistema** (`OnlineGuardrailMonitor`): latencia p95 `<= 50 ms` y caída de margen promedio por usuario `<= 5%` respecto a `v1`.

### 4. Gate 4 — Multi-Armed Bandit Rollout & Circuit Breaker (`src/bandits.py`)
* **Metodología:** Utiliza *Thompson Sampling* (distribución Beta) para asignar tráfico dinámicamente según las conversiones en tiempo real (`1,000` usuarios).
* **Protección en vivo (Circuit Breaker):** Monitorea latencia p95 y margen por usuario cada `100` peticiones; si detecta degradación, aborta el experimento y ejecuta un **rollback automático al 100% hacia `v1`**.
* **Criterio de aprobación:** Convergencia de asignación de tráfico **>= 80%** hacia `v2` sin activación del *Circuit Breaker* para autorizar el release definitivo.

---

## Estructura del Proyecto

```text
ranking_experimentation/
├── src/
│   ├── __init__.py
│   ├── simulator.py           # Catálogo, márgenes, sesgo de posición y simulación de peticiones
│   ├── guardrails.py          # Monitor de latencia p95 y protección de margen (Circuit Breaker)
│   ├── offline_eval.py        # Gate 1: Evaluación contrafactual IPS y guardrails offline
│   ├── online_experiments.py  # Gates 2 y 3: Team Draft Interleaving y A/B Testing con Power Analysis
│   ├── bandits.py             # Gate 4: Rollout progresivo con Thompson Sampling y Circuit Breaker
│   └── release_pipeline.py    # Orquestador principal de las 4 compuertas de release
├── tests/                     # Pruebas unitarias de compuertas, guardrails e interleaving
├── requirements.txt
└── README.md
```

---

## Instalación y Uso

### 1. Instalar dependencias
Desde la carpeta raíz del proyecto (`ranking_experimentation/`), ejecuta:

```bash
pip install -r requirements.txt
```

*(Dependencias principales: `numpy`, `pandas`, `statsmodels`)*

### 2. Ejecutar el pipeline completo de autorización
Para correr la simulación de extremo a extremo a través de las 4 fases:

```bash
python -m src.release_pipeline
```

### 3. Ejecutar pruebas unitarias
Para verificar que las compuertas bloquean modelos defectuosos y evitan duplicados en el interleaving:

```bash
python -m unittest discover -s tests
```

---

## Requisitos de Logging en Producción

Para alimentar este protocolo con datos reales sin sesgo de posición (*Position Bias*), los eventos capturados en producción deben garantizar trazabilidad mediante:

* **`request_id`**: Identificador único por sesión de búsqueda o listado.
* **`item_id`**: Identificador del producto mostrado.
* **`position`**: Índice exacto en el que el ítem fue visible en pantalla.
* **`propensity_score`**: Probabilidad de exposición asignada por el modelo (incluyendo tráfico de exploración aleatoria controlada) para aplicar corrección *Inverse Propensity Scoring* (IPS).
* **`latency_ms` y `margin`**: Telemetría por petición para alimentar los *Guardrails* y el *Circuit Breaker* en tiempo real.
