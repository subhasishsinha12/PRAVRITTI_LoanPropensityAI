import os

from sqlalchemy import JSON, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = os.environ.get("AGENT_CORE_DB_PATH", "/app/data/agent_core.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class CycleRow(Base):
    __tablename__ = "cycles"

    cycle_id: Mapped[str] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    trace: Mapped[list] = mapped_column(JSON)
    decision: Mapped[dict] = mapped_column(JSON)
    audit_id: Mapped[str] = mapped_column(default="")
    created_at: Mapped[str]


class LearningStatRow(Base):
    __tablename__ = "learning_stats"

    key: Mapped[str] = mapped_column(primary_key=True)  # f"{channel}"
    sent: Mapped[int] = mapped_column(default=0)
    responded: Mapped[int] = mapped_column(default=0)
    applied: Mapped[int] = mapped_column(default=0)


Base.metadata.create_all(engine)
