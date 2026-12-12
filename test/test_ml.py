from pathlib import Path
from src.ml.extractor import analizar_orden_medica
from src.ml.train_classifier import train_and_evaluate


def test_entrenamiento_y_prediccion_con_hitl(tmp_path: Path):
    metricas = train_and_evaluate(tmp_path)
    model_path = tmp_path / "rubro_classifier.joblib"

    assert model_path.exists()
    assert metricas["f1_macro"] >= 0.5

    # Caso claro con calibre y especialidad definida
    res_claro = analizar_orden_medica(
        "2 Cateter venoso central 7Fr", model_path)
    assert res_claro["rubro_predicho"] == "UCI"
    assert res_claro["cantidad_detectada"] == 2
    assert "7Fr" in res_claro["medidas_detectadas"]
    assert res_claro["requiere_revision_humana"] is False

    # Caso ambiguo sin medidas: debe activar revisión humana
    res_ambiguo = analizar_orden_medica(
        "Insumo urgente para quirofano", model_path)
    assert res_ambiguo["requiere_revision_humana"] is True
    assert len(res_ambiguo["motivos_revision"]) > 0
