import os

from sqlalchemy import JSON, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = os.environ.get("GOVERNANCE_DB_PATH", "/app/data/governance.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class ModelRegistryEntry(Base):
    __tablename__ = "model_registry"

    model: Mapped[str] = mapped_column(primary_key=True)
    metric: Mapped[str]
    value: Mapped[float]
    gate: Mapped[float]
    status: Mapped[str]
    data_hash: Mapped[str] = mapped_column(default="")
    trained_at: Mapped[str] = mapped_column(default="")
    registry_status: Mapped[str] = mapped_column(default="champion")


class AuditRecord(Base):
    __tablename__ = "audit_records"

    audit_id: Mapped[str] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    cycle_id: Mapped[str]
    snapshot_hash: Mapped[str]
    model_versions: Mapped[dict] = mapped_column(JSON)
    scores: Mapped[dict] = mapped_column(JSON)
    reasoning_trace: Mapped[list] = mapped_column(JSON)
    decision: Mapped[dict] = mapped_column(JSON)
    actor: Mapped[str] = mapped_column(default="agent")
    override: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[str]


class DataAccessRecordRow(Base):
    __tablename__ = "data_access_records"

    access_id: Mapped[str] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    source: Mapped[str]
    purpose: Mapped[str]
    consent_id: Mapped[str | None] = mapped_column(nullable=True)
    accessed_at: Mapped[str]


class HitlItem(Base):
    __tablename__ = "hitl_queue"

    hitl_id: Mapped[str] = mapped_column(primary_key=True)
    audit_id: Mapped[str]
    customer_id: Mapped[str]
    reason: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(default="PENDING")
    actor: Mapped[str | None] = mapped_column(nullable=True)
    comment: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[str]
    resolved_at: Mapped[str | None] = mapped_column(nullable=True)


class DriftResult(Base):
    __tablename__ = "drift_results"

    run_id: Mapped[str] = mapped_column(primary_key=True)
    status: Mapped[str]
    psi_by_feature: Mapped[dict] = mapped_column(JSON)
    score_psi: Mapped[float]
    created_at: Mapped[str]


class FairnessResult(Base):
    __tablename__ = "fairness_results"

    run_id: Mapped[str] = mapped_column(primary_key=True)
    results: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str]


Base.metadata.create_all(engine)
