import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = os.environ.get("OUTREACH_DB_PATH", "/app/data/outreach.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class OutreachEventRow(Base):
    __tablename__ = "outreach_events"

    event_id: Mapped[str] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    channel: Mapped[str]
    message_id: Mapped[str]
    message_text: Mapped[str]
    product: Mapped[str | None] = mapped_column(nullable=True)
    sent_at: Mapped[str]
    status: Mapped[str] = mapped_column(default="SENT")
    response: Mapped[str | None] = mapped_column(nullable=True)
    responded_at: Mapped[str | None] = mapped_column(nullable=True)


Base.metadata.create_all(engine)
