import json
import os
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

# Dataset sintético ampliado con terminología hospitalaria y quirúrgica (48 ejemplos)
DATASET_SINTETICO = [
    # UCI (12)
    ("Cateter venoso central triple lumen 7Fr", "UCI"),
    ("Tubo endotraqueal con balon 7.5mm", "UCI"),
    ("Circuito ventilador mecanico adulto doble rama", "UCI"),
    ("Linea arterial radial 20G con transductor", "UCI"),
    ("Filtro bacteriano viral HME para ventilador", "UCI"),
    ("Cateter de succion cerrado 14Fr", "UCI"),
    ("Canula nasal de alto flujo adulto", "UCI"),
    ("Sonda nasogastrica Levin 16Fr", "UCI"),
    ("Cateter venoso central bilumen 5Fr pediatrico", "UCI"),
    ("Tubo endotraqueal reforzado 8.0mm con balon", "UCI"),
    ("Filtro humidificador HMEF circuito ventilacion", "UCI"),
    ("Transductor de presion arterial invasiva UCI", "UCI"),
    # TRAUMATOLOGIA (12)
    ("Clavo intramedular tibia 9x320mm con pernos", "TRAUMATOLOGIA"),
    ("Placa bloqueada radio distal titanio", "TRAUMATOLOGIA"),
    ("Tornillos corticales 3.5mm autorroscantes", "TRAUMATOLOGIA"),
    ("Tutor externo monolateral para femur", "TRAUMATOLOGIA"),
    ("Protesis parcial de cadera Thompson 47mm", "TRAUMATOLOGIA"),
    ("Clavo Kirchner 2.0mm acero quirurgico", "TRAUMATOLOGIA"),
    ("Sistema de fijacion vertebral pedicular", "TRAUMATOLOGIA"),
    ("Clavo intramedular femur 10x380mm bloqueado", "TRAUMATOLOGIA"),
    ("Placa anatomica clavicula titanio con tornillos", "TRAUMATOLOGIA"),
    ("Protesis total de rodilla cementada", "TRAUMATOLOGIA"),
    ("Fijador externo tubular tibia traumatologia", "TRAUMATOLOGIA"),
    ("Tornillos esponjosos 4.0mm titanio osteosintesis", "TRAUMATOLOGIA"),
    # CIRUGIA_GENERAL (12)
    ("Malla quirurgica polipropileno 15x15cm", "CIRUGIA_GENERAL"),
    ("Grapadora lineal cortante 60mm recarga azul", "CIRUGIA_GENERAL"),
    ("Trocar laparoscopico 10mm desechable", "CIRUGIA_GENERAL"),
    ("Sutura Vicryl 2-0 aguja redonda", "CIRUGIA_GENERAL"),
    ("Drenaje Hemovac 400ml con trocar", "CIRUGIA_GENERAL"),
    ("Clipadora laparoscopica titanio mediano", "CIRUGIA_GENERAL"),
    ("Bolsa extractora de muestras laparoscopia", "CIRUGIA_GENERAL"),
    ("Malla hernia inguinal polipropileno 30x30cm", "CIRUGIA_GENERAL"),
    ("Trocar laparoscopico 5mm con valvula", "CIRUGIA_GENERAL"),
    ("Grapadora circular hemorroidal 33mm", "CIRUGIA_GENERAL"),
    ("Sutura Prolene 3-0 cardiovascular aguja", "CIRUGIA_GENERAL"),
    ("Drenaje tubular silicona tipo Jackson Pratt", "CIRUGIA_GENERAL"),
    # UROLOGIA (12)
    ("Sonda Foley silicona 2 vias 16Fr", "UROLOGIA"),
    ("Cateter doble J ureteral 6Fr x 26cm", "UROLOGIA"),
    ("Bolsa recolectora de orina 2000ml con valvula", "UROLOGIA"),
    ("Guia hidrofilica punta recta 0.035", "UROLOGIA"),
    ("Sonda Foley 3 vias hematuria 22Fr", "UROLOGIA"),
    ("Canastilla extractora de calculos Nitinol", "UROLOGIA"),
    ("Set de nefrostomia percutanea 10Fr", "UROLOGIA"),
    ("Sonda Foley silicona 2 vias 18Fr", "UROLOGIA"),
    ("Cateter ureteral doble J 4.8Fr x 24cm", "UROLOGIA"),
    ("Bolsa recolectora orina sistema cerrado 2000ml", "UROLOGIA"),
    ("Guia hidrofilica urologica 0.038 punta curva", "UROLOGIA"),
    ("Set dilatadores ureterales nefrostomia", "UROLOGIA"),
]


def train_and_evaluate(model_dir: Path, tracking_uri: str | None = None) -> dict:
    """Entrena el clasificador, guarda artefactos locales y registra el experimento en MLflow."""
    textos = [item[0] for item in DATASET_SINTETICO]
    etiquetas = [item[1] for item in DATASET_SINTETICO]

    test_size = 0.25
    random_state = 42
    ngram_range = (3, 5)
    alpha = 0.2

    X_train, X_test, y_train, y_test = train_test_split(
        textos,
        etiquetas,
        test_size=test_size,
        random_state=random_state,
        stratify=etiquetas,
    )

    default_mlruns = (model_dir.parent / "mlruns").resolve().as_uri()
    uri = tracking_uri or os.getenv("MLFLOW_TRACKING_URI", default_mlruns)
    mlflow_dir = (model_dir.parent / "mlruns").resolve()
    mlflow_dir.mkdir(parents=True, exist_ok=True)
    default_uri = f"sqlite:///{(mlflow_dir / 'mlflow.db').as_posix()}"
    uri = tracking_uri or os.getenv("MLFLOW_TRACKING_URI", default_uri)
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("medical-supply-rubro-classifier")

    with mlflow.start_run(run_name="tfidf-char-logreg-v1.1"):
        pipeline = Pipeline([
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=ngram_range,
                    strip_accents="unicode",
                    lowercase=True,
                ),
            ),
            ("clf", LogisticRegression(max_iter=1000,
             alpha=alpha, random_state=random_state)),
        ])

        pipeline.fit(X_train, y_train)
        y_pred = pipeline.predict(X_test)

        reporte = classification_report(
            y_test, y_pred, output_dict=True, zero_division=0)
        f1_macro = round(
            float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4)
        precision_macro = round(float(precision_score(
            y_test, y_pred, average="macro", zero_division=0)), 4)
        recall_macro = round(
            float(recall_score(y_test, y_pred, average="macro", zero_division=0)), 4)

        mlflow.log_params({
            "vectorizer": "char_wb_tfidf",
            "ngram_range": str(ngram_range),
            "alpha": alpha,
            "test_size": test_size,
            "dataset_size": len(textos),
        })
        mlflow.log_metrics({
            "f1_macro": f1_macro,
            "precision_macro": precision_macro,
            "recall_macro": recall_macro,
        })
        mlflow.sklearn.log_model(pipeline, artifact_path="rubro_classifier")

    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "rubro_classifier.joblib"
    metrics_path = model_dir / "metrics_v1.json"

    joblib.dump(pipeline, model_path)

    resumen_metricas = {
        "model_version": "v1.1-char-ngram-logreg",
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "f1_macro": f1_macro,
        "precision_macro": precision_macro,
        "recall_macro": recall_macro,
        "classification_report": reporte,
    }
    metrics_path.write_text(json.dumps(
        resumen_metricas, indent=2), encoding="utf-8")
    return resumen_metricas


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    metricas = train_and_evaluate(BASE_DIR / "models")
    print(
        f"Modelo entrenado y registrado en MLflow | F1 Macro: {metricas['f1_macro']}")
