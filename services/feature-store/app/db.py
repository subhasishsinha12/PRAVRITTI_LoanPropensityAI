import os

from sqlalchemy import JSON, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = os.environ.get("FEATURE_STORE_DB_PATH", "/app/data/feature_store.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class ConsentLink(Base):
    __tablename__ = "consent_links"

    customer_id: Mapped[str] = mapped_column(primary_key=True)
    consent_handle: Mapped[str | None] = mapped_column(nullable=True)
    consent_id: Mapped[str | None] = mapped_column(nullable=True)
    customer_vua: Mapped[str] = mapped_column(default="")
    status: Mapped[str] = mapped_column(default="NONE")
    updated_at: Mapped[str] = mapped_column(default="")


class FeatureRow(Base):
    __tablename__ = "feature_rows"

    customer_id: Mapped[str] = mapped_column(primary_key=True)
    features: Mapped[dict] = mapped_column(JSON)
    freshness: Mapped[dict] = mapped_column(JSON)
    generated_at: Mapped[str] = mapped_column(default="")


Base.metadata.create_all(engine)
