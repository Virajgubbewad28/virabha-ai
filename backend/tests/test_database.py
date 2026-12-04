from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import database
from app.main import app
from app.models import (
    BehavioralChecklist,
    DispatchRequest,
    Gate1StageResult,
    Gate2StrengthResult,
    Gate3SetupsResult,
    Gate4PositionPlan,
    PersonaMode,
    SwingAnalysisPayload,
)


def _use_temp_sqlite(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "test_journal.db"
    test_engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
    test_session = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False, class_=Session)
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "SessionLocal", test_session)
    database.init_db()


def test_normalize_database_url_variants():
    assert database._normalize_database_url("postgres://user:pass@host/db") == "postgresql+psycopg://user:pass@host/db"
    assert database._normalize_database_url("postgresql://user:pass@host/db") == "postgresql+psycopg://user:pass@host/db"
    assert database._normalize_database_url("postgresql+psycopg://user:pass@host/db") == "postgresql+psycopg://user:pass@host/db"
    assert database._normalize_database_url("").startswith("sqlite:///")


def test_journal_crud_and_endpoints(monkeypatch, tmp_path):
    _use_temp_sqlite(monkeypatch, tmp_path)

    payload = SwingAnalysisPayload(
        symbol="HDFCBANK",
        data_source="upstox_v3",
        as_of_date="2026-12-03",
        last_close=862.0,
        verdict="HIGH_CONVICTION_SWING",
        gate1_stage=Gate1StageResult(
            stage="Stage 2 (Advancing Uptrend)",
            weekly_close=862.0,
            sma_30w=760.12,
            sma_30w_slope_pct=1.03,
            hard_reject_swing=False,
            reason="Rising 30W SMA",
        ),
        gate2_strength=Gate2StrengthResult(
            nifty_regime_55d="BULLISH",
            stock_return_55d_pct=21.71,
            nifty_return_55d_pct=9.62,
            rs_55d_pct=11.03,
            rs_123d_pct=5.21,
            distance_from_52w_high_pct=0.0,
            near_52w_high_leader=True,
            mtf_golden_alignment=True,
            passed=True,
        ),
        gate3_setups=Gate3SetupsResult(
            sma_20=825.33,
            sma_44=759.95,
            sma_50=775.0,
            sma_200=775.52,
            ema_21=826.0,
            rsi_14=67.48,
            atr_14=19.26,
            supertrend_value=807.06,
            supertrend_bullish=True,
            kill_switch_above_20sma=True,
            setups=[],
            active_primary_setup="Setup C",
            confluence_score=70,
            market_regime="HIGH_CONVICTION_TREND",
        ),
        gate4_position_plan=Gate4PositionPlan(
            capital_inr=100000.0,
            requested_risk_pct=1.5,
            applied_risk_pct=1.5,
            entry_price=862.0,
            stop_loss=820.49,
            risk_per_share=41.51,
            risk_pct_from_entry=4.82,
            quantity=36,
            capital_deployed_inr=31032.0,
            actual_risk_inr=1494.36,
            target_1_2=945.02,
            target_1_3=986.53,
            trailing_method="Close below 20 SMA",
        ),
        gate5_checklist=[],
        ml_prediction={"trained": True, "ml_swing_probability_pct": 61.5},
    )
    log_id = database.save_analysis_log(payload, "swing_trader", "gemini:gemini-3.5-flash-lite")
    assert log_id is not None

    req = DispatchRequest(
        symbol="HDFCBANK",
        verdict="HIGH_CONVICTION_SWING",
        entry_price=862.0,
        stop_loss=820.49,
        target_1_2=945.02,
        target_1_3=986.53,
        quantity=36,
        actual_risk_inr=1494.36,
        setup_name="Setup C",
        persona=PersonaMode.SWING_TRADER,
        checklist=BehavioralChecklist(
            trend_rising_confirmed=True,
            setup_validated=True,
            emotionally_calm=True,
            independent_analysis_not_tip=True,
            stop_loss_predefined=True,
            loss_financially_acceptable=True,
        ),
        send_telegram=False,
        send_n8n=False,
    )

    client = TestClient(app)
    dispatch_res = client.post("/api/dispatch", json=req.model_dump(mode="json"))
    assert dispatch_res.status_code == 200
    body = dispatch_res.json()
    assert body["status"] == "dispatched"
    plan_id = body["plan_id"]
    assert isinstance(plan_id, int)

    journal_res = client.get("/api/journal?limit=10")
    assert journal_res.status_code == 200
    jdata = journal_res.json()
    assert jdata["db_backend"] == "sqlite"
    assert len(jdata["trade_plans"]) == 1
    assert jdata["trade_plans"][0]["symbol"] == "HDFCBANK"
    assert len(jdata["recent_analyses"]) == 1
    assert jdata["recent_analyses"][0]["confluence_score"] == 70

    del_res = client.delete(f"/api/journal/{plan_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    del_missing = client.delete(f"/api/journal/{plan_id}")
    assert del_missing.status_code == 404
