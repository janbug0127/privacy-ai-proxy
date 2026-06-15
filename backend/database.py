from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import datetime

# This creates a local file named chat_history.db in your project directory
DATABASE_URL = "sqlite:///./chat_history.db"

# connect_args={"check_same_thread": False} is required strictly for SQLite in FastAPI
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True, default="default_session")
    role = Column(String)  # 'user' or 'ai'
    content = Column(Text)  # The raw, original unmasked text for the user to see later
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

# Database helper initialization function
def init_db():
    Base.metadata.create_all(bind=engine)

# Dependency to yield database sessions safely to FastAPI endpoints
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()