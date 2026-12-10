import csv
import json
from pathlib import Path
from typing import Any


def load_catalog(filepath: Path) -> list[dict[str, str]]:
    """Lee el archivo CSV y devuelve una lista de registros crudos."""
    with filepath.open(mode="r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        # Limpiamos espacios en las llaves del encabezado por si el CSV viene sucio
        return [
            {k.strip(): (v.strip() if v is not None else "") for k, v in row.items()}
            for row in reader
        ]


def validate_product(record: dict[str, str]) -> tuple[bool, str]:
    """Comprueba campos obligatorios y que el precio sea un número válido mayor a 0."""
    if not record.get("nombre"):
        return False, "Campo obligatorio faltante: nombre"
    if not record.get("categoria"):
        return False, "Campo obligatorio faltante: categoria"

    try:
        precio = float(record.get("precio", ""))
        if precio <= 0:
            return False, "Precio debe ser mayor a cero"
    except ValueError:
        return False, f"Precio inválido: '{record.get('precio')}'"

    return True, ""


def normalize_product(record: dict[str, str]) -> dict[str, Any]:
    """Normaliza espacios, capitalización y tipos de datos."""
    return {
        "id": int(record["id"]),
        "nombre": " ".join(record["nombre"].split()).title(),
        "categoria": " ".join(record["categoria"].split()).upper(),
        "precio": round(float(record["precio"]), 2),
        "disponible": record.get("disponible", "").lower() == "true",
    }


def remove_duplicates(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separa registros únicos de duplicados por (nombre, categoria) normalizados."""
    vistos: set[tuple[str, str]] = set()
    unicos: list[dict[str, Any]] = []
    duplicados: list[dict[str, Any]] = []

    for item in records:
        clave = (item["nombre"], item["categoria"])
        if clave in vistos:
            duplicados.append({**item, "motivo_error": "Registro duplicado por nombre y categoría"})
        else:
            vistos.add(clave)
            unicos.append(item)

    return unicos, duplicados


def save_json(data: list[dict[str, Any]], filepath: Path) -> None:
    """Guarda la lista de diccionarios en un archivo JSON legible."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open(mode="w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def run_pipeline(raw_path: Path, clean_path: Path, error_path: Path) -> None:
    """Orquesta la lectura, validación, normalización, deduplicación y salida."""
    crudos = load_catalog(raw_path)
    validos_normalizados: list[dict[str, Any]] = []
    errores: list[dict[str, Any]] = []

    for row in crudos:
        es_valido, motivo = validate_product(row)
        if not es_valido:
            errores.append({**row, "motivo_error": motivo})
            continue
        validos_normalizados.append(normalize_product(row))

    unicos, duplicados = remove_duplicates(validos_normalizados)
    errores.extend(duplicados)

    save_json(unicos, clean_path)
    save_json(errores, error_path)


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent.parent
    run_pipeline(
        raw_path=BASE_DIR / "data" / "raw" / "catalogo_insumos.csv",
        clean_path=BASE_DIR / "data" / "processed" / "catalogo_limpio.json",
        error_path=BASE_DIR / "data" / "processed" / "errores.json",
    )