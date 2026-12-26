# ChatGPT integration path audit — 2026-12-26

## Current official availability

OpenAI Help Center:
- Custom GPT Actions retired on 2026-12-11 across all ChatGPT plans. Do not create a new GPT Action as the primary path.
- Custom MCP server connections/full MCP support are documented for ChatGPT Business and Enterprise/Edu workspaces on ChatGPT web.
- Custom MCP server setup is web-only; ChatGPT mobile does not support connecting custom MCP servers.
- The server must be reachable over public HTTPS with streamable HTTP (typically /mcp) or through Secure MCP Tunnel. OpenAI's developer guidance recommends MCP Inspector validation of tools, auth, schemas and result payloads before connecting.

Sources:
- https://help.openai.com/en/articles/9442513-configuring-actions-in-gpts
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- https://developers.openai.com/plugins/deploy/connect-chatgpt

## Current project state

- Current main exposes a FastAPI API and generated OpenAPI docs but has no ChatGPT-facing MCP server or verified ChatGPT connector.
- app/exchanges/coinlore_mcp.py is a client that calls CoinLore's remote MCP service; it is not an MCP server for ChatGPT. Its 900-second cache is unsuitable as the primary scalping data source.
- The private-memory PR #116 adds a REST API and website workspace, not a ChatGPT-facing MCP server or GPT Action.
- No custom MCP connection was created or connected in this session.

## Recommended architecture

Build a read-only MCP server exposing:
1. Fresh market snapshot with source, source timestamp, received time, age and stale/quality flags.
2. Global coin search and individual coin profile.
3. USD-M Futures research for a symbol/timeframe with closed-candle provenance.
4. Completed scanner job results, including BUY/SELL/WAIT/unavailable evidence and coverage.
5. Provider health, cooldown and data-quality status.

Do not expose order placement, trade execution, or private-memory mutation tools. Add authentication, rate limits and explicit no-trade annotations. Prefer hosting the MCP endpoint on the existing API service only if it can be done without a paid resource or weakening the current authentication boundary.

## Owner eligibility and verification

The owner must have access to a Business or Enterprise/Edu workspace that permits custom MCP connections and use ChatGPT web to configure/test the server. A standard personal Plus subscription should not be assumed to unlock this capability. If the owner does not have an eligible workspace, keep the REST API usable but do not claim direct ChatGPT app integration.

No paid resource, workspace change, MCP server, connector, credential or deployment was created.


## MCP authentication design constraint — 2026-12-26

- OpenAI's current developer guidance expects OAuth 2.1 for authenticated MCP servers. The server must publish protected-resource metadata and OAuth discovery, echo the resource parameter through authorization/token exchange, support authorization-code + PKCE S256, and validate issuer, audience/resource, expiry and scopes on every request.
- OpenAI recommends using an established identity provider rather than implementing OAuth from scratch. Fixed API keys/basic auth should not be assumed to work for an authenticated public MCP plugin; public remote MCP submissions explicitly disallow API keys/fixed bearer tokens. Do not reuse the existing website Basic Auth as the MCP authentication design.
- A possible staged design is anonymous read-only market-data tools only after provider-use rights are cleared, plus a separate OAuth-protected private-memory server after a private repository and identity provider are approved. No auth server or MCP endpoint was implemented.
