
# Importerer vores Machine Learning-model.
from app.anomaly_detection.model import (
    generate_training_data,
    train_model,
    predict_anomaly
)


def test_training_data():
    """
    Kontrollerer antallet af observationer og variabler.
    """

    data = generate_training_data()

    assert data.shape == (1000, 3)


def test_normal_measurement():
    """
    Kontrollerer en måling tæt på forventet normal drift.
    """

    model = train_model()

    result = predict_anomaly(
        model,
        power_kw=11.04,
        voltage_v=230,
        current_a=16
    )

    assert result["is_anomaly"] is False


def test_abnormal_measurement():
    """
    Kontrollerer en måling, som afviger kraftigt
    fra modellens syntetiske træningsdata.
    """

    model = train_model()

    result = predict_anomaly(
        model,
        power_kw=25,
        voltage_v=300,
        current_a=35
    )

    assert result["is_anomaly"] is True


def test_model_version():
    """
    Kontrollerer, at resultatet indeholder modelversion.
    """

    model = train_model()

    result = predict_anomaly(
        model,
        power_kw=11.04,
        voltage_v=230,
        current_a=16
    )

    assert result["model_version"] == "isolation-forest-v1"

from app.anomaly_detection.evaluation import (
    generate_test_data,
    evaluate_model
)


def test_evaluation_dataset():
    """
    Kontrollerer testdatasættets størrelse og fordeling.
    """

    data, labels = generate_test_data()

    assert data.shape == (600, 3)
    assert len(labels) == 600
    assert sum(labels) == 100


def test_evaluation_metrics():
    """
    Kontrollerer, at evalueringen returnerer gyldige
    målepunkter og klassificerer alle observationer.
    """

    results = evaluate_model()

    assert results["test_observations"] == 600

    for metric in [
        "accuracy",
        "precision",
        "recall",
        "f1_score"
    ]:
        assert 0 <= results[metric] <= 1

    total = (
        results["true_negatives"]
        + results["false_positives"]
        + results["false_negatives"]
        + results["true_positives"]
    )

    assert total == 600

