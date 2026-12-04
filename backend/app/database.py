"""
SQLAlchemy 2.0 Persistence Layer for Virabha AI:
  - Uses Neon / managed Postgres via psycopg v3 when DATABASE_URL is configured.
  - Falls back automatically to local SQLite (`backend/data/virabha_local.db`) for zero-config dev & tests.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, create_engine, desc, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import get_settings

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LOCAL_SQLITE_PATH = DATA_DIR / "virabha_local.db"


def _normalize_database_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{LOCAL_SQLITE_PATH}"
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://") and not url.startswith("postgresql+"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Base(DeclarativeBase):
    pass


class TradePlanRecord(Base):
    __tablename__ = "trade_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    persona: Mapped[str] = mapped_column(String(32))
    verdict: Mapped[str] = mapped_column(String(64))
    setup_name: Mapped[str] = mapped_column(String(160))
    entry_price: Mapped[float] = mapped_column(Float)
    stop_loss: Mapped[float] = mapped_column(Float)
    target_1_2: Mapped[float] = mapped_column(Float)
    target_1_3: Mapped[float] = mapped_column(Float)
    quantity: Mapped[int] = mapped_column(Integer)
    actual_risk_inr: Mapped[float] = mapped_column(Float)
    telegram_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    n8n_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "persona": self.persona,
            "verdict": self.verdict,
            "setup_name": self.setup_name,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "target_1_2": self.target_1_2,
            "target_1_3": self.target_1_3,
            "quantity": self.quantity,
            "actual_risk_inr": self.actual_risk_inr,
            "telegram_ok": self.telegram_ok,
            "n8n_ok": self.n8n_ok,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AnalysisLogRecord(Base):
    __tablename__ = "analysis_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    persona: Mapped[str] = mapped_column(String(32))
    verdict: Mapped[str] = mapped_column(String(64))
    data_source: Mapped[str] = mapped_column(String(64))
    as_of_date: Mapped[str] = mapped_column(String(32))
    last_close: Mapped[float] = mapped_column(Float)
    stage: Mapped[str] = mapped_column(String(120))
    confluence_score: Mapped[int] = mapped_column(Integer)
    rs_55d_pct: Mapped[float] = mapped_column(Float)
    ml_probability_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    llm_provider: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "persona": self.persona,
            "verdict": self.verdict,
            "data_source": self.data_source,
            "as_of_date": self.as_of_date,
            "last_close": self.last_close,
            "stage": self.stage,
            "confluence_score": self.confluence_score,
            "rs_55d_pct": self.rs_55d_pct,
            "ml_probability_pct": self.ml_probability_pct,
            "llm_provider": self.llm_provider,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def _build_engine() -> Engine:
    db_url = _normalize_database_url(get_settings().database_url)
    is_sqlite = db_url.startswith("sqlite:")
    kwargs: Dict[str, Any] = {"pool_pre_ping": True}
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(db_url, **kwargs)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db_backend_name() -> str:
    return "sqlite" if engine.url.drivername.startswith("sqlite") else "postgres"


@contextmanager
def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        logger.warning("Database initialization failed (%s)", exc)


def save_analysis_log(payload: Any, persona: str, llm_provider: str) -> Optional[int]:
    try:
        ml_prob = None
        if isinstance(payload.ml_prediction, dict):
            ml_prob = payload.ml_prediction.get("ml_swing_probability_pct")
        record = AnalysisLogRecord(
            symbol=payload.symbol,
            persona=persona,
            verdict=payload.verdict,
            data_source=payload.data_source,
            as_of_date=payload.as_of_date,
            last_close=float(payload.last_close),
            stage=payload.gate1_stage.stage,
            confluence_score=int(payload.gate3_setups.confluence_score),
            rs_55d_pct=float(payload.gate2_strength.rs_55d_pct),
            ml_probability_pct=float(ml_prob) if ml_prob is not None else None,
            llm_provider=llm_provider,
        )
        with get_session() as session:
            session.add(record)
            session.flush()
            return record.id
    except Exception as exc:
        logger.warning("Failed to save analysis log: %s", exc)
        return None


def save_trade_plan(req: Any, dispatch_result: Optional[Dict[str, Any]] = None) -> Optional[int]:
    try:
        tg_ok = bool((dispatch_result or {}).get("telegram", {}) and (dispatch_result or {}).get("telegram", {}).get("ok"))
        n8n_ok = bool((dispatch_result or {}).get("n8n", {}) and (dispatch_result or {}).get("n8n", {}).get("ok"))
        record = TradePlanRecord(
            symbol=req.symbol.upper(),
            persona=req.persona.value if hasattr(req.persona, "value") else str(req.persona),
            verdict=req.verdict,
            setup_name=req.setup_name,
            entry_price=float(req.entry_price),
            stop_loss=float(req.stop_loss),
            target_1_2=float(req.target_1_2),
            target_1_3=float(req.target_1_3),
            quantity=int(req.quantity),
            actual_risk_inr=float(req.actual_risk_inr),
            telegram_ok=tg_ok,
            n8n_ok=n8n_ok,
        )
        with get_session() as session:
            session.add(record)
            session.flush()
            return record.id
    except Exception as exc:
        logger.warning("Failed to save trade plan: %s", exc)
        return None


def get_journal_entries(limit: int = 30) -> Dict[str, Any]:
    safe_limit = max(1, min(int(limit), 100))
    init_db()
    with get_session() as session:
        plans = session.scalars(
            select(TradePlanRecord).order_by(desc(TradePlanRecord.created_at), desc(TradePlanRecord.id)).limit(safe_limit)
        ).all()
        logs = session.scalars(
            select(AnalysisLogRecord).order_by(desc(AnalysisLogRecord.created_at), desc(AnalysisLogRecord.id)).limit(safe_limit)
        ).all()
        return {
            "db_backend": get_db_backend_name(),
            "trade_plans": [p.to_dict() for p in plans],
            "recent_analyses": [a.to_dict() for a in logs],
        }


def delete_trade_plan(plan_id: int) -> bool:
    init_db()
    with get_session() as session:
        record = session.get(TradePlanRecord, plan_id)
        if record is None:
            return False
        session.delete(record)
        return True
