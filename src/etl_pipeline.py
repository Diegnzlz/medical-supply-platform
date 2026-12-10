import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

# Configuración de logs estructurados (consola + archivo)
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "etl_pipeline.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

DEFAULT_DB_URL = "postgresql+psycopg2://admin_med:dev_password_123@localhost:5432/medical_supply_db"


def extract_csv(filepath: Path) -> pd.DataFrame:
    """Extrae el CSV crudo asegurando lectura limpia de columnas."""
    logger.info(f"Extrayendo datos desde {filepath}")
    df = pd.read_csv(filepath, dtype=str)
    df.columns = [col.strip().lower() for col in df.columns]
    return df


def transform_and_validate(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normaliza tipos/texto y separa registros válidos de los rechazados."""
    trabajo = df.copy()
    trabajo["motivo_rechazo"] = ""

    # 1. Normalización de texto y valores por defecto
    trabajo["nombre_normalizado"] = (
        trabajo["nombre"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.title()
    )
    trabajo["categoria"] = (
        trabajo["categoria"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.upper()
    )
    trabajo["unidad_medida"] = (
        trabajo["unidad_medida"]
        .fillna("unidad")
        .replace("", "unidad")
        .astype(str)
        .str.strip()
        .str.lower()
    )
    trabajo["precio_referencia_usd"] = pd.to_numeric(trabajo["precio_usd"], errors="coerce")

    # 2. Reglas de calidad de datos
    sin_nombre = trabajo["nombre_normalizado"] == ""
    sin_categoria = trabajo["categoria"] == ""
    precio_invalido = trabajo["precio_referencia_usd"].isna() | (trabajo["precio_referencia_usd"] <= 0)

    trabajo.loc[sin_nombre, "motivo_rechazo"] += "Falta nombre del insumo; "
    trabajo.loc[sin_categoria, "motivo_rechazo"] += "Falta categoría; "
    trabajo.loc[precio_invalido, "motivo_rechazo"] += "Precio inválido o <= 0; "

    rechazados = trabajo[trabajo["motivo_rechazo"] != ""].copy()
    validos = trabajo[trabajo["motivo_rechazo"] == ""].copy()

    # 3. Deduplicación conservando el último precio reportado
    duplicados_mask = validos.duplicated(subset=["nombre_normalizado", "categoria"], keep="last")
    if duplicados_mask.any():
        duplicados = validos[duplicados_mask].copy()
        duplicados["motivo_rechazo"] = "Duplicado en lote (se conservó la actualización más reciente)"
        rechazados = pd.concat([rechazados, duplicados], ignore_index=True)
        validos = validos[~duplicados_mask].copy()

    validos["precio_referencia_usd"] = validos["precio_referencia_usd"].round(2)
    columnas_finales = ["nombre_normalizado", "categoria", "unidad_medida", "precio_referencia_usd"]

    return validos[columnas_finales], rechazados


def load_to_postgres(df_validos: pd.DataFrame, db_url: str) -> int:
    """Carga registros en insumos_catalogo usando UPSERT idempotente."""
    if df_validos.empty:
        logger.warning("No hay registros válidos para cargar en PostgreSQL.")
        return 0

    engine = create_engine(db_url)
    upsert_sql = text("""
        INSERT INTO insumos_catalogo (nombre_normalizado, categoria, unidad_medida, precio_referencia_usd)
        VALUES (:nombre_normalizado, :categoria, :unidad_medida, :precio_referencia_usd)
        ON CONFLICT (nombre_normalizado, categoria)
        DO UPDATE SET
            unidad_medida = EXCLUDED.unidad_medida,
            precio_referencia_usd = EXCLUDED.precio_referencia_usd,
            activo = TRUE;
    """)

    registros = df_validos.to_dict(orient="records")
    with engine.begin() as conn:
        conn.execute(upsert_sql, registros)

    logger.info(f"Se cargaron/actualizaron {len(registros)} insumos en PostgreSQL.")
    return len(registros)


def run_etl(raw_csv: Path, rejected_csv: Path, metrics_json: Path, db_url: str = DEFAULT_DB_URL) -> dict:
    """Ejecuta el pipeline completo y guarda métricas de observabilidad."""
    inicio = time.perf_counter()
    df_crudo = extract_csv(raw_csv)
    df_validos, df_rechazados = transform_and_validate(df_crudo)

    rejected_csv.parent.mkdir(parents=True, exist_ok=True)
    df_rechazados.to_csv(rejected_csv, index=False, encoding="utf-8")

    filas_cargadas = load_to_postgres(df_validos, db_url)
    duracion = round(time.perf_counter() - inicio, 4)

    metricas = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "SUCCESS",
        "rows_extracted": int(len(df_crudo)),
        "rows_valid": int(len(df_validos)),
        "rows_rejected": int(len(df_rechazados)),
        "rows_loaded": filas_cargadas,
        "duration_seconds": duracion,
    }

    metrics_json.parent.mkdir(parents=True, exist_ok=True)
    metrics_json.write_text(json.dumps(metricas, indent=2), encoding="utf-8")
    logger.info(f"ETL finalizado en {duracion}s | Válidos: {len(df_validos)} | Rechazados: {len(df_rechazados)}")
    return metricas


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent.parent
    database_url = os.getenv("DATABASE_URL", DEFAULT_DB_URL)
    run_etl(
        raw_csv=BASE_DIR / "data" / "raw" / "lote_insumos_hospitalarios.csv",
        rejected_csv=BASE_DIR / "data" / "processed" / "etl_rechazados.csv",
        metrics_json=BASE_DIR / "data" / "processed" / "etl_metrics.json",
        db_url=database_url,
    )