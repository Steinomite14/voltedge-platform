
# Importerer SQLAlchemys grundklasse til databasemodeller.
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Fælles teknisk grundklasse for VoltEdges databasemodeller.

    Gør det muligt for SQLAlchemy og Alembic at registrere
    og håndtere løsningens databasestruktur.
    """

    pass
