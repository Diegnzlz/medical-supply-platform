from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


class SolicitudCreate(BaseModel):
    insumo_id: Optional[int] = Field(
        default=None, description="ID opcional del catálogo maestro")
    descripcion_libre: str = Field(..., min_length=3, max_length=200)
    cantidad: int = Field(default=1, gt=0)
    hospital_origen: str = Field(..., min_length=3, max_length=120)
    urgencia: Literal["inmediata_uci", "24_horas",
                      "cirugia_programada"] = "24_horas"


class SolicitudResponse(BaseModel):
    id: int
    insumo_id: Optional[int]
    descripcion_libre: str
    cantidad: int
    hospital_origen: str
    urgencia: str
    estado: str
    creado_en: datetime


class CotizacionCreate(BaseModel):
    solicitud_id: int = Field(..., gt=0)
    proveedor_id: int = Field(..., gt=0)
    precio_unitario_usd: float = Field(..., gt=0)
    disponibilidad: Literal["inmediata_local", "despacho_2h", "bajo_pedido"]
    marca_ofertada: Optional[str] = Field(default=None, max_length=80)


class CotizacionResponse(BaseModel):
    id: int
    solicitud_id: int
    proveedor_id: int
    precio_unitario_usd: float
    disponibilidad: str
    marca_ofertada: Optional[str]
    aceptada: bool
    creado_en: datetime


class OrdenAnalizarRequest(BaseModel):
    texto_orden: str = Field(..., min_length=3, max_length=500)


class OrdenAnalizarResponse(BaseModel):
    texto_original: str
    rubro_predicho: str
    confianza: float
    cantidad_detectada: int
    medidas_detectadas: list[str]
    requiere_revision_humana: bool
    motivos_revision: list[str]
    latencia_ms: float
