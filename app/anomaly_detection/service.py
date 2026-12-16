
# Importerer værktøjer til databasebehandling og logning.
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from app.shared.database import engine

from app.charger_integration.event_models import (
    RawEvent,
    CanonicalEventRecord,
    TelemetryRecord
)

from app.anomaly_detection.models import AnomalyResult

from app.anomaly_detection.model import (
    MODEL_VERSION,
    train_model,
    predict_anomaly
)


logger = logging.getLogger(__name__)


def analyze_telemetry():
    """
    Analyserer tidligere ubehandlede telemetrimålinger.

    Resultaterne gemmes i databasen og kan efterfølgende
    anvendes til intern monitorering og Power BI.
    """

    # Træner modellen på vores syntetiske normaldata.
    model = train_model()

    analyzed = 0
    anomalies = 0

    with Session(engine) as db:

        with db.begin():

            # Finder målinger, som modellen allerede har behandlet.
            existing_results = select(
                AnomalyResult.event_id
            ).where(
                AnomalyResult.model_version == MODEL_VERSION
            )

            # Henter godkendte målinger med komplette inputdata.
            statement = (
                select(TelemetryRecord)
                .join(
                    CanonicalEventRecord,
                    TelemetryRecord.event_id
                    == CanonicalEventRecord.event_id
                )
                .join(
                    RawEvent,
                    CanonicalEventRecord.raw_event_id
                    == RawEvent.raw_event_id
                )
                .where(
                    RawEvent.processing_status == "processed",
                    CanonicalEventRecord.event_type
                    == "MeterReadingReceived",
                    TelemetryRecord.power_kw.is_not(None),
                    TelemetryRecord.voltage_v.is_not(None),
                    TelemetryRecord.current_a.is_not(None),
                    TelemetryRecord.event_id.not_in(
                        existing_results
                    )
                )
                .order_by(CanonicalEventRecord.timestamp)
            )

            measurements = db.execute(
                statement
            ).scalars().all()

            # Analyserer hver telemetrimåling.
            for measurement in measurements:

                result = predict_anomaly(
                    model,
                    power_kw=float(measurement.power_kw),
                    voltage_v=float(measurement.voltage_v),
                    current_a=float(measurement.current_a)
                )

                # Gemmer resultatet uden at oprette dubletter.
                statement = insert(AnomalyResult).values(
                    event_id=measurement.event_id,
                    model_version=result["model_version"],
                    is_anomaly=result["is_anomaly"],
                    anomaly_score=result["anomaly_score"]
                ).on_conflict_do_nothing(
                    index_elements=["event_id", "model_version"]
                ).returning(AnomalyResult.event_id)

                inserted_id = db.execute(
                    statement
                ).scalar_one_or_none()

                if inserted_id is not None:

                    analyzed += 1

                    if result["is_anomaly"]:
                        anomalies += 1

    logger.info(
        "ML analysis completed: analyzed=%s anomalies=%s",
        analyzed,
        anomalies
    )

    return {
        "model_version": MODEL_VERSION,
        "analyzed_measurements": analyzed,
        "anomalies": anomalies,
        "normal_measurements": analyzed - anomalies
    }


# Gør det muligt at køre analysen direkte fra terminalen.
if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)

    print(analyze_telemetry())
