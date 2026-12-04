"""
Resilient Market Data Waterfall with TTL caching:
  1. Upstox V3 Split-Adjusted Candles (Primary)
  2. yfinance auto_adjust=True (Deterministic Fallback — protects against token/network issues)
  3. Official NSE MCP (Market mood/breadth & corporate actions cross-check)
"""

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import yfinance as yf

from app.playbook import NSE_SECTOR_BASKETS
from app.services.upstox_client import upstox_client

logger = logging.getLogger(__name__)

# Simple TTL cache: key -> (expires_at, payload)
_CACHE: Dict[str, Tuple[float, Any]] = {}
CACHE_TTL_SECONDS = 900  # 15 minutes


def _cache_get(key: str) -> Optional[Any]:
    item = _CACHE.get(key)
    if item and item[0] > time.time():
        return item[1]
    return None


def _cache_set(key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
    _CACHE[key] = (time.time() + ttl, value)


def _fetch_yfinance_sync(ticker: str, period: str = "2y") -> pd.DataFrame:
    df = yf.download(ticker, period=period, interval="1d", auto_adjust=True, progress=False)
    if df is None or df.empty:
        return pd.DataFrame()

    # Flatten MultiIndex columns introduced in newer yfinance releases
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] for col in df.columns]

    df.index = pd.to_datetime(df.index)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    df = df.sort_index()
    cols = [c for c in ("Open", "High", "Low", "Close", "Volume") if c in df.columns]
    return df[cols].dropna(subset=["Open", "High", "Low", "Close"])


def _fetch_yfinance_fundamentals_sync(ticker: str) -> Dict[str, Any]:
    try:
        info = yf.Ticker(ticker).info or {}
        mcap_cr = round(info["marketCap"] / 1e7, 2) if info.get("marketCap") else None
        return {
            "source": "yfinance",
            "company_name": info.get("longName") or info.get("shortName"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "market_cap_cr": mcap_cr,
            "pe_ratio": round(info["trailingPE"], 2) if info.get("trailingPE") else None,
            "pb_ratio": round(info["priceToBook"], 2) if info.get("priceToBook") else None,
            "roe_pct": round(info["returnOnEquity"] * 100, 2) if info.get("returnOnEquity") else None,
            "debt_to_equity": round(info["debtToEquity"], 2) if info.get("debtToEquity") else None,
        }
    except Exception:
        return {}


async def fetch_daily_ohlcv(symbol: str) -> Tuple[pd.DataFrame, str, Optional[str], Optional[str]]:
    """
    Returns (df, data_source, instrument_key, isin) with ~2 years of split-adjusted Daily OHLCV.
    """
    sym = symbol.upper().strip().replace(".NS", "")
    cache_key = f"daily:{sym}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    instrument_key, isin = await upstox_client.resolve_symbol(sym)

    # Tier 1: Upstox V3 (Split-Adjusted)
    if instrument_key and upstox_client.is_configured:
        df = await upstox_client.get_daily_candles(instrument_key, lookback_days=750)
        if len(df) >= 180:
            result = (df, "upstox_v3", instrument_key, isin)
            _cache_set(cache_key, result)
            return result

    # Tier 2: yfinance fallback (Split-Adjusted)
    yf_ticker = "^NSEI" if sym in ("NIFTY", "NIFTY50", "NIFTY 50", "^NSEI") else f"{sym}.NS"
    df = await asyncio.to_thread(_fetch_yfinance_sync, yf_ticker, "2y")
    if not df.empty:
        result = (df, "yfinance_adjusted", instrument_key, isin)
        _cache_set(cache_key, result)
        return result

    raise ValueError(f"Could not fetch historical daily data for symbol '{sym}' from Upstox or yfinance.")


async def fetch_fundamentals_waterfall(symbol: str, isin: Optional[str]) -> Dict[str, Any]:
    """Normalizes Upstox fundamentals (dict or list) and backfills missing ratios via yfinance."""
    sym = symbol.upper().strip().replace(".NS", "")
    cache_key = f"fund:{sym}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    def _to_dict(obj: Any) -> Dict[str, Any]:
        if isinstance(obj, dict):
            return obj
        if isinstance(obj, list) and obj:
            # Prefer the first/latest dict item in a list of period records
            for item in obj:
                if isinstance(item, dict):
                    return item
        return {}

    def _pick(d: Dict[str, Any], *keys: str) -> Optional[Any]:
        if not isinstance(d, dict):
            return None
        for k in keys:
            val = d.get(k)
            if val is not None and val != "":
                return val
        return None

    upstox_raw = await upstox_client.get_fundamentals(isin)
    kr = _to_dict(upstox_raw.get("key_ratios") if isinstance(upstox_raw, dict) else {})
    prof = _to_dict(upstox_raw.get("profile") if isinstance(upstox_raw, dict) else {})

    normalized: Dict[str, Any] = {
        "source": "upstox_v2_fundamentals" if (kr or prof) else "yfinance",
        "company_name": _pick(prof, "company_name", "name"),
        "sector": _pick(prof, "sector"),
        "market_cap_cr": _pick(kr, "market_cap_cr", "market_cap", "marketCap"),
        "pe_ratio": _pick(kr, "pe_ratio", "pe", "price_to_earnings", "trailingPE"),
        "pb_ratio": _pick(kr, "pb_ratio", "pb", "price_to_book"),
        "roe_pct": _pick(kr, "roe_pct", "roe", "return_on_equity"),
        "debt_to_equity": _pick(kr, "debt_to_equity", "debtToEquity", "de_ratio"),
    }

    # Backfill any missing core ratio from yfinance so UI cards never render blank
    core_keys = ("pe_ratio", "roe_pct", "market_cap_cr", "debt_to_equity")
    if any(normalized.get(k) is None for k in core_keys):
        yf_data = await asyncio.to_thread(_fetch_yfinance_fundamentals_sync, f"{sym}.NS")
        for k, v in yf_data.items():
            if k != "source" and normalized.get(k) is None and v is not None:
                normalized[k] = v
        if (kr or prof) and yf_data:
            normalized["source"] = "upstox+yfinance"
        elif yf_data:
            normalized["source"] = "yfinance"

    _cache_set(cache_key, normalized, ttl=3600)
    return normalized


async def compute_equal_weight_sector_nav(sector_name: str, lookback_bars: int = 63) -> Dict[str, Any]:
    """
    Implements Video 2 (Wagner & Pedicelli Equal-Weighted Sector NAV):
    Normalizes each constituent to 100 on the start date and averages equally to remove market-cap skew.
    """
    cache_key = f"sector_nav:{sector_name}:{lookback_bars}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    symbols = NSE_SECTOR_BASKETS.get(sector_name, [])
    if not symbols:
        return {}

    async def _safe_fetch(s: str) -> Tuple[str, Optional[pd.DataFrame]]:
        try:
            df, _, _, _ = await fetch_daily_ohlcv(s)
            return s, df
        except Exception:
            return s, None

    results = await asyncio.gather(*[_safe_fetch(s) for s in symbols])
    close_map: Dict[str, pd.Series] = {}
    for sym, df in results:
        if df is not None and len(df) > lookback_bars:
            series = df["Close"].copy()
            series.index = series.index.normalize()
            close_map[sym] = series[~series.index.duplicated(keep="last")]

    if len(close_map) < 3:
        return {}

    aligned = pd.DataFrame(close_map).dropna(how="any").tail(lookback_bars + 1)
    if len(aligned) < 20:
        return {}

    normalized = (aligned / aligned.iloc[0]) * 100.0
    equal_weight_nav = normalized.mean(axis=1)
    nav_return_pct = round(float(equal_weight_nav.iloc[-1] - 100.0), 2)

    constituent_returns: Dict[str, float] = {}
    vs_nav_alpha: Dict[str, float] = {}
    for col in normalized.columns:
        ret = round(float(normalized[col].iloc[-1] - 100.0), 2)
        constituent_returns[col] = ret
        vs_nav_alpha[col] = round(ret - nav_return_pct, 2)

    ranked_leaders = sorted(vs_nav_alpha.items(), key=lambda x: x[1], reverse=True)

    payload = {
        "sector": sector_name,
        "lookback_bars": lookback_bars,
        "constituents_used": len(close_map),
        "equal_weight_nav_return_pct": nav_return_pct,
        "constituent_returns_pct": constituent_returns,
        "vs_nav_alpha_pct": vs_nav_alpha,
        "top_leaders": [{"symbol": k, "alpha_vs_nav_pct": v} for k, v in ranked_leaders[:4]],
    }
    _cache_set(cache_key, payload, ttl=1800)
    return payload