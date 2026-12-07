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

## 3. Segment 3b in detail: what the one to two days is, and the demo path

**Evidence upgrade for LiteLLM:** the section below is first-hand. LiteLLM 1.112.2 was installed in a scratch
environment and its source read. Portkey is still search-summary level (its docs and repository could not be
opened from here).

### LiteLLM

What exists today (read in the installed package):

* Third-party guardrails are built-in provider folders, `proxy/guardrails/guardrail_hooks/<name>/`, each an
  `__init__.py` plus one module. Neighbours include Lakera, Noma, Pangea, Palo Alto Prisma AIRS, HiddenLayer and
  Aporia, so a RelayShield folder is the same shape. The small ones are 284 lines (PromptGuard), 399 (Pangea)
  and 556 (Qualifire). Plan on about 300 lines.
* The one method that matters is `apply_guardrail(inputs, request_data, input_type)`. `inputs` carries the texts
  and the tool calls; `input_type` says request or response; raising blocks. A setting `mcp_block_behavior`
  (`tool_result` or `raise`) decides how a blocked MCP call comes back, and there are call types for MCP tool
  calls and MCP tool listing in the guardrail base class.
* A second route needs no pull request: the **Generic Guardrail API**. LiteLLM posts a request to a URL we host
  and reads our verdict, with `unreachable_fallback` (fail open or closed) and `fail_on_error` settings.

**The work, in order (my estimates; external review time is not included):**

| Day | Task | Time |
|---|---|---|
| 1 | Spike: run a LiteLLM gateway with MCP enabled, a fake MCP server and a stub guardrail; print exactly what `apply_guardrail` receives for an MCP tool call and for its result. This settles the one thing I could not confirm from the source alone. | 2 hours |
| 1 | Extract URLs, domains and addresses from the tool arguments and results (reuse the proxy's `screener.py` logic) | 2 hours |
| 1 | Call `/v1/composite-check` (keyless; optional API key), map the level to allow or block, timeout and fail-open settings as parameters | 2 hours |
| 1 | Tests: stubbed HTTP, plus one real run against the fake MCP server proving a poisoned call is blocked | 3 hours |
| 2 | Packaging two ways: a standalone `relayshield-litellm` package that works today, and the built-in provider folder for the pull request | 3 hours |
| 2 | Docs page and example `config.yaml` in LiteLLM's guardrail-page format; the demo (below) | 4 hours |
| later | Pull request, review rounds, and the Generic Guardrail API endpoint if wanted | their pace |

### LiteLLM Day 1 spike: RESULT (run 2026-12-07, first-hand)

Setup: LiteLLM 1.112.2 gateway with MCP enabled, a real MCP server over streamable HTTP (two tools, one returning
an injected instruction), a recording guardrail in `litellm_params` with modes `pre_mcp_call`, `during_call`,
`post_call` and `pre_call`, and raw JSON-RPC calls to the gateway's `/mcp` endpoint.

| Question | Answer, observed |
|---|---|
| Does `apply_guardrail` fire for an MCP tool call? | **Yes**, with `input_type` `request`. `inputs.texts` is the tool description followed by every string argument value; `inputs.tools` carries the tool's schema. `request_data` has `mcp_tool_name`, `mcp_arguments`, `mcp_server_name`. |
| Does it fire for tool LISTING? | **Yes**, once per tool, with only the description in `texts`. Blocking at that point was not tested, so whether a poisoned description hides the tool is unconfirmed. |
| Does raising block the call? | **Yes.** The client gets a normal tool result with `isError: true` and the guardrail's message. `mcp_block_behavior` `raise` and `tool_result` behaved the same on this path. |
| Is the tool RESULT screened? | **No.** No `response` event reached the guardrail and the poisoned result was returned to the client unchanged. The `async_pre_call_hook` and `async_moderation_hook` methods never ran for MCP calls either. |

**Consequence, and my recommendation.** Over `/mcp`, a LiteLLM guardrail can screen what the agent sends to a tool
and what a server advertises, but not what a server sends back, and result poisoning is the firewall's strongest
claim. So the LiteLLM integration as designed covers about half the story. **Recommendation: build it, scoped
honestly** (description and argument screening, with the composite check against URLs, domains and wallets), and
say in the docs that results are not visible to LiteLLM guardrails today; do not claim parity with the proxy. Before
spending the two days, check LiteLLM's issue tracker and docs for a planned result hook (one search, I could not
read the tracker from here), because a native result hook would change the value of the whole segment. Cost: one
hour for the check, then the Day 1 extraction work as estimated. Mine to start, your call whether the half-coverage
is worth a pull request. The routes through the chat and Responses endpoints with MCP tools were not tested and may
screen results differently.

### Portkey (search-summary level, confirm before starting)

Plugins live in a `plugins/<name>/` folder of the gateway repository with a `manifest.json` and TypeScript handlers
for before-request and after-request hooks, enabled through the gateway's `conf.json`. Portkey also publishes a
guide for partner guardrails. Two routes: (a) a webhook check, where we host a small adapter that accepts
Portkey's request, screens it and returns allow or deny (about a day, no change to their code); (b) a TypeScript
plugin pull request (about two days). Start with (a). Confirm in Portkey's partner guide whether MCP-targeted
guardrails are released, because its pages disagree.

### The demo, and onboarding through their repositories

There is no plugin marketplace for either project; the equivalent is the guardrail integrations list in each
one's documentation, which a pull request or partner guide puts you on. The path:

1. **Build one demo that serves both.** A folder `examples/litellm-relayshield/` in the firewall repository: a
   Compose file with the LiteLLM gateway, a deliberately poisoned fake MCP server (the repo already has
   `kill-chain-demo/fake_upstream.py` and `mcp_proxy/demo.py` to start from) and the guardrail. Two `curl`
   commands: a clean call passes, a poisoned one is blocked with a proper MCP error. Record it as a short GIF.
2. **Publish the package and the demo in the firewall repository first.** That is our own front door and needs
   no permission. Link it with `?source=litellm` and `?source=portkey` keys (register them first).
3. **Then open the pull requests:** the LiteLLM docs page plus provider folder; the Portkey partner guardrail
   route. Lead with the demo GIF.
4. **Then post it** in each project's community channels as a working integration, not an announcement.

First step when this is picked up: the Day 1 spike. It costs two hours and decides whether the estimate holds.
