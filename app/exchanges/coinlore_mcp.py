"""Read-only CoinLore MCP research client using Streamable HTTP."""
from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


from app.provider_data_use import ProviderDataUseError, require_provider_clearance


class CoinLoreMCPError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, retry_after: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class CoinLoreMCPAdapter:
    """Fetch a cached composite research report and extended analysis tools."""

    url = "https://mcp.coinlore.com/mcp"
    source = "CoinLore MCP research"
    protocol_version = "2026-07-28"
    cache_ttl_seconds = 900
    max_cached_assets = 200

    def __init__(self, http_post=None, timeout_seconds: float = 20.0, sleeper=None):
        self._http_post = http_post or self._default_http_post
        self.timeout_seconds = timeout_seconds
        self._sleep = sleeper or time.sleep
        self._request_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._last_request_started = 0.0
        self._cooldown_until = 0.0
        self._cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()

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
        except (URLError, OSError) as exc:
            raise CoinLoreMCPError("Unable to reach the CoinLore MCP server.", status_code=503) from exc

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
                raise CoinLoreMCPError("CoinLore MCP returned no JSON-RPC response in its event stream.", status_code=502)
        else:
            try:
                envelope = json.loads(text)
            except json.JSONDecodeError as exc:
                raise CoinLoreMCPError("CoinLore MCP returned malformed JSON.", status_code=502) from exc
        if not isinstance(envelope, dict):
            raise CoinLoreMCPError("CoinLore MCP returned an unexpected response shape.", status_code=502)
        return envelope

    def _call_tool(self, tool_name: str, arguments: dict) -> dict:
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreMCPError(str(exc), status_code=451) from exc
        request_id = 1
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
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
            "Mcp-Name": tool_name,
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
            raise CoinLoreMCPError(message, status_code=400)
        result = envelope.get("result")
        if not isinstance(result, dict):
            raise CoinLoreMCPError("CoinLore MCP returned no tool result.", status_code=502)
        if result.get("isError"):
            blocks = result.get("content") or []
            message = next((item.get("text") for item in blocks if isinstance(item, dict) and item.get("text")), f"CoinLore MCP tool {tool_name} reported an error.")
            raise CoinLoreMCPError(message, status_code=400)

        structured = result.get("structuredContent") or result.get("structured_content")
        content = result.get("content") or []
        if structured is None:
            text_blocks = [item.get("text", "") for item in content if isinstance(item, dict) and item.get("type") == "text"]
            combined = "\\n".join(part for part in text_blocks if part)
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
            "source_timestamp": source_timestamp,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "warnings": meta.get("warnings", []) if isinstance(meta, dict) else [],
        }

    def get_research(self, coin_id: str) -> dict:
        # Check before cached reports as well as before every MCP request.
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreMCPError(str(exc), status_code=451) from exc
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
            if cached:
                cached_ttl = cached[1].get("cache_ttl_seconds", self.cache_ttl_seconds)
                if now - cached[0] < cached_ttl:
                    self._cache.move_to_end(coin_id)
                    return {
                        **cached[1],
                        "cache_status": "cached",
                        "cache_age_seconds": round(now - cached[0], 2),
                    }

            tool_specs = [
                ("research_coin", "research_coin", {
                    "coin": coin_id,
                    "correlate_with": ["bitcoin", "ethereum", "solana", "binance-coin"],
                    "include_news": True,
                }),
                ("support_resistance_daily", "get_support_resistance", {"coin": coin_id, "interval": "1d"}),
                ("support_resistance_weekly", "get_support_resistance", {"coin": coin_id, "interval": "1w"}),
                ("technical_analysis", "get_technical_analysis", {"coin": coin_id}),
                ("forecast_detail", "get_price_forecast", {"coin": coin_id}),
                ("news_detail", "get_coin_news", {"coin": coin_id, "limit": 25}),
            ]
            tool_results = {}
            for index, (key, tool_name, arguments) in enumerate(tool_specs):
                try:
                    tool_results[key] = self._call_tool(tool_name, arguments)
                except CoinLoreMCPError as exc:
                    tool_results[key] = {
                        "status": "unavailable",
                        "error": str(exc),
                        "upstream_status": exc.status_code,
                        "retry_after": exc.retry_after,
                    }
                    if exc.status_code in (429, 503) or exc.status_code is None or exc.status_code >= 500:
                        for pending_key, _pending_tool, _pending_args in tool_specs[index + 1:]:
                            tool_results[pending_key] = {
                                "status": "not_requested",
                                "reason": f"Stopped after HTTP {exc.status_code} to respect CoinLore MCP limits.",
                            }
                        break

            available_tools = {
                key: value for key, value in tool_results.items()
                if value.get("status") == "available"
            }
            if not available_tools:
                first_error = next(
                    (value for value in tool_results.values() if value.get("error")),
                    {"error": "CoinLore MCP returned no research data."},
                )
                return {
                    "status": "unavailable",
                    "error": first_error["error"],
                    "upstream_status": first_error.get("upstream_status"),
                    "retry_after": first_error.get("retry_after"),
                    "source": self.source,
                    "source_url": self.url,
                    "received_at": datetime.now(timezone.utc).isoformat(),
                    "tool_status": tool_results,
                }

            research_result = tool_results.get("research_coin", {})
            research_data = research_result.get("data")
            data = dict(research_data) if isinstance(research_data, dict) else {}
            for key in (
                "support_resistance_daily",
                "support_resistance_weekly",
                "technical_analysis",
                "forecast_detail",
                "news_detail",
            ):
                value = tool_results.get(key, {})
                data[key] = value.get("data") if value.get("status") == "available" else None

            news_detail = data.get("news_detail")
            if isinstance(news_detail, dict):
                headlines = news_detail.get("headlines") or news_detail.get("news")
                if isinstance(headlines, list):
                    data["news"] = headlines

            unavailable_tools = [
                key for key, value in tool_results.items()
                if value.get("status") != "available"
            ]
            data["unavailable_tools"] = unavailable_tools
            data["tool_status"] = {
                key: {
                    "status": value.get("status"),
                    "error": value.get("error"),
                    "upstream_status": value.get("upstream_status"),
                    "retry_after": value.get("retry_after"),
                    "reason": value.get("reason"),
                    "source_timestamp": value.get("source_timestamp"),
                    "received_at": value.get("received_at"),
                }
                for key, value in tool_results.items()
            }
            if unavailable_tools:
                existing_unavailable = data.get("unavailable")
                existing_list = existing_unavailable if isinstance(existing_unavailable, list) else []
                data["unavailable"] = existing_list + unavailable_tools

            raw = {
                key: value["raw"] for key, value in tool_results.items()
                if value.get("status") == "available" and value.get("raw") is not None
            }
            warnings = []
            for value in available_tools.values():
                for warning in value.get("warnings", []) if isinstance(value.get("warnings"), list) else []:
                    if warning not in warnings:
                        warnings.append(warning)
            source_timestamp = research_result.get("source_timestamp")
            if not source_timestamp:
                source_timestamp = next(
                    (value.get("source_timestamp") for value in available_tools.values() if value.get("source_timestamp")),
                    None,
                )
            rate_limited = any(
                value.get("upstream_status") in (429, 503)
                for value in tool_results.values()
            )
            cache_ttl = 0 if rate_limited else (self.cache_ttl_seconds if not unavailable_tools else 120)
            section = {
                "status": "partial" if unavailable_tools else "available",
                "data": data,
                "raw": raw,
                "source": self.source,
                "source_url": self.url,
                "source_timestamp": source_timestamp,
                "received_at": datetime.now(timezone.utc).isoformat(),
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "cache_ttl_seconds": cache_ttl,
                "warnings": warnings,
                "tool_status": data["tool_status"],
            }
            if cache_ttl:
                if coin_id not in self._cache and len(self._cache) >= self.max_cached_assets:
                    self._cache.popitem(last=False)
                self._cache[coin_id] = (time.monotonic(), section)
                self._cache.move_to_end(coin_id)
            else:
                self._cache.pop(coin_id, None)
            return section
