# Vultr Marketplace: onboarding plan v2 (supersedes the 2026-12-06 plan)

Written 2026-12-07 after the founder's answers and after reading the three Muse build files. Status: PLAN plus
reviewed build files under `vultr/`. Nothing is deployed to Vultr, no credit is spent, nothing is submitted.
Public repository: no person's name or contact detail appears here.

## 1. Bottom line

**Go, as a free listing first.** The sandbox build is the credibility step: it shows Vultr a working, tested
integration before any reference customer exists. The paid, license-enforced edition is built when the first
one or two reference customers appear, and those customers do not have to run on Vultr.

| Gate | What | Ends when |
|---|---|---|
| 1 | Sandbox test deploy of the private build, using the reviewed script in `vultr/` | Every check in section 5 passes on a real instance |
| 2 | Short status note to the Vultr contact with the test evidence | Sent; no reply needed |
| 3 | Front-door traffic, then 1 to 2 reference customers (any RelayShield Firewall customer) | Written permission to be named |
| 4 | Make Public (free listing), then the bring-your-own-license edition | Vultr approves; license gate built and tested |

Dates are not promised: Gate 3 depends on front-door traffic, which this plan makes the priority (section 7).

## 2. Facts the founder supplied (recorded so they are not re-asked)

* The five questions to the Vultr contact are not being sent. Answers already known: a reference customer need
  not be a paying Vultr account, need not be an MSP, can be any RelayShield Firewall customer, and has no tenure
  requirement. The test instance is RelayShield's own sandbox and Vultr does not bill for it. Vultr supports
  paid, bring-your-own-license listings and that is the only way paid apps operate there.
* Vultr has a Security category, and it fits. It is the first category to select (no "primary" marker is documented; see section 9).
* The security questionnaire is already submitted. No survey changes are proposed here.
* An OAuth issuer is being built separately and will replace Bearer authorization when complete.
* Telemetry is an option the customer can enable, because that is where the firewall's real value shows.
  So the `telemetry` variable is Optional (type `counts` to enable, blank means off), and the app copy says so.
* There is no `answers-2026-11-30.md` in the founder's files, so nothing here relies on it.

## 3. Vultr documentation check (the founder asked for this)

Read through web search summaries of the official pages, not the pages themselves: this container cannot open
`docs.vultr.com` (the host is outside its network allowlist). What the summaries say:

* Two build paths exist: from a snapshot, and from Vendor Data (the "imageless" app, recommended by Vultr).
  The create-build API takes `use_vendor_data`, with `installation_script` and an OS id, or a `snapshot_id`.
* The only QCOW2 mention is in Vultr's migration guide: convert to raw and upload as a snapshot by URL, described
  as not generally recommended. No Marketplace page offers a QCOW2 build.

**Conclusion: confirmed, with that limit.** Muse's finding holds. Before relying on it in writing to anyone,
open the docs once in a browser: `docs.vultr.com`, Platform, **Marketplace Vendor** (the folder in the left
menu), and look for the word QCOW2. (The page title I gave in the first version of this plan came from a search
result and does not match the menu; use the folder.) The search also surfaced a page called "Vultr Marketplace
Application Variables Management" under that folder; it documents two variable types only, User Supplied and
Password, and no drop-down.

**On the adopted security policy:** it says a Qcow2 image package "has been built so the same per-tenant model
can be deployed through the Vultr marketplace". That sentence is true as history and misleading as a route,
because Vultr does not accept the image. Recommendation: since the questionnaire is already submitted and the
policy is adopted, leave both alone now and correct the sentence at the next policy revision to "a first-boot
install script (Vultr Vendor Data) deploys the same model". Founder's call.

## 4. Build review: `vultr/relayshield-vendor-data.sh` and `vultr/app-instructions.md`

**Run here (this container, the pinned commit `770735f`, Python 3.13):**

* The `mcp_proxy` subtree extracts, prunes as the script prunes, and compiles.
* The proxy starts with the script's settings; `/_rs/health` returns 200.
* A clean `tools/call` is forwarded and one hash-chained entry is written to the audit file. The entry stores a
  hash of the arguments, not the arguments.
* With the screening API unreachable the call is allowed and the reason is logged (fail-open, as designed).
* The Caddy gate is the same pattern as the AWS fleet's (`relayshield_hosted_provision.py`), so that open item
  from the Muse summary is closed on paper; the live proof is still T3.4 and T3.5.
* The pinned proxy has no license check, so this is the free build.

**Changed in the script (first pass, `bash -n` clean, validation logic exercised with planted inputs):**

1. Metadata reads now use `curl --fail`. Before, an unset variable could return an error page that the script
   would have taken as the value.
2. `upstream_url` must be one http(s) URL with no spaces or line breaks (a line break would have added a second
   setting to the env file). `rs_api_key` that does not look like a key is ignored with a warning, so a bad
   value cannot silently break keyed screening.
3. New `telemetry` variable, Optional: `counts` enables it; blank, anything else, or unreadable means `off`.

**Second pass, 2026-12-07 (the three recommendations, now done):**

4. **Source download.** Replaced the 98 MB tarball of the whole monorepo with a sparse, hash-verified git fetch of
   `mcp_proxy` only (under 1 MB). The real function, extracted from the script, was run here against the real
   repository: it returns the pinned commit in about a second, and a bad commit id fails with a clear message.
5. **Caddy pinned.** The script installs Caddy 2.11.9 from the release archive and refuses to continue unless its
   SHA-512 matches. The archive was downloaded here and the checksum matched the value the AWS fleet already
   uses. The script's Caddyfile was run on that exact binary here: no token 401, wrong token 401, a token with
   extra characters 401, the right token 200, and the token never appears in Caddy's own log. The unit file omits
   `--environ`, which would print the environment, secrets included, into the journal.
6. **Audit retention.** A logrotate rule rotates the audit file at 50 MB and keeps eight compressed
   generations. The proxy appends to the file by path for every entry, so a rename rotation is safe. UNVERIFIED:
   `logrotate` is not installable in this container, so the rule has not been run; it is on every Ubuntu 24.04
   image and the script also installs it. Check once on the Vultr instance with `logrotate -d`.

**Defect found while testing the audit log, and fixed in the proxy:** after 10,000 entries (the in-memory
window) the chain check reported the chain as broken when nothing was wrong, and the dashboard's `chain_ok`
would have shown false on any busy instance. `mcp_proxy/audit.py` now checks a window that starts mid-chain from
its own first entry, reports `anchored: false` with the window's start, and still catches an edited or deleted
entry. Three new tests; two fail without the fix. **The Vultr script still pins `770735f`, which has the old
behaviour. After this branch is merged, bump `RS_GIT_SHA` to the new `main` commit before the production build.**
The `test_proxy.py` failure `test_no_indicators_allows` predates this change (it fails the same way without it)
and needs network access to the screening API.

**Still open:**

* **`domain` Required.** Sound for the Security story, but a Vultr reviewer deploying the app needs a hostname
  they control. Mention in the submission that any domain with an A record at the instance works.
* **Unverified until Gate 1:** the Vultr metadata path and header, `ufw` behaviour, the apt Caddy package,
  Python 3.12 on Ubuntu 24.04 (tested here on 3.13), and the plan price.

## 5. Gate 1: sandbox test

Use the Muse test plan T3.1 to T3.10 as written, with these corrections and additions:

* **Five variables, not three:** `proxy_token`, `upstream_url`, `rs_api_key`, `domain`, `telemetry` (see
  `vultr/app-instructions.md`). The Muse test plan's "create exactly these three" is out of date.
* **Domain for the test.** Use a throwaway subdomain of `relayshield.net` with a DNS-only (grey cloud) A record
  to the instance IP, created after deploy. The certificate then issues by itself within minutes.
* T3.6 expectation is confirmed locally: a clean call writes one audit entry.
* Add: T3.11 the token appears in no log; T3.12 telemetry value matches what was typed (`counts` or `off`);
  T3.13 an unset or junk `rs_api_key` falls back to keyless; T3.14 plain HTTP redirects to HTTPS.
* Destroy the instance in the same sitting. The cost is about $0.02 an hour on the Muse figures; read it in the
  console.

Token-in-logs check (T3.11), bash on the instance. UNVERIFIED until run on Vultr:

```bash
read -rsp "Paste the proxy token, then press Enter: " T; echo
sudo grep -rIl -F -- "$T" /var/log
unset T
```

EXPECT: no output after the prompt.
STOP IF: any path prints. That file holds the token; fix the script before going on.

## 6. License and monetization, built later

* **Do not wire a license gate into the proxy.** The proxy is public Python source; any check inside it can be
  deleted by whoever runs it. An enforceable license lives where the customer cannot edit it: behind the API
  key, on `api.relayshield.net`. The `rs_api_key` variable already exists, so the Vultr edition is "free tier
  keyless, paid tier with a key", and the key is the license.
* **What a paid key unlocks must be real value,** not a lockout: deeper checks with cached multi-vendor
  reports (already described), higher call limits, and later the managed features. Decide the tiers when the
  first reference customer tells you what they would pay for.
* **Vultr paid BYOL listing:** the customer buys the key from RelayShield, then enters it at deploy. That needs
  the plan-to-key flow (`relayshield_stripe_license.py` and the license service already issue keys) and no new
  Vultr mechanism. Build it after Gate 3.
* **The licensed AWS fleet build is separate** (it has an Ed25519 license file and is not the Vultr build).
  Do not merge the two.
* **OAuth:** keep Bearer as the fallback. The issuer work needs proxy-side token validation (signature against
  the issuer's key set, expiry, audience, scope, token to tenant) and a Caddy change; add an `RS_AUTH_MODE`
  switch only when that is tested. Do not claim OAuth support until then.

## 7. Making the front doors produce reference customers (top of mind)

Reference customers will come from people who find the free firewall and run it. So the work is the funnel:

1. **Measure it.** Telemetry `counts` gives an anonymous install count with no tool data. Recommend asking every
   Vultr deployer to choose it (it is Required, with `counts` recommended in the instructions), and asking
   every GitHub user the same in the README. Without it you cannot tell whether traffic is rising.
2. **Attribute it.** Register `vultr-marketplace` and one key per front door (GitHub README, npm, PyPI) in
   `_SOURCE_BANNERS`, with a test, and link only to `api.relayshield.net/developers?source=...`.
3. **Put the ask where users already are.** Add a short "running this in production? we will set you up and
   feature you" section to the firewall repo README, with the support address. The offer is the same as in
   plan v1 section 8: free setup, named quote in return.
4. **Segment the content to the first target.** Write for AI code editors first (section below in the
   positioning note): one tutorial, one config snippet per editor, one demo of a blocked injected tool result.
5. **Directories.** Keep the existing directory work moving; each listing is a link back to the repo.

## 8. Next steps and who does them

* **ANDREW CLICKS:** deploy the private build per section 5 and send Claude the install log and the T3 results.
* **ANDREW CLICKS:** see section 9, the console steps for the `telemetry` variable and the categories.
* **ANDREW DECIDES:** policy wording at the next revision (section 3), and the Gate 2 status note.
* **CLAUDE DOES (next session):** register the source keys with tests; the README ask for the firewall repo;
  the pin bump after merge. Everything else listed under "Second pass" is done.
* **CLAUDE ALREADY DID:** reviewed the script and app copy, fixed the three items above, committed both under
  `vultr/`. The Muse test plan is not committed (it contains an account address, a ticket number and a person's
  name); the useful parts are in section 5.

## 9. Console steps (ANDREW CLICKS), from Vultr's variables documentation as summarized by search

I cannot see the console, and the docs host is blocked here, so these steps follow the documented pattern and
the Muse test plan. If a screen differs, send a screenshot of it and the exact step gets corrected.

1. Open `console.vultr.com/marketplace/`, then open the RelayShield app profile.
2. Click the **Variables** tab. Choose the type **User Supplied**. Vultr's docs describe only two types, User
   Supplied and Password, so there is no drop-down: the customer types `counts` or leaves it blank.
3. Name: `telemetry`. Label (public, 255 characters at most): `Optional: type counts to share anonymous threat
   counts with RelayShield. Leave blank for off.` Leave Required **off**. Save.
4. Check the other four variables match `vultr/app-instructions.md`: `proxy_token` (Password, length 50),
   `upstream_url` (Required), `rs_api_key` (optional), `domain` (Required).
5. Open **App Instructions** and paste the updated `vultr/app-instructions.md` section (everything under the line
   marked "Paste everything below the line").
6. **Categories:** I found no documentation of a "primary" category, so I cannot promise one exists. Select
   Security first, then Developer Tools, Networking, Monitoring and Software Stacks (up to seven). If the selector
   shows an order, a star or a "primary" marker, put Security in it. Drop Business: this is not a business app.
7. Builds tab: paste the updated `vultr/relayshield-vendor-data.sh` and build. Do not click Make Public.
