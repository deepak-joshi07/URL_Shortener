from sqlmodel import create_engine , Session
from app.core.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url)

def get_session():
    session = Session(engine)
    try:
        yield session
    finally:
        session.close()