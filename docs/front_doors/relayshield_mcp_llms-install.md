# RelayShield MCP: install (for Cline and other agents)

RelayShield gives an agent threat-intelligence checks before it acts: screen a link, a crypto wallet or an email, and look up breach exposure. The checks run against RelayShield's own collection from monitored criminal marketplaces, infostealer log dumps and public indicator feeds.

There are two ways to connect. Use Option A unless the user asks for the local server. Option A needs no account, no API key and no install.

## Option A: the free hosted server (no key, no install)

Add this entry to `cline_mcp_settings.json`. Keep `"type": "streamableHttp"` exactly as written: a different spelling such as `streamable-http`, or leaving `type` out, makes Cline fall back to SSE, and the connection fails.

```json
{
  "mcpServers": {
    "relayshield-free-mcp": {
      "type": "streamableHttp",
      "url": "https://relayshieldadmin-relayshield-free-mcp.hf.space/mcp",
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

Tools: `check_link`, `check_wallet` and `check_email` need no key. `check_breach` is limited to partner keys.

Check it worked: ask the agent to call `check_link` with `https://example.com`. A clean result with no flags is the expected answer.

## Option B: the local server (stdio, paid tools with a key)

Needs Python 3.10 or newer and `uv`. No clone is needed.

```json
{
  "mcpServers": {
    "relayshield": {
      "command": "uvx",
      "args": ["relayshield-mcp"],
      "env": {
        "RELAYSHIELD_API_URL": "https://api.relayshield.net"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

`RELAYSHIELD_API_URL` is required. Without a key, only the keyless checks work. To use every tool, add `"RELAYSHIELD_API_KEY": "..."` to `env`, with a key from https://api.relayshield.net/developers. Never write a key into a file that is committed. Pay-per-call access with a USDC payment proof is possible through `RELAYSHIELD_X_PAYMENT` and is optional.

## Not this

The hosted MCP Proxy Firewall (a per-tenant proxy with a bearer token) is a separate product, described in the README. It is not needed for either option above.
