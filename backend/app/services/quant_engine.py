"""
100% Deterministic 5-Gate Swing Trading & Equity Quant Engine.
Zero LLM math: every indicator, stage filter, setup trigger, stop loss, target,
and position size is computed strictly in Python/NumPy/Pandas.
"""

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.config import get_settings
from app.models import (
    ChartCandle,
    Gate1StageResult,
    Gate2StrengthResult,
    Gate3SetupsResult,
    Gate4PositionPlan,
    PersonaMode,
    SetupSignal,
    SwingAnalysisPayload,
)
from app.playbook import BEHAVIORAL_CHECKLIST_ITEMS


def safe_float(val: Any, default: float = 0.0, digits: int = 2) -> float:
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return round(f, digits)
    except Exception:
        return default


# ==============================================================================
# Core Technical Indicators (Deterministic, Vectorized)
# ==============================================================================

def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(100.0).where(~(avg_gain.isna() | avg_loss.isna()), np.nan)


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


def compute_supertrend(df: pd.DataFrame, period: int = 10, multiplier: float = 3.0) -> Tuple[pd.Series, pd.Series]:
    """Standard Supertrend(10, 3) returning (supertrend_line, direction: +1 bullish / -1 bearish)."""
    atr = compute_atr(df, period=period)
    hl2 = (df["High"] + df["Low"]) / 2.0
    basic_upper = (hl2 + multiplier * atr).to_numpy(dtype=float)
    basic_lower = (hl2 - multiplier * atr).to_numpy(dtype=float)
    close = df["Close"].to_numpy(dtype=float)

    n = len(df)
    final_upper = np.full(n, np.nan)
    final_lower = np.full(n, np.nan)
    supertrend = np.full(n, np.nan)
    direction = np.ones(n, dtype=int)

    start_idx = period
    if start_idx >= n:
        return pd.Series(supertrend, index=df.index), pd.Series(direction, index=df.index)

    final_upper[start_idx] = basic_upper[start_idx]
    final_lower[start_idx] = basic_lower[start_idx]
    direction[start_idx] = 1 if close[start_idx] >= final_lower[start_idx] else -1
    supertrend[start_idx] = final_lower[start_idx] if direction[start_idx] == 1 else final_upper[start_idx]

    for i in range(start_idx + 1, n):
        # Final upper band
        if basic_upper[i] < final_upper[i - 1] or close[i - 1] > final_upper[i - 1]:
            final_upper[i] = basic_upper[i]
        else:
            final_upper[i] = final_upper[i - 1]

        # Final lower band
        if basic_lower[i] > final_lower[i - 1] or close[i - 1] < final_lower[i - 1]:
            final_lower[i] = basic_lower[i]
        else:
            final_lower[i] = final_lower[i - 1]

        # Trend flip logic
        if direction[i - 1] == -1 and close[i] > final_upper[i - 1]:
            direction[i] = 1
        elif direction[i - 1] == 1 and close[i] < final_lower[i - 1]:
            direction[i] = -1
        else:
            direction[i] = direction[i - 1]

        supertrend[i] = final_lower[i] if direction[i] == 1 else final_upper[i]

    return (
        pd.Series(supertrend, index=df.index),
        pd.Series(direction, index=df.index),
    )


# ==============================================================================
# Gate 1 — Stan Weinstein Weekly 30 SMA Stage Analysis (Video 7)
# ==============================================================================

def evaluate_gate1_weinstein(daily_df: pd.DataFrame) -> Gate1StageResult:
    weekly = daily_df.resample("W-FRI").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    ).dropna(subset=["Close"])

    if len(weekly) < 35:
        last_close = safe_float(weekly["Close"].iloc[-1])
        return Gate1StageResult(
            stage="INSUFFICIENT_HISTORY",
            weekly_close=last_close,
            sma_30w=last_close,
            sma_30w_slope_pct=0.0,
            hard_reject_swing=False,
            reason="Fewer than 35 weekly bars available for full 30-Week SMA Stage Analysis.",
        )

    weekly["SMA_30W"] = weekly["Close"].rolling(30).mean()
    w_close = float(weekly["Close"].iloc[-1])
    sma_now = float(weekly["SMA_30W"].iloc[-1])
    sma_4w_ago = float(weekly["SMA_30W"].iloc[-5])
    slope_pct = ((sma_now - sma_4w_ago) / sma_4w_ago) * 100.0 if sma_4w_ago else 0.0

    if w_close > sma_now and slope_pct > 0.30:
        stage = "Stage 2 (Advancing Uptrend)"
        hard_reject = False
        reason = "Weekly close is above a rising 30-Week SMA — optimal swing trading territory."
    elif w_close < sma_now and slope_pct < -0.30:
        stage = "Stage 4 (Declining Downtrend)"
        hard_reject = True
        reason = "Weekly close is below a falling 30-Week SMA — HARD REJECT for swing longs (Weinstein Rule)."
    elif w_close >= sma_now and slope_pct <= 0.30:
        stage = "Stage 1B / Early Stage 2 (Base Breakout)"
        hard_reject = False
        reason = "Weekly close is above a flattening 30-Week SMA — watch for volume-backed Stage 2 transition."
    elif abs(slope_pct) <= 0.30:
        stage = "Stage 3 (Distribution / Topping)"
        hard_reject = False
        reason = "30-Week SMA has flattened and price slipped beneath it — caution against Stage 4 breakdown."
    else:
        stage = "Stage 3B (Pullback Beneath Rising 30W SMA)"
        hard_reject = False
        reason = "Price dipped below a still-rising 30-Week SMA — wait to reclaim 30W SMA before aggressive longs."

    return Gate1StageResult(
        stage=stage,
        weekly_close=safe_float(w_close),
        sma_30w=safe_float(sma_now),
        sma_30w_slope_pct=safe_float(slope_pct),
        hard_reject_swing=hard_reject,
        reason=reason,
    )


# ==============================================================================
# Gate 2 — Relative Strength vs Nifty 50 + 52W High + Equal-Weight Sector NAV
# ==============================================================================

def evaluate_gate2_strength(
    stock_df: pd.DataFrame,
    nifty_df: pd.DataFrame,
    sector_nav: Optional[Dict[str, Any]] = None,
    symbol: str = "",
) -> Gate2StrengthResult:
    s_close = stock_df["Close"].copy()
    n_close = nifty_df["Close"].copy()
    s_close.index = s_close.index.normalize()
    n_close.index = n_close.index.normalize()
    s_close = s_close[~s_close.index.duplicated(keep="last")]
    n_close = n_close[~n_close.index.duplicated(keep="last")]

    aligned = pd.concat([s_close.rename("stock"), n_close.rename("nifty")], axis=1).dropna()

    def _calc_rs(bars: int) -> Tuple[float, float, float]:
        if len(aligned) <= bars:
            bars = max(len(aligned) - 1, 1)
        s_ret = (aligned["stock"].iloc[-1] / aligned["stock"].iloc[-1 - bars]) - 1.0
        n_ret = (aligned["nifty"].iloc[-1] / aligned["nifty"].iloc[-1 - bars]) - 1.0
        rs_ratio = ((1.0 + s_ret) / (1.0 + n_ret) - 1.0) * 100.0
        return s_ret * 100.0, n_ret * 100.0, rs_ratio

    s_ret_55, n_ret_55, rs_55 = _calc_rs(55)
    _, _, rs_123 = _calc_rs(123)

    if n_ret_55 > 3.0:
        nifty_regime = "BULLISH"
    elif n_ret_55 < -3.0:
        nifty_regime = "BEARISH"
    else:
        nifty_regime = "SIDEWAYS"

    # 52-Week High Proximity (Video 4: <= 5% from 52W High)
    window_52w = stock_df["High"].tail(252)
    high_52w = float(window_52w.max())
    last_close = float(stock_df["Close"].iloc[-1])
    dist_52w_pct = ((high_52w - last_close) / high_52w) * 100.0 if high_52w > 0 else 100.0
    near_52w = dist_52w_pct <= 5.0

    # Multi-Timeframe Golden Alignment (Video 3: 50 SMA > 200 SMA & both sloping up)
    sma50 = stock_df["Close"].rolling(50).mean()
    sma200 = stock_df["Close"].rolling(200).mean()
    mtf_aligned = False
    if len(stock_df) >= 210 and not pd.isna(sma200.iloc[-1]) and not pd.isna(sma200.iloc[-11]):
        mtf_aligned = bool(
            sma50.iloc[-1] > sma200.iloc[-1]
            and sma50.iloc[-1] > sma50.iloc[-11]
            and sma200.iloc[-1] >= sma200.iloc[-11]
        )

    sec_name = None
    sec_nav_ret = None
    vs_sec_alpha = None
    if sector_nav:
        sec_name = sector_nav.get("sector")
        sec_nav_ret = sector_nav.get("equal_weight_nav_return_pct")
        vs_sec_alpha = sector_nav.get("vs_nav_alpha_pct", {}).get(symbol.upper())

    passed = bool(rs_55 > 0.0 and (near_52w or mtf_aligned or rs_123 > 0.0))

    return Gate2StrengthResult(
        nifty_regime_55d=nifty_regime,
        stock_return_55d_pct=safe_float(s_ret_55),
        nifty_return_55d_pct=safe_float(n_ret_55),
        rs_55d_pct=safe_float(rs_55),
        rs_123d_pct=safe_float(rs_123),
        distance_from_52w_high_pct=safe_float(max(dist_52w_pct, 0.0)),
        near_52w_high_leader=near_52w,
        mtf_golden_alignment=mtf_aligned,
        sector_name=sec_name,
        sector_nav_return_3m_pct=safe_float(sec_nav_ret) if sec_nav_ret is not None else None,
        stock_vs_sector_nav_3m_pct=safe_float(vs_sec_alpha) if vs_sec_alpha is not None else None,
        passed=passed,
    )


# ==============================================================================
# Optional Setup D — 3-Hour Heikin Ashi Two-Stage Reversal (Video 10)
# ==============================================================================

def evaluate_setup_d_heikin_ashi_3h(df_3h: Optional[pd.DataFrame]) -> Optional[SetupSignal]:
    if df_3h is None or len(df_3h) < 25:
        return None

    o = df_3h["Open"].to_numpy(dtype=float)
    h = df_3h["High"].to_numpy(dtype=float)
    l = df_3h["Low"].to_numpy(dtype=float)
    c = df_3h["Close"].to_numpy(dtype=float)

    ha_c = (o + h + l + c) / 4.0
    ha_o = np.zeros_like(ha_c)
    ha_o[0] = (o[0] + c[0]) / 2.0
    for i in range(1, len(ha_c)):
        ha_o[i] = (ha_o[i - 1] + ha_c[i - 1]) / 2.0
    ha_h = np.maximum.reduce([h, ha_o, ha_c])
    ha_l = np.minimum.reduce([l, ha_o, ha_c])

    # Inspect last 3 bars for 2-stage Spinning Bottom breakout near 20-bar support
    sig_idx, conf_idx, exec_idx = -3, -2, -1
    sig_range = ha_h[sig_idx] - ha_l[sig_idx]
    sig_body = abs(ha_c[sig_idx] - ha_o[sig_idx])
    is_spinning = sig_range > 0 and (sig_body / sig_range) <= 0.35

    recent_support = float(np.min(ha_l[-20:]))
    near_support = ha_l[sig_idx] <= recent_support * 1.02

    stage1_break = ha_h[conf_idx] > ha_h[sig_idx]
    stage2_break = ha_h[exec_idx] > ha_h[conf_idx]

    if is_spinning and near_support and stage1_break and stage2_break:
        return SetupSignal(
            setup_id="SETUP_D_3H_HA",
            name="3-Hour Heikin Ashi Two-Stage Reversal",
            source_rule="Video 10 (Rajesh Jain — 3H Heikin Ashi)",
            triggered=True,
            status="TRIGGERED",
            entry_price=safe_float(ha_h[conf_idx]),
            stop_loss=safe_float(ha_l[sig_idx]),
            notes="Spinning Bottom near 3H support confirmed by 2-stage high breakout. Target 1:5 R:R.",
        )

    return SetupSignal(
        setup_id="SETUP_D_3H_HA",
        name="3-Hour Heikin Ashi Two-Stage Reversal",
        source_rule="Video 10 (Rajesh Jain — 3H Heikin Ashi)",
        triggered=False,
        status="INACTIVE",
        notes="No confirmed 2-stage 3H Heikin Ashi Spinning Bottom breakout on latest bars.",
    )


# ==============================================================================
# Gate 3 — Deterministic Setup Matcher + Calibrated Regime Confluence Scorer
# ==============================================================================

def evaluate_gate3_setups(
    daily_df: pd.DataFrame,
    gate1: Gate1StageResult,
    gate2: Gate2StrengthResult,
    df_3h: Optional[pd.DataFrame] = None,
) -> Tuple[Gate3SetupsResult, pd.DataFrame]:
    df = daily_df.copy()
    df["SMA_20"] = df["Close"].rolling(20).mean()
    df["SMA_44"] = df["Close"].rolling(44).mean()
    df["SMA_50"] = df["Close"].rolling(50).mean()
    df["SMA_200"] = df["Close"].rolling(200).mean()
    df["EMA_21"] = df["Close"].ewm(span=21, adjust=False).mean()
    df["RSI_14"] = compute_rsi(df["Close"], 14)
    df["ATR_14"] = compute_atr(df, 14)
    df["SUPERTREND"], df["ST_DIR"] = compute_supertrend(df, period=10, multiplier=3.0)

    last = df.iloc[-1]
    close = float(last["Close"])
    open_p = float(last["Open"])
    high = float(last["High"])
    low = float(last["Low"])

    sma20 = float(last["SMA_20"]) if not pd.isna(last["SMA_20"]) else close
    sma44 = float(last["SMA_44"]) if not pd.isna(last["SMA_44"]) else close
    sma44_prev5 = float(df["SMA_44"].iloc[-6]) if len(df) >= 50 and not pd.isna(df["SMA_44"].iloc[-6]) else sma44
    sma50 = float(last["SMA_50"]) if not pd.isna(last["SMA_50"]) else close
    sma200 = float(last["SMA_200"]) if not pd.isna(last["SMA_200"]) else close
    ema21 = float(last["EMA_21"])
    rsi14 = float(last["RSI_14"]) if not pd.isna(last["RSI_14"]) else 50.0
    atr14 = float(last["ATR_14"]) if not pd.isna(last["ATR_14"]) else close * 0.02
    st_val = float(last["SUPERTREND"]) if not pd.isna(last["SUPERTREND"]) else close * 0.95
    st_bullish = bool(int(last["ST_DIR"]) == 1)

    kill_switch_above_20 = bool(close > sma20)
    setups: List[SetupSignal] = []

    # --- Setup A: 44 SMA Rising Pullback (Video 6) ---
    sma44_rising = sma44 > sma44_prev5
    near_44_support = (low <= sma44 * 1.02) and (close >= sma44 * 0.985)
    is_green = close > open_p
    if sma44_rising and near_44_support and is_green and not gate1.hard_reject_swing:
        setups.append(
            SetupSignal(
                setup_id="SETUP_A_44SMA",
                name="44 SMA Rising Pullback",
                source_rule="Video 6 (Siddharth Bhanushali — 44 SMA)",
                triggered=True,
                status="TRIGGERED",
                entry_price=safe_float(high),
                stop_loss=safe_float(low),
                notes="Rising 44 SMA + green support candle. Limit Buy above candle high; SL below candle low.",
            )
        )
    elif sma44_rising and not gate1.hard_reject_swing:
        setups.append(
            SetupSignal(
                setup_id="SETUP_A_44SMA",
                name="44 SMA Rising Pullback",
                source_rule="Video 6 (Siddharth Bhanushali — 44 SMA)",
                triggered=False,
                status="WATCHLIST",
                entry_price=safe_float(sma44 * 1.01),
                stop_loss=safe_float(sma44 * 0.97),
                notes="44 SMA is rising, but price is not currently printing a green pullback candle at 44 SMA.",
            )
        )
    else:
        setups.append(
            SetupSignal(
                setup_id="SETUP_A_44SMA",
                name="44 SMA Rising Pullback",
                source_rule="Video 6 (Siddharth Bhanushali — 44 SMA)",
                triggered=False,
                status="BLOCKED" if gate1.hard_reject_swing else "INACTIVE",
                notes="44 SMA is flat/falling or blocked by Stage 4 filter.",
            )
        )

    # --- Setup B: Daily Swing High Breakout + 20 SMA Kill-Switch (Video 9) ---
    prior_20_high = float(df["High"].iloc[-22:-2].max()) if len(df) >= 25 else high
    nearest_swing_low = float(df["Low"].iloc[-10:-1].min()) if len(df) >= 12 else low
    if not kill_switch_above_20:
        setups.append(
            SetupSignal(
                setup_id="SETUP_B_SWING_BREAKOUT",
                name="Daily Swing High Breakout (20 SMA Filter)",
                source_rule="Video 9 (Vijay Thakkar — 20 SMA Kill-Switch)",
                triggered=False,
                status="BLOCKED",
                notes=f"BLOCKED by 20 SMA Kill-Switch: Close ({safe_float(close)}) is below Daily 20 SMA ({safe_float(sma20)}).",
            )
        )
    else:
        # SL = nearer of breakout candle low or nearest swing low (strictly below entry)
        entry_b = max(close, prior_20_high)
        candidate_sls = [lvl for lvl in (low, nearest_swing_low) if lvl < entry_b * 0.998]
        sl_b = max(candidate_sls) if candidate_sls else (entry_b - 1.5 * atr14)
        if close >= prior_20_high * 0.992 and not gate1.hard_reject_swing:
            setups.append(
                SetupSignal(
                    setup_id="SETUP_B_SWING_BREAKOUT",
                    name="Daily Swing High Breakout (20 SMA Filter)",
                    source_rule="Video 9 (Vijay Thakkar — 20 SMA Kill-Switch)",
                    triggered=True,
                    status="TRIGGERED",
                    entry_price=safe_float(entry_b),
                    stop_loss=safe_float(sl_b),
                    notes=f"Above 20 SMA & testing/breaking 20D Swing High ({safe_float(prior_20_high)}). Tighter SL selected.",
                )
            )
        else:
            setups.append(
                SetupSignal(
                    setup_id="SETUP_B_SWING_BREAKOUT",
                    name="Daily Swing High Breakout (20 SMA Filter)",
                    source_rule="Video 9 (Vijay Thakkar — 20 SMA Kill-Switch)",
                    triggered=False,
                    status="WATCHLIST",
                    entry_price=safe_float(prior_20_high),
                    stop_loss=safe_float(sl_b),
                    notes=f"Above 20 SMA; set breakout alert above Swing High {safe_float(prior_20_high)}.",
                )
            )

    # --- Setup C: Relative Strength + Supertrend(10,3) Momentum (Videos 1 & 2) ---
    if gate2.rs_55d_pct > 0.0 and rsi14 > 50.0 and st_bullish and not gate1.hard_reject_swing:
        trail_candidates = [lvl for lvl in (st_val, ema21) if lvl < close * 0.995]
        sl_c = max(trail_candidates) if trail_candidates else (close - 1.5 * atr14)
        setups.append(
            SetupSignal(
                setup_id="SETUP_C_RS_SUPERTREND",
                name="RS Outperformance + Supertrend(10,3)",
                source_rule="Videos 1 & 2 (Vikas Agrawal + Zerodha)",
                triggered=True,
                status="TRIGGERED",
                entry_price=safe_float(close),
                stop_loss=safe_float(sl_c),
                notes="Positive 55D RS vs Nifty + RSI > 50 + Bullish Supertrend(10,3). Trail via Supertrend / 21 EMA.",
            )
        )
    else:
        setups.append(
            SetupSignal(
                setup_id="SETUP_C_RS_SUPERTREND",
                name="RS Outperformance + Supertrend(10,3)",
                source_rule="Videos 1 & 2 (Vikas Agrawal + Zerodha)",
                triggered=False,
                status="BLOCKED" if gate1.hard_reject_swing else "INACTIVE",
                notes="Requires RS(55D) > 0, RSI(14) > 50, and Bullish Supertrend(10,3).",
            )
        )

    # --- Optional Setup D: 3-Hour Heikin Ashi (Video 10, Upstox mode) ---
    setup_d = evaluate_setup_d_heikin_ashi_3h(df_3h)
    if setup_d is not None:
        setups.append(setup_d)

    # Pick highest-priority triggered setup
    triggered_list = [s for s in setups if s.triggered]
    active_primary = triggered_list[0].setup_id if triggered_list else None

    # --- Deterministic Confluence & Regime Score (0–100) ---
    vol_20 = float(df["Volume"].tail(20).mean()) if "Volume" in df.columns else 0.0
    vol_ratio = (float(last["Volume"]) / vol_20) if vol_20 > 0 else 1.0

    score = 0
    if "Stage 2" in gate1.stage:
        score += 25
    elif "Stage 1B" in gate1.stage:
        score += 15
    elif gate1.hard_reject_swing:
        score -= 20

    if gate2.rs_55d_pct > 0:
        score += min(20, int(10 + gate2.rs_55d_pct))
    if gate2.near_52w_high_leader:
        score += 10
    if gate2.mtf_golden_alignment:
        score += 15
    if kill_switch_above_20:
        score += 10
    if st_bullish and rsi14 > 50:
        score += 10
    if vol_ratio >= 1.2:
        score += 5
    if triggered_list:
        score += 5

    confluence_score = max(0, min(100, score))

    atr_pct = (atr14 / close) * 100.0 if close > 0 else 0.0
    if gate1.hard_reject_swing:
        market_regime = "DOWNTREND_STAGE_4"
    elif confluence_score >= 70 and atr_pct <= 4.5:
        market_regime = "TRENDING_BULL_LEADER"
    elif atr_pct > 4.5:
        market_regime = "HIGH_VOLATILITY_CHOP"
    elif confluence_score >= 45:
        market_regime = "CONSOLIDATING_WATCHLIST"
    else:
        market_regime = "WEAK_LAGGARD"

    gate3 = Gate3SetupsResult(
        sma_20=safe_float(sma20),
        sma_44=safe_float(sma44),
        sma_50=safe_float(sma50),
        sma_200=safe_float(sma200),
        ema_21=safe_float(ema21),
        rsi_14=safe_float(rsi14),
        atr_14=safe_float(atr14),
        supertrend_value=safe_float(st_val),
        supertrend_bullish=st_bullish,
        kill_switch_above_20sma=kill_switch_above_20,
        setups=setups,
        active_primary_setup=active_primary,
        confluence_score=confluence_score,
        market_regime=market_regime,
    )
    return gate3, df


# ==============================================================================
# Gate 4 — Exact Unleveraged Position Sizing & Risk Guardrail (Videos 2, 4, 6)
# ==============================================================================

def evaluate_gate4_position_plan(
    last_close: float,
    gate3: Gate3SetupsResult,
    capital_inr: float,
    requested_risk_pct: float,
) -> Gate4PositionPlan:
    settings = get_settings()
    warning = None
    applied_risk = requested_risk_pct

    if requested_risk_pct > settings.max_risk_pct:
        applied_risk = settings.max_risk_pct
        warning = (
            f"Requested risk ({requested_risk_pct}%) exceeds the strict 2.0% per-trade survival guardrail "
            f"(Video 6). Automatically capped to {applied_risk}%."
        )
    elif requested_risk_pct < settings.min_risk_pct:
        applied_risk = settings.min_risk_pct

    # Select entry/SL from active triggered setup, else nearest watchlist/ATR anchor
    chosen: Optional[SetupSignal] = next((s for s in gate3.setups if s.triggered), None)
    if chosen is None:
        chosen = next((s for s in gate3.setups if s.entry_price and s.stop_loss), None)

    entry = float(chosen.entry_price) if (chosen and chosen.entry_price) else float(last_close)
    sl = float(chosen.stop_loss) if (chosen and chosen.stop_loss) else float(entry - 1.5 * gate3.atr_14)

    # Safety guard: SL must be strictly below Entry (minimum 0.5% distance to avoid division spikes)
    if sl >= entry * 0.995:
        fallback_dist = max(1.5 * gate3.atr_14, entry * 0.03)
        sl = entry - fallback_dist

    risk_per_share = max(entry - sl, 0.05)
    max_risk_inr = capital_inr * (applied_risk / 100.0)

    qty_by_risk = math.floor(max_risk_inr / risk_per_share)
    # Cash-equity unleveraged cap (Video 2: never allocate > 100% of capital)
    qty_by_capital = math.floor(capital_inr / entry) if entry > 0 else 0
    quantity = max(0, min(qty_by_risk, qty_by_capital))

    deployed = quantity * entry
    actual_risk = quantity * risk_per_share
    t1_2 = entry + (2.0 * risk_per_share)
    t1_3 = entry + (3.0 * risk_per_share)
    t1_5 = entry + (5.0 * risk_per_share) if (chosen and chosen.setup_id == "SETUP_D_3H_HA") else None

    return Gate4PositionPlan(
        capital_inr=safe_float(capital_inr),
        requested_risk_pct=safe_float(requested_risk_pct),
        applied_risk_pct=safe_float(applied_risk),
        risk_capped_warning=warning,
        entry_price=safe_float(entry),
        stop_loss=safe_float(sl),
        risk_per_share=safe_float(risk_per_share),
        risk_pct_from_entry=safe_float((risk_per_share / entry) * 100.0 if entry > 0 else 0.0),
        quantity=int(quantity),
        capital_deployed_inr=safe_float(deployed),
        actual_risk_inr=safe_float(actual_risk),
        target_1_2=safe_float(t1_2),
        target_1_3=safe_float(t1_3),
        target_1_5_optional=safe_float(t1_5) if t1_5 is not None else None,
        trailing_method="Supertrend(10,3) or 21 EMA closing basis (Videos 1 & 2)",
    )


# ==============================================================================
# Full 5-Gate Pipeline Entrypoint
# ==============================================================================

def run_full_quant_pipeline(
    symbol: str,
    stock_df: pd.DataFrame,
    nifty_df: pd.DataFrame,
    data_source: str,
    capital_inr: float,
    risk_pct: float,
    persona: PersonaMode,
    sector_nav: Optional[Dict[str, Any]] = None,
    df_3h: Optional[pd.DataFrame] = None,
    fundamentals: Optional[Dict[str, Any]] = None,
    recent_news: Optional[List[Dict[str, Any]]] = None,
    nse_mcp_context: Optional[Dict[str, Any]] = None,
) -> SwingAnalysisPayload:
    if len(stock_df) < 60:
        raise ValueError(f"Insufficient daily candles ({len(stock_df)}) for {symbol}. Need at least 60 sessions.")

    gate1 = evaluate_gate1_weinstein(stock_df)
    gate2 = evaluate_gate2_strength(stock_df, nifty_df, sector_nav=sector_nav, symbol=symbol)
    gate3, enriched_df = evaluate_gate3_setups(stock_df, gate1, gate2, df_3h=df_3h)

    last_close = safe_float(enriched_df["Close"].iloc[-1])
    as_of_date = enriched_df.index[-1].strftime("%Y-%m-%d")

    gate4 = evaluate_gate4_position_plan(
        last_close=last_close,
        gate3=gate3,
        capital_inr=capital_inr,
        requested_risk_pct=risk_pct,
    )

    # Deterministic Verdict Assignment
    if gate1.hard_reject_swing:
        if persona == PersonaMode.LONG_TERM_INVESTOR:
            verdict = "INVESTOR_ACCUMULATION_WATCH (STAGE_4_AVOID_SWING)"
        else:
            verdict = "REJECT_STAGE_4"
    elif gate3.active_primary_setup and gate3.confluence_score >= 65:
        verdict = "HIGH_CONVICTION_SWING"
    elif gate3.confluence_score >= 50:
        verdict = "WATCHLIST_WAIT_FOR_TRIGGER"
    else:
        verdict = "AVOID_WEAK_CONFLUENCE"

    # Build last 120 daily candles for React Lightweight Charts UI (Phase 2)
    chart_tail = enriched_df.tail(120)
    chart_series: List[ChartCandle] = []
    for idx, row in chart_tail.iterrows():
        chart_series.append(
            ChartCandle(
                time=idx.strftime("%Y-%m-%d"),
                open=safe_float(row["Open"]),
                high=safe_float(row["High"]),
                low=safe_float(row["Low"]),
                close=safe_float(row["Close"]),
                volume=safe_float(row["Volume"], digits=0),
                sma20=safe_float(row["SMA_20"]) if not pd.isna(row["SMA_20"]) else None,
                sma44=safe_float(row["SMA_44"]) if not pd.isna(row["SMA_44"]) else None,
                sma200=safe_float(row["SMA_200"]) if not pd.isna(row["SMA_200"]) else None,
                supertrend=safe_float(row["SUPERTREND"]) if not pd.isna(row["SUPERTREND"]) else None,
            )
        )

    return SwingAnalysisPayload(
        symbol=symbol.upper(),
        data_source=data_source,
        as_of_date=as_of_date,
        last_close=last_close,
        verdict=verdict,
        gate1_stage=gate1,
        gate2_strength=gate2,
        gate3_setups=gate3,
        gate4_position_plan=gate4,
        gate5_checklist=BEHAVIORAL_CHECKLIST_ITEMS,
        fundamentals=fundamentals or {},
        recent_news=recent_news or [],
        nse_mcp_context=nse_mcp_context or {},
        chart_series=chart_series,
    )