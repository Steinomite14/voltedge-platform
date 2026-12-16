
# Importerer værktøjer til Alembic og logning.
from logging.config import fileConfig

from alembic import context

# Importerer vores eksisterende databaseforbindelse.
from app.shared.database import engine

# Importerer grundklassen for vores databasemodeller.
from app.shared.base import Base

# Registrerer datamodellen til onboardinganalyse.
from app.analytics import onboarding_models

# Registrerer databasemodellerne fra ladestanderintegration.
from app.charger_integration import models

# Registrerer modellerne til events og telemetri.
from app.charger_integration import event_models

# Henter Alembics konfiguration.
config = context.config

# Registrerer databasemodellen til sessionsstyring.
from app.session_management import models as session_models

# Registrerer databasemodellen til Machine Learning.
from app.anomaly_detection import models as anomaly_models

# Konfigurerer logning af databasemigrationer.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Giver Alembic adgang til vores databasemodeller.
target_metadata = Base.metadata


def run_migrations_offline():
    """
    Genererer SQL uden at oprette en direkte forbindelse
    til databasen.
    """

    context.configure(
        dialect_name=engine.dialect.name,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"}
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """
    Opretter forbindelse til PostgreSQL og gennemfører
    ændringer i databasestrukturen.
    """

    with engine.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True
        )

        with context.begin_transaction():
            context.run_migrations()


# Vælger migrationsmetode.
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
