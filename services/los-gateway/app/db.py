import os

from sqlalchemy import JSON, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = os.environ.get("LOS_DB_PATH", "/app/data/los_gateway.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class ApplicationRow(Base):
    __tablename__ = "applications"

    application_id: Mapped[str] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    product: Mapped[str]
    requested_amount: Mapped[float]
    tenor_months: Mapped[int]
    stage: Mapped[str] = mapped_column(default="EKYC")
    status: Mapped[str] = mapped_column(default="IN_PROGRESS")
    pricing: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    timeline: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[str]
    updated_at: Mapped[str]


Base.metadata.create_all(engine)
