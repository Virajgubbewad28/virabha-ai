"""
Deterministic Strategy Knowledge Base distilled from the curated swing-trading corpus.
Used both for deterministic citations and as grounded context for Agentic RAG / LLM synthesis.
"""

from typing import Dict, List

STRATEGY_PLAYBOOK: List[Dict[str, str]] = [
    {
        "id": "RS_OUTPERFORMANCE",
        "title": "Comparative Relative Strength vs Nifty 50",
        "source": "Vikas Agrawal — Relative Strength Swing Strategy (Videos 1 & 5)",
        "rules": (
            "Distinguish Comparative RS from RSI. Measure stock return vs Nifty 50 over 55D (short-term) "
            "and 123D (medium-term). In bull markets beat Nifty; in bear markets fall less or stay sideways; "
            "in sideways markets break out ahead of Nifty. Confirm with RSI(14) > 50 and Daily Supertrend(10,3) bullish. "
            "Trail winners with base low, 5 EMA (short), or 21 EMA (swing)."
        ),
    },
    {
        "id": "EQUAL_WEIGHT_SECTOR_NAV",
        "title": "Wagner & Pedicelli Equal-Weighted Sector Rotation",
        "source": "In The Money by Zerodha — Ep. 42 & 43 (Videos 2 & 3)",
        "rules": (
            "Focus on the long side in Indian cash equities due to upward drift and limited F&O liquidity. "
            "Build Equal-Weighted Sector NAVs to eliminate market-cap skew from 1-2 heavyweights. "
            "Select leading stocks outperforming a leading sector. Confirm multi-timeframe alignment "
            "(50 MA > 200 MA) and prefer trailing stops (Supertrend/EMA) over premature profit caps."
        ),
    },
    {
        "id": "NEAR_52W_HIGH_BASE",
        "title": "3-Step Near 52-Week High & Tight Base Stop Loss",
        "source": "Vikas Agrawal — 3-Step Swing Framework (Video 4)",
        "rules": (
            "Shortlist momentum leaders trading within 5% of their 52-Week High. Confirm Higher-High / "
            "Higher-Low structure on Daily timeframe. Place closing-basis Stop Loss below the last base support "
            "and target at least 1:2 Risk-to-Reward. Prioritize setups with smaller SL distances."
        ),
    },
    {
        "id": "SMA44_PULLBACK_RISK_GUARD",
        "title": "44 SMA Rising Pullback & 1%-2% Risk Guardrail",
        "source": "Siddharth Bhanushali — 6-Step Swing Masterclass (Video 6)",
        "rules": (
            "Daily 44 SMA must be clearly rising. Wait for price to pull back to 44 SMA and print a green candle. "
            "Place a Limit Buy above the green candle high and Stop Loss immediately below the candle low. "
            "Never risk more than 1%-2% of total capital per trade. Target 1:2 and 1:3 R:R, hold 3-10 days, "
            "and verify the 6-point behavioral pre-trade checklist before entering."
        ),
    },
    {
        "id": "WEINSTEIN_STAGE_ANALYSIS",
        "title": "Stan Weinstein Weekly 30 SMA Stage Filter",
        "source": "Vikas Agrawal — Stage Analysis Filter (Video 7)",
        "rules": (
            "Inspect Weekly timeframe with 30-period SMA. Stage 2 (price above rising 30W SMA) is the primary "
            "high-probability swing buy zone. Stage 1/3 require breakout confirmation with volume contraction "
            "in the base and expansion on breakout. Stage 4 (price below falling 30W SMA) is a HARD REJECT for "
            "swing trades (reserved strictly for patient fundamental value investing)."
        ),
    },
    {
        "id": "SWING_BREAKOUT_20SMA_KILLSWITCH",
        "title": "Weekly Strength + Daily Swing High Breakout + 20 SMA Kill-Switch",
        "source": "Vijay Thakkar — Trend Following Swing Strategy (Video 9)",
        "rules": (
            "Confirm strength on the Weekly timeframe, then execute on Daily timeframe when price breaks above "
            "the recent Daily Swing High. Hard Kill-Switch: NEVER take a breakout signal if price is below the "
            "Daily 20 SMA. Stop Loss is the breakout candle low or nearest swing low—whichever is nearer. "
            "Target 1:2 to 1:3 R:R."
        ),
    },
    {
        "id": "HEIKIN_ASHI_3H_REVERSAL",
        "title": "3-Hour Heikin Ashi Two-Stage Reversal (Optional Upstox Mode)",
        "source": "Rajesh Jain / PhonePe Invest — 3H Swing Strategy (Video 10)",
        "rules": (
            "On 3-Hour Heikin Ashi charts near major Support/Resistance, spot a Spinning Bottom (long) or "
            "Spinning Top (short). Require 2-stage confirmation: candle breaks signal high, then price breaks "
            "the confirmation candle high. Stop Loss at signal candle low. Target up to 1:5 R:R with volume validation."
        ),
    },
]

BEHAVIORAL_CHECKLIST_ITEMS: List[str] = [
    "1. Primary trend & 44 SMA / Weekly 30W SMA are rising (no Stage 4 catch-a-falling-knife).",
    "2. Price has validated a deterministic setup (44 SMA Pullback, Swing Breakout > 20 SMA, or RS+Supertrend).",
    "3. I am emotionally calm and not revenge-trading after a recent loss.",
    "4. This trade is based on independent, quantitative analysis—not a tip or hype.",
    "5. Exact Stop Loss level is pre-defined and will be entered immediately after execution.",
    "6. If the Stop Loss hits, the exact INR loss (<= 2% capital) is completely acceptable.",
]

# Equal-Weighted NSE Sector Baskets (Video 2 — eliminates market-cap skew)
NSE_SECTOR_BASKETS: Dict[str, List[str]] = {
    "NIFTY_IT": ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM", "COFORGE", "PERSISTENT", "LTIM"],
    "NIFTY_BANK": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "FEDERALBNK", "AUBANK"],
    "NIFTY_PHARMA": ["SUNPHARMA", "CIPLA", "DRREDDY", "DIVISLAB", "LUPIN", "AUROPHARMA", "ALKEM", "TORNTPHARM"],
    "NIFTY_AUTO": ["M&M", "TATAMOTORS", "MARUTI", "BAJAJ-AUTO", "EICHERMOT", "TVSMOTOR", "HEROMOTOCO", "BHARATFORG"],
    "NIFTY_REALTY": ["DLF", "LODHA", "GODREJPROP", "OBEROIRLTY", "PHOENIXLTD", "PRESTIGE", "BRIGADE", "SOBHA"],
    "NIFTY_METAL": ["TATASTEEL", "JSWSTEEL", "HINDALCO", "VEDL", "JINDALSTEL", "NATIONALUM", "NMDC", "SAIL"],
    "NIFTY_ENERGY": ["RELIANCE", "NTPC", "ONGC", "POWERGRID", "BPCL", "TATAPOWER", "COALINDIA", "GAIL"],
    "NIFTY_FIN_SERVICES": ["BAJFINANCE", "BAJAJFINSV", "CHOLAFIN", "SHRIRAMFIN", "MUTHOOTFIN", "SBILIFE", "HDFCLIFE", "PFC"],
}

SYMBOL_TO_SECTOR: Dict[str, str] = {
    sym: sector for sector, symbols in NSE_SECTOR_BASKETS.items() for sym in symbols
}


def get_playbook_context(triggered_ids: List[str]) -> str:
    selected = [p for p in STRATEGY_PLAYBOOK if p["id"] in triggered_ids] or STRATEGY_PLAYBOOK[:6]
    lines = []
    for item in selected:
        lines.append(f"- [{item['id']}] {item['title']} ({item['source']}): {item['rules']}")
    return "\n".join(lines)