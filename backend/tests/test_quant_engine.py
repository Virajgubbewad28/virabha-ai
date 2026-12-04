import numpy as np
import pandas as pd
import pytest

from app.models import PersonaMode
from app.services.quant_engine import (
    evaluate_gate4_position_plan,
    run_full_quant_pipeline,
)


def _make_synthetic_ohlcv(start_price: float, drift: float, days: int = 320) -> pd.DataFrame:
    dates = pd.bdate_range(end="2026-12-04", periods=days)
    close = np.array([start_price * ((1.0 + drift) ** i) for i in range(days)], dtype=float)
    open_p = close * 0.996
    high = close * 1.012
    low = close * 0.988
    volume = np.full(days, 1_500_000.0)
    return pd.DataFrame(
        {"Open": open_p, "High": high, "Low": low, "Close": close, "Volume": volume},
        index=dates,
    )


def test_stage_4_hard_reject_blocks_swing():
    stock_df = _make_synthetic_ohlcv(start_price=500.0, drift=-0.0025, days=320)
    nifty_df = _make_synthetic_ohlcv(start_price=24000.0, drift=0.0005, days=320)

    res = run_full_quant_pipeline(
        symbol="WEAKCO",
        stock_df=stock_df,
        nifty_df=nifty_df,
        data_source="synthetic",
        capital_inr=100000,
        risk_pct=1.5,
        persona=PersonaMode.SWING_TRADER,
    )
    assert res.gate1_stage.hard_reject_swing is True
    assert res.verdict == "REJECT_STAGE_4"
    assert res.gate2_strength.rs_55d_pct < 0


def test_stage_2_leader_triggers_and_sizes_correctly():
    stock_df = _make_synthetic_ohlcv(start_price=100.0, drift=0.0030, days=320)
    nifty_df = _make_synthetic_ohlcv(start_price=24000.0, drift=0.0005, days=320)

    res = run_full_quant_pipeline(
        symbol="LEADERCO",
        stock_df=stock_df,
        nifty_df=nifty_df,
        data_source="synthetic",
        capital_inr=100000,
        risk_pct=5.0,  # Intentionally > 2% to verify hard risk guardrail!
        persona=PersonaMode.SWING_TRADER,
    )
    assert res.gate1_stage.hard_reject_swing is False
    assert "Stage 2" in res.gate1_stage.stage
    assert res.gate2_strength.rs_55d_pct > 0
    assert res.gate3_setups.kill_switch_above_20sma is True
    assert res.gate4_position_plan.applied_risk_pct == 2.0
    assert res.gate4_position_plan.risk_capped_warning is not None
    assert res.gate4_position_plan.capital_deployed_inr <= 100000.0
    assert res.gate4_position_plan.target_1_2 > res.gate4_position_plan.entry_price
    assert res.gate4_position_plan.target_1_3 > res.gate4_position_plan.target_1_2


def test_unleveraged_cash_cap_prevents_over_allocation():
    stock_df = _make_synthetic_ohlcv(start_price=100.0, drift=0.002, days=320)
    nifty_df = _make_synthetic_ohlcv(start_price=24000.0, drift=0.0005, days=320)
    res = run_full_quant_pipeline(
        symbol="TIGHTSL",
        stock_df=stock_df,
        nifty_df=nifty_df,
        data_source="synthetic",
        capital_inr=50000,
        risk_pct=2.0,
        persona=PersonaMode.SWING_TRADER,
    )
    plan = evaluate_gate4_position_plan(
        last_close=res.last_close,
        gate3=res.gate3_setups,
        capital_inr=50000,
        requested_risk_pct=2.0,
    )
    assert plan.capital_deployed_inr <= 50000.0
    assert plan.quantity >= 0