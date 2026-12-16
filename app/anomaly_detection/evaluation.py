
# Importerer værktøjer til evaluering af ML-modellen.
import numpy as np
import json

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

from app.anomaly_detection.model import (
    generate_training_data,
    train_model,
    MODEL_VERSION
)


def generate_test_data():
    """
    Genererer et separat syntetisk testdatasæt med
    normale observationer og kendte afvigelser.
    """

    rng = np.random.default_rng(99)

    # Bruger et andet random seed end træningsdata.
    normal_data = generate_training_data(
        sample_count=500,
        random_state=99
    )

    # Afvigelse 1: Usædvanligt høj spænding.
    high_voltage = np.column_stack((
        rng.normal(13, 0.5, 25),
        rng.normal(280, 5, 25),
        rng.normal(16, 0.5, 25)
    ))

    # Afvigelse 2: Usædvanligt høj strømstyrke.
    high_current = np.column_stack((
        rng.normal(20, 1, 25),
        rng.normal(230, 3, 25),
        rng.normal(30, 2, 25)
    ))

    # Afvigelse 3: Lav effekt trods normal strømstyrke.
    low_power = np.column_stack((
        rng.normal(4, 0.5, 25),
        rng.normal(230, 3, 25),
        rng.normal(16, 0.5, 25)
    ))

    # Afvigelse 4: Mindre tydelige effektafvigelser.
    subtle_anomalies = np.column_stack((
        rng.normal(9.5, 0.5, 25),
        rng.normal(230, 3, 25),
        rng.normal(16, 0.5, 25)
    ))

    anomaly_data = np.vstack((
        high_voltage,
        high_current,
        low_power,
        subtle_anomalies
    ))

    # Samler normale og unormale observationer.
    test_data = np.vstack((
        normal_data,
        anomaly_data
    ))

    # 0 repræsenterer normal drift.
    # 1 repræsenterer en simuleret afvigelse.
    expected_labels = np.concatenate((
        np.zeros(500, dtype=int),
        np.ones(100, dtype=int)
    ))

    # Blander observationerne i testdatasættet.
    indices = rng.permutation(len(test_data))

    return test_data[indices], expected_labels[indices]


def evaluate_model():
    """
    Evaluerer modellens klassifikationer på
    separate syntetiske testdata.
    """

    model = train_model()

    test_data, expected_labels = generate_test_data()

    # Isolation Forest returnerer -1 ved afvigelser.
    predictions = model.predict(test_data)

    # Konverterer modellens output til 0 og 1.
    predicted_labels = (predictions == -1).astype(int)

    # Beregner modellens confusion matrix.
    tn, fp, fn, tp = confusion_matrix(
        expected_labels,
        predicted_labels,
        labels=[0, 1]
    ).ravel()

    return {
        "model_version": MODEL_VERSION,
        "test_observations": len(test_data),
        "accuracy": round(
            float(accuracy_score(
                expected_labels, predicted_labels
            )), 4
        ),
        "precision": round(
            float(precision_score(
                expected_labels, predicted_labels,
                zero_division=0
            )), 4
        ),
        "recall": round(
            float(recall_score(
                expected_labels, predicted_labels,
                zero_division=0
            )), 4
        ),
        "f1_score": round(
            float(f1_score(
                expected_labels, predicted_labels,
                zero_division=0
            )), 4
        ),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp)
    }


if __name__ == "__main__":

    results = evaluate_model()

    print(json.dumps(results, indent=4))
