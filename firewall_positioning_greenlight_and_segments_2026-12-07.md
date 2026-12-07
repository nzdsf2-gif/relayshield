# MCP Proxy Firewall: AWS Greenlight, and target segments 1 to 3

Written 2026-12-07. **Evidence limit:** this container cannot open `theregister.com`, `docs.vultr.com` or most
vendor sites. Everything below about Greenlight, OpenRouter, LiteLLM and Portkey comes from web search
summaries of their own pages and press coverage, one search each. Treat it as a briefing to confirm, not as
reading the primary text. Where a decision depends on a detail, the detail is named.

## 1. AWS Greenlight: threat, or something to harness?

**What it is, per the coverage.** In public preview since the 2026-12-01 announcement. Rules are written in
plain language and converted into deterministic rules using automated reasoning (formal logic). The rules are
deployed to an enforcement engine in Strands Box, an open source agent sandbox that sits outside the agent's
harness so the agent cannot change them. It is offered as a plugin for Claude Code and OpenAI's Codex and as a
power for Kiro. Delta Air Lines, LoanLogics and Salesforce are named as testers. Multi-agent support is listed as
future.

**Opinion: not a threat to the product. A threat only to a thin version of the story, and good news for the
segment.** Recommendation, in order:

1. **They sit at different layers.** Greenlight constrains what the agent itself may do, against rules the
   organization writes. RelayShield tells the agent what the thing it is dealing with is: a server, URL, wallet or
   tool result that is on a criminal list, carries an injected instruction, or matches a known scam kit. A rule
   author cannot enumerate known-bad infrastructure; that is intelligence, not policy. The pairing is easy to
   say: Greenlight decides whether the agent may send a payment, RelayShield decides whether the recipient is
   on a criminal list.
2. **It validates segment 1.** AWS shipping a Claude Code and Codex plugin confirms that code editors are where
   agent guardrails are being sold first. Expect attention and budget there, and lead with the part Greenlight
   does not have: live threat intelligence.
3. **Do not pitch the firewall as "policy and guardrails".** That is the part AWS will win with AWS-centered
   enterprises. Pitch intelligence-backed screening, signed verdicts and a hash-chained audit trail
   (all exist today), in a vendor-neutral, self-hosted form.
4. **Borrow two ideas, cheaply.** (a) The "outside the harness" property: the proxy is already a separate
   process the agent cannot edit; say so in the listing. (b) Plain-language policy authoring: generate a
   `policy.yaml` for the customer from a plain description plus the tools seen in their audit log, with a
   preview. It lowers setup friction for reference customers more than any other single feature. Estimate: two
   to three days; not started, your call.
5. **Do not build an integration yet.** The coverage names no extension point for third-party signals. Revisit
   when the primary documentation is readable from here or you can paste it.

## 2. Segments

| # | Segment | Feasible? | Why |
|---|---|---|---|
| 1 | AI code editors | **Yes, now** | Editors are MCP clients that take a server URL plus headers, so a Bearer-gated proxy URL works today; OAuth for remote servers makes the issuer work relevant. |
| 2 | AI orchestrators (Dify, Langflow) | **Yes** | Langflow's MCP client takes a URL and headers (its documentation, per search); Dify's MCP provider stores a URL and optional headers (less certain). |
| 3a | OpenRouter as a segment | **No, as the proxy works today** | See below. |
| 3b | AI and MCP gateways (LiteLLM, Portkey) | **Yes, and better** | They terminate MCP and already accept third-party guardrails. |

**Segment 1, the catch:** a solo developer wants a local one-line install, not a Vultr VM. The Vultr listing is
the team path (a shared proxy for several developers). Make sure the README shows the local path first.
Cost: none if the existing `npx relayshield-screen` and the proxy's local quick start are linked from one page.

**Segment 2, the catch:** workflows run unattended, so a blocked call must come back as a clear tool error the
workflow can handle, and the proxy's alert webhook (`MCP_PROXY_ALERT_WEBHOOK`) should be documented for it.
Distribution: Dify's plugin marketplace and Langflow's component and docs routes. The repo already has the
pattern (n8n, CrewAI, Zapier, Tines integrations).

**Segment 3a, OpenRouter.** Its documentation says the model only requests a tool call and your code runs it;
OpenRouter does not execute MCP tools in that path. So OpenRouter forwards chat messages that contain tool
calls and tool results, not MCP traffic, and an MCP proxy has nothing to sit in front of. Two things could still
apply: (i) OpenRouter's users run their own MCP clients, who are already segments 1 and 2; (ii) screening tool
results inside the chat payload is a different product (a chat-completions guard, like the existing LangChain
gate), and OpenRouter is an unlikely host for a third-party filter. **Verify once before closing the door:**
read OpenRouter's current "server tools" and MCP pages for any server-side tool execution that was announced
after the pages I could see.

**Segment 3b, the better third segment.** LiteLLM's MCP gateway runs guardrails before, during or after an MCP
call and lists third-party providers (Presidio, Bedrock, Lakera, Aporia, Noma). Portkey's MCP gateway takes
guardrails targeted at MCP tools, including webhook checks, with a blocked call returned as a proper MCP error;
its LLM-specific checks (PII and moderation) are not available for MCP calls, which is the gap threat
intelligence fills. Recommendation: make the third segment "AI and MCP gateways", reached by shipping
RelayShield as a guardrail provider (a LiteLLM custom guardrail; a Portkey webhook check that calls our API) and
getting listed in their guardrail documentation. Estimate: one to two days each, plus a docs pull request.
One caveat from the search: Portkey's pages disagree on whether MCP guardrails are released, so confirm
before building.

**Order:** 1 code editors, 2 orchestrators, 3 gateways. Revisit OpenRouter only if the check above finds
server-side MCP execution.
