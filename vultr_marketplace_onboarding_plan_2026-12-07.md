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
* Vultr has a Security category, and it fits. It is now the primary category.
* The security questionnaire is already submitted. No survey changes are proposed here.
* An OAuth issuer is being built separately and will replace Bearer authorization when complete.
* There is no `answers-2026-11-30.md` in the founder's files, so nothing here relies on it.

## 3. Vultr documentation check (the founder asked for this)

Read through web search summaries of the official pages, not the pages themselves: this container cannot open
`docs.vultr.com` (the host is outside its network allowlist). What the summaries say:

* Two build paths exist: from a snapshot, and from Vendor Data (the "imageless" app, recommended by Vultr).
  The create-build API takes `use_vendor_data`, with `installation_script` and an OS id, or a `snapshot_id`.
* The only QCOW2 mention is in Vultr's migration guide: convert to raw and upload as a snapshot by URL, described
  as not generally recommended. No Marketplace page offers a QCOW2 build.

**Conclusion: confirmed, with that limit.** Muse's finding holds. Before relying on it in writing to anyone,
open the Marketplace guide once in a browser (`docs.vultr.com`, "Vultr Marketplace Vendor Publishing and
Application Setup") and look for the word QCOW2.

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

**Changed in the script (three fixes, 38 changed lines, `bash -n` clean, validation logic exercised with
planted inputs):**

1. Metadata reads now use `curl --fail`. Before, an unset variable could return an error page that the script
   would have taken as the value.
2. `upstream_url` must be one http(s) URL with no spaces or line breaks (a line break would have added a second
   setting to the env file). `rs_api_key` that does not look like a key is ignored with a warning, so a bad
   value cannot silently break keyed screening.
3. New `telemetry` variable: `counts` or `off`. Anything else or unreadable means `off`.

**Not changed, recommended for Gate 2 or later (each is mine to do on request):**

* **Source download.** The script fetches a tarball of the whole monorepo (about 98 MB compressed at the pin) to
  use a 0.6 MB subtree. Recommend a sparse git checkout of `mcp_proxy` that verifies the commit hash. Smaller,
  faster, and integrity-checked. About an hour, but it needs a real instance to test, so do it after Gate 1.
* **Caddy version.** The script takes whatever Ubuntu's package provides; the fleet pins a version and verifies a
  checksum. Recommend the same pin for repeatability.
* **Audit file retention.** The file is append-only with no size or age limit, on an 8 GB disk, and the proxy
  reloads it whole on restart. Recommend a retention rule before any reference customer runs it for weeks.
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
* **ANDREW CLICKS:** in the console, add the `telemetry` variable (Required, User Supplied) and set Security as
  the primary category; paste the updated `vultr/app-instructions.md`.
* **ANDREW DECIDES:** policy wording at the next revision (section 3), and the Gate 2 status note.
* **CLAUDE DOES (next session):** register the source keys with tests; the sparse-checkout, Caddy pin and audit
  retention changes after Gate 1; the README ask for the firewall repo.
* **CLAUDE ALREADY DID:** reviewed the script and app copy, fixed the three items above, committed both under
  `vultr/`. The Muse test plan is not committed (it contains an account address, a ticket number and a person's
  name); the useful parts are in section 5.
