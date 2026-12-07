# Vultr Marketplace: app profile content for RelayShield MCP Proxy Firewall

Paste-ready content for the console. No em dashes: this is public copy.

## Application profile

- Name: RelayShield MCP Proxy Firewall
- Short summary: Screens every MCP tool call against live threat
  intelligence before it reaches your MCP server. Flag, quarantine,
  and block at the tool call, as policy dictates.
- Website: https://relayshield.net
- Support: support@relayshield.net
- Public URL slug: relayshield-mcp-proxy-firewall

## Categories (pick in the console selector; up to 7 allowed)

1. Security (first to select; Vultr has a Security category, confirmed by the founder 2026-12-07; no "primary" setting is documented, so tick it and do not look for one)
2. Developer Tools
3. Networking
4. Monitoring
5. Software Stacks

(Business was dropped from the first draft: this is not a business application.)

## Variables (Variables tab)

| Name | Type | Length / Input | Required | Label |
| --- | --- | --- | --- | --- |
| proxy_token | Password | 50 | n/a (generated) | Proxy token (Bearer) |
| upstream_url | User Supplied | Text Field | Yes | Upstream MCP server URL |
| rs_api_key | User Supplied | Text Field | No | RelayShield API key (optional) |
| domain | User Supplied | Text Field | Yes | Domain for HTTPS (required) |
| telemetry | User Supplied | Text Field | No | Optional: type counts to share anonymous threat counts with RelayShield. Leave blank for off. |

Notes: variable names are at most 15 characters, snake case. The
Password variable is generated fresh at each deployment and shown on
the instructions page. The install script reads all five from the
Vultr Metadata API at first boot (five variables, not four). Telemetry is
Optional and is the customer's choice: typing `counts` sends verdict counts
and taxonomy ids only, never arguments, tool names or payloads; blank,
anything else, or an unreadable value means `off`. Domain is Required: without it the
instance serves HTTP only and the Bearer token travels in cleartext,
so a normal deploy must not run without one. The install script still
warns loudly if it is somehow unset.

## App Instructions (App Instructions tab, Markdown)

Paste everything below the line into the Write tab. Variables are
shown in double braces; the password variable is in backticks, as the
docs require. `{{ip}}` and `{{root_password}}` are standard variables
that always exist.

---

# RelayShield MCP Proxy Firewall

Your instance is a self-hosted MCP Proxy Firewall. It sits between your
AI agent and your MCP server and screens every tool call against
RelayShield threat intelligence before forwarding it. High and medium
risk calls are blocked by default; everything screened is written to a
local Audit Trail.

## Your endpoint

MCP endpoint: `https://{{domain}}/mcp`

Every call needs this header:

`Authorization: Bearer {{proxy_token}}`

Your proxy token is: `{{proxy_token}}`

Keep it secret. Anyone with it can call your proxy. If you lose it,
SSH into the instance as root and read `/root/relayshield-proxy-token.txt`.

If you deployed without a domain, your endpoint is `http://{{ip}}/mcp`
instead, and the install is HTTP-only and test-only: your Bearer token
travels in cleartext. Do not use it for real traffic. Redeploy with a
domain to get HTTPS.

## Set up DNS (required for HTTPS)

Before the certificate can be issued, point your domain at this
instance:

1. In your DNS provider, create an A record for the domain you
   entered at deploy time, pointing at the instance IP: `{{ip}}`.
2. Wait for the record to propagate. You can check with
   `dig +short {{domain}}` or `nslookup {{domain}}`; it should return
   `{{ip}}`.
3. Caddy fetches a Let's Encrypt certificate automatically once the
   domain resolves to the instance. If DNS has not propagated yet,
   Caddy retries in the background, so you do not need to restart
   anything. HTTPS starts working a few minutes after the A record
   is live.

Until the certificate is issued, HTTPS will not answer and HTTP
redirects to HTTPS. That is expected. Wait for DNS, then verify
below.

## Connect your agent

Claude Code:

```
claude mcp add --transport http --header "Authorization: Bearer {{proxy_token}}" relayshield https://{{domain}}/mcp
```

Claude Desktop (`claude_desktop_config.json`) and Cursor
(`.cursor/mcp.json`): add an HTTP MCP server with url
`https://{{domain}}/mcp` and the same Authorization header.

If you deployed without a domain, use `http://{{ip}}/mcp` instead.
That is HTTP-only and test-only; see the warning above.

The upstream MCP server this instance protects is the URL you entered
at deploy time. To protect a different server, redeploy with a new
upstream URL.

## What it screens

Tool calls and tool results are screened for prompt injection,
malicious URLs and wallet addresses, known scam-kit fingerprints,
credential exfiltration, poisoned-neighbor servers, and anomalous
agent behavior. Flagged servers are quarantined after repeated flags.
Screening uses RelayShield's keyless composite-check endpoint by
default. Add a RelayShield API key at deploy time (optional) for
deeper checks with cached multi-vendor reports.

## Check it is working

On the instance:

```
systemctl status relayshield-mcp-proxy
curl http://127.0.0.1:8090/_rs/health
```

Health returns 200 when the proxy is up. Without the token, the
endpoint returns 401:

```
curl https://{{domain}}/mcp
```

That 401 over HTTPS proves two things at once: the TLS certificate
is valid and the token gate is working. To see the certificate
itself, run `curl -v https://{{domain}}/mcp` and look for a valid
certificate issued by Let's Encrypt for your domain. With the token,
the same URL returns a non-401 response (the exact code depends on
the upstream server):

```
curl -H "Authorization: Bearer {{proxy_token}}" https://{{domain}}/mcp
```

If HTTPS does not answer yet, DNS has probably not propagated or
the certificate is still issuing. Wait a few minutes, confirm the A
record resolves to `{{ip}}`, and try again. Caddy retries
automatically; do not restart it. If it still fails after DNS is
correct, check `journalctl -u caddy` for certificate errors.

## Files and logs

- Proxy code: `/opt/relayshield/mcp_proxy`
- Config and secrets: `/etc/relayshield/relayshield.env`
- Audit Trail: `/var/lib/relayshield/audit.jsonl`
- Proxy log: `journalctl -u relayshield-mcp-proxy`
- Install log: `/var/log/relayshield-install.log`
- Status summary: `/root/relayshield-status.txt`

## Security notes

- Port 8090 (the proxy itself) is blocked by the instance firewall.
  Caddy is the only public entry point: port 443 (HTTPS) when a
  domain is set, and port 80 (HTTP, redirected to HTTPS).
- With a domain set, Caddy serves HTTPS automatically using a Let's
  Encrypt certificate, and your Bearer token is encrypted in
  transit. Without a domain the install is HTTP-only and test-only:
  your Bearer token travels in cleartext on the network path to the
  instance. Do not use an HTTP-only instance for real traffic.
- Telemetry to RelayShield is your choice at deploy time: type `counts` in
  the telemetry field to enable it, or leave it blank for off. `counts` sends how many verdicts of each kind were given, an
  anonymous install id and the proxy version. It never sends tool
  arguments, tool names, agent identity, client addresses or payloads.
  Nothing else leaves the instance except the screening requests to
  RelayShield's API. Turn it off at any time by setting
  `MCP_PROXY_TELEMETRY=off` in `/etc/relayshield/relayshield.env` and
  restarting the service.
- Support: support@relayshield.net

---

## Readme (General Information tab, public landing page)

RelayShield MCP Proxy Firewall screens every MCP tool call against
live threat intelligence before it reaches your MCP server.

Deploy it on Vultr and point it at any MCP server over HTTP: your
agent connects to this instance instead of the server directly, and
every tool call is screened first. High and medium risk calls are
blocked at the tool call, as policy dictates. Flagged servers are
quarantined after repeated flags, and every screened call is written
to a local Audit Trail on the instance.

Set a domain at deploy time and the instance serves HTTPS
automatically with a Let's Encrypt certificate. Without a domain the
install is HTTP-only and test-only, because the Bearer token would
travel in cleartext.

What you get:

- Bidirectional screening: tool calls and tool results, not just
  discovery responses.
- Prompt injection, malicious URL and wallet, scam-kit fingerprint,
  credential exfiltration, and poisoned-neighbor detection.
- Behavioral baselining: volume, sequence, and time anomalies plus
  cross-tool attack chains.
- Fingerprint denylist for servers you never want to reach.
- No RelayShield account needed to start: screening uses the keyless
  composite-check endpoint. Add an API key for deeper checks.

You pay Vultr for the instance. There is no per-call charge from
RelayShield on this self-hosted install.

Links: https://relayshield.net, https://github.com/relayshield/relayshield-firewall

## Artwork (still needed from the Mac; not in this build dir)

- Icon: RelayShield shield logo, square, on transparent or dark
  background.
- Gallery image 1: a screened tool call being blocked, terminal or
  dashboard screenshot.
- Gallery image 2: the Audit Trail view.
