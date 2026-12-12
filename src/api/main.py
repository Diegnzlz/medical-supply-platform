from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import time
from pathlib import Path
from src.ml.extractor import analizar_orden_medica
from src.ml.monitor import obtener_resumen_monitoreo, registrar_prediccion
from src.api.schemas import OrdenAnalizarRequest, OrdenAnalizarResponse

from src.api.database import get_db
from src.api.schemas import (
    CotizacionCreate,
    CotizacionResponse,
    SolicitudCreate,
    SolicitudResponse,
)

MODEL_PATH = Path(__file__).resolve().parent.parent.parent / \
    "models" / "rubro_classifier.joblib"
app = FastAPI(
    title="Medical Supply Intelligence API",
    description="API REST para gestión de solicitudes hospitalarias y cotizaciones de insumos quirúrgicos.",
    version="0.1.0",
)


@app.get("/health", tags=["Sistema"])
def health_check(db: Session = Depends(get_db)):
    """Verifica que la API y la conexión a PostgreSQL estén activas."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@app.get("/insumos", tags=["Catálogo"])
def listar_insumos(categoria: Optional[str] = None, db: Session = Depends(get_db)):
    """Lista los insumos estandarizados cargados por el ETL."""
    if categoria:
        query = text("""
            SELECT id, nombre_normalizado, categoria, unidad_medida, precio_referencia_usd
            FROM insumos_catalogo
            WHERE activo = TRUE AND categoria = :categoria
            ORDER BY nombre_normalizado;
        """)
        rows = db.execute(
            query, {"categoria": categoria.upper()}).mappings().all()
    else:
        query = text("""
            SELECT id, nombre_normalizado, categoria, unidad_medida, precio_referencia_usd
            FROM insumos_catalogo
            WHERE activo = TRUE
            ORDER BY categoria, nombre_normalizado;
        """)
        rows = db.execute(query).mappings().all()
    return list(rows)


@app.post("/solicitudes", response_model=SolicitudResponse, status_code=status.HTTP_201_CREATED, tags=["Solicitudes"])
def crear_solicitud(payload: SolicitudCreate, db: Session = Depends(get_db)):
    """Registra una nueva solicitud de insumo médico o quirúrgico."""
    query = text("""
        INSERT INTO solicitudes (insumo_id, descripcion_libre, cantidad, hospital_origen, urgencia)
        VALUES (:insumo_id, :descripcion_libre, :cantidad, :hospital_origen, :urgencia)
        RETURNING id, insumo_id, descripcion_libre, cantidad, hospital_origen, urgencia, estado, creado_en;
    """)
    try:
        result = db.execute(query, payload.model_dump()).mappings().one()
        db.commit()
        return dict(result)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=400, detail="El insumo_id indicado no existe en el catálogo.") from exc


@app.get("/solicitudes", response_model=list[SolicitudResponse], tags=["Solicitudes"])
def listar_solicitudes(estado: str = "abierta", db: Session = Depends(get_db)):
    """Consulta las solicitudes filtradas por estado (por defecto: abiertas)."""
    query = text("""
        SELECT id, insumo_id, descripcion_libre, cantidad, hospital_origen, urgencia, estado, creado_en
        FROM solicitudes
        WHERE estado = :estado
        ORDER BY creado_en DESC;
    """)
    rows = db.execute(query, {"estado": estado}).mappings().all()
    return [dict(r) for r in rows]


@app.post("/cotizaciones", response_model=CotizacionResponse, status_code=status.HTTP_201_CREATED, tags=["Cotizaciones"])
def crear_cotizacion(payload: CotizacionCreate, db: Session = Depends(get_db)):
    """Permite a una casa médica enviar una cotización para una solicitud abierta."""
    solicitud = db.execute(
        text("SELECT estado FROM solicitudes WHERE id = :id"),
        {"id": payload.solicitud_id},
    ).mappings().first()

    if not solicitud:
        raise HTTPException(status_code=404, detail="Solicitud no encontrada.")
    if solicitud["estado"] != "abierta":
        raise HTTPException(
            status_code=400, detail="La solicitud ya no está abierta para cotizaciones.")

    query = text("""
        INSERT INTO cotizaciones (solicitud_id, proveedor_id, precio_unitario_usd, disponibilidad, marca_ofertada)
        VALUES (:solicitud_id, :proveedor_id, :precio_unitario_usd, :disponibilidad, :marca_ofertada)
        RETURNING id, solicitud_id, proveedor_id, precio_unitario_usd, disponibilidad, marca_ofertada, aceptada, creado_en;
    """)
    try:
        result = db.execute(query, payload.model_dump()).mappings().one()
        db.commit()
        return dict(result)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El proveedor ya cotizó esta solicitud o el proveedor_id no existe.",
        ) from exc


@app.get("/solicitudes/{solicitud_id}/ofertas", tags=["Cotizaciones"])
def comparar_ofertas(solicitud_id: int, db: Session = Depends(get_db)):
    """Devuelve el detalle de la solicitud junto con sus cotizaciones ordenadas de menor a mayor precio."""
    solicitud = db.execute(
        text("SELECT * FROM solicitudes WHERE id = :id"),
        {"id": solicitud_id},
    ).mappings().first()

    if not solicitud:
        raise HTTPException(status_code=404, detail="Solicitud no encontrada.")

    ofertas = db.execute(
        text("""
            SELECT
                c.id AS cotizacion_id,
                p.nombre_comercial AS proveedor,
                p.plan,
                p.ciudad_base,
                c.marca_ofertada,
                c.precio_unitario_usd,
                (c.precio_unitario_usd * :cantidad) AS total_usd,
                c.disponibilidad,
                c.aceptada,
                c.creado_en
            FROM cotizaciones c
            INNER JOIN proveedores p ON c.proveedor_id = p.id
            WHERE c.solicitud_id = :solicitud_id
            ORDER BY c.precio_unitario_usd ASC, c.creado_en ASC;
        """),
        {"solicitud_id": solicitud_id, "cantidad": solicitud["cantidad"]},
    ).mappings().all()

    return {
        "solicitud": dict(solicitud),
        "total_ofertas": len(ofertas),
        "ofertas": [dict(o) for o in ofertas],
    }


@app.patch("/cotizaciones/{cotizacion_id}/aceptar", tags=["Cotizaciones"])
def aceptar_cotizacion(cotizacion_id: int, db: Session = Depends(get_db)):
    """Marca una oferta como ganadora y cambia el estado de la solicitud a 'adjudicada'."""
    cotizacion = db.execute(
        text("SELECT id, solicitud_id FROM cotizaciones WHERE id = :id"),
        {"id": cotizacion_id},
    ).mappings().first()

    if not cotizacion:
        raise HTTPException(
            status_code=404, detail="Cotización no encontrada.")

    db.execute(
        text("UPDATE cotizaciones SET aceptada = TRUE WHERE id = :id"),
        {"id": cotizacion_id},
    )
    db.execute(
        text("UPDATE solicitudes SET estado = 'adjudicada' WHERE id = :solicitud_id"),
        {"solicitud_id": cotizacion["solicitud_id"]},
    )
    db.commit()
    return {
        "mensaje": "Cotización adjudicada correctamente.",
        "cotizacion_id": cotizacion_id,
        "solicitud_id": cotizacion["solicitud_id"],
    }


@app.post("/solicitudes/analizar-orden", response_model=OrdenAnalizarResponse, tags=["Machine Learning"])
def analizar_orden(payload: OrdenAnalizarRequest):
    """Clasifica el rubro quirúrgico, extrae calibres/cantidad y registra latencia."""
    if not MODEL_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="Modelo no entrenado. Ejecuta 'python src/ml/train_classifier.py' primero.",
        )

    inicio = time.perf_counter()
    resultado = analizar_orden_medica(payload.texto_orden, MODEL_PATH)
    latencia_ms = round((time.perf_counter() - inicio) * 1000, 2)

    resultado["latencia_ms"] = latencia_ms
    registrar_prediccion(resultado)
    return resultado


@app.get("/ml/metricas", tags=["Machine Learning"])
def metricas_modelo():
    """Devuelve estadísticas en vivo de latencia, confianza promedio y tasa de revisión humana."""
    return obtener_resumen_monitoreo()
