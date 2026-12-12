import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOG_PREDICCIONES = Path(__file__).resolve(
).parent.parent.parent / "logs" / "predictions.jsonl"


def registrar_prediccion(resultado: dict[str, Any], log_path: Path = LOG_PREDICCIONES) -> None:
    """Registra cada predicción en formato JSONL para auditoría y detección de drift."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    evento = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "rubro_predicho": resultado.get("rubro_predicho"),
        "confianza": resultado.get("confianza", 0.0),
        "requiere_revision_humana": resultado.get("requiere_revision_humana", True),
        "latencia_ms": resultado.get("latencia_ms", 0.0),
    }
    with log_path.open(mode="a", encoding="utf-8") as f:
        f.write(json.dumps(evento, ensure_ascii=False) + "\n")


def obtener_resumen_monitoreo(log_path: Path = LOG_PREDICCIONES) -> dict[str, Any]:
    """Calcula métricas operativas de producción y detecta señales tempranas de drift."""
    if not log_path.exists():
        return {
            "total_predicciones": 0,
            "alerta_drift": False,
            "mensaje": "Sin predicciones registradas todavía.",
        }

    eventos = [
        json.loads(linea)
        for linea in log_path.read_text(encoding="utf-8").splitlines()
        if linea.strip()
    ]
    total = len(eventos)
    if total == 0:
        return {"total_predicciones": 0, "alerta_drift": False}

    confianza_prom = round(sum(e["confianza"] for e in eventos) / total, 4)
    latencia_prom = round(sum(e["latencia_ms"] for e in eventos) / total, 2)
    revisiones = sum(1 for e in eventos if e["requiere_revision_humana"])
    tasa_revision = round(revisiones / total, 4)

    alerta_drift = (total >= 5) and (
        confianza_prom < 0.50 or tasa_revision > 0.40)

    return {
        "total_predicciones": total,
        "confianza_promedio": confianza_prom,
        "latencia_promedio_ms": latencia_prom,
        "tasa_revision_humana": tasa_revision,
        "alerta_drift": alerta_drift,
    }
