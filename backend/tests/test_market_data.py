import asyncio
import math
import time

import pytest

from app.services import market_data


@pytest.fixture(autouse=True)
def clear_market_cache():
    market_data._CACHE.clear()
    yield
    market_data._CACHE.clear()


def test_fundamentals_backfill_normalization_and_cache(monkeypatch):
    calls = {"upstox": 0, "yf": 0}

    async def fake_upstox_fundamentals(isin):
        calls["upstox"] += 1
        return {
            "key_ratios": [
                {
                    "pe_ratio": "18.85",
                    "market_cap": 13366624000000.0,  # Raw INR -> 1336662.4 Cr
                    "roe": float("nan"),  # Missing / NaN -> backfilled by yfinance
                    "debt_to_equity": float("inf"),
                }
            ],
            "profile": {"company_name": "HDFC Bank Ltd", "sector": "Financial Services"},
        }

    def fake_yf_fundamentals(ticker):
        calls["yf"] += 1
        return {
            "source": "yfinance",
            "roe_pct": 11.2,
            "debt_to_equity": 0.85,
        }

    monkeypatch.setattr(market_data.upstox_client, "get_fundamentals", fake_upstox_fundamentals)
    monkeypatch.setattr(market_data, "_fetch_yfinance_fundamentals_sync", fake_yf_fundamentals)

    res1 = asyncio.run(market_data.fetch_fundamentals_waterfall("HDFCBANK", "INE040A01034"))
    assert res1["source"] == "upstox+yfinance"
    assert res1["pe_ratio"] == 18.85
    assert res1["market_cap_cr"] == 1336662.4
    assert res1["roe_pct"] == 11.2
    assert res1["debt_to_equity"] == 0.85
    assert not any(isinstance(v, float) and (math.isnan(v) or math.isinf(v)) for v in res1.values())

    # Second call should serve from 60-minute TTL cache
    res2 = asyncio.run(market_data.fetch_fundamentals_waterfall("HDFCBANK", "INE040A01034"))
    assert res2 == res1
    assert calls["upstox"] == 1
    assert calls["yf"] == 1


def test_fundamentals_yfinance_timeout(monkeypatch):
    async def fake_upstox_empty(isin):
        return {}

    def slow_yf(ticker):
        time.sleep(0.3)
        return {"market_cap_cr": 100.0}

    monkeypatch.setattr(market_data.upstox_client, "get_fundamentals", fake_upstox_empty)
    monkeypatch.setattr(market_data, "_fetch_yfinance_fundamentals_sync", slow_yf)
    monkeypatch.setattr(market_data, "YFINANCE_ENRICHMENT_TIMEOUT_SECONDS", 0.05)

    res = asyncio.run(market_data.fetch_fundamentals_waterfall("TCS", "INE467B01029"))
    assert res["source"] == "unavailable"
    assert res["pe_ratio"] is None


def test_yfinance_fast_info_fallback_on_429(monkeypatch):
    class BrokenInfoTicker:
        fast_info = {"marketCap": 250000000000.0}  # 25,000 Cr

        @property
        def info(self):
            raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(market_data.yf, "Ticker", lambda _t: BrokenInfoTicker())
    yf_partial = market_data._fetch_yfinance_fundamentals_sync("XYZ.NS")
    assert yf_partial["market_cap_cr"] == 25000.0
    assert yf_partial["pe_ratio"] is None


def test_news_waterfall_yfinance_nested_fallback(monkeypatch):
    async def fake_upstox_news(ikey, limit=5):
        return []

    class NestedNewsTicker:
        news = [
            {
                "id": "n1",
                "content": {
                    "title": "Infosys wins cloud modernization mandate",
                    "pubDate": "2026-12-04T06:15:00Z",
                    "provider": {"displayName": "Reuters"},
                    "canonicalUrl": {"url": "https://example.com/infy"},
                },
            }
        ]

    monkeypatch.setattr(market_data.upstox_client, "get_news", fake_upstox_news)
    monkeypatch.setattr(market_data.yf, "Ticker", lambda _t: NestedNewsTicker())

    items = asyncio.run(market_data.fetch_news_waterfall("INFY", "NSE_EQ|INE009A01021", limit=5))
    assert len(items) == 1
    assert items[0]["title"] == "Infosys wins cloud modernization mandate"
    assert items[0]["source"] == "Reuters"
    assert items[0]["published_at"] == "2026-12-04T06:15:00Z"
    assert items[0]["url"] == "https://example.com/infy"


def test_news_waterfall_google_rss_fallback_and_cache(monkeypatch):
    async def fake_upstox_news(ikey, limit=5):
        return []

    def empty_yf_news(ticker, limit=5):
        return []

    sample_rss = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <item>
          <title>Reliance Industries expands green energy capacity - Economic Times</title>
          <link>https://example.com/news/1</link>
          <pubDate>Thu, 04 Dec 2026 09:30:00 GMT</pubDate>
          <source url="https://economictimes.indiatimes.com">Economic Times</source>
        </item>
        <item>
          <title>Nifty 50 heavyweight Reliance sees strong institutional volume - Mint</title>
          <link>https://example.com/news/2</link>
          <pubDate>Wed, 03 Dec 2026 08:00:00 GMT</pubDate>
          <source url="https://livemint.com">Mint</source>
        </item>
      </channel>
    </rss>"""

    rss_calls = {"count": 0}

    class FakeResponse:
        text = sample_rss

        def raise_for_status(self):
            return None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            rss_calls["count"] += 1
            return FakeResponse()

    monkeypatch.setattr(market_data.upstox_client, "get_news", fake_upstox_news)
    monkeypatch.setattr(market_data, "_fetch_yfinance_news_sync", empty_yf_news)
    monkeypatch.setattr(market_data.httpx, "AsyncClient", FakeAsyncClient)

    items1 = asyncio.run(market_data.fetch_news_waterfall("RELIANCE", "NSE_EQ|INE002A01018", limit=5))
    assert len(items1) == 2
    assert items1[0]["title"] == "Reliance Industries expands green energy capacity"
    assert items1[0]["source"] == "Economic Times"
    assert items1[0]["published_at"].startswith("2026-12-04")
    assert items1[0]["url"] == "https://example.com/news/1"

    # Cached for 30 minutes
    items2 = asyncio.run(market_data.fetch_news_waterfall("RELIANCE", "NSE_EQ|INE002A01018", limit=5))
    assert items2 == items1
    assert rss_calls["count"] == 1


def test_cache_eviction_caps_at_32_entries():
    for idx in range(40):
        market_data._cache_set(f"k:{idx}", idx, ttl=600)

    assert len(market_data._CACHE) == market_data.MAX_CACHE_ENTRIES == 32
    assert "k:0" not in market_data._CACHE
    assert "k:7" not in market_data._CACHE
    assert "k:8" in market_data._CACHE
    assert "k:39" in market_data._CACHE


def test_sector_scan_bounded_concurrency_minimal_lookback_and_cache(monkeypatch):
    import numpy as np
    import pandas as pd

    in_flight = 0
    max_in_flight = 0
    lookbacks_requested = []
    dates = pd.date_range("2026-06-01", periods=80, freq="B")

    async def fake_resolve(_sym):
        return "NSE_EQ|TEST", None

    async def fake_get_daily_candles(_ikey, lookback_days=750):
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        lookbacks_requested.append(lookback_days)
        await asyncio.sleep(0.01)
        in_flight -= 1
        vals = np.linspace(100.0, 112.0, len(dates))
        return pd.DataFrame(
            {"Open": vals, "High": vals, "Low": vals, "Close": vals, "Volume": 1000.0},
            index=dates,
        )

    monkeypatch.setattr(market_data.upstox_client, "resolve_symbol", fake_resolve)
    monkeypatch.setattr(market_data.upstox_client, "get_daily_candles", fake_get_daily_candles)
    monkeypatch.setattr(market_data.upstox_client.settings, "upstox_analytics_token", "test-token")

    ranked1 = asyncio.run(market_data.scan_all_sectors_equal_weight(lookback_bars=63))
    assert len(ranked1) > 0
    assert max_in_flight <= market_data.SECTOR_FETCH_CONCURRENCY == 4
    assert all(days < 200 for days in lookbacks_requested)

    calls_after_first = len(lookbacks_requested)
    ranked2 = asyncio.run(market_data.scan_all_sectors_equal_weight(lookback_bars=63))
    assert ranked2 == ranked1
    assert len(lookbacks_requested) == calls_after_first


def test_rag_engine_uses_float32_embeddings_without_python_lists():
    import numpy as np
    from app.services.rag_engine import rag_engine

    rag_engine.load(force_reload=True)
    assert len(rag_engine.documents) >= 200
    assert all("embedding" not in doc for doc in rag_engine.documents)
    if rag_engine._dense_matrix is not None:
        assert rag_engine._dense_matrix.dtype == np.float32
