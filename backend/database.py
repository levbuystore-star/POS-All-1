import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()

# Default: Offline SQLite database (zero setup, single file)
# For MySQL (Multi-Counter Mall), set DATABASE_URL in .env:
# DATABASE_URL=mysql+pymysql://root:password@localhost:3306/omnipos
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./omnipos.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
