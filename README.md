# Medical Supply Intelligence Platform

Plataforma *end-to-end* de **Data Engineering, Backend y MLOps** diseñada para estandarizar catálogos médico-quirúrgicos, gestionar cotizaciones hospitalarias y clasificar órdenes médicas con validación humana (*Human-in-the-Loop*).

---

## Arquitectura del Sistema

```mermaid
flowchart LR
    CSV[Catálogos Crudos CSV] --> ETL[ETL Pipeline<br/>Python + Pandas]
    ETL -->|Válidos UPSERT| PG[(PostgreSQL 16)]
    ETL -->|Rechazados| DLQ[Dead-Letter CSV<br/>+ Métricas JSON]

    API[FastAPI REST Service] <--> PG
    API --> ML[Clasificador NLP + Extractor<br/>Scikit-Learn + Regex]
    ML -->|Baja confianza / Sin calibre| HITL[Revisión Humana<br/>Obligatoria]
    ML --> MON[Telemetría JSONL<br/>Detección de Drift]

    TRAIN[Entrenamiento & Evaluación] --> MLF[(MLflow Tracking<br/>SQLite + Artefactos)]
    TRAIN --> ART[rubro_classifier.joblib]
    ART --> ML
