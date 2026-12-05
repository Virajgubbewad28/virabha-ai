"""
Upstox V3/V2 Read-Only Analytics Client.
Uses the 1-Year Analytics Token (no daily OAuth expiry, no static IP needed for market data/fundamentals/news).
"""

import asyncio
import gzip
import json
import logging
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx
import pandas as pd

from app.config import get_settings

logger = logging.getLogger(__name__)

UPSTOX_INSTRUMENTS_GZ_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
NIFTY50_INSTRUMENT_KEY = "NSE_INDEX|Nifty 50"


class UpstoxClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = "https://api.upstox.com"
        self._instrument_map: Dict[str, Dict[str, str]] = {}
        self._map_loaded_at: float = 0.0

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.upstox_analytics_token.strip())

    def _headers(self) -> Dict[str, str]:
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.settings.upstox_analytics_token.strip()}",
        }

    async def _ensure_instrument_map(self) -> None:
        """Downloads & caches NSE equity symbol -> (instrument_key, isin) map for 24h."""
        cache_file = self.settings.cache_dir / "upstox_nse_eq_map.json"

        # Use in-memory cache if fresh (<24h)
        if self._instrument_map and (time.time() - self._map_loaded_at) < 86400:
            return

        # Use disk cache if fresh (<24h)
        if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < 86400:
            try:
                self._instrument_map = json.loads(cache_file.read_text(encoding="utf-8"))
                self._map_loaded_at = time.time()
                return
            except Exception:
                pass

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.get(UPSTOX_INSTRUMENTS_GZ_URL)
                resp.raise_for_status()
                raw_items = json.loads(gzip.decompress(resp.content).decode("utf-8"))

            mapping: Dict[str, Dict[str, str]] = {}
            for item in raw_items:
                if item.get("segment") == "NSE_EQ" and item.get("instrument_type") == "EQ":
                    tsym = str(item.get("trading_symbol", "")).upper().strip()
                    ikey = str(item.get("instrument_key", "")).strip()
                    isin = str(item.get("isin", "")).strip()
                    if tsym and ikey:
                        mapping[tsym] = {"instrument_key": ikey, "isin": isin}

            if mapping:
                self._instrument_map = mapping
                self._map_loaded_at = time.time()
                cache_file.write_text(json.dumps(mapping), encoding="utf-8")
        except Exception as exc:
            logger.warning("Failed to refresh Upstox NSE instrument map: %s", exc)

    async def resolve_symbol(self, symbol: str) -> Tuple[Optional[str], Optional[str]]:
        sym = symbol.upper().strip().replace(".NS", "")
        if sym in ("NIFTY", "NIFTY50", "NIFTY 50", "^NSEI"):
            return NIFTY50_INSTRUMENT_KEY, None

        await self._ensure_instrument_map()
        hit = self._instrument_map.get(sym)
        if hit:
            return hit.get("instrument_key"), hit.get("isin")
        return None, None

    @staticmethod
    def _candles_to_df(candles: List[List[Any]]) -> pd.DataFrame:
        """Converts Upstox [timestamp, open, high, low, close, volume, oi] to ascending DataFrame."""
        if not candles:
            return pd.DataFrame()
        df = pd.DataFrame(candles, columns=["timestamp", "Open", "High", "Low", "Close", "Volume", "OI"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        df = df.set_index("timestamp").sort_index()
        df = df[~df.index.duplicated(keep="last")]
        for col in ("Open", "High", "Low", "Close", "Volume"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
        return df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Open", "High", "Low", "Close"])

    async def get_daily_candles(self, instrument_key: str, lookback_days: int = 750) -> pd.DataFrame:
        """Fetches split-adjusted daily candles via Upstox V3 (URL order: to_date / from_date)."""
        if not self.is_configured:
            return pd.DataFrame()

        to_dt = date.today().isoformat()
        from_dt = (date.today() - timedelta(days=lookback_days)).isoformat()
        encoded_key = quote(instrument_key, safe="")
        url = f"{self.base_url}/v3/historical-candle/{encoded_key}/days/1/{to_dt}/{from_dt}"

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, headers=self._headers())
                resp.raise_for_status()
                candles = resp.json().get("data", {}).get("candles", [])
                return self._candles_to_df(candles)
        except Exception as exc:
            logger.warning("Upstox V3 daily fetch failed for %s: %s", instrument_key, exc)
            return pd.DataFrame()

    async def get_3h_candles(self, instrument_key: str, lookback_days: int = 85) -> pd.DataFrame:
        """Fetches native 3-Hour candles (historical + today's intraday) for Video 10 Heikin Ashi setup."""
        if not self.is_configured:
            return pd.DataFrame()

        to_dt = date.today().isoformat()
        from_dt = (date.today() - timedelta(days=min(lookback_days, 88))).isoformat()
        encoded_key = quote(instrument_key, safe="")
        hist_url = f"{self.base_url}/v3/historical-candle/{encoded_key}/hours/3/{to_dt}/{from_dt}"
        intra_url = f"{self.base_url}/v3/historical-candle/intraday/{encoded_key}/hours/3"

        frames: List[pd.DataFrame] = []
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r_hist = await client.get(hist_url, headers=self._headers())
                if r_hist.status_code == 200:
                    frames.append(self._candles_to_df(r_hist.json().get("data", {}).get("candles", [])))

                r_intra = await client.get(intra_url, headers=self._headers())
                if r_intra.status_code == 200:
                    frames.append(self._candles_to_df(r_intra.json().get("data", {}).get("candles", [])))
        except Exception as exc:
            logger.warning("Upstox V3 3H fetch failed for %s: %s", instrument_key, exc)

        valid = [f for f in frames if not f.empty]
        if not valid:
            return pd.DataFrame()
        merged = pd.concat(valid).sort_index()
        return merged[~merged.index.duplicated(keep="last")]

    async def get_fundamentals(self, isin: Optional[str]) -> Dict[str, Any]:
        """Fetches company key financial ratios + profile concurrently for Investor Mode."""
        if not self.is_configured or not isin:
            return {}

        result: Dict[str, Any] = {}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r_ratios, r_profile = await asyncio.gather(
                    client.get(
                        f"{self.base_url}/v2/fundamentals/{isin}/key-ratios",
                        headers=self._headers(),
                    ),
                    client.get(
                        f"{self.base_url}/v2/fundamentals/{isin}/profile",
                        headers=self._headers(),
                    ),
                    return_exceptions=True,
                )
                if isinstance(r_ratios, httpx.Response) and r_ratios.status_code == 200:
                    result["key_ratios"] = r_ratios.json().get("data", {})
                if isinstance(r_profile, httpx.Response) and r_profile.status_code == 200:
                    result["profile"] = r_profile.json().get("data", {})
        except Exception as exc:
            logger.warning("Upstox fundamentals fetch failed for %s: %s", isin, exc)
        return result

    async def get_news(self, instrument_key: Optional[str], limit: int = 5) -> List[Dict[str, Any]]:
        """Fetches latest 7-day stock news from Upstox News API."""
        if not self.is_configured or not instrument_key:
            return []
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(
                    f"{self.base_url}/v2/news",
                    params={"category": "instrument_keys", "instrument_keys": instrument_key},
                    headers=self._headers(),
                )
                if resp.status_code == 200:
                    items = resp.json().get("data", [])
                    if isinstance(items, list):
                        return items[:limit]
        except Exception as exc:
            logger.warning("Upstox news fetch failed for %s: %s", instrument_key, exc)
        return []


upstox_client = UpstoxClient()