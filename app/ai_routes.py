"""HTTP surface for AI clients: a JSON snapshot and a read-only MCP endpoint.

The MCP endpoint is stateless Streamable HTTP with JSON responses. It is off
unless MCP_PATH_TOKEN is set (32+ URL-safe characters), because ChatGPT's custom
MCP setup offers OAuth or no authentication, not a static API key. The token is
part of the URL, so treat the whole URL as a password.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import re

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.ai_snapshot import EXCHANGES, INTERVAL_SECONDS, MAX_CANDLES, SnapshotService

PROTOCOL_VERSIONS = ("2025-03-26", "2025-06-18", "2025-11-25")
ALLOWED_ORIGINS = ("https://chatgpt.com", "https://chat.openai.com")
MAX_BODY_BYTES = 16_384
_NO_STORE = {"Cache-Control": "no-store"}

TOOL = {
    "name": "get_market_snapshot",
    "title": "Crypto market snapshot",
    "description": (
        "Latest public spot trade and completed candles from one exchange, with timestamps and "
        "freshness. Treat prices as current only if live_verified is true, and report status and errors."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "exchange": {"type": "string", "enum": list(EXCHANGES)},
            "symbol": {"type": "string", "description": "BTCUSDT on binance or bybit; BTC-USD on coinbase."},
            "interval": {"type": "string", "enum": list(INTERVAL_SECONDS), "default": "1h"},
            "candles": {"type": "integer", "minimum": 2, "maximum": MAX_CANDLES, "default": 50},
        },
        "required": ["exchange", "symbol"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": True},
}


def _rpc(request_id, *, result=None, error=None) -> JSONResponse:
    body = {"jsonrpc": "2.0", "id": request_id}
    if error:
        body["error"] = {"code": error[0], "message": error[1]}
    else:
        body["result"] = result
    return JSONResponse(body, headers=_NO_STORE)


class _RedactMcpToken(logging.Filter):
    """Keep the secret path segment out of uvicorn's access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                re.sub(r"/mcp/[^/?\s]+", "/mcp/[redacted]", item) if isinstance(item, str) else item
                for item in record.args
            )
        return True


def _token_ok(candidate: str) -> bool:
    expected = os.getenv("MCP_PATH_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", expected):
        return False
    return hmac.compare_digest(candidate.encode(), expected.encode())


def build_ai_routes(service: SnapshotService) -> list[Route]:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, _RedactMcpToken) for item in access_log.filters):
        access_log.addFilter(_RedactMcpToken())

    async def snapshot(request: Request) -> Response:
        query = request.query_params
        try:
            data = await run_in_threadpool(
                service.snapshot, request.path_params["exchange"], request.path_params["symbol"],
                query.get("interval", "1h"), int(query.get("candles", "50")),
                int(query.get("max_age_seconds", "30")),
            )
        except ValueError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=422, headers=_NO_STORE)
        return JSONResponse(data, status_code=502 if data["status"] == "unavailable" else 200,
                            headers=_NO_STORE)

    async def mcp(request: Request) -> Response:
        if not _token_ok(request.path_params["token"]):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        origin = request.headers.get("origin")
        if origin and origin not in ALLOWED_ORIGINS:
            return JSONResponse({"detail": "Origin not allowed."}, status_code=403)
        if request.method != "POST":
            return Response(status_code=405, headers={"Allow": "POST"})
        body = b""
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY_BYTES:
                return JSONResponse({"detail": "Request too large."}, status_code=413)
        try:
            message = json.loads(body)
        except (ValueError, UnicodeDecodeError, RecursionError):
            return _rpc(None, error=(-32700, "Parse error"))
        if not isinstance(message, dict) or not isinstance(message.get("method"), str):
            return _rpc(None, error=(-32600, "Invalid request"))
        method, request_id = message["method"], message.get("id")
        params = message.get("params") or {}
        if request_id is None:  # notification
            return Response(status_code=202)
        if not isinstance(params, dict):
            return _rpc(request_id, error=(-32602, "Invalid params"))

        if method == "initialize":
            wanted = params.get("protocolVersion")
            return _rpc(request_id, result={
                "protocolVersion": wanted if wanted in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[-1],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "crypto-live-data-network", "version": "1.0.0"},
            })
        if method == "ping":
            return _rpc(request_id, result={})
        if method == "tools/list":
            return _rpc(request_id, result={"tools": [TOOL]})
        if method == "tools/call":
            arguments = params.get("arguments") or {}
            allowed = set(TOOL["inputSchema"]["properties"])
            if (params.get("name") != TOOL["name"] or not isinstance(arguments, dict)
                    or set(arguments) - allowed or {"exchange", "symbol"} - set(arguments)):
                return _rpc(request_id, error=(-32602, "Unknown tool or invalid arguments"))
            try:
                data = await run_in_threadpool(lambda: service.snapshot(**arguments))
            except ValueError as exc:
                return _rpc(request_id, result={
                    "content": [{"type": "text", "text": str(exc)}], "isError": True})
            return _rpc(request_id, result={
                "content": [{"type": "text", "text": json.dumps(data, separators=(",", ":"))}],
                "structuredContent": data, "isError": data["status"] == "unavailable",
            })
        return _rpc(request_id, error=(-32601, "Method not found"))

    return [
        Route("/api/v1/ai/snapshot/{exchange}/{symbol}", snapshot, methods=["GET"]),
        Route("/mcp/{token}", mcp, methods=["GET", "POST", "DELETE"]),
    ]
