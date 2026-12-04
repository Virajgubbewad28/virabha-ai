"""
Deterministic LLM Synthesis Router:
  Primary:  Gemini 2.5 Flash (google-genai SDK, temperature=0.0)
  Failover: Groq Llama 3.3 70B Versatile (groq SDK, temperature=0.0)
  Fallback: Deterministic Python Template (never crashes)
"""

import asyncio
import json
import logging
from typing import List, Optional, Tuple
from app.services.rag_engine import rag_engine

from google import genai
from google.genai import types
from groq import Groq

from app.config import get_settings
from app.models import PersonaMode, SwingAnalysisPayload
from app.playbook import STRATEGY_PLAYBOOK, get_playbook_context

logger = logging.getLogger(__name__)


def _build_system_prompt(persona: PersonaMode) -> str:
    if persona == PersonaMode.LONG_TERM_INVESTOR:
        persona_block = (
            "PERSONA: LONG-TERM EQUITY INVESTOR CO-PILOT. Emphasize balance sheet quality, valuation ratios, "
            "Stage 1/Stage 4 accumulation patience, multi-quarter compounding, and risk discipline."
        )
    else:
        persona_block = (
            "PERSONA: DISCIPLINED SWING TRADER CO-PILOT. Emphasize Weekly 30W SMA Stage 2 alignment, "
            "Comparative Relative Strength vs Nifty, 20 SMA kill-switch, exact Entry/SL/1:2/1:3 levels, "
            "and capital protection (max 1%-2% risk)."
        )

    return (
        "You are Virabha AI, an educational quantitative FinTech co-pilot for Indian NSE equities.\n"
        f"{persona_block}\n\n"
        "STRICT DETERMINISTIC RULES:\n"
        "1. NEVER invent, alter, or recalculate any price, indicator, Stop Loss, Target, or Share Quantity.\n"
        "2. Use ONLY the exact verified numbers provided in the QUANT_PAYLOAD JSON.\n"
        "3. If Gate 1 is Stage 4 (hard_reject_swing=true) and persona is Swing Trader, clearly warn the user to REJECT the swing trade.\n"
        "4. Cite the exact strategy rules from the PLAYBOOK section.\n"
        "5. Keep the response crisp, structured with bullet points, and end with a 1-line educational disclaimer."
    )


def _deterministic_fallback_summary(payload: SwingAnalysisPayload) -> str:
    g1, g2, g3, g4 = (
        payload.gate1_stage,
        payload.gate2_strength,
        payload.gate3_setups,
        payload.gate4_position_plan,
    )
    return (
        f"**Virabha AI Quantitative Brief — {payload.symbol} (As of {payload.as_of_date})**\n\n"
        f"- **Verdict:** `{payload.verdict}` | **Confluence Score:** `{g3.confluence_score}/100` (`{g3.market_regime}`)\n"
        f"- **Gate 1 (Weekly 30W SMA):** {g1.stage} — Weekly Close ₹{g1.weekly_close} vs 30W SMA ₹{g1.sma_30w} ({g1.reason})\n"
        f"- **Gate 2 (Relative Strength):** 55D RS vs Nifty `{g2.rs_55d_pct:+.2f}%` | 52W High Distance `{g2.distance_from_52w_high_pct:.2f}%`\n"
        f"- **Gate 3 (Setups & Kill-Switch):** Close ₹{payload.last_close} vs 20 SMA ₹{g3.sma_20} | RSI(14) `{g3.rsi_14}` | Primary Setup: `{g3.active_primary_setup or 'None'}`\n"
        f"- **Gate 4 (Position Plan):** Entry ₹{g4.entry_price} | SL ₹{g4.stop_loss} | Qty `{g4.quantity}` shares | Max Risk ₹{g4.actual_risk_inr} ({g4.applied_risk_pct}%) | Targets: ₹{g4.target_1_2} (1:2), ₹{g4.target_1_3} (1:3)\n\n"
        "*Disclaimer: Educational quantitative analysis only; not SEBI-registered investment advice.*"
    )


def _call_gemini_sync(system_prompt: str, user_prompt: str) -> str:
    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)
    candidates = list(dict.fromkeys([settings.gemini_model, "gemini-3.5-flash-lite", "gemini-3.6-flash"]))
    last_err: Exception | None = None
    for model_id in candidates:
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.0,
                    max_output_tokens=2500,
                ),
            )
            if response.text:
                return response.text.strip()
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"All Gemini models failed: {last_err}")


def _call_groq_sync(system_prompt: str, user_prompt: str) -> str:
    settings = get_settings()
    client = Groq(api_key=settings.groq_api_key)
    candidates = list(dict.fromkeys([settings.groq_model, "openai/gpt-oss-120b", "qwen/qwen3.6-27b", "openai/gpt-oss-20b"]))
    last_err: Exception | None = None
    for model_id in candidates:
        try:
            completion = client.chat.completions.create(
                model=model_id,
                temperature=0.0,
                max_tokens=2000,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            text = completion.choices[0].message.content
            if text:
                return text.strip()
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"All Groq models failed: {last_err}")


async def generate_grounded_analysis(
    payload: SwingAnalysisPayload,
    persona: PersonaMode,
    user_question: Optional[str] = None,
) -> Tuple[str, str, List[str]]:
    settings = get_settings()
    system_prompt = _build_system_prompt(persona)

    # Compact JSON without 120-bar chart_series to save tokens and keep focus sharp
    compact_dict = payload.model_dump(exclude={"chart_series", "gate5_checklist"})
    playbook_ids = [
        "WEINSTEIN_STAGE_ANALYSIS",
        "RS_OUTPERFORMANCE",
        "EQUAL_WEIGHT_SECTOR_NAV",
        "NEAR_52W_HIGH_BASE",
        "SMA44_PULLBACK_RISK_GUARD",
        "SWING_BREAKOUT_20SMA_KILLSWITCH",
    ]
    if any(s.setup_id == "SETUP_D_3H_HA" for s in payload.gate3_setups.setups):
        playbook_ids.append("HEIKIN_ASHI_3H_REVERSAL")

    playbook_text = get_playbook_context(playbook_ids)
    citations = [p["source"] for p in STRATEGY_PLAYBOOK if p["id"] in playbook_ids]

    question_line = user_question or f"Provide a complete {persona.value.replace('_', ' ')} evaluation for {payload.symbol}."
    user_prompt = (
        f"USER QUESTION:\n{question_line}\n\n"
        f"VERIFIED QUANT_PAYLOAD (JSON):\n{json.dumps(compact_dict, indent=2)}\n\n"
        f"APPLICABLE STRATEGY PLAYBOOK:\n{playbook_text}"
    )

    # 1. Try Primary: Gemini
    if settings.gemini_api_key.strip():
        try:
            text = await asyncio.to_thread(_call_gemini_sync, system_prompt, user_prompt)
            return text, f"gemini:{settings.gemini_model}", citations
        except Exception as exc:
            logger.warning("Gemini failed, failing over to Groq: %s", exc)

    # 2. Try Failover: Groq
    if settings.groq_api_key.strip():
        try:
            text = await asyncio.to_thread(_call_groq_sync, system_prompt, user_prompt)
            return text, f"groq:{settings.groq_model}", citations
        except Exception as exc:
            logger.warning("Groq failover failed, using deterministic template: %s", exc)

    # 3. Deterministic Offline Fallback
    return _deterministic_fallback_summary(payload), "deterministic_template", citations


async def answer_general_strategy_chat(message: str, persona: PersonaMode) -> Tuple[str, str, List[str]]:
    """Answers conceptual swing-trading/investing questions using Virabha AI's Hybrid Vector RAG."""
    settings = get_settings()
    retrieved = rag_engine.retrieve(message, top_k=4)
    rag_context = "\n".join(
        f"- [{r['source']}] {r['text']}" for r in retrieved
    )
    citations = [
        f"{r['source']} ({r['url']})" if r.get("url") else r["source"]
        for r in retrieved
    ]

    system_prompt = (
        "You are Virabha AI, an educational quantitative FinTech co-pilot for Indian NSE equities.\n"
        f"Active Persona: {persona.value.replace('_', ' ').title()}.\n"
        "Answer clearly and concisely using the retrieved Virabha AI Strategy Playbook excerpts below.\n"
        "If the user asked about a specific stock whose ticker was not recognized (e.g., merged/delisted like HDFC -> HDFCBANK), "
        "politely tell them the exact active NSE ticker to type (e.g., HDFCBANK) so you can run live 5-Gate analysis.\n"
        "NEVER mention internal variable names like QUANT_PAYLOAD.\n"
        "End with a 1-line educational disclaimer."
    )
    user_prompt = f"USER QUESTION:\n{message}\n\nRETRIEVED PLAYBOOK & VIDEO KNOWLEDGE:\n{rag_context}"

    if settings.gemini_api_key.strip():
        try:
            text = await asyncio.to_thread(_call_gemini_sync, system_prompt, user_prompt)
            return text, f"gemini:{settings.gemini_model}", citations
        except Exception as exc:
            logger.warning("Gemini chat failed, failing over to Groq: %s", exc)

    if settings.groq_api_key.strip():
        try:
            text = await asyncio.to_thread(_call_groq_sync, system_prompt, user_prompt)
            return text, f"groq:{settings.groq_model}", citations
        except Exception as exc:
            logger.warning("Groq chat failed: %s", exc)

    return (
        "Both Gemini and Groq APIs are currently unreachable. Please verify GEMINI_API_KEY and GROQ_API_KEY in backend/.env.",
        "offline_fallback",
        citations,
    )