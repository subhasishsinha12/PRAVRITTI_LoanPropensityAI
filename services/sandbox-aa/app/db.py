import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = os.environ.get("AA_DB_PATH", "/app/data/sandbox_aa.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class ConsentRow(Base):
    __tablename__ = "consents"

    consent_handle: Mapped[str] = mapped_column(primary_key=True)
    consent_id: Mapped[str | None] = mapped_column(nullable=True)
    customer_id: Mapped[str]
    customer_vua: Mapped[str]
    purpose_code: Mapped[str]
    purpose_text: Mapped[str]
    fi_types: Mapped[str]
    data_range_from: Mapped[str]
    data_range_to: Mapped[str]
    frequency_unit: Mapped[str]
    frequency_value: Mapped[int]
    expiry: Mapped[str]
    status: Mapped[str] = mapped_column(default="PENDING")
    signed_artefact: Mapped[str] = mapped_column(default="<ECDH-omitted-in-sandbox>")
    created_at: Mapped[str]


class FISessionRow(Base):
    __tablename__ = "fi_sessions"

    session_id: Mapped[str] = mapped_column(primary_key=True)
    consent_id: Mapped[str]
    customer_id: Mapped[str]
    created_at: Mapped[str]


Base.metadata.create_all(engine)
