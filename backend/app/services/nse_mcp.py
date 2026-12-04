"""
Official NSE Streamable-HTTP MCP Client (JSON-RPC 2.0, zero-auth).
Endpoints:
  - bhavcopy: https://mcp.nseindia.in/bhavcopy/cm/mcp
  - cmmkt:    https://mcp.nseindia.in/cmmkt/mcp
"""

import json
import logging
from typing import Any, Dict, Optional
import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class NSEMCPClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._sessions: Dict[str, str] = {}
        self._req_id: int = 0

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def _endpoint(self, server: str) -> str:
        if server == "cmmkt":
            return self.settings.nse_mcp_cmmkt_url
        return self.settings.nse_mcp_bhavcopy_url

    @staticmethod
    def _parse_mcp_response(resp: httpx.Response) -> Dict[str, Any]:
        """Handles both plain JSON and SSE-framed (text/event-stream) MCP responses."""
        content_type = resp.headers.get("content-type", "").lower()
        body = resp.text.strip()
        if not body:
            return {}

        if "text/event-stream" in content_type or body.startswith("event:") or body.startswith("data:"):
            last_json: Dict[str, Any] = {}
            for line in body.splitlines():
                line = line.strip()
                if line.startswith("data:"):
                    raw = line[5:].strip()
                    if raw and raw != "[DONE]":
                        try:
                            last_json = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
            return last_json

        return resp.json()

    async def _initialize_session(self, client: httpx.AsyncClient, server: str) -> Optional[str]:
        url = self._endpoint(server)
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        init_payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "virabha-ai", "version": "1.0.0"},
            },
        }
        resp = await client.post(url, headers=headers, json=init_payload)
        resp.raise_for_status()
        session_id = resp.headers.get("mcp-session-id") or resp.headers.get("Mcp-Session-Id")
        if session_id:
            self._sessions[server] = session_id
            notif_headers = {**headers, "Mcp-Session-Id": session_id}
            await client.post(
                url,
                headers=notif_headers,
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            )
        return session_id

    async def call_tool(self, server: str, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Executes a tool on NSE's official MCP server with automatic session handshake."""
        url = self._endpoint(server)
        arguments = arguments or {}

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                session_id = self._sessions.get(server)
                if not session_id:
                    session_id = await self._initialize_session(client, server)

                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                }
                if session_id:
                    headers["Mcp-Session-Id"] = session_id

                payload = {
                    "jsonrpc": "2.0",
                    "id": self._next_id(),
                    "method": "tools/call",
                    "params": {"name": tool_name, "arguments": arguments},
                }

                resp = await client.post(url, headers=headers, json=payload)

                # Retry once if session expired
                if resp.status_code in (400, 401, 404):
                    self._sessions.pop(server, None)
                    session_id = await self._initialize_session(client, server)
                    if session_id:
                        headers["Mcp-Session-Id"] = session_id
                    resp = await client.post(url, headers=headers, json=payload)

                resp.raise_for_status()
                parsed = self._parse_mcp_response(resp)
                content = parsed.get("result", {}).get("content", [])
                if content and isinstance(content, list) and "text" in content[0]:
                    text_val = content[0]["text"]
                    try:
                        return json.loads(text_val)
                    except json.JSONDecodeError:
                        return {"raw_text": text_val}
                return parsed.get("result", parsed)
        except Exception as exc:
            logger.warning("NSE MCP call failed (%s/%s): %s", server, tool_name, exc)
            return {"error": str(exc)}

    async def get_market_context(self, symbol: str) -> Dict[str, Any]:
        """Fetches NSE market mood/breadth + corporate actions cross-check for a symbol."""
        mood = await self.call_tool("bhavcopy", "get_market_mood", {})
        corp_actions = await self.call_tool("bhavcopy", "get_corporate_actions", {"symbol": symbol.upper()})
        return {
            "market_mood": mood if "error" not in mood else None,
            "corporate_actions": corp_actions if "error" not in corp_actions else None,
            "mcp_connected": ("error" not in mood) or ("error" not in corp_actions),
        }


nse_mcp_client = NSEMCPClient()