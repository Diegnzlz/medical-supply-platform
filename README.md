# Medical Supply Intelligence Platform

Plataforma de ingeniería de datos y MLOps para estandarizar catálogos de insumos médico-quirúrgicos y gestionar cotizaciones hospitalarias.

## Fase 1: Medical Catalog Processor
Módulo de ingesta y calidad de datos que transforma catálogos crudos en CSV hacia estructuras JSON validadas, aplicando el patrón *dead-letter* para aislar registros defectuosos o duplicados sin pérdida de trazabilidad.

### Estructura del proyecto
- `data/raw/`: Catálogos sintéticos de entrada.
- `data/processed/`: Salidas generadas (`catalogo_limpio.json` y `errores.json`).
- `src/catalog_processor.py`: Lógica modular de lectura, validación, normalización y deduplicación.
- `tests/test_catalog_processor.py`: Suite de pruebas unitarias e integración con `pytest`.

### Ejecución rápida
```bash
# Ejecutar pipeline de catálogo
python src/catalog_processor.py

# Correr pruebas automatizadas
python -m pytest -v