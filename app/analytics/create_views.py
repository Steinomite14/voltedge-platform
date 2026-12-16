
# Importerer værktøjer til SQL og databaseforbindelse.
from sqlalchemy import text

from app.shared.database import engine


ANALYTICS_VIEWS = [

    # Opretter et særskilt schema til analyseformål.
    """
    CREATE SCHEMA IF NOT EXISTS analytics;
    """,

    # -------------------------------------------------
    # SESSIONSSTYRING OG ØKONOMI
    # -------------------------------------------------

    """
    CREATE OR REPLACE VIEW analytics.v_sessions AS

    SELECT
        s.session_id::text AS session_id,
        s.vendor_id,
        s.charger_id,
        s.connector_id,
        s.start_time,
        s.end_time,

        (s.start_time AT TIME ZONE 'Europe/Copenhagen')::date
            AS session_date,

        s.duration_seconds,
        s.duration_seconds / 60.0 AS duration_minutes,
        s.energy_delivered_kwh,
        s.tariff_per_kwh,
        s.total_amount,
        s.status,

        CASE
            WHEN s.status = 'completed'
                AND s.start_event_id IS NOT NULL
                AND s.end_event_id IS NOT NULL
                AND s.total_amount IS NOT NULL
                AND rs.processing_status = 'processed'
                AND re.processing_status = 'processed'
            THEN TRUE
            ELSE FALSE
        END AS has_complete_billing_basis,

        ROUND(
            s.energy_delivered_kwh * s.tariff_per_kwh,
            2
        ) AS expected_amount,

        s.total_amount - ROUND(
            s.energy_delivered_kwh * s.tariff_per_kwh,
            2
        ) AS billing_difference

    FROM charging_sessions s

    LEFT JOIN canonical_events cs
        ON s.start_event_id = cs.event_id

    LEFT JOIN raw_events rs
        ON cs.raw_event_id = rs.raw_event_id

    LEFT JOIN canonical_events ce
        ON s.end_event_id = ce.event_id

    LEFT JOIN raw_events re
        ON ce.raw_event_id = re.raw_event_id;
    """,

    # -------------------------------------------------
    # INTEGRATION OG DATAKVALITET
    # -------------------------------------------------

    """
    CREATE OR REPLACE VIEW analytics.v_event_quality AS

    SELECT
        r.raw_event_id::text AS raw_event_id,
        r.vendor_id,
        r.received_at,

        (r.received_at AT TIME ZONE 'Europe/Copenhagen')::date
            AS received_date,

        r.processing_status,
        r.rejection_reason,
        c.event_type,

        CASE
            WHEN r.processing_status = 'processed'
            THEN 1 ELSE 0
        END AS processed_flag,

        CASE
            WHEN r.processing_status = 'duplicate'
            THEN 1 ELSE 0
        END AS duplicate_flag,

        CASE
            WHEN r.processing_status = 'rejected'
            THEN 1 ELSE 0
        END AS rejected_flag

    FROM raw_events r

    LEFT JOIN canonical_events c
        ON r.raw_event_id = c.raw_event_id;
    """,

    # -------------------------------------------------
    # TELEMETRI OG MACHINE LEARNING
    # -------------------------------------------------

    """
    CREATE OR REPLACE VIEW analytics.v_telemetry AS

    SELECT
        t.event_id::text AS event_id,
        c.charger_id,
        r.vendor_id,
        c.timestamp AS event_timestamp,

        (c.timestamp AT TIME ZONE 'Europe/Copenhagen')::date
            AS event_date,

        c.event_type,

        c.payload ->> 'vendor_session_id'
            AS vendor_session_id,

        s.session_id::text AS session_id,

        t.power_kw,
        t.voltage_v,
        t.current_a,
        t.energy_delivered_kwh,
        t.status,
        t.error_code,

        a.model_version,
        a.is_anomaly,
        a.anomaly_score,
        a.detected_at,

        CASE
            WHEN a.event_id IS NOT NULL
            THEN 1 ELSE 0
        END AS analyzed_flag,

        CASE
            WHEN a.is_anomaly IS TRUE
            THEN 1 ELSE 0
        END AS anomaly_flag

    FROM telemetry t

    JOIN canonical_events c
        ON t.event_id = c.event_id

    JOIN raw_events r
        ON c.raw_event_id = r.raw_event_id

    LEFT JOIN anomaly_results a
        ON t.event_id = a.event_id
        AND a.model_version = 'isolation-forest-v1'

    LEFT JOIN charging_sessions s
        ON s.vendor_id = r.vendor_id
        AND s.charger_id = c.charger_id
        AND s.vendor_session_id =
            c.payload ->> 'vendor_session_id'
        AND s.connector_id::text =
            c.payload ->> 'connector_id'

    WHERE r.processing_status = 'processed';
    """,

    # -------------------------------------------------
    # STRATEGISK PARTNERONBOARDING
    # -------------------------------------------------

    """
    CREATE OR REPLACE VIEW analytics.v_onboarding AS

    SELECT
        onboarding_id,
        partner_id,
        partner_type,
        scenario,
        started_at,
        completed_at,

        completed_at - started_at
            AS onboarding_days,

        (completed_at - started_at) / 7.0
            AS onboarding_weeks,

        manual_hours,
        is_simulated

    FROM partner_onboarding;
    """,

    # -------------------------------------------------
    # INFRASTRUKTUR
    # -------------------------------------------------

    """
    CREATE OR REPLACE VIEW analytics.v_chargers AS

    SELECT
        charger_id,
        vendor_id

    FROM chargers;
    """
]


def create_views():
    """
    Opretter eller opdaterer analyseviews til Power BI.

    De oprindelige forretningstabeller ændres ikke.
    """

    with engine.begin() as connection:

        for statement in ANALYTICS_VIEWS:

            connection.execute(
                text(statement)
            )

    print("Analytics schema created successfully")
    print("5 analytics views available")


if __name__ == "__main__":

    create_views()
