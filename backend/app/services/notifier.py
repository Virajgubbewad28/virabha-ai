"""
Gate 5 Trade Plan Dispatcher:
  - Enforces 6-point Behavioral Checklist (Video 6)
  - Sends formatted alerts directly via Telegram Bot API
  - Fires webhook payload to local n8n instance (Phase 2 Email + Telegram Automation)
"""

import logging
from typing import Any, Dict
import httpx

from app.config import get_settings
from app.models import DispatchRequest

logger = logging.getLogger(__name__)


def format_telegram_message(req: DispatchRequest) -> str:
    return (
        f"🚀 *Virabha AI — Verified Trade Plan*\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"*Symbol:* `{req.symbol.upper()}`\n"
        f"*Mode:* {req.persona.value.replace('_', ' ').title()}\n"
        f"*Verdict:* `{req.verdict}`\n"
        f"*Setup:* {req.setup_name}\n\n"
        f"🎯 *Execution Levels*\n"
        f"• Entry: `₹{req.entry_price}`\n"
        f"• Stop Loss: `₹{req.stop_loss}`\n"
        f"• Target (1:2): `₹{req.target_1_2}`\n"
        f"• Target (1:3): `₹{req.target_1_3}`\n\n"
        f"🛡️ *Risk & Sizing*\n"
        f"• Quantity: `{req.quantity}` shares\n"
        f"• Max Risk: `₹{req.actual_risk_inr}`\n"
        f"• 6-Point Checklist: ✅ ALL CONFIRMED\n\n"
        f"_Educational swing analysis only — not investment advice._"
    )


async def dispatch_trade_plan(req: DispatchRequest) -> Dict[str, Any]:
    settings = get_settings()
    checklist_dict = req.checklist.model_dump()
    if not all(checklist_dict.values()):
        missing = [k for k, v in checklist_dict.items() if not v]
        return {
            "status": "blocked",
            "reason": "All 6 behavioral pre-trade checklist items must be confirmed before dispatch (Video 6).",
            "missing_checks": missing,
        }

    results: Dict[str, Any] = {"status": "dispatched", "telegram": None, "n8n": None}

    async with httpx.AsyncClient(timeout=12.0) as client:
        # 1. Direct Telegram Bot API
        if req.send_telegram:
            if settings.telegram_bot_token and settings.telegram_chat_id:
                tg_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
                try:
                    r = await client.post(
                        tg_url,
                        json={
                            "chat_id": settings.telegram_chat_id,
                            "text": format_telegram_message(req),
                            "parse_mode": "Markdown",
                        },
                    )
                    results["telegram"] = {"ok": r.status_code == 200, "status_code": r.status_code}
                except Exception as exc:
                    results["telegram"] = {"ok": False, "error": str(exc)}
            else:
                results["telegram"] = {"ok": False, "error": "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set"}

        # 2. n8n Webhook (Phase 2 Email + Workflow Automation)
        if req.send_n8n and settings.n8n_webhook_url:
            try:
                r = await client.post(settings.n8n_webhook_url, json=req.model_dump())
                results["n8n"] = {"ok": 200 <= r.status_code < 300, "status_code": r.status_code}
            except Exception as exc:
                results["n8n"] = {"ok": False, "error": f"n8n not running locally yet: {exc}"}

    return results