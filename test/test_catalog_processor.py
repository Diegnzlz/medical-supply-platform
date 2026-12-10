from pathlib import Path
from src.catalog_processor import (
    normalize_product,
    remove_duplicates,
    run_pipeline,
    validate_product,
)


def test_validate_product_valido():
    row = {"id": "1", "nombre": "Cateter", "categoria": "UCI", "precio": "18.75", "disponible": "true"}
    es_valido, motivo = validate_product(row)
    assert es_valido is True
    assert motivo == ""


def test_validate_product_sin_nombre():
    row = {"id": "5", "nombre": "", "categoria": "UCI", "precio": "9.00", "disponible": "true"}
    es_valido, motivo = validate_product(row)
    assert es_valido is False
    assert "nombre" in motivo


def test_validate_product_precio_invalido():
    row = {"id": "7", "nombre": "Válvula", "categoria": "UCI", "precio": "-10", "disponible": "true"}
    es_valido, motivo = validate_product(row)
    assert es_valido is False


def test_remove_duplicates():
    registros = [
        {"id": 1, "nombre": "Guantes Esteriles", "categoria": "UCI", "precio": 12.5, "disponible": True},
        {"id": 6, "nombre": "Guantes Esteriles", "categoria": "UCI", "precio": 12.5, "disponible": True},
    ]
    unicos, duplicados = remove_duplicates(registros)
    assert len(unicos) == 1
    assert len(duplicados) == 1
    assert "duplicado" in duplicados[0]["motivo_error"].lower()


def test_run_pipeline_end_to_end(tmp_path: Path):
    raw_csv = tmp_path / "raw.csv"
    clean_json = tmp_path / "limpio.json"
    error_json = tmp_path / "errores.json"

    raw_csv.write_text(
        "id, nombre,categoria, precio, disponible\n"
        "1, Guantes esteriles, UCI, 12.50, true\n"
        "5,,UCI,9.00,true\n"
        "6, Guantes esteriles, UCI, 12.50,true\n",
        encoding="utf-8",
    )

    run_pipeline(raw_csv, clean_json, error_json)

    assert clean_json.exists()
    assert error_json.exists()
    assert "Guantes Esteriles" in clean_json.read_text(encoding="utf-8")
    assert "motivo_error" in error_json.read_text(encoding="utf-8")