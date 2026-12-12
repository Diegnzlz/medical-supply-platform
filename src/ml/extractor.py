import re
from pathlib import Path
from typing import Any

import joblib

UMBRAL_CONFIANZA_MINIMO = 0.45


def extraer_medidas_y_cantidad(texto: str) -> dict[str, Any]:
    """Extrae calibres médicos (Fr, mm, G, ml), dimensiones y cantidad solicitada."""
    # Buscar cantidad explícita al inicio o con palabras clave (ej. "3 tubos", "cant: 2")
    cantidad_match = re.search(
        r"(?:cant(?:idad)?[:\s]*|^)(\d+)\s+(?!fr\b|mm\b|ml\b|g\b)", texto, re.IGNORECASE)
    cantidad = int(cantidad_match.group(1)) if cantidad_match else 1

    # Buscar calibres y dimensiones quirúrgicas (ej. 7Fr, 7.5mm, 9x320mm, 15x15cm, 20G)
    medidas = re.findall(
        r"\b\d+(?:\.\d+)?(?:x\d+(?:\.\d+)?)?\s*(?:fr|mm|cm|ml|g)\b",
        texto,
        flags=re.IGNORECASE,
    )

    return {
        "cantidad_detectada": cantidad,
        "medidas_detectadas": [m.replace(" ", "") for m in medidas],
    }


def analizar_orden_medica(texto_orden: str, model_path: Path) -> dict[str, Any]:
    """Clasifica el rubro quirúrgico, extrae especificaciones y decide si requiere revisión humana."""
    texto_limpio = " ".join(texto_orden.strip().split())
    if not texto_limpio:
        return {
            "rubro_predicho": "GENERAL",
            "confianza": 0.0,
            "requiere_revision_humana": True,
            "motivos_revision": ["Texto de orden vacío o ilegible"],
        }

    modelo = joblib.load(model_path)
    probabilidades = modelo.predict_proba([texto_limpio])[0]
    clases = modelo.classes_

    indice_mejor = int(probabilidades.argmax())
    rubro_predicho = str(clases[indice_mejor])
    confianza = round(float(probabilidades[indice_mejor]), 4)

    detalles = extraer_medidas_y_cantidad(texto_limpio)

    motivos_revision: list[str] = []
    if confianza < UMBRAL_CONFIANZA_MINIMO:
        motivos_revision.append(
            f"Confianza de clasificación baja ({confianza:.2f} < {UMBRAL_CONFIANZA_MINIMO})")
    if not detalles["medidas_detectadas"]:
        motivos_revision.append(
            "No se detectaron medidas o calibres explícitos (Fr, mm, cm, G)")

    return {
        "texto_original": texto_limpio,
        "rubro_predicho": rubro_predicho,
        "confianza": confianza,
        "cantidad_detectada": detalles["cantidad_detectada"],
        "medidas_detectadas": detalles["medidas_detectadas"],
        "requiere_revision_humana": len(motivos_revision) > 0,
        "motivos_revision": motivos_revision,
    }
