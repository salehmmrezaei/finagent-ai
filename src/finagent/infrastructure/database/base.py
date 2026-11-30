
from sqlalchemy.orm import DeclarativeBase


# SQLAlchemy uses declarative classes to define mappings between Python classes and database tables.
# The shared Base maintains metadata describing all our database tables, columns and constraints.
# Alembic will use this metadata to identify database schema changes.
class Base(DeclarativeBase):
    pass
