"""
Resilient Market Data Waterfall with TTL caching:
  1. Upstox V3 Split-Adjusted Candles (Primary)
  2. yfinance auto_adjust=True (Deterministic Fallback — protects against token/network issues)
  3. Fundamentals Waterfall: Upstox V2 -> bounded yfinance (fast_info + info) with 60m TTL cache
  4. News Waterfall: Upstox V2 /v2/news -> yfinance Ticker.news -> Google News RSS with 30m TTL cache
"""

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import gc
import logging
import math
import time
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

import httpx
import pandas as pd
import yfinance as yf

from app.playbook import NSE_SECTOR_BASKETS
from app.services.quant_engine import safe_float
from app.services.upstox_client import upstox_client

logger = logging.getLogger(__name__)

# Bounded LRU/TTL cache: key -> (expires_at, payload)
_CACHE: OrderedDict[str, Tuple[float, Any]] = OrderedDict()
MAX_CACHE_ENTRIES = 32
CACHE_TTL_SECONDS = 900  # 15 minutes
FUNDAMENTALS_CACHE_TTL_SECONDS = 3600  # 60 minutes
NEWS_CACHE_TTL_SECONDS = 1800  # 30 minutes
SECTOR_SCAN_CACHE_TTL_SECONDS = 1800  # 30 minutes
SECTOR_FETCH_CONCURRENCY = 4
YFINANCE_ENRICHMENT_TIMEOUT_SECONDS = 2.0
GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"
_INDEX_SYMBOLS = {"NIFTY", "NIFTY50", "NIFTY 50", "^NSEI"}


def _prune_expired_cache(now: Optional[float] = None) -> None:
    ts = time.time() if now is None else now
    expired_keys = [k for k, (exp, _) in _CACHE.items() if exp <= ts]
    for k in expired_keys:
        _CACHE.pop(k, None)


def _cache_get(key: str) -> Optional[Any]:
    item = _CACHE.get(key)
    if item and item[0] > time.time():
        _CACHE.move_to_end(key)
        return item[1]
    if item is not None:
        _CACHE.pop(key, None)
    return None


def _cache_set(key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
    now = time.time()
    _prune_expired_cache(now)
    _CACHE[key] = (now + ttl, value)
    _CACHE.move_to_end(key)
    while len(_CACHE) > MAX_CACHE_ENTRIES:
        _CACHE.popitem(last=False)


def _clean_opt_float(val: Any, digits: int = 2) -> Optional[float]:
    """Parses numbers cleanly while rejecting booleans, NaN, and Inf via safe_float."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, str):
        val = val.strip().replace(",", "").rstrip("%")
        if not val or val.lower() in {"na", "n/a", "none", "null", "nan", "inf", "-inf"}:
            return None
    cleaned = safe_float(val, default=math.nan, digits=digits)
    if math.isnan(cleaned) or math.isinf(cleaned):
        return None
    return cleaned


def _normalize_market_cap_cr(raw_val: Any, assume_cr: bool = False) -> Optional[float]:
    """Normalizes market capitalization consistently to INR Crores (Rs. Cr)."""
    num = _clean_opt_float(raw_val, digits=2)
    if num is None or num <= 0:
        return None
    if not assume_cr and num >= 1e8:
        return _clean_opt_float(num / 1e7, digits=2)
    return num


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
    """Extracts fundamentals from yfinance fast_info + info safely without crashing on 429s."""
    t = yf.Ticker(ticker)
    fast_mcap_raw: Any = None
    try:
        fast_info = t.fast_info
        if fast_info is not None:
            if hasattr(fast_info, "get"):
                fast_mcap_raw = fast_info.get("marketCap") or fast_info.get("market_cap")
            if fast_mcap_raw is None:
                fast_mcap_raw = getattr(fast_info, "market_cap", None)
    except Exception:
        fast_mcap_raw = None

    info: Dict[str, Any] = {}
    try:
        raw_info = t.info
        if isinstance(raw_info, dict):
            info = raw_info
    except Exception:
        info = {}

    mcap_cr = _normalize_market_cap_cr(
        info.get("marketCap") if info.get("marketCap") is not None else fast_mcap_raw,
        assume_cr=False,
    )
    pe_ratio = _clean_opt_float(
        info.get("trailingPE") if info.get("trailingPE") is not None else info.get("forwardPE")
    )
    pb_ratio = _clean_opt_float(info.get("priceToBook"))

    raw_roe = _clean_opt_float(info.get("returnOnEquity"), digits=6)
    roe_pct = _clean_opt_float(raw_roe * 100.0) if raw_roe is not None else None
    debt_to_equity = _clean_opt_float(info.get("debtToEquity"))

    out = {
        "company_name": info.get("longName") or info.get("shortName"),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "market_cap_cr": mcap_cr,
        "pe_ratio": pe_ratio,
        "pb_ratio": pb_ratio,
        "roe_pct": roe_pct,
        "debt_to_equity": debt_to_equity,
    }
    if not any(v is not None for v in out.values()):
        return {}
    return {"source": "yfinance", **out}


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
    yf_ticker = "^NSEI" if sym in _INDEX_SYMBOLS else f"{sym}.NS"
    df = await asyncio.to_thread(_fetch_yfinance_sync, yf_ticker, "2y")
    if not df.empty:
        result = (df, "yfinance_adjusted", instrument_key, isin)
        _cache_set(cache_key, result)
        return result

    raise ValueError(f"Could not fetch historical daily data for symbol '{sym}' from Upstox or yfinance.")


async def fetch_fundamentals_waterfall(symbol: str, isin: Optional[str]) -> Dict[str, Any]:
    """Normalizes Upstox fundamentals (dict or list), backfills missing ratios via bounded yfinance, caches 60m."""
    sym = symbol.upper().strip().replace(".NS", "")
    cache_key = f"fund:{sym}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    def _to_dict(obj: Any) -> Dict[str, Any]:
        if isinstance(obj, dict):
            return obj
        if isinstance(obj, list) and obj:
            for item in obj:
                if isinstance(item, dict):
                    return item
        return {}

    def _pick_with_key(d: Dict[str, Any], *keys: str) -> Tuple[Optional[str], Optional[Any]]:
        if not isinstance(d, dict):
            return None, None
        for k in keys:
            val = d.get(k)
            if val is not None and val != "":
                return k, val
        return None, None

    upstox_raw = await upstox_client.get_fundamentals(isin)
    kr = _to_dict(upstox_raw.get("key_ratios") if isinstance(upstox_raw, dict) else {})
    prof = _to_dict(upstox_raw.get("profile") if isinstance(upstox_raw, dict) else {})

    mcap_key, mcap_val = _pick_with_key(kr, "market_cap_cr", "mcap_cr", "market_cap", "marketCap", "mcap")
    if mcap_val is None:
        mcap_key, mcap_val = _pick_with_key(prof, "market_cap_cr", "mcap_cr", "market_cap", "marketCap")

    _, comp_val = _pick_with_key(prof, "company_name", "name", "longName")
    _, sector_val = _pick_with_key(prof, "sector")
    _, pe_val = _pick_with_key(kr, "pe_ratio", "pe", "price_to_earnings", "trailingPE")
    _, pb_val = _pick_with_key(kr, "pb_ratio", "pb", "price_to_book", "priceToBook")
    _, roe_val = _pick_with_key(kr, "roe_pct", "roe", "return_on_equity", "returnOnEquity")
    _, de_val = _pick_with_key(kr, "debt_to_equity", "debtToEquity", "de_ratio", "debt_equity")

    normalized: Dict[str, Any] = {
        "source": "upstox_v2_fundamentals" if (kr or prof) else "unavailable",
        "company_name": comp_val,
        "sector": sector_val,
        "market_cap_cr": _normalize_market_cap_cr(
            mcap_val, assume_cr=(mcap_key in {"market_cap_cr", "mcap_cr"})
        ),
        "pe_ratio": _clean_opt_float(pe_val),
        "pb_ratio": _clean_opt_float(pb_val),
        "roe_pct": _clean_opt_float(roe_val),
        "debt_to_equity": _clean_opt_float(de_val),
    }

    # Backfill missing core ratios from yfinance (capped at 2.0s so cloud throttling never stalls analysis)
    core_keys = ("pe_ratio", "roe_pct", "market_cap_cr", "debt_to_equity")
    if sym not in _INDEX_SYMBOLS and any(normalized.get(k) is None for k in core_keys):
        yf_data: Dict[str, Any] = {}
        try:
            yf_data = await asyncio.wait_for(
                asyncio.to_thread(_fetch_yfinance_fundamentals_sync, f"{sym}.NS"),
                timeout=YFINANCE_ENRICHMENT_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning("yfinance fundamentals backfill timed out (>%.1fs) for %s", YFINANCE_ENRICHMENT_TIMEOUT_SECONDS, sym)
        except Exception as exc:
            logger.warning("yfinance fundamentals backfill failed for %s: %s", sym, exc)

        for k, v in yf_data.items():
            if k != "source" and normalized.get(k) is None and v is not None:
                normalized[k] = v
        if (kr or prof) and yf_data:
            normalized["source"] = "upstox+yfinance"
        elif yf_data:
            normalized["source"] = "yfinance"

    _cache_set(cache_key, normalized, ttl=FUNDAMENTALS_CACHE_TTL_SECONDS)
    return normalized


def _normalize_news_item(
    title: Optional[str],
    source: Optional[str],
    published_at: Optional[str],
    url: Optional[str],
) -> Optional[Dict[str, Any]]:
    clean_title = (title or "").strip()
    if not clean_title:
        return None
    return {
        "title": clean_title,
        "headline": clean_title,
        "source": (source or "Market Wire").strip(),
        "published_at": (published_at or "").strip(),
        "url": (url or "").strip(),
    }


def _fetch_yfinance_news_sync(ticker: str, limit: int = 5) -> List[Dict[str, Any]]:
    try:
        raw_items = yf.Ticker(ticker).news or []
    except Exception:
        return []

    normalized: List[Dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        content = item.get("content") if isinstance(item.get("content"), dict) else item
        title = content.get("title")
        provider = content.get("provider") if isinstance(content.get("provider"), dict) else {}
        source = provider.get("displayName") or content.get("publisher") or item.get("publisher") or "Yahoo Finance"

        pub_at = content.get("pubDate")
        if not pub_at and item.get("providerPublishTime"):
            try:
                ts = int(item["providerPublishTime"])
                pub_at = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
            except Exception:
                pub_at = ""

        canon = content.get("canonicalUrl") if isinstance(content.get("canonicalUrl"), dict) else {}
        click = content.get("clickThroughUrl") if isinstance(content.get("clickThroughUrl"), dict) else {}
        url = canon.get("url") or click.get("url") or content.get("link") or item.get("link") or ""

        norm = _normalize_news_item(title, source, pub_at, url)
        if norm:
            normalized.append(norm)
        if len(normalized) >= limit:
            break
    return normalized


async def _fetch_google_news_rss(symbol: str, limit: int = 5) -> List[Dict[str, Any]]:
    query = f"{symbol} NSE stock"
    try:
        async with httpx.AsyncClient(
            timeout=4.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; VirabhaAI/1.0)"},
        ) as client:
            resp = await client.get(
                GOOGLE_NEWS_RSS_URL,
                params={"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
            )
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
    except Exception as exc:
        logger.warning("Google News RSS fetch failed for %s: %s", symbol, exc)
        return []

    items: List[Dict[str, Any]] = []
    for node in root.findall("./channel/item"):
        raw_title = (node.findtext("title") or "").strip()
        src_text = (node.findtext("source") or "").strip()
        if not src_text and " - " in raw_title:
            raw_title, src_text = raw_title.rsplit(" - ", 1)
        elif src_text and raw_title.endswith(f" - {src_text}"):
            raw_title = raw_title[: -(len(src_text) + 3)].strip()

        raw_pub = (node.findtext("pubDate") or "").strip()
        pub_iso = raw_pub
        if raw_pub:
            try:
                dt = parsedate_to_datetime(raw_pub)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                pub_iso = dt.astimezone(timezone.utc).isoformat()
            except Exception:
                pub_iso = raw_pub

        link = (node.findtext("link") or "").strip()
        norm = _normalize_news_item(raw_title, src_text or "Google News", pub_iso, link)
        if norm:
            items.append(norm)
        if len(items) >= limit:
            break
    return items


async def fetch_news_waterfall(
    symbol: str,
    instrument_key: Optional[str],
    limit: int = 5,
) -> List[Dict[str, Any]]:
    """
    Fetches top recent news via Upstox V2 -> bounded yfinance Ticker.news -> Google News RSS.
    Cached per symbol for 30 minutes.
    """
    sym = symbol.upper().strip().replace(".NS", "")
    capped_limit = max(1, min(int(limit), 10))
    cache_key = f"news:{sym}:{capped_limit}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    # Tier 1: Upstox V2 /v2/news
    upstox_items = await upstox_client.get_news(instrument_key, limit=capped_limit)
    normalized: List[Dict[str, Any]] = []
    for raw in upstox_items:
        if not isinstance(raw, dict):
            continue
        norm = _normalize_news_item(
            raw.get("headline") or raw.get("title") or raw.get("summary"),
            raw.get("source") or raw.get("publisher") or "Upstox News",
            raw.get("published_at") or raw.get("timestamp") or raw.get("created_at") or "",
            raw.get("url") or raw.get("article_url") or raw.get("link") or "",
        )
        if norm:
            normalized.append(norm)

    # Tier 2: yfinance Ticker.news (capped at 2s)
    if not normalized:
        yf_ticker = "^NSEI" if sym in _INDEX_SYMBOLS else f"{sym}.NS"
        try:
            normalized = await asyncio.wait_for(
                asyncio.to_thread(_fetch_yfinance_news_sync, yf_ticker, capped_limit),
                timeout=YFINANCE_ENRICHMENT_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning("yfinance news fetch timed out (>%.1fs) for %s", YFINANCE_ENRICHMENT_TIMEOUT_SECONDS, sym)
        except Exception as exc:
            logger.warning("yfinance news fetch failed for %s: %s", sym, exc)

    # Tier 3: Google News RSS (cloud-friendly zero-key fallback)
    if not normalized:
        normalized = await _fetch_google_news_rss(sym, limit=capped_limit)

    result = normalized[:capped_limit]
    _cache_set(cache_key, result, ttl=NEWS_CACHE_TTL_SECONDS)
    return result


def _extract_slim_close(df: pd.DataFrame, keep_bars: int) -> pd.Series:
    """Extracts a lightweight float32 Close series normalized to date index so full OHLCV frames can be freed."""
    series = df["Close"].tail(keep_bars).astype("float32").copy()
    series.index = series.index.normalize()
    return series[~series.index.duplicated(keep="last")]


async def _fetch_sector_close_series(symbol: str, lookback_bars: int) -> Optional[pd.Series]:
    """
    Memory-conscious close-only fetcher for sector scanning:
    reuses cached DataFrames if hot, otherwise fetches the minimum calendar window needed
    and drops the full 5-column OHLCV frame immediately without inflating the daily cache.
    """
    sym = symbol.upper().strip().replace(".NS", "")
    keep_bars = lookback_bars + 15
    cached = _cache_get(f"daily:{sym}")
    if cached is not None:
        cached_df = cached[0]
        if cached_df is not None and len(cached_df) > lookback_bars:
            return _extract_slim_close(cached_df, keep_bars)

    # Convert trading bars to calendar days cleanly (accounts for weekends/NSE holidays)
    min_calendar_days = max(lookback_bars + 40, int(math.ceil(lookback_bars * 1.6)) + 40)
    instrument_key, _ = await upstox_client.resolve_symbol(sym)

    df = pd.DataFrame()
    if instrument_key and upstox_client.is_configured:
        df = await upstox_client.get_daily_candles(instrument_key, lookback_days=min_calendar_days)

    if df.empty or len(df) <= lookback_bars:
        yf_period = (
            "3mo"
            if min_calendar_days <= 85
            else ("6mo" if min_calendar_days <= 175 else ("1y" if min_calendar_days <= 350 else "2y"))
        )
        yf_ticker = "^NSEI" if sym in _INDEX_SYMBOLS else f"{sym}.NS"
        df = await asyncio.to_thread(_fetch_yfinance_sync, yf_ticker, yf_period)

    if df is None or df.empty or len(df) <= lookback_bars:
        del df
        return None

    close_series = _extract_slim_close(df, keep_bars)
    del df
    return close_series


async def compute_equal_weight_sector_nav(sector_name: str, lookback_bars: int = 63) -> Dict[str, Any]:
    """
    Implements Video 2 (Wagner & Pedicelli Equal-Weighted Sector NAV):
    Normalizes each constituent to 100 on the start date and averages equally to remove market-cap skew.
    Uses bounded concurrency (Semaphore(4)), minimal lookback windows, Close-only arrays, and explicit GC.
    """
    cache_key = f"sector_nav:{sector_name}:{lookback_bars}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    symbols = NSE_SECTOR_BASKETS.get(sector_name, [])
    if not symbols:
        return {}

    sem = asyncio.Semaphore(SECTOR_FETCH_CONCURRENCY)

    async def _safe_fetch(s: str) -> Tuple[str, Optional[pd.Series]]:
        async with sem:
            try:
                series = await _fetch_sector_close_series(s, lookback_bars)
                return s, series
            except Exception:
                return s, None

    results = await asyncio.gather(*[_safe_fetch(s) for s in symbols])
    close_map: Dict[str, pd.Series] = {
        sym: series for sym, series in results if series is not None and len(series) > lookback_bars
    }
    del results

    if len(close_map) < 3:
        close_map.clear()
        gc.collect()
        return {}

    aligned = pd.DataFrame(close_map).dropna(how="any").tail(lookback_bars + 1)
    close_map.clear()
    if len(aligned) < 20:
        del aligned
        gc.collect()
        return {}

    normalized = (aligned / aligned.iloc[0]) * 100.0
    del aligned
    equal_weight_nav = normalized.mean(axis=1)
    nav_return_pct = round(float(equal_weight_nav.iloc[-1] - 100.0), 2)

    constituent_returns: Dict[str, float] = {}
    vs_nav_alpha: Dict[str, float] = {}
    for col in normalized.columns:
        ret = round(float(normalized[col].iloc[-1] - 100.0), 2)
        constituent_returns[col] = ret
        vs_nav_alpha[col] = round(ret - nav_return_pct, 2)

    del normalized, equal_weight_nav
    ranked_leaders = sorted(vs_nav_alpha.items(), key=lambda x: x[1], reverse=True)

    payload = {
        "sector": sector_name,
        "lookback_bars": lookback_bars,
        "constituents_used": len(constituent_returns),
        "equal_weight_nav_return_pct": nav_return_pct,
        "constituent_returns_pct": constituent_returns,
        "vs_nav_alpha_pct": vs_nav_alpha,
        "top_leaders": [{"symbol": k, "alpha_vs_nav_pct": v} for k, v in ranked_leaders[:4]],
    }
    _cache_set(cache_key, payload, ttl=SECTOR_SCAN_CACHE_TTL_SECONDS)
    gc.collect()
    return payload


async def scan_all_sectors_equal_weight(lookback_bars: int = 63) -> List[Dict[str, Any]]:
    """
    Sequentially scans all 8 NSE sector baskets (1 sector at a time, max 4 concurrent tickers per sector)
    with explicit GC per sector and a 30-minute compact JSON cache so Render 512MB RAM stays low.
    """
    cache_key = f"sector_scan_all:{lookback_bars}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    results: List[Dict[str, Any]] = []
    for sec in NSE_SECTOR_BASKETS:
        res = await compute_equal_weight_sector_nav(sec, lookback_bars=lookback_bars)
        if res:
            results.append(res)
        gc.collect()

    ranked = sorted(results, key=lambda x: x["equal_weight_nav_return_pct"], reverse=True)
    _cache_set(cache_key, ranked, ttl=SECTOR_SCAN_CACHE_TTL_SECONDS)
    return ranked
