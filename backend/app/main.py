import asyncio
from contextlib import asynccontextmanager
import logging
import re
from typing import Any, Dict, List, Optional
from app.database import (
    delete_trade_plan,
    get_db_backend_name,
    get_journal_entries,
    init_db,
    save_analysis_log,
    save_trade_plan,
)
from app.services.ml_regime import ml_regime_model
from app.services.rag_engine import rag_engine

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.models import (
    AnalyzeRequest,
    AnalyzeResponse,
    ChatRequest,
    DispatchRequest,
)
from app.playbook import NSE_SECTOR_BASKETS, SYMBOL_TO_SECTOR
from app.services.llm_router import answer_general_strategy_chat, generate_grounded_analysis
from app.services.market_data import (
    compute_equal_weight_sector_nav,
    fetch_daily_ohlcv,
    fetch_fundamentals_waterfall,
    fetch_news_waterfall,
)
from app.services.notifier import dispatch_trade_plan
from app.services.nse_mcp import nse_mcp_client
from app.services.quant_engine import run_full_quant_pipeline
from app.services.upstox_client import upstox_client

logging.basicConfig(level=logging.INFO)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Deterministic 5-Gate Swing Trading & Equity Co-Pilot Backend (NSE MCP + Upstox V3 + Gemini/Groq)",
    lifespan=lifespan,
)

# CORS configured for local Vite dev, custom production URL, and Cloudflare Pages (*.pages.dev)
_cors_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
if settings.frontend_url.strip():
    _cors_origins.extend(
        [u.strip().rstrip("/") for u in settings.frontend_url.split(",") if u.strip()]
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=r"https://.*\.pages\.dev",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Common English/finance words to ignore when extracting tickers from free-form chat
_STOPWORDS = {
    "AI", "IN", "ON", "AT", "TO", "OF", "IS", "IT", "OR", "AS", "BY", "BE", "IF", "MY", "FOR",
    "AND", "THE", "BUY", "SELL", "HOLD", "RSI", "EMA", "SMA", "ATR", "NAV", "NSE", "BSE", "SIP",
    "SWING", "TRADE", "STOCK", "CHART", "PRICE", "RISK", "STOP", "LOSS", "NIFTY", "WHAT", "HOW",
    "WHY", "CAN", "SHOULD", "WITH", "FROM", "THIS", "THAT", "GOOD", "BEST", "STAGE", "CHECK",
}

_COMMON_ALIASES = {
    "RELIANCE": "RELIANCE",
    "TATA MOTORS": "TATAMOTORS",
    "TATA STEEL": "TATASTEEL",
    "BAJAJ FINANCE": "BAJFINANCE",
    "HDFC BANK": "HDFCBANK",
    "HDFC": "HDFCBANK",
    "ICICI BANK": "ICICIBANK",
    "ICICI": "ICICIBANK",
    "STATE BANK": "SBIN",
    "SBI": "SBIN",
    "KOTAK": "KOTAKBANK",
    "AXIS": "AXISBANK",
    "INFOSYS": "INFY",
    "SUN PHARMA": "SUNPHARMA",
    "TVS MOTOR": "TVSMOTOR",
    "SUZLON": "SUZLON",
    "NALCO": "NATIONALUM",
}


async def _extract_symbol_from_text(text: str) -> Optional[str]:
    upper = text.upper()
    if re.search(r"\bNIFTY\s*50\b|\bNIFTY50\b|\bNIFTY\b", upper):
        return "NIFTY50"
    for alias, ticker in _COMMON_ALIASES.items():
        if alias in upper:
            return ticker
    for known in SYMBOL_TO_SECTOR:
        if re.search(rf"\b{re.escape(known)}\b", upper):
            return known
    explicit = re.findall(r"\$([A-Z0-9&-]{2,15})", upper)
    if explicit:
        return explicit[0]

    # Case-insensitive lookup against Upstox's NSE equity instrument map
    await upstox_client._ensure_instrument_map()
    words = re.findall(r"\b[A-Za-z][A-Za-z0-9&-]{2,14}\b", text)
    for w in words:
        cand = w.upper()
        if cand not in _STOPWORDS and cand in upstox_client._instrument_map:
            return cand

    # Fallback: explicit ALL-CAPS token
    for tok in re.findall(r"\b[A-Z][A-Z0-9&-]{2,14}\b", text):
        if tok not in _STOPWORDS:
            return tok
    return None


@app.post("/api/chat")
async def chat_copilot(req: ChatRequest) -> Dict[str, Any]:
    """Unified chat endpoint: routes Nifty index, NSE equities, and playbook theory cleanly."""
    symbol = await _extract_symbol_from_text(req.message)

    # Dedicated live index snapshot path (e.g., "what is today nifty 50 price now?")
    if symbol == "NIFTY50":
        nifty_df, source, _, _ = await fetch_daily_ohlcv("NIFTY50")
        last_close = round(float(nifty_df["Close"].iloc[-1]), 2)
        prev_close = round(float(nifty_df["Close"].iloc[-2]), 2)
        chg = round(last_close - prev_close, 2)
        chg_pct = round((chg / prev_close) * 100.0, 2) if prev_close else 0.0
        ret_55d = round(((last_close / float(nifty_df["Close"].iloc[-56])) - 1.0) * 100.0, 2) if len(nifty_df) > 56 else 0.0
        sma50 = round(float(nifty_df["Close"].rolling(50).mean().iloc[-1]), 2)
        sma200 = round(float(nifty_df["Close"].rolling(200).mean().iloc[-1]), 2)
        as_of = nifty_df.index[-1].strftime("%Y-%m-%d")
        regime = "BULLISH" if ret_55d > 3.0 else ("BEARISH" if ret_55d < -3.0 else "SIDEWAYS")
        summary = (
            f"**NIFTY 50 Live Market Snapshot** *(As of {as_of} via `{source}`)*\n\n"
            f"- **Latest Close / Level:** `₹{last_close:,.2f}` (`{chg:+.2f}` / `{chg_pct:+.2f}%` vs prev close)\n"
            f"- **55-Day Trend & Regime:** `{regime}` (`{ret_55d:+.2f}%` over 55 sessions)\n"
            f"- **Key Moving Averages:** 50 SMA `₹{sma50:,.2f}` | 200 SMA `₹{sma200:,.2f}`\n"
            f"- **Swing Context (Video 3 & 5):** Use absolute (time-series) momentum for Nifty 50; look for NSE stocks beating Nifty's `{ret_55d:+.2f}%` 55D return."
        )
        return {
            "mode": "index_snapshot",
            "ai_narrative": summary,
            "llm_provider": f"deterministic_live:{source}",
            "citations": ["In The Money by Zerodha — Ep. 42 (Absolute vs Relative Momentum)"],
            "analysis": None,
        }

    if symbol:
        analyze_req = AnalyzeRequest(
            symbol=symbol,
            capital_inr=req.capital_inr,
            risk_pct=req.risk_pct,
            persona=req.persona,
            enable_3h_heikin_ashi=req.enable_3h_heikin_ashi,
            user_question=req.message,
        )
        result = await analyze_stock(analyze_req)
        return {"mode": "stock_analysis", **result.model_dump()}

    reply, provider, citations = await answer_general_strategy_chat(req.message, req.persona)
    return {
        "mode": "strategy_qa",
        "ai_narrative": reply,
        "llm_provider": provider,
        "citations": citations,
        "analysis": None,
    }


@app.get("/api/health")
async def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "integrations": {
            "gemini_configured": bool(settings.gemini_api_key.strip()),
            "groq_configured": bool(settings.groq_api_key.strip()),
            "upstox_analytics_configured": upstox_client.is_configured,
            "nse_mcp_endpoints": [settings.nse_mcp_bhavcopy_url, settings.nse_mcp_cmmkt_url],
            "telegram_configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
            "n8n_webhook_url": settings.n8n_webhook_url,
            "database_backend": get_db_backend_name(),
        },
    }


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_stock(req: AnalyzeRequest) -> AnalyzeResponse:
    symbol = req.symbol.upper().strip().replace(".NS", "")
    try:
        (stock_df, data_source, instrument_key, isin), (nifty_df, _, _, _) = await asyncio.gather(
            fetch_daily_ohlcv(symbol),
            fetch_daily_ohlcv("NIFTY50"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Market data error: {exc}")

    # Concurrent enrichment: Sector NAV, Fundamentals, News, NSE MCP, optional 3H candles
    sector_name = SYMBOL_TO_SECTOR.get(symbol)
    tasks: List[Any] = [
        compute_equal_weight_sector_nav(sector_name) if (req.include_sector_nav and sector_name) else asyncio.sleep(0, result=None),
        fetch_fundamentals_waterfall(symbol, isin),
        fetch_news_waterfall(symbol, instrument_key, limit=5),
        nse_mcp_client.get_market_context(symbol),
        upstox_client.get_3h_candles(instrument_key) if (req.enable_3h_heikin_ashi and instrument_key) else asyncio.sleep(0, result=None),
    ]
    sector_nav, fundamentals, news, mcp_ctx, df_3h = await asyncio.gather(*tasks)

    try:
        payload = run_full_quant_pipeline(
            symbol=symbol,
            stock_df=stock_df,
            nifty_df=nifty_df,
            data_source=data_source,
            capital_inr=req.capital_inr,
            risk_pct=req.risk_pct,
            persona=req.persona,
            sector_nav=sector_nav,
            df_3h=df_3h,
            fundamentals=fundamentals,
            recent_news=news,
            nse_mcp_context=mcp_ctx,
        )
        payload.ml_prediction = ml_regime_model.predict_latest(stock_df, nifty_df)

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    narrative, provider, citations = await generate_grounded_analysis(
        payload=payload,
        persona=req.persona,
        user_question=req.user_question,
    )

    save_analysis_log(payload=payload, persona=req.persona.value, llm_provider=provider)

    return AnalyzeResponse(
        analysis=payload,
        ai_narrative=narrative,
        llm_provider=provider,
        citations=citations,
    )


@app.get("/api/sectors/scan")
async def scan_equal_weight_sectors(lookback_bars: int = 63) -> Dict[str, Any]:
    """Ranks NSE sectors using Equal-Weighted NAV (Video 2 — Wagner & Pedicelli)."""
    tasks = [compute_equal_weight_sector_nav(sec, lookback_bars=lookback_bars) for sec in NSE_SECTOR_BASKETS]
    results = await asyncio.gather(*tasks)
    valid = [r for r in results if r]
    ranked = sorted(valid, key=lambda x: x["equal_weight_nav_return_pct"], reverse=True)
    return {"lookback_bars": lookback_bars, "sectors_ranked": ranked}


@app.post("/api/dispatch")
async def dispatch_verified_plan(req: DispatchRequest) -> Dict[str, Any]:
    res = await dispatch_trade_plan(req)
    if res.get("status") != "blocked":
        res["plan_id"] = save_trade_plan(req, res)
    return res


@app.get("/api/journal")
async def get_journal(limit: int = 30) -> Dict[str, Any]:
    return get_journal_entries(limit=limit)


@app.delete("/api/journal/{plan_id}")
async def remove_journal_plan(plan_id: int) -> Dict[str, Any]:
    if not delete_trade_plan(plan_id):
        raise HTTPException(status_code=404, detail=f"Trade plan {plan_id} not found")
    return {"status": "deleted", "plan_id": plan_id}


@app.get("/api/ml/status")
async def ml_and_rag_status() -> Dict[str, Any]:
    return {
        "ml_model": ml_regime_model.metrics or {"trained": False},
        "rag_store": rag_engine.status(),
    }