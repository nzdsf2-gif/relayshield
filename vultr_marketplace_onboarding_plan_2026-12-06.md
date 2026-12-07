> **SUPERSEDED 2026-12-07 by `vultr_marketplace_onboarding_plan_2026-12-07.md`.** Kept as a record of the first pass; its five-question email was not sent and its reference-customer assumptions were corrected.

# Vultr Marketplace: onboarding plan for the RelayShield MCP Proxy Firewall

Written 2026-12-06. Status: PLAN. Nothing deployed to Vultr, no credit spent, nothing submitted.
Inputs: the 2026-11-30 summary from the Muse assistant (script, test plan, app instructions and answers
file were NOT readable from this session: the download links expired 2026-12-02 and the host is blocked
from the build container), plus this repository at `main`.

This file is in a public repository. It names no person and no contact detail, and states requirements
as gates to pass, not as findings about the current build.

## 1. Bottom line

**Recommendation: go, in four gates, with the reference customers as the critical path, not the build.**
The build is nearly done. What Vultr is waiting for (1 to 2 reference customers) cannot start until a
private build runs somewhere a customer can reach it, so the order is: pass the sandbox test, harden three
things, then recruit while the private build is live.

| Gate | What | Ends when | Rough effort |
|---|---|---|---|
| 0 | Ask the Vultr contact five questions; get the script and app copy into the repo for review | Written answers received, files committed | 1 hour of Andrew, 1 session of Claude |
| 1 | Sandbox test deploy, checks T3.1 to T3.10 plus the additions in section 5 | Every check passes on a real instance | 2 to 3 hours |
| 2 | Hardening: TLS by domain, loopback-only proxy port, update path, copy review | Re-run of Gate 1 passes on the hardened script | 1 to 2 sessions |
| 3 | 1 to 2 reference customers run it for 14 days | Written permission to be named, usage evidence in hand | 3 to 5 weeks elapsed |
| 4 | Make Public, then co-marketing and MSP pack | Vultr approves | Vultr's review time, unknown |

Realistic dates (estimate, holidays included): Gates 0 to 2 done by 2026-12-18; reference customers
running by 2027-01-09; Make Public submitted about 2027-01-23.

## 2. What was checked in this repository, and what was not

Checked here (read of the repo, nothing run on Vultr):

* The pinned commit `770735f` exists in this repository, is on `main`, and is dated 2026-11-30.
* At that commit the proxy has **no license gate**. The licensed, per-tenant AWS build does (its boot waits
  for a signed license file). So the Vultr listing ships the unlicensed build. That is consistent with a
  free listing and is a packaging fact to keep in mind: **plan gating cannot be enforced on this build.**
* At that commit the proxy's bind address is not configurable. Gate 2, item 2 adds the setting.
* The proxy has a health route at `/_rs/health`. The AWS fleet's Caddyfile (in
  `relayshield_hosted_provision.py`, `USER_DATA_TEMPLATE`) leaves that route unauthenticated and gates
  everything else with `@authed header Authorization "Bearer {$PROXY_TOKEN}"`, token read from a
  root-owned env file. **That is the pattern the summary said it could not read.** Compare the Vultr
  script's Caddyfile to it during Gate 1.
* Screening fails open: if the RelayShield API does not answer within 5 seconds the call is allowed
  and logged (`mcp_proxy/config.py`). Say so in the listing readme.
* Telemetry is off by default and has two opt-in modes, `counts` and `indicators`. Audit persistence is
  off unless `MCP_PROXY_AUDIT_FILE` is set. Both matter for reference-customer evidence (section 6).

NOT checked: the script itself, the test plan, the app instructions, the Vultr console, any Vultr doc
claim in the summary (the four answers are Muse's, not independently read), the exact plan price.

## 3. Review of the summary: what holds, what needs a decision

**Holds.** Vendor Data is the right path. The sandbox and production use the same mechanism. The blog
answer is plausible: ask for Vultr to feature the launch after approval, pitch a Creator Program tutorial,
and do not buy placements. Developer Tools as primary category is reasonable.

**Needs a decision or a fix before it is repeated to anyone:**

1. **The adopted security policy and the survey answers say a Qcow2 image was built.** The summary says
   Vultr's flow has no qcow2 step (Vendor Data or Snapshot only). One of those is wrong, and the policy
   is a document third parties have been given. Recommendation: if no Qcow2 image exists, change the
   Vultr sentence in section 6 of `docs/security/information_security_policy.md` to describe a
   first-boot install script instead, and answer any open Vultr questionnaire the same way. Andrew
   owns the policy; this is his edit to approve.
2. **Money.** The summary says no charge is attached, and the build has no plan gating. So the
   listing earns nothing by itself. Recommendation (mine, Andrew to overrule): free listing in v1; the
   revenue path is the optional `rs_api_key` upgrade (deeper checks, paid plan) plus the partner
   programme for MSPs. Ask the Vultr contact whether paid or bring-your-own-license listings exist
   before building anything around that.
3. **Attribution does not exist yet.** Every link in the readme must carry
   `https://api.relayshield.net/developers?source=vultr-marketplace`. That key is not registered in
   `_SOURCE_BANNERS` (`relayshield_developer_signup.py`), and a key that is sent but not registered logs
   nothing under that name. Register it, with a test, before the readme is pasted into the console.
   Never put `?source=` on the bare host.
4. **Reference customers cannot be recruited against an unreleased private build unless Vultr says how.**
   That is question 2 in section 4 and it decides the whole timeline.

## 4. Gate 0: the five questions for the Vultr contact

**ANDREW SENDS THIS** (one email, plain text, so the answers come back in writing):

```text
Hi,

Thanks for approving us. Before I deploy the private build, five questions so I do the
right thing the first time:

1. What counts as a reference customer for authorizing release? Does it need to be a named
   company, a paying Vultr account, and for how long must it have run the app?
2. Can a private build be deployed by accounts other than ours (an invite or a shared
   link), or would we run the instance for the customer in our own account?
3. Does the Marketplace support paid or bring-your-own-license listings, and what are the
   revenue terms? Our first release is free to deploy.
4. After Make Public, what is the typical review time, and what do reviewers test?
5. Is a first-boot setup that asks the customer for their own domain (to serve HTTPS) acceptable
   in a listing, and are there categories or co-marketing slots for managed service providers?

Thank you.
```

**ANDREW CLICKS THIS:** in Muse, re-export the four files (`relayshield-vendor-data.sh`,
`test-plan-2026-11-30.md`, `answers-2026-11-30.md`, `app-instructions.md`) into `~/Side SaaS Hustle`,
then attach them to the next Claude session. The old links expired 2026-12-02 and this container cannot
open them anyway. Claude then reads all four, commits them to this repository under `vultr/`, and
runs the section 7 copy review. Nothing is pasted into the Vultr console until that review is done.

**CLAUDE DOES THIS** once the files are attached: shellcheck, diff the Caddyfile against the fleet's,
check every variable name against `mcp_proxy/config.py`, and register `vultr-marketplace` with a test.

## 5. Gate 1: sandbox test deploy

Use Muse's test plan T3.1 to T3.10 as written. Add these, because each one tests something the
summary left unverified. Run them ON THE VULTR INSTANCE over SSH, not on the Mac. They have not been run
(UNVERIFIED: written against the repo, not against a Vultr instance), so treat the first run as the test
of the commands too.

| # | Check | Pass means |
|---|---|---|
| T3.11 | Proxy port reachable from outside the instance | Connection from your Mac to port 8090 fails |
| T3.12 | The generated token appears in no log | Search of `/var/log` for the token prints nothing |
| T3.13 | Reboot persistence | Both services active after a reboot, same token still works |
| T3.14 | Health route behaves like the fleet's | 200 without a token, 401 on every other path without one |
| T3.15 | Telemetry off unless the customer opted in | No telemetry line in the env file |
| T3.16 | Audit file persists across a restart (if the script sets one) | Entry present after `systemctl restart` |
| T3.17 | Blank `rs_api_key` runs keyless screening | A call containing a known-bad test URL is blocked |
| T3.18 | Fail-open is real and logged | With outbound to the API blocked, a call is allowed and a log line says so |

Token search (T3.12), bash on the instance:

```bash
read -rsp "Paste the proxy token, then press Enter: " T; echo
sudo grep -rIl -F -- "$T" /var/log
unset T
```

EXPECT: no output after the prompt.
STOP IF: any file path prints. That file holds the token, and the script must stop logging it before
anything else proceeds.

Reboot persistence (T3.13), bash on the instance:

```bash
sudo reboot
```

Reconnect after about a minute, then:

```bash
systemctl is-active relayshield-mcp-proxy caddy
```

EXPECT: two lines, both `active`.
STOP IF: `failed` or `inactive` for either. Read `journalctl -u relayshield-mcp-proxy -n 50`.

**Budget:** the test instance is about $0.02 per hour on the summary's figures (UNVERIFIED, read the
console). Destroy every test instance the same day it passes; Vultr bills while it exists. The $100
credit is ample for this plan; the risk is forgetting a running instance, so put the destroy step in the
same sitting as the test.

## 6. Gate 2: three hardening items and the evidence setup

Each is a requirement for a reference deployment, stated as the acceptance test it must pass.

1. **TLS is on for every reference deployment.** Add an optional `domain` variable. When set, the
   instance serves HTTPS for it (the AWS fleet does the same). The reference customer points an A record at
   the instance first. Without a domain the instance still works for the sandbox, and the app
   instructions say plainly that real traffic needs a domain. Recommendation: do not use a public
   wildcard-DNS service as the default; its certificate quota is shared by everyone who uses it.
   Acceptance: an HTTPS request with the token succeeds and a plain HTTP request redirects.
2. **The proxy port listens on loopback only.** Add an environment setting for the bind host to
   `mcp_proxy/proxy.py`, default unchanged (`0.0.0.0`, so the AWS fleet is unaffected), set to `127.0.0.1`
   by the Vultr script. Cost: about an hour including a test. Then the host firewall becomes a second
   layer instead of the only one. Acceptance: T3.11 passes with the firewall disabled. Claude does this;
   the pin in the script then moves to the new commit.
3. **An update path exists.** A pinned commit never updates itself. For the reference phase, document one
   manual update command in the readme. For release, ship a tagged-release updater. Acceptance: an
   instance deployed from the old pin reaches the new one with one command and the token unchanged.

**Evidence setup (decide before the first reference customer deploys, not after):**

* Offer telemetry as an explicit opt-in variable (`MCP_PROXY_TELEMETRY=counts` sends verdict counts and
  taxonomy ids only, never arguments, tool names or payloads). It is the only way to show usage without
  asking the customer for screenshots.
* Set `MCP_PROXY_AUDIT_FILE` to a path under the state directory so the dashboard at `/_rs/dashboard`
  survives a restart.
* Get permission to be named in writing (email is enough) before the 14 days start.

## 7. Copy review gate, run on the app readme and instructions before the console

Fail the copy if it contains any of these (each is a standing rule in `CLAUDE.md`):

* An em-dash anywhere in published copy.
* Any corpus or indicator headline count ("5.0M indicators", "3,750 malware families", "85 marketplaces").
  Name sources and capabilities. A count is allowed only if it changes by a commit, such as the number of
  MCP tools, and is checked with a command.
* A third-party data vendor named.
* A claim the proxy cannot back: do not say it "blocks all" anything; say it screens tool-call arguments
  and results against RelayShield's indicators and that screening fails open on timeout.
* A link to the API landing page that is not `api.relayshield.net/developers`, or one with `?source=` on
  the bare host.
* A price or plan comparison that conflicts with `relayshield.net/pricing`.

## 8. Gate 3: the reference customers

**Do this in parallel with Gate 2, not after it.** Recruiting takes longer than the build.

**Who (in order of fit):**

1. An MSP or IT consultancy already running AI agents or MCP servers for clients and already on Vultr or
   willing to be. They are the channel you are building toward, so their quote is worth the most.
2. A developer team running an MCP server in production that wants an inline screen in front of it.
3. Fallback if Vultr's answer to question 2 is "we run it for them": Andrew deploys the instance in
   the Vultr account of record and the customer connects their client to it. Confirm with Vultr that this
   still counts before relying on it.

**The offer** (mine to adjust): free for 14 days, set up with them on a call, support at the public
support address, in exchange for a named testimonial and permission to quote usage numbers. Nothing
requires a card.

**Success criteria (my proposal; confirm against Vultr's answer to question 1):**

* Running continuously for at least 7 days, 14 targeted.
* At least 200 real tool calls screened in total, from a client the customer actually uses.
* No outage the customer notices, and no incident requiring a patch.
* Written permission to be named, plus a two-sentence quote.

**Where the names come from:** the repository has outreach and prospect lists
(`outreach_bot_prospects_curated.md` and the MSP brief), but no list of named MSPs on Vultr. Do not invent
one. First step: Andrew picks 10 names from people who have already replied to RelayShield outreach and
asks Claude to draft the message.

## 9. Gate 4 and the MSP channel

After Make Public, in this order:

1. Ask the Vultr contact about a launch mention; pitch the Creator Program tutorial "Deploy the
   RelayShield MCP Proxy Firewall on Vultr" (their editorial process, so no date to promise).
2. Publish the same article on `blog.relayshield.net` first, then Medium (import with canonical URL),
   then dev.to, per the channel order in `CLAUDE.md`.
3. Build the MSP pack: one page, "one instance per client", the per-instance cost passed through at
   Vultr's rate, the partner programme link (20 percent recurring on the six monitored plans only), and a
   copy-paste onboarding checklist. This is the part that makes Vultr a channel instead of a listing.
4. Revisit multi-client management. A single-VM listing gives an MSP N instances to patch. If the first
   MSP asks for one console across clients, that is the next build, and not before anyone has asked.

## 10. Risks, ranked

| Risk | Why it matters | Mitigation |
|---|---|---|
| Reference-customer definition is stricter than assumed | Whole timeline depends on it | Question 1, before any build work |
| Private builds cannot be shared | Customers cannot run it | Question 2; fallback in section 8 |
| Script logs the token | Credential leak into log files | T3.12 is a hard gate |
| Survey and policy contradict the Vultr flow (Qcow2) | Credibility with a vendor who reads both | Section 3, item 1 |
| No revenue path in v1 | Channel does not pay for itself | Section 3, item 2; question 3 |
| Silent attribution loss | Cannot show the channel works | Register the source key before copy goes live |
| Instance left running after testing | Spends the credit | Destroy in the same sitting |
| No update path | Reference customers stay on a stale pin | Gate 2, item 3 |

## 11. Who does what next

* **ANDREW SENDS** the section 4 email.
* **ANDREW CLICKS** the four-file re-export in Muse and attaches the files to the next session.
* **ANDREW DECIDES** the Qcow2 wording in the policy (section 3, item 1) and the free-listing choice
  (item 2).
* **CLAUDE DOES** (next session, files attached): script review, source key and test, bind-host setting
  and test, the `domain` variable, copy review, and the T3.11 to T3.18 additions as a committed checklist.
* **ANDREW PICKS** 10 candidate reference customers from existing replies.
