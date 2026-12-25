# Connecting ChatGPT to this API

Status: built and tested locally with simulated exchange data. **Not deployed, not connected to any ChatGPT account.**

## What this adds
- `GET /api/v1/ai/snapshot/{exchange}/{symbol}`: JSON, specified in `openapi-ai.yaml`.
- `POST /mcp/{token}`: read-only MCP server with one tool, `get_market_snapshot`.
- `scripts/verify_live_data.py`: checks a running deployment against the exchange.

## Reading a response
Use a price as current only if `live_verified` is true **and** `generated_at` is recent. `status` is `live`, `stale`, `partial` or `unavailable`. Venues are never merged.

## Which ChatGPT route
| Route | Needs | Note |
|---|---|---|
| Custom MCP server | ChatGPT web; OpenAI's help page lists Business, Enterprise/Edu, and Pro (read/fetch) | Free and Plus are not mentioned. Check your own account. |
| Ask ChatGPT to open the JSON URL | Web browsing | Not verified. It may refuse or return a cached copy. |
| Paste the JSON into the chat | Any plan | Manual, always possible. |
| Custom GPT Actions | none | Do not plan on it: OpenAI is retiring custom GPTs and actions do not migrate. |

## Setup (owner actions)
1. Settle provider terms (see the licensing note below).
2. Review and merge the branch, then deploy manually in Render (auto-deploy is off).
3. Run `python scripts/verify_live_data.py <url>` and require `RESULT: VERIFIED`.
4. For MCP, set `MCP_PATH_TOKEN` in Render to a random 32+ character value.
5. In ChatGPT on the web, add a custom MCP server with URL `<url>/mcp/<token>` and authentication "No authentication".
6. Ask: "Use get_market_snapshot for BTCUSDT on binance. Report status, live_verified, event time and age."

## Security
- The token URL is a password. ChatGPT's setup offers OAuth or no authentication, so this is a weaker stand-in for OAuth.
- uvicorn's access log is redacted; other logs (for example a hosting proxy) may still record the path. Rotate the token if exposed.
- `APP_ACCESS_MODE=private` still applies: the JSON route then needs Basic authentication and MCP cannot connect.
- The same data is already public on other routes while the access mode is public.

## Licensing
Not cleared. Bybit's API agreement forbids repackaging its service data. Binance Vision dataset terms forbid redistribution (their application to the REST API is not established). Coinbase's terms could not be read. Keep use owner-only until reviewed.
