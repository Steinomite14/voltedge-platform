
# Importerer værktøjer til konfiguration og databaseforbindelse.
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


# Opbygger databaseadressen ud fra vores miljøvariabler.
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.environ["POSTGRES_HOST"],
    port=int(os.environ["POSTGRES_PORT"]),
    database=os.environ["POSTGRES_DB"]
)


# Opretter vores fælles databaseforbindelse.
# pool_pre_ping kontrollerer forbindelsen, inden den bruges.
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


def check_database_connection():
    """
    Kontrollerer, om backenden kan kommunikere
    med PostgreSQL-databasen.
    """

    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        return result.scalar_one() == 1
