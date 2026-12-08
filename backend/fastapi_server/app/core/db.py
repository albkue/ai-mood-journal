from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.config import get_settings

SQLALCHEMY_DATABASE_URL = get_settings().database_url

# hide_parameters: DB errors must not echo bound values (journal text) into logs/tracebacks
engine = create_engine(SQLALCHEMY_DATABASE_URL, hide_parameters=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
