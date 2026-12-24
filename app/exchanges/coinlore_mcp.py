"""Read-only CoinLore MCP research client using Streamable HTTP."""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class CoinLoreMCPError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, retry_after: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class CoinLoreMCPAdapter:
    """Fetch the one-call research report, including key levels and optional coin news."""

    url = "https://mcp.coinlore.com/mcp"
    source = "CoinLore MCP research"
    protocol_version = "2026-07-28"
    cache_ttl_seconds = 900

    def __init__(self, http_post=None, timeout_seconds: float = 20.0, sleeper=None):
        self._http_post = http_post or self._default_http_post
        self.timeout_seconds = timeout_seconds
        self._sleep = sleeper or time.sleep
        self._request_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._last_request_started = 0.0
        self._cooldown_until = 0.0
        self._cache: dict[str, tuple[float, dict]] = {}

    @staticmethod
    def _default_http_post(url: str, payload: dict, headers: dict, timeout: float):
        request = Request(
            url,
            data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.status, dict(response.headers.items()), response.read()
        except HTTPError as exc:
            raise CoinLoreMCPError(
                f"CoinLore MCP returned HTTP {exc.code}.",
                status_code=exc.code,
                retry_after=exc.headers.get("Retry-After"),
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CoinLoreMCPError("Unable to reach the CoinLore MCP server.") from exc

    def _apply_cooldown(self, retry_after: str | None):
        try:
            cooldown = max(1.0, float(retry_after or 1.0))
        except (TypeError, ValueError):
            try:
                retry_at = parsedate_to_datetime(retry_after)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                cooldown = max(1.0, retry_at.timestamp() - time.time())
            except (TypeError, ValueError, OverflowError):
                cooldown = 1.0
        self._cooldown_until = max(self._cooldown_until, time.monotonic() + cooldown)

    @staticmethod
    def _decode_response(body: bytes, content_type: str, request_id: int) -> dict:
        text = body.decode("utf-8")
        messages = []
        if "text/event-stream" in (content_type or "").lower():
            for line in text.splitlines():
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        continue
                    try:
                        messages.append(json.loads(data))
                    except json.JSONDecodeError:
                        continue
            matching = [
                message for message in messages
                if isinstance(message, dict) and message.get("id") == request_id
            ]
            if matching:
                envelope = matching[-1]
            elif messages and isinstance(messages[-1], dict):
                envelope = messages[-1]
            else:
                raise CoinLoreMCPError("CoinLore MCP returned no JSON-RPC response in its event stream.")
        else:
            try:
                envelope = json.loads(text)
            except json.JSONDecodeError as exc:
                raise CoinLoreMCPError("CoinLore MCP returned malformed JSON.") from exc
        if not isinstance(envelope, dict):
            raise CoinLoreMCPError("CoinLore MCP returned an unexpected response shape.")
        return envelope

    def _call_research(self, coin_id: str) -> dict:
        request_id = 1
        arguments = {
            "coin": coin_id,
            "correlate_with": ["bitcoin", "ethereum", "solana", "binance-coin"],
            "include_news": True,
        }
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": "research_coin",
                "arguments": arguments,
                "_meta": {
                    "io.modelcontextprotocol/clientInfo": {
                        "name": "CryptoLiveDataNetwork",
                        "version": "1.0",
                    }
                },
            },
        }
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": self.protocol_version,
            "Mcp-Method": "tools/call",
            "Mcp-Name": "research_coin",
            "User-Agent": "CryptoLiveDataNetwork/1.0",
        }
        with self._request_lock:
            now = time.monotonic()
            pacing_wait = max(0.0, 1.0 - (now - self._last_request_started)) if self._last_request_started else 0.0
            cooldown_wait = max(0.0, self._cooldown_until - now)
            wait = max(pacing_wait, cooldown_wait)
            if wait:
                self._sleep(wait)
            self._last_request_started = time.monotonic()
            try:
                status, response_headers, body = self._http_post(
                    self.url, payload, headers, self.timeout_seconds
                )
            except CoinLoreMCPError as exc:
                if exc.status_code in (429, 503):
                    self._apply_cooldown(exc.retry_after)
                raise
        if status >= 400:
            retry_after = response_headers.get("Retry-After") or response_headers.get("retry-after")
            if status in (429, 503):
                with self._request_lock:
                    self._apply_cooldown(retry_after)
            raise CoinLoreMCPError(
                f"CoinLore MCP returned HTTP {status}.",
                status_code=status,
                retry_after=retry_after,
            )
        content_type = response_headers.get("Content-Type") or response_headers.get("content-type") or ""
        envelope = self._decode_response(body, content_type, request_id)
        if envelope.get("error"):
            error = envelope["error"]
            message = error.get("message", "CoinLore MCP returned a JSON-RPC error.") if isinstance(error, dict) else str(error)
            raise CoinLoreMCPError(message)
        result = envelope.get("result")
        if not isinstance(result, dict):
            raise CoinLoreMCPError("CoinLore MCP returned no tool result.")
        if result.get("isError"):
            blocks = result.get("content") or []
            message = next((item.get("text") for item in blocks if isinstance(item, dict) and item.get("text")), "CoinLore research tool reported an error.")
            raise CoinLoreMCPError(message)

        structured = result.get("structuredContent") or result.get("structured_content")
        content = result.get("content") or []
        if structured is None:
            text_blocks = [item.get("text", "") for item in content if isinstance(item, dict) and item.get("type") == "text"]
            combined = "\n".join(part for part in text_blocks if part)
            if combined:
                try:
                    structured = json.loads(combined)
                except json.JSONDecodeError:
                    structured = {"summary_text": combined}
            else:
                structured = {"content": content}

        meta = structured.get("meta", {}) if isinstance(structured, dict) else {}
        source_timestamp = None
        if isinstance(meta, dict):
            source_timestamp = (
                meta.get("observed_at") or meta.get("synced_at")
                or meta.get("generated_at") or meta.get("answered_at")
            )
        return {
            "status": "available",
            "data": structured,
            "raw": envelope,
            "source": self.source,
            "source_url": self.url,
            "source_timestamp": source_timestamp,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "cache_status": "fresh",
            "cache_age_seconds": 0,
            "warnings": meta.get("warnings", []) if isinstance(meta, dict) else [],
        }

    def get_research(self, coin_id: str) -> dict:
        if not isinstance(coin_id, str) or not coin_id.isdigit() or len(coin_id) > 20:
            return {
                "status": "unavailable",
                "error": "CoinLore MCP research requires a numeric provider asset ID.",
                "source": self.source,
                "source_url": self.url,
                "received_at": datetime.now(timezone.utc).isoformat(),
            }
        with self._cache_lock:
            cached = self._cache.get(coin_id)
            now = time.monotonic()
            if cached and now - cached[0] < self.cache_ttl_seconds:
                return {
                    **cached[1],
                    "cache_status": "cached",
                    "cache_age_seconds": round(now - cached[0], 2),
                }
            try:
                section = self._call_research(coin_id)
            except CoinLoreMCPError as exc:
                return {
                    "status": "unavailable",
                    "error": str(exc),
                    "upstream_status": exc.status_code,
                    "retry_after": exc.retry_after,
                    "source": self.source,
                    "source_url": self.url,
                    "received_at": datetime.now(timezone.utc).isoformat(),
                }
            self._cache[coin_id] = (time.monotonic(), section)
            return section
