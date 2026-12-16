
# Importerer værktøjer til Machine Learning og databehandling.
import numpy as np
from sklearn.ensemble import IsolationForest


# Identificerer den anvendte model og dens konfiguration.
MODEL_VERSION = "isolation-forest-v1"

# Definerer rækkefølgen af modellens inputvariabler.
FEATURES = [
    "power_kw",
    "voltage_v",
    "current_a"
]


def generate_training_data(
    sample_count: int = 1000,
    random_state: int = 42
):
    """
    Genererer syntetiske telemetridata, som repræsenterer
    normal drift for vores simulerede 11 kW-ladestandere.

    Dataene er ikke faktiske målinger fra VoltEdge.
    """

    rng = np.random.default_rng(random_state)

    # Simulerer spænding og strømstyrke under normal drift.
    voltage = rng.normal(230, 3, sample_count)
    current = rng.normal(16, 0.8, sample_count)

    # Beregner tilnærmet effekt ved trefaset opladning.
    # Spændingen antages målt mellem fase og nul.
    power = 3 * voltage * current / 1000

    # Samler inputvariabler i modellens forventede rækkefølge.
    return np.column_stack(
        (power, voltage, current)
    )


def train_model():
    """
    Træner Isolation Forest på syntetiske normaldata.
    Modellen identificerer observationer, som afviger
    fra det normale driftsmønster.
    """

    training_data = generate_training_data()

    model = IsolationForest(
        n_estimators=100,
        contamination=0.03,
        random_state=42,
        n_jobs=1
    )

    model.fit(training_data)

    return model


def predict_anomaly(
    model,
    power_kw: float,
    voltage_v: float,
    current_a: float
):
    """
    Vurderer en telemetrimåling og returnerer
    klassifikation og modellens decision score.
    """

    measurement = np.array([[
        power_kw,
        voltage_v,
        current_a
    ]])

    # Isolation Forest returnerer 1 for normal
    # og -1 for en afvigende observation.
    prediction = model.predict(measurement)[0]

    # Negative værdier indikerer afvigelser.
    score = model.decision_function(measurement)[0]

    return {
        "is_anomaly": bool(prediction == -1),
        "anomaly_score": float(score),
        "model_version": MODEL_VERSION
    }
