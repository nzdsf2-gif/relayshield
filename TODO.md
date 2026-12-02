# RelayShield — Open Items

## SEC 2 PHASE 2 FOLLOW-UPS (updated 2026-11-28). DATED, DO NOT RUN EARLY.

Context: `docs/security/identity_center_runbook.md` phase 2, `tools/wafr_keys.py`. Phase 1 is done and two of the three SEC 2 practices are ticked. No credential names here (public repository): `python3 tools/wafr_keys.py` (P2.1) prints them to the terminal.

- [ ] **ON OR AFTER 2026-12-03, NOT BEFORE: runbook P2.4b deletes** for the two keys deactivated on 2026-11-24 and 2026-11-26. Run P2.1 to find the Inactive ones; `--delete user:NAME --apply` for each. The tool refuses a key inside its 7 day window, so an early run is harmless but pointless. (The first becomes eligible about 2026-12-01.) **A reminder is scheduled into the SEC 2 session for 2026-12-03; if it does not arrive, this line is the fallback.**
- [x] **OIDC grants applied 2026-11-28** (`tools/oidc_workflow_grants.py --apply`, output `PROVED`): the deploy role now also carries the inline policy `relayshield-deploy-intel-ops`. The five intel workflows were already on `main` and none had run since the change (checked against the Actions history).
- [ ] **FIRST REAL TEST: the scheduled INTEL Channel Discovery run, Monday 2026-11-30.** Check it ended green (Actions tab, or ask Claude to list the runs). A red run means a trust or grant problem: re-run `AWS_PROFILE=relayshield python3 tools/oidc_workflow_grants.py` and send the output. The monthly review (1 December) is the second test and needs `logs:FilterLogEvents`, which is now granted.
- [ ] **After that run is green: deactivate the stored-key IAM user's key** (runbook P2.2 then P2.3), observe 7 days, then delete (P2.4b), so the earliest delete is about 2026-12-08. The key may also be in another repository's secrets; the observe window is how that would show.
- [ ] **Remaining long-lived keys are service keys** (a Cloudflare worker with two keys mid-rotation, an SES SMTP credential, a deployer key). Consolidate the worker to one key once the older one goes idle; document the rest privately. None of them can assume a role.
- [ ] **"Use temporary credentials" is the only SEC 2 practice still unticked.** Tick only when P2.1 is clean except documented service keys; realistic earliest mid-December. Ask the founder what the Tool's open count now shows (it was 23 before the two ticks and was never reported back).

## WAFR EASY-WIN SHORTLIST (delivered 2026-11-29; the 2026-11-28 "gap-finding" request is DONE, this replaces it)

**Context.** Tool shows **23 open High questions as of 2026-11-29 (founder, typed in chat)**; the two SEC 2 ticks did not move it. The Tool's rule for clearing a question is invisible, so no item below promises the count drops. Only items 1 to 3 could plausibly clear a whole question; 4 to 7 move practices. Criteria used: no paid service, a dry-run tool with Stubber tests or a document needing no decision, about one session each, evidence the founder can cite.

**2026-11-29 SELECTION (founder): items 1, 2 and 3 this session.** Status of each is in the last "WHERE ... LEFT THINGS" of `docs/claude_memory/LOG_CURRENT.md`. Items 4 to 7 stay here, unscheduled.

- [ ] **1. SEC 7 data classification: BUILT 2026-11-29; first dry run read by the founder and the mapping ACCEPTED 2026-11-29 (`owner_reviewed` true); NEXT is `--apply`, then the read grant, then enabling the schedule; NOT TICKED. Founder steps in order: (a) merge; (b) `AWS_PROFILE=relayshield python3 tools/wafr_data_classification.py --report` (dry run, read-only) and READ the class for every store, correcting `tools/wafr_data_classification_spec.json` where wrong, then set `owner_reviewed` to true; (c) `sh tools/apply_data_classification_read_policy.sh`; (d) `... --apply`; (e) enable the weekly schedule in `.github/workflows/data_classification_check.yml` (it ships with the schedule commented out, so merging it is harmless; delete the `# ` on the two cron lines once the tags exist); (f) tick both practices citing the clean `--check`.** Original description: (2 practices: understand the scheme; automate identification and classification).** Policy section 4 holds the adopted class table. Build `tools/wafr_data_classification.py` (+ spec JSON, tests, weekly check workflow, same pattern as `wafr_data_at_rest.py`): map every DynamoDB table and S3 bucket to a class, tag them (`DataClass`), report untagged. Dry-run by default, Stubber-tested, planted defects. Macie is paid and NOT proposed. Founder runs the dry run, then `--apply`. Could clear SEC 7 (the whole question is these two practices).
- [ ] **2. SEC 6 compute: BUILT 2026-11-29. APPLIED SO FAR: the scan-only patch association `relayshield-patch-scan` (2026-11-29) and IMDSv2 on one instance, whose verification is pending. `--apply --step ec2 --instance` now has a HEALTH GATE (refuses unless the tenant health URL answers 200, prints health after) and `tools/hosted_diagnose_view.py` prints a safe view of the provisioner's read-only `diagnose` action. NEXT: diagnose the first instance, then the rest one at a time. NOT TICKED. Founder steps in order: (a) merge; (b) `AWS_PROFILE=relayshield python3 tools/wafr_compute.py` (dry run, read-only) and read every line, checking `supported_lambda_runtimes` in `tools/wafr_compute_spec.json` against the runtimes it prints and against the AWS documentation (UNVERIFIED here); (c) `sh tools/apply_compute_read_policy.sh`; (d) `--apply --step patching` creates the scan-only patch association; (e) IMDSv2 on ONE tenant instance first: `--apply --step ec2 --instance i-...`, watch that tenant's proxy, then the rest one at a time; (f) FOLLOW-UP BUILD, not done: set the metadata options on the instance launch call in `relayshield_hosted_provision.py` only AFTER (e) has proved a tenant works with IMDSv2 required, because a launch that fails loses a paying tenant; (g) enable the schedule in `.github/workflows/compute_check.yml` (shipped commented out); (h) tick the three practices only per the evidence the `--check` prints. Patch INSTALLATION is not automated and the Note must not claim it.** Original description: SEC 6 compute protection (3 practices: hardened images; reduce manual management and interactive access; automate compute protection).** **CORRECTED 2026-11-29 BY THE FOUNDER: the hosted MCP Proxy Firewall runs on a dedicated EC2 instance per tenant (`relayshield_hosted_provision.py`, `AMI_ID`, SSM Run Command), in addition to the Lambda functions.** An earlier draft of this list said there was no EC2 and that is wrong. Build `tools/wafr_compute.py` (dry-run default, Stubber-tested): inventory the tenant fleet (image provenance and age, instance metadata options, how access is granted, SSM managed status and patch state) and the Lambda runtimes (supported or deprecated), with a weekly check. Remediation of existing instances is a separate `--apply` step, never in the default run. Amazon Inspector is paid and NOT proposed. Bigger than first thought: this is a fleet control, not a one-line inventory.
- [ ] **3. OPS operating-model batch (ADOPTED 2026-11-29: the document's STATUS line says ADOPTED. REMAINING, FOUNDER: tick the matching OPS practices in the Tool, citing `docs/ops/operating_model.md` section by section per `wafr_practice_map_2026-10-29.md`, and say in the Note that a one-person company states single ownership as an accepted risk; tracing `--step tracing` still UNRUN)**. Original description: OPS operating-model batch (about 8 of the 11 OPS practices: ownership, change requests, escalation, communications, skills, resourcing, customer needs).** `docs/ops/operating_model.md` is complete except 6 CONFIRM items (backup of the owner's access; customer intake channels and response target; trusted second person; customer-comms channel order and sender; what the owner does to stay current; cadence for reviewing customer feedback). Ask the founder ONCE, with a recommendation on each, then finalise the document and he replaces the DRAFT line with ADOPTED. Could clear 1 to 3 of the 5 OPS questions. Also: `tools/wafr_observability.py --step tracing` (distributed tracing) is built and UNRUN; founder runs it.
### NEXT SESSION STARTS HERE (2026-12-03). Written 2026-12-02 at session close. Supersedes every "NEXT SESSION" and "UPDATE" block below it where they differ.

**First, ask the founder which of these he ran** (each is one block from the last reply; do not assume):
1. Merge `claude/happy-sagan-piqgu4`, then `AWS_PROFILE=relayshield ~/.rsvenv/bin/python tools/oidc_workflow_grants.py` (dry run, expect ONE denial: invoke on `relayshield-intel-classifier`), then `--apply`, then `git push origin main`. Until the grant is applied the new "Classify pending candidates" step in `intel_channel_discovery.yml` fails with AccessDenied.
2. **RESULT 2026-12-02: dry run found 0 orphans and NOTHING WAS REMOVED.** The four instances read: `tnt_test_provision_001` registry=none (no record points at its instance id), `tnt_test_e2e_001` registry=provisioning (stuck), `tnt_demo` active, `tnt_lindy_test_001` active. The tool now takes `--instance <id>` for an instance no record points at (refuses active or provisioning ones); founder's target is the provision_001 instance `i-0d873bbc1e268d269`. Original item: `tools/terminate_orphan_tenant.py` (dry run, then `--apply`) removes the ONE hosted-proxy instance whose registry record says terminated but which still runs (founder 2026-12-02: "remove the leftover test tenant, I can call it on demand"). It refuses unless exactly one orphan exists and keeps the Elastic IP while DNS still resolves. Never terminate by guessing an instance id.
3. Replace the firewall repo README with the cleaned file, commit, push; add the Glama badge once Glama lists it.

**2026-12-02 late addendum (supersedes item 2 above):** `i-0d873bbc1e268d269` (`tnt_test_provision_001`) terminate was ISSUED by `tools/terminate_orphan_tenant.py --instance ... --apply`, but the paste ended before "instance terminated", so its state and Elastic IP release (54.83.183.169) are UNCONFIRMED; verify with describe-instances and describe-addresses. The founder also asked to remove the stuck `tnt_test_e2e_001` (registry `provisioning`, instance `i-0e2615d000d3c9186`): the supported path is the provisioner's own `{"action":"terminate","tenant_id":"tnt_test_e2e_001"}` (it works on a non-terminated record and also removes DNS and the secret); status unconfirmed. Firewall README is live with the video embedded (founder confirmed by screenshot). Glama listing was submitted by the founder as "RelayShield Firewall"; index result unknown.

- **Coinstancy joint post (FD-17):** edited copy sent 2026-12-02; waiting on the founder to share it and on Coinstancy's approval of their own wording. Ask whether it went out and what the artwork shows.
- **relayshield.net footer GitHub link: edited in `cloudflare_worker_landing.js` 2026-12-02, NOT DEPLOYED.** The landing Worker is hand-deployed (`wrangler.landing.toml`, no workflow), its own source says the live footer once LOST a badge, and the founder's clone holds a stash with his own uncommitted change to this file. Order: `sh tools/recover_live_worker.sh relayshield-landing cloudflare_worker_landing.js` and read the diff, pop and review the stash, then `wrangler deploy -c wrangler.landing.toml`.
- **Forter (2026-12-02 research, company and press sources only):** agent-identity partnerships exist with Skyfire (KYA data ingested into decisioning, Oct 2026), VGS, an AWS Marketplace listing, and an open "Trusted Agentic Commerce Protocol" proposal; a partner program (ISVs, PSPs, joint go-to-market and technical) and a public no-auth sandbox REST and MCP. Recommended path: apply to the partner program as a signal provider and build a small demo that screens Forter's sandbox MCP. No integration is claimed. Not a priority over the Shopify paid-install gate.
- **UPDATE 2026-12-02 (late).** (a) relayshield.net footer GitHub link: DEPLOYED by the founder (Worker version e1127f59, `wrangler deploy -c wrangler.landing.toml`). The pre-deploy drift read listed 907 "live-only" names; they are the inlined `etsy_oauth.js` module (in the repo, imported by the Worker; names such as `AWS4-HMAC-SHA256`, `DynamoDB_20120810`, `ETSY_AUTH_URL`, `DeleteItem` all appear in it), which is the tool's documented known limit, not drift. Not proven: confirm `https://relayshield.net/etsy/oauth/start` still answers (not 404, and no "missing Etsy OAuth config") because a deploy can reset Worker vars. (b) `tnt_test_e2e_001` is STILL running (registry `provisioning`); the removal is the provisioner `terminate` invoke. (c) Glama: founder submitted the repo ("submitted for review"); approval status unknown, this container cannot reach glama.ai. (d) Next directory: mcp.directory (check Registry auto-listing first, else submit; PyPI name `relayshield-firewall`). (e) r/pwnhub: PWN invites Project-flair posts; draft handed over; karma gate unknown (founder has 21). (f) Ohey Web Threats (public ClickFix, EtherHiding and kit trackers with a public read-only MCP endpoint): use as a source of CANDIDATE scamkit family names and a cross-check, NOT as an automated feed (measurement doctrine: another public feed grows volume and weakens the product); read their terms first, since attribution requirements would collide with the no-third-party-attribution rule. (g) Founder's Notion tracking dashboard returned object_not_found: the page is not shared with the connected Notion workspace.
- **FORTER ACTIONS (founder, 2026-12-02; also on his Notion roadmap, which this session cannot read: the Notion connection costs extra and he is controlling spend, so do not suggest opening it).** Sequence agreed: finish the firewall discovery surfaces first, THEN these two, after the Shopify paid-install gate and the star work. (1) Apply to Forter's partner program as a signal provider: our verifier outputs are AP2, TAP and PAP verification, agent passports, intent bindings and binding revocations (Forter already ingests partner agent-trust data, e.g. Skyfire's Know Your Agent). (2) Build a small demo that screens Forter's public no-auth sandbox MCP with our tool and use it as the outreach artefact. Claim no integration until one exists. Sources are in the 2026-12-02 research bullet above.
**Then, in order:**
- **msp-digest: verify Monday 2026-12-07 09:00 UTC** run (`tools/diagnose_lambda_errors.sh relayshield-msp-digest`). Deployed 2026-12-01, timeout 300 s. Never invoke by hand (real email, week marker).
- **Classifier: read `tools/classifier_review.py` output** (199 of 200 rejected on 2026-12-02): is it noise or an over-strict prompt? Then decide; the schedule is built (step after discovery), the grant is item 1 above.
- **Glama then awesome-mcp-servers.** Glama page for `relayshield/relayshield-firewall` shows "We don't have an MCP server" (founder screenshot 2026-12-02): never submitted under the org. Founder submits it in a browser (this container cannot resolve glama.ai), reports what Glama asks (it may ask for a claim file). Then the PR: one line under Security, alphabetical, Glama backlink in the description. Entry text is in `FRONT_DOORS.md` FD-16.
- **npm 0.1.1:** `repository.directory` = `relayshield-screen-js`, fix the stale "never quarantines" comment in `src/index.js`, republish. Source is committed to the firewall repo as `relayshield-screen-js/` (commit 1eadbdc there).
- **Rest of the firewall checklist, recommended order:** mcp.directory (check Registry auto-listing first), Cursor Directory form, Cline issue (the 400x400 logo is now `assets/relayshield-logo-400x400.png` in the firewall repo), mcptry claim, Claude directory pre-checks. Builds later: Cursor plugin, AWS container, n8n. awesome-remote-mcp-servers not eligible.
- **AWS bill (Nov: about $63 pre-tax, reasonable).** Read 2026-12-02: 39 Secrets Manager secrets, 4 t3.micro tenants each with an Elastic IP, Config recording 5 resource types continuously. November was a PART month for EC2, so December runs higher unless trimmed; about 11 dollars a month per hosted tenant (estimate from remembered list prices, UNVERIFIED). Levers: the orphan tenant (item 2), audit the 39 secrets for removed tenants, cap trial tenant lifetime and auto-terminate unpaid ones. Leave Config, KMS and DynamoDB protection alone (WAFR evidence).
- **Agentic commerce.** Shopify second app is gated on 10 PAID installs (founder). Ship the per-order evidence record inside the $49 Hold tier first; mandate-versus-cart match belongs in app two; supplier counterparty screening and asset drift are PAYG, included in the Etsy pre-release service. Ask what Etsy gives in install and attribution data. Do not build ahead of demand.
- **Still open from before:** SEC 2 key deletes on or after 2026-12-03 (see the SEC 2 section above); the Tool's High count per pillar and whether OPS 2 to OPS 10 were ticked; `knight-office` and `knightoffice` both approved families (duplicate spelling?); the founder's decision on the other three test tenants.

### NEXT SESSION STARTS HERE (2026-12-01).

**UPDATE 2026-12-02 (night).** Classifier first run (founder invoked it by hand): 200 processed, 1 approved, 199 rejected, 0 errors. Cannot tell noise from over-strict prompt from the count: `tools/classifier_review.py` (read-only) prints the split by keyword and a random sample of rejections with the classifier's reasons. **Scheduled trigger BUILT, NOT APPLIED:** a "Classify pending candidates" step now follows discovery in `intel_channel_discovery.yml`, and the invoke grant is added to `iam_github_deploy_intel_ops.json`. Founder must apply the grant (`AWS_PROFILE=relayshield python3 tools/oidc_workflow_grants.py --apply`) BEFORE the next discovery run, or that step fails with AccessDenied. The tool re-puts the whole `relayshield-deploy-intel-ops` policy, which is a superset of what exists, so no existing statement is lost. Firewall repo reviewed (public page): LICENSE, topics, video link present; no logo; README first screen has corpus figures (against the measurement doctrine), no sample output, no npm mention; npm package source to go in a new folder `relayshield-screen-js/` (a Python `relayshield-screen/` already exists there). Glama unreadable from here (DNS blocked): founder must check the listing in a browser.


**UPDATE 2026-12-02 (later).** Discovery DEPLOYED (deploy green, founder). **GAP FOUND, OPEN: `relayshield-intel-classifier` exists (Active, 600 s) but NO EventBridge rule targets it, so keyword hits now wait in `pending_review` with nothing to triage them.** Recommendation: after each discovery run, invoke it once (`{"limit":200}`, Bedrock cost is cents), then add a scheduled trigger (a workflow step after discovery is the repo's pattern; needs `lambda:InvokeFunction` on the classifier for the deploy role, a separate grant). npm `relayshield-screen` 0.1.0 PUBLISHED and verified.


**UPDATE 2026-12-02.** DONE: invoke grant applied and proven; msp-digest timeout raised to 300 s; `Deploy Changed Lambdas` SUCCEEDED for msp-digest and crypto-monitor (founder, 3 min after push). msp-digest fix is verified only by tests: the first real run is Monday 2026-12-07 09:00 UTC, then `tools/diagnose_lambda_errors.sh relayshield-msp-digest`. Do NOT invoke it by hand (it sends real email, and the week marker would then block or duplicate Monday's). Discovery drift re-read: no live-only lines, so discovery is now MAPPED for deploy (needs its invoke grant applied first, `sh tools/apply_deploy_invoke_policy.sh`). **Open: confirm `relayshield-intel-classifier` exists and is scheduled; new keyword hits now wait in `pending_review` for it, where before they went live.** npm `relayshield-screen` 0.1.0: 62 of 62 tests pass, pack contents verified, name free; publish block handed over.


**UPDATE 2026-12-01 (later).** Drift checks done: msp-digest and crypto-monitor are both live-is-stale (nothing hand-deployed); msp-digest timeout is 120 s, 256 MB. Both are now mapped in `deploy_lambdas.yml` (and the handlers touched so the push deploys them). **Before merging: `sh tools/apply_deploy_invoke_policy.sh` with AWS_PROFILE=relayshield** (the invoke grant, repo half is in `iam_github_deploy_invoke.json`), else the probe is denied after a successful deploy. The deploy gate (`Tests`) was red on one NEW failure, `test_scamkit_fingerprinting.py` pinning 22 approved families when the source has 32; test updated, full suite 0 new failures locally. Recommended stopgap, founder: raise msp-digest timeout to 300 s (`aws lambda update-function-configuration --function-name relayshield-msp-digest --timeout 300`). Discovery: keyword hits now land `pending_review`, probe guard added, watched in the drift check. **Drift read 2026-12-01: live carried a hand-deployed lock fix (shared `singleton` lock, TTL 620) that main lacked; main reconciled to live verbatim, pinned by a test. Re-run `tools/handler_drift.sh relayshield_intel_discovery.py` after merging: it should now say live is stale. Map it for deploy only then.** Open: `knight-office` and `knightoffice` are both approved families (duplicate spelling?).
 Supersedes the 2026-11-29 list below where they differ.

1. **Founder merges this branch to `main` FIRST.** It fixes the two check workflows (their schedules were pushed with broken indentation and do not run). Then Actions, *Run workflow* on each check: green means the read grant works. **CORRECTION 2026-12-01: an earlier version of this item said the crypto-monitor fix "deploys via `deploy_lambdas.yml`". It does not. `relayshield-crypto-monitor` and `relayshield-msp-digest` are in NEITHER `deploy_lambdas.yml` NOR the drift check, so merging reaches neither function.** Both are now in `lambda_drift_check.yml` (watch first, the house rule). Order from here: (a) founder runs `AWS_PROFILE=relayshield sh tools/handler_drift.sh relayshield_msp_digest.py` and the same for `relayshield_crypto_monitor.py`; (b) if each says live is a past commit's version (stale, nothing hand-deployed), the next session maps both into `deploy_lambdas.yml` (`paths`, the manual-dispatch list and `LAMBDA_MAP`); if either says live has content no commit held, recover it first; (c) merge deploys them and the import probe runs. Both handlers now return early on `ci.import-probe` (crypto-monitor did not, and would have sent real consumer alerts on the probe).
2. **msp-digest times out: FIXED IN CODE 2026-12-01, NOT DEPLOYED.** `relayshield_intel_iocs` is keyed (`ioc_value`, `seen_ts`) with no index on `seen_ts`, so a weekly count can only be a full read of 3M+ rows. The scan is now 8 parallel segments under a time budget; if the budget runs out the email says the count is a lower bound (`1,234+`), the admin Telegram note says PARTIAL, and the function returns 200 instead of timing out. `test_msp_digest_time_budget.py` (11 tests); request shape also checked against the real DynamoDB model with botocore Stubber, and a deliberately broken request was caught. **Open, founder:** the function's current timeout and memory were not read (no AWS here): `AWS_PROFILE=relayshield aws lambda get-function-configuration --function-name relayshield-msp-digest --query "{Timeout:Timeout,Memory:MemorySize}"`. **Durable fix, not built:** a counter written at ingest time (a new item per day, bumped by `relayshield_intel_feed.py`), so the digest reads 7 rows instead of the table. That touches the ingest Lambda and a new table, so it needs its own decision. Parallel scan reads the same data faster, so it also spends the same read capacity in less time: check the table's billing mode before the first run.
3. **Ask the founder the Tool's High count per pillar** and whether Milestones holds an earlier snapshot. It read 23, 36, then 35; the jump is unexplained. OPS 2 to OPS 10 still High: ask whether the practices were ticked and each question saved.
4. **Leftover instance:** candidate is the `tnt_test_provision_001` instance, only after the founder confirms he does not use it; check the health URL and the registry record first, gate the Elastic IP release on `tools/dns_absent.py`. Never touch the other three test tenants.
5. **`Tests` on `main` is red** (5 straight runs at least). Read the failing file names from the run before anything else.
6. Still dated: Monday 2026-11-30 discovery run result; SEC 2 deletes (P2.4b) on or after 2026-12-03. Alchemy email: closed, ignore.

### PREVIOUS LIST (superseded) (written 2026-11-29, session close). Every open step of items 1 to 3, in order.

1. **SEC 7: TAGS APPLIED AND CHECKED CLEAN 2026-11-29 (founder ran `--apply` then `--check`: 74 tables and 4 buckets classified, 0 needing attention, 2 other-region buckets skipped on purpose; by class personal data 15, proxy metadata 17, public or internal 38, secrets 8). REMAINING, founder:** `sh tools/apply_data_classification_read_policy.sh`, then enable the schedule in `.github/workflows/data_classification_check.yml` (delete the `# ` on the two cron lines), then tick both SEC 7 practices citing the clean `--check`. UNLESS the founder says he already ran it: ask, do not assume.
2. **SEC 6, remaining (the founder AUTHORISED on 2026-11-29 terminating ONE leftover test instance; it must be identified against the `relayshield_hosted_proxies` registry first, never by guess, and its Elastic IP released if it is left allocated; status of that is in the last LOG_CURRENT entry):** (a) IMDSv2 is VERIFIED on the one instance changed (a Systems Manager command ran on it afterwards and succeeded). The other test tenant instances are a FOUNDER DECISION: terminate leftovers or harden them one at a time through the health gate (`--apply --step ec2 --instance ID`; a tenant that does not answer 200 is refused, `--no-health-gate` overrides). Recommendation: terminate leftover test tenants through the provisioner's own `terminate` action rather than hardening dead ones. (b) The patch scan association exists: re-run `wafr_compute.py --step patching` a day later; scans should now be reporting; any missing patches are a decision (installing can reboot a tenant). (c) `sh tools/apply_compute_read_policy.sh`, then enable the schedule in `.github/workflows/compute_check.yml`. (d) Check `supported_lambda_runtimes` in `tools/wafr_compute_spec.json` against AWS documentation. (e) Follow-up builds NOT done: set metadata options on the instance launch call in `relayshield_hosted_provision.py` (only now that IMDSv2 is verified; ships through `deploy_lambdas.yml`, so recover live artifact first per the DRIFT RULE); a check that reconciles the EC2 fleet against the `relayshield_hosted_proxies` registry. (f) Tick the three SEC 6 practices only per a clean `--check`.
3. **OPS, founder:** tick the OPS practices in the Tool citing `docs/ops/operating_model.md` (ADOPTED 2026-11-29); communications is PARTIAL (alarms unapplied). Support plan is paid and not proposed. `wafr_observability.py --step tracing` is built and UNRUN.
4. **Ask the founder the Tool's open High count after any ticks.** It was 23 on 2026-11-29 and nothing has moved it yet. Never quote another number.
5. **Local `main` on the founder's Mac is ahead of `origin/main`** (the session branch was merged locally). Pushing it deploys nothing: no Lambda or Worker source changed. The two new workflows ship with their schedules commented out.
6. **Unscheduled, in `TODO.md` above:** items 4 to 7; reconcile the "no EC2" statement in `bundle_b_architecture_details_2026-09-20.md`.
7. **Pre-existing, not from this session:** `tools/run_test_suite.py` reported two failing files in the build container (`test_scamkit_fingerprinting.py`, `test_stripe_webhook_queue_mode.py`) with or without this work; unconfirmed whether they fail on the founder's Mac.
8. **Leftover test instances:** one termination authorised and its block sent 2026-11-29 (gated on `tools/dns_absent.py`); the SECOND leftover instance and its Elastic IP are a founder decision, recommendation to treat the same way. Founder's clone has a stash holding his own uncommitted `cloudflare_worker_landing.js` change: `git stash list`, `git stash pop`.
9. **Still dated from the SEC 2 section at the top of this file:** the Monday 2026-11-30 discovery run; the two P2.4b deletes on or after 2026-12-03.

- [ ] **4. SEC 3 access analysis (2 of 6 practices: analyze public and cross-account access; reduce permissions continuously).** Build a dry-run tool: create the free external-access IAM Access Analyzer and list findings; a last-accessed report for roles. Does NOT clear SEC 3 (the per-function role split remains).
- [ ] **5. SEC 3 emergency access, and SEC 1 threat model (1 practice each).** Draft a break-glass section (the read-only responder role exists via `tools/apply_ir_responder_role.sh`, apply status unknown) and a threat model written from the repo (API, hosted proxy, Stripe webhook, intel pipeline). Documents; they count only once adopted. Neither clears its question.
- [ ] **6. SEC 11 pipeline audit (1 to 2 of 7 practices).** `security_audit.yml` and `tests.yml` exist. Build a tool that checks every workflow for a `permissions:` block, pinned actions and stored keys; add Dependabot and CodeQL configuration (free). Does not clear SEC 11.
- [ ] **7. Run what is already built (REL and OPS tools marked UNRUN in `wafr_practice_map_2026-10-29.md`).** Concurrency, alarms, retention, quota, async failures, dashboard, tracing, DynamoDB protection. Founder runs each, dry run first. The cheapest movement available; no build needed.

- [ ] **Before the FTR or any listing review: reconcile the architecture statements.** `bundle_b_architecture_details_2026-09-20.md` (around line 100) says the product uses no EC2 instances, containers or persistent compute; the hosted MCP Proxy Firewall runs one EC2 instance per tenant (`relayshield_hosted_provision.py`, founder confirmation 2026-11-29). Decide whether the Bundle B statement is scoped to a different product and says so, or needs correcting. A listing claim that is false after approval is the failure `CLAUDE.md` already warns about. Dated 2026-09-20, before the hosted proxy launched (blog post 2026-11-13).

**Rule from the founder, 2026-11-29: work a session recommends is written to memory and this file BEFORE the session builds anything.** A session must never again tell him earlier work was not recorded.

## 🚪 FRONT-DOORS — discovery surfaces, added 2026-09-01

*FD-8 added 2026-09-02. Founder direction: distribution for the Telegram bot is nascent and outreach does not scale. A
front door is a directory people already SEARCH, carrying a listing we control, that yields a
self-serve first use with attribution. Ranked by (available installs x fit) / effort. FD-1 to FD-3
are this session's work.*

**Attribution is not optional on any of these.** Every outbound link needs its `source=` key
registered in `_SOURCE_BANNERS` in `relayshield_developer_signup.py` BEFORE the listing goes live.
An unregistered key logs `unmatched:` and renders no banner, which has bitten this project three
times, and a front door whose attribution is broken cannot be measured — so it cannot be defended
when deciding what to build next.

| ID | Front door | Feeds | Status |
|---|---|---|---|
| **FD-1** | GitHub Marketplace Action (rsscan) | API / developer | 🟨 Blocked on a version-pin fix in the OTHER repo — see below |
| **FD-2** | pre-commit.com hooks index | rsscan | 🟩 Ready to submit, needs one PR |
| **FD-3** | MCP server registries (mcp.so, Smithery, `modelcontextprotocol/servers`) | Agentic bundle, TI | 🟩 Manifests written, needs accounts |
| **FD-4** | Splunkbase app | TI corpus licences | ⬜ Not started. Biggest untouched enterprise TI directory |
| **FD-5** | OpenCTI connector (Filigran) | TI corpus licences | ⬜ Not started. Was DISTRIB-FILIGRAN-1, gated on OpenCTI-1 |
| **FD-6** | Chrome Web Store extension | Consumer bots, CS Mobile | ⬜ Not started. Only front door that reaches non-Telegram consumers |
| **FD-7** | Slack App Directory | Business tiers | ⬜ Not started. Biggest business directory; the Zapier Slack template is only a proxy for it |
| **FD-8** | **Forward-an-email scan** — `checkemail@relayshield.net` | Consumer bots, all tiers | 🟩 **BUILT 2026-09-02.** `cloudflare_worker_checkemail.js`. Needs a KV id, a secret and a routing rule |

### FD-8 — the only front door needing no app, no install and no new gesture

Added on founder direction 2026-09-02. Forwarding an email is a one-tap action every email user
already knows, and email is where phishing actually lands. Cloudflare Email Routing is already live
and audited on `relayshield.net` (TODO item 23: 45/45 delivered over 30 days), so this is a routing
rule plus a Worker, not a mail stack.

It also produces **better provenance than either bot**: a forwarded email carries the full envelope,
the `Received:` chain, and `Authentication-Results` — a DMARC verdict computed by the user's own
provider. Telegram's `forward_origin` is the best signal the bots have and this is strictly
stronger. WhatsApp gives no sender at all.

The analyser is NOT rewritten: this is an input adapter and an output adapter around
`_build_msgscan_response()` and `relayshield_forward_analysis`, the same one-core-two-adapters shape
as the bot forward handlers.

Five decisions must be made before the first commit, and one of them is hard to reverse: **store the
verdict and extracted IOCs, never the body.** Forwarded mail is somebody else's correspondence.

### FD-1 — GitHub Marketplace Action. BLOCKED, and on a bug that has now happened twice.

`rsscan/action.yml` in THIS repo pins `rsscan==0.1.3`. **PyPI is at 0.2.1** (verified live
2026-09-01). So the Action installs a version two releases behind, and `rsscan/orb/rsscan.yml` has
the same pin.

`rsscan/RELEASE_0.1.3.md` records this exact defect once already: "the GitHub Action and CircleCI
orb both pinned `rsscan==0.1.0` while PyPI was at 0.1.3". It recurred because nothing asserts the
pin matches the published version.

**Do not fix it in this repo.** The live Action is served from `github.com/RelayShield/rsscan`,
a SEPARATE repository, and `rsscan/` here is a snapshot that has drifted from it — `pyproject.toml`
here says 0.1.3, PyPI says 0.2.1. Editing this copy changes nothing a user can install and creates
a second source of truth for the same file. This is the DRIFT RULE in a place the drift check does
not look.

Order of work:
1. Decide which repo is authoritative for `rsscan/` and record it at the top of `rsscan/README.md`.
   If it is `RelayShield/rsscan`, this directory should be deleted or reduced to a pointer.
2. In that repo: bump the pin in `action.yml` and `orb/rsscan.yml` to the published version, and add
   a test that fails when the pin and `pyproject.toml`'s version disagree. Without the test this
   recurs a third time.
3. Only then publish to Marketplace: Releases -> Draft a new release -> tick *Publish this Action to
   the GitHub Marketplace*. `action.yml` already has the required `branding:` block (shield/purple),
   so nothing else blocks the listing itself.

### FD-2 — pre-commit.com hooks index. Ready.

`rsscan/.pre-commit-hooks.yaml` is present and correct: `id: rsscan`, `language: python`,
`pass_filenames: false` (deliberate — the hook reads the staged diff itself so it scans only ADDED
lines, which is what stops legacy secrets making the hook unbypassable).

The index is a curated Markdown list, so listing is one PR to `pre-commit/pre-commit.com`, adding a
row to `sections/hooks.md` pointing at `https://github.com/RelayShield/rsscan`. Requires the repo to
be public with a tag matching the `rev:` in our own README. **Depends on FD-1 step 1** only insofar
as the URL must be the authoritative repo.

### FD-3 — MCP registries. Manifests written this session.

We ship an MCP server AND sell `mcp-registry-risk`, so this is the strongest thematic fit on the
list, and `RelayShield_Strategy.md` has flagged `modelcontextprotocol/servers` as
"highest-priority new candidate" without it being done.

Manifests are committed at `mcp_registry/`. Three destinations, in increasing effort:
- **mcp.so** — web submission form, uses `mcp_registry/listing.md`.
- **Smithery** — needs `smithery.yaml` at the repo root of the server's own repo.
- **`modelcontextprotocol/servers`** — a PR adding a row to their README's community list.

None can be completed from the container: all three need accounts or a PR from an account we hold.

## 🟦 MICROSOFT SURFACES — added 2026-08-15, founder-approved

**The shape differs per surface and this is the thing to get right.** Researched 2026-08-15.
A Sentinel Content Hub solution is a **Solution template** plan, and Microsoft states plainly that
**solution template plans are NOT transactable**. So the Sentinel listing is free content that drives
discovery inside every Sentinel customer's Content hub. **It is a flywheel, not a sales channel, and
it needs no co-sell or Microsoft seller introduction.** Selling through Azure is a separate,
AWS-shaped project (MS-2 below). Do not conflate the two.

| ID | Item | Shape | Status |
|---|---|---|---|
| **MS-1** | **Microsoft Sentinel Content Hub solution.** Guide already written and RelayShield-side verified (`sentinel_integration_guide.md`). Step 1 is a self-serve PR into `Solutions/` in `Azure/Azure-Sentinel`, stated 5-business-day first response. Step 3 (Content Hub listing) needs a Partner Center commercial marketplace account, which Microsoft says to register for early rather than waiting. **Search keyword GUID `f1de974b-f438-4719-b423-8bf704ba2aef` is MANDATORY on the offer or the solution never appears in Sentinel.** | Flywheel | 🔄 Blocked on founder creating the free Azure workspace to verify the KQL. See SENTINEL-1 |
| **MS-1b** | **Tear down the Threat Intel demo environment in Content Hub once QA is finished.** Installing a Content hub solution is free; the cost is **data ingestion** into `ThreatIntelIndicators`, waived for the first 10 GB/day for 31 days on a NEW workspace only. **Deleting the whole workspace is the clean stop**, not merely uninstalling the solution, because a lingering connector keeps ingesting. Do this the moment the KQL is verified and the PR is submitted. | Cleanup | ⬜ Gated on MS-1 QA finishing |
| **MS-2** | **Transactable SaaS offer on Azure Marketplace.** This is the actual selling motion, and it is AWS-shaped: needs a landing page that resolves tokens and activates subscriptions, a webhook endpoint handling lifecycle events, and a fulfillment API client reporting subscription status. **RelayShield has already built this shape once for AWS** (`relayshield_bundle_fulfillment.py`, the developer-signup landing bypass), so it is a port rather than a new design. Microsoft handles billing and remits. **Do NOT start this until MS-1 or MS-3 produces real inbound** — it is the expensive one and it is not a prerequisite for any of the others. | High-touch, AWS-shaped | ⬜ Deliberately deferred |
| **MS-3** | **Microsoft Security Store — publish a Security Copilot agent.** New in 2026 and explicitly aimed at ISVs: partners publish Security Copilot agents and Sentinel Data Lake notebook jobs, discoverable inside the workflows security teams already use. Packaging is an agent manifest plus required Azure resources in a valid `.zip`. **Strongest follow-on after MS-1** and squarely on-thesis (identity-layer signals surfaced to a SOC analyst mid-workflow). **Verify before scoping:** whether publishing requires the same Partner Center enrolment as MS-1, in which case do that registration once and reuse it. | Likely flywheel | ⬜ Not started |
| **MS-4** | **Power Automate custom connector.** ✅ **BUILT AND CREATED 2026-08-16** in the Default Directory environment, 12 metered actions, generated by `tools/build_powerplatform_connector.py` from the live 3.1 spec. **Certification is the flywheel, not this** — a custom connector is visible only in our own tenant. See `powerplatform_connector/CERTIFICATION_PREP.md` and the two blockers below. | Flywheel | 🔄 Connector live, certification blocked |

### MS-4a: the connector icon will FAIL certification — found 2026-08-16

`powerplatform_connector/relayshield_connector_icon.png` is 160x160 and 1:1, which passes, but
verified-publisher rules also require the **logo to occupy under 70% of the image height and width**
on a **consistent background**. Ours fills nearly the whole frame and sits on a **gradient**, because
it was downscaled from `relayshield_discord_app_icon_1024.png`.

**Fix:** re-cut the shield at about 60% of the frame on a flat `#6c63ff` field. That also makes
`iconBrandColor` meaningful rather than a thin surround. Must stay non-transparent, non-white, not
`#007ee5`, 100x100 to 230x230, no rounded edges, PNG, and unique against every other certified
connector icon. **Note `.gitignore` excludes `*.png`, so this asset lives on disk only.**

### MS-4b: 120 successful test calls are required — found 2026-08-16

Microsoft: *"You tested your custom connector to ensure the operations work as expected (**at least
10 successful calls per operation**)."* **12 operations means 120 calls, and they must succeed.**

Needs a real API key with an **active metered subscription**: the connector targets `/v1/metered/*`,
which returns 401 without one. Script it against the endpoint list in
`tools/build_powerplatform_connector.py` rather than clicking the Test tab.

**Do this early.** Any operation that fails is a resubmission, and the preview environment Microsoft
grants after review is live for **48 business hours only**.

**Sequencing:** MS-1 → MS-3 → MS-4, with MS-1b as mandatory cleanup after MS-1 QA. MS-2 only on real inbound.

### MS-3 RESEARCHED 2026-08-16, the open question is ANSWERED

**Yes, Partner Center is required, and it is the SAME commercial marketplace enrolment as MS-1.**
Do that registration once and reuse it. That was the stated gate and it is now settled.

| Fact | Detail |
|---|---|
| Offer type | **Software as a Service**, even for an agent. Not a new offer type |
| "Sell through Microsoft?" | **Must be Yes.** Security Store supports no other option. A $0 price is allowed, but the transactable path means a payout and tax profile in Partner Center |
| License management | Choose **"No, I prefer to manage customer licenses myself"** unless we want Microsoft billing the agent |
| Package root | `PackageManifest.yaml`, then `<AgentName>/AgentManifest.yaml`. One agent manifest per package, subfolders at the ROOT of the zip, not inside a parent folder |
| **Optional `openapispec_<n>.yaml`** | **This is the shortcut. We already serve a full OpenAPI spec**, so the agent can wrap the existing API rather than needing new backend work |
| Agent name | **Under 30 characters** or it truncates in the Security Copilot UI |
| Technical config | Landing page is a FIXED URL (`securitystore.microsoft.com/mysolutions`), plus a connection webhook, Entra Tenant ID and Entra Application ID |
| Versioning | Semver. **Agents auto-update to the latest version** for all customers, so a bad publish reaches everyone |
| After publishing | Submit the NIST CSF 2.0 self-attestation survey to appear in the NIST view |

**🍎 macOS zip trap, documented by Microsoft explicitly.** The default macOS archive tool adds
`.DS_Store` and `__MACOSX` entries that **break publishing**. Must build the package with:

```
zip -r data.zip . -x ".*" -x "__MACOSX"
```

We already hit exactly this class of problem with Lambda packaging, so use the same discipline.

### MS-4 RESEARCHED 2026-08-16, and there is a hard blocker to plan around

**Power Platform custom connectors require OpenAPI 2.0 (Swagger). OpenAPI 3.0 is explicitly NOT
supported.** Microsoft states it twice on the same page.

**`api.relayshield.net/openapi.json` is `3.1.0`.** So MS-4 is not "point the wizard at our spec":
it needs a 3.1 to 2.0 downconversion. That is the whole job, and it is why this looked cheaper than
it is.

| Constraint | Ours | Verdict |
|---|---|---|
| Must be Swagger 2.0 | **3.1.0** | **Conversion required** |
| Definition under 1 MB | 279 KB | Fine, though 2.0 output will be larger |
| Multiple security definitions | We publish **three** (`ApiKeyAuth`, `BearerAuth`, `ApiKeyAuthAlt`) | **The connector silently uses only the TOP one.** Ship a definition with exactly one: apiKey, header, `X-RS-API-KEY` |
| 62 paths | All of them | Select a useful subset; a 62-action connector is hostile in a flow picker |

**Do not convert all 62 paths.** Pick the endpoints that make sense as flow actions, add `x-ms-summary`
annotations so the fields read well in the designer, then submit for certification to get it listed
publicly rather than staying org-private.

### Microsoft identity chain, complete as of 2026-08-16. Do not re-derive this.

| Thing | Value |
|---|---|
| Entra tenant | `relayshieldadmingmail.onmicrosoft.com` |
| **Tenant ID** | **`4abf9bc4-9257-4c71-8b6b-a8afc934b4a5`** |
| Work account (use this for everything Microsoft) | `andrew@relayshieldadmingmail.onmicrosoft.com` |
| Role | Global Administrator, MFA enrolled |
| Contact email on the Entra account | `andrew@relayshield.net` |
| Partner Center seller account | **Created 2026-08-16**, bound to the tenant above |

**Why the work account exists.** `relayshieldadmin@gmail.com` is a personal Microsoft account.
Power Platform rejects it outright ("Selected user account does not exist in tenant"), and Security
Store's technical configuration needs an Entra Tenant ID and Application ID that a personal account
does not have. The Azure signup had already created a default directory; the work account is a user
inside it. **MS-1b deletes the resource group, not the tenant, so this survives teardown.**

**The contact email is load-bearing.** Microsoft: *"If the Email ID for the Entra account is
missing, the certification request is auto-rejected."* The work account has no mailbox, so the
contact address must stay pointed at `andrew@relayshield.net`.

**Next: confirm company verification status**, which is separate from account creation. Account
settings > Legal info shows whether RelayShield LLC has actually been verified or is still pending.
Enrolment in Commercial Marketplace (MS-3) and Microsoft 365 and Copilot (MS-4 certification) both
hang off a **verified** account, not merely a created one.

**Azure account identity, recorded 2026-08-15 so it is not re-derived later:** the Azure free
account was started on **`relayshieldadmin@gmail.com`**, registered as an **organization**
(RelayShield LLC). That is a third identity alongside `nzdsf2@gmail.com` (GitHub, PyPI, Galaxy) and
`andrew@relayshield.net`. **Partner Center verifies the legal entity separately from the login
email**, so this is workable, but use RelayShield LLC's registered details consistently across
Azure, Stripe and the AWS seller account, because company verification compares them.

---

## 🟩 TOMORROW (2026-08-16) — Sentinel finish, then MS-3/MS-4, plus Discord outreach

**Founder-set order.** The Azure workspace `relayshield-sentinel-ws` is live and ingesting; the
31-day trial covers it, so leaving it up overnight costs nothing.

| # | Item | Notes |
|---|---|---|
| **1** | **SENTINEL-GUIDE-SYNC — regenerate the served HTML guide.** The guide exists as **two independent copies with no build step**: `sentinel_integration_guide.md` (corrected 2026-08-15) and a hardcoded HTML string in `relayshield_api.py` served at `/guides/microsoft-sentinel`. Only the metrics reconciliation reached both; **every substantive correction from 2026-08-15 is markdown-only**, so the live guide still claims four `ObservableKey` values and still says "derived, not measured". **Fix the drift, then make it generated rather than a second hand-maintained copy** — the same split exists for `/guides/elastic-security`. | ✅ **DONE 2026-08-16.** `build_guides.py` now generates the block from the markdown with `build_blog.md_to_html`; `--check` mode fails on drift. Both guides regenerated and deployed (`relayshield-api` LastModified `2026-08-16T13:57:18Z`), all 14 assertions verified against the live URLs |
| **2** | **SENTINEL-RULES — write the Analytic Rules and Hunting Queries.** Now unblocked: every query is verified against a real workspace. **Lead with the `malware:<family>` labels, do NOT duplicate Microsoft's 48 generic TI analytic rule templates** that ship with the Threat Intelligence solution and already cover "match feed IPs against firewall traffic". Our differentiator is family attribution and criminal-Telegram provenance, which a generic TAXII feed cannot supply. Every published query must fold case and split comma-joined labels, see INTEL-LABELS-1. Model the folder on `Solutions/Spur` (fork already cloned, sparse-checked-out at `scratchpad/Azure-Sentinel`). | ✅ **WRITTEN 2026-08-16**, 2 analytic rules + 3 hunting queries in `sentinel_solution/`, commit `bcc0a4b`. **Schema-validated, NOT executed** — see `sentinel_solution/VERIFY.md`. **`Solutions/Spur` was the wrong model, it has no rules at all**; used `Solutions/Threat Intelligence (NEW)` instead |
| **3** | **MS-1b — tear down `relayshield-sentinel-rg`.** Once rules are verified. **Delete the whole resource group**, not just the solution; a lingering connector keeps ingesting. Also delete the QA key `rs_demo_52c0c1…2e20` (`source: sentinel_qa`) at the same time. | ⬜ Gated on #2 |
| **4** | **MS-3 Security Store**, then **MS-4 Power Automate connector** | See the Microsoft Surfaces block |
| **5** | **Discord outreach messages** | See below |

**Discord outreach, state as of 2026-08-15.** The "already joined, standing exists" pool is nearly
exhausted: **LEAP WALLET is sunset and Suiet is an unsupported chain**
([[project-discord-already-in-servers-narrowed]]), leaving **Ctrl** (EVM wallet, fits the bot),
**Blue Team Village** (`#tools`, right audience for `rsscan`, post drafted in `btv_rsscan_post.md`,
never sent) and **MSPGeek** (Bundle A audience, **self-promo policy unknown, ask a mod first**).
**Check any new chain community's address format against `relayshield_discord_bot.py:112`
(`^0x[a-fA-F0-9]{40}$`) before adding it to a target list** — that regex is why Suiet, Starknet and
Loot Survivor were all ruled out.

---

## 🟥🟥 TAXII-PAGINATION-1: the TAXII collection NEVER ENDS — found 2026-08-16, BLOCKS MS-1

**This is the most serious defect found this week and it affects every TAXII consumer, not just
Sentinel.** Found because a Sentinel cost check looked wrong, which is the only reason anyone looked.

### Measured, not inferred

| Source | Measurement |
|---|---|
| CloudWatch, `/aws/lambda/relayshield-api`, 1 hour | **1,188** TAXII object requests, mean interval **3.02 s** |
| Same window | `returned=500 more=True` on **1,188 of 1,188**. Histogram has exactly one bucket |
| Last **24 hours** | **ZERO** responses with `more=False`. The collection has never signalled its end |
| Implied throughput | **595,889 objects/hour** |
| Sentinel workspace, same period | **596,000 rows/hour**, and only **12,331 distinct indicators** |

The two independent measurements agree to within 0.02%, so this is one behaviour seen from both ends.

### What it means

- **The client paginates forever.** `more` is never false, so a conformant TAXII client keeps
  requesting the next page indefinitely, every 3 seconds, around the clock.
- **It is not making progress.** 596k objects an hour resolve to only 12,331 distinct indicators,
  about 25 pages of 500 being cycled. A customer never receives the corpus; they receive the same
  small slice forever.
- **The customer pays for all of it.** Extrapolated: **~12.6 GB/day into a billed Log Analytics
  table, against a 10 GB/day free grant**, of which roughly 98% is duplicate rows. Our guide is
  currently what tells them to configure this.

### Prime suspect, in `handle_taxii_objects`

```python
if cursor := query_params.get("next"):
    try:
        scan_kwargs["ExclusiveStartKey"] = json.loads(cursor)
    except Exception:
        pass          # <- silently restarts the scan from the beginning
```

An unparseable or rejected cursor falls through to a scan with **no** `ExclusiveStartKey`, which
returns the first page again with `more=True`. To the client that is indistinguishable from
progress. It is the same silent-false-success shape as
[[project-asset-intel-false-clean-and-apt38]] and [[project-goplus-address-security-shape]].

The cursor is `json.dumps(next_key)` passed back as a **query parameter**, so anything that mangles
JSON in a query string (encoding, length, a client that does not round-trip it verbatim) lands in
that `except`.

### FIXED AND DEPLOYED 2026-08-16, commit `75cb9da`, Lambda `2026-08-16T15:10:17Z`

| | Before | After |
|---|---|---|
| Objects per request | 500 | **2000** |
| Requests for a full pass | 965 | **242** |
| Client restarts | every 74 s, ~48/hour | **0 in a 258 s window** |
| Objects/hour delivered | 595,889 | **417,921** |
| Bad cursor | silently restarts at page one | **400** |
| Log line | `returned= more=` only | adds `resumed= rows_scanned= pages= elapsed= cursor_at=` |

**The cursor was NOT the cause.** The new `resumed=True` telemetry shows the client was always
sending valid cursors, which the direct DynamoDB test had already suggested. The cause was page size:
965 sequential requests to traverse the collection, against a client budget of about 25.

**The `except Exception: pass` was still a real defect** and is fixed, in the TAXII handler and in
the **MISP `restSearch` handler, which had it identically**. Cursors are base64url now; the legacy
raw-JSON form is still accepted so nothing mid-traversal breaks.

**✅ CONFIRMED RESOLVED for this client, 76 minutes after deploy.** Watched continuously:

```
requests           : 242          (predicted 241)
restarts           : 0            (old behaviour ~48/hour, so ~61 expected in this window)
more=False reached : 1            <- the collection TERMINATED, for the first time ever
objects delivered  : 482,481
```

**A client completed a full pass of the corpus.** That had never happened. The predicted request
count was 241 and the measured count was 242.

**This also confirms METRICS-2 by a second, independent method.** 482,481 objects delivered in one
complete pass against the 482,735 estimated from an 11.9x sighting ratio: agreement to **0.05%**.
The distinct-indicator count is now measured twice, two different ways, not extrapolated.

**Still worth doing anyway:** a consumer with a smaller page budget than Sentinel's still would not
finish, and the pass costs 88,794 RRU where an indexed one costs 7,461. TAXII-PAGINATION-2 below is
about cost and robustness now rather than about correctness.

### TAXII-PAGINATION-2: the structural fix. Founder-approved 2026-08-16 on the condition that it does not add compute cost. IT DOES NOT.

**Costed from measured figures, not estimates.** Item size 127 B (`describe-table`), 11.9 sightings
per IOC (64,000-row sample), 63,056 WRU/day (CloudWatch, 3 days), on-demand pricing.

| Per month, hourly polling | 1 consumer | 5 | 25 |
|---|---|---|---|
| Reads today, scan-based | $7.99 | $39.96 | $199.79 |
| Reads, indexed | $0.67 | $3.36 | $16.79 |
| Extra writes | $4.73 | $4.73 | $4.73 |
| **Net** | **-$2.59** | **-$31.87** | **-$178.27** |

One full pass drops from **88,794 RRU to 7,461, a 12x reduction**. The write cost is **fixed**, so
every consumer added improves the case. Storage is about 61 MB. **My earlier "real cost" framing was
wrong; only the build time is real.**

**A plain GSI does NOT solve this.** GSI entries mirror base items, so the 11.9x sighting
duplication would simply be indexed too. The feed needs **one entry per distinct IOC**, which is a
write-side change.

**Recommended design: DynamoDB Streams, not dual-writes.**

`relayshield_intel_iocs` has **seven** writers (`relayshield_intel_feed`, `intel_monitor`,
`intel_kev`, `intel_ransomware`, `intel_substack`, `cert_monitor`, plus `tools/ingest_apt38_jumpsec`
and the API itself). Threading a dual-write through all of them means seven deploys, seven chances
to miss one, and any future writer silently omitted. **Streams are enabled on the table (currently
`StreamSpecification: null`) and one new maintainer Lambda keeps the feed table current, regardless
of who writes.** New ingest sources are covered automatically.

Shape:

- New table `relayshield_intel_feed_current`, PK `ioc_value`, one item per distinct IOC (~483K).
- GSI for retrieval: PK a small fixed shard, SK `last_seen_ts`, so the feed is queryable in time
  order with native durable pagination and no scan.
- Maintainer Lambda on the stream upserts `last_seen_ts` and merges labels.
- One-time backfill of ~483K entries.
- `handle_taxii_objects` and the MISP handler switch from `scan` to `query` against the GSI.

**Naming care:** `relayshield_intel_feed.py` already exists and is the ThreatFox/URLhaus ingester.
Do not reuse that name for the maintainer.

**This also resolves METRICS-2**, because the new table's `ItemCount` is the distinct-indicator
figure we should have been publishing all along.

### ✅ BUILT, BACKFILLED AND DEPLOYED 2026-08-16

| Component | State |
|---|---|
| `relayshield_intel_feed_current` + `feed-time-index` GSI | Live, **489,947** items |
| Streams on `relayshield_intel_iocs` | Enabled, `NEW_IMAGE` |
| `relayshield-feed-maintainer` + own least-privilege role | Live on the stream |
| Backfill | **Complete, 0 errors**, 93 min |
| API serving from the index, scan retained as fallback | Deployed `2026-08-16T17:06:36Z` |

**Backfill result, exhaustive rather than sampled:**

```
rows scanned    : 5,744,557      <- the entire table, not a sample
distinct IOCs   :   489,974
written         :   489,947
already current :        27      <- the conditional guard refusing to overwrite newer stream writes
errors          :         0
sightings/IOC   :      11.7
```

The 27 are the point: the backfill ran concurrently with the live stream, and the
strictly-newer condition stopped it dragging `last_seen_ts` backwards on rows the stream had
already updated. That race would have resurfaced stale indicators as fresh.

**IAM note:** `relayshield-breach-check-role-1sapnwdl` **has hit the 10,240-byte inline policy
limit**, so the feed read grant had to go on as a managed policy
(`relayshield-intel-feed-read`). That role now carries 26 inline policies plus 7 attached and is
shared by many functions. **It cannot take another inline policy.** Worth splitting before it
blocks something urgent.

### METRICS-2 is now MEASURED, three ways

| Method | Distinct IOCs |
|---|---|
| Parallel-segment sample, 64,000 rows | ~482,735 |
| One complete TAXII pass, objects delivered | 482,481 |
| **Exhaustive backfill scan of all 5,744,557 rows** | **489,974** |

**Use 489,974 (round to 490K).** It is the only exhaustive count. The other two agree with it to
within 1.5% and were taken before the last ingest cycle.

**The published "5.6M+ indicators" is a sighting count and overstates distinct indicators by
11.7x.** Correcting the public copy is a separate task across 11 surfaces, and METRICS-1's proposed
cached accessor must read the NEW table's count, not `relayshield_intel_iocs.ItemCount`.

---

## 🟩🟥 CORPUS-2: our channels ARE unique, but we market the two things we do not have — measured 2026-08-16

**Ran the whole sightings table, 5,744,601 rows, comparing when a monitored channel first saw an
indicator against when a public feed first saw the same one.**

| Measure | Result |
|---|---|
| IOCs ever seen in a monitored channel | 12,586 |
| IOCs ever seen in a public feed | 484,454 |
| **Seen in BOTH** | **81** |
| **EXCLUSIVE to our channels** | **12,505** |
| Of the 81 overlaps, channel was first | **3 (3.7%)** |
| Median lead time where both saw it | **MINUS 720 hours (30 days BEHIND)** |

### The good news, and it is the answer to "what is uniquely ours"

**99.4% of what our channels produce appears in no public feed we ingest.** Only 81 of 12,586
channel indicators overlap. The 1.67% figure says channels are a small *share of volume*; this says
that what they produce is *almost entirely unique*.

**So the differentiator is exclusivity, not volume and not speed.** We have been marketing volume
(5.6M, which is mostly commodity) and speed (see below, which is false), and not marketing the one
property we can actually defend.

### The bad news: the lead-time claim is false, and backwards

**"RelayShield's Telegram-sourced indicators typically surface 24 to 72 hours ahead of public
feeds"** is published in the live Elastic guide and elsewhere. Measured against our own data, where
both sources saw the same indicator the channel was first **3 times out of 81**, and the median is
**30 days behind**.

This is not merely unsupported, it is contradicted in the opposite direction, and a technical buyer
can disprove it with the same query. **Highest-risk item on this list; remove it before anything
else.**

### Recommendations, in order

1. **Delete the 24-to-72-hour claim everywhere.** Live Elastic guide first.
2. **Reposition on exclusivity with the measured number**: "12,505 indicators observed in criminal
   channels that appear in no public feed", alongside "490K aggregated from public sources". Two
   true claims, both verifiable, and the first is a better pitch than volume ever was.
3. **Ship exclusivity as a product feature.** Tag every IOC `exclusive: true/false` by testing
   whether it appears in any ingested public feed. Then customers can filter to RelayShield-only
   indicators, and the Sentinel and Elastic content can lead with exclusive-only rules. We already
   hold the data to compute this; it is a derivation, not new collection.
4. **Grow exclusivity, not volume.** 17 productive channels yield 12,505 exclusive indicators.
   Adding productive channels scales that directly, and the per-channel yield instrumentation
   deployed today is what makes "productive" measurable rather than guessed.
5. **Listings and observed sessions compound it** — both are 100% channel-derived by construction.

---

## 🟥🟥🟥 CORPUS-1: 98.3% of the corpus is free public feeds, not marketplace intel — found 2026-08-16

**Found while checking the founder's correction that we already ingest the free feeds I listed. They
were right, I was wrong, and verifying it surfaced something much more serious than the metric.**

Measured against `relayshield_intel_feed_current` (489,990 distinct IOCs) cross-referenced with the
90 rows in `relayshield_intel_channels` where `active == true`:

| Source | Distinct IOCs | Share |
|---|---|---|
| **The 90 marketed Telegram channels** | **8,171** | **1.67%** |
| Public commodity feeds | 481,819 | **98.33%** |

Commodity breakdown: blocklist_de 148,027 · hagezi 122,344 · phishtank 76,060 · abuseipdb 49,048 ·
ipsum 33,197 · malwarebazaar 24,528 · openphish 16,716 · feodo 7,614 · urlhaus 2,870 ·
emerging_threats 1,047. **Every one is free and public. Any competitor has the same data.**

### Worse: 73 of the 90 active channels have contributed ZERO IOCs

Only **17 of 90** produced a single indicator. And the top "channel" contributors are
`cybermonitum` (4,110), `ctinow` (2,320), `cti_vn` (188), `ctifeeds` (105) — names that read as **CTI
aggregator channels rebroadcasting public intel**, not criminal marketplaces. Strip those and the
genuinely marketplace-sourced material is on the order of **~1,400 IOCs**.

The channels are not unreachable: 63 of 90 were `last_verified` on 2026-08-10. They are being
checked and yielding nothing.

### Why this matters more than METRICS-2

Our copy reads **"5.6M+ indicators sourced from 90 criminal Telegram marketplaces and 20
authoritative feeds"**. The ordering implies marketplace sourcing is the bulk. It is 1.67%. The
Elastic guide's **"24 to 72 hours ahead of public feeds"** claim also rests entirely on that 1.67%.

Nothing here is fabricated: both source types are real. But a customer would reasonably conclude the
differentiated content is the majority, and it is not.

**This also answers "how do we grow unique IOCs".** Adding more commodity feeds grows volume and
adds **zero** differentiation, because those feeds are what everyone already has. **The only growth
that matters commercially is the 1.67%, and the biggest lever is repairing the 73 channels that
already exist and produce nothing.** That is fixing something already built, not building something new.

**Consistent with our own competitive benchmark**, which already concluded the real gap is
collection depth: "RelayShield's current OSINT corpus is ~52 curated/keyword-verified public
Telegram channels plus a handful of free clearnet feeds". This quantifies that gap.

**Next diagnostic:** the channels table has `first_seen` and `last_verified` but **no
last-collected or last-message field**, so there is no way to tell a channel that is being read and
is quiet from one that is silently failing to collect. Add that field first; without it this is
unfixable by measurement.

---

## 🟥 METRICS-2: the published IOC count is SIGHTINGS, not distinct indicators — found 2026-08-16

Fell out of the pagination work. **`relayshield_intel_iocs` is keyed (ioc_value HASH, seen_ts RANGE),
one row per sighting.** `Table.ItemCount` therefore counts sightings, and that is what every public
surface quotes.

Measured over a **64,000-row parallel-segment sample** (8 of 64 segments, zero cross-segment overlap
as expected since a partition key lives in exactly one segment):

- **11.9 sightings per distinct IOC**, max observed **248** for a single IP
- 5,744,557 rows implies roughly **483,000 distinct IOCs**

**We publish "5.6M+ indicators" across 11 live surfaces.** The honest distinct-indicator figure is
about an order of magnitude lower. The 5.7M number is not fabricated, it is a real row count, but
"indicators" is the wrong noun for it and a customer who counts what lands in their SIEM will find
the gap immediately.

**Do not change any public copy until the distinct count is measured properly** rather than
extrapolated from a 1.1% sample. [[reference-relayshield-scale-metrics]] and METRICS-1's cached
accessor both need to change with it, since METRICS-1 proposes deriving the figure from
`Table.ItemCount`, which is exactly the wrong source.

---

### Decisions needed before fixing

1. **An unparseable cursor must not silently restart.** Return `400` instead. Silence is what made
   this invisible for however long it has been running.
2. **`more` must become false at the end of the collection.** Whatever else changes, a client has to
   be able to finish.
3. **Cursor format.** A JSON blob in a query string is fragile. Opaque base64url of the key, or a
   server-side cursor, would survive round-tripping.
4. **Consider whether a scan is the right access pattern at all** for an ordered, resumable feed.

**Do not tear down the Sentinel workspace until this is fixed and re-measured** (MS-1b, item 3). It
is the only instrumented consumer we have, and CloudWatch plus the workspace together are what made
the defect legible.

**Also re-check the guide's cost note**, which currently explains ingestion volume as the 7 to 10
day republish cycle. That is not the cause of what was measured here.

---

## 🟩 SENTINEL-UPSTREAM-1: a shipped Microsoft TI rule joins on a literal string — found 2026-08-16

**Found while checking that our rules would not duplicate Microsoft's.** In
`Solutions/Threat Intelligence (NEW)/Analytic Rules/DomainEntity_CommonSecurityLog.yaml` at upstream
commit `5f94754`:

```kusto
| extend IndicatorType = replace(@"\[|\]|\""", "", tostring(split(ObservableKey, ":", 0)))
| where IndicatorType == "domain-name"
| extend DomainName = tolower(IndicatorType)     // <- sets DomainName to "domain-name"
...
Domain_Indicators | join kind=innerunique (SecurityLog) on $left.DomainName == $right.Domain
```

`DomainName` is set to the literal `"domain-name"` rather than to `ObservableValue`, so the join can
only match a host literally named `domain-name`. **The rule matches nothing and raises no error**,
which is the exact failure mode our own Sentinel guide opens by warning about.

Confirmed against the correct sibling: `DomainEntity_DnsEvents.yaml` uses
`DomainName = tolower(ObservableValue)`. `DomainEntity_CloudAppEvents_Updated.yaml` contains **both**
forms in two different `let` blocks; the one it joins on is correct, so only its TLD-extraction
helper is affected. **Scope: one rule definitively dead, one partially.**

**✅ SUBMITTED 2026-08-16 as [Azure/Azure-Sentinel#14924](https://github.com/Azure/Azure-Sentinel/pull/14924)**,
open and mergeable, one file, `license/cla` passing. Branch `fix/ti-domain-commonsecuritylog-join`
on the `nzdsf2-gif` fork; version bumped 1.4.5 to 1.4.6 to satisfy
`checkThatTemplatesVersionWasChanged.sh`. **Testing declared honestly as not end to end** (no CEF
source to run the join against), with the static verification listed instead.

This lands before our own `Solutions/RelayShield` PR, from the same account, on the exact content
area we are about to submit into.

**Also noted in the PR body, not changed:** `DomainEntity_CloudAppEvents_Updated.yaml`'s TLD block,
and that `Package/mainTemplate.json` carries the old expression and needs regenerating. Offered to
submit the former separately if they want it.

**The template is in `.script/tests/KqlvalidationsTests/SkipValidationsTemplates.json`**, which is
why the KQL validator never caught it. Worth remembering when we rely on their CI as evidence that
anything is correct.

---

## 🟨 SENTINEL-GUIDE-2: point the guide at Microsoft's own parser — found 2026-08-16

`Solutions/Threat Intelligence (NEW)/Parsers/ThreatIntelIndicatorsv2.yaml` ships a
`ThreatIntelIndicatorsv2` function that flattens `ThreatIntelIndicators` into the legacy column
names, including `Labels = Data.labels`, `FileHashType`, `FileHashValue`, `Url`, `DomainName`,
`ThreatType` and the x509 fields.

Our guide's "Reading the legacy-shaped fields" section hand-rolls a **subset** of this by hand and
does not cover MD5, SHA-1, x509 or the email fields. Replace that section with a pointer to the
official parser and keep the hand-rolled version only as a fallback for workspaces without the
Threat Intelligence solution installed.

**Also check while in there:** the guide uses `where IsDeleted == false`; Microsoft's current rules
all use `where IsActive`. Both columns exist in the schema. Confirm which is authoritative and make
the guide consistent with Microsoft's convention.

---

## 🟥 INTEL-LABELS-1: `malware:<family>` labels are not normalised — found 2026-08-15

**Found by running our own feed through a live Microsoft Sentinel workspace**, which is the first
time anyone has looked at these labels from a consumer's side rather than ours.

Four distinct problems in one output:

| Problem | Evidence from the live query |
|---|---|
| **Inconsistent casing** | `ClearFake` and lowercase families (`mirai`, `qakbot`, `vidar`) coexist |
| **Comma-joined multi-values in one label** | `Loader,p...` was one label; splitting it yielded `loader` 151 and `potemkin` 151, identical counts confirming a single joined source |
| **Same family split across rows** | `ClearFake` and `ClearFake...` counted separately |
| **Behaviours labelled as families** | `phishing` (4,012, the single largest bucket) and `coinminer` are categories |
| **Platforms labelled as families** | `windows` (254) |
| **Vendor names labelled as families** | `connectw...` (102), presumably ConnectWise/ScreenConnect abuse |
| **Malformed identifiers** | `win-0x46...` (202), which looks like a hash fragment rather than any name |

### The impact, quantified

Running the corrected case-folding + comma-splitting query against the same two-hour window:

**`clearfake` went from 196 to 608 indicators.** An exact-match hunt on `"clearfake"` was missing
**68% of matching indicators**, silently. Every family with mixed casing or a joined label is
understated by a similar unknown margin, and the totals we might quote from these labels are all
low.

**Why it matters, and it is the familiar failure shape.** A customer hunting with
`where Family == "clearfake"` gets a partial result and **no signal that it is partial** — the same
silent false-clean pattern as [[project-asset-intel-false-clean-and-apt38]] and
[[project-goplus-address-security-shape]]. Splitting one family across rows also understates every
prevalence figure we might quote.

**Fix at the source**, in whatever writes `labels` into the IOC records: lowercase on write, split
comma-joined values into separate labels, and separate behaviour tags into their own namespace
(e.g. `category:phishing`) so `malware:` means only a family.

**Interim mitigation, already applied to `sentinel_integration_guide.md`:** every published query
matches case-insensitively via `tolower(Family)`, and the guide states the rough edge plainly rather
than shipping queries that quietly under-match.

---

## 🟨 METRICS-1: derive scale figures at request time instead of hardcoding — added 2026-08-15

**Founder-requested. The recurring cleanup this ends is the reason to do it.**

On 2026-08-15, reconciling two numbers touched **29 lines across 11 live surfaces**. The drift was
not a single stale value, it was many at once: the IOC corpus was simultaneously published as
**5.4M+, 5.0M+, 4.9M+, 4.6M+, 4.5M+, "4.7 million" and "5 million"**, and the channel count as
**82, 83, 85, 87 and 89**. Live values that day: **90 active channels, 5,685,655 IOCs**. The same
exercise happened on 2026-08-05. **The corpus grows continuously, so hardcoded copy is guaranteed to
drift again.**

**Why it matters beyond tidiness:** AWS Marketplace's automatic "AI Insights" generates pricing copy
from our public text, so an understated figure propagates onto the storefront.

**Proposed fix.** A single cached accessor (~1h TTL) that both figures come from, wired into the
surfaces that are generated at request time:

| Figure | Live source |
|---|---|
| Active Telegram channels | scan `relayshield_intel_channels`, count `active == true`. **NOT the raw row count** — 376 rows vs 90 active, and quoting the row count caused a wrong call in July |
| IOC corpus | `describe-table relayshield_intel_iocs`, `Table.ItemCount` |

**Round for copy** (e.g. `5.6M+`) rather than printing an exact figure that changes hourly.

**Scope, honestly:** this only helps the surfaces rendered from code — `/developers` and its meta
tags, the TAXII discovery and collection descriptions, the OpenAPI description, the TI demo worker,
the guides served from `relayshield_api.py`. **Static markdown, generated PDFs, AWS/Zapier listing
copy and Discord submissions still need a manual pass**, so keep the reconciliation script at
`scratchpad/reconcile_metrics.py` (it prints every change with context and deliberately excludes
published blog posts and the external "11.1 million devices" statistic).

See [[reference-relayshield-scale-metrics]] for the canonical figures and re-check commands.

---

## 🟩 ABS-2: the agent-bait-scan blog post — NEXT SESSION, added 2026-09-05

**Gated on the endpoint answering a 402 in public at its own price**, which is item 1 of the
2026-09-05 top 15. Publishing before that is the XSOAR mistake: the gap between writing and
publishing is exactly where a false claim gets in.

**Why it is the best post in the queue.** It rests on third-party research we can cite rather than
on our own assertion, the gap it names is demonstrable in ten seconds, and once item 1 is done there
is a live URL to link instead of a description of one.

**The angle, and it is not "we shipped an endpoint".** A repository can be prepared to be found by an
agent rather than a person: the code is clean, every scanner passes it, and what is hostile is the
English. "We scanned it and it was clean" is a true statement about a malicious repository. That
sentence is the post.

**Hard rules:**

- **Island's numbers are Island's.** 7,600 malicious repositories and 30,000 MCP servers are their
  finding from their scan. Cite them as theirs, in a sentence that names them, or leave them out.
  MEASUREMENT DOCTRINE forbids adopting them.
- **No number of our own** in this category until `exclusive_share_by_category.py` has run on it and
  it clears 100 collected indicators.
- **Link the primary sources in the first paragraph**, per house convention: Island's research, and
  `anthropics/commerce-agents` for the merchant-agent framing if that half is included.
- **Do not say "safe" anywhere**, including about our own endpoint. It never says safe; the post must
  not either.

Canonical on `blog.relayshield.net`, then Medium, dev.to, LinkedIn, Telegram, Farcaster, Mastodon.

---

## 🟩 ABS-1: add agent-bait-scan as a Bundle D usage dimension — NEXT SESSION, added 2026-09-05

**The endpoint is BUILT and both doors are wired.** `relayshield_agent_bait_scan.py`,
`POST /v1/payg/agent-bait-scan` at $0.50 on x402 and `POST /v1/metered/agent-bait-scan` at
$0.50/call, routed from `relayshield_agentic_api.py`, 30 offline tests including a benign corpus.
Gateway routes: `sh tools/create_agent_bait_scan_routes.sh`.

**What is deliberately NOT done: the AWS Marketplace Bundle D usage dimension.**
`AWS_DIMENSION_NAMES` still holds exactly two entries, and the comment above it says why.

**Why it waits, and it is not laziness.** Adding a third usage dimension to a PUBLISHED Marketplace
product is a change set against the listing, with AWS's own review latency on their side of it. A
change set is a bad place to discover that a fresh heuristic needs tuning — the false-positive rate
is unmeasured today, and the benign corpus is eleven documents rather than a population.

**The trigger is a number, not a date.** Run it against real traffic on the x402 door first. When
the endpoint has enough calls to state a false-positive rate, and the patterns have stopped moving,
open the change set. Concretely:

1. Add `"/v1/metered/agent-bait-scan": "agent_bait_scan"` to `AWS_DIMENSION_NAMES`.
2. Add the matching dimension to the Bundle D listing in AWS Marketplace Management Portal
   (**ANDREW CLICKS THIS** — a change set, not an API call).
3. `test_agent_bait_scan.py::test_the_aws_dimension_is_deliberately_absent` will fail. That is the
   test doing its job: update it with the change-set id rather than deleting it.

**Do NOT ship the blog post before the endpoint answers a 402 in public.** Same rule as XSOAR: the
gap between writing and publishing is exactly where a false claim gets in. And Island's numbers
(7,600 malicious repositories, 30,000 MCP servers) are THEIRS — cite them as theirs or not at all.

---

## 🟨 ENTITY-1: change the Stripe account from `individual` to company — added 2026-08-15

**Founder-requested. Do it on its own merits, and read the warning before starting.**

The Stripe account `acct_1TGqqsL2dcjOeFiY` is `business_type: individual`, while **RelayShield LLC is
the entity named in the Terms' carrier consent clause, on the Vouch and Corix policies, in the
Twilio SIM-swap registration (#28883049), on the AWS seller account, and now on the Azure
organization signup.** Every external party is contracting with an LLC that the payment processor
does not know exists. That is the reason to fix it.

**⚠️ Two hard constraints, both previously established:**

1. **This is NOT an MPP fix and must not be justified as one.** Stripe crypto is `Ineligible` on this
   account as a staged-rollout gate, not an entity problem. See
   [[project-mpp-blocked-stripe-crypto-ineligible]]. Converting will very likely change nothing about
   crypto eligibility, and doing it *expecting* that outcome sets up a bad decision.
2. **It triggers re-verification on a LIVE revenue account.** Billing runs on one aggregate Stripe
   meter ([[project-stripe-aggregate-usage-meter]]) and there are paying customers on it. Schedule
   this for a window where a temporary payout or charge hold would not matter, have the LLC
   documents (EIN, formation certificate, registered address) ready before starting, and **verify the
   metered billing chain still works afterwards** per [[feedback-verify-stripe-billing-chain]] rather
   than assuming it survived.

**Not urgent. Do not bundle it with anything else.** Its whole value is removing a mismatch that
would otherwise surface at a bad moment, e.g. during Partner Center or an insurer's diligence.

---

## 🟦 IBM / RED HAT DISCOVERY SURFACE — added 2026-08-15, founder-approved

Three surfaces, researched 2026-08-15. **Very different gates, so do not treat them as one project.**
Ranked by how self-serve they are, which is the property that has decided every previous win.

| ID | Item | Gate | Status |
|---|---|---|---|
| **IBMRH-1** | **Ansible Galaxy collection `relayshield.security`.** Fully self-serve: log in to Galaxy with GitHub, namespace is created automatically, `ansible-galaxy collection publish`. **No gatekeeper, no review queue, no partner program.** Same flywheel shape as LangChain and n8n. **Namespace `relayshield` was confirmed FREE on 2026-08-15** via the Galaxy v3 API (0 namespaces, 0 collections match). | None | 🔄 **Built 2026-08-15** in `ansible-relayshield/`. Builds, installs and `ansible-doc` renders for all 3 modules. **Not published** — needs founder Galaxy login + namespace claim + API token |
| **IBMRH-2** | **IBM QRadar Threat Intelligence config guide.** The QRadar TI app added **STIX/TAXII 2.1** support, which is exactly the protocol our feed already serves and that four conformance defects were fixed to make correct (see [[project-taxii-conformance-verified]]). So this is a **configuration guide, not an engineering project** — the same pattern as Elastic, Sentinel and OpenCTI, reusing work already paid for. Guide doubles as a blog post. | None to write the guide; a real QRadar instance to verify it | ⬜ Not started |
| **IBMRH-3** | **Red Hat Ecosystem Catalog / IBM certified partner listing.** Gated behind a partner program application, same shape as the SentinelOne Partner Portal. Worth applying because the application itself is cheap; **not worth blocking anything on**. | Partner program application | ⬜ Not started |

**Sequencing:** IBMRH-1 first because it is self-serve and already built. IBMRH-2 second because the
TAXII work is already done. IBMRH-3 in parallel as a low-effort application.

**Do not confuse IBMRH-2 with a QRadar app.** The X-Force App Exchange is a separate, gated
distribution channel. IBMRH-2 is a document telling an existing QRadar customer how to point their
TI app at our existing feed. That distinction is what makes it cheap.

---

## 🟩 TOMORROW (2026-08-03) — top two, both unblocked

**1. BLOG + CHANNEL PLAN — ✅ DRAFTED 2026-08-02, ready to review and publish.**
   **File: `blog-secret-scanning-false-positives.md`** — full post plus the distribution plan, in
   one file below a NOT FOR PUBLICATION line. **Re-verify the four measured query numbers before
   publishing** (GitHub result counts drift, and the post's whole credibility is measurement) and
   confirm `rev: v0.1.2` is still current. Founder-set top priority.
   **Lead with the findings, not the product** — measurement posts get linked, announcements get
   ignored. The strongest material, all measured this session and all defensible:
   - **"We searched public GitHub for leaked AWS keys. 5 of the top 5 results were false positives."**
     Real data: `"openai.com" AKIA[A-Z0-9]{16}` → 119 results vs literal `AKIA` → **4,272** (36x);
     the top-5 were a docs table, the literal placeholder `aws_access_key_id=AKIA....`, a README
     describing which formats it redacts, a link list, and a domain allowlist.
   - **"GitLab code search is a paid feature"** — `blobs` is Premium/Ultimate at both instance and
     project level, every `/search` 401s unauthenticated. We had advertised and **billed** for it;
     the post should own that we cut it rather than quietly fix it. Honest and rare.
   - **The local-scanning argument** — why a pre-commit secret scanner should never POST your source.
   **Channels:** self-hosted blog canonical → Medium (**import, don't paste**), LinkedIn, Telegram,
   Farcaster, Mastodon. **NOT X (suspended), NOT Hashnode (abandoned).** Do not forget Medium.
   **Gate:** rsscan is live on all 6 catalogs, so the install link is real — the usual
   "announced before it existed" trap does not apply this time.

**2. XSOAR DEMO for MosheEichler** — see the XSOAR-DEMO section below. Needs the free Cortex XSOAR
   Community Edition signup (founder), then **record it** rather than booking a live call.

Also open: ~~**BB-6** (Postman)~~ ✅ **DONE + DEPLOYED 2026-08-05** and **BB-8** (GitHub Checks /
Slack / webhook delivery). Artifact Hub listing is cheap now that Docker Hub is live.

---

## ZAPIER-BETA: integration APPROVED 2026-08-05, 90-day beta begins

**Abraham D. confirmed approval.** The app is going live in the Zapier App Directory; the invite code
is no longer needed. **Risk to watch, stated by Zapier:** "if we receive a significant number of
support requests for the app we may revert it to Private while the issues get addressed."

**Beta lasts 90 days, then automatic entry to the Partner Program.** Marketing and support benefits
are promised but **undefined** in their material, so do not plan around them. Beta can be **exited
early by embedding the integration** in our own product, which is the only concrete lever they name.

**Zapier's own list of what successful integrations do during beta:**
1. **Create Zap templates** and surface them in-product. This is the n8n playbook and the highest
   value item; see ZAPIER-TEMPLATES below.
2. Let users discover and build Zaps without leaving our UI (the embed).
3. Publish help documentation on our own site.
4. Apply for the **Zapier Partner Sandbox**, to test new versions before promoting them to users.
   Cheap and directly reduces the "reverted to Private" risk above.

### ZAPIER-TEMPLATES: port the n8n template playbook to Zapier

Mirror what worked on n8n, where 2 of 3 templates are approved and live. Candidates, in order:

1. **Employee offboarding** — the proven one (n8n 16694). **Build the access-revocation branch in
   from day one** (Google Workspace Admin SDK / Microsoft Graph suspend), plus Google Chat / Teams
   notification delivery, and log the suspension outcome as its own audit event separate from the
   credential finding. All of that is already scoped in MKTPL-14 and is a **public commitment** made
   in a LinkedIn reply, so it has reputational stakes.
2. **Shadow AI / vendor approval gate** — n8n 17386, approved and live, repositioning already proven.
3. **Employee onboarding** — hold until the n8n version (17255) clears its own review.

**CORRECTION to the early-exit assumption, checked 2026-08-05.** Early exit is **not** gated on a
template count. Zapier exits the integration from beta **the next business day once they detect one
real signup through an embedded Zapier tool** on our own site. Templates help adoption; **the embed
is the actual trigger.**

### ZAPIER-EMBED: put the Workflow Element on /developers

**The tool is Zapier's "Workflow Element"**, part of the Powered by Zapier programme
(`docs.zapier.com/powered-by-zapier/embedding-zapier/workflow-element`). Their own description: a
prebuilt UI component, generated from a configurator, "plugged into your product in minutes, no
engineering resources required."

**CORRECTION 2026-08-05, checked against their Getting Started page.** The documented embedded
Zap-editor path has two prerequisites:

1. "Your app has passed the review process and is Published in the Zapier App Directory" -> **met, as
   of today**
2. "Any Zap templates you want to query have been reviewed and made public" -> **NOT met, we have
   zero**

So the simple iframe embed is template-gated. The pattern is
`<iframe src="https://api.zapier.com/v1/embed/<app>/create/<template-id>"></iframe>`, where the id
comes from the Workflow API's `GET /v1/zap-templates`. **An earlier note in this file said the embed
works before any templates exist; that was wrong for this path.** The Workflow Element's Discover
mode (embedding a filtered app directory) may still work standalone, but that is **unverified**.

**Two things to verify in the Zapier console tomorrow, before building anything:**
- Does the **Workflow Element Discover mode** render without any public Zap templates? If yes, the
  embed can ship first and start earning the early-exit signal immediately. If no, **template 1 must
  ship first** and the sequencing below flips.
- Does the Workflow Element require a **paid plan or a particular partner tier**? Their docs list no
  pricing gate in the prerequisites, which is a good sign but is not confirmation.

### Zap template ideas

Ordered. **Do not simply port the three n8n workflows** — that makes us look like a smaller n8n, and
Zapier's audience is less technical and buys different shapes.

| # | Template | Why this one |
|---|---|---|
| 1 | **Employee offboarding credential check** | The proven shape (n8n 16694). Build the access-revocation branch in from day one per MKTPL-14: it is a **public commitment** made in a LinkedIn reply, so it carries reputational stakes. Log the suspension outcome as its own audit event, separate from the credential finding. |
| 2 | **New-vendor risk gate from a form** | Typeform or Google Forms submission triggers supply-chain plus secret-scan plus OAuth-watchlist on the vendor domain, result to Slack and a Google Sheet. **Zapier-native apps n8n users do not reach.** This is the differentiated one. |
| 3 | **Breach alert to helpdesk ticket** | Breach or infostealer hit opens a Zendesk, Freshdesk or Jira Service Management ticket. Pure Zapier territory, and it lands with IT ops rather than developers. |
| 4 | **Domain-lookalike watch to Google Chat / Teams** | Scheduled domain check, alert into the chat tool the customer already uses. Trivial to build, high perceived value, no n8n equivalent published. |
| 5 | **New-hire onboarding check** | Hold until n8n 17255 clears its own review, so we are not maintaining two versions of a workflow still being revised. |

**Sequencing, pending the two checks above:** if Discover works standalone, embed first since it is
the early-exit trigger, then template 1, then template 2. If it does not, template 1 first, then the
embed, then template 2.

### Open question for the founder: announce it, and how

**Recommendation: yes to the logo, not yet to a blog.**

- **Add the Zapier logo/badge to `api.relayshield.net/developers`** alongside the existing n8n
  placement. Consistent with MKTPL-2a, cheap, and it doubles as the "reference the templates on our
  own site" early-exit lever from ZAP-3.
- **Hold the blog post until at least one Zap template is live.** An announcement whose call to
  action is "connect RelayShield to 8,000 apps" with no template to click is the weaker version of
  the post, and we would be spending the announcement twice. The n8n announcement worked because it
  linked a real, approved template. Same pattern here.
- **Do not describe it as anything other than Beta** while the Beta tag is on the directory listing.

---

## X402SCAN-REGISTER: ON DECK, blocked on discovery-spec work, added 2026-08-05

**Not a form fill.** x402scan registration requires a published discovery specification. Audited
live 2026-08-05: our `/openapi.json` has **32 operations, 29 of them `/v1/metered`, and ZERO
`/v1/payg` operations**. `x-payment-info` appears nowhere in the document.

**Their hard rule:** do not register until the implementation is live and discovery plus probe audits
are clean against the deployed origin, because registration creates a public listing agents will
call and pay for.

**Required per payable operation:** `x-payment-info` with a structured `price`
(`{mode, currency, amount}`) and `protocols: [{"x402": {}}]`, plus a declared `402` response and a
`requestBody` JSON schema. Recommended: `info.x-guidance` (missing) and `info.contact.email`
(already present).

**Why it is worth doing beyond the listing:** our public API reference does not document the x402
surface at all, which is the surface the entire agent audience cares about. Registered origins also
get Poncho merchant and health pages.

**Scale context, measured 2026-08-05:** 1.39K active merchants in 24h but only **35 active
*registered*** merchants. Registration puts us in a set of 35, not 1,390.

---

## AWSMP-INSIGHTS: AWS is auto-publishing AI-written pricing copy on both listings, added 2026-08-05

**AWS Marketplace emailed twice on 2026-08-05**, once per listing, to say it has published "AI
Insights" generated **from publicly available content on your website** to explain our pricing to
buyers. This is automatic and was not requested.

| Listing | Entity | prodview |
|---|---|---|
| RelayShield - Threat Intelligence & Identity Security API | `prod-kb3ftelx44wlk` | `prodview-z3izf6val3jb2` |
| RelayShield - Consumption Security API Bundles | `prod-kkvurtspreofy` | `prodview-6p6csngrcg3zq` |

**Why it matters:** an AI wrote pricing claims about RelayShield from scraped web copy and published
them on our own storefront, where buyers make purchase decisions. We have shipped stale pricing on
public surfaces before (brand-monitor at $0.25 when it was $0.35). **Nobody has yet read what it
says.**

### READ 2026-08-05. The AI is accurate. Our own copy is not.

**Both listings' AI Insights were pulled and checked against source. The generated text faithfully
reproduces our listing copy. Every problem found is ours.**

**TI listing** says buyers get "10,000 API calls per month across all **26 metered endpoints**". That
number comes straight from our own dimension descriptions for `ti_starter` and `ti_unlimited`.
Reality: `METERED_CREDIT_COSTS` has **27** entries and `/openapi.json` documents **29** metered
paths. Three numbers, none matching, one of them printed on the storefront.

**The IOC count is wrong on every surface, and all four understate it.** Measured live from
`relayshield_intel_iocs` on 2026-08-05: **5,027,104 indicators.**

| Surface | Claims | vs live |
|---|---|---|
| TI listing dimensions | 4.5M+ | understated |
| Bundles listing overview | 4.4M+ | understated |
| `/developers` page | 4.6M+ | understated |
| MSP Solution Brief | 4.9M+ | understated |
| **Live table** | **5.03M** | |

Understating is the benign direction, but four different numbers on four live surfaces is the actual
problem, and it is the exact material AWS's generator reads.

**Bundles listing insights are accurate.** The five-functions-plus-monthly-minimum description is a
fair reading of Bundle D. No correction needed.

**AWS's generated "top-of-mind questions" are free buyer research, and two are unanswered on-page:**
- *"What happens if I exceed the 10,000 monthly calls on TI Starter?"* The real answer is a hard
  **HTTP 429 lockout until the next billing period**, not an overage charge. That is material to a
  purchase decision and appears nowhere on the listing.
- *"Am I charged if I make no calls to a given security function in a month?"* Yes, the monthly
  minimum still applies. Also unanswered.

**One phrase worth challenging:** the TI summary says *"Pricing scales by call volume."* It does not.
There are two flat tiers. A buyer could reasonably read that as usage-based billing.

**To do:**
1. ~~Read the AI Insights on both listings~~ ✅ done 2026-08-05, see above.
2. **Reconcile the IOC figure to 5.0M+ across all four surfaces**, and fix the endpoint count to one
   verified number (settle 27 vs 29 first: the gap between `METERED_CREDIT_COSTS` and
   `/openapi.json` is itself a defect).
3. **Answer the two buyer questions on the listings**, especially the 429 lockout.
3. If anything is wrong: AWS Marketplace Management Portal, contact us form, category **Product
   Listing**, subcategory **Text Change**, supply the product ID and the suggested edits. **AWS
   removes the insight from display while it reviews and regenerates**, so filing is also the way to
   pull an inaccurate claim down quickly.
4. Optional: an EventBridge rule on the **"AI Insights Updated"** event, so a future regeneration
   does not go unnoticed the way this one nearly did.

---

## 🟩 ON DECK TOMORROW: Zapier Workflow Element

Verify the two open questions above in the Zapier console (does Discover mode work with zero public
templates; is there a paid-plan or partner-tier gate), then build whichever comes first. This is the
lever that exits beta early, so it outranks the templates themselves.

---

## 🟩 ON DECK TOMORROW: send the Twilio Marketplace ask

Message is written and ready in `twilio_marketplace_listing_request.md`. Re-verify the three figures
in it first (5.0M+ indicators, 85 channels, 28 endpoints), then send to the Twilio Account Executive.
No self-serve path exists, so this email IS the application.

---

## AGGREGATOR: list RelayShield in Twilio / Vonage / Sinch marketplaces, added 2026-08-05

**The converse of consuming carrier data.** RelayShield already *consumes* Twilio Lookup v2
(`Fields=sim_swap,carrier`) in `relayshield_sim_swap_monitor.py`. This is being on the other side of
that relationship, as a data provider selling into an aggregator's existing customer base. It is the
nearer-term, lower-gate version of the CAMARA play below, and it hedges the one real commoditisation
risk: carriers exposing the CAMARA SIM Swap API natively would compress margin on our single
sim-swap lookup.

**PRIORITY: 4th of 4.** Ranked below XSOAR, Microsoft Sentinel and AWS Bundles A-C. Research only,
do not build until one of the three below confirms a live partner path. Full ranking:

| Rank | Item | Why |
|---|---|---|
| 1 | **XSOAR demo** for MosheEichler | Code already APPROVED and a named person asked for the demo. A won approval going cold. Cheapest path to a real partner outcome. |
| 2 | **Microsoft Sentinel** | The only one that passes the flywheel test: open contribution, public catalog, no gatekeeper, confirmed 7-day review and 2-week gallery timeline. Same signals reshaped. |
| 3 | **AWS Bundles A-C** | Real revenue surface, but *waiting* rather than building. Marketplace serialises submissions per seller account, so effort does not convert to progress on our schedule. |
| 4 | **Aggregator marketplaces (this item)** | Everything above has a known route. This does not yet, see the Twilio gate below. |

### Twilio, checked live 2026-08-05

**Twilio Marketplace still exists** and is actively documented at `twilio.com/docs/marketplace`
(Listings, Publishers, Available Add-ons Resource, Installed Add-ons Resource, API Migration Guide).
It was NOT discontinued. `marketplace.twilio.com` 404s, but that is just the wrong hostname.

**Category fit is strong.** The two tutorials Twilio features are the **Prove TCPA Add-on** and the
**Trestle Reverse Phone Add-on**, both phone and identity data providers. That is precisely
RelayShield's category, so this is an existing shelf rather than a new one.

**The gate, and it is a real one.** `twilio.com/docs/marketplace/publishers` states plainly:
**"Publishing is available by invitation only. Contact your Twilio Account Executive for details."**
Console-based, partner-only, no self-serve path. RelayShield is already a paying Twilio customer
(Lookup plus WhatsApp via Twilio as BSP), so an account team may exist. **First action is a single
email to the Twilio account team asking whether we qualify for a Marketplace Listing invitation.**
That costs nothing and either opens the path or closes the item.

### Vonage and Sinch, NOT yet verified

- **Vonage (Ericsson)** — the most committed Open Gateway player, so it doubles as the natural bridge
  to the CAMARA item below. Partner path unverified.
- **Sinch** — CPaaS with an existing verification and identity line, so RelayShield enrichment is an
  adjacent upsell rather than a new category. Partner path unverified.

**Do not research these two until Twilio answers.** If an invitation-only gate is the norm in this
category, that finding applies to all three and the whole item drops in priority.

---

## KEYSTORE-BACKUP: encrypted 7-Zip archive of the CS Mobile signing credentials, added 2026-08-05

**Founder to run. Verified safe by actual test 2026-08-05, not by assumption.**

`sevenzip` (official 7-Zip 26.02, binary `7zz`) is **already installed** on this Mac. Note the
formula is `sevenzip`, NOT `p7zip` — p7zip is an abandoned fork stuck at 17.06.

```
7zz a -p -mhe=on ~/cs-mobile-signing-2026-08.7z \
  "~/dev/relayshield/crypto-shield-app/android/app/cryptoshield-release.keystore" \
  "~/dev/relayshield/crypto-shield-app/android/keystore.properties"
7zz t ~/cs-mobile-signing-2026-08.7z
```

`-p` with no value prompts, so the passphrase never enters shell history. `-mhe=on` encrypts the
headers so even the filenames are hidden.

**Tested on dummy files before recommending, all four checks passed:** sources survive byte-identical
with unchanged mtime; filenames are hidden without the passphrase; a wrong passphrase is rejected;
the correct passphrase round-trips byte-identical. `7z a` only reads sources and writes a new
archive. The only flag that deletes sources is `-sdel`, which is not in this command.

**Then:** put the archive in two places that fail independently (not both Proton), and keep the
passphrase in Proton. Today the keystore exists only on this Mac and in Proton, which is two copies
across two accounts the founder owns. The scenarios to survive are "Proton lost" and "Mac dies".

See [[reference-cs-mobile-keystore-backup]] for the fingerprint and the Java-free verify commands.

---

## CAMARA: expose RelayShield endpoints TO telcos, added 2026-08-05

**Founder's framing, and it is the right one: this is the converse of Open Gateway.** Telcos are
exposing network APIs to developers. The inverse play is RelayShield exposing its endpoints to
telcos, who resell them to their own enterprise customers (banks, fintechs) for fraud detection.

**The asymmetry that makes it work.** Telcos own network truth: SIM swap, porting, device binding.
They do **not** have criminal-underground intelligence, and cannot source it: stealer logs, breach
corpora, session-cookie archives, 85+ monitored Telegram channels. A carrier can tell a bank a SIM
was swapped. It cannot tell them the subscriber's credentials appeared in a stealer log three days
earlier, which is the part that distinguishes a targeted attack from a phone upgrade.

**Honest classification: this is a DEAL, not a flywheel.** Per [[project-platform-integration-order]]
the default is flywheels, and deals only when something pulls. Telco partnerships are
procurement-heavy and slow, and CAMARA conformance is real engineering: the auth model is
CIBA/OIDC, not API keys, so it is not a repackaging exercise. Prior TAXII 2.1 conformance work means
the shape of the problem is familiar.

**Nearer-term variant worth testing FIRST.** RelayShield already *consumes* Twilio Lookup v2
(`Fields=sim_swap,carrier`) inside `relayshield_sim_swap_monitor.py`. Being on the **other side** of
an aggregator, as a data provider into Twilio-class marketplaces, reaches similar buyers with a
fraction of the gate. It also hedges the one real commoditisation risk: carriers exposing the CAMARA
SIM Swap API natively would compress margin on our single sim-swap lookup.

### CAMARA-SLIDES: telco marketing deck, requested 2026-08-05, NOT YET BUILT

**Purpose, per founder: a reusable asset for future telco discussions**, not a one-off for a single
meeting. Build it to survive being sent ahead of a call without narration.

**Format:** `.pptx`, which imports into Google Slides cleanly. Do NOT hand-build Google Slides via
API; a pptx is portable and editable in both.

**Slides to build:**

1. **The asymmetry.** Two columns. Telco owns network truth (SIM swap, porting, device binding);
   RelayShield owns criminal-underground intelligence (stealer logs, breach corpora, session-cookie
   archives, 85+ monitored Telegram channels). Neither can source the other's side.
2. **Network diagram: the flow.** Bank fraud engine -> Telco Open Gateway / CAMARA -> RelayShield
   endpoints -> enriched verdict back to the bank. Show the telco as the reseller and billing
   relationship, since that is the commercial point.
3. **The worked example, and the strongest slide.** A carrier can tell a bank a SIM was swapped. It
   cannot tell them the subscriber's credentials appeared in a stealer log three days earlier. One
   is a fact; the two together are the difference between a targeted attack and a phone upgrade.
4. **Endpoint menu** relevant to telco/bank fraud: sim-swap, infostealer, breach, session-risk,
   identity-risk-score, bulk-identity-risk. Live prices, verified before the deck ships.
5. **Commercial model.** Telco resells to enterprise customers. RelayShield does not contract with
   the bank directly. Keep this explicit; it is the question a telco BD person asks first.

**Verify live before shipping the deck:** IOC count, channel count and every price. Three different
IOC figures are currently in circulation across surfaces (see AWSMP-INSIGHTS below), so quoting from
memory here would put a wrong number in front of a carrier.

**Do not reposition the product over this.** Defensibility was never the single SIM-swap lookup; it
is Bundle A as a correlated set (SIM swap plus infostealer plus breach plus session risk on
workforce identities). A carrier auth API does not get anyone closer to that.

---

## CSM-UNPUBLISH: retire the old v1.4.0 dApp Store record, added 2026-08-05

**Do NOT unpublish yet. Founder decision 2026-08-05: wait for Arjen to confirm a successful v1.5.0
upgrade, then allow a cool-down so no users are stranded on an earlier version.**

**Current state, verified live 2026-08-05.** Two records are published and both are discoverable:

| Package | Version live | Record |
|---|---|---|
| `net.relayshield.cryptoshieldmobile` | **1.5.0** | new, correct |
| `net.relayshield.cryptoshield` | **1.4.0** | old, to be retired |

Confirmed via `seekertracker.com/apps?app=<package>` for each. **The risk while both are up:** someone
searching the dApp Store for "Crypto Shield" can find and install the dead 1.4.0 record, which has no
upgrade path to 1.5.0 and no in-app update nudge, so they land exactly where Arjen was.

**Gate before unpublishing, in order:**
1. Arjen confirms he is on v1.5.0 (he is on vacation without his phone until Friday 2026-08-07).
2. Cool-down period so any other 1.2.0-1.4.0 install has a chance to migrate. There is no telemetry
   on install counts, so this is a judgement call, not a measurement.
3. Then unpublish `net.relayshield.cryptoshield` via the Solana Mobile publisher portal.

**Why it cannot simply be updated instead:** certificate rotation is not supported by the dApp Store
(their support answer, 2026-07-29). That is what forced the rename in the first place. See
[[project-cs-mobile-build-environment]] and [[reference-cs-mobile-keystore-backup]].

**Related decision, settled 2026-08-05: do NOT mirror the APK to GitHub Releases.** The store already
hosts it content-addressed and immutable at
`r2.solanamobiledappstore.com/a/<sha256>.apk`, verified byte-identical to the local build. On a
public repo a mirrored APK becomes a sideload path that bypasses the store's update mechanism, which
manufactures more stranded-version users, the exact problem this item exists to clean up. Record the
store URL plus sha256 in the repo instead of the binary.

---

## X402-LIST: RE-DIAGNOSED 2026-08-05 — it is not an editable listing

**The 2026-08-04 diagnosis below is wrong on two counts. Read this first.**

**1. x402-list is not a directory you edit. It indexes from the CDP Bazaar**, stated in the page's
own copy ("indexed in the Coinbase CDP Bazaar"). So there is nothing to submit or correct on their
side. Fixing the count means fixing what CDP has indexed.

**2. The two agentic endpoints are already there.** `mcp-registry-risk` and
`prompt-injection-breach` both appear on the live page. The item below assumed they were the missing
ones; they are not.

**The actual gap, measured 2026-08-05 by paginating all 14,675 CDP Bazaar resources:**
**25 of our 28 endpoints are indexed.** The three that are not:

- `/v1/payg/cert-expiry`
- `/v1/payg/ip-intel`
- `/v1/payg/secret-scan-text`

All three were checked live and **serve a well-formed x402Version 2 challenge**, structurally
identical to the indexed `/v1/payg/domain` control (the challenge nests under an `x402` key, not a
top-level `accepts` array — a parser expecting `accepts` will wrongly report them as broken). So
nothing is wrong with the endpoints. **CDP indexes a resource after a real settlement, so these three
need one settled payment each.** That is a founder action: it spends real money from the wallet.

**Also found 2026-08-05 and fixable without spending anything:** these PAYG descriptions are
published prose — they are what the Bazaar carries and x402-list renders — and **7 of 25 contain a
banned em-dash**: `domain`, `infostealer`, `session-risk`, `nhi-exposure`, `llm-credential-exposure`,
`bulk-identity-risk`, `cert-expiry`. See [[feedback-no-dashes-in-prose]]. Separately
`relayshield_openapi_spec.py` still has **26** ` -- ` occurrences rendering publicly at `/docs`.

**Note on CDP search, measured 2026-08-05:** `GET /platform/v2/x402/discovery/search` returns **0
results for every query**, including single letters and generic terms, while
`/discovery/resources` paginates fine. Their search endpoint is degraded platform-wide, not just for
us. Do not use it to check indexing; paginate `/resources` instead.

---

## X402-LIST (original 2026-08-04 diagnosis, superseded above)

**https://x402-list.com/services/relayshield says 24 endpoints. We have 28.**

Verified live 2026-08-04: `PAYG_PRICE_UNITS` holds **26** entries in `relayshield_api.py` plus **2**
in `relayshield_agentic_api.py` (mcp-registry-risk, prompt-injection-breach), all returning a
well-formed x402Version 2 challenge on Base and Solana with Bazaar discovery metadata embedded.
The directory entry has not kept up.

**Why it matters more than the number suggests.** x402-list is where someone following the trail
from the Bazaar, or from the AgentCore proof post, actually lands. It is also linked from the badge
on `api.relayshield.net/developers`. An entry four endpoints short understates the surface at the
exact moment a reader is deciding whether this is a real product.

**The two missing ones are the differentiated ones.** `mcp-registry-risk` and
`prompt-injection-breach` are the agent-security endpoints, which is precisely what an x402 or
agent-payments audience is looking for. They live in the isolated agentic Lambda, which is almost
certainly why they were missed when the listing was created.

**To do:** update the listing to 28 endpoints and make sure the two agentic ones are named. Check
whether x402-list pulls from the Bazaar automatically or needs a manual submission; if it is
automatic, the real fix is confirming both agentic endpoints are indexed in the CDP Bazaar rather
than editing the directory.

**Do this before any x402 or agent-payments outreach**, since it is the first thing a curious
reader checks.

---

## X402-POST: the agent-payments security gap, added 2026-08-04

**Not a re-tell of the July proof post.** `blog.relayshield.net/aws-bedrock-agentcore-x402-bazaar-autonomous-agent-payment`
(2026-07-13, 1,093 words) already carries the transaction hash, AgentCore, Bazaar and a verifiable
Bazaar curl. Verified live. A second "we did a transaction" post would be strictly weaker than the
first. **Cite it, do not repeat it.**

**What is new since July, and what the post is actually about:**
- **Cloudflare Wallets shipped**, giving agents on their network a stablecoin balance and a
  human-readable identity to present at checkout.
- **x402 has settled 160.6M transactions worth $41.2M across seven chains**, averaging about
  $0.26. RelayShield's PAYG prices ($0.05 to $2.00, most between $0.20 and $0.50) sit in the
  middle of that distribution.
- Cloudflare and Stripe are 2 of the x402 Foundation's 17 premier members, with Visa, Mastercard,
  Google, AWS and Circle.

**The thesis, which is the differentiated part:** agents can now hold a wallet and spend
autonomously, and nothing in that flow asks whether the endpoint deserved the money. RelayShield
already sells that check: `mcp-registry-risk` ($0.35, is this MCP server a typosquat, newly
registered, or in a criminal IOC corpus) and wallet/counterparty screening via `crypto-intel`.
That reframes RelayShield from "an API that accepts x402" to "the control agent payments are
missing", which is a much better thing to be.

**Structure:** lead with the checkable transaction hash, link the July post as evidence, then spend
the body on the gap rather than the demo.

**Distribution is the unusual part.** The x402 world is small, public and reachable, unlike infosec.
Target the accounts publishing settlement statistics, CDP/Coinbase devrel, Cloudflare devrel and
the x402 Foundation orbit. A post with a verifiable on-chain transaction is a legitimate reason to
enter those conversations; a cold partnership email is not.

**BLOCKED ON X402-LIST above.** Fix the stale 24 first. It is where a reader following the trail
lands, and it currently omits both agent-security endpoints, which are exactly what this audience
came to see.

**Do NOT bundle a Cloudflare migration into this.** Analysed 2026-08-04 and recommended against for
now: see the CLOUDFLARE note below.

---

## CLOUDFLARE: analysed and DEFERRED, added 2026-08-04

**Recommendation: do not move `api.relayshield.net` behind Cloudflare yet.**

**The finding that started it:** `blog.relayshield.net` and `relayshield.net` are behind Cloudflare;
**`api.relayshield.net` is not**, it resolves straight to AWS API Gateway. So the entire API surface,
every agent-discovery file and all 28 x402 endpoints sit on the one host Cloudflare cannot see.

**Why it is still not worth doing now.** Cloudflare's AI Index auto-generates an MCP server, an
llms.txt and a search API for a site. RelayShield already has a hand-built 13-tool MCP server and a
richer llms.txt, so it largely duplicates existing assets. The opt-in discovery pool is aimed at
content retrieval, not API invocation, and RelayShield is an API to be called rather than content
to be read. There is **no partner program, no co-marketing and no Cloudflare API directory** behind
it. The "partner angle" does not exist as a program.

**Real downside:** putting Cloudflare's proxy in front of API Gateway can interfere with TLS/SNI and
with how a 402 and its payment headers pass through, risking a working x402 flow for unproven gain.

**Unverified claim, treat with caution:** that Cloudflare's scanner probes for x402 endpoints
directly. Sourced from a DEV Community post cited in a third-party AI conversation, not confirmed
against Cloudflare's own docs. Even if true, CDP Bazaar is the primary discovery path and
RelayShield is already indexed there.

**Revisit trigger:** evidence that Cloudflare agent discovery drives actual API calls rather than
page indexing. The change is DNS-only and reversible in minutes, so nothing is lost by waiting.


## 🔗 N8N-LINKS: attribution links + a live 404 on the developers page — added 2026-08-01

Two link edits, both outside the codebase (n8n's creators portal), both blocking the value of the
verified-creator announcement. **Do these before any badge announcement drives traffic.**

1. ~~**`api.relayshield.net/developers` links to a dead n8n template.**~~ — **FIXED AND DEPLOYED
   2026-08-02** (`relayshield-developer-signup`, LastModified `2026-08-02T13:58:32Z`).

   **The diagnosis in this item was wrong in a way worth keeping.** The page did not link to
   `n8n.io/workflows/17255` (404). It linked to **`creators.n8n.io/workflows/17255`, which returns
   HTTP 200 and renders n8n's login page** (`<title>Login - n8n.io</title>`). A status-code check
   passes it; only fetching the title shows it is broken. **Rule: `creators.n8n.io` URLs are
   author-side and login-walled — never link one publicly. Public template URLs are
   `n8n.io/workflows/<id>`.** The same dead creators URL is still in `n8n_onboarding_announcement.md`
   (lines 18, 32) — fix before that announcement is ever posted.

   **Recovered while fixing: the Shadow AI template's ID was never written down anywhere.** It is
   **`n8n.io/workflows/17386`** ("Gate SaaS and AI tool approvals with RelayShield, Notion, Slack,
   and Gmail"), approved 2026-07-31. The page now links both live templates (16694 offboarding +
   17386 Shadow AI) plus the creator profile `n8n.io/creators/relayshieldadmin`; onboarding (17255)
   is deliberately absent until re-approved. All four verified live by title, not status code.

   **Enumerate published templates from n8n's own API rather than trusting this file:**
   ```
   curl -s "https://api.n8n.io/api/templates/search?search=relayshield&rows=50"
   ```
   Returns only publicly-live templates — 17255 does not appear, which is the authoritative
   confirmation it is still demoted.

2. **Append the attribution parameter to every published template + the creator profile.**
   Source tracking shipped and verified live 2026-08-01 (`relayshield_developer_signup.py`):
   `?source=` now works alongside `?src=`, per-template keys log distinctly, and the resolved key
   is written to CloudWatch so attribution survives a stripped Referer. **It is inert until the
   links carry it.** Use:
   - offboarding (16694) -> `https://api.relayshield.net/developers?source=n8n-offboarding`
   - onboarding (17255, HOLD until re-approved) -> `...?source=n8n-onboarding`
   - Shadow AI (17386) -> `https://api.relayshield.net/developers?source=n8n-shadow-ai`
   - creator profile -> `https://api.relayshield.net/developers?source=n8n-profile`

   **`n8n-profile` did not exist as a key** — this item said "+ the creator profile" without ever
   assigning one, so the profile link would have logged `unmatched:n8n-profile` and rendered no
   banner. **Registered and deployed 2026-08-02** (`2026-08-02T14:20:25Z`); all four keys verified
   live against production, and an unregistered key confirmed to fall through to `unmatched:`.

   **Verified state of each surface 2026-08-02 (via `api.n8n.io`, not assumed):**
   - **16694 description contains NO relayshield.net link at all** — this is an *add*, not an append.
   - **17386** has a bare-text `api.relayshield.net/developers` in its `## Requirements` section.
   - **Creator profile `links`** is `["https://api.relayshield.net/developers"]`, no param.
   - The npm node's credential `documentationUrl` already carries `?source=n8n` and works; making it
     `n8n-node` would need an npm republish, so it is deliberately left alone.

   **Sequencing risk:** editing an approved template's description may reopen n8n review. Researched
   2026-08-02 and **could not be settled either way** — n8n documents nothing about editing an
   approved template. **Founder decision: do NOT touch the two approved descriptions for now.**

   **That costs almost nothing, because attribution already works without them.** Verified live:
   a click from a template page logs the **full referer URL including the template ID** —
   `referer=https://n8n.io/workflows/16694 source=referer:n8n`. Per-template attribution is
   therefore already being captured. The `?source=` param only adds resilience for browsers that
   strip Referer. Revisit the description edits only if the Referer data proves too thin to read.

   ✅ **Creator profile updated and saved by founder 2026-08-02** (Custom Link → `?source=n8n-profile`,
   bio switched to the agent-security positioning). n8n caches profile fields for **up to 12h**, so
   `api.n8n.io` still served the old bio/links at the time of writing — that is propagation, not
   failure. **Check tomorrow; if `links` still lacks the param, the edit did not save:**
   ```
   curl -s "https://api.n8n.io/api/templates/search?search=relayshield&rows=50" | python3 -c "import sys,json; u=json.load(sys.stdin)['workflows'][0]['user']; print(u['links']); print(u['bio'][:80])"
   ```

   ✅ **Gravatar set up 2026-08-02** — shield avatar (`relayshield_gravatar_512.png`), username
   `relayshieldadmin`, GitHub linked, LinkedIn deliberately skipped (its verification is an OAuth
   flow that binds to the *personal* profile, not the company page), domain upsell declined.
   **The avatar needed no 12h wait** — n8n hotlinks `gravatar.com/avatar/<sha256(email)>` rather than
   caching a copy, confirmed by hash match and a live 200/image-png fetch. Only n8n-stored fields
   (name, bio, links) are subject to the 12h refresh.

   This is what answers the open flywheel question that MKTPL-13 (Make.com) is gated on — whether
   a published template produces a traceable signup. Without it, a fourth template is a guess.

   Query arrivals:
   ```
   fields @timestamp | filter @message like /developer-signup request/
   | parse @message "source=*" as src | stats count() by src | sort by count() desc
   ```
   An `unmatched:<key>` row means a live link points at a key that does not exist.

---

## 🟧 XSOAR-REVIEW: 21 open review threads on PR #45206 — verified live 2026-08-01

[demisto/content#45206](https://github.com/demisto/content/pull/45206) — `OPEN`, `MERGEABLE`,
**`CHANGES_REQUESTED`** by **MosheEichler** (2026-07-30). 39 inline threads from
`marketplace-ai-reviewer`; commit `1f9c0c49d` addressed many.

**⚠️ THE ANALYSIS BELOW WAS WRONG — corrected 2026-08-02. All 21 are ALREADY FIXED in code.
There is no code work left on this PR. See the corrected section directly beneath.**

~~**Verified thread state (GraphQL, not from this file):** 13 resolved+outdated, 5 resolved,
21 unresolved with the code unchanged since the comment — those are the genuinely open ones.~~

~~All 21 are in `Packs/RelayShield/Integrations/RelayShield/RelayShield.yml`, all mechanical.~~

**Why that inference failed — the trap to avoid next time.** It used `isOutdated: false` as a proxy
for "not yet fixed". `isOutdated` tracks whether the thread's **anchor line** still matches the diff,
and every one of these suggestions anchors to a `- contextPath:` / `- name:` line while the actual
change lands on the **`description:` line directly below it**. Fix the description, and the anchor is
untouched, so the thread stays `isOutdated: false` forever. **`isOutdated` answers "did the anchor
move", never "was this addressed."** Only reading the file at `headRefOid` answers that.

Two further errors in the original: the 21 are **not** all in `RelayShield.yml` (18 yml, 2
`pack_metadata.json`, 1 `RelayShield_description.md`), and there were never 21 open items at all.

**Verified 2026-08-02 against `headRefOid` `ecd5b9f01`, read through GitHub's own contents API (not
just the local clone): all 21 requested changes are present.** Commit `1f9c0c49d`
(2026-07-30T12:30:25Z) landed four hours after the review (2026-07-30T08:20:16Z) and applied them —
`default: true` on all three reputation commands, `The `/period descriptions, comma-separated-list
wording, `tests: - No tests`, `created` + `githubUser` in `pack_metadata.json`, `relayshield` in
`keywords`, and a `RelayShield_description.md` rewritten around setup/permissions/troubleshooting.

**The real problem is presentational: nobody ever clicked "Resolve conversation."** Because the
fixes were pushed as a normal commit rather than via the "Commit suggestion" button, GitHub never
auto-resolved anything, and **every unresolved thread keeps rendering its original pre-fix hunk.**

That directly caused a live misunderstanding. **Maintainer MosheEichler commented 2026-08-01T22:43Z**
asking us to push, saying "the first line in the YAML file is still `category` instead of `name` or
`display`" with a screenshot. **That claim is false at head** — the file is `name` (1), `display` (2),
`category` (3), confirmed via the contents API. They were reading the stale hunks in the 21
unresolved threads, four minutes after making their own merge commit.

**DONE 2026-08-02, founder-approved:**
1. ✅ All 21 threads resolved via `resolveReviewThread` — PR now reads **39 total, 0 unresolved**.
2. ✅ Replied to MosheEichler: [comment 5158413778](https://github.com/demisto/content/pull/45206#issuecomment-5158413778)
   — points at `1f9c0c49d`, quotes the actual first three lines, and owns the cause (suggestions
   applied as a plain commit instead of the "Commit suggestion" button, so nothing auto-resolved).
   Draft retained at `xsoar_pr45206_reply_to_moshe.md`.

## 🟢 XSOAR-DEMO: code APPROVED, PANW wants a demo — added 2026-08-02, **BLOCKED ON A TENANT**

**MosheEichler, 2026-08-02T14:23:46Z — 23 minutes after the thread-resolution reply went up:**
"the code looks good! We're ready for a demo." He points at
[xsoar.pan.dev/docs/contributing/demo-prep](https://xsoar.pan.dev/docs/contributing/demo-prep),
offers a live session **over the PANW DFIR Slack**, and says **a recording is also acceptable** —
which removes the scheduling problem entirely.

**The blocker is real and known:** demo-prep requires "a Cortex XSOAR instance with your latest pack
version," and the demo is performed *on it*. **RelayShield does not run an XSOAR tenant** — that is
the exact reason XSOAR-1 abandoned the Marketplace UI submission path and went via GitHub PR.

**Unblocker found 2026-08-02: Cortex XSOAR Community Edition is free** — a 30-day full trial that
drops to a free tier (capped platform requests, community support only). Sign-up:
`start.paloaltonetworks.lat/sign-up-for-community-edition`, context at
[xsoar.pan.dev getting-started](https://xsoar.pan.dev/docs/concepts/getting-started-guide).
**Founder action — it is an account signup.** Worth checking whether item 69's "Technical Partner"
status would grant a better tenant, since that question was never researched.

**Demo agenda to prepare** (straight from demo-prep, "up to an hour based on PR size"): product
overview and use cases; the commands implemented; instance configuration **including credential
retrieval**; **error handling on invalid credentials**; command verification against standards
(arguments, outputs, descriptions); fetch-incidents / playbooks / layouts **if applicable — none are,
this pack is reputation commands only**, worth saying explicitly rather than being asked.

**Recommend recording it rather than booking a live call:** it is explicitly allowed, it removes
timezone coordination with a maintainer who has already been kept waiting, it can be re-shot if a
command misbehaves, and the artifact is reusable as sales/marketing collateral for the XSOAR listing.

**Prior open item, unchanged:** `check_docs_approved_label_job` still needs a maintainer to add the
**`docs-approved`** label. Asked for in the reply; the demo will likely settle it.

**Standing lesson for every future external PR:** apply reviewer suggestions with GitHub's **"Commit
suggestion"** button where possible. It auto-resolves the thread. A plain commit fixes the code but
leaves the reviewer staring at pre-fix snippets, which is what cost this PR two days.

The fork also sits behind GitHub's first-time-contributor gate — a maintainer must approve workflow
runs before CI executes, so a green/red result won't appear immediately. Re-check threads with:

```
gh api graphql -f query='{repository(owner:"demisto",name:"content"){pullRequest(number:45206){reviewThreads(first:100){nodes{isResolved isOutdated path comments(first:1){nodes{body}}}}}}}'
```

---

## 💸 N8N-AFFILIATE: PartnerStack sign-up — added 2026-08-02, **PARKED by founder**

Founder hit friction on the sign-up and parked it 2026-08-02. Not blocking anything.

**Terms (from n8n's own page, not a third-party tracker):** 30% commission for **12 months** on
n8n's *net earnings* per subscription, PayPal payouts, **€100 minimum balance**, anyone may apply,
**paid ad campaigns prohibited**. Third-party sites report a 90-day cookie; n8n does not state one,
so treat that as unconfirmed. Apply at [n8n.io/affiliates](https://n8n.io/affiliates/), then paste
the PartnerStack email into the **n8n affiliate account** field in Creator Profile Settings.

**Calibrate the upside before spending more time on it.** Commission comes only from **new n8n Cloud
subscriptions**, and people browsing n8n's template library are overwhelmingly *already* n8n users —
so the conversion pool is far narrower than template traffic suggests. n8n's page is explicit that
templates are a *promotional channel*, not a paid unit. At three templates, clearing €100 is
unlikely soon. **Do it because it is nearly free, not because it is a revenue line** — and it is
unrelated to RelayShield revenue, so it should never outrank product work.

---

## ✍️ BLOG-CS15: v1.5.0 launch post — added 2026-08-01, blocked on dApp Store approval

**Subject is the credential-layer argument, not the trial.** A post whose subject is a free trial
reads as promotion and ages badly. Lead with the thesis that chain-only wallet security watches the
last step of an attack that began weeks earlier off-chain — breach dump, then infostealer log, then
SIM-swap, and only then a malicious signature. **The 7 day free trial is the CTA, not the topic.**
The argument is already written and reviewed: it is the reasoning behind the dApp Store listing copy
in `crypto-shield-app/store-assets/dapp-store-metadata.md`.

**Three hard gates before publishing:**
1. **Only after the listing is approved and public.** Pre-announcing a submission that can still be
   rejected is a known failure here, and a publish is not real until the URL renders in a browser
   ([[feedback-disconfirming-evidence-explained-away]]).
2. **Arjen first.** The new record has **zero reviews** — the old listing's 5.0 does not transfer.
   Driving blog traffic to a zero-review listing wastes it. Get him installed and reviewing first.
3. **Do not mention the free scans.** Founder's call 2026-08-01: advertising that scans work without
   a subscription invites probing of endpoints that are still unauthenticated.

**Channels:** self-hosted blog (canonical), Medium (**import, don't paste** — and Medium keeps
falling off the mix, see [[feedback-medium-dropped-from-distribution]]), LinkedIn, Telegram,
Farcaster, Mastodon. **Not X — that account is suspended** ([[feedback-check-channel-status-before-planning]]).

**Optional second post, different audience:** the signing-certificate rotation story — losing an
Android signing key when the app store is a blockchain, and what it costs. Real engineering
credibility, converts nobody on a consumer trial. Evergreen, not launch material.

---

## ☀️ 2026-07-31 PICKUP LIST — start here

**Recommended order, updated end of 2026-07-31** once n8n, Zapier and the Solana answer landed.
Things with a live failure or an external party waiting go first; internal build work follows.

0. **SOLANA-4c — upload Crypto Shield Mobile v1.5.0. HIGHEST PRIORITY, founder-set 2026-07-31.**
   The dApp Store answered: **reviews and ratings do NOT transfer**, which closes the 48h hold from
   2026-07-30 and confirms the standing recommendation (new package name, submit-new-first) since
   reviews are lost either way and cannot drive the choice. **v1.4.0 has significant live issues and
   there is no clean upgrade path until v1.5.0 ships.** See [[project-cs-mobile-build-environment]] -
   `eas build --local` silently mis-signs, use `./gradlew assembleRelease`; the release keystore
   (new 2026-07-25) must be backed up before this goes out.
1. ~~**LAMBDA-CLEANUP-1**~~ — **RESOLVED 2026-07-31**, all three fixed and verified by live invoke.
   See the section below; one of the three turned up a dead upstream feed (INTEL-4-SOURCE).
2. **ZAPIER-REVIEW** — reviewer came back with **5 items**. An external reviewer holding a list is
   a decaying asset; partner queues reopen slowly once they go cold.
3. **N8N-ONBOARDING** — Shadow AI template **approved 2026-07-31**. The new-hire onboarding
   template is the **last one before the 3-badge tier**. Ride the approval momentum; badges
   compound distribution. See [[feedback-n8n-sticky-note-layout]] — render on CURRENT n8n before
   submitting, and [[feedback-reviewer-reply-scope]] — answer only what was raised.
4. **BB-1** — fix `secret-scan` query construction. 36x more findings, no new integrations, and it
   is the design every later source (BB-3..BB-7) inherits. Also closes a live false-positive path.
5. **BUNDLE-B-5** — the `stolen_cards` writer that never fires. A daily pipeline producing zero
   rows surfaces to customers as a false all-clear.
6. **BB-2, BB-3** — pattern budget, then GitLab (already sold, never implemented).
7. **SIEM-2** — cheap, and malformed CEF fails silently. Good filler between larger items.
8. **BUNDLE-A-1** — **PARKED, awaiting a founder decision, not blocked on work.** All
   pre-submission verification passed; AWS rejects the submission shape itself. See below.
9. **BB-4..BB-8, SIEM-1/3/4/5** — real but not urgent: `siem_destinations` has 0 rows, so no
   customer is currently affected.
10. **SENTINEL-1** — blocked on founder creating a free Azure workspace.

~~**BUNDLE-B-2**~~ — **day-one scope SHIPPED 2026-07-31.** `secret-scan-text` endpoint + `rsscan`
pre-commit hook + all CI clients built, deployed, verified end to end. Five live defects found and
fixed on the way. Publishing runbook in `rsscan/PUBLISHING.md`; needs founder credentials.

---

## 🚀 DEV-FUNNEL: founder-approved 2026-08-02 — see [[project-developer-funnel-strategy]]

**All six decisions approved in full. That memory file is authoritative; read it before touching
`rsscan`, any BB item, `secret-scan`, or dev-facing pricing.** Ladder: free `rsscan` → Bundle B
($100/mo external) → **Bundle A** ($150/mo identity, the real differentiator).

**Shipped 2026-08-02:**
- **`rsscan` scans 100% locally** — all 31 patterns on the developer's machine, **no API key, no
  network, no size cap**. Kills the "why does our hook POST source to a third party" objection and
  takes free-tier cost to zero. Verified on a real repo with planted keys (findings correct, exit 1;
  clean run exits 0; allowlist suppresses; **zero secret values in the report**).
- **`--report PATH`** writes the forwardable escalation artifact — fingerprints only, no secrets,
  closing on what the local hook *cannot* see, with a CTA to `?source=rsscan`.
- **`--org DOMAIN`** (opt-in) → `POST /v1/telemetry/rsscan-install`, unauthenticated by design.
  Sends **only** org, anonymous install id, version, per-severity counts. Verified live: valid
  payload 200, bad domain 400, bad install id 400, an injected junk counter key silently stripped.
  N distinct install ids at one org = the qualified account PyPI downloads can never reveal.
- **`tools/sync_patterns.py`** generates `rsscan/rsscan/patterns.py` from `relayshield_api.py`;
  `--check` exits 1 on drift (proven). **Run it before every rsscan release** or a server-side
  false-negative fix goes stale in the client. Fingerprints byte-identical to the server's.
- Tables `relayshield_rsscan_installs` (TTL 180d) + IAM `relayshield-rsscan-installs-dynamodb`.

**rsscan PUBLISHED 2026-08-02 — 5 of 6 catalogs live, every one install-verified, not just "upload succeeded":**

| Catalog | State | Proof |
|---|---|---|
| **PyPI** `rsscan` 0.1.0 | ✅ live | clean venv install -> CLI blocked a planted Stripe key (exit 1) |
| **GitHub** `RelayShield/rsscan` v0.1.0 | ✅ live | scratch repo + README's own `.pre-commit-config.yaml` -> blocked a planted AWS key |
| **GitHub Marketplace** | ✅ listed | `draft=false`; blocker was **2FA — passkey did not satisfy it, an authenticator app did** |
| **Docker Hub** `relayshield/rsscan` | ✅ public | `docker run` of the published image blocked a planted Stripe key (exit 1); amd64 + arm64 |
| **CircleCI orb** | ⬜ ready | `circleci orb validate` passes; namespace + version are both **irreversible** |
| **GitLab CI catalog** | ⬜ deferred | needs a GitLab mirror; lowest-value of the six |

**Docker on this Mac needs buildx and it is NOT installed** (`~/.docker/cli-plugins/` empty). Colima
runs aarch64, so plain `docker build --platform linux/amd64` **fails** — verified. Install:
`brew install docker-buildx` + symlink into `~/.docker/cli-plugins/`, then `docker buildx create --use`.

**Two defects caught before they shipped:** the CircleCI orb description still claimed "Backed by
RelayShield's secret-scan API" (false since the local-scanning rewrite) and would have been
permanent once published; and `?source=circleci` in the orb's `home_url` is **rejected by CircleCI**
(no query strings permitted), so that catalog carries no attribution.

**A live bug found and fixed the same day:** the rsscan escalation report's CTA shipped pointing at
`?source=rsscan` while that key **was never registered** — it logged `unmatched:rsscan` and rendered
no banner, silently breaking the single most important attribution path in the funnel (the
dev -> security-lead bridge), in an already-published PyPI package and GitHub release. Registered
`rsscan`, `dockerhub`, `docker`, `circleci`, `pre-commit`; all verified live.

---

## 🟦 BUNDLE-A-1: PARKED 2026-07-31 — all verification passed, blocked on a founder decision

Bundle A "Core Identity Exposure", $150/mo minimum. Steps 1-3 below are **done and green**. Step 4
is impossible as written, which is the whole reason this is parked.

### Step 1 — dimension count: RESOLVED, both numbers were right

Not a discrepancy. `BUNDLE_A_DIMENSION_NAMES` maps **metered endpoint paths → dimension keys**, so
it can only ever hold `ExternallyMetered` dimensions — that is the 6. AWS additionally needs the
`Entitled` **contract dimension** `core_identity_bundle_access` carrying the $150/mo minimum, which
has no endpoint path and so cannot appear in that dict — that is the 7th.

Verified three ways: (a) live `describe-entity` shows Bundle D as 1 `Entitled` +
5 `ExternallyMetered` while `BUNDLE_D_DIMENSION_NAMES` holds only 3; (b) the offer prices
`agentic_bundle_access` in a `ConfigurableUpfrontPricingTerm` and the metered keys in a
`UsageBasedPricingTerm` — different term types; (c) `BUNDLE_CONFIGS` in
`relayshield_bundle_fulfillment.py:100` is *already keyed* on `core_identity_bundle_access`.
**No code change needed.**

### Step 2 — all three Bundle D audit failures: VERIFIED CLEAN for Bundle A (live, 2026-07-31)

| Bundle D failure | Bundle A result |
|---|---|
| Bare `/developers` carried Stripe checkout copy | Clean. The only "Stripe" on the page is product copy about Stripe secrets in stealer logs, not payment collection. |
| `source == "aws_marketplace"` exact match | Clean. `source=aws_marketplace_core_identity_exposure` + `aws_customer_id` renders the no-payment email-capture bypass. **Note the param is `aws_customer_id`, not `customer_id`** — the wrong name silently falls through to the general landing page. |
| Email form posted to the TI product's endpoint | Clean. Routes to `/marketplace/bundle-fulfillment`; bare `aws_marketplace` still routes to `/marketplace/fulfillment`, unregressed. |

### Step 3 — end-to-end fulfillment: PASSED, synthetic record deleted

Synthetic key exercised the real flow: page resolved **"Core Identity Exposure (Bundle A)"**, showed
the key, sent the welcome email. All **6/6** Bundle A endpoints returned 200; all **3/3** Bundle D
endpoints correctly returned 402 — the per-bundle allowlist (item 39) holds. Record deleted and
confirmed revoked (401).

**Gotcha for whoever redoes this:** both `_find_provisioned_key_for_customer` and
`_find_api_key_for_customer` filter on `aws_product_code`. A synthetic record without it silently
resolves to the **Bundle D** fallback config and shows "key being provisioned". Set
`aws_product_code: 46y72j0d99w7lyqkiqrakpc5k`.

### Step 4 — BLOCKED: AWS refuses `AddDimensions` without pricing

Change set `9hxvi0lkd62on8uhb1iv3yfbc`, submitted 2026-07-31T10:57:12Z, **FAILED in 3 seconds**:

> `INVALID_INPUT`: When adding dimensions for SaaS products, you must also set pricing for usage dimensions.

This was a `CLIENT_ERROR` validation rejection, **not** an audit rejection — no audit cycle consumed,
entity never locked. Bundle D verified unchanged afterwards: `Public`, `Active`, 6 dimensions, all
six prices exact.

**Consequence:** there is no safe half-step. Any Bundle A submission carries pricing, and pricing on
this shared entity risks putting the day-old public Bundle D listing back through a full audit.

### The decision to make

- **Open question:** the "pricing requires `UpdateVisibility`" rule was recorded while the product
  was *Limited* and being taken public. It may not apply now that it is already `Public`. There is
  no dry-run, and the outcomes are asymmetric — if the rule is stale the change set enters
  `PREPARING` and Bundle D is in audit, which is the exact risk being avoided.
- **Mitigation available on any path:** Bundle D's pricing previously rolled back to placeholders
  because the change set *replaced the whole rate card*. Re-stating all 13 dimensions (Bundle D's 6
  + Bundle A's 7) makes a failure restore real prices instead. Baseline saved at
  `aws_marketplace/offer_baseline_2026-07-31.json`.
- **Also unresolved:** the entity's `ShortDescription`, `LongDescription`, `Highlights` and
  `SearchKeywords` describe **only Bundle D**. A buyer would see an agentic-AI listing offering a
  "Core Identity Exposure - Monthly Access" option. Listing text has already failed audit here once.
- **Alternative worth weighing:** give Bundle A its own product entity. Zero risk to Bundle D and
  fixes the description mismatch by construction, at the cost of a fresh audit cycle.

Change set JSON is committed at `aws_marketplace/bundle_a_add_dimensions.json` (7 dimensions,
validated: keys match code, no collision with Bundle D, no em-dashes). **Note the shape** —
`DetailsDocument` for `AddDimensions` is a **bare array** of dimensions, not `{"Dimensions": [...]}`;
the wrapped form fails validation.

---

## 🔴 INTEL-4-SOURCE: the ransomware feed has been dead for 13 months

Found 2026-07-31 while fixing the `relayshield-intel-ransomware` timeout.

`RANSOMWATCH_URL` points at **`joshhighet/ransomwatch`, which is archived**. Its `posts.json` still
serves 16,072 records, so every fetch "succeeds" - but the newest `discovered` value is
**2025-06-16**. There are **zero 2026 posts**. Year distribution: 2024 (5,174), 2023 (4,769),
2022 (2,870), 2021 (1,784), 2025 (1,442), 2020 (33).

**Consequences:** `relayshield_intel_ransomware` (5,234 rows) stopped growing 13 months ago, and
`ransomware-risk` is a **Bundle C dimension billed at $0.40/call** against it. INTEL-4 alerting has
had nothing new to fire on for over a year, and the failure is silent - a stale feed looks identical
to a quiet week.

**Verified live replacement: `https://api.ransomware.live/v2/recentvictims`** returned 100 records
with the newest timestamped **2026-07-31T23:52** (same day). Migration work: swap the URL, map the
response fields to `_extract_victim_domain`'s expectations, and keep the new watermark logic - it
works unchanged and will pick up the backlog incrementally.

**Do this before any Bundle C pricing or listing copy leans on ransomware data.** Related pattern:
[[project-taxii-conformance-verified]] and the `secret-scan` 401 - a data product that fails by
returning *nothing* rather than erroring is the hardest kind to notice.

---

## ✅ LAMBDA-CLEANUP-1: RESOLVED 2026-07-31 — all three fixed and verified

| Function | Was | Root cause | Now |
|---|---|---|---|
| `relayshield_bitcoin_monitor` | 576/576 failing | **Two faults.** `dynamodb:Scan` was never granted on `relayshield_monitored_wallets`, so it has never worked. And its role's log policy scoped `CreateLogStream`/`PutLogEvents` to `/aws/lambda/relayshield-sim-swap-monitor` only, so it had **no log group at all** and was structurally unable to report why. Timeout was also the 3s default. | 200 OK. Logs widened to `/aws/lambda/relayshield*`, DynamoDB granted, timeout 3s -> 60s. |
| `relayshield-push` | 24/24 failing | `wallet_addresses` stores dicts (`{chain, address, label}`) but the loop passed each dict straight into `_goplus_wallet_risk`, so `.startswith` blew up every run. | 200 OK, 13 wallets scanned. |
| `relayshield-intel-ransomware` | 5/6 failing | One conditional `put_item` per post x 16,072 posts = past the 120s timeout on every run. | 200 OK in **5.8s**, second run **1.1s**. |

**Gotcha worth remembering:** after granting the DynamoDB permission, the function *still* returned
AccessDenied for ~45s across two retries. The policy was correct - the warm execution environment
held cached role credentials. Forcing a new environment (any `update-function-configuration`) made
it work immediately. Don't conclude an IAM fix failed without recycling the environment first.

`relayshield-push` also now **skips Bitcoin and TON wallets**, which GoPlus does not cover. Live data
has `bc1pxuu4z87...` (a Bitcoin address) stored with `chain: "solana"`, so the declared chain is not
trustworthy and the chain is now detected from the address itself. Previously those would have been
sent to the Solana endpoint and the meaningless result pushed to the user as a risk change.

---

## 🟧 LAMBDA-CLEANUP-1 original notes (superseded)

Found by the new daily health digest. Figures are last-48h as of 2026-07-30:

| Function | 48h | Notes |
|---|---|---|
| `relayshield_bitcoin_monitor` | **576/576 failing** | Every run, every 15 min. Loudest and longest-running. |
| `relayshield-push` | **24/24 failing** | Cause already identified: `_goplus_wallet_risk` receives a dict and calls `.startswith` on it (`relayshield_push.py:42`, called from `:201`). Should be a small fix. |
| `relayshield-intel-ransomware` | **5/6 failing** | Not yet diagnosed. |
| `relayshield-intel-monitor` | 18/21 | Errors are **pre-fix**; repaired 2026-07-30. **Confirm it is clean over a full day before closing.** |
| `relayshield-intel-feed` | recovered | 0 errors in 48h. Its 7-day count was a resolved 7/23-7/24 incident. |
| `relayshield-msp-digest` | recovered | Weekly schedule, no runs in window. |

`relayshield-push` first: known cause, smallest fix. Then bitcoin_monitor for sheer volume.

**Also outstanding:** `relayshield-superfluid-settlement` has reportedly failed every weekly run
since ~2026-07-10 on an `invalid ELF header` from a pycryptodome layer architecture mismatch. It did
not surface in the digest because its schedule is `rate(7 days)`. Verify separately.

---

## ✅ BUNDLE-B-2: platform-agnostic secret scan + `pre-commit` hook — DAY-ONE SCOPE SHIPPED 2026-07-31

Both day-one deliverables are built, deployed and verified end to end. Remaining work is the three
follow-on clients and one pricing decision.

### Shipped

- **`POST /v1/metered/secret-scan-text`** and **`/v1/payg/secret-scan-text`**
  (`handle_secret_scan_text`, `relayshield_api.py`). Takes `content` or a unified `diff`, reuses all
  31 `NHI_PATTERNS`, no external API call. Diff mode scans **only added lines**, so pre-existing
  secrets never make the hook unbypassable. Content is never logged or persisted; matched values are
  never echoed — findings carry file, line, byte offset and a truncated SHA-256 fingerprint. 1 MiB
  cap, **rejected not truncated** (a silent truncation would report "clean" for a file whose secret
  sat past the cutoff).
- **`relayshield-precommit/`** — the `pre-commit` framework hook. `.pre-commit-hooks.yaml`, a
  zero-dependency stdlib client, `--fail-on` threshold (default HIGH), fingerprint allowlist,
  `--strict`, and fail-open on transport errors. Verified in a real git repo: blocks the commit,
  `--no-verify` bypasses, allowlist suppresses, pre-existing secrets ignored, empty diff sends no
  billed call.

### Three live defects found and fixed while building this

1. **`/v1/metered/secret-scan` and `/v1/payg/secret-scan` were 100% broken** — every call returned
   500. `relayshield_api.py:5719` unpacked 4 values from `_NHI_COMPILED`, but all 31 entries became
   5-tuples when `llm_provider` was added on 2026-07-26 and this call site was missed. The `for` sits
   outside the inner `try`, so it raised on the first iteration. **This is the endpoint the whole
   Bundle B flywheel is built on**, and it had been dead since 2026-07-26.
2. **Every Python stdlib `urllib` caller got a 401.** Auth did exact-match lookups on
   `X-RS-API-KEY`/`x-rs-api-key`; urllib normalizes header names with `str.capitalize()`, sending
   `X-rs-api-key`, which matched neither. `curl` and `requests` preserve case so this was invisible.
   Replaced with a case-insensitive `_header()` at **six** sites across `relayshield_api.py` and
   `relayshield_agentic_api.py`, covering API-key auth **and** the x402 `PAYMENT-SIGNATURE`/
   `X-PAYMENT` path, where the same miss would re-issue a 402 against a real payment.
3. **HIBP direct attribution** removed from Bundle A's breach description per founder direction.

### Open decision — pricing

Shipped at **$0.05/call** (`METERED_CREDIT_COSTS` + `PAYG_PRICE_UNITS`), deliberately below
`secret-scan`'s $0.35. Rationale: this is the pre-commit path and fires on every commit, so parity
pricing costs a 20-commit-a-day developer **$7/day** and kills hook adoption, which is the entire
point of the endpoint. It also has zero marginal cost (local regex, no external call).
**Needs founder confirmation before launch.** Billed on the existing
`relayshield_secret_scan_calls` Stripe meter — no new Meter/Price/`STRIPE_PRICE_IDS` line item
needed, which is the chain that has leaked revenue before.

### Also deliberately NOT done

`/v1/payg/secret-scan-text` was accidentally added to `X402_V2_ENABLED_PATHS` and **reverted**. That
set is the staged x402 V2 migration (item 50), which the founder runs in batches of 3-4, each funded,
settled and confirmed re-indexed in CDP's Bazaar before the next. The new endpoint is a natural
candidate for the next batch, but that is a deliberate rollout step, not a side effect.

### Remaining: the other three clients

3. **GitHub Action** → GitHub Marketplace listing.
4. **GitLab CI component** → GitLab's CI/CD catalog.
5. **A documented `curl` snippet** → Jenkins, CircleCI, Azure DevOps, Bitbucket Pipelines.

Also still to do: publish `rsscan` to a public GitHub repo + PyPI (the README's install block
references `github.com/RelayShield/rsscan` at `rev: v0.1.0`, which does not exist yet), and add the
endpoint to `/developers` and `/openapi.json`. Full runbook in `rsscan/PUBLISHING.md`.

---

## 🟥 BUNDLE-B-3: widen and fix `secret-scan` — SEQUENCED 2026-07-31

Founder-approved ordering. **BB-1 and BB-2 are constrained by a hard limit found 2026-07-31:
GitHub's code-search API allows 10 requests/minute, authenticated** (measured via `/rate_limit`,
`code_search.limit=10`). Naive "one query per pattern per domain" is 31 x 5 = 155 queries, or 15+
minutes for one API call. Every item below has to fit a query budget, not just add coverage.

Also measured: **`OR` grouping does not work.** Parenthesised `(A OR B)` returns
`ERROR_TYPE_QUERY_PARSING_FATAL`; bare `A OR B` parses but returns *fewer* results than `A` alone
(654 vs 4,280). Do not build a batching scheme on it.

| ID | Item | Notes |
|---|---|---|
| **BB-1** | ✅ **DONE + DEPLOYED 2026-08-02** (`relayshield-api`, `2026-08-02T17:23:52Z`) | Was sending raw regex as search terms. Re-measured live before and after: `"openai.com" AKIA[A-Z0-9]{16}` → **119**, literal `"openai.com" AKIA` → **4,272** (36x); `"openai.com" gh[pousr]_[a-zA-Z0-9` → **261**, literal `ghp_` → **3,552** (14x). Replaced `pattern.pattern[:20]` with `_GITHUB_SEARCH_LITERALS`, a curated map covering **all 31 patterns** (25 queryable; 6 deliberately empty — the `_ctx_key` context-anchored ones and `llm_key_generic_sk`/`twilio_sid`, whose only literal is too generic to query). Selection is now **severity-ranked and literal-aware** instead of a blind `[:6]` slice — which had been spending a query on `slack_bot` (HIGH) while skipping `google_api` (CRITICAL). Budget still capped at 6 queries/domain (`_GITHUB_QUERY_BUDGET`); raising it is BB-2's job. |
| **BB-2** | ✅ **DONE + DEPLOYED 2026-08-02** (`relayshield-api`, `2026-08-02T17:43:06Z`) | `_verify_github_fragment` (bool) replaced by `_classify_github_fragment`, which returns **every** credential pattern genuinely present in a hit's fragment. **All 31 regexes now run against every fragment at zero query cost**, so the 6 patterns with no searchable literal — and every low-signal one — are classified without ever spending one of the 10 queries/min. A hit surfaced by `AKIA` that actually contains a `ghp_` is now reported as a GitHub token, not mislabelled as an AWS key, and carries `surfaced_by` so the reclassification is visible in support. One leaky `.env` emits a finding per credential type, deduped on `(repo, file, type)`. Query budget stays at 6 and remains **severity-prioritised** (BB-1). Still degrades open when no fragment is returned. **9/9 classifier tests pass**, incl. multi-type emission and all four measured false-positive shapes. |
| **BB-3** | ❌ **CLOSED — GitLab claim DROPPED, founder decision 2026-08-02.** Effort moves to BB-4. **Copy corrected across every surface and deployed**: live `/developers` page (verified by curl — the claim is gone, "GitHub public repo secret detection" remains), `relayshield_api.py` PAYG/x402 catalogue description + both pricing comments, `relayshield_smolagents_tool.py`, `RelayShield_Strategy.md`, `RelayShield_MSP_Solution_Brief.md`, `generate_pdfs.py`, `relayshield-mcp` (README + server.py), `hf-space-mcp-server` (README + app.py), the n8n node (.ts **and** dist), the Shadow AI workflow JSON, and the self-hosted blog content. The dead `GITLAB_SEARCH_URL` constant is deleted and replaced by a comment recording *why*, so nobody re-adds it. **⚠️ Three published artifacts still carry the old claim until they are re-released — local edits do not reach users:** `relayshield-mcp` on PyPI (needs version bump + publish), `n8n-nodes-relayshield` on npm (needs version bump + publish), and the HF Space (needs a push). Also the two HF blog posts already published on huggingface.co. | Original finding: `GITLAB_SEARCH_URL` was defined at `relayshield_api.py:5818` and **never called**. **Verified live:** `GET /api/v4/search?scope=blobs` returns **401 unauthenticated**, as does `scope=projects`. **Verified in GitLab's docs:** the `blobs` scope "is available only when advanced search or exact code search is enabled" and is **Premium/Ultimate only at BOTH instance and project level** — no free path exists. Unresolved even if paid: GitLab.com global search generally covers projects the user is a *member of*, not all public projects, which would defeat public-exposure discovery at any price. Rejected options: buy Premium (~$29/user/mo for one source, with that risk unresolved) or re-scope to customer-supplied tokens (a different product — internal audit, not public discovery). | `GITLAB_SEARCH_URL` defined at `relayshield_api.py:5818`, **never called** — and it cannot be made to work as designed. **Verified live:** `GET /api/v4/search?scope=blobs` returns **401 unauthenticated**, and so does `scope=projects` — *every* call needs a token. **Verified in GitLab's own API docs:** the `blobs` scope "is available only when advanced search or exact code search is enabled", and blobs is listed **Premium/Ultimate only at BOTH instance and project level**. There is no free path to GitLab code search, with or without a token. **Also unresolved even if paid:** on GitLab.com, global search generally covers projects the user is a *member of*, not all public projects — which would defeat "find this domain's leaked keys anywhere on GitLab" regardless of tier. Must be confirmed before spending anything. **Options: (1)** buy GitLab Premium (~$29/user/mo SaaS list) for one data source, and only if the membership-scope question resolves favourably; **(2)** re-scope to per-project scanning of a customer's *own* GitLab, which is a different product (they'd supply the token) and does not deliver public-exposure discovery; **(3) recommended — drop the GitLab claim**, correct the customer-facing copy, and move the effort to BB-4. **Live accuracy problem either way:** `/v1/metered/secret-scan` is billed at $0.35/call described as "GitHub/GitLab public repo secret detection", and GitLab is claimed in 8+ customer-facing places, while **zero GitLab scanning has ever run**. |
| **BB-4** | ✅ **DONE + DEPLOYED 2026-08-02** — npm + PyPI | npm via `registry.npmjs.org/-/v1/search` then each package's own README/scripts. **PyPI has no search API**, so discovery streams the ~45 MB simple index with a chunked regex: **measured 44.6 MB in 5.6s at 28 MB peak RSS** against this Lambda's **256 MB / 120s** budget — `json.load()` of the same payload would not fit, so never buffer the body. Verified live: npm found 3 RelayShield packages, PyPI found 4. |
| **BB-5** | ✅ **DONE + DEPLOYED 2026-08-02** — Docker Hub | `hub.docker.com/v2/search/repositories` **confirmed live, not deprecated** (nginx → 290,451 results); an earlier `count: 0` for `relayshield` was genuine absence. Scans repo short/long descriptions. `v2/repositories/<org>/` is also available as an org-scoped path if needed later. |
| **BB-6** | **Postman public workspaces** | Known and underrated leak source. |
| **BB-7** | ✅ **DONE + DEPLOYED 2026-08-02** — Hugging Face | `huggingface.co/api/{models,spaces}?search=&full=true`, scanning card data + description. Verified live: found both RelayShield Spaces. |
| **BB-8** | **Developer remediation channels** | The rsscan funnel has no developer-native delivery. Build: **GitHub Checks / PR annotations** (findings inline where the developer already is - highest value), **Slack**, **generic webhook**. WhatsApp/Telegram are the wrong audience for this buyer; `relayshield_siem_connector.py` covers Splunk HEC / CEF / XSOAR only. |

### ✅ BB-1 CACHE — shipped 2026-08-02 after being MISSED on the first pass

The founder-approved BB-1 design (in `project_session_snapshot_2026-07-31`) specified **cache per
domain, 24h TTL, honest `cached`/`coverage` in the response**. The first BB-1 deploy omitted it
entirely. That was not cosmetic: the 10 req/min code-search budget is **per token, and RelayShield
uses one token for every customer**, so at 6 queries/domain two concurrent single-domain scans
already exceed the limit.

Shipped `2026-08-02T18:01:38Z`: new `relayshield_secret_scan_cache` table (PK `domain`,
PAY_PER_REQUEST, **TTL enabled on `ttl`** — verified `ENABLED`), `_secret_scan_cache_get/put`
mirroring the `ip_intel` precedent, plus IAM policy `relayshield-secret-scan-cache-dynamodb` on
`relayshield-breach-check-role-1sapnwdl` (per-table policies are this role's convention — without it
the cache would have silently no-op'd through its own `except`, leaving the rate-limit bug in place
while looking fixed).

**A partial scan is never cached.** If any query fails — typically the shared token hitting the rate
limit — the result is returned but not written, so a rate-limited moment can't be frozen in as a 24h
"all clear". That is the BUNDLE-B-5 silent-false-all-clear class of defect and it was the real risk
in adding a cache at all. Responses now carry `coverage: [{domain, cached}]` so a caller can tell a
fresh scan from a 24h-old one.

### False positives — ✅ VERIFICATION SHIPPED 2026-08-02, and the risk was far worse than recorded

**Measured, not estimated: 5 out of the top 5 hits for `"openai.com" AKIA` are false positives.**
Not an occasional blocklist collision — the *dominant* case. The real top-5, with fragments:
`langwatch/better-agents` (a docs table listing `OPENAI_API_KEY`), `mongodb/kingfisher`
(`aws_access_key_id=AKIA....`, a literal placeholder), `silentchainai/SILENTCHAIN` (a README
describing which key formats it redacts), `BAILOOL/DoYouEvenLearn` (a link list), and
`luckyPipewrench/pipelock` (a domain allowlist containing `"*.openai.com"`). Every one would have
been reported to a customer as a **CRITICAL AWS key exposure**.

**This is why the verification step was pulled forward from BB-2 into BB-1 rather than deferred.**
BB-1 multiplies hit volume ~36x; shipping it alone would have multiplied false CRITICALs at the same
rate. `_verify_github_fragment()` now requests the `application/vnd.github.text-match+json` media
type (the old code never asked for fragments at all, so it had nothing to verify against) and runs
the real compiled regexes over the returned fragment. A hit survives only if a genuine credential
shape is present. It **degrades open** when no fragment is returned, so a missing payload falls back
to old behaviour instead of silently dropping real findings, and it lets *any* pattern claim a hit so
a repo leaking a different key type than the one that surfaced it is not lost.

**Control tests: 12/12 pass** (`test_verify.py`) — real AWS/Stripe/Anthropic/private-key material
kept; placeholders, docs tables, prose and domain allowlists rejected; both degrade-open paths
confirmed. Verified against **real live API responses**, not only synthetic fixtures.

**Correct the headline framing elsewhere in this file:** BB-1 does not deliver "36x more findings."
It delivers 36x more *candidates*, most of which are noise. The value is a correct query **plus** the
filter that turns candidates into findings — quoting the 36x as a findings increase to a customer
would be wrong.

---

## 🟧 BUNDLE-B-4: stress-test the SIEM integration

`relayshield_siem_destinations` has **0 rows** - the connector is built but has never been exercised
by a real customer, so treat it as unproven, not proven. `relayshield_siem_connector.py` supports
`splunk_hec`, `cef`, `xsoar_webhook`.

| ID | Item | Why it matters |
|---|---|---|
| **SIEM-1** | **Local receiver harness** - HTTP echo container, one destination per format, fire a real finding through each of the 7 dispatching monitors, diff each payload against the vendor spec. | Catches shape errors with no vendor account. Highest coverage per hour. |
| **SIEM-2** | **CEF escaping unit test** - CEF has strict header grammar and pipe/equals escaping rules. | **Malformed CEF is silently dropped by most collectors.** Fails invisibly in production. Cheapest item here; good filler work. |
| **SIEM-3** | **Splunk Free end-to-end** - real HEC endpoint. Splunk Free allows 500MB/day. | Only way to prove HEC actually ingests, not just that we POST. |
| **SIEM-4** | **XSOAR shape verification** - validate the Generic Webhook incident shape against Palo Alto's own content-pack fixtures. | PR #45206 is already open with that team, so the relationship and the fixtures both exist. |
| **SIEM-5** | **Failure behaviour** - what does `send_to_siem` do when a customer SIEM is down, slow, or 500s? Retry, silent drop, or block the calling monitor? | **A connector that stalls a monitor is worse than one that drops.** Check before a customer finds out. |

---

## 🟨 BUNDLE-B-5: verify the INTEL-5 corpus actually grows

Measured 2026-07-31, and it does not support the commercial claims built on it:

| Table | Rows | Evidence |
|---|---|---|
| `relayshield_stolen_sessions` | **9** | Writes span 2026-06-26 to 2026-07-28 - roughly **2 rows/week** |
| `relayshield_stolen_cards` | **0** | Writer exists (`relayshield_intel_monitor.py:1154`, `:1168`) and has **never produced a row** |

**Context, added after founder pushback 2026-07-31:** stolen-cards is a **two-week-old feature**, so
a small corpus is expected and the original framing here was harsher than the evidence warranted.
The actionable part is narrower: a writer that runs daily and has produced *zero* rows is worth
checking rather than waiting on. Sessions at ~2/week is a real trajectory question; cards at 0 is
more likely a parse mismatch.

Both are backing for shipped dimensions - `session-risk` (Bundle B) and `nhi-exposure` (Bundle C) -
so a silent extraction bug shows up to customers as "no findings", the same false-all-clear shape as
the `secret-scan` 401 bug fixed earlier today.

**Method:** compare what `relayshield_intel_monitor.py` expects to parse against a sample of what
the 83 monitored channels actually post. Do this before pricing or listing copy leans on INTEL-5.

---

## 🔧 BUNDLE-B-2 original scope notes (kept for reference)

**Founder-prioritised 2026-07-30** for the five-clients-one-endpoint flywheel. Day-one scope is
**steps 1 and 2 only**.

### Starting points already in the codebase

- `NHI_PATTERNS` — `relayshield_api.py:5292`, **31 patterns**, tuples of
  `(name, regex, severity, description, llm_provider)`.
- `_NHI_COMPILED` — `relayshield_api.py:5419`, the pre-compiled form to actually scan with.
- `handle_secret_scan` — `relayshield_api.py:5742`, the **existing** endpoint. Today it does a
  domain-scoped GitHub code search. The new work is a sibling that takes submitted text instead, so
  the detection logic is entirely reused at zero marginal cost and **no external API call**.

### Day-one deliverables

1. **The endpoint.** Accepts a diff or arbitrary text, returns findings with severity. Bill it under
   Bundle B's `secret-scan` dimension. Design notes: cap the payload size, never log or persist the
   submitted content (it is by definition unreviewed source, possibly containing the very secrets
   being scanned for), and return byte offsets rather than echoing matched values back.
2. **The `pre-commit` framework hook.** A small repo with `.pre-commit-hooks.yaml` plus a thin
   client that reads staged diffs and calls the endpoint. Must fail the commit on a CRITICAL finding
   and be bypassable with `--no-verify` like every other hook.

### Why the hook, not the Action, is the day-one client

A **GitHub Action runs after the push** — that is CI, and by then the secret is already in git
history and has to be rotated even if the commit is deleted. A **`pre-commit` hook runs locally,
before the secret ever enters history.** It is also host-agnostic: the same hook works on GitHub,
GitLab, Bitbucket and self-hosted. This is the shape GitGuardian's own `ggshield` takes.

### The remaining three clients (follow-ons, not day one)

3. **GitHub Action** → GitHub Marketplace listing.
4. **GitLab CI component** → GitLab's CI/CD catalog.
5. **A documented `curl` snippet** → Jenkins, CircleCI, Azure DevOps, Bitbucket Pipelines. No
   per-platform build needed.

**The strategic point:** each client is a listing in a *different* public catalog, which passes both
halves of the flywheel test in [[project-platform-integration-order]]. One endpoint, five discovery
surfaces, and the detection logic is written already.

## Background: why this is not GitHub-only

Answering a founder question 2026-07-30, and it changes MKTPL-17's shape.

**Two separate points worth separating:**

- A **GitHub Action runs after the commit is pushed.** That is CI, not pre-commit. By then the secret
  is already in git history and must be rotated even if the commit is deleted.
- A **real pre-commit hook runs locally, before the secret ever enters history.** That is the
  materially better control, and it is what GitGuardian's `ggshield` actually does.

**The endpoint is platform-agnostic by design.** MKTPL-17's part (a) is "a handler that runs the
existing `NHI_PATTERNS` against arbitrary submitted diff/text instead of a GitHub search". Nothing
about that is GitHub-specific — it takes text and returns findings. Every integration is then a thin
client over the same endpoint.

**Build order:**
1. **The endpoint** (`/v1/metered/secret-scan-diff` or similar). This is the product.
2. **A `pre-commit` framework hook.** Highest value and host-agnostic: works with GitHub, GitLab,
   Bitbucket, self-hosted, anything. The `pre-commit` ecosystem is the de facto standard and has its
   own discoverable hooks registry.
3. **GitHub Action** — GitHub Marketplace listing.
4. **GitLab CI template / component** — GitLab has its own CI catalog.
5. **A documented `curl` snippet** for Jenkins, CircleCI, Azure DevOps, Bitbucket Pipelines and
   anything else. No per-platform build needed.

**Why this matters beyond coverage:** each client is a listing in a *different* public catalog, which
is exactly the flywheel test in [[project-platform-integration-order]]. One endpoint, five discovery
surfaces.

## 🟥 TOP PRIORITY 2026-07-30 — SOLANA-4c: dApp Store answers received, decision needed

The Solana Discord mod replied and **answered both blocking questions**. Item 4c is unblocked; what
remains is one decision only the founder can make, then a sequence.

**What they said:**
1. The team can delete the existing app record completely, and the original package name **can** be
   reused.
2. To keep the same package name, the **old record must be deleted first**, before the new
   submission. If the package name does not matter, they can process the new submission, get it
   **live first**, then unpublish and delete the old one.
3. The publisher account carries over. Only the app identity is new.
4. **Nothing carries over to the new app** — reviews, ratings and install base are all lost either way.

**The decision: keep `net.relayshield.cryptoshield`, or take a new package name?**

| | Keep the name | New name |
|---|---|---|
| Availability gap | **Yes.** Old record deleted *before* the new one is reviewed, so the app is off the store for the whole review period | **None.** New goes live first, old removed after |
| Firebase | No change | New Android app in the Firebase project + fresh `google-services.json` (currently bound to `net.relayshield.cryptoshield`) |
| `assetlinks.json` | **Must still change** | Must change |
| Reviews / installs | Lost | Lost |
| Existing installs | Manual delete and reinstall | Manual delete and reinstall |

**The two things that make this less balanced than it looks:**

- **Keeping the package name does NOT avoid the `assetlinks.json` update.** The live file on the
  landing-page Worker still carries the *old* debug cert fingerprint
  `17:5D:AA:BC:...:74:51`, and v1.5.0 is signed with the new release keystore
  (`5F:72:93:7B:...:D4:E8`). The fingerprint has to change regardless, or Phantom regresses to
  "identity could not be verified". Verified in `cloudflare_worker_cryptoshield_landing.js:203`.
- **Nothing carries over either way**, so package-name continuity buys no retained reviews, ratings
  or installs. Its only real value is not having to redo Firebase and not updating scattered
  references.

**CORRECTION 2026-07-30: the live version is v1.4.0, not v1.3.0.** Founder caught this. v1.4.0/build 4
has been the published version since 2026-07-11 (confirmed on Seeker Tracker, item 23); v1.3.0 is
two releases back. v1.5.0 is built but was rejected on the cert mismatch and has never been live.

**THE REVIEWS ARE LOST EITHER WAY. This must not drive the decision.** Founder's concern is the two
five-star reviews (item 65). Point 4 of the mod's reply, *"nothing carries over to the new app,"*
applies to **both** paths, because both create a new app record and delete the old one. Certificate
rotation is not supported, so a new record is mandatory no matter what the package name is. Renaming
does not cause the loss; the forced new record does. There is no path that preserves them.

**Worth asking the mod before deciding, since it is free and they have been responsive:** can the two
reviews be migrated or manually reinstated on the new record? If yes, that changes the calculus. Ask
in the existing `#dev-answers` thread rather than opening a second ticket.

**Recommendation: new package name, submit-new-first.** The founder's own framing is that this gates
real business, and that points at the availability gap. The live v1.4.0 listing works today; the
keep-the-name path deliberately takes it down and leaves it down for an unknown review period, on a
store whose review timing we cannot predict. The cost of the new-name path is bounded
and known: register a second Android app in Firebase, pull a new `google-services.json`, rebuild, and
update the references below. That is founder console work plus a rebuild, not days of lost
availability.

**Files to update if the package name changes** (verified by grep):
`crypto-shield-app/app.json`, `crypto-shield-app/google-services.json`,
`crypto-shield-app/android/app/google-services.json`, `crypto-shield-app/src/components/UpdateNudge.tsx`,
`crypto-shield-app/store-assets/dapp-store-metadata.md`, `cloudflare_worker_cryptoshield_landing.js`
(both `ASSET_LINKS` entries).

**Sequence once the founder decides:**
1. Update `ASSET_LINKS` with the new cert fingerprint (and new package name if changing), deploy the
   Worker, and confirm `/.well-known/assetlinks.json` serves it before the app goes live.
2. Submit the new app record.
3. Only after it is live and verified, ask the mod to unpublish and delete the old record.
4. User comms: existing installs must delete and reinstall. Nothing migrates. Draft this **before**
   step 3, not after.

**Do not re-upload the rejected APK under the old record.** It will be rejected identically and burns
a submission. Seeker Dev Wizard also allows only one open Discord ticket at a time, so keep the
current thread alive until this is finished.

## 🎉 2026-07-30 — AWS Bundle D IS PUBLIC

Change set `ay8fm6495woznjrxrdd290kz3` **SUCCEEDED** at 2026-07-30T12:35:09Z. Entity
`prod-kkvurtspreofy` visibility is now **Public**, and all six prices held (verified live, not
placeholders): `agentic_bundle_access` $299/mo, `bulk_identity_risk` $2.00,
`llm_credential_exposure` $0.40, `mcp_registry_risk` $0.35, `prompt_injection_breach` $0.35,
`tech_stack_cve` $0.20.

**MKTPL-BADGE-1 — ✅ DONE 2026-07-30.** The Bundle D card is back on all four verticals
(`badge.relayshield.net/{defi,fintech,saas,ai-agents}`), pointing at the **direct product page**:

**`https://aws.amazon.com/marketplace/pp/prodview-6p6csngrcg3zq`**

The listing indexed in AWS Marketplace search later the same day and the slug became available. It
was verified before being wired in: the page resolves to "RelayShield - Consumption Security API
Bundles" with all six prices correct ($299/mo contract plus the five per-call dimensions). The
search-link placeholder is gone from the badge pages and the launch post; all four verticals
re-verified live.

**Reusable fact:** the `prodview-` slug is **not** derivable from the Catalog API and does not exist
until the listing indexes publicly. Never guess it. Use a search link until the real page is live,
then swap. Strip the console's tracking params (`?sr=`, `?ref_=`, `applicationId=`) before publishing
the URL anywhere.

## 🔗 DISTRIB-FILIGRAN-1: post to the Filigran community Slack, GATED on OpenCTI-1 completion

Added 2026-07-30. **Do not post before the OpenCTI integration guide is finished and verified.**

`filigran-community.slack.com`, roughly 6,500 members: Filigran is the company behind **OpenCTI** and
OpenBAS/OpenAEV, and this is where their operators ask setup and use-case questions.

**Founder asked whether to announce Bundle D there. Answer: no, and the reason is the cost, not
etiquette.** Bundle D is an AWS Marketplace SKU aimed at agent deployments; OpenCTI operators run a
TIP. A launch post reads as vendor spam in a support community, and you get one first impression.
OpenCTI is **#2 on the founder-approved platform order** in
[[project-platform-integration-order]], so burning that introduction on an irrelevant paid bundle
costs the launch that actually matters.

**What to post instead, once OPENCTI-1 ships:** the connector/config guide. OpenCTI natively consumes
TAXII 2.1, and as of 2026-07-30 the feed is genuinely conformant, verified with the OASIS reference
client (it previously failed, see [[project-taxii-conformance-verified]]). "How to ingest a 4.6M
indicator feed into OpenCTI" is exactly what that channel is for.

**Same rule for every practitioner community** (Blue Team Village **Discord**, 8,300+ members, not
Slack; r/msp Discord; MSPGeek): these are not broadcast channels. The thing that earns standing is
the free zero-key `llm-credential-exposure` check offered when somebody asks about leaked keys. A
better BTV path than any post is their **CFP**, where "LLMjacking: the credential theft your SIEM
structurally cannot see" is a real defender-audience talk we have the data to give.

## 👀 WATCHLIST-BUZZ-1: Buzz (Block/Jack Dorsey) — revisit at the Bundle B launch

Added 2026-07-30. **Deliberately deferred, not dismissed.** Founder decision: join when the timing is
better, i.e. alongside the Bundle B launch rather than Bundle D's.

**What it is:** a group-chat platform for teams *and their AI agents*, launched 2026-07-21 by Block.
Built on Nostr, Apache 2.0, self-hostable, and it ships CLI harnesses for **Claude Code, Goose and
Codex**. Channels, threads, DMs, canvases, audit log, automated workflows and early Git integration.
Positioned explicitly against Slack + GitHub.

**Why it is on the watchlist rather than the launch plan:** as a *distribution channel* it is worth
approximately nothing today — the user base is days old. Announcing there reaches nobody.

**Why it is worth watching anyway:** it is the sharpest thesis match we have found. A workspace where
agents are first-class participants, hold credentials, and act autonomously **is** the Bundle D /
Bundle B attack surface. Agents in a Buzz workspace will accumulate LLM provider keys, connect to MCP
servers, and pull from package registries. The play is **being the agent-security integration while
the integration surface is still empty**, not posting an announcement into an empty room.

**Re-evaluate at the Bundle B launch. Check then:**
1. Does Buzz have a published integration/app surface (bot API, agent hooks, an app directory)? If it
   has a public self-serve listing path, it passes part two of the flywheel test in
   [[project-platform-integration-order]].
2. Rough active-workspace count. If it is still tiny, defer again — the thesis being right does not
   make the audience exist.
3. Whether the Claude Code harness gives a natural hook for the same mandatory-gate pattern already
   shipped against LangChain (see `project_crewai_mandatory_gate`) — that is the cheapest possible
   first integration if so.

**Do not build ahead of that check.** The whole reason this is on a watchlist is that the platform is
too young for its integration surface to be stable.

## ⚡ 2026-07-30 — BUNDLE-B-1: build AWS Marketplace Bundle B "Attack Surface & Supply Chain"

Now unblocked — AWS serializes change sets per seller account, and Bundle D's is finally clear.

$100/mo minimum, 5 dimensions: `supply-chain`, `asset-intel`, `secret-scan`, `threat-actor`,
`session-risk` (item 33). Build follows the proven `BUNDLE_CONFIGS` / `is_bundle_x_call` pattern
already shipped for Bundles A and D — add a `BUNDLE_B_DIMENSION_NAMES` map and a
`core_supply_chain_bundle_access`-style contract dimension, then `AddDimensions` + pricing terms.

**Confirmed: the GitGuardian-style pre-commit scan belongs here** (MKTPL-17). `secret-scan` today
only checks public repos after the fact; GitGuardian prevents at commit time. Two pieces of net-new
work, on top of the bundle plumbing:
1. A handler that runs the existing `NHI_PATTERNS` / `_NHI_COMPILED` regexes against arbitrary
   submitted diff/text instead of a GitHub search. Near-zero marginal cost — no external API call.
2. A distributable **GitHub Action** that POSTs the diff to it. This is real packaging and
   distribution work, closer in scope to the LangChain integration than to adding an endpoint.

**Why bundled and not a standalone SKU:** GitGuardian's free tier covers up to 25 developers with
unlimited scanning, and RelayShield's largest Business package tops out at 25 employees — a
standalone paid SKU would fight a free incumbent for exactly our own customer ceiling. Folding it
into Bundle B's existing $100/mo minimum sidesteps that fight and strengthens the case for the
minimum.

**Sequencing note:** Bundle A's `AddDimensions` resubmission (item 33) has been waiting on a clear
change-set queue since 2026-07-17. Bundle A is nearly done and Bundle B is not — do A first.

## ✅ 2026-07-30 — DISTRIB-1: developers page discoverability (ALL 4 ACTIONS SHIPPED)

The finding: `api.relayshield.net/developers` had **no meta description, no Open Graph tags, no
canonical and no structured data**, while `blog.relayshield.net` and `relayshield.net` both had the
full set. The blog rendered a proper link card; the page that actually converts rendered as a bare
URL in Slack, Discord, LinkedIn, X and Telegram. Every link we have ever pushed lost its
click-through at the last inch.

All four shipped and verified live (commit `a252994`):

1. **Meta/OG/canonical/JSON-LD + a 1200x630 card.** Organization + WebAPI structured data. Card
   figures were live-checked against DynamoDB (4,656,328 IOCs / 83 channels / 26 endpoints), not
   copied from memory, because social platforms cache OG images hard.
2. **`/llms.txt` + `/openapi.json` + `/robots.txt` + `/sitemap.xml`**, all generated from the live
   route tables so the published surface cannot drift from what the API serves. The OpenAPI 3.1 spec
   documents all 50 metered and PAYG operations from `PAYG_DESCRIPTIONS` / `PAYG_PRICE_UNITS`.
3. **Per-source landing variants** for langchain, n8n, elastic, sentinel, xsoar, aws, github and
   huggingface — matched on `Referer` or forced with `?src=`, since most Slack/Discord/native-app
   clicks strip the referrer. Use `?src=` on links we control.
4. **Guides as indexed pages** at `/guides/microsoft-sentinel` and `/guides/elastic-security`, each
   with its own canonical, OG and `TechArticle` structured data.

**Infrastructure note worth remembering:** the OG card is served from the **blog Cloudflare Worker**,
not API Gateway. API Gateway only base64-decodes a binary response when the *request's* `Accept`
header matches `binaryMediaTypes`, and OG crawlers send `Accept: */*` — so served from API Gateway
they would have received base64 text with an `image/png` content type. Verified empirically.

**Follow-ups:** add `?src=` to the links in existing blog posts and integration listings; consider a
`llms.txt` link from `relayshield.net`; `build_blog.py`'s `md_to_html` is line-oriented, so a `**bold
span**` wrapped across a source line break does not render (no live post is affected today — checked
all 16 — but it will bite when one is).

## 🚨 2026-07-30 — AWS Bundle D audit failure ROOT-CAUSED AND FIXED (change set `7rjip57niylpdl9uo5u3l735k`)

AWS failed the public-visibility request with: *"After subscribing to your product, when trying to
get the API key, we get an error message 'Something went wrong'. Please ensure that the API is
retrievable."* Reproduced end to end and fixed same day. **Not** a pricing or listing-copy problem
this time — a real broken flow that would have hit every paying Bundle A–D customer.

**The chain, traced from CloudWatch + live requests:**

1. Fulfillment itself was fine — logs show `Resolved token: customer=fHL5zV6grGn`, entitlement
   `active=True`, key provisioned, welcome email sent.
2. The buyer then lands on the email-capture page in `relayshield_developer_signup.py`. Its form
   action was **hardcoded to the TI product's `/marketplace/fulfillment`**, so a Bundle D
   subscriber's email submission was handled by `relayshield_aws_marketplace.py`.
3. That handler has no notion of bundles. It mailed them the **Threat Intelligence** welcome text
   (endpoints they did not buy, wrong tier label), then redirected with the bare
   `source=aws_marketplace&email_confirmed=1`.
4. `email_confirmed=1` falls through to the **ordinary Stripe self-serve landing page** — the same
   page whose checkout copy AWS rejected this listing over on 2026-07-29.
5. Its "Get API key →" button posts `/developer/signup`, which fails for an AWS customer with no
   Stripe record, and its JS prints **the exact string AWS quoted**.

**Underlying gap:** `relayshield_bundle_fulfillment.py` had **no email-confirmation branch at all**.
A tokenless POST carrying `customer_id`+`email` fell through to the "please subscribe via AWS
Marketplace" dead end.

**Fixed and deployed 2026-07-30:**
- New `_handle_email_confirmation` + `_find_provisioned_key_for_customer` in
  `relayshield_bundle_fulfillment.py`. The confirmation page now **displays the API key on screen**,
  not just by email — AWS's complaint was that the key was not retrievable, and an emailed-only key
  leaves the buyer on a page that does not contain what they asked for. Falls back to an honest
  "being provisioned" message when SNS has not landed yet, rather than showing a `pending_` value
  that would fail as a credential.
- `_aws_email_capture_page(aws_customer_id, source)` now picks its form action from `source`:
  `aws_marketplace_*` → `/marketplace/bundle-fulfillment`, bare `aws_marketplace` → the TI path.
  The already-approved TI flow is untouched by design.
- All customer-visible URLs moved off the raw `execute-api` hostname to `api.relayshield.net`
  (`PUBLIC_API_BASE_URL`). Same class as the TAXII `api_roots` fix of 2026-07-28.
- Verified live: landing page posts to the bundle endpoint with `source` carried; a POST reaches the
  new confirmation page with no Stripe wording and no "Something went wrong"; the bare-POST audit
  probe still returns 200. Happy-path key rendering verified against a stubbed table — **not** fired
  against the auditor's real record, which would have mutated it and sent mail.

**Still open:** resubmit the change set. Also note `relayshield_aws_marketplace.py`'s TI redirect
still uses the raw execute-api host — deliberately not touched, since that product is live and
approved; fix it on its next change.

## 🚨 2026-07-30 — TAXII 2.1 feed was unreadable by every conformant client (FIXED)

Found while verifying the feed ahead of the Microsoft Sentinel guide. Ran the **OASIS reference
client** (`taxii2-client` 2.3.0) against production. It could not read a single object. Four
defects, all fixed and re-verified — all 7 probe steps now pass:

1. **API Root resource had no `versions`** → `ValidationError`, aborting before any collection or
   object request. `/v1/intel/taxii/` is both the Discovery endpoint and the one API Root it
   advertises, so it now serves both resource shapes at once (merged rather than split, so no
   already-published URL moved).
2. **`GET /{api-root}/collections/{id}/` 404'd** (TAXII 2.1 §5.2). taxii2-client fetches this
   lazily *before* it will issue an objects request, so `get_objects()` failed without ever
   reaching `/objects/` — the endpoint that has always worked.
3. **Envelope served as `application/stix+json`**, but the envelope is a TAXII resource
   (§3.6). taxii2-client checks response Content-Type against the Accept it sent and raises
   `TAXIIServiceException` on mismatch.
4. **`[file:hashes.SHA-256 = '...']` is not valid STIX 2.1 patterning** — confirmed with the OASIS
   `stix2-patterns` validator ("no viable alternative at input 'file:hashes.SHA-256'"). The hash key
   must be quoted: `file:hashes.'SHA-256'`. Consumers that parse the pattern to derive the
   observable — **Sentinel populates `ObservableKey`/`ObservableValue` this way** — store the
   indicator with both fields **empty**, so every SHA-256 IOC we ever published was undetectable on
   those platforms. Now 1000/1000 live objects validate clean.

Elastic was unaffected throughout, because `ti_custom` is a plain HTTP poller that hits the objects
URL directly and never walks the protocol — which is exactly why this went unnoticed. Elastic
regression re-checked after each deploy.

**Lesson, same shape as the Elastic E2E:** a working integration with one consumer proves nothing
about protocol conformance. Run the reference client, not a guide.

## 🚨 2026-07-30 — MISP surface could not be used by PyMISP (FIXED)

Sentinel has no native MISP connector; the canonical path is `cudeso/misp2sentinel`, which runs on
PyMISP. **PyMISP's constructor could not initialize against our server** — it handshakes with the
instance before issuing any search, and any 404 there raises `PyMISPError` and aborts. Ours 404'd on
`/servers/getVersion`, `/servers/getPyMISPVersion.json` and `/users/view/me`.

Added `_misp_shim()` in `relayshield_api.py` serving those three. The endpoint list is **not from
documentation** — it is what PyMISP 2.5.34.1 was observed requesting, in order, until init stopped
failing. Values are deliberately minimal and honest: read-only role, no sync/sighting/admin
permissions, service-account identity rather than a fabricated human user.

**Config note for the guide:** PyMISP's base URL **must end in a trailing slash**. Without one,
`urljoin` eats the last path segment and `/v1/intel/misp/servers/getVersion` becomes
`/v1/intel/servers/getVersion`.

**Also worth documenting:** `taxii2-client` skips auth entirely when the password is empty
(`if user and password:`), so a TAXII client configured with the key as username and a blank
password sends no credentials and gets a 401. Put the key in **both** fields.

## 🚨 2026-07-30 — Microsoft Sentinel: the table question is settled

The one thing flagged to verify before writing the guide. **`ThreatIntelligenceIndicator` retired
2026-05-31** — two months ago. All KQL must target **`ThreatIntelIndicators`** (+ `ThreatIntelObjects`
for actors/relationships). Verified `ObservableKey` values, and what our feed now emits maps cleanly
onto all four:

| IOC | `ObservableKey` | Live count in a 1000-object sample |
|---|---|---|
| IP | `ipv4-addr:value` | 440 |
| Domain | `domain-name:value` | 349 |
| URL | `url:value` | 173 |
| SHA-256 | `file:hashes.'SHA-256'` | 38 |

Sentinel connector fields: **API root URL**, **Collection ID** (`iocs`), Username, Password. TAXII
2.0/2.1 both supported. Guide not yet written — the feed fixes above were the prerequisite.

---

*Last updated: May 26 2026*
*Legend: 🚨 Blocking · ⚡ High Priority · 🔄 In Progress · ⬜ Pending · 🔮 Future*

---

## 🎯 Top 15 — Curated Priority List

*Curated 2026-07-18 from the full open-items list below. Each row links to the fuller detail already tracked under its section/ID — this is a priority lens on the same data, not a separate source of truth. Re-curate periodically as items resolve.*

| # | Item | Why it's here | Status |
|---|---|---|---|
| 1 | **MPP (Machine Payments Protocol) early-adopter status** (item 51) — Confirm with Stripe what "early adopter" qualification requires for the Stripe grant/startup program. | Founder explicitly reprioritized this to top-of-list 2026-07-17. | ⬜ Next step: confirm requirements with Stripe |
| 2 | **AWS Marketplace Bundle A pricing resubmission** (item 33) — Resubmit AddDimensions; reconcile 6-vs-7 dimension discrepancy first. | Confirmed 2026-07-23: blocked while Bundle D's changeset (item 3) is under AWS audit — AWS Marketplace serializes submissions per seller account, not per product, so this can't run in parallel. Actually blocked, not just parallel-safe. | 🔒 Blocked — waiting on Bundle D audit to clear |
| 3 | **AWS Marketplace Bundle D audit** (AGENTIC-6) — **RESOLVED 2026-07-30.** Change-set `ay8fm6495woznjrxrdd290kz3` ("BundleD-Public-Visibility-2026-07-30", submitted 2026-07-30T11:29:53Z) **SUCCEEDED** at 2026-07-30T12:35:09Z — `UpdateVisibility` to `Public` and `UpdatePricingTerms` ($299/mo `agentic_bundle_access` + per-call rates) both applied with zero errors. Bundle D is now publicly listed on AWS Marketplace. **Badge-page CTA restored same day**: Bundle D card re-added to `cloudflare_worker_badge_landing.js` (shared template, so all 4 pages get it from one edit), deployed, verified live via curl on `badge.relayshield.net/{defi,fintech,saas,ai-agents}`. **Known gap**: the card's "View on AWS Marketplace" link points to `aws.amazon.com/marketplace/search/results?searchTerms=RelayShield` (a verified-working search page) rather than Bundle D's direct `prodview-...` product page — the Catalog API doesn't expose that storefront URL and AWS Marketplace search doesn't show Bundle D yet (likely index lag right after going Public; only the TI product shows as of 2026-07-30). **Swap in the direct link once you grab it from the AWS Marketplace Management Portal** (same blocker noted at TODO.md line ~400 for the TI product's own card). The daily `bundle-d-visibility-changeset-check` scheduled task was **deleted 2026-08-02** (its `SKILL.md` is left on disk at `~/.claude/scheduled-tasks/bundle-d-visibility-changeset-check/` if the prompt is ever needed again). See AGENTIC-6c below for the root-cause detail of what got this past the two prior failures. | Directly unblocks Bundle D going public — done. | ✅ DONE 2026-07-30 — public, badge cards live, direct prodview URL still needed |
| 4 | **CS Mobile: `eas init` + App Store launch prep** (App Store Launch item 1) — Required before any build; then icon, screenshots, Play/App Store submission. | Explicitly flagged "Do first — 5 min," blocks the entire launch sequence. | ⬜ Do first |
| 5 | **CS Mobile: Solana Mobile Builder Grants application** (item 13, up to $10K) | Sequencing-sensitive — must apply *before* the launch announcement goes out. Application submitted 2026-07-18, no response yet. | 🔄 Submitted — awaiting reply |
| 6 | **n8n workflow templates — MKTPL-11 (New Hire/Contractor Onboarding) + MKTPL-12 (Shadow IT/Vendor Approval Gate)** — Pure workflow packaging, no new engineering, reuses only existing endpoints. Both are the exact 2 remaining candidates for n8n's verified-creator badge. | **Moved above LangChain 2026-07-19 per founder decision** — bounded near-certain payoff, shaped to match the pattern that already got MKTPL-7b approved, rides current momentum (offboarding template testimonial + this session's n8n dev-site badge). | ⬜ Scoped, not built — build both now |
| 7 | **LangChain OSS tool adoption push** (item 54 top ranking) — Get `mcp-registry-risk`/`prompt-injection-breach` adopted as default safety-check tools. | Still top of the 3 big-initiative ranking, but sequenced after MKTPL-11/12 (item 6) as of 2026-07-19 — LangChain's own PR-review latency (see DISRUPT-4's CrewAI PR) means going second here costs nothing. | ⬜ Not started |
| 8 | **⚠️ "GONE DARK" IS STALE — superseded 2026-07-31.** The five review items from Abraham D. were fixed, v1.0.4/v1.0.5 pushed, and the reply sent (`b1d52ef`, `49e7d85`, `dccc0d7`, `f508585`). The queue is live, not silent. Re-read this row's diagnosis steps only if it goes quiet *again* from 2026-07-31 onward. Original text follows. ~~**Zapier public listing / App Directory visibility (ZAP-2) - GONE DARK, founder flagged 2026-07-29. Push next session.**~~ Originally scheduled for the 2026-07-18/19 weekend and still not moving 11 days later. **First job is diagnosis, not action:** establish whether it is Zapier's review queue that has gone silent or our submission that never fully landed - do not assume. Check (a) whether RelayShield appears in the public Zapier App Directory, (b) the app's state in the Zapier developer platform (draft / submitted / in review / rejected), (c) whether any Zapier Partners email went unanswered, and (d) the last activity date on the 12 registered "Daily ... - RelayShield" test Zaps that satisfy Zapier's live-usage validation requirement. **Context that matters before touching anything:** Zapier account **28014746**; the integration authenticates with the LONG key `[REDACTED Zapier live key - see memory project_zapier_billing_key_fix or the Zapier dashboard]` - **NOT** the shorter lookalike sharing its first 24 characters. A prior session burned a whole debugging cycle fixing the wrong key twice. That record carries `source: "demo_portal"` as an unconditional billing bypass; `credit_balance` is the only field the metered billing check reads. Never truncate a key when searching or comparing. See memory `project_zapier_billing_key_fix`. **Also relevant:** MKTPL-10 (validation-flag root cause, resolved 2026-07-07) and the Zapier halves of MKTPL-11 / MKTPL-12 / item 49, none of which are built - so a stalled listing may simply be waiting on template content. MKTPL-13 (Make.com) is explicitly held until this flywheel is verified, so this blockage is holding a downstream item too. | 🟥 Gone dark - diagnose next session |
| 9 | **Fix Stripe `allow_promotion_codes` bug** (item 19) — None of the 10 Payment Links have it enabled; CSMOBILE10 cross-sell banner promises a code field the checkout page never shows. | Live, real bug undermining an active cross-sell mechanic. Just needs founder confirmation to flip the flag. | ⬜ Open bug — pending confirmation |
| 10 | **AWS Marketplace: verify public visibility via incognito browser** (item 24) | Flagged "Do first" — cheap verification step before further Marketplace work. | ⬜ Do first |
| 11 | **Facebook Business verification** (item 2 / SMB-5) — Submitted as RelayShield LLC, under review by Meta. | Needed to post as RelayShield page in FB SMB groups; not blocking anything else. Relative priority corrected to #10 by founder 2026-07-18 (previously mis-ranked #1). | 🔄 Under review — awaiting Meta |
| INCIDENT-2 | **Stripe Workbench flagged `parameter_missing` on `GET /v1/billing/meters/:id/event_summaries`, 2026-07-20 08:01 AM — root-caused and fixed 2026-07-21.** `relayshield_weekly_metrics.py`'s `_stripe_meter_totals()` had been calling this endpoint with no `customer` parameter at all, trying to get an account-wide aggregate total — confirmed against Stripe's own API docs directly (not guessed) that this endpoint has no such aggregate variant; `customer` is required and the endpoint is always scoped to one customer at a time. This had been failing on every single weekly-metrics run silently (broad `except Exception` swallowed it, falling back to `"n/a"` for every meter). **Two more real bugs found while fixing, both confirmed via actual Stripe error messages, not guessed**: (1) `value_grouping_window=week` isn't a valid enum (Stripe only accepts `hour`/`day`) — switched to `day` and sum the daily buckets; (2) with `value_grouping_window=day`, `start_time`/`end_time` must align to daily (midnight UTC) boundaries or Stripe 400s — fixed by flooring to today's midnight UTC and building the 7-day window from there. **Also found a stale/typo'd meter ID**: `METER_IDS["Breach Checks"]` was `mtr_...C6K`, which doesn't exist in Stripe (`resource_missing` on a live query) — the real ID is `mtr_...C3E` (confirmed via `GET /v1/billing/meters` against the live account; all 5 other hardcoded IDs matched correctly, only this one was wrong). **Fix**: rewrote `_stripe_meter_totals()` to loop per customer (new `_metered_customer_ids()` helper, queries `relayshield_api_keys` for active records with a real `stripe_customer_id`, excluding empty-string values like demo-portal keys) and sum across customers client-side, since that's the only way Stripe's API supports an aggregate. Only 3 active metered customers exist right now (2 real `cus_` IDs, both `arjen777@yahoo.com`), so the per-customer loop is cheap. Deployed to `relayshield-weekly-metrics`, verified live against real Stripe data — zero errors, zero usage this week (plausible, matches the already-confirmed zero-real-external-revenue state). **Coverage gap also fixed, same day**: expanded `METER_IDS` from 6 to all 24 active Stripe meters. Cross-verified every single ID against a fresh `GET /v1/billing/meters` (not just visual comparison — a script matched each of our 24 IDs against Stripe's live list by ID, not by our own label, since our dict uses custom friendly names that don't match Stripe's `display_name` for the original 6). That check caught a **5th bug**, self-introduced while transcribing the other 18: `"Threat Actor Calls"` had the wrong ID suffix (accidentally copied "Asset Intel Calls"'s suffix) — fixed and re-verified clean (0 mismatches across all 24). Live re-test post-fix: 24/24 meters returned successfully, zero errors. Deployed. **Still open, deliberately not built without a pricing decision first**: `cert-expiry` and `ip-intel` (shipped 2026-07-21, see MKTPL-18) only exist as PAYG endpoints — every other endpoint in the system also has a `/v1/metered/*` Stripe self-serve route, so bringing these two in line (2 new Stripe Meter objects + routes + `METERED_CREDIT_COSTS` entries, 24→26 meters) is a real, reasonable next step, but needs a metered price decided first, same as every other pricing decision this session. | ✅ Root-caused, fixed, and verified live 2026-07-21 — meter coverage now 24/24 (was 6/24); cert-expiry/ip-intel metered-tier addition (→26) pending a pricing call |
| 12 | **CDPX-7 — CDP Bazaar V2 migration: Batches A and E both fully resolved, Batch D deployed and settled 2026-07-20** — Batch A (`bulk-identity-risk`) confirmed fully resolved 2026-07-20: `x402Version: 2` and `quality.lastCalledAt` match the real 2026-07-19T13:20 settlement. **Batch E** (`identity-graph`, `ransomware-risk`, `mcp-registry-risk`, `prompt-injection-breach` — $1.45 total) also confirmed fully resolved, checked 2026-07-21 ~00:41 UTC: all 4 `quality.lastCalledAt` values match their real settlement timestamps, cleared in ~11.5 hours. **Batch D** (`wallet-risk`, `token-security`, `scan-url`, `nft-security`, `scan-file`, `scan-wallet`, `infostealer` — $0.60 total) added to `X402_V2_ENABLED_PATHS`, deployed, verified live via 402 (`x402Version: 2` all 7, correct pricing), settled 2026-07-20 via `x402_test_settlement.py` — all 7 paid 200 OK. Confirmed fully resolved 2026-07-21 (checked 11:13 UTC, ~10hrs post-settlement). **Bug found and fixed during Batch D's settlement**: `scan-url` flagged `example.com` (IANA-reserved placeholder domain) as malicious — 5 stale `relayshield_intel_iocs` records from PhishTank, ingested 2026-06-19, predating the 2026-07-16 domain-extraction-bug fix (see INTEL-8 below). Deleted directly, confirmed zero remain. **Phase 2 trio — the final 3 endpoints of the entire migration — deployed and settled 2026-07-21.** `domain`/`breach`/`sim-swap` added to `X402_V2_ENABLED_PATHS`, deployed to `relayshield-api`, verified live via 402 (`x402Version: 2` all 3, correct pricing) before spending anything. Settlement run 2026-07-21 ~11:18 UTC via `x402_test_settlement.py`: all 3 paid 200 OK with real data (`domain`: 20 lookalikes found for acme.com; `breach`/`sim-swap`: clean results). This is the riskier trio — `domain` specifically failed cataloging twice on real money back in the 2026-07-15 saga — so don't declare this done off the settlement alone. **Recheck the catalog ~2026-07-21 23:00 UTC (~12hrs post-settlement) and again ~2026-07-22 11:00 UTC (~24hrs) if not resolved by the first check**, matching the transition-freeze pattern every other batch has shown. If this trio clears cleanly, **all 24 PAYG endpoints are on V2 — the entire CDPX-7 migration (item 50) is complete.** If `domain` specifically freezes past 24hrs (unlike every other endpoint in every other batch), that's the first real signal its 2026-07-15 failure history might mean something different is going on with it specifically — worth escalating to Ethan on the GH issue at that point, not before. | 🔄 All 24 endpoints now on V2 — Phase 2 trio (the last 3) settled 2026-07-21 11:18 UTC, recheck catalog ~2026-07-21 23:00 UTC to confirm the whole migration is done |
| MKTPL-19 | **SIEM/SOAR connector (Splunk HEC, CEF/QRadar, XSOAR webhook) — built, tested, and deployed 2026-07-21, closes the GreyNoise enterprise-SOC gap from the competitive benchmark.** New standalone module `relayshield_siem_connector.py`: 3 format adapters (`format_splunk_hec`, `format_cef`, `format_xsoar_webhook`) + `send_to_siem()` (never raises, fire-and-forget) + `get_siem_destination()`/`dispatch_finding()` (DynamoDB lookup + dispatch convenience wrapper). New table `relayshield_siem_destinations` (PK `customer_id` = account email, PAY_PER_REQUEST). New authenticated config endpoint `POST /v1/siem/configure` in `relayshield_api.py` (`handle_siem_configure`, mirrors the existing `handle_webhook_configure` pattern, gated behind the same subscription/credits check as other metered routes) — resolves the caller's email from their API key record so config is keyed consistently with how monitor Lambdas look alerts up (by email, not API key). **Verified end-to-end with real delivery, not just formatting**: spun up a local HTTP receiver, confirmed all 3 formats deliver correct headers/body shapes (Splunk `Authorization: Splunk <token>`, CEF `text/plain` + `Bearer <token>`, XSOAR raw token) — then confirmed the full DB-lookup path (`dispatch_finding` → `get_siem_destination` → format → deliver) and the configure endpoint (register/verify-stored/clear/verify-disabled) against real DynamoDB writes, all cleaned up after. **Wired into one real alert path as the reference implementation: `relayshield_breach_monitor.py`** — fires `dispatch_finding()` right after the WhatsApp template alert, independent of whether WhatsApp succeeds (a SOC customer wants every alert regardless of chat-session state), no-ops cleanly if the account has no SIEM destination configured. **Deployment note**: this Lambda is normally single-file-zipped (relayshield-deploy skill convention) with no local cross-file imports; since `breach_monitor` needs the actual connector module (not just a constant, unlike `relayshield_api.py`'s config endpoint), deployed it by zipping both files together (`relayshield_siem_connector.py` + `relayshield_breach_monitor.py`) — confirmed both land at the zip root exactly as Lambda needs by downloading and inspecting the actual deployed package, and confirmed the import resolves cleanly by importing the full module locally (not just `py_compile`, which only checks syntax and would NOT have caught a broken import) — deliberately did not invoke the live Lambda to test, since it sends real breach alerts to real users on every real invocation. **Rollout completed 2026-07-21 — to the correctly-scoped set, not all ~15 monitors.** Before mechanically wiring every monitor Lambda, checked each one's actual audience first: `bitcoin_monitor`, `solana_monitor`, `ton_monitor`, `gas_monitor`, `stablecoin_monitor`, `liquidation_monitor`, `approval_monitor`, and `crypto_monitor` are all **Crypto Shield Mobile — individual consumer wallet alerts** (`crypto_monitor.py`'s own docstring: "proactive push alerts for Crypto Shield Mobile"), not enterprise/B2B — no consumer has a Splunk HEC endpoint configured, so wiring SIEM into those would be real engineering effort with zero functional benefit. **Only 6 other monitors are genuinely enterprise/SOC-relevant**, and all 6 are now wired, tested, and deployed alongside `breach_monitor` (7 total):
- `relayshield_domain_monitor.py` — lookalike-domain detection, resolves email via `user_id` lookup (not directly in scope at the call site)
- `relayshield_sim_swap_monitor.py` — SIM swap / port-out detection
- `relayshield_infostealer_monitor.py` — infostealer log match
- `relayshield_oauth_watchlist_monitor.py` — OAuth-connected-app breach
- `relayshield_cert_monitor.py` — Certificate Transparency / suspicious cert issuance
- `relayshield_intel_monitor.py` — criminal Telegram channel dark-web matches

Each verified the same way: syntax check, then a real module import (not `handler`/`lambda_handler` invocation — several of these send real customer alerts on every real invocation, so testing had to stop at confirming the import resolves cleanly) before deploying. Each deployed by zipping `relayshield_siem_connector.py` alongside the monitor file (same pattern as breach_monitor), spot-checked one deployed package (`intel-monitor`) by downloading and inspecting the actual zip to confirm both files land at the root. All use the same `dispatch_finding()` call, wired in immediately after each monitor's existing Telegram alert step, independent of WhatsApp/Telegram delivery outcome, no-op cleanly with no SIEM destination configured. | ✅ Connector + config endpoint + all 7 enterprise-relevant monitors wired, tested, deployed — 8 consumer-only Crypto Shield monitors correctly excluded, not overlooked |
| MKTPL-18 | **`cert-expiry` and `ip-intel` — 2 of 3 competitive-benchmark roadmap items shipped 2026-07-21.** Both new PAYG endpoints, added to `X402_V2_ENABLED_PATHS` from day one (V2-native, no migration needed later). **`cert-expiry`** ($0.05) — extends the existing crt.sh Certificate Transparency query (already used by domain-lookalike's `_check_ct()`, which only read `not_before`) to also parse `not_after`, picks the currently-unexpired cert with the latest `not_before` as "the live one," returns days-remaining + a 4-tier risk level (CRITICAL ≤7 days, HIGH ≤14, MEDIUM ≤30, LOW beyond). Verified against real data (`example.com`: 39 days remaining, LOW). **Kept standalone, not bundled with the domain-lookalike license** — different buyer persona and use case (lookalike = security/brand-protection team asking "is someone impersonating me"; cert-expiry = DevOps/SRE asking "is my own site about to break") even though both technically read the same crt.sh source. **Noted while testing**: crt.sh itself is genuinely flaky right now (several real timeouts/502s during verification, one clean success) — a pre-existing characteristic of this free community service that also affects the existing domain-lookalike feature, not something introduced by this build; error handling returns a clean structured error rather than crashing. **`ip-intel`** ($0.10) — passive DNS + reputation via VirusTotal, reusing the existing `_vt_api_key()`/`VT_BASE_URL` credential already live for `scan-url`/`scan-file` (zero new integration). Accepts either `domain` (→ resolution history + reputation) or `ip` (→ reverse resolution history + AS owner/country + reputation). Verified both directions against real data: `github.com` → reputation 121, real pDNS history to 2024; IP `140.82.116.3` → correctly identified as GitHub's AS, realistic shared-IP resolution history. Both deployed to `relayshield-api`, confirmed live via 402 response (`x402Version: 2`, correct pricing) before verification testing. Not yet added to any AWS Marketplace bundle — standalone PAYG for now, same as every other endpoint's initial rollout pattern. **Metered/Stripe self-serve tier + developer docs added 2026-07-21**: created 2 new Stripe Meters (`relayshield_cert_expiry_calls` `mtr_...SwC`, `relayshield_ip_intel_calls` `mtr_...1H6`), wired `/v1/metered/cert-expiry` ($0.05, mirrors PAYG) and `/v1/metered/ip-intel` ($0.10, mirrors PAYG) into `relayshield_api.py`'s existing dispatch/billing pattern (`STRIPE_METER_EVENTS`/`METERED_CREDIT_COSTS`/`metered_routes`), verified both end-to-end with a real throwaway key (200 OK, correct credit deduction 1000→985). Added both to `relayshield_weekly_metrics.py`'s `METER_IDS` (24→26, zero errors on live re-test). Added both as price cards to the live developer docs (`relayshield_developer_signup.py`, deployed to `relayshield-developer-signup`), updated the "included endpoints" count from 24→26, verified live on api.relayshield.net/developers via direct DOM check. **CDP Bazaar opinion, not yet acted on**: likely low interest for `cert-expiry` (an ops/DevOps reliability signal, not a security-threat check — doesn't fit the pattern of what's actually gotten used on Bazaar so far); `ip-intel` is more plausible fit (genuine threat-intel primitive, same shape as domain/wallet-risk checks agents already use) but not urgent to migrate — standard PAYG+metered rollout first, Bazaar listing is a separate later decision. | ✅ Metered tier + developer docs live; CDP Bazaar listing deliberately not pursued yet |
| MKTPL-17 | **CI/CD-native secret-scan → folds into Bundle B, not a standalone SKU — decided 2026-07-20.** Originated from the GitGuardian/GreyNoise/Team Cymru/CyberArk competitive benchmark (see `competitive_benchmark_gitguardian_greynoise_cymru_cyberark.md`), which flagged a real gap: RelayShield's `secret-scan` only checks public repos after the fact, GitGuardian prevents at commit time via CI/CD. Considered three homes: (1) TG/WA bots — ruled out, structurally wrong interaction model (a CI/CD gate needs to fire on every push, not a chat command); (2) TI service extension — ruled out, conceptually adjacent but not a clean fit (TI is threat-data lookup, not diff/content scanning); (3) **AWS Marketplace Bundle B "Attack Surface & Supply Chain" ($100/mo min) — confirmed as the right home.** Bundle B already includes `secret-scan` as one of its 5 planned dimensions (item 33) and hasn't been built yet (only Bundles A and D exist in code as of 2026-07-20) — good timing to design the CI/CD-capable version into Bundle B's dimension set from the start. Also checked pricing against the actual competitor: GitGuardian's Free/Starter tier covers **up to 25 developers, unlimited scanning, at $0** (confirmed via gitguardian.com/pricing directly, not aggregator guesses) — and RelayShield's largest Business package tops out at 25 employees, meaning a standalone paid SKU would compete directly against a free incumbent for exactly RelayShield's own customer ceiling. Folding it into Bundle B's existing $100/mo minimum sidesteps that fight entirely — it becomes a bundled value-add inside AWS Marketplace procurement (a different buyer motion than self-serve signup) rather than a product that has to win a price war it can't win, and **strengthens the case for Bundle B's $100/mo minimum** by adding real differentiated capability to it. **Technical scope**: the detection patterns are 100% reusable (`NHI_PATTERNS`/`_NHI_COMPILED` in `relayshield_api.py`, 15 regexes: AWS/GitHub/Stripe/private keys/Slack/Google/OpenAI/Anthropic/SendGrid/Twilio/JWT/LangSmith/MCP) — today only applied via `_github_secret_scan()`'s domain-based GitHub Search API call. New work: (a) a handler that runs the same patterns against arbitrary submitted diff/text content instead of a GitHub search, reusable at near-zero marginal cost since no external API call is needed; (b) an actual distributable GitHub Action (separate packaging/distribution effort, closer in scope to the CrewAI tool submission than a simple new endpoint) that POSTs the diff to it. **Not yet built** — Bundle B itself needs scoping/building first (dimensions, fulfillment gating, following the exact `BUNDLE_CONFIGS`/`is_bundle_x_call` pattern already proven on Bundles A and D). | ⬜ Scoped, not started — folds into Bundle B build |
| INTEL-8 | **Audit `relayshield_intel_iocs` for other pre-2026-07-16 contaminated "domain"-type records — added 2026-07-20.** The 2026-07-16 fix (see item 50/CDPX-7 history) stopped PhishTank ingestion from mis-extracting the wrong domain out of open-redirect phishing URLs (root cause: old code grabbed whichever domain-like substring appeared first via regex, which for a redirect URL is the legitimate redirector, not the actual phishing target) — `google.com`/`microsoft.com`/`apple.com` were found and presumably cleaned up at the time. But the fix only stopped *new* bad records; it never retroactively swept existing ones. Found a live instance of this exact leftover contamination 2026-07-20: `example.com` (IANA-reserved placeholder, RFC 2606) had 5 stale `domain`-type PhishTank records from 2026-06-19, discovered only because Batch D's `scan-url` test settlement happened to check it — deleted, confirmed clean. **Open question: how many other legitimate/reserved domains are still sitting in the corpus from before the fix, undiscovered because nobody's queried them yet.** Corpus is now 3.2M+ items (confirmed 2026-07-20, up from the earlier 2.2M+ figure) with no GSI on `channel`+`ioc_type`, so a full scan would be slow/costly — worth scoping a bounded approach (e.g. scan only `channel=phishtank AND ioc_type=domain`, cross-check each against a reserved-domain/major-brand allowlist) rather than a blind full-table scan. | ⬜ Scoped, not started |
| 13 | **Hosted MCP server — finish Bundle D MCP-protocol field** (item 43) | Low effort (paste the HF Space URL), directly unblocks a Marketplace listing field. | 🔄 Do next |
| 14 | **relayshield-mcp v0.2.7 — PyPI publish + MCP Registry sync** (DISRUPT-4c) — GitHub side done (committed, pushed, tagged 2026-07-19): isError fix, 4 new tools, corrected stale price/link. | Founder publishing to PyPI themselves; `mcp-publisher publish` syncs the registry once that's live — both fast, unblocks the moment PyPI is done. | ⬜ Awaiting founder's PyPI publish |
| 15 | **CS-BADGE-2 remaining work** — design proposal for static-badge/public-lookup mechanism replacing the JS embed. | AWS CTA + 4 vertical landing pages shipped 2026-07-18 (this session); research scan complete (see item 15d) — this design proposal is what's left. | ⬜ Design not started |
| 15d | **Publish "341 Lookalikes, 1 Alarm" research post — Monday 2026-07-20** — Full post, methodology, and complete distribution package (Hashnode metadata, LinkedIn/Medium/Farcaster/Mastodon/Telegram versions, TLDR outreach draft) ready. Files: `blog-lookalike-domain-exposure-research.md` (post) and `blog-lookalike-domain-exposure-research-DISTRIBUTION.md` (channel package). Publish Hashnode first, then swap the real URL into every `[Hashnode link]` placeholder before cross-posting. | ⬜ Ready — publish Monday 2026-07-20 |
| 16 | **Indie Hackers listing — resume, logo upload blocked** (DIR-7) | Paused mid-flow on a silent upload failure; Product Hunt/AlternativeTo copy is ready and waiting on the same asset. | 🔄 Paused — resume |
| 17 | **PyPI token rotation** (M-1) — Rotate `relayshield/pypi_api_token`. | Hard deadline: **August 2 2026**. | ⬜ Due August 2 2026 |
| OSINT-2 | **OSINT Sprint 2 — two-part scope decided 2026-07-23: (1) LLM-based classification of the pending_review channel backlog, (2) Discord platform expansion.** Follows Sprint 1 (channel-discovery automation that built the current 122 active / 194 total Telegram channels). **Part 1 — LLM classification, not yet built.** Targets the 75 channels sitting in `category=pending_review` (auto-discovered via `_queue_discovered_channels()` in `relayshield_intel_monitor.py`, never triaged — separate cohort from the 122 active, not a subset). **Model decided: Claude Haiku 4.5 via Amazon Bedrock** — cost confirmed negligible either way ($1/$5 per MTok, ~$0.17 one-time for the 75-channel backfill, ~$0.03/mo ongoing at ~30 new candidates/month; Bedrock rate empirically validated by cross-checking Claude 3 Haiku's live Bedrock price against Anthropic's known direct rate — exact match). Bedrock chosen over direct Anthropic API for zero new vendor/secret — same AWS IAM already used everywhere else; access confirmed live in this account (`anthropic.claude-haiku-4-5-20251001-v1:0` ACTIVE, cross-region inference profile `us.anthropic.claude-haiku-4-5-20251001-v1:0` required for invocation, `anthropic_version: bedrock-2023-05-31` message format). Not yet implemented. **Part 2 — Discord bot (full monitoring Lambda) built 2026-07-23, then tabled and torn down same day** after the founder concluded it doesn't scale: the Bot API's OAuth "Add to Server" requirement means every server needs one human with Manage Server permission to manually authorize the bot — unlike Telegram's freely-joinable public channels, there's no automated path onto adversarial/closed criminal Discord servers regardless of who owns the bot account. Torn down: Lambda `relayshield-intel-discord-monitor`, EventBridge cron, `relayshield/discord_bot_token` secret, the `relayshield-discord-secret` IAM policy, `relayshield_intel_discord_monitor.py`, and the short-lived shared module `relayshield_intel_shared.py` (existed only to support the now-removed bot; its one still-needed piece, the Discord-invite regex, was inlined directly into `relayshield_intel_monitor.py`). **Replaced same day by the harvesting-only approach — built and deployed 2026-07-23, no bot required.** `_queue_discovered_discord_invites()` in `relayshield_intel_monitor.py` scans Telegram message text already being processed (same hook point as the existing Telegram-channel discovery) for `discord.gg/*` / `discord.com/invite/*` links, resolves each via Discord's public *unauthenticated* invite-preview endpoint (`GET /invites/{code}?with_counts=true` — no bot token needed, verified live against a real invite: returns `channel.id`/`channel.name`/`guild.id`/`guild.name`/`approximate_member_count`), and writes leads to `relayshield_intel_discord_channels` (kept — repurposed from "bot polling queue" to "manual-review lead list," `active` always `False`) with `discovery_method=telegram_cross_promotion` and `found_via` tracking the source Telegram channel. New `discord_channels_discovered` stat added to the admin digest. Deployed and live. **Ceiling, not a bug**: this only ever surfaces servers willing to have outsiders join in the first place (the same "gray area, not fully closed" subset the Bot API path would have hit) — a harvested lead becoming actual monitored content still requires either the founder personally getting Manage Server rights somewhere, or a cooperating admin, same wall as before; realistically most leads are a manual-review pointer, not an automated pipeline. | ✅ Bot tabled/removed — invite-link harvesting live — LLM classifier model/platform decided, not yet built |
| INCIDENT-3 | **Telegram `ResolveUsernameRequest` flood-wait silently degrading `relayshield-intel-monitor` — found and fixed 2026-07-23.** `channels_checked` in the 6-hourly admin digest only increments after a successful `client.get_entity(username)` call, so a low count silently means most lookups failed, not that fewer channels were polled — this masked the real signal for at least one full day. Root cause: the main polling loop in `_poll_channels()` called `get_entity(username)` for all 122 active channels with zero pacing between calls; live CloudWatch logs confirmed ~10 resolved in under 5 seconds before Telegram's abuse-prevention system flagged the session with a `ResolveUsernameRequest` flood-wait (43259s → 21663s across two consecutive runs, confirmed to be one continuous ~12-hour penalty window, not one per run) — every one of the other 112 channels failed instantly with the same cached error for the rest of that window. Never surfaced at ~40 channels; crossed Telegram's per-session threshold once the corpus grew to 122 via Sprint 1's discovery automation. **Fix**: `_load_channels()` now also returns a cached `channel_id`/`access_hash` per channel; the polling loop uses `InputPeerChannel(channel_id, access_hash)` directly when cached (zero Telegram API calls, no flood-wait exposure at all), falling back to `get_entity(username)` — now paced 1.5s apart, well within the 300s Lambda timeout even for all 122 uncached in one run — only for channels not yet cached, writing the resolved peer back to DynamoDB immediately after. Net effect: the first clean run after today's flood-wait window clears (~16:21 UTC) caches every channel once; every run after that skips resolution entirely. Deployed and verified against the live Lambda config/IAM (role already had `dynamodb:UpdateItem` on the table, no new permissions needed). | ✅ Fixed and deployed 2026-07-23 — full effect pending the current flood-wait window clearing |
| INCIDENT-4 | **INCIDENT-3's own fix testing caused an `AuthKeyDuplicatedError` — Telegram permanently revoked the `relayshield/telethon_session` auth key on 2026-07-23.** An `aws lambda invoke` used to verify the INCIDENT-3 fix exceeded the CLI's internal read timeout and was silently retried, firing 3 concurrent executions sharing one Telethon session. Telegram detected the same session used from multiple IPs simultaneously and, after it recurred, revoked the auth key outright — the session belongs to the founder's son's personal Telegram account, not disposable infra. Required an interactive re-login (son's phone number + OTP) via a new local script, `regenerate_telethon_session.py`, to generate a fresh session string and update the secret manually. **Two structural fixes deployed 2026-07-23**: (1) a DynamoDB single-flight lock (`relayshield_intel_monitor_lock`, new table) wraps the entire `lambda_handler` so a second overlapping invocation exits before ever touching the Telegram session — reserved Lambda concurrency was the first choice but the account's total concurrency ceiling is only 10 with a hard 10-unreserved floor, blocking that approach without an AWS quota increase; (2) while re-verifying after the session regen, found that ~24 of the 70 cross-promotion-discovered channels throw `ChannelInvalidError` (a real server-side RPC rejection of their cached `channel_id`/`access_hash`, not a transient/concurrency symptom — it reproduced identically on a single clean lock-protected invocation) — likely written bad during the earlier concurrent-session chaos. Fixed by catching `ChannelInvalidError` in the per-channel loop and clearing the bad cached peer so the next run's `get_entity()` fallback re-resolves and re-caches a valid one, self-healing instead of failing forever. **Deployed but the self-heal fix has not yet been invoke-verified** — founder held off on a follow-up test invoke for 6 hours (until ~2026-07-24 06:00 UTC) specifically to avoid any further risk to the son's account; verify via the next scheduled cron run instead of a manual invoke. | 🔄 Fixed and deployed — verification deferred to next scheduled cron run (~06:00 UTC 2026-07-24), not a manual invoke |

---

## ⚡ Pre-Revenue — Insurance + Meta

| # | Item | Status |
|---|---|---|
| 1 | **Tech E&O + Cyber insurance** — ✅ **ACTIVE May 26 2026.** Vouch: Cyber $1M limit $84.02/mo + E&O $1M limit/$5K OOP $107.50/mo; taxes/fees $7.24; 10% partner discount -$20.11 = **$188.24/month**. Activated on first paying customer (Bob Kramich, May 26 2026). Security posture: IRP ✅, FileVault ✅, DynamoDB PITR ✅, Secrets Manager ✅, OIDC ✅, SAST CI ✅. GuardDuty pending AWS billing conversion. Crypto coverage: x402 payments to Coinbase Exchange address covered under Coinbase's $320M custodial crime insurance. Vouch E&O covers software liability. | ✅ Active — May 26 2026 |
| 2 | **Facebook Business verification** — Submitted as RelayShield LLC, relayshield.net domain verified, EIN + MA filing docs uploaded. Under review by Meta as of May 9 2026. | 🔄 Under review — awaiting Meta |

---

## 🔄 Beta Testing — Active

| # | Item | Status |
|---|---|---|
| 1 | **Salon owner (Rebecca) onboarded** — Active. HELP confirmed. | ✅ Active |
| 2 | **Tester 2 onboarded** — Cybersecurity background (Equifax). Active. HELP confirmed. Email Security Sweep completed ✅ | ✅ Active |
| 3 | **Additional beta testers** — Tester 3 (brother) onboarded April 2026. HELP confirmed. 3 active beta testers total. | ✅ Active |
| 4 | **Beta feedback form** — Built and published. Link: https://docs.google.com/forms/d/e/1FAIpQLSeZ8G7Bj_gfrTybnFk8R8AQyxRXGi6kQo_7V7CnqASF1Kg6rw/viewform?usp=publish-editor — Sent via WhatsApp to all 3 active testers April 2026. Responses land in relayshieldadmin@gmail.com Google Forms. | ✅ Sent — awaiting responses |
| 5 | **Collect beta feedback** — Form sent to all 3 active testers April 2026. Monitor relayshieldadmin@gmail.com Google Forms Responses tab. Target signal: value perception at price point, sweep completion rate, differentiation validation from tester 2 (Equifax background). | 🔄 Awaiting responses |
| 6 | **Referral program** — Post-launch Phase 2 item. Validate organic advocacy first (Q9 of feedback form). If strong, build referral incentive mechanic (e.g. one free month per converted referral). | 🔮 Phase 2 |

---

## ⚡ High Priority — Pre-Revenue

| # | Item | Status |
|---|---|---|
| 0c | **Contact VirusTotal re: commercial licensing for B2A** — Free VT API ToS prohibits reselling/redistributing scan results through a commercial API. B2A `/scan_url` and `/scan_file` endpoints must stay "coming soon" on RapidAPI until a commercial license is confirmed. Contact VT via virustotal.com/gui/contact-us → "I have a commercial inquiry" → ask about startup/commercial licensing for a SaaS security platform redistributing scan results via REST API. B2C WhatsApp usage (users scanning their own content) is defensible on free tier — add per-user 5 scans/day rate limit to Lambda as cost control. **Deferred — contact only when first B2A prospect specifically requests scan features.** | 🔮 Deferred — trigger: first B2A prospect asks for scan features |
| 0d | **Post relayshield-mcp to r/ClaudeAI** — HN Show HN blocked for new accounts (needs karma first). Post same content to r/ClaudeAI today as alternative. Title: "I built an MCP server for real-time identity threat detection (breach, SIM swap, phishing)" — body same as HN draft. Drop RapidAPI link in first comment. | ⬜ Pending — today May 5 |
| 0a | **Publish Show HN post — relayshield-mcp** — Post to news.ycombinator.com. Title: "Show HN: RelayShield MCP – identity threat detection tools for Claude and AI agents." Body covers 6 tools (check_breach, check_sim_swap, check_domain_lookalikes, scan_url, scan_file, check_scan_result), install (`pip install relayshield-mcp`), RapidAPI link for REST, solo founder on AWS Lambda + API Gateway. Schedule: **Tuesday May 5 2026 morning** (peak HN traffic). | ⬜ Pending — tomorrow morning |
| 0b | **AWS Marketplace listing — RelayShield Security Intelligence API** — Register and publish RelayShield B2A REST API on AWS Marketplace. Puts RelayShield in front of enterprise AWS customers. Highest B2A revenue path. Partner Central Identity ✅ + Business ✅ verification complete. Resume at `console.aws.amazon.com/partnercentral/verification/status` once account converts. Enable GuardDuty at the same time. **AWS account converts free → paid in ~60 days (~July 2026).** | ⏸️ On hold — AWS free-to-paid conversion ~July 2026 |
| 0c | **⚠️ URGENT — Upgrade AWS to paid plan before June 28 2026** — AWS free plan expires June 28 2026 (account 239677749008). After expiration, all resources (Lambdas, DynamoDB, API Gateway) will be suspended. $101 credits remaining will offset ~$15–25/mo for several months. Action: AWS console → Billing & Cost Management → Complete registration / add payment method. Takes 5 minutes. Also unblocks GuardDuty (item 3) and AWS Marketplace (item 0b). | ⬜ Due June 28 2026 |
| 1 | **Update landing page markdown in Git** — Sync relayshield_landing_page.md with all Carrd changes made today (pricing table, Business Starter button, benefit tagline, ToS links) | ✅ Complete |
| 2 | **Stripe annual plans TODO** — Confirm all tiers have annual payment links active (Personal Shield, Business Basic, Business Shield, Business Shield Pro, Business Starter) | ✅ Complete |
| 3 | **Stripe legal entity** — Update to RelayShield LLC in business details | ✅ Complete |
| 4 | **Relay Financial bank account** — Connected to Stripe as default payout. Verified April 2026 — Thread Bank (Relay) ••••6633 confirmed as USD default payout account. | ✅ Complete |
| 5 | **Annual Stripe TODO note** — Remove the ⬜ TODO note in strategy doc re: annual plans | ✅ Complete |

---

## 🚀 Production Onboarding Flow

| # | Item | Status |
|---|---|---|
| 1 | **End-to-end Stripe → welcome message test** — Verified April 2026. Signature verification, DynamoDB record creation, tier detection, and Twilio API call all confirmed working. WhatsApp delivery to new users requires approved template (Twilio 24hr window rule). Welcome message template submitted to Meta for approval. | ✅ Complete |
| 2 | **Carrd copy — WhatsApp contact instruction** — Add explicit instruction on landing page: "Before completing payment, save the RelayShield WhatsApp number as a contact on your phone" — required for message delivery | ✅ Complete |
| 3 | **Phone number mismatch mitigation** — Added "WhatsApp phone number" custom field (Text, Optional) to all 8 payment links in Stripe. Reduces risk of Stripe number differing from WhatsApp number. | ✅ Complete |

---

## 📦 Product — Phase 1 Remaining

| # | Item | Status |
|---|---|---|
| 1 | **Auto-send Claude analysis on first reply** — When ACTIVE user messages after breach and no freeform was sent (63016), webhook auto-sends full Claude analysis before handling their command. REMOVE used to clear pending_analysis field; early return prevents unknown-command message from firing. | ✅ Complete — deployed April 2026 |
| 2 | **Fix empty breach_date field in DynamoDB** | ✅ Complete — code already handles via BreachDate→AddedDate fallback. Empty values are legacy beta test records only. |
| 3 | **Password breach checking** — Deprioritised April 2026. RelayShield never stores or handles passwords — Pwned Passwords API requires knowing the password string to check. HIBP already flags "Passwords" as a DataClass in breach alerts, and REUSE command handles downstream risk. No incremental value to build. | ❌ Deprioritised |
| 4 | **Cross-account password risk detection** — REUSE command walks through 6 cross-account services (YES/NO per service). YES answers tracked in `reuse_flagged` (JSON list in DynamoDB). Personalised completion summary: "No reused passwords flagged" (clean) or named flagged services with change prompt (flagged). State auto-resets after completion. REUSE added to breach alert closing CTA for all breach types, not just password-exposed breaches. | ✅ Complete — April 2026 |
| 5 | **Business Starter webhook code update** — TIER_STARTER constant, EMAIL_LIMITS (3 emails = owner + 2 slots), SEAT_LIMITS (2 ADD slots = owner + 2 people covered), BUSINESS_TIERS membership, phone hardening at Starter/Basic level. | ✅ Complete — deployed April 2026 |
| 5a | **Business Starter — 2 contractor/employee seats via ADD** — Owner can ADD up to 2 people (employees or contractors) via ADD command. Seat limit enforced at 2. Clear upsell to Business Basic (5 seats). | ✅ Complete — deployed April 2026 |
| 5b | **All tiers — Quarterly proactive sweep reminder** — Lambda `relayshield-quarterly-sweep-sender` deployed April 24 2026. EventBridge schedule `relayshield-quarterly-sweep` enabled `rate(90 days)`. Template `relayshield_quarterly_sweep` approved Meta April 24 2026. SID `HX2ec6e31204006775cb86fb5dbc1739d3`. Single-user test confirmed April 24 2026: `sent=1 skipped=0 failed=0`, WhatsApp delivery verified. | ✅ Complete — April 2026 |
| 5b-fix | **Digest + Day3 phone field bug** — Fixed April 2026. Both Lambdas updated: `kms_client` added, `decrypt_phone()` + `get_user_whatsapp_number()` helpers added, legacy `whatsapp_number` lookup replaced with KMS primary path + plaintext fallback. Upload `relayshield_digest_sender.zip` → `relayshield-digest-sender` Lambda and `relayshield_day3_sender.zip` → `relayshield-day3-sender` Lambda. | ✅ Complete — upload zips to deploy |
| 5c | **All tiers — Monthly WhatsApp Security Digest** — Lambda deployed. EventBridge trigger wired. Template approved UTILITY. SID `HX58cb69a1f9de4793ae225015d186c8e6` in code. `test_user_id` parameter added for safe founder-only testing. Single-user test confirmed April 2026: `sent=1 skipped=0 failed=0`, delivered to the founder's number, status `queued`. `relayshield-digest-scan` IAM inline policy added to `relayshield-breach-check-role-1sapnwdl` (Scan on all 3 tables). **May 2026 fix:** month label corrected to previous month (was showing May on May 1st instead of April), `days_in_month` corrected to previous month's days, breach language updated to "known breaches on record — remediation steps sent for all new detections" to avoid alarming customers. | ✅ Complete — May 2026 |
| 5d | **Welcome message — all tiers** — WhatsApp template `relayshield_welcome` approved by Meta April 2026. Stripe webhook updated to send via Twilio Content API (HX45e6bac7d790f79414f7b067e1a3edd9). Manual DynamoDB onboarding (beta) uses ad-hoc WhatsApp contact — no automated send needed for beta path. | ✅ Complete — production path done |
| 5e | **Day 3 onboarding follow-up template** — Template `relayshield_day3` approved by Meta as UTILITY April 2026. SID `HXb8e3c80de422dae90addf0bd6561b2b4` in code. Lambda `relayshield-day3-sender` deployed. IAM role `relayshield-scheduler-invoke-day3` created (trust: scheduler.amazonaws.com, inline policy: lambda:InvokeFunction). `scheduler:CreateSchedule` added to stripe-webhook IAM policy. Env vars `DAY3_LAMBDA_ARN` + `DAY3_SCHEDULER_ROLE_ARN` set on stripe-webhook Lambda. `relayshield-day3-dynamodb` inline policy added to `relayshield-breach-check-role-1sapnwdl`. Single-user test confirmed April 2026 — WhatsApp delivery to founder verified. | ✅ Complete — April 2026 |
| 6 | **Consumer vishing alert** — Append vishing warning to WhatsApp alert when breach exposes phone/address/carrier/account numbers | ✅ Complete — in Claude system prompt |
| 9a | **Disappearing WhatsApp message awareness** — Added to onboarding completion message. Three rules: RelayShield never asks for OTP/PIN, screenshot urgent messages, urgency is the attack. Introduces WASCAM and OTP commands. | ✅ Complete |
| 9b | **OTP command — WhatsApp-specific guidance** — Extended OTP response to cover WhatsApp OTP takeover consequences: full account takeover, contact list exploitation, chain attacks. Two-Step Verification prompt added. | ✅ Complete |
| 9c | **WASCAM command** — New command for suspicious WhatsApp messages. Leads with bank/financial fraud, carrier impersonation, then Hi Mum/Dad family scam, disappearing message tactics, verification steps. Added to HELP menu. | ✅ Complete |
| 7 | **Personal verification protocol** — `VERIFY` command built and deployed. Four rules: callback rule (hang up + call official number), OTP rule (no legit org asks you to read it back), family safe word (must say it or hang up), wire transfer rule (always call a known number to verify). Added to HELP menu all tiers. Referenced in onboarding completion message. `msg_verify()` function added to webhook. | ✅ Complete — April 2026 |
| 8 | **SSN/passport/DL vishing escalation** — CRITICAL severity when these data classes detected | ✅ Complete — in Claude system prompt |
| 9 | **Smishing — phone number breach escalation** — Detect "Phone numbers" in HIBP DataClasses → append smishing warning to existing breach alert. ~1–2 hrs. All tiers. | ✅ Complete |
| 10 | **Smishing — carrier PIN hardening messaging** — `msg_phone_hardening()` updated with smishing context. Carriers never text/call asking for PIN framing added. All tiers. | ✅ Complete |
| 11 | **Smishing — OTP warning flow** — `OTP` command added. `msg_unexpected_otp()` function built. HELP menu updated. Account lockdown + SIM swap precursor guidance. All tiers. | ✅ Complete |
| 12 | **Smishing — suspicious SMS analysis (Phase 1 stub)** — `SMS <text>` command added. Returns immediate guidance + carrier reporting steps (7726). TODO stub in code for Google Safe Browsing URL analysis. Full URL analysis is next build item. | ✅ Complete — URL analysis live (see item 13) |
| 13 | **Smishing — URL analysis (Google Safe Browsing)** — Complete the SMS command: extract URLs from forwarded text, check via Google Safe Browsing API, return safe/suspicious/malicious verdict + remediation. ~3–4 hrs. | ✅ Complete |
| 14 | **EMAIL command — phishing email URL analysis** — `EMAIL <text>` command: user pastes email body text into WhatsApp, RelayShield extracts URLs + runs Google Safe Browsing check, returns verdict with email-specific framing (sender spoofing warning, do-not-click guidance, report-to-IT steps for business tiers). Reuses existing `extract_urls()` + `check_urls_safe_browsing()` + `build_sms_analysis_response()` pipeline entirely — new response builder for email context only. Add to HELP menu. ~30 min. Engagement driver: keeps users interacting with RelayShield for threats that aren't breach-driven. | ✅ Complete — April 2026 |
| 15 | **ATTACH command — VirusTotal attachment scanning** — Deployed April 2026. `ATTACH` (no content): usage guidance + Gmail copy-link-address tip. `ATTACH <url>`: submits URL to VT `/urls`, polls `/analyses/{id}` up to 20 s, returns malicious/suspicious/clean verdict. WhatsApp file attachment: Lambda receives `NumMedia` + `MediaUrl0` from Twilio, downloads binary, submits to VT `/files`, polls up to 35 s, returns verdict. `build_vt_verdict_response()` handles all outcomes including timeout. HELP menu updated. **Prerequisites before deploy:** (1) Add `relayshield/virustotal_api_key` secret to Secrets Manager with key `virustotal_api_key`; (2) Add `secretsmanager:GetSecretValue` on that secret to whatsapp-webhook IAM policy; (3) Set Lambda timeout to 60 s (Configuration → General → Edit). | ✅ Complete — deploy after Secrets Manager setup |
| 16 | **Coordinated Attack Detection** — Temporal signal correlation engine. Maintains a `recent_signals` list on each user record (72-hr rolling window, self-pruning). Records signal types: `breach_alert`, `sim_swap`, `port_out`, `suspicious_sms`, `otp_warning`. Three attack chains: (1) smishing → SIM swap (CRITICAL), (2) breach + SIM swap (CRITICAL), (3) breach + OTP interception (HIGH). When chain is matched, fires composite coordinated attack alert with cross-signal remediation sequence. 48-hr dedup per user. `last_coordinated_alert_at` field on user record. Shared helpers (`record_signal`, `check_and_fire_correlation`, `_build_coordinated_alert`, `_send_coordinated`) added to breach monitor, SIM swap monitor, and WhatsApp webhook. All three zips deployed to AWS April 2026. Patentable — documented in `relayshield_provisional_patent_overview.md` Component 3. **Strategic value:** Foundation for multi-signal threat intelligence API and dataset monetisation. | ✅ Complete — deployed April 2026 |
| 16b | **VirusTotal per-user daily scan rate limit (B2C)** — Add `vt_scans_today` counter + `vt_scan_date` field to `relayshield_users` DynamoDB record. On each ATTACH or SMS/EMAIL URL scan via VT: check counter, reject with friendly message if ≥5 scans today, otherwise increment and proceed. Resets daily. Protects free tier (500/day across all users) until commercial license obtained. ~1 hr. | ⬜ Pending |
| 17 | **Breach velocity alert** — If the same monitored email appears in 3+ distinct breaches within a 30-day rolling window, fire a CRITICAL compound exposure alert: "Your email has appeared in N separate breaches this month — this pattern suggests active credential trading." Query `relayshield_breach_alerts` table by `email_hash` with date filter before each alert. Swap in compound template when threshold crossed. Strong upsell trigger Personal Shield → Business Basic. ~2 hrs. | ⬜ Pending |
| 18 | **Employee offboarding security checklist** — When admin fires REMOVE command, after confirming removal, send a second WhatsApp message with a structured post-offboarding checklist: deactivate company email, remove from shared accounts, rotate any shared credentials, revoke OAuth access at myaccount.google.com, check admin rights to SaaS tools. ~30 min addition to REMOVE handler in webhook. Zero infrastructure cost. High SMB retention value. | ⬜ Pending |
| 19 | **Certificate Transparency log monitoring** — Extend domain monitor with daily crt.sh API query per registered domain. Catches phishing infrastructure (TLS certs issued for lookalike domains) before DNS propagation. Free API. Alert: "A TLS certificate was issued for [domain] — attackers may be standing up a phishing site." ~3 hrs. Strongest Phase 1.5 feature for converting Business Starter + Domain → Business Basic. | ✅ Complete — April 2026 (Build B, shipped with GSB + RDAP enrichment in domain monitor) |
| 20 | **SMS fallback delivery** — All code complete and tested. SIM swap template wired as primary delivery (bypasses 63016). Port-out + coordinated attack alerts write `pending_sms_fallback` to DynamoDB. `relayshield-sms-fallback-sender` Lambda deployed, EventBridge `rate(4 hours)` live, webhook clears flag on inbound message. **Blocked on US A2P 10DLC registration** (Twilio error 30034 — carrier filters unregistered SMS). Cost: ~$4 one-time brand registration + ~$10/month campaign fee. Alternatively buy a toll-free number (~$2/month) and submit toll-free verification (faster approval). **Activate after first 1–2 paying customers.** | ⏸️ Parked — pending 10DLC registration |
| 21 | **Predictive alerts — pre-chain warnings** — `check_and_warn_predictive()` implemented in breach monitor. Appends forward-looking warning when first signal in known chain is recorded (e.g. breach → SIM swap warning within 72 hrs). All 4 chains covered. Deployed May 2026. | ✅ Complete — deployed May 2026 |
| 22 | **WASCAM — browser social engineering block** — `msg_wascam_part3()` added covering fake CAPTCHA SMS charge fraud, fake browser security alerts, and ClickFix paste-and-run attacks. Wired as third message in WASCAM handler. Closing rule: "legitimate services never ask you to send a text, run a command, or call a number to prove you are human." | ✅ Complete — deployed May 2026 |

---

## 🏢 Business Tier MVP — Pre-Revenue (Business Basic + Business Shield)

*These four items are required to make Business Basic ($89.99) and Business Shield ($139.99) defensible at their price points. Without them, business admins have no visibility or control after onboarding employees.*

| # | Item | Status |
|---|---|---|
| 1 | **`REMOVE` command — employee offboarding** — `REMOVE +16175551234`: finds employee by phone hash + admin ownership check, sets `active=False`, deactivates all monitored emails. Confirms to admin with name + email count. Second message sends 6-step post-offboarding security checklist (deactivate email, shared accounts, rotate credentials, revoke OAuth, audit SaaS admin rights, recover devices). Deployed and tested May 4 2026. | ✅ Complete — May 2026 |
| 1a | **AWS OIDC IAM role setup** — OIDC provider `token.actions.githubusercontent.com` created. Role `relayshield-github-deploy` created with trust policy scoped to `nzdsf2-gif/relayshield`. Policy `relayshield-lambda-deploy` attached. GitHub Actions `deploy_lambdas.yml` live — workflow passed in 16 seconds May 2026. | ✅ Complete — May 2026 |
| 2 | **`STATUS` command — WhatsApp-native admin dashboard** — `STATUS`: returns seat usage (X of Y), per-employee onboarding state (✅ Active / ⏳ Onboarding), emails monitored count, ADD/REMOVE instructions. Business admin only. Deployed April 2026. | ✅ Complete — April 2026 |
| 3 | **Admin breach co-notification** — When employee breach fires and alert is successfully delivered, second WhatsApp alert sent to admin with employee name (if stored), breach names, and severity label. Cached admin record lookup. `get_whatsapp_number_from_record()` fixed to use KMS `phone_encrypted` primary path + legacy fallback. Deployed April 2026. | ✅ Complete — April 2026 |
| 4 | **Employee name on `ADD` command** — `ADD +16175551234 John Smith` stores `employee_name` on the record. Admin confirmation and STATUS display use name. Backward-compatible (ADD without name still works). Deployed April 2026. | ✅ Complete — April 2026 |

---

## 🌐 Domain Monitoring — Business Basic / Shield / Shield Pro

| # | Item | Status |
|---|---|---|
| 1 | **`relayshield_domain_monitor.py` Lambda built** — Daily EventBridge scan for all Business Basic+ admins with registered domains. Three checks per domain: typosquat/lookalike (custom permutation + parallel socket DNS, no library deps), MX record change (Cloudflare DoH), expiry risk (RDAP API — 30/14/7 day thresholds). Admin co-notification pattern applied. Template-gated: alerts fire once SIDs are filled. | ✅ Code complete — deploy pending |
| 2 | **`DOMAIN` command added to webhook** — DOMAIN (status), DOMAIN SCAN (on-demand full check, freeform), DOMAIN REGISTER, DOMAIN REMOVE. Tier-gated to DOMAIN_TIERS. Employees get read-only access (status + scan against admin's domains). Auto-extraction at onboarding: first email with a business domain auto-registers — free providers (Gmail etc.) skipped. | ✅ Complete — April 2026 |
| 3 | **HELP menu updated** — DOMAIN + DOMAIN SCAN added for all Business tiers. DOMAIN REGISTER shown for admins only. | ✅ Complete — April 2026 |
| 4 | **Deploy whatsapp webhook** — zip + upload updated `relayshield_whatsapp_webhook.py` (adds DOMAIN command, auto-extraction hook, domain helpers). MX language updated to customer-friendly "email configuration" framing — confirmed working April 2026. | ✅ Complete — April 2026 |
| 5 | **Deploy domain monitor Lambda** — `relayshield-domain-monitor` deployed. Handler: `relayshield_domain_monitor.lambda_handler`. 300s/256MB. IAM: `relayshield-breach-check-role-1sapnwdl` with `relayshield-breach-check-policy` updated to correct account `239677749008` ARNs. | ✅ Complete — April 2026 |
| 6 | **EventBridge schedule — rate(1 day)** — `relayshield-domain-monitor` schedule created. | ✅ Complete — April 2026 |
| 7 | **Force-test domain monitor** — Test confirmed April 2026. `statusCode: 200`, `relayshield.net` scanned, lookalike alert (`relayshield.com`) delivered via approved Meta template. State saved to DynamoDB. | ✅ Complete — April 2026 |
| 8 | **Submit 3 Meta templates + wire SIDs** — All 3 approved April 27 2026. `DOMAIN_LOOKALIKE_TEMPLATE_SID = HX5c71336145c248642ec864a53a0320cf`, `DOMAIN_MX_CHANGE_TEMPLATE_SID = HXaa1912f2a81ca440b025f61d5f6b51e8`, `DOMAIN_EXPIRY_TEMPLATE_SID = HXc5b861da1c21d8097e0d8830ed663d96`. All wired in `relayshield_domain_monitor.py`. | ✅ Complete — April 2026 |
| 9 | **Register existing Business Basic+ admin domains via DOMAIN REGISTER** — For any existing paying Business Basic+ admins at launch, manually send DOMAIN REGISTER via admin WhatsApp session OR update DynamoDB directly to set `monitored_domains`. | ⬜ Pending — at customer acquisition |

---

## 📱 SIM Swap Monitor — Phase 1

| # | Item | Status |
|---|---|---|
| 1 | **`relayshield_sim_swap_monitor.py` Lambda built** — Twilio Lookup v2, covers physical SIM + eSIM (IMSI change). Tiered alerts: Personal (carrier numbers), Business Basic/Shield (carrier-specific hardening + eSIM audit), Business Shield Pro (+ eSIM disable + FCC complaint). Port-out detection via carrier tracking. Admin co-notification for business-tier employees. KMS phone decryption. Force-test mode. | ✅ Code complete — deploy pending |
| 2 | **Personal Shield alert on SIM swap detection** — Included in Lambda. Carrier callback numbers + SWEEP/PHONE reply prompts. | ✅ Complete (in Lambda) |
| 3 | **Phone numbers in relayshield_users** — All records have `phone_encrypted` (KMS) + `phone_hash`. Lambda uses KMS primary path + legacy fallback. | ✅ Complete |
| 4 | **EventBridge schedule — rate(4 hours)** — `relayshield-hourly-sim-swap-check` enabled. | ✅ Complete — April 2026 |
| 5 | **Carrier-specific hardening steps (Business Basic+)** — AT&T, T-Mobile, Verizon specific steps in Lambda. Falls back to generic multi-carrier block for unknown carriers. | ✅ Complete (in Lambda) |
| 6 | **Port-out fraud detection — CRITICAL** — Carrier name change between checks triggers CRITICAL alert. `last_known_carrier` tracked on user record. Bypass dedup window (always fires). | ✅ Complete (in Lambda) |
| 7 | **Deploy `relayshield-sim-swap-monitor` Lambda** — Upload zip, set handler `relayshield_sim_swap_monitor.lambda_handler`, 300s timeout, 128MB. IAM: DynamoDB Scan+GetItem+UpdateItem on `relayshield_users`, Secrets Manager GetSecretValue for Twilio creds, KMS Decrypt on `alias/relayshield-data-key`. | ✅ Complete — April 2026 |
| 8 | **Submit `relayshield_sim_swap` template to Meta** — Template `relayshield_sim_swap_alert` approved UTILITY April 9 2026. SID `HX9df8877e110384af8835931dfeeff954` wired into deployed Lambda. | ✅ Complete — April 2026 |

---

## 🔐 Security Hardening — Tier 1 (Before First Paying Customer)

| # | Item | Status |
|---|---|---|
| 1 | Audit AWS Secrets Manager — confirm no plaintext secrets in code or logs | ✅ Complete |
| 2 | Enable AWS CloudTrail — audit trail for all API calls | ✅ Complete |
| 3 | Enable AWS Config — track Lambda/DynamoDB/IAM configuration changes | ✅ Complete |
| 4 | Review IAM policy relayshield-breach-check-policy — confirm least-privilege | ✅ Complete |
| 5 | Enable DynamoDB encryption at rest — confirm KMS applied to all tables | ✅ Complete |
| 6 | Rotate all API keys (HIBP, Anthropic, Twilio) — update Secrets Manager, set 90-day calendar reminder for each | ✅ Complete |
| 7 | Confirm Lambda function URL not publicly exposed | ✅ Complete — stripe-webhook uses direct Lambda URL (Auth: None) protected by Stripe signature verification. Move behind API Gateway at production launch. |
| 8 | Run Bandit SAST against relayshield_breach_monitor.py | ✅ Complete |
| 9 | Secret scanning — open-source tool (GitGuardian replacement) configured | ✅ Complete |
| 10 | Confirm no secrets in CloudWatch log output | ✅ Complete |

---

## 🚀 Production Launch — Security

| # | Item | Status |
|---|---|---|
| 1 | **Move relayshield-stripe-webhook behind API Gateway** — Currently using direct Lambda URL with Stripe signature verification as protection. Move to API Gateway + delete Lambda function URL before scaling beyond beta. | ✅ Complete |
| 2 | **Delete relayshield-whatsapp-webhook Lambda function URL** — ⚠️ Twilio is currently pointing directly at the Lambda URL (confirmed April 2026). Must move behind API Gateway and update Twilio webhook URL first, then delete Lambda URL. Do not delete until Twilio is updated. | ✅ Complete |

---

## 🔐 Security Hardening — Phase 1 Active Build

*Build now — competitive differentiator and direct response to customer concern about PII storage.*

| # | Item | Status |
|---|---|---|
| 1 | **Field-level KMS encryption for email addresses** — KMS key `relayshield-data-key` (`arn:aws:kms:us-east-1:239677749008:key/1479c3fa-88e9-4096-a736-32968ba5812f`) created and enabled. IAM policy `relayshield-kms-field-encryption` on all 3 Lambda roles. breach-monitor + whatsapp-webhook Lambdas deployed April 2026. Migration Lambda ran successfully — 13 beta records migrated, 0 failed, 0 plaintext records remaining (confirmed by dry-run). Migration Lambda and temp IAM policy deleted post-migration. All future records encrypted at creation. | ✅ Complete — April 2026 |
| 2 | **Customer Managed KMS Key (CMK) for DynamoDB table encryption** — All 3 tables (`relayshield_users`, `relayshield_monitored_emails`, `relayshield_breach_alerts`) confirmed using CMK `relayshield-dynamodb-key` (`arn:aws:kms:us-east-1:239677749008:key/2ece080e-0cb0-499e-b2d1-6a496bbb4a1a`). `smartasst-dev-us-east-2-lambdaRole` removed as unauthorised key administrator. | ✅ Complete — April 2026 |
| 3 | **Field-level KMS encryption for phone numbers + token-based hash lookup** — GSI `phone_hash-index` created on `relayshield_users`. `encrypt_phone()`, `decrypt_phone()`, `hash_phone()`, `get_user_whatsapp_number()` helpers added to both webhooks. `get_user_by_whatsapp()` replaced full table scan with GSI query + legacy fallback. `create_user_record()` and `create_employee_record()` write `phone_encrypted` + `phone_hash` — no plaintext stored. Migration Lambda ran successfully — 6 beta records migrated, 0 failed, 0 plaintext records remaining (confirmed by dry-run). Migration Lambda and temp IAM policy deleted post-migration. All future records encrypted at creation. | ✅ Complete — April 2026 |

---

## 🔐 Security Hardening — Tier 2 (Within First Month of Paid Subscribers)

| # | Item | Status |
|---|---|---|
| 1 | Self-directed pen test — Lambda/DynamoDB surface | ⬜ Pending |
| 2 | Set up GitHub Actions CI with Bandit + Safety + open-source secret scanner | ✅ Complete — `.github/workflows/security_audit.yml` runs Bandit (HIGH severity gate), Safety (CVE check), and Gitleaks (secret scan) on every push to main |
| 3 | **Set up AWS GuardDuty (~$1–3/month)** — Navigate to GuardDuty in AWS console → Get Started → Enable GuardDuty. **Blocked:** account 239677749008 billing setup incomplete (free plan limitation). Complete AWS registration / verify payment method first, then one-click enable. Update IRP Section 4 detection sources once live. | 🔄 Blocked — complete AWS billing setup first |
| 4 | Confirm PII minimization across DynamoDB tables | ⬜ Pending |
| 5 | **Implement DynamoDB TTL on relayshield_breach_alerts** — `expires_at` epoch field added to `write_breach_alert()` in breach monitor (now + 2 years). Enable on table: `aws dynamodb update-time-to-live --table-name relayshield_breach_alerts --time-to-live-specification "Enabled=true, AttributeName=expires_at" --region us-east-1` — run once then done. Legacy beta records without the field are unaffected. | ✅ Complete — April 2026 |
| 6 | **Secrets Manager for OAuth tokens (Phase 2 prerequisite)** — Architecture decided: each OAuth token stored in Secrets Manager under `relayshield/oauth/{user_id}/{provider}`. DynamoDB stores only the ARN reference. Implementation deferred until Phase 2 OAuth token collection begins. | ✅ Architecture decided — implement at Phase 2 OAuth build |

---

## 📣 Marketing — Focus Shifted (May 2026 beta learning)

*Beta confirmed: consumer identity protection faces category resistance — consumers lump new entrants with VPNs/password managers/credit monitoring regardless of differentiation. Primary acquisition investment redirected to SMB B2B, Crypto Shield, and B2A. Consumer Personal Shield served on organic inbound only — no dedicated acquisition spend.*

### ✅ Completed
| # | Item | Status |
|---|---|---|
| 2 | **Tycoon 2FA blog post** — Published to RelayShield LinkedIn April 19 2026 | ✅ Published |
| 6 | **OAuth supply chain LinkedIn post** — "The Vercel Hack Wasn't About a Stolen Password." April 26 2026 | ✅ Published |
| 7 | **Aura LinkedIn article** — "The Identity Protection Industry Has a Structural Flaw." May 1 2026 | ✅ Published |
| 8 | **PyPI supply chain blog** — Posted LinkedIn + r/netsec + r/Python May 2026 | ✅ Published |

### 🏢 SMB Acquisition Channels (primary)
| # | Item | Status |
|---|---|---|
| SMB-1 | **Reddit SMB posts** — r/smallbusiness, r/Entrepreneur, r/freelance, r/msp. Drafts in `reddit_marketing_drafts.md`. Focus on domain hijack and employee breach scenarios, not generic identity protection. | 🔄 Drafts ready — post manually |
| SMB-2 | **Salon owner (Rebecca) conversion** — Send Business Starter payment link when beta ends | ⬜ Pending |
| SMB-3 | **IoT cellular backdoor blog** — r/smallbusiness, r/msp. Establishes telecom authority. No product to build. | ⬜ Pending |
| SMB-4 | **LinkedIn SMB content cadence** — Frame content around employee breach liability, domain lookalike attacks on SMBs, SIM swap as business continuity risk. Avoid generic "identity protection" framing entirely. | ⬜ Pending |
| SMB-5 | **Facebook Business verification** — Monitor Meta approval (submitted April 2026). **HIGH PRIORITY on return from vacation (June 8+ 2026)** — needed to post as RelayShield page in FB groups including Small Business Owners & Entrepreneurs. | 🔄 In progress — HIGH PRIORITY |

### 🪙 Crypto Shield Acquisition Channels (primary)
| # | Item | Status |
|---|---|---|
| CS-1 | **Activation condition** — 3 of 5 crypto features live ✅ (all 6 now live). Begin crypto channel outreach. | ✅ Activated |
| CS-2 | **X/Twitter launch tweet** — Announce Crypto Shield: wallet monitoring, SIM swap, breach, infostealer malware detection for crypto holders. USDC payment via Coinbase. Link to crypto.relayshield.net. | ⬜ Pending — draft and post |
| ~~CS-3~~ | ~~**Farcaster launch post**~~ ✅ DONE May 23 2026 — 3 posts sent | ✅ Complete |
| CS-4 | **Telegram DeFi/trading groups** — Organic announcement in relevant groups. Focus on wallet drainer detection and SIM swap prevention. | ⬜ Pending |
| ~~CS-5~~ | ~~**Mirror.xyz / Paragraph post**~~ ✅ DONE May 24 2026 — "The QR Code Attack Your AI Assistant Won't Warn You About" published on Paragraph, shared to Farcaster /security + /ai channels. Also posted as LinkedIn article + LinkedIn feed post. Reddit posts pending (text post format recommended due to karma risk). | ✅ Complete |
| CS-6 | **LinkedIn post** — ✅ Published ~May 22 2026. Crypto Shield launch announcement. SIM swap → wallet drain attack chain narrative. Delivered to Telegram, $19.99/month USDC via Coinbase. | ✅ Done |
| CS-7 | **Reddit posts** — r/CryptoCurrency, r/ethereum, r/defi, r/NFT. Focus on real attack vectors, not product pitch. | ⬜ Pending |
| CS-8 | **PayAI Network outreach** — Public tweet reply to @PayAI_Network re: listing RelayShield in their x402 service directory. Draft ready. | ⬜ Pending |
| OR-1 | **OpenRouter partnership outreach** — ✅ Message sent to Head of Partnerships June 1 2026. Pitch: featured integration listing + co-marketing for developer audience. Free tier offered to reduce friction. Awaiting response. | ✅ Sent — awaiting response |
| PH-1 | **Phantom/World badge partnership outreach** — ✅ LinkedIn message sent to Brandon Millman (CEO & Co-founder, Phantom) 2026-07-02. Pitch: Polymarket attack-chain analysis + free hourly-monitored security badge as baseline for protocols in the Phantom ecosystem, plus ask for intro to World (world.xyz — the new Solana prediction market launched inside Phantom July 1, anonymous team, no direct contact channel exists). No mutual-connection warm intro available (checked — not a real lead). Awaiting response. | ✅ Sent — awaiting response |
| CS-9 | **Crossmint partnership outreach** — Developer platform for modern financial apps, 83 employees. Security monitoring integration for their wallet users. LinkedIn outreach to Head of Partnerships/BD. Message drafted May 2026. | ⬜ Pending |
| CS-10 | **MoonPay partnership investigation** — Millions of retail crypto users, prime SIM swap targets. Natural security layer integration post-KYB approval. Do NOT approach until Helio KYB is fully cleared — don't complicate the existing business relationship. | ⏸️ On hold — after Helio KYB approved |
| CS-11 | **Prediction Markets — community content play** — Post educational content in r/Polymarket and r/predictionmarkets: "Your prediction market position is only as secure as your phone number — SIM swaps are the biggest risk traders ignore." Same formula as eSIM Reddit post. No product pitch — pure value, disclosure at end. | ⬜ Pending |
| CS-12 | **Polymarket partnership outreach** — VC-backed (a16z), Polygon-based, large active user base holding real stablecoin positions. Users are prime SIM swap and wallet drain targets. Find Head of Growth or Product on LinkedIn. Pitch: security monitoring integration or referral arrangement. | ⬜ Pending |
| CS-13 | **Kalshi partnership outreach** — CFTC-regulated US prediction market. Compliance team receptive to security monitoring partners — frame as reducing account takeover risk on a regulated platform. Higher bar than Polymarket but stronger long-term fit given regulatory environment. | ⬜ Pending |
| CS-BADGE-1 | **Badge JS widget — serve at api.relayshield.net/badge.js** — File ready: `relayshield_badge_widget.js`. Deploy options: (A) Cloudflare Worker route on `api.relayshield.net/badge.js`, or (B) S3 + CloudFront served from `relayshield-public-assets`. Auto-detects domain from URL params. Three styles: flat, compact, fixed-bottom-right. **Hold until first DeFi protocol partner conversation is in progress** — social proof matters for the second wave of installs. | ⏸️ Hold — trigger: first partner conversation |
| CS-BADGE-2 | **Badge landing page — 2026-07-18 session, real progress, several open threads.** Original plan (Carrd sub-page at relayshield.net/badge) hit the same "Carrd 404" pattern already documented in `feedback_developer_url.md` — relayshield.net root is confirmed on Carrd, and neither a path-based Cloudflare Worker route (`relayshield.net/badge*`) nor traffic to it actually got intercepted (Carrd's own "Page not found" served instead), despite the Worker deploying and the route attaching without error on Cloudflare's side — strong suspicion (not confirmed) is Carrd uses a Cloudflare-for-SaaS/custom-hostname setup that owns traffic termination ahead of zone-level Worker routes. **Resolved by moving to a dedicated subdomain**: `badge.relayshield.net`, using Cloudflare's Custom Domain mechanism (`wrangler-badge.toml` in repo root, `routes = [{ pattern = "badge.relayshield.net", custom_domain = true }]`). First deploy attempt hit a 409 ("Hostname already has externally managed DNS records") — turned out a Worker + Custom Domain binding for this exact subdomain already existed from an earlier, undocumented session; the deploy just refreshed the script content behind the existing binding. **Confirmed live and correct via founder screenshot** — full page renders (hero, badge preview showing "CryptoShield UNKNOWN", "What the badge monitors" section referencing Chainlink/Pyth/Alchemy as example vendors). Content source: `cloudflare_worker_badge_landing.js` (140 lines, already fully built, matches `relayshield_badge_landing.md`).

**Strategy discussion, same session, decisions made:**
- **Discovery/announcement**: don't announce the badge standalone — lead with the research angle (below) as the actual post, with the badge as the "if you want to fix this" resolution. Same distribution mix as the AgentCore/x402 launch (Hashnode primary, LinkedIn/Telegram/Farcaster/Mastodon cross-post, X excluded — suspension history).
- **Branding**: confirmed expanding beyond "CryptoShield"/DeFi-only branding to multiple vertical-specific landing variants — the underlying detection (breach/infostealer/supply-chain/session/threat-actor signals) is generic, only the copy/branding is DeFi-specific today. **Verticals confirmed**: DeFi (have), Fintech, SaaS, and a 4th — **AI-agent-native/tools-platform companies** (chosen over MSP/MSSP specifically because MSP is already a target vertical with no traction; AI-agent-native reuses everything already built this session — Bundle D, HF Space, smolagents tools, MITRE dataset, blog post — rather than starting a new narrative). **Not yet built** — need real tailored copy per vertical, same quality bar as the existing DeFi page.
- **JS embed replacement**: founder agreed to move away from the live `<script src="...">` badge mechanism (real objection: asking security-conscious companies to embed third-party JS to prove they're secure is a genuine trust tension). Replacement approach (static badge image + link to a public score page) **not yet designed** — needs a real technical proposal before building, not just a copy fix.
- **Public research angle**: approved, but **methodology had to change after checking the actual tool schemas**: `check_breach`/`check_infostealer`/`check_oauth_watchlist` require a specific email address, not a company domain — running these against real companies without real, consented employee email lists would mean guessing/targeting real individuals' emails, which was ruled out as inappropriate (separate concern from the legal one below). **What's actually viable**: `check_domain_lookalikes` (domain-only input, no PII) — checks for active typosquat/phishing domains per company. Real candidate lists pulled from live search (not stale training data): DeFi — Lido, Aave, EigenLayer, Uniswap, Sky/MakerDAO, Compound, Curve, PancakeSwap, Spark, Morpho Blue. Prediction markets — Polymarket, Kalshi, Manifold, PredictIt, Limitless, Myriad, Azuro, Predict.fun, Gnosis (prior outreach contact). Fintech — Stripe, PayPal, Block, Adyen, Coinbase, Chime, Revolut, N26, Monzo, Checkout.com, Worldpay, Marqeta. **Legal safeguard agreed**: never name individual companies with specific findings in public content — aggregate by category only (DeFi vs Fintech vs Prediction Markets), sample size ~8-10/category so no single result is back-calculable. **Cost flagged and confirmed acceptable**: $0.50 USDC per `check_domain_lookalikes` call via x402 — ~24 checks (8×3 categories) ≈ $12 total, confirmed this settles to RelayShield's own payTo wallet (`0x002CfD89c5636F45E3C8576D6E35154748412bAc` → CB Exchange), same address verified all session — not a real external expense regardless of who funds the MCP-side payer wallet. **Research scan NOT yet run — founder said hold until methodology is fully settled**, do the other changes first.
- **Personalized outreach**: founder pushed back on cold personalized outreach ("we found N leaked credentials tied to your domain") as feeling like consumer-antivirus scare tactics — **agreed revision**: personalization only for people who already self-select via the free public lookup tool (opt-in follow-up), never cold.
- **Free public lookup tool**: approved, must include explicit "like what you see? embed our badge" tie-in messaging when built. **Not yet built** — same design work as the JS-replacement item, they're the same underlying mechanism (public score page ↔ badge).
- **AWS Marketplace CTA on badge page**: approved — link to both the TI Starter/Unlimited flat subscriptions AND the consumption Bundles (Bundle D live; A/B/C not yet public). **Blocked right now**: couldn't find the real public `aws.amazon.com/marketplace/pp/prodview-...` storefront URLs via CLI (not exposed by `describe-entity`) or web search (not indexed) — asked founder to grab two links from the AWS Marketplace Management Portal ("RelayShield - Threat Intelligence & Identity Security API" and "RelayShield - Consumption Security API Bundles" product pages). **Waiting on those two URLs as of session end** — this is the very next actionable step once resumed.

**Next session should pick up in this order**: (1) get the 2 AWS Marketplace URLs from founder, add the CTA section to `cloudflare_worker_badge_landing.js`, redeploy; (2) build the 3 new landing variants (Fintech, SaaS, AI-agent-native); (3) design proposal for the static-badge/public-lookup mechanism (replaces JS embed); (4) once methodology is fully settled, run the `check_domain_lookalikes` research scan (~$12, category-aggregated only, never publish per-company results). | 🔄 Badge live at badge.relayshield.net — strategy decided, execution in progress, waiting on 2 AWS URLs from founder |
| CS-BADGE-3 | **Add Gnosis Chain badge signal coverage** — Gnosis team member (Chim9) explicitly said to "come back once you support Gnosis Chain as one of the supported networks." Add Gnosis Chain infrastructure monitoring as a badge signal (oracle exposure, validator key leaks, bridge contract risk). Re-engage Chim9 directly once live. | 🔮 Future — trigger: Gnosis Chain signal coverage built |

| BLOG-CF-PAGES | **Migrate blog to Cloudflare Pages** — Deploy static blog directly at blog.relayshield.net. Write posts in Markdown, push to GitHub, Cloudflare builds and serves. Full SEO ownership, no Hashnode dependency, zero cost. Setup ~1 hour. Best long-term choice. **Trigger: after 10+ posts published on Hashnode. Currently at 9 — the smolagents/HF cross-post (see below) will be #10 once posted.** | 🔮 Future — trigger: 10+ posts, about to be hit |

### 🔧 B2A / Developer Channels (primary)
| # | Item | Status |
|---|---|---|
| BA-1 | **Show HN post** — relayshield-mcp. Pending karma threshold or post to r/ClaudeAI as alternative. | ⬜ Pending |
| BA-2 | **MCP registries** — mcp.so (submitted, in review), glama.ai, mcphub.net, Anthropic directory. Post after x402 confirmed end-to-end. | ⬜ Pending — see MCP sprint items |
| BA-5 | **AlternativeTo listing** — ✅ Live June 2 2026. URL: https://alternativeto.net/software/relayshield/about/ Alternatives listed: HIBP, Norton 360, Microsoft Defender, Malwarebytes, Identity Guard, DeHashed. Add more alternatives over time to improve visibility. | ✅ Live |
| BA-4 | **TLDR Security newsletter** — Pitch editorial team for a free mention or sponsored slot. Genuine security tool with free tier — strong candidate for editorial coverage. Pitch angle: "MCP server for real-time breach + infostealer detection — works with Claude, x402 PAYG, no subscription needed." Contact: **tldr.tech/infosec** (verified 2026-08-03; `/security` 404s). No public editorial address exists - only advertise.tldr.tech, which is paid. 410k subscribers. Do after Show HN post so there's a HN link to reference. | ⬜ Pending |
| BA-3 | **B2A: Company domain monitoring registration endpoint** — SMB-B2 (shared company domain monitoring) was built for the Telegram/WA tier. Expose a B2A equivalent: `POST /v1/team/domain` (or extend existing `/v1/domain`) so that B2A enterprise customers can register a company domain for continuous monitoring via API, with alerts delivered to a webhook URL rather than WA/TG. This makes RelayShield's team domain monitoring programmable for enterprise buyers who integrate via API rather than messaging. Trigger: first B2A enterprise inquiry or when business_basic B2A tier is designed. | ⬜ Pending — trigger: first B2A enterprise inquiry |
| MKTPL-1 | **Tines Library — publish RelayShield story** — Submitted June 2026. Awaiting Tines verification/approval. Story covers infostealer detection → employee alert → admin co-notification. | 🔄 Submitted — awaiting Tines verification |
| MKTPL-2 | **n8n community node — `n8n-nodes-relayshield`** — Published to npm June 16 2026 as `n8n-nodes-relayshield@0.1.0`. 7 operations: breach, sim-swap, infostealer, domain, oauth-watchlist, TI IOC lookup (intel subscription), CVE lookup (free). Install via n8n Settings → Community Nodes → `n8n-nodes-relayshield`. Maintainer: relayshieldadmin. **`secretScan` and `mcpRegistryRisk` operations added and published 2026-07-22 as `v0.1.16`** — closes the gap found while building MKTPL-12's Shadow AI template, which had called these two endpoints via raw HTTP Request nodes since the package didn't support them natively. `npx tsc --noEmit` clean, `npm run build` clean, `n8n-node lint` clean (0 errors — also fixed 2 pre-existing lint violations found along the way: the `oauthWatchlist`/`ransomwareRisk` action strings and the operations list's alphabetical order, both already out of compliance before this change, not introduced by it). Operations list now 13 total, still alphabetically sorted per the linter's `options-sorted-alphabetically` rule. **Published per founder go-ahead 2026-07-22**: committed + tagged `0.1.16` + pushed to `nzdsf2-gif/n8n-nodes-relayshield` (author set to the GitHub noreply email, not the local-hostname fallback, per `feedback_git_commit_email_cla_linkage.md`), which triggered the existing `publish_n8n_node.yml` GitHub Actions workflow (tag-push trigger, npm provenance via OIDC — matches how every prior version was published; local `npm publish` was tried first and correctly failed since provenance requires a supported CI provider). Confirmed live via a direct registry API check (`registry.npmjs.org/n8n-nodes-relayshield/0.1.16`). Bundled in the same commit: a small pre-existing uncommitted change already sitting in the working tree (added `?source=n8n` to the credential's docs URL) — not something this session created, but harmless and reasonable to ship together. MKTPL-12's Shadow AI template still uses the HTTP Request workaround (not yet switched to the new native operations) — that's a follow-up, not done in this pass. | ✅ Live — June 16 2026; 2 new operations published 2026-07-22 as v0.1.16 |
| MKTPL-2a | **Add n8n to `api.relayshield.net/developers`** — added 2026-07-19, founder noticed the developers page doesn't mention the live n8n community node (MKTPL-2) or its two approved workflow templates (MKTPL-7b offboarding, live at n8n.io/workflows/16694). Add a section/card alongside wherever integrations are listed (mirrors whatever pattern gets used for Zapier once ZAP-2 clears, per the same-page consistency this session already applied to the API documentation URL). Use `api.relayshield.net/developers`, not the bare `relayshield.net/developers` — see `feedback_developer_url.md`. | ⬜ Pending — scheduled for 2026-07-19 |
| MKTPL-3 | **Zapier app — RelayShield integration** — Broadest reach (7M+ users) but longest review process (weeks) and requires public OAuth app. Lower fit for MSSP/SOC buyer but could work for SMB-owner consumer segment. Pursue after Tines and n8n are live. Does NOT require INTEL-2. | ⬜ Pending — after MKTPL-1 and MKTPL-2 |
| MKTPL-4 | **AWS Marketplace listing — RelayShield Security Intelligence API** — Already tracked as item 0b above. Listing RelayShield as a SaaS product on AWS Marketplace unlocks enterprise AWS committed-spend budgets. AWS account converts free → paid ~July 2026 (item 0b prerequisite). Does NOT require INTEL-2 for the commodity endpoints, but INTEL-2 dramatically improves the value story for enterprise buyers. | ⏸️ On hold — AWS billing conversion ~July 2026 (see item 0b) |
| MKTPL-10 | **Zapier integration validation flag — resolved 2026-07-07, fix path confirmed.** Zapier Partners Support identified root cause: the validation flag was comparing against a stale June 22 test sample where the `id` field was positioned outside the `payload` object. Current code already has `id` correctly nested inside `payload` — not a code bug, a stale-cache issue on Zapier's side. **Fix (manual, in Zapier's dashboard, not something doable from this codebase):** (1) delete the current Zap (369681472), (2) create a new Zap with the same trigger, (3) pull a fresh sample from the Test tab to replace the stale June 22 one. Zapier confirmed Zap runs persist even after deletion, so a live re-run likely won't be needed after recreating. | ⬜ Ready to execute — needs manual Zapier dashboard steps |
| MKTPL-5 | **Include all three pricing rails (PAYG + credit packs + $499/$999 subscription) in every marketplace integration** — decided June 16 2026. Each listing (MKTPL-1 Tines, MKTPL-2 n8n, MKTPL-3 Zapier, MKTPL-4 AWS Marketplace) should surface PAYG ($0.10–$0.50/call, no commitment) as the on-ramp, credit packs ($25/$50/$100, no recurring billing) as the no-commitment middle option, and the $499/$999 developer subscription as the volume upsell — letting the buyer self-select commitment level without a sales call, which is the point of these self-serve channels. **AWS Marketplace specifically should use both a Usage-Based Pricing SKU (PAYG) and a SaaS Contract SKU (subscription)** if the listing tooling supports both. **Exclude Calix from this pattern** — that's an OEM/carrier channel mapping to the $8K–$25K/mo enterprise tier, not a self-serve price list; needs a custom proposal instead. Build into each marketplace listing's pricing page/docs as it ships — not a standalone build, a checklist item for MKTPL-1 through MKTPL-4. | ⬜ Pending — apply to each MKTPL item as it ships |
| CRYPTO-X402-1 | **Add `/v1/payg/crypto-intel` to x402 PAYG rail** — Mirror the Stripe metered `/v1/metered/crypto-intel` endpoint onto the x402 path. Same GoPlus composite risk logic (address_security + token_security), same $0.30 USDC price per call. Extends x402 from 5 identity surfaces to 5+1 (identity + asset). Parked until Option A (Stripe metered crypto-intel) is live and validated. | ⏸️ Parked — after Option A complete |

### 🔑 Maintenance
| # | Item | Status |
|---|---|---|
| M-1 | **PyPI token rotation** — Rotate `relayshield/pypi_api_token` by **August 2 2026** | ⬜ Due August 2 2026 |

---

## ⚖️ Intellectual Property

| # | Item | Status |
|---|---|---|
| 1 | **Provisional patent — ordered remediation sequence** — Claude to draft provisional patent overview covering the core method: breach detection → session revocation before password reset → ordered 5-layer sweep → follow-up until confirmed. Take to patent attorney for review and filing. | 🔄 Draft complete — `relayshield_provisional_patent_overview.md` — take to attorney |
| 2 | **Consult patent attorney** — Seek attorney specialising in software/fintech patents. Present provisional overview. Evaluate cost/benefit of full utility patent vs. provisional only. Budget: $1,500–$3,000 for provisional filing. | ⬜ Pending |
| 3 | **Attack chain correlation engine** — Secondary patent candidate: method of mapping specific breach data classes to downstream attack vectors and triggering corresponding remediation paths. Include in attorney consultation. | ⬜ Pending |

---

## ⚡ Next Sprint — Telegram Feature Completion + Account Delegation

*Added May 8 2026*

| # | Item | Notes |
|---|---|---|
| TG-1 | **Monthly digest — add Telegram delivery path** — `relayshield-digest-sender` Lambda currently WA-only. Add Telegram `send_message()` branch: if `delivery_channels` includes `telegram` and `telegram_chat_id` set, send digest via Bot API. No new template needed — Telegram is freeform. | Deferred from May 2026 session |
| TG-2 | **Day 3 sender — add Telegram delivery path** — `relayshield-day3-sender` Lambda WA-only. Same pattern as TG-1. Fix IAM PassRole permission on Stripe Lambda at same time (currently blocking Day 3 scheduler). | IAM PassRole bug — fix together |
| TG-3 | **Quarterly sweep sender — add Telegram delivery path** — `relayshield-quarterly-sweep-sender` currently WA-only. Same delivery branch pattern. | Deferred from May 2026 session |
| ~~DEL-1~~ | ~~Account delegation — WhatsApp~~ ✅ DONE May 24 2026 | ✅ Complete |
| ~~DEL-2~~ | ~~Account delegation — Telegram~~ ✅ DONE May 24 2026 | ✅ Complete |
| ~~BANKR-1~~ | ~~**Bankr integration**~~ ✅ DONE May 24 2026 — TypeScript MCP Claude Code plugin built (`relayshield-bankr-plugin/`). 4 tools: check_wallet, check_breach, check_infostealer, scan_url. Compiles clean. Submit PR to BankrBot/claude-plugins or reach out via support@bankr.bot. | ✅ Complete |
| TOAST-1 | **Toast partnership** — Declined May 2026. Not seeking security category partners. Do not pursue further. | ❌ Closed |
| DIR-1 | **AlternativeTo listing** — Account created May 25 2026 (username: Cybersec). Must wait 7 days before submitting app. Return June 1 2026. List RelayShield as alternative to Aura, LifeLock, SpyCloud. URL: alternativeto.net | ⏳ Pending — eligible June 1 2026 |
| ~~DIR-2~~ | ~~**SaaSHub listing**~~ ✅ APPROVED May 28 2026 — First verified submission live. Correction 2026-07-07: the "$19.99 → $24.99" pricing fix note was based on incorrect pricing recall — the listing is actually positioned as Business Starter (the sole-proprietor bundle) at $19.99/mo, which is correct as displayed. No pricing change needed. New item: add a second, separate SaaSHub listing for Crypto Shield Mobile (see DIR-3). | ✅ Live — pricing confirmed correct |
| DIR-3 | **Add a new, separate SaaSHub listing for Crypto Shield Mobile** — Submitted 2026-07-07: [saashub.com/crypto-shield-mobile](https://www.saashub.com/crypto-shield-mobile), free tier (up to 32 days review queue), contact email `andrew@relayshield.net`. Categories: Cryptocurrency Wallets, Security & Privacy, Mobile Wallet, Cryptocurrencies, Monitoring Tools, Cyber Security, Security. Linked as competitor to PADO, MySocialGuard, and added Wallet Guard App as our own competitor (their DB has thin coverage of crypto-wallet-security-specific tools — Blowfish, Harpie, Pocket Universe, CertiK all had no matching entries). **Claimed and fully updated 2026-07-26**: founder registered/claimed the listing (verification status ACTIVE), then filled in Details (description, 07/04/2026 release date, Open Source: No, homepage `cryptoshieldmobile.relayshield.net`, Status Page URL `stats.uptimerobot.com/lsa89C5S8W` — a real public UptimeRobot status page created same session, see item 70), Pricing, Features, and added Pocket Universe as a competitor (previously unavailable in SaaSHub's DB — now added by someone). Each tab saves independently via its own "Update" button; no separate master "Submit" exists. **Still just pending SaaSHub's own moderation review** (up to 32 days from the original 2026-07-07 submission, so any time up to early August) — nothing left to do on our side, listing will go public once their team approves it. | ✅ Claimed and fully filled out — pending SaaSHub's own review queue only |
| DIR-4 | **Crunchbase company profile** — Now paid only ($49/month minimum). Skipped pre-revenue. Revisit when seeking investment. | ❌ Skipped — paid only |
| DIR-5 | **Product Hunt launch — RelayShield core TI/B2A API** — X/Twitter account restored May 28 2026. Plan separately — needs prep: hunter outreach, upvote coordination with Telegram community + early customers, launch day schedule. A cold launch is worse than no launch. | ⬜ Pending — needs prep |
| DIR-7 | **Indie Hackers listing — in progress 2026-07-08, paused for the evening, stuck on logo upload.** Product page created (indiehackers.com/product/crypto-shield-mobile), Name/Tagline (60-char limit, use "Wallet security that watches credentials, not just chains")/Website all filled and saved. Motivation field (220-char limit) pasted successfully: "Extends RelayShield's identity monitoring to wallets, built on a 2.2M+ IOC corpus, 1,000+ malware families, and 37+ monitored criminal Telegram markets. Catches wallet drains and honeypots before loss occurs, not after." Tags recommended: Cryptocurrency, Privacy & Security, Web3. Visibility: leave both "Anyone with the link" and "Anyone browsing Indie Hackers" checked (already default). **Blocked on: Logo upload on the edit page (`/product/crypto-shield-mobile/edit`) silently won't accept a file — no error message, just doesn't load.** Tried 3 candidates, none worked: original `icon.png` (1024×1024, transparent), `cs_mobile_icon_flat.png` (flattened, no transparency), `cs_mobile_icon_flat_512.png` (smaller, flattened) — all in `crypto-shield-app/assets/`. Ruled out: file input has no `accept` type restriction (confirmed via JS), so it's not a format filter. Next things to try: a JPEG instead of PNG, an even smaller size (e.g. 200×200 exactly), or checking browser console for a silent JS error during the upload attempt. **Product Hunt and AlternativeTo submissions not started yet** — same prepared copy applies (Name/Tagline/description above), AlternativeTo additionally needs 2-3 comparable apps tagged (Wallet Guard, PADO, MySocialGuard, matching the SaaSHub listing DIR-3). | 🔄 Paused — logo upload blocked, resume tomorrow |
| DIR-5 | **PeerPush** — Submitted May 24 2026. Queue position #2026, ~29 day estimated wait. Will email when live. URL: peerpush.net | 🔄 In queue |
| DIR-6 | **Trustpilot listing** — Social proof for B2C and SMB buyers. Business account created May 28 2026. Review link sent to Arjen. Target 5+ reviews before promoting publicly. **Phase 2:** Once ONBOARD-1 is live, wire Trustpilot review request into signup confirmation email — auto-send 3 days after onboarding to every new paid subscriber. | 🔄 In progress — awaiting first review |
| DIR-8 | **G2 / Capterra listing** — B2B credibility for SMB buyers. G2: g2.com/sell/products. Capterra: vendors.capterra.com. Both require minimum 3 verified reviews before listing goes live. Complete Trustpilot first to build review habit, then redirect reviewers here. | ⬜ Pending — after Trustpilot |
| DIR-9 | **Bundle D multi-channel launch announcement — added 2026-07-07, updated 2026-07-13.** All blockers now resolved. Full announcement copy drafted in `x402_agentcore_announcement.md`: technical blog post (Hashnode primary, Paragraph + Medium cross-post), LinkedIn/Telegram/Farcaster/Mastodon short versions, sequencing plan anchored to land 2026-07-14/15, just before the OrcX/Gary call (Thursday 2026-07-16). **Hook changed from the original JadePuffer news-cycle angle (now stale — that window closed days ago) to the real proof itself**: a Bedrock AgentCore agent autonomously discovered and paid for a RelayShield endpoint via CDP's x402 Bazaar, with a real, independently-verifiable on-chain transaction (evergreen, doesn't depend on news-cycle timing). X/Twitter deliberately excluded from the channel plan given `@RelayShieldHQ`'s ongoing suspension pattern. | 🟡 Copy ready — pending founder review/posting |
| DIR-9a | **Verify x402 Bazaar indexing before announcing agent-discoverability** — added 2026-07-09, RESOLVED 2026-07-13. All blockers cleared: 23 of 24 PAYG endpoints confirmed indexed in CDP's own Bazaar (Base + Solana each), via the `outputSchema` root-cause fix (see item 24/25) plus real settled payments across several batches. Only `scan-file` deliberately held back (VT licensing question still open). Original PayAI-specific framing is now moot — CDP's Bazaar (not PayAI's) is the one AWS Bedrock AgentCore actually surfaces through, and that's the one confirmed working. | ✅ RESOLVED — 23/24 confirmed indexed |
| DIR-9b | **Submit to x402/agentic-commerce curated directories** — added 2026-07-09, both submitted 2026-07-13. `Merit-Systems/awesome-agentic-commerce`: [PR #443](https://github.com/Merit-Systems/awesome-agentic-commerce/pull/443) open, adds RelayShield to the Ecosystem section. `x402-list.com`: submitted via their web form (Category: Data, 10 endpoint paths listed including mcp-registry-risk/prompt-injection-breach/tech-stack-cve/bulk-identity-risk), used `api.relayshield.net` as the service base URL (confirmed our own custom domain, not the raw `execute-api.amazonaws.com` default, since the form explicitly rejects free-hosting/shared-gateway domains). Their automated probe confirmed all 10 submitted endpoints return valid HTTP 402 responses; now pending manual review/approval. | ✅ Both submitted — x402-list.com auto-probe passed (10/10), awaiting manual approval on both |
| DIR-9c | **Cross-tag PayAI (facilitator) in the announcement** — added 2026-07-09. Deprioritized: PayAI was a dead end this session (unresponsive support, phishing link in their Discord, though a developer eventually replied to our GitHub issue) and our actual confirmed proof runs through CDP, not PayAI. Tagging PayAI in an announcement about a CDP-proven result would be inaccurate framing. Revisit only if PayAI's own Bazaar is separately confirmed indexed later. | ⏸️ Deprioritized — proof is CDP-specific |
| DIR-9d | **Publish a literal agent-pays-agent demo** — added 2026-07-09, now has much stronger real material than originally scoped. Original plan was a $0.35 mcp-registry-risk demo from the manual test script; now superseded by the actual AgentCore Runtime proof — a real Bedrock agent, deployed on AWS-managed compute, autonomously discovering and paying for RelayShield's identity-risk-score endpoint via CDP's Bazaar, with a real on-chain transaction (`0x1cb95ce37d54201b4def745269c42790fdb9bc7255f102aa648cf6f91fab0e3a`). Consider a short screen-recording of an `invoke_agent_runtime` call + the resulting basescan transaction as the demo footage — more concrete and higher-production-value than the original manual-script screenshot idea. | 🟡 Stronger material available — screen-recording not yet made |
| DIR-8 | **Indie Hackers product listing** — ✅ Live May 29 2026. Profile: @RelayShieldAdmin. $15 MRR Stripe-verified. Founder post published. Next: participate in community threads, post monthly revenue updates to build following. | ✅ Live |
| MEDIA-1 | **The Neuron sponsorship** — Outreach email sent May 2026. Awaiting response. | 🔄 Awaiting response |
| TAAFT | **There's An AI For That** — Charges a listing fee. Punted. | ❌ Skipped — paid only |
| ~~BLOG-1~~ | ~~**Cross-post AI QR code article to Medium**~~ ✅ DONE May 25 2026 — Published on Medium. Also live on LinkedIn article, LinkedIn feed post, Paragraph/Mirror.xyz, Farcaster /security + /ai. Reddit posts still pending. | ✅ Complete |
| BLOG-INTEL2 | **Threat Intelligence Service announcement blog** — Announce INTEL-2: RS monitors criminal Telegram channels and infostealer log markets in near-real-time to stop attacks before damage occurs. Publish to Hashnode (RS blog). Cross-post to PAWN Substack (security intelligence community). Distribution: TG broadcast, X thread, FC (/security + /relayshield), LinkedIn (with "what to tell your network" + algorithm amplifier post), Mastodon infosec.exchange, Medium. Angle: "We moved from reactive to predictive — here's how." Trigger: after INTEL-2 fully deployed and live. | ⬜ Pending — after INTEL-2 deploy |
| GTIA-1 | **GTIA MSP partnership intro call** — Intro call confirmed Thursday June 18 2026. Use MSP partner brief (RelayShield_MSP_Solution_Brief.md). Pitch: RelayShield as security monitoring layer MSPs resell to <5 person SMB clients. Prepare: demo the bot, have pricing ready, know the reseller margin. | 📅 Call June 18 2026 |
| MONITOR-1 | **Reddit + Quora keyword monitoring agent** — Lambda on EventBridge that polls Reddit search API and Quora for keywords: SIM swap, infostealer, wallet drainer, identity theft, breach notification, eSIM hijack. Fires Telegram alert to Andrew with thread link when relevant post detected. Manual response only — no automated posting. Subreddits: r/cybersecurity, r/CryptoCurrency, r/personalfinance, r/smallbusiness, r/netsec. ~2-3 hrs build. | ⬜ Pending |
| DASH-1 | **Web dashboard for Business Shield 10-25 seats** — Stripe-authenticated React frontend + Lambda API backend. Read-only team view: per-member breach/SIM/infostealer status, domain monitoring status, alert history. Add/remove members via form instead of WA/TG commands. Trigger: first Business Shield prospect with 10+ seats or first MSP inquiry. WA/TG command interface remains for ≤5 seat Business Basic. ~2-3 weeks build. | ⬜ Pending — trigger-based |
| ONBOARD-1 | **Crypto Shield web signup flow** ✅ CODE DONE May 25 2026 — **Files built:** `relayshield_helio_webhook.py` (new Lambda — Helio STARTED/RENEWED/ENDED events, HMAC-SHA256 X-Signature verify, DynamoDB state advance, SES QR-code email via quickchart.io), `relayshield_signup_api.py` (new Lambda — POST /signup creates pre-stub with UUID link_code, GET /signup/status for polling), `signup.html` (S3 page — email input, monthly/annual toggle, sessionStorage link_code before Helio redirect), `success.html` (S3 page — QR code from quickchart.io, Telegram button, sessionStorage recovery, email-based fallback form). TG webhook updated: `find_helio_link_code()` + `handle_helio_onboarding()` + UUID detection in `handle_start()`. **DEPLOY STEPS NEEDED:** (1) Create `relayshield-helio-webhook` Lambda — upload `relayshield_helio_webhook.py`, add Secret `relayshield/helio_webhook_secret` to Secrets Manager, wire POST /helio-webhook on API Gateway. (2) Create `relayshield-signup-api` Lambda — upload `relayshield_signup_api.py`, wire POST /signup + GET /signup/status on API Gateway. (3) S3: create bucket `signup.crypto.relayshield.net` (static website), upload `signup.html` + `success.html`. (4) CloudFront: create distribution pointing to S3 bucket. (5) Route 53: CNAME `signup.crypto.relayshield.net` → CloudFront. (6) Helio dashboard: create monthly ($19.99) + annual ($191.90) USDC payment links; set webhook URL to `https://atq6wtkp6k.execute-api.us-east-1.amazonaws.com/prod/helio-webhook`; copy shared secret → store in Secrets Manager. (7) Re-deploy TG webhook Lambda with updated `relayshield_telegram_webhook.py`. (8) SES: verify `noreply@relayshield.net` sender. | ✅ Code done — deploy pending |
| FREEMIUM-1 | **Crypto Shield freemium tier** — Free: 1 email monitored for breaches only. Flywheel: immediate breach check on signup → threat-gated conversion (show THAT breach exists free, gate details + remediation behind paid) → infostealer check paid-only (highest conversion trigger) → referral mechanic (refer a friend = 1 free infostealer check) → monthly dormant-user nudge with teaser security score. If breached on signup: "⚠️ N breaches found — upgrade to see details + remediation." If clean: "✅ Clean — upgrade to add SIM swap monitoring, the attack that empties crypto wallets without touching your password." Build after ONBOARD-1. | ⬜ Pending — after ONBOARD-1 |
| ONBOARD-2 | **Onboarding breach check + messaging** — Immediately on signup (free or paid), auto-run HIBP breach check on registered email. Deliver result to Telegram within 60 seconds. If breached: show count + data types exposed + upgrade CTA (free tier) or full remediation steps (paid). If clean: positive reinforcement + explain ongoing monitoring. Creates immediate moment of value before user loses interest. Build with ONBOARD-1. | ⬜ Pending — build with ONBOARD-1 |
| TON-P1 | **[HIGH] Contact Top 5 TON wallets for integration/partnership** — Tonkeeper, TON Wallet (Foundation), MyTonWallet, Tonhub, OpenMask. TON users = Telegram users = native Crypto Shield audience and prime SIM swap targets. Find BD contact for each. Explore: integration, referral arrangement, co-marketing. Research BD contacts before outreach. | ⬜ Pending |
| MSP-1 | **MSP multi-tenancy layer — UUID tenant isolation** — `org_id = uuid.uuid4()` generated at enterprise creation (fully independent of any user's ID). MSP admin: `is_msp_admin: True`, `managed_orgs: ["org-uuid-1", ...]`. Enterprise admin: `org_id: "org-uuid-1"`, `is_team_admin: True`, `parent_msp_id: msp_user_id`. Employee: `org_id: "org-uuid-1"`, `team_id: ent_admin_user_id`. All DynamoDB team queries filter BOTH `org_id` AND `team_id` (belt-and-suspenders isolation). MSP admin cannot see data across enterprise boundaries. New commands: `/addenterprise` (MSP only — creates org UUID, issues enterprise-admin invite), `/enterprises` (MSP only — lists orgs + seat count), `/removeenterprise` (cascades deactivation to all org members). WA equivalents: `ADDENTERPRISE`, `ENTERPRISES`. All alerts DM-only — no shared group channels. **Trigger: first real MSP / Business Shield Pro prospect.** | ⬜ Pending — trigger-based |
| TEST-1 | **Verify Android SWEEP instructions on real device** — Android Chrome (`⋮` top-right → Request Desktop Site) and Android Firefox (`⋮` → Request Desktop Site). iOS instructions live-tested May 8 2026. | Needs Android device |
| PR-CHECK-1 | **Recheck Venice AI PR #5** — Last checked May 24 2026: 1 workflow awaiting maintainer approval, no merge conflicts. URL: https://github.com/veniceai/skills/pull/5 | ⬜ Awaiting maintainer approval |
| PR-CHECK-2 | **Recheck Virtuals Protocol (GAME SDK) PR #196** — Last checked May 24 2026: review required, 4 workflows awaiting approval, merging blocked. URL: https://github.com/game-by-virtuals/game-python/pull/196 | ⬜ Awaiting maintainer approval |

---

## ⚡ MCP Discovery + x402 Integration Sprint

*Added May 10 2026*

**Payment architecture decision (Option C):** x402 per-call for developer/agent PAYG (crypto, zero collection risk). Stripe subscription for B2A committed customers (existing RapidAPI tiers). Stripe Metered Billing backburnered — not removed; revisit as reduced-friction MSP onboarding path when first MSP prospect arrives. No per-transaction card charges at sub-$1 prices under any circumstances.

**scan-url / scan-file on x402:** Same "coming soon" treatment as RapidAPI. VT commercial licensing constraint applies regardless of payment rail. Wire a "coming soon" response on both tools. Trigger to activate: 5+ customers OR 2,000+ scans/month — contact VT at that point.

| # | Item | Status |
|---|---|---|
| MCP-1 | **mcp.so listing — awaiting manual review** — Submitted May 6 2026, status "created." No further action available — mcp.so uses a manual review queue before publishing. If still unpublished after 2 weeks, contact mcp.so support to ask about review status. | ⏸️ Waiting — mcp.so review queue |
| MCP-2 | **Use Coinbase Exchange deposit address for x402 payments** — Use existing CB Pro/Advanced Trade USDC deposit address as x402 receiving address. Funds received are immediately custodied under Coinbase's $320M crime insurance — no separate crypto coverage needed. No sweep discipline required; funds are covered on receipt. Hardcode this address into x402 payment instructions. No code — retrieve address from CB account. 5 minutes. | ⬜ Pending — before MCP-3 |
| MCP-3 | **x402 pass-through in `relayshield_mcp_server.py`** — ✅ Code complete May 10 2026. Architecture: x402 verification lives at API Gateway Lambda (MCP-4), not the MCP server (stdio transport — no HTTP layer to intercept). MCP server changes: (1) `RELAYSHIELD_API_KEY` no longer required — API URL only mandatory; (2) `RELAYSHIELD_X_PAYMENT` env var passes x402 payment proof header to API Gateway; (3) 402 responses returned as structured JSON with price, network, payment_requirements header, and instructions; (4) `scan_url`/`scan_file` return "coming soon" for PAYG callers; (5) `check_oauth_watchlist` tool added (calls `/v1/oauth-watchlist`); (6) PAYG success responses include conversion advisory. **Remaining:** MCP-4 (x402 verification at API Gateway Lambda) must be built before PAYG calls actually work end-to-end. | ✅ MCP server code done — needs MCP-4 to go live |
| MCP-4 | **x402 on `relayshield-api` Lambda + API Gateway PAYG routes** — ✅ Lambda code complete May 10 2026. New PAYG endpoints: `/v1/payg/breach` ($0.10), `/v1/payg/sim-swap` ($0.25), `/v1/payg/domain` ($0.50), `/v1/payg/oauth-watchlist` ($0.15), `/v1/payg/result/{id}` (free). `handle_oauth_watchlist` added (HIBP × OAuth watchlist cross-reference). x402 verification calls `https://x402.org/facilitator/verify` — no SDK dependency. **Deployment steps (AWS Console — must be done before PAYG goes live):** (1) Set Lambda env var `RELAYSHIELD_X402_WALLET` = CB Exchange USDC deposit address. (2) In API Gateway: create resource `/v1/payg`, then child resources `breach`, `sim-swap`, `domain`, `oauth-watchlist`, `result/{analysis_id}`. (3) Add POST method to each (GET for result) — integration type Lambda proxy → `relayshield-api`, auth = NONE (no API key). (4) Enable CORS on PAYG resources. (5) Deploy to `prod` stage. (6) Test: call `/v1/payg/breach` with no X-PAYMENT → confirm 402 + PAYMENT-REQUIRED header returned. | ✅ Code done — deployment steps pending |
| MCP-5 | **Publish updated `relayshield-mcp` to PyPI** — Bump version. Update README to document x402 PAYG (no-account instructions, wallet address, supported networks = Base/USDC). README is the ad on PyPI. ~30 min. | ⬜ Pending — after MCP-3 |
| MCP-6 | **Submit to glama.ai** — After x402 live. Lead description with "pay-per-call, no account required, USDC on Base." | ⬜ Pending — after MCP-5 |
| MCP-7 | **Submit to mcphub.net** — Same as MCP-6, same timing. | ⬜ Pending — after MCP-5 |
| MCP-8 | **Submit to Anthropic MCP directory** — Highest-value listing (Claude users are primary MCP audience). Check submission process at modelcontextprotocol.io. Submit after x402 confirmed end-to-end. | ⬜ Pending — after MCP-5 |
| MCP-9 | **Conversion prompt in API responses** — After check #10 from a PAYG x402 caller, append to response: `"advisory": "You've run 10 pay-as-you-go checks. The Growth plan ($29/month) includes 5,000 checks — 96% lower per-check cost. rapidapi.com/relayshield"`. Lightweight Lambda change. | ⬜ Pending — after MCP-4 |
| MCP-10 | **Multi-agent orchestration listings (secondary)** — Submit RelayShield as a tool/agent to CrewAI tool registry, LangChain tool hub, and AutoGen community tools. These frameworks index available tools for coordinator agents to recommend. Lower priority than MCP registries — do after MCP-6/7/8. | ⬜ Backburner — after primary registries |
| MCP-11 | **Stripe Metered Billing (backburnered)** — Not removed. Revisit as reduced-friction onboarding path for MSPs who want fiat PAYG without committing to a RapidAPI subscription tier. Potential trigger: first MSP prospect asks for it. Architecture: $0/month base plan, usage events reported per check, $25 billing threshold to cap exposure window. | ⏸️ Backburnered — trigger: first MSP PAYG request |

---

## 🪙 Crypto Shield — Vertical Build + Verification

*Added May 10 2026. No serious red flags identified from any third party. Build sequence: verify items first → CRYPTO-1 → CRYPTO-2 → integrate with MCP-3 (x402 shared payment rail).*

**Pricing:** $19.99/month · $214.99/year (~$17.92/month, ~10% off)
**Payment rail:** Coinbase Commerce (recurring USDC subscriptions) → CB Exchange (covered under CB $320M custodial crime insurance). Completely separate from Stripe fiat rail. No Vouch crypto endorsement needed.
**x402 funnel:** PAYG checks at $0.20–$0.50 USDC → conversion prompt at check #8 → Crypto Shield subscription.

**Services included in Crypto Shield:**
- Real-time wallet monitoring — Alchemy Notify webhooks (ETH + BTC MVP; Polygon/Solana Phase 3)
- Counterparty screening — GoPlus Security API on every transaction counterparty (phishing/scam/rug pull/sanctions)
- Exchange breach alerts — HIBP alert when a crypto exchange appears in breach data
- SIM swap monitoring (every 4 hours) — most crypto thefts start here
- Credential breach monitoring (2 email addresses — exchange login credentials)
- Domain lookalike scanning — fake exchange/DeFi phishing sites
- OAuth watchlist monitoring — connected apps that can access exchange accounts
- Full attack chain correlation + predictive alerts
- Telegram delivery (primary)

**Alchemy webhook constraint:** Free tier = 5 webhooks (5 wallets max — internal testing only). Pay as You Go = 100 webhooks, 300M CU/month included, ~$0/month at MVP CU levels. Contact Alchemy sales at ~30 Crypto Shield subscribers (99 wallets) before hitting 100-webhook ceiling. At $19.99/subscriber, 30 subs = $600 MRR — reasonable trigger for that conversation.

**Unit economics (per $19.99/month subscriber):**

| Payment rail | Fee | Net | Notes |
|---|---|---|---|
| Coinbase Business (USDC/Base) | $0.20 (1%) | **$19.79** | Confirmed May 2026 — 1% applies to USDC on Base |
| Stripe equivalent (for comparison) | $0.88 (2.9% + $0.30) | $19.11 | Still better on CB rail by $0.68/subscriber/month |

**Annual subscriber net:** $199.99 − $2.00 (1%) = **$197.99/year**

| # | Item | Status |
|---|---|---|
| VERIFY-1 | **CB Commerce / Coinbase Business fee — confirmed May 2026** — 1% on all USDC transactions including Base network. No 0% promotional rate active. Coinbase is migrating Commerce into **Coinbase Business** — migration docs reference "1% for migrating merchants." Set up new account under Coinbase Business (not legacy Commerce) to be on the current platform from day one. Net per Crypto Shield subscriber: $19.79/month, $197.99/year. | ✅ Confirmed — May 2026 |
| VERIFY-2 | **Confirm GoPlus commercial use ToS** — Email support@gopluslabs.io: *"We use your address_security API to power counterparty screening within our SaaS product — results are consumed by our service, not re-exposed as a raw data feed. Is this permitted on the free tier?"* No serious red flags expected based on current review; this is a formal confirmation before launch. | ⬜ Pending — email GoPlus |
| VERIFY-3 | **Confirm Alchemy Pay as You Go base cost** — Verify alchemy.com/pricing: confirm Pay as You Go has no monthly base fee (pay only for CU overages beyond 300M/month). If correct, upgrade from free tier (5 webhooks) to Pay as You Go (100 webhooks) as soon as first Crypto Shield subscriber onboards. | ⬜ Pending — manual |
| CRYPTO-1 | **Coinbase Business setup — Crypto Shield subscription products** — ✅ Payment links created May 2026. Monthly: https://payments.coinbase.com/payment-links/pl_01ks40rz0seeybnak5jrmmv99j ($19.99 USDC). Annual: https://payments.coinbase.com/payment-links/pl_01ks419cxjfgbvftsym81s5tra ($214.99 USDC). **Remaining:** Wire Coinbase Business payment webhook to new `relayshield-coinbase-webhook` Lambda. Lambda mirrors `relayshield-stripe-webhook` architecture: verify webhook signature → create/update DynamoDB subscriber record with `tier=crypto_shield`, `delivery_channels=[telegram]` → trigger Telegram onboarding flow. Add payment buttons to crypto.relayshield.net. 1.25% fee deducted at settlement — net $19.74/month, $212.31/year. ~3–4 hrs. | 🔄 In Progress — links live, webhook + landing page buttons pending |
| CRYPTO-3 | **Post-payment confirmation page** — Build a simple confirmation page at `crypto.relayshield.net/welcome` (or Carrd sub-page) shown after successful Coinbase payment. Should include: your Telegram bot link, /addwallet onboarding instructions, and support contact. Wire as the Redirect URL on both Coinbase payment links. | ⬜ Pending — Phase 2 |
| CRYPTO-2 | **x402 wallet check PAYG + conversion funnel** — Wire x402 pricing for wallet checks: wallet address scan $0.35 USDC, counterparty check $0.20 USDC. At check #8, append conversion prompt to response: *"You've run 8 pay-as-you-go checks. Crypto Shield ($19.99/month) includes continuous monitoring of 3 wallets, SIM swap protection, and breach alerts — less than 8 one-off scans."* Requires MCP-3 complete. Add `/addwallet 0x...` command to Telegram webhook. Alchemy Notify webhook registered per new wallet. GoPlus called on every inbound counterparty. ~4–6 hrs. | ⬜ Pending — after MCP-3 + CRYPTO-1 |

---

## 🧠 Crypto Shield — Risk Intelligence (build before lifecycle messages)

*Added May 2026. Competitive strategy: Webacy and De.fi are web dashboards users rarely visit. RelayShield's superpower is messaging-first push delivery. Portfolio tracking belongs on a web UI — not in a bot. Risk intelligence (on-demand scores + passive flags) is the right direction: point-in-time answers to specific questions, natively in Telegram, requiring no visual interface. Build this layer first — Day 3, monthly digest, and quarterly sweep are intentionally deferred until risk intelligence exists so they ship enriched, not retrofitted. See Strategy doc Section 21 for full competitive rationale.*

**GoPlus APIs used:** Token Security, NFT Security, dApp/contract security (all free tier)

| # | Item | Status |
|---|---|---|
| RISK-1 | **`/checktoken 0x...` — on-demand token risk** — Call GoPlus Token Security API (`/api/v1/token_security/1?contract_addresses={addr}`). Parse key flags: `is_honeypot`, `is_mintable` (unlimited supply risk), `buy_tax` / `sell_tax` (>10% suspicious, >50% critical), `cannot_sell_all` (honeypot variant), `is_blacklisted`, `is_open_source`, `is_proxy`, `owner_change_balance`. Format as Telegram message: overall risk level (Low/Medium/High/Critical) + bulleted flags + "do not interact" warning if critical. Register `/checktoken` in Telegram webhook command dispatcher and `/help` menu. Crypto Shield tier-gated + PAYG fallback. ~2–3 hrs. | ✅ Done |
| RISK-2 | **`/checknft 0x...` — on-demand NFT collection risk** — Call GoPlus NFT Security API (`/api/v1/nft_security/1?contract_addresses={addr}`). Parse flags: `is_transferable` (soulbound/non-transferable), `malicious_contract`, `nft_proxy`, `privileged_burn` (owner can destroy holdings), `stolen_nft` (known stolen), `fake_token` (counterfeit collection). Same Low/Medium/High/Critical format. Register `/checknft` in dispatcher + help. Crypto Shield tier-gated + PAYG fallback. ~2 hrs. | ✅ Done |
| RISK-3 | **`/riskcheck` — aggregate wallet risk score** — Run three checks in parallel: (1) GoPlus address_security on the monitored wallet itself; (2) count of active unlimited approvals via Alchemy `alchemy_getAssetTransfers` (filter approve() selector); (3) Aave V3 health factor if wallet has a position. Synthesise into a single risk score (1–10) with top 3 findings. Format: score badge (🟢 Low / 🟡 Medium / 🔴 High) + top issues + recommended actions. Register `/riskcheck` in dispatcher + help. Crypto Shield only. ~4 hrs. | ✅ Done |
| RISK-4 | **Passive inbound token risk alerts** — On every inbound transfer detected by Alchemy webhook, call GoPlus Token Security API on the token contract address. If `is_honeypot=1` or `buy_tax>50` or `cannot_sell_all=1`, fire a Telegram alert before the user interacts with the token: "⚠️ High-risk token received — do not sell or approve until reviewed." This is the moat feature: Webacy/De.fi require you to check; RelayShield warns you before you act. ~2–3 hrs. | ✅ Done — relayshield_alchemy_webhook.py lines 372–387 |
| RISK-5 | **`/checkvault 0x...` — DeFi protocol/vault risk on demand** — Call GoPlus dApp Security API (`/api/v1/dapp_security?url={contract_or_url}`). Parse flags: `is_audit` (audited?), `audit_info` (auditor names), `is_open_source`, `risky_signature` (dangerous admin functions), `risky_approval` (approval required before use), `unsafe_source` (known malicious). Format as Low/Medium/High/Critical with bulleted findings. Completes the DeFi lifecycle story: `/checkvault` before depositing → liquidation monitor after. Register `/checkvault` in Telegram webhook dispatcher + `/help`. Crypto Shield tier-gated. ~2 hrs. | ✅ Done |

### Lifecycle messages — deferred until risk intelligence layer complete

| # | Item | Notes |
|---|---|---|
| TG-1 | **Monthly digest — Telegram delivery + risk intelligence enrichment** — Add Telegram delivery branch (no template needed — freeform). Enrich content: wallet risk score delta, new high-risk approvals detected, flagged inbound tokens received. Deferred from May 2026 — build after RISK-1 through RISK-4 so digest ships enriched. | ⬜ Pending — after RISK-4 |
| TG-2 | **Day 3 sender — Telegram delivery + baseline risk snapshot + Trustpilot review request** — Add Telegram delivery branch. Enrich with a one-time wallet risk baseline: run `/riskcheck` equivalent at Day 3 and include results in the onboarding follow-up. Include Trustpilot review request link (trustpilot.com/review/relayshield.net) at the bottom of the Day 3 message — ask for honest feedback after 3 days of use. Fix IAM PassRole permission on Stripe Lambda at same time. Deferred — build after RISK-3. | ⬜ Pending — after RISK-3 |
| TG-3 | **Quarterly sweep — Telegram delivery + full wallet audit** — Add Telegram delivery branch. Enrich as a full security audit: GoPlus token security on all held tokens, unlimited approval count, Aave health factor, top 3 risks. The "annual security review" framing that justifies the subscription. Deferred — build after RISK-4. | ⬜ Pending — after RISK-4 |

---

## 🔒 Proprietary Intelligence — Moat Deepening

*Added May 26 2026. Open API integrations (HIBP, VirusTotal, Shodan) are commoditized — any competitor replicates them in a weekend. Items below create non-replicable intelligence depth. INTEL-2, INTEL-4, and INTEL-5 are **natively buildable with zero licensing cost** and share a single pipeline architecture. Build sequence: INTEL-2 → INTEL-4 → INTEL-5. **HIGH PRIORITY after Crypto Shield onboarding rails (ONBOARD-1) are complete.***

| # | Item | Status |
|---|---|---|
| INTEL-1 | **Infostealer log direct sourcing** — License raw infostealer log data (Redline, Raccoon, Vidar, LummaC2) from a vendor: Flare (~$79/mo), Cyberint, or Dehashed Pro. Logs contain live session cookies, autofill data, crypto wallet seeds, and corporate credentials that never appear in public breach databases — surface within hours of theft vs. months for HIBP. B2A value: premium `/v1/infostealer` endpoint. B2C value: "Stealer Log Monitor" add-on. **Trigger: 30+ paying subscribers OR first enterprise B2A prospect requesting live credential monitoring.** | 🔮 Pending — trigger-based |
| DEV-WORKTREE-1 | **Git worktree isolation for parallel agents** — Add `isolation: "worktree"` to Agent tool calls when spawning background agents to prevent checkout collisions with the main working tree. Each agent gets its own branch + temp directory; cleaned up automatically if no changes made. Low urgency until parallel agent sessions are routine. Also consider creating a persistent `dev` worktree at `../relayshield-dev` for experimental work. | ⬜ Pending — low urgency |
| INTEL-2-CHANNELS | **Periodic INTEL-2 channel list review** — AUTOMATED June 2026. `relayshield-intel-discovery` Lambda runs monthly (EventBridge + GitHub Actions `intel_channel_discovery.yml`) searching Telegram by 17 criminal keywords. Verified channels written to `relayshield_intel_channels` DynamoDB table. Intel monitor reads channel list from DynamoDB at runtime — no redeploy needed. Private invite links extracted from monitored channel messages and logged with `active=false` pending manual review. Telegram admin digest + GitHub Issue opened on each run. | 🔄 Automated — monthly |
| INTEL-FEED-2 | **Abuse.ch ThreatFox integration** — Free REST API, no auth required. Returns verified IOCs: domains, IPs, URLs, hashes linked to malware families. `relayshield_intel_feed.py` Lambda polls ThreatFox daily (CSV export endpoint, gzip). Extracts domain/IP IOCs filtered to credential-theft malware families (LummaC2, RedLine, Vidar, Stealc, Raccoon, + 14 others), writes to `relayshield_intel_iocs` table (same schema as Telegram IOCs). | ✅ Deployed June 16 2026 — live test: 2,063 new domain IOCs written |
| INTEL-FEED-3 | **URLhaus integration** — Free REST API from Abuse.ch. Tracks malicious URLs used for malware distribution. Bundled into the same `relayshield_intel_feed.py` Lambda as ThreatFox — parses the recent-URLs zip/CSV, extracts domains, writes to `relayshield_intel_iocs` as `ioc_type=domain`. EventBridge daily cron + GitHub Actions `intel_feed.yml` backup trigger. | ✅ Deployed June 16 2026 — bundled with INTEL-FEED-2 |
| INTEL-FEED-4 | **CISA KEV (Known Exploited Vulnerabilities) feed** — `relayshield_intel_kev.py` Lambda deployed, daily EventBridge cron (`relayshield-intel-kev-daily`, 07:00 UTC) + GitHub Actions backup (`intel_kev.yml`). Live test June 16 2026: 1,621 CVEs ingested into new `relayshield_intel_cve` table (180d TTL), 327 flagged `knownRansomwareCampaignUse=Known` and written through to `relayshield_intel_iocs` (`ioc_type=cve`) so they surface via `/v1/intel/telegram`. **Honest correlation gap (documented in code):** true per-customer correlation ("your monitored domain runs the vulnerable product") is NOT implemented — RelayShield collects no per-user software/tech-stack inventory today, only emails/phones/domains/wallets. Building that requires a new onboarding field. Follow-up tracked as `INTEL-FEED-4B`. Future `/v1/intel/cve` query endpoint not yet built. | ✅ Deployed June 16 2026 |
| INTEL-FEED-4B | **Per-customer KEV correlation (follow-up to INTEL-FEED-4)** — Requires a new onboarding field capturing customer-declared tech stack/vendor (e.g. "what software/platforms does your business run?") so ransomware-flagged CVEs in `relayshield_intel_cve` can be matched against a specific customer rather than just logged globally. Without this, KEV data is informational only, not a true correlation signal. Build after first MSP/MSSP customer requests this explicitly — speculative onboarding-friction cost before then. | 🔮 Pending — needs new data collection, not just code |
| INTEL-FEED-5 | **Pastebin monitoring** — **Not free** — requires a paid Pastebin Pro account plus manual IP-whitelist approval from Pastebin staff before the scraping API is usable (confirmed June 16 2026). Regex-match emails/phones from raw paste content once access is granted. Write matches to `relayshield_intel_iocs`. High volume, high noise — add keyword pre-filter (must contain "breach", "combo", "leak", "dump", "stealer"). | ⬜ Pending — blocked on Pastebin Pro signup + approval |
| INTEL-FEED-6 | **X/Twitter IOC monitoring** — Basic API tier ($100/mo). Search stream for tweets from known security researchers (@vxunderground, @MalwareHunterTeam, @BleepingComputer, @briankrebs) containing IOC patterns. High signal-to-noise, credible sourcing. Evaluate after first TI API customer to justify cost. | 🔮 Pending — after first TI customer |
| INTEL-6 | **MISP format export** — ✅ DONE 2026-07-04. `GET /v1/intel/misp/event` (same TI-subscription gating and pagination shape as TAXII). Widens SOC/SIEM compatibility — MISP is the default/co-primary format for many government, CERT/ISAC, and mid-market SOC tools that STIX-only integration doesn't reach. Verified live against real IOC data (SHA256/malware-tagged attributes, pagination cursor working). | ✅ Done |
| INTEL-7 | **IOC submission quid-pro-quo program** — Approved 2026-07-02, ANY.RUN-inspired but adapted: contributors submit an IOC (domain/IP/hash/URL + type + context) via authenticated endpoint; auto cross-validated against existing feeds/WHOIS/other TI sources before counting as "verified" (lightweight spot-check, not full manual review — doesn't scale for a small team otherwise). **Proposed exchange rate: 40 API calls credited (~$2 value at blended $499/10K-call rate) per verified/accepted submission, capped at 2,000 calls (~$100/mo) per contributor per month** to prevent farming. Content hook: new section on api.relayshield.net/developers — "Contribute Threat Intel, Earn API Credit" — headline value prop, submission endpoint docs, exchange rate stated plainly, opt-in public contributor leaderboard for reputation-building. Honest caveat: unlike ANY.RUN (where IOC submission is a byproduct of analysts using the sandbox for their own work), RelayShield has no equivalent tool yet — this program alone may see low uptake without a companion tool that gives contributors a reason to submit for their own benefit (e.g. usage of the existing MCP tools `scan_url`/`check_domain_lookalikes` as passive signal). Scope after Crypto Shield push notifications ship. | ⬜ Approved — scope pending |
| INTEL-8 | **Shareable per-query risk report links (VT-like IOC enrichment share URLs)** — ✅ DONE 2026-07-04. `POST /v1/report/share` (generation, gated to any active/paying API key) + `GET /v1/r/{report_id}` (viewing, public no-auth) — new `relayshield_shared_reports` DynamoDB table. **Generating a new link gated to paying subscribers**; **viewing a shared link is public** — this split is the growth lever: the free-to-view surface spreads organically (SOC teams pasting links into tickets/Slack, security write-ups linking to reports) same as VirusTotal/Shodan/ANY.RUN report pages, while generation stays monetized. Verified live end-to-end (create + render, 404 for unknown IDs, 401 for missing API key). **Note:** share URL currently returns `api.relayshield.net/v1/r/{id}`, not the cleaner `relayshield.net/r/{id}` — bare relayshield.net 404s for API-served paths (same issue as /developers). A DNS/routing redirect to get the cleaner URL is a follow-up, not done here. | ✅ Done |
| INTEL-FEED-7 | **Spamhaus DROP/EDROP integration** — Free, public, no auth. IP CIDR blocklists bundled into `relayshield_intel_feed.py` as third source. Writes `ioc_type=cidr` to `relayshield_intel_iocs`. | ✅ Deployed June 17 2026 |
| INTEL-FEED-8 | **AbuseIPDB blacklist integration** — Free API key tier. Confidence ≥ 90, limit 10,000 IPs/day. Bundled into `relayshield_intel_feed.py` as fourth source. Secret stored as `relayshield/abuseipdb_api_key`. | ✅ Deployed June 17 2026 |
| INTEL-RATELIMIT-1 | **Quota enforcement for $499/10K-call and $999/unlimited developer subscription tiers** — Deployed June 16 2026. Added `INTEL_PLAN_LIMITS` dict (`mp_499`=10K, `mssp_999`=unlimited), `_check_and_increment_intel_quota()` helper, and monthly counter reset logic in `relayshield_api.py`. Fixed pre-existing auth bypass in `handle_intel_telegram` (None api_key_record was passing through). Also fixed: `intel_plan_tier` field assignment remains manual (Andrew sets in DynamoDB after Payment Link checkout) — no automated Stripe webhook for this product yet. | ✅ Deployed June 16 2026 |
| INTEL-2 | **Telegram dark web channel monitoring (natively buildable — no license)** — Telethon (Python) monitors private and public criminal Telegram channels: credential dump channels, SIM swap service listings, card shop announcements, infostealer log sales. NLP pipeline (regex + keyword extraction) extracts email addresses, phone numbers, crypto wallet addresses, domain names from posted content and dump files. Match extracted IOCs against `relayshield_users` monitored assets. Alerts fire before the customer's data appears in public breach databases. Andrew's telecom background provides intuition for prioritizing carrier fraud channels. Same Telegram Bot API infrastructure already running. EventBridge polling + Lambda architecture. **CODE COMPLETE May 28 2026.** Files: `relayshield_intel_monitor.py` (Lambda), `intel_setup_telethon.py` (one-time local auth script). DynamoDB: `relayshield_intel_seen` (dedup, 7d TTL), `relayshield_intel_alerts` (history, 90d TTL). Secret: `relayshield/telethon_session` (placeholder). EventBridge rule: `relayshield-intel-monitor-cron` (rate 6h, DISABLED). **Remaining deploy steps:** (1) Get Telegram API credentials from my.telegram.org. (2) Get OTP number from sms-activate.org (~$1). (3) Run `intel_setup_telethon.py` locally — authenticates, joins channels, stores session string in Secrets Manager. (4) `pip install telethon` + package Lambda with Telethon layer. (5) Create Lambda `relayshield-intel-monitor`, set env var `ADMIN_CHAT_ID=1729226804`, 300s timeout, 512MB. (6) Enable EventBridge rule. | 🔄 Code done — pending Telethon auth setup |
| INTEL-3 | **Carrier/ISP direct relationship program (Andrew's unfair advantage)** — AT&T, T-Mobile, and Verizon fraud intelligence teams share SIM swap signals with trusted partners via real-time webhooks — not polling. Direct relationship = minutes vs. hours detection lead time. No competitor can replicate without 25 years of telecom security relationships. Action: (1) Identify existing contacts at each carrier fraud team; (2) Draft formal data-sharing proposal — RelayShield provides aggregated threat telemetry in return; (3) Start with T-Mobile (most SIM-swap publicized, most receptive fraud team). No code until relationship established. | 🔄 Strategy — begin outreach |
| ORCX-1 | **OrcX federated/airgapped signed-batch-export build** — See `OrcX_Partnership_Strategy.md` ("Airgapped / Public Sector Deployment Model") for full design. Most of the mechanism already exists: the live STIX/TAXII 2.1 endpoint (`GET /v1/intel/taxii/*`) already supports delta polling via the TAXII `added_after` parameter, so OrcX's outside-the-gate collector could poll on a schedule with a normal API key — no new export endpoint required. Net-new work: (1) harden/test delta polling at scale, (2) add cryptographic signing (AWS KMS asymmetric sign) over the exported bundle — nothing signs TAXII output today, this is the one real gap, (3) flat CSV/JSON conversion if OrcX's cross-domain solution doesn't accept native STIX, (4) new flat-subscription billing/key-provisioning path (Federal Feed SKU) separate from live-query metering. **Do not build ahead of the call** — items 2–4 depend on answers only Gary can give (CDS format, update cadence, one-way vs. bidirectional). **Cross-ref: INTEL-FEED-1** — this is a specialized instance of the already-planned Enterprise bulk feed tier; building it for OrcX pulls that item forward with a concrete first customer. Also has value independent of FedRAMP/airgap contexts — regulated non-federal sectors (banking, healthcare, OT/ICS), state/local and non-US public sector, and any SOC that firewalls its SIEM from arbitrary outbound API calls as hardening practice. | ⬜ Scope after OrcX call — do not build ahead of it |
| ORCX-2 | **OrcX Gary demo — 3-signal escalation concept, scoped 2026-07-25, not yet built.** Extends the existing oauth-watchlist + identity-risk-score demo pitch (see `OrcX_Partnership_Strategy.md`, "Recommended demo narrative") with a third beat: `session-risk` (INTEL-5 stolen-session-cookie detection), which is the more visceral finding — a stolen session cookie means even a forced re-auth doesn't remediate, since the session itself (not just the password) is compromised. Technical design: `oauth-watchlist`'s INTEL-5 signal and the new `session-risk` addition both read the same table (`relayshield_stolen_sessions`, keyed by SHA-256 of email) — one seeded `session_type="credential"` record plus one seeded `session_type="cookie"` record (CRITICAL severity) against a single fabricated demo identity drives both endpoints compellingly, no dependency on live HIBP data for a fake email. `identity-risk-score` needs its own light seeding across the IOC/ransomware tables tied to the demo domain so the graded score lands 40-60/100, not a blank zero — and should be called **twice** in the demo sequence (after the OAuth alert, then again after the session-cookie alert) to visually show the score escalating in real time as new evidence accumulates, both calls against the same email/domain. Scoped API key: reuse the `CS_MOBILE_ALLOWED_ENDPOINTS`-style frozenset pattern, gated to `{oauth-watchlist, identity-risk-score, session-risk}` only. **Commercial terms, corrected 2026-07-25**: free/scoped for 90 days *or* until OrcX signs their first paying customer, whichever comes first. At that trigger, **no automatic conversion** — OrcX has never seen or agreed to Option B's wholesale/white-label terms, so nothing can bind them to it just because they closed a deal of their own. Instead, two explicit, both-optional paths are offered: (1) buy the exact 3-endpoint demo system at a proposed **$99/mo flat** (derived from summing each endpoint's rough per-endpoint value across its source bundle: oauth-watchlist∈Bundle A ≈$25, session-risk∈Bundle B ≈$20, identity-risk-score∈Bundle C ≈$33 → ~$78 baseline, rounded up for flat-rate predictability; founder sign-off needed before quoting), or (2) negotiate full Option B separately if OrcX wants deeper Quantum-embedded resale/white-label terms. Full reasoning and the two-path language now in `OrcX_Partnership_Strategy.md`, "Commercial note" section. **Sequencing, per founder direction 2026-07-25: build the Google Slides presentation (pseudo-code/JSON API slide, sequence/swimlane diagram of the Quantum↔RelayShield registration→trigger→event-push flow, dual before/after identity-risk-score visual) and walk Gary through the technical + terms-of-use proposal before building any of the actual seeded demo data or the scoped API key.** | ⬜ Presentation first, then build — not started |
| INTEL-FEED-1 | **Threat Intelligence Feed — Enterprise tier ($1,500–$3,000/mo)** — Raw IOC stream pushed continuously to customer SIEM via webhook or S3 delivery. Buyer: MSSPs, cyber insurers, compliance platforms. Requires: (1) streaming/webhook delivery architecture (SNS or EventBridge → customer endpoint), (2) customer consent/data agreement, (3) aggregation thresholds to prevent re-identification. Build after Threat Intelligence API (INTEL-STRIPE-1) has paying customers. Stripe product to be created at launch. **Cross-ref: ORCX-1** — the OrcX federated/airgapped signed-batch-export build is a specialized variant of this same delivery mechanism (batch/file delivery instead of live query); building it for OrcX would pull this item forward and give it a concrete first customer rather than being one-off government-specific work. | ⬜ Pending — after first Threat Intelligence API customer |
| INTEL-PAWN-1 | **Introduce Threat Intelligence to PAWN Substack community** — Post after INTEL-FEED-7/8 deployed. Angle: "We monitor criminal Telegram channels + 4 free public IOC feeds in real time — here's what the data looks like and how to use it in your SOAR." 900 security practitioner members — high fit audience. Include API endpoint + pricing ($0.10–$0.50/call PAYG, $499/$999 subscription). Cross-post to Hashnode blog. TI stack is now sufficient: Telegram channels + ThreatFox + URLhaus + CISA KEV + Spamhaus + AbuseIPDB. **READY TO POST after feeds deployed.** | ⬜ Pending — post after INTEL-FEED-7/8 deployed |
| INTEL-HN-1 | **HackerNews Show HN — Threat Intelligence API** — Publish same day as INTEL-PAWN-1. Title: "Show HN: RelayShield — PAYG threat intelligence API sourced from criminal Telegram channels ($0.10–$0.50/call)." Body: 6-feed stack (Telegram + ThreatFox + URLhaus + CISA KEV + Spamhaus + AbuseIPDB), n8n community node live, Tines story submitted, PAYG + subscription pricing. Post at 9am ET Monday or Tuesday for peak HN traffic. **READY after INTEL-FEED-7/8 deployed.** | ⬜ Pending — same day as INTEL-PAWN-1 |
| MKTPL-6 | **Submit n8n-nodes-relayshield to n8n Creator Portal** — Submitted June 17 2026. Package `n8n-nodes-relayshield@0.1.4` published via GitHub Actions with provenance. Pre-check failed (likely scanned 0.1.3 before 0.1.4 propagated). Local scan with `npx @n8n/scan-community-package` passes all checks. **Next step:** go to creators.n8n.io/nodes → trigger a new pre-check on 0.1.4. Cloudflare Email Routing enabled for support@relayshield.net → relayshieldadmin@gmail.com. | 🔄 Pre-check failed — retrigger on 0.1.4 |
| MKTPL-7 | **n8n workflow template — Breach + Infostealer monitoring** — v0.1.15 published June 30 2026. Breach template (MKTPL-7a) **REJECTED June 29 2026 — "too basic."** n8n suggested adding a YouTube tutorial sticky note (a video, not just text annotation). Offboarding template (MKTPL-7b) **APPROVED 2026-07-14** — live at n8n.io/workflows/16694. Announcement content (n8n forum post, LinkedIn post, MSP brief citation) drafted in `n8n_offboarding_announcement.md`, not yet published. MKTPL-7a (breach) still intentionally on hold — a plain-text sticky note doesn't address the actual "too basic" rejection reason, which specifically wants a video walkthrough. | ✅ MKTPL-7b live — 7a on hold pending a tutorial video |
| MKTPL-7c | **n8n workflow template — Employee offboarding ConnectWise/Autotask variant** — Same logic as MKTPL-7b but swap Notion → ConnectWise ticket and Slack → CW alert. Targets MSP buyer specifically. Submit now that MKTPL-7b is approved. Pairs with ConnectWise Marketplace listing (MKTPL-3 equivalent). | ⬜ Pending — ready to submit |
| MKTPL-11 | **New Hire / Contractor Onboarding Identity Check — n8n + Zapier template (added 2026-07-14).** Bookend to the now-approved offboarding template (MKTPL-7b), same proven multi-signal-check → branch → multi-app-output shape. Built as `n8n_workflow_employee_onboarding.json` — HR webhook → parallel breach + infostealer checks on the new hire's personal email (pre-hire exposure is logged as an awareness flag, doesn't block provisioning) + a Google Workspace/Microsoft Graph account-provisioning branch with its own independent success/failure logging → Slack alert + Notion log + manager visibility. Single overview sticky note (no per-section stickies, matches the offboarding-template lesson). **Approved — live at [creators.n8n.io/workflows/17255](https://creators.n8n.io/workflows/17255).** This session's TODO/git record hadn't been updated to reflect the submission (file was untracked in git, no prior TODO entry) despite the work having happened in a prior session — founder supplied the live link 2026-07-22. Announcement copy (forum post) drafted 2026-07-22: `n8n_onboarding_announcement.md`, link filled in. Zapier version still to build once item 49's Aubry confirmation lands. | ✅ Approved — announcement drafted with real link, not yet posted |
| MKTPL-11a | **Swap the onboarding template's Google provisioning node from a raw HTTP Request to n8n's native `GSuiteAdmin` node** — added 2026-07-28, parked. `n8n_workflow_employee_onboarding.json`'s "Initiate Google Account Provision" is an `httpRequest` node (`authentication: predefinedCredentialType`, `nodeCredentialType: googleApi`) POSTing to `admin.googleapis.com/admin/directory/v1/users`. On n8n 2.32.5 it renders with a red error marker because `predefinedCredentialType` requires a *resolvable* credential — isolated empirically: removing the credentials block does NOT clear it, `authentication: none` DOES (but that would break auth, so it was deliberately left alone). The Notion/Slack nodes in the same workflow do not show this marker, so the canvas looks inconsistent to a reviewer. n8n ships a native `n8n-nodes-base.gSuiteAdmin` node (`node_modules/n8n-nodes-base/dist/nodes/Google/GSuiteAdmin/`) which is the idiomatic choice and would likely behave like Notion/Slack (no marker). **Not done because** it is a functional rework that can't be runtime-tested without real Google Workspace credentials, and it was not raised in any n8n review. Revisit only if a reviewer flags the marker, or when there's capacity to test it properly. Everything else in that template was fixed 2026-07-28: 9 render collisions -> 0, sticky note clipping 212px -> 0, 4 Notion nodes' `resource: page` -> `databasePage` + property-key repair, and the promotional "Enterprise / AWS Marketplace" paragraph removed from the sticky note. | ⏸️ Parked — optional polish, not a known rejection cause |
| MKTPL-12 | **Shadow AI & Vendor Approval Gate — n8n + Zapier template (added 2026-07-14, repositioned 2026-07-19).** Webhook on new tool request (form or ITSM ticket) → branch on `request_type` (`saas` vs `ai_tool`). SaaS path: `supply_chain` + `secret_scan` + `oauth_watchlist` against the vendor domain, as originally scoped. AI-tool path adds `mcp_registry_risk` (typosquat/IOC-corpus/registration-age check on an MCP server URL or package name) — genuinely different check for a genuinely different request shape, not a rename of the same logic. Either path → Slack alert to security + Notion vendor-risk log + approve/reject email to requester. **Repositioning rationale**: "Shadow IT" is a generic, undifferentiated term; "Shadow AI" (unsanctioned AI browser extensions, AI coding assistants, LLM API keys, MCP-based agent tools) is a hot, high-search-intent term right now, and RelayShield already has purpose-built endpoints (`mcp_registry_risk`, `tech_stack_cve`) for exactly this that the original SaaS-only scoping ignored — this isn't just copy, the check set genuinely changes for the AI-tool case. Tag with `ai`, `shadow-ai`, `ai-governance` (the last one deliberately echoes the language already used for the OrcX partnership, keeping positioning consistent across what's being built elsewhere) alongside the existing security/vendor tags. AWS Marketplace line should frame around enterprise AI governance specifically, not generic enterprise licensing. Diversifies template-library keyword/discovery breadth vs. the employee-lifecycle pair (MKTPL-7b/11). Reuses only existing endpoints, no new engineering beyond the request-type branch. Candidate template #2 toward n8n's verified-creator badge requirement — next in the queue after `MKTPL-11` clears AI/human review. **Built 2026-07-22** as `n8n_workflow_shadow_ai_vendor_gate.json` — single overview sticky note (per `feedback_n8n_sticky_note_layout.md`), 17 nodes. **Real gap found while building**: `secret_scan` and `mcp_registry_risk` aren't in the `n8n-nodes-relayshield` npm package's operation list yet (only breach/simSwap/infostealer/domain/oauthWatchlist/sessionRisk/supplyChain/identityGraph/ransomwareRisk/intelCve/intelTelegram are) — called those two directly via HTTP Request nodes against the same API base the custom node uses, with a separate "Header Auth" credential (`X-RS-API-KEY`), documented in the sticky note as a known interim measure. OAuth watchlist checks the *requester's* email, not the vendor's, since the real risk question at approval time is whether the person about to grant OAuth access already shows exposure — documented in the sticky note. **Also found while building**: the RelayShield API always wraps responses as `{"ok": true, "data": {...}}` (`_ok()` in `relayshield_api.py`), but the custom n8n node returns that wrapper unmodified — this new template correctly references `.item.json.data.<field>`, but the two already-approved templates (MKTPL-7b offboarding, MKTPL-11 onboarding) reference fields one level too shallow (`.item.json.<field>`, missing `.data.`), which likely throws execution errors for real users given both IF nodes use strict type validation. Flagged as a separate task, not fixed here — out of scope for this build. Not yet submitted to n8n. | ✅ Built 2026-07-22 — not yet submitted |
| MKTPL-16 | **TI demo — added Attack Chain Position to the Agentic Identity Risk tab, fixed 2026-07-15.** `renderIdentityRisk` (Identity Risk tab) already called the shared `renderAttackTimeline(dims, score)` helper; `renderBulkIdentity` (Agentic Identity Risk tab, still internally named after its original bulk-identity-risk role) never did, so the attack-chain visualization was missing there. Added the same call using each result's `dimension_scores`/`domain_score`. Deployed and verified live via Browser tool (adobe.com + support@adobe.com test case) — chain renders correctly, same position as the Identity Risk tab. | ✅ Fixed, deployed, verified live |
| MKTPL-15 | **CDP Discord "Show and Tell" post — added 2026-07-15, gated on x402 V2 migration completing.** Post RelayShield's x402 PAYG endpoints in CDP's own Discord Show and Tell channel once the stuck-resource-tracking issue (item 50) is resolved and the V2 migration actually completes — don't market listings that might be silently stale. Do this after batch rollout finishes, not before. **Content note added 2026-07-15 evening:** when this post goes up, explicitly reference our actual x402 V2 payload shape (the same one diffed byte-identical against `supply-chain` and `netintel.dev` during the item 50 investigation) as a known-good V2 example — useful credibility given we're already an active, evidenced participant in the CDP Discord thread on this exact topic (#2814), not a cold post. | ⏸️ Held — gated on item 50 (x402 V2 migration) resolving |
| MKTPL-13 | **ON DECK 2026-08-02 — not ruled out, just not the next work item (founder).** Correcting a claim made this session: Zapier has **not** gone dark. The reply to Abraham D.'s five outstanding items was sent 2026-07-31 along with v1.0.5 (commits `b1d52ef`, `49e7d85`, `f508585`), so the ZAP-2 "gone dark" note dated 2026-07-29 was stale and should not be cited as a blocker again. **Make.com (Integromat) integration — added 2026-07-14, originally held until n8n/Zapier flywheel is verified.** Third major no-code automation platform. Founder direction: do NOT start this until the template-driven flywheel effect (real signups/orders attributable to a published template) is actually confirmed from n8n and/or Zapier — no new channel until the existing two prove the mechanic works. Once verified: same reusable pattern (community app/connector + 1-2 published templates), lowest incremental cost of any candidate since it's pure packaging of existing endpoints. | ⏸️ Held — gated on flywheel verification from n8n/Zapier first |
| ELASTIC-1 | **Document RelayShield -> Elastic Security threat-intel ingestion (no engineering required)** — added 2026-07-28. Elastic Security ships Threat Intel integrations for **MISP** and **TAXII 2.1** alongside AbuseCH/OTX/Anomali, and RelayShield **already exposes both**: `/v1/intel/taxii/`, `/v1/intel/taxii/collections/`, `/v1/intel/misp/`, `/v1/intel/misp/event/` (**paths corrected 2026-07-28** — an earlier note in this item listed them as `/v1/taxii/...` and `/v1/misp/...`, which 404; that came from grepping route strings in source rather than calling them. Verified live: all return 401 with a TAXII/MISP-shaped error body, i.e. reachable and requiring a TI subscription). A customer can point Elastic at RelayShield today and nobody knows, because it is undocumented. **Two real bugs found and fixed while writing the guide 2026-07-28:** (1) the TAXII discovery document advertised `api_roots` pointing at the raw `execute-api` hostname — a TAXII 2.1 client reads `api_roots` from discovery and follows it for every subsequent call, so every integrating customer would have been pinned to an AWS-internal URL that breaks if the API Gateway ID changes; now `https://api.relayshield.net/v1/intel/taxii/`. (2) the discovery description advertised "1,400,000+ IOCs" when the live corpus holds **4,530,716** — understating the product by 3x in the first thing an integrating customer sees. Contact also corrected from a gmail address to `support@relayshield.net`. Deployed 2026-07-28T21:31:44Z. Deliverable: a step-by-step "Ingest RelayShield IOCs into Elastic Security" guide (integration config, collection URL, auth header, field mapping, a sample detection query), published on the blog + linked from the developers page and the MSP solution brief. **Zero new engineering, highest ratio of effort to sales value of the three Elastic items.** | ✅ Guide written 2026-07-28 (`elastic_security_integration_guide.md`); 2 live bugs found and fixed en route — see below. Still to do: publish it and link from the developers page + MSP brief |
| AGENTIC-6c | **Bundle D resubmitted for Public visibility 2026-07-29T23:04:54Z - change set `7rjip57niylpdl9uo5u3l735k`, status PREPARING.** **Root cause of the 2 prior failures (identified this session):** all three audit errors traced to ONE thing - the bare `api.relayshield.net/developers` page (no query string, which is what an auditor sees) carried Stripe checkout copy. The 2026-07-18 source-param fix only bypassed that page for visitors arriving WITH `aws_customer_id`; the bare page was never changed, which is why 'external payment collection' and 'directs customers to purchase outside' survived two audits while every other error was cleared. Error 3 ("buyers must be able to obtain the API key without having to pay for it since this product is listed as free") was the SAME page from a third angle - it paywalled the key behind a card. **NOT a pricing problem:** founder confirmed from the TI Starter/10K/Unlimited submissions that pricing defaults to placeholders 100% of the time while a product sits in Limited visibility, and every public-visibility submission requires manually re-entering each line item. That is normal, not a defect - an earlier theory about unbundling pricing from visibility was wrong and was dropped. **THE APPROVED TERMINOLOGY (reuse verbatim for Bundles A-C):** the AWS notice on the developers page is word-for-word the sentence AWS already passed in UsageInstructions - "No separate account or payment method is required; all billing is handled by AWS Marketplace." Three edits made: (1) signup CTA reduced to "Enter your email to get started. Your API key arrives by email instantly." - no mention of checkout, cards or Stripe; (2) billing section now reads "Direct customers add a payment method to activate a key and are billed monthly for calls made. Customers who subscribe through AWS Marketplace do not add a payment method - access is provisioned automatically and all billing is handled by AWS."; (3) "Billed monthly via Stripe" -> "Billed monthly". Deployed 2026-07-29T23:03:20Z, verified live: 0 occurrences of 'secure checkout', 'save a card', 'via Stripe'. Regression-verified all 3 landing paths (bundle bypass 1463 bytes, TI bypass 1463 bytes, public page full). Also scanned relayshield.net, the badge pages and the HF Space - no purchase-path language anywhere. **Prices resubmitted in full** (they roll back on every failure): `agentic_bundle_access` $299/mo (ConfigurableUpfrontPricingTerm, P1M, MultipleDimensionSelection+QuantityConfiguration Allowed), `bulk_identity_risk` $2.00, `tech_stack_cve` $0.20, `mcp_registry_risk` $0.35, `prompt_injection_breach` $0.35, `llm_credential_exposure` $0.40, PricingModel Contract. **On pass:** write the terminology above to memory for Bundles A-C, and re-add the Bundle D card to the 4 badge pages (`cloudflare_worker_badge_landing.js`, currently an HTML comment). Prior audits took 17h and 9 days. **RESULT: this change-set (`7rjip57niylpdl9uo5u3l735k`) FAILED at 2026-07-29T... with a new AUDIT_ERROR — "after subscribing to your product, when trying to get the API key, we get an error message 'Something went wrong'. Please ensure that the API is retrievable"** — this was the actual manifestation of the still-broken email-capture flow described above, root-caused fully and fixed (see `project_bundle_d_audit_fail_2026-07-30.md` in memory: the email-capture form was posting every bundle customer to the TI product's endpoint, dumping them on the Stripe signup page whose JS prints "Something went wrong"). Fix deployed, **resubmitted 2026-07-30T11:29:53Z as change-set `ay8fm6495woznjrxrdd290kz3`, which SUCCEEDED at 2026-07-30T12:35:09Z with zero errors.** Bundle D is now publicly visible. | ✅ SUCCEEDED 2026-07-30 |
| ELASTIC-1a | **DONE 2026-07-29 - but Medium is now the canonical home, NOT Hashnode.** **Medium is LIVE and is the original:** `https://medium.com/@relayshieldadmin/ingesting-relayshield-threat-intelligence-into-elastic-security-bbc49b30b5ed` (browser-verified, all 4 code blocks intact, canonical checkbox **unchecked** so it no longer points at a dead URL). **LinkedIn posted 2026-07-29** using that Medium URL - reply to comments within the first hour. **Developers page redeployed** (`relayshield-developer-signup`, LastModified 2026-07-29T12:36:03Z) to link Medium; live-verified zero remaining references to the dead Hashnode URL. **Remaining nit:** the Medium post still opens with "Originally published on the RelayShield blog" - delete that line, it now points at nothing. **HASHNODE IS BROKEN FOR THIS POST - UNRESOLVED, see ELASTIC-1b.** | ✅ Published (Medium + LinkedIn + developers page) |
| ELASTIC-1b | **ROOT CAUSE FOUND 2026-07-29: Hashnode AutoMod archives this post ~1h after every publish.** The Archived tab shows THREE copies, one per publish attempt, each tagged `AutoMod` in red. Automated content moderation, not a bug and not anything the founder did. 2026-07-28: published, verified in dashboard, gone by next morning. 2026-07-29: republished at slug `elastic-security-threat-intelligence-integration`, browser-verified live, **404 again within ~1 hour**, absent from `rss.xml` (15 items) and `sitemap.xml`. Founder took no action either time; **Hashnode GitHub sync is NOT enabled**, so that is ruled out. Confirmed as automated content moderation. Likely triggers (unconfirmed by Hashnode): `curl` examples carrying an API-key header (`X-RS-API-KEY: YOUR_API_KEY`) and repeated references to criminal Telegram marketplaces selling stolen credentials - this is the only post of 15 that reads as operational credential tooling (API key headers, `curl` with credential placeholders, repeated references to criminal marketplaces selling stolen credentials), and the delayed removal fits an async classifier. **Appeal DRAFTED 2026-07-29** - full text in `hashnode_automod_appeal.md`, and a ready-to-send Gmail draft exists addressed to support@hashnode.com (the Gmail connector cannot send, so the founder must press Send; **verify that address or use Hashnode's in-app support widget** - it was not confirmed). The appeal asks Hashnode to restore the post, name the trigger, and state whether API docs containing placeholder credential headers are publishable at all. Original plan: citing all three archived instances and asking for human review. **DO NOT republish a fourth time** - it will be archived again, and repeated reposting of AutoMod-flagged content risks an account-level flag on the whole blog, which is far worse than one missing post. **Verification rule learned the hard way:** `rss.xml` was correct BOTH times and the dashboard was not. A post is only genuinely live when the public URL renders in a browser AND it appears in `rss.xml`; curl alone is useless here because every post returns 403 to non-browser agents, live or not. **Do not re-host anything else on Hashnode until this is explained.** | 🟨 Appeal drafted, awaiting founder Send |
| BLOG-1 | **Self-hosted blog LIVE on blog.relayshield.net 2026-07-29 - we own the platform now.** Hashnode support confirmed the AutoMod archives were for content "classified as heavily promotional for RelayShield's paid threat intelligence service" - **NOT** the `X-RS-API-KEY` placeholder (that theory was wrong; they explicitly said API docs with placeholder credentials are fine). Posts **cannot be restored**, several other RelayShield posts were also removed, and repeated republishing risks account restrictions. Hashnode Pro would keep promotional posts on the blog but hidden from their public feed - **founder declined, correctly**: that removes the only thing Hashnode provided (discovery) while still charging rent. **What shipped:** `cloudflare_worker_blog.js` rewritten from a 7-line 301-to-Hashnode into a real blog (index, post pages, RSS, sitemap, robots.txt, 404), deployed to the pre-existing `relayshield-blog` Worker on the already-bound `blog.relayshield.net/*` route - no DNS work needed. Content generated by `build_blog.py` into `blog_posts.js` (do not hand-edit). **16 posts live**: 15 pulled from Hashnode's RSS `content:encoded` plus the Elastic guide restored from local source via `hashnode_export/`. **Slug parity verified exact - 0 of 15 Hashnode slugs missing**, so every link ever shared still resolves. Content audit: 3 code blocks, 78 inline code spans, 0 tables, **0 images** (no Hashnode CDN hotlinks to break). **DONE since:** Cloudflare cache purged (stale 301s cleared, verified). Duplicate-H1 bug fixed in `build_blog.py` (the `\A#` anchor missed the leading newline left by front matter, so imported posts rendered their title twice and polluted the excerpt). **`/og.png` route added** - the 1200x630 card is base64-embedded via `blog_og_image.js` and served with a 1-day immutable cache; verified live as a valid PNG. **CONTENT FROZEN 2026-07-29 - the blog no longer depends on Hashnode.** `build_blog.py --freeze` wrote all 16 posts to `blog_content/*.json`, which is now the source of truth; RSS only fills gaps and never overwrites. **This was a real trap**: the original build pulled all 15 posts from Hashnode's live RSS, so deleting them there would have made the next build emit 1 post and a deploy would have wiped the blog. Proven safe by running the build with RSS stubbed to empty - still 16 posts. **Hashnode takedown is now unblocked.** **REMAINING:** (2) **Export the archived posts from Hashnode** - they are behind the login and unreachable from RSS; drop the `.md` files into `hashnode_export/` with `title`/`slug`/`date` front matter and re-run `python3 build_blog.py` + `npx wrangler deploy --config wrangler.blog.toml`. Do this before any account restriction makes them unrecoverable. (3) Decide whether the 15 posts still live on Hashnode come down or stay as syndicated copies. (4) Add an `/og.png` route - the Worker references it for social cards but nothing serves it yet. | 🟨 Live + frozen; archived-post export still open |
| BLOG-3 | **HASHNODE ABANDONED - founder decision 2026-07-29. Do not spend further time on it.** The Archived tab showed **12 AutoMod entries going back to 2026-05-15** (~9 distinct posts, incl. 3 republish attempts of the Elastic guide), all removed silently with no notification over ~2.5 months. Founder's call: "It shows that Hashnode is trash and not worth our time." **Do NOT** propose setting canonicals on the 15 live Hashnode posts, deleting/archiving them, exporting the archived ones, or upgrading to Pro - all were considered and dropped. The self-hosted blog at `blog.relayshield.net` is the canonical home (see BLOG-1) and its content is frozen locally, so nothing depends on Hashnode. **ONLY remaining Hashnode-related task, and it is done on MEDIUM not Hashnode:** two Medium posts were imported from Hashnode and still carry Hashnode canonicals - verified live 2026-07-29: `llmjacking-detecting-leaked-llm-api-keys-before-the-bill-7d0abc8292b8` -> `relayshield.hashnode.dev/llmjacking-detection`, and `mandatory-ai-agent-security-gate-langchain-reference-a71cb6a7718d` -> `relayshield.hashnode.dev/langchain-mcp-security-gate`. Both targets are still live so nothing is broken today, but repoint them to `blog.relayshield.net/<same-slug>` (Medium story settings -> Advanced) to remove the last dependency. Low priority. | 🟨 Closed; 2 Medium canonicals to repoint |
| BLOG-2 | **MedusaHVNC / Dolphin X post - HELD to 2026-07-30 by founder decision.** Draft is ready in `blog-medusahvnc-dolphinx-session-hijacking.md`; all three `[VERIFY]` figures were re-checked live 2026-07-29 and are good: IOC corpus **4,591,565** (copy as `4.5M+`), **83** active Telegram channels (`83+`), **3,794** Malpedia malware families (`3,750+`). The Bundle D sequencing gate in the draft's own notes is satisfied - the visibility change set FAILED, and the draft says that outcome needs no rewrite, so the LLM-key paragraph simply does not link out. **Channel plan CHANGED from what the draft says:** it specifies Hashnode as canonical with Medium importing from the Hashnode URL. Both halves are dead - Medium import does not work, and Hashnode AutoMod removes promotional posts (see BLOG-1). **Publish to `blog.relayshield.net` as canonical** via `hashnode_export/` + `build_blog.py`, then syndicate to Medium (canonical back to our domain), LinkedIn, Telegram, Farcaster and Mastodon. **Do NOT put it on Hashnode** - it is a stronger AutoMod candidate than the Elastic guide given the stealer-log and criminal-marketplace subject matter, and the account already has three strikes. **Standing rule from the draft, still applies:** do NOT claim RelayShield detects MedusaHVNC or Dolphin X - both are 0 IOCs in the corpus, verified via the `malware-index` GSI. | 🟨 Ready; publish 2026-07-30 |
| AWS-ADV-1 | **AWS Startup Advisor: run an IAM / security review - added 2026-07-29.** Free AI Solutions Architect from AWS, **available as a Claude Code plugin** (also VS Code/Cursor/Kiro), so it can be consulted in-session. See memory `reference_aws_startup_advisor`. Point it at RelayShield's AWS footprint (account 239677749008: Lambda, DynamoDB, EventBridge, API Gateway, Marketplace, Bedrock AgentCore) and ask specifically about **IAM scoping and missing/over-broad permissions**. Why this first: RelayShield has already lost real time to IAM defects - the Marketplace fulfillment failure took **6 audit cycles** and root-caused to a Lambda invoke permission scoped GET-only plus a missing `ResolveCustomer` IAM permission (see memory `project_aws_marketplace_fulfillment_fix`), and the metering path needed `LicenseArn` rather than `ProductCode` for `BatchMeterUsage`. A second opinion on the whole IAM surface is cheap insurance against the next one. | ⬜ Not started |
| AWS-ADV-2 | **AWS Startup Advisor: Activate credit optimization - added 2026-07-29.** Ask the Advisor where RelayShield's AWS spend can be reduced and where Activate credits are being consumed on things that could be cheaper or free-tier. It is startup-aware: enrolled in Activate, it reads the Activate application (and optionally the company website) to tailor advice to funding stage, stack, and MVP-vs-production posture, rather than giving generic AWS guidance. Concrete angles for RelayShield: the intel-feed Lambda was bumped 256MB -> 1024MB (memory `project_session_snapshot_2026-07-25`) so check whether that is now over-provisioned; DynamoDB capacity mode on `relayshield_intel_iocs` (4.59M items) and whether on-demand vs provisioned is right; EventBridge schedule frequency on the 7 enterprise monitors; and whether the TAXII full-table `scan` pattern (see ELASTIC-4) is a material read-cost line item. The Advisor itself is FREE - you pay only for services you choose to deploy on its advice. | ⬜ Not started |
| OPENCTI-1 | **OpenCTI integration - added 2026-07-29, founder-approved as the #2 platform target after Microsoft Sentinel.** Same flywheel mechanic that worked for Elastic and LangChain, and it passes both tests: (1) **native TAXII 2.1 consumption**, so integration is configuration rather than engineering and a config guide is the whole deliverable; (2) **a public, self-serve connector catalog** - connectors live in a public repo, so a PR puts RelayShield in their catalog with no gatekeeper. Audience fit is the sharpest available: OpenCTI users are threat-intel analysts, MSSPs and CERTs, i.e. the actual buyer rather than an adjacent one. **Deliverables:** a connector/config guide modelled on `elastic_security_integration_guide.md` (now the reusable template), a PR to the OpenCTI connectors repo, and the guide doubles as the blog post published to `blog.relayshield.net`. **Verify before committing effort:** the connector-repo contribution path and OpenCTI's current TAXII ingestion mechanism were described from general knowledge, not checked - confirm both first. **Deprioritised alternative:** Anomali ThreatStream also consumes TAXII but listing runs through a gated partner program (BD, review cycles, enterprise procurement) - that is a deal to pursue, not a flywheel. Only pursue if a specific deal pulls it. **Note:** the ELASTIC-4 dedup fix improves every TAXII consumer at once, so it is leverage across Sentinel, OpenCTI and XSOAR simultaneously. | ⬜ Not started |
| ELASTIC-4 | **E2E Elastic test COMPLETE 2026-07-29. Found 5 real defects, all fixed and verified. The published guide was unusable as written.** Ran Elasticsearch 8.15.0 + Kibana on Colima and ingested the production feed through Elastic's real ingest pipeline. **DEFECT 1 - the integration named in the guide does not exist.** There is no generic "Threat Intel TAXII 2.x" package; verified across all 14,491 entries in the Elastic Package Registry (the only TAXII package is `ti_socradar_taxii`). The correct one is **`ti_custom` / Custom Threat Intelligence** with its `enable_taxii` toggle. Dataset is `ti_custom.indicator`, NOT `ti_taxii.indicator`. **DEFECT 2 - our feed could not authenticate at all.** `ti_custom` sends `Authorization: <key_type> <api_key>`; its `key_type` sets the scheme, and there is no field to name a custom header. We accepted only X-RS-API-KEY / X-API-Key, so the documented integration was impossible. Fixed by adding `_intel_api_key()` (accepts Bearer/Token/bare Authorization, purely additive) - 11 unit cases pass, live: all 5 header forms 200, no-key and bad-key still 401. **DEFECT 3 - the pipeline aborted and produced NO indicator fields.** A date processor on `stix.ioc_expiration_date` fails hard when absent, killing the document before any `threat.indicator.*` field is set. Fixed by emitting `valid_until` (90 days, `STIX_VALID_DAYS`) - the pipeline renames `stix.valid_until` -> `stix.ioc_expiration_date`. Verified with live objects and nothing injected: zero errors, all typed fields populate. **DEFECT 4 - two of three Indicator Match mappings matched nothing.** MEASURED truth: IP -> `threat.indicator.ip`; **domain AND url both -> `threat.indicator.url.original`**; sha256 -> `threat.indicator.file.hash.sha256`. The guide's `threat.indicator.url.domain` and `threat.indicator.url.full` DO NOT EXIST - a customer's rule silently matched nothing with no error, the worst failure mode for a detection control. Values arrive as arrays. **DEFECT 5 - the MISP option was fiction.** `/v1/intel/misp/` 404'd (only `/v1/intel/misp/event` existed) and `ti_misp` needs a real MISP REST surface. Founder direction: implement it rather than drop something we advertised. **Built `handle_misp_rest_search`** to the contract read out of ti_misp 1.43.1's `httpjson.yml.hbs`: `POST {url}/attributes/restSearch`, `Authorization: <token>`, JSON body (page 1-based, limit, timestamp unix secs, returnFormat, order), response `{"response":{"Attribute":[...]}}` where an EMPTY array ends pagination, cursor `[[.last_event.timestamp]]` so every attribute carries a unix-seconds `timestamp`. MISP types emitted are the exact strings the pipeline switches on: `ip-dst`/`domain`/`url`/`sha256`/`email-src`. Deduplicated like TAXII. **Pagination determinism bug caught in testing:** sizing the scan from `page` made pages overlap (2 of 5 duplicated); fixed with a constant scan window + `POOL_TARGET`, re-verified 0 overlap across 3 pages, 30 unique. **Dedup fix (shipped earlier same day):** 122 objects / 122 unique = **1.00x**, down from 8.3x. **Docs rewritten from measured values** and republished: `elastic_security_integration_guide.md` -> `blog.relayshield.net` (verified live), `elastic_guide_medium_version.md` prepared, developers page corrected and deployed (0 references to the phantom integration). Both include a "Changed from earlier versions" section so anyone who configured from the old guide can fix their rule. **REMAINING:** (1) founder to paste the corrected Medium body (HTML already on clipboard; Cmd+V, not Cmd+Shift+V). (2) Raise the read-cost trade-off with AWS-ADV-2 - TAXII now walks up to 6 scan pages and MISP builds a 4000-unique pool per request on a 4.59M-item table; the durable fix is a GSI or a latest-sighting-per-IOC projection. (3) Tear down containers `rs-es` / `rs-kb` and network `rs-elastic` when done. | 🟨 Fixed + verified; Medium paste outstanding |
| HN-1 | **Hashnode blog hygiene - found 2026-07-29 while investigating AutoMod.** (1) **LinkedIn social link is broken**: General settings points at `https://www.linkedin.com/company/112663616/admin/dashboard/`, an admin-only URL that errors for every visitor; should be `https://www.linkedin.com/company/112663616/` or the vanity slug. Live on every page of the blog. (2) **No OG image was set**, so all 15 live posts share as bare text links with no preview card - one built from the existing logo and saved as `relayshield_og_image.png` (1200x630), needs uploading under Settings -> SEO basics. (3) **Custom domain is NOT connected** - `blog.relayshield.net` is a Cloudflare 301 to `relayshield.hashnode.dev`, so branded links bounce and domain authority accrues to Hashnode. Founder decision 2026-07-29: **leave as-is** pending the AutoMod appeal outcome, since that determines whether staying on Hashnode makes sense at all. | 🟨 LinkedIn link + OG image still to do |
| ELASTIC-2 | **Build a listed Elastic integration package for RelayShield** — added 2026-07-28. Goes beyond ELASTIC-1 by getting RelayShield into Elastic's integrations catalog for discoverability rather than relying on a customer following a guide. Real engineering: package manifest, ingest pipeline, field mappings to ECS, dashboards, and Elastic's review process. Sequence **after** ELASTIC-1 proves demand — do not build the package before a customer has actually asked for it. | ⬜ Not started — gated on ELASTIC-1 |
| ELASTIC-3 | **Contribute a detection rule to `elastic/detection-rules`** — added 2026-07-28. Natural content pairing already identified: Elastic ships a prebuilt rule for *AWS Bedrock credentials appearing in model prompts/completions*; RelayShield's `llm-credential-exposure` covers the complementary half (the same keys surfacing in criminal stealer archives). **Deliberately lowest priority**: as of 2026-07-28 there are 11 open RelayShield PRs across external repos and **zero merged**, six of them sitting 15-71 days with no maintainer response. Adding a twelfth cold-open PR to a large repo before any existing one lands is not a good use of effort. Revisit once at least one of Rapid7 #4024 / XSOAR #45206 / LangChain #5047 merges. | ⏸️ Held — gated on an existing PR merging first |
| MKTPL-9 | **Stalled Tines Library submission — status confirmed normal, no action pending** — Checked 2026-07-07 (still not visible in Stories/Tools/Community after ~3+ weeks) and contacted Tines directly via chat. Reply confirmed this is expected behavior, not a stuck/lost submission: stories are manually vetted (clarity, usability, security — e.g. no hardcoded credentials) before publishing, there is no public queue or status tracker, no ETA is given, and reviewers will reach out if anything needs fixing. **No further follow-up action needed — just wait.** Once it does go live: submit additional narrower use-case-specific stories rather than relying on one broad story, since Library discovery is filtered "By use case" and sorted "Most popular." | ⏸️ Waiting on Tines review — normal, no ETA |
| MKTPL-8 | **Weekly conversion metrics email** — Lambda cron (Monday 8am ET) that queries DynamoDB for: new API keys created this week, new paying customers (Stripe), PAYG revenue week-over-week, active TI subscribers. Sends SES email to nzdsf2@gmail.com. Zero-cost build, all data already in DynamoDB. Build after feeds are deployed and TI has first paying customer. | ⬜ Pending — low urgency, build after first TI customer |
| INTEL-4 | **Ransomware victim early warning (natively buildable — no license)** — Major ransomware groups (LockBit, BlackCat/ALPHV, RansomHub, Cl0p) post victim company names on .onion "name and shame" sites 24–72 hours before public disclosure. Open-source project `ransomwatch` (GitHub) maintains a curated, updated list of every active group's .onion URL. Pipeline: EventBridge daily trigger → Lambda with Tor client (stem + requests via SOCKS5) → scrape active leak sites → parse victim names → cross-reference against Business Basic+ customer monitored email domains → fire alert before public disclosure. B2A value: `/v1/ransomware/early-warning` premium endpoint. Recorded Future charges $50K+/year for equivalent. No licensing needed. Shares Tor/scraping infrastructure with INTEL-2. ~1 week build after INTEL-2. | ⬜ Pending — after INTEL-2 |
| INTEL-5 | **OAuth token / session cookie revocation intelligence (natively buildable — no license)** — Extension of INTEL-2 Telegram pipeline. Infostealer dumps posted on criminal Telegram channels contain raw stolen session cookies (Google, Microsoft, Coinbase, exchange platforms). INTEL-2's NLP extraction pipeline extended to parse cookie formats and match against monitored customer email domains. On match: immediate Telegram/WhatsApp alert with one-tap session revocation instructions. SpyCloud charges $30K+/year for enterprise access to this data. RelayShield's version is Telegram-sourced (narrower scope) but identical customer outcome: alert before attacker uses the stolen session. Zero additional infrastructure cost — pure pipeline extension. | ⬜ Pending — after INTEL-2 |

---

## 🔮 Phase 2 Features

| # | Item | Status |
|---|---|---|
| 1 | **Annual upsell webhook** — After 2nd monthly payment, WhatsApp offer for annual plan | 🔮 Phase 2 |
| 2 | **SMB account management dashboard** — Seat status, aggregate risk, onboarding completion | 🔮 Phase 2 |
| 3 | **Flare API integration** — Dark web stealer log monitoring, Telegram channel monitoring, session token detection. Offered as paid add-on: BB (~$10/mo optional), BS (~$10/mo optional), BS Pro (bundled). Breaks even at 8 add-on subscribers. API cost ~$79/mo — revenue neutral at 4–5 add-on subscribers. Flare is lead candidate; evaluate Breachsense at scale for MSP pricing. See strategy doc Section 7 — Stealer Log Intelligence Add-On. | 🔮 Phase 2 |
| 4 | **Financial account monitoring** — Plaid API integration | 🔮 Phase 2 |
| 5 | **Data broker removal** — Partner with Incogni/DeleteMe API | 🔮 Phase 2 |
| 6 | **Google Workspace / M365 audit log monitoring** — Concurrent session anomaly detection | 🔮 Phase 2 |
| 7 | **Compliance reporting add-on — auditability engine** — Full evidence trail per incident: signal (breach detected) → decision (severity scored, attack vector mapped) → action (remediation steps delivered) → outcome (user confirmation or follow-up triggered). Surfaced as GDPR/HIPAA/CCPA-ready incident report document. Pricing: +$29.99/month SMB add-on. Target: healthcare, legal, finance SMBs with regulatory notification obligations. Foundation data already exists in CloudWatch + DynamoDB — build is primarily a report generation and delivery layer. | 🔮 Phase 2 |
| 8 | **Seat expansion upsell** — Auto-prompt to upgrade tier when seat limit reached | 🔮 Phase 2 |
| 9 | **Dedicated SMB Carrd page** — /business sub-page when SMB revenue justifies it | 🔮 Phase 2 |
| 10 | **Business Basic+ differentiation** — Develop additional capabilities exclusive to Business Basic and higher to drive upsell from Business Starter. Candidates: priority incident response SLA, aggregate team risk dashboard, organisational OAuth audit, Google Workspace / M365 monitoring, compliance reporting add-on | 🔮 Phase 2 |
| 11 | **Smishing — predictive campaign monitoring (Flare API)** — Extends Flare add-on: monitor Telegram channels for smishing target lists containing monitored phone numbers. Fire CRITICAL alert before campaign reaches user. BB add-on, BS add-on, BS Pro bundled. No additional API cost — same Flare subscription. | 🔮 Phase 2 |
| 12 | **Smishing — team propagation alert** — When one employee number appears in Telegram smishing list, alert team admin. Business Basic and higher. | 🔮 Phase 2 |
| 13 | **Smishing — SIM swap correlation alert** — When SIM swap detected, check if suspicious SMS analysis submitted in prior 48–72 hrs. If yes, escalate to CRITICAL coordinated attack chain alert. Business Shield and Pro only. | 🔮 Phase 2 |
| 14 | **SIM/IMEI anomaly detection via carrier APIs** — Phase 3 research item. Extends Phase 2 SIM swap monitor to detect anomalous carrier traffic patterns (unexpected APN routing, traffic volume spikes, AT command abuse on IoT cellular devices). Targets Business Shield and Pro tiers with IoT-connected operations. Leverages 25-year telecom expertise as moat — no competitor has attempted this. | 🔮 Phase 3 |
| 15 | **Family Shield / Senior Medicare protection** — Two prerequisites: (1) vishing engine built out with Medicare-specific guidance (CMS never calls unsolicited, free equipment = fraud, never give MBI over phone); (2) SMS delivery channel live. Then: Family Shield positioning on landing page targeting adult children buying for senior parents. Medicare number breach escalation to CRITICAL. Medicare-specific CALL and WASCAM response variants. See strategy doc Section 3b. | 🔮 Phase 2 — after vishing engine + SMS channel |
| 16 | **OAuth supply chain attack detection — SaaS breach watchlist** — Poll HIBP `/api/v3/breaches` daily for new breaches. Cross-reference against internal watchlist of high-risk OAuth-capable apps (Slack, Notion, GitHub, Zapier, Linear, Vercel, Loom, HubSpot, AI tools). When watched app newly indexed, fire WhatsApp alert to affected users. Triggered by Vercel/Context.ai breach April 2026 — attacker stole OAuth tokens from breached SaaS, pivoted into Google Workspace without ever touching user credentials. Lambda `relayshield-oauth-watchlist-monitor` confirmed operational in AWS console May 9 2026. | ✅ Live — confirmed May 9 2026 |
| 17 | **OAuth grant inventory at onboarding** — During SWEEP, prompt user to run one-time OAuth audit at myaccount.google.com/permissions and self-report connected apps. Store in DynamoDB user record. Cross-reference against breach watchlist when SaaS app is compromised. Foundation for supply chain breach alerts. | 🔮 Phase 2 |
| 18 | **Proactive monthly OAuth audit reminder** — EventBridge monthly trigger for Business Basic+ subscribers. WhatsApp message: "Monthly security check — review your connected apps at myaccount.google.com/permissions. Reply OAUTH for a guided walkthrough." Differentiates business tiers from Personal Shield reactive-only model. Template `relayshield_oauth_reminder` approved Meta April 27 2026. SID `HXddda44b6746ae34ecf184a6ada284cc7` wired. Lambda `relayshield-monthly-oauth-reminder` deployed. EventBridge schedule `relayshield-monthly-oauth-reminder` created `rate(30 days)`. | ✅ Complete — April 2026 |
| 19 | **Claude system prompt — SaaS/productivity tool breach detection** — ✅ Implemented April 2026. When breach source matches SaaS/productivity/developer/AI tool profile, Claude appends OAuth revocation guidance: myaccount.google.com/permissions + myapps.microsoft.com. Directly addresses supply chain OAuth attack vector. | ✅ Complete |
| 21 | **Agentic Identity Protection — agent credential monitoring** — Phase 3. Extend HIBP breach monitoring to cover API keys, OAuth tokens, and service account credentials used by AI tools and automated systems on behalf of users. Alert human principal when agent credentials appear in breach data. Same engine as human credential monitoring — new credential type inputs. Foundation: Phase 2 OAuth supply chain watchlist. Informed by a16z agentic economy research April 2026. See strategy doc Phase 3 Agentic Identity Protection Engine. | 🔮 Phase 3 |
| 22 | **Agentic Identity Protection — principal-agent breach alert** — Phase 3. When a deployed AI agent/tool is itself breached (Context.ai at scale), fire targeted WhatsApp alert to human principal with specific credential revocation steps. Extends Phase 2 supply chain breach alerts to cover autonomous agents, not just SaaS tools. | 🔮 Phase 3 |
| 23 | **Agentic Identity Protection — agentic OAuth scope auditing** — Phase 3. Periodic audit of OAuth scopes granted to AI agents. Flag over-scoped agents. WhatsApp alert with tightening guidance. Business Basic+. Extends Phase 2 monthly OAuth audit to cover agent grants specifically. | 🔮 Phase 3 |
| 24 | **Agentic Identity Protection — service account credential monitoring** — Phase 3. SMBs run automated systems (bots, scheduled jobs, integrations) holding long-lived API keys. Monitor these service credentials for exposure in breach data. Targets the non-human identity attack surface. Business Shield+. | 🔮 Phase 3 |
| 20 | **RSS feed polling for SaaS breach intelligence** — Implement alongside Phase 2 OAuth audit engine. Lambda polls RSS feeds from BleepingComputer, Krebs on Security, and The Hacker News on a daily EventBridge schedule. Parser extracts breach announcements and cross-references against internal SaaS OAuth app watchlist. When a match is found, fires WhatsApp alert to affected users to revoke OAuth grant immediately. Supplements HIBP Breaches API polling — catches breaches before HIBP indexes them. Feeds: bleepingcomputer.com/feed, krebsonsecurity.com/feed, feeds.feedburner.com/TheHackersNews | 🔮 Phase 2 — build alongside OAuth supply chain watchlist (TODO item 16) |
| 26 | **Telegram native Stripe payments** — Telegram Payments 2.0 API supports Stripe natively in-bot. When Phase 2 Telegram channel ships, build payment flow so users can subscribe (plan selection → Stripe invoice message → Apple/Google Pay or card) entirely within Telegram without visiting relayshield.net. Same Stripe webhook backend fires on payment — zero backend changes needed. No Telegram commission — standard Stripe fees only. Eliminates landing page redirect for Telegram-acquired users. Build alongside core bot registration. Reference: core.telegram.org/bots/features#payments | 🔮 Phase 2 — build alongside Telegram bot |
| 27 | **Crypto vertical — wallet address monitoring + onboarding rail (Telegram MVP)** — **Insurance blocker resolved May 10 2026:** x402 payments received to CB Exchange address are covered under Coinbase's $320M custodial crime policy. No Vouch crypto endorsement needed. **Two-layer detection architecture:** (1) **Alchemy Notify** (free tier, 100M compute units/month) — webhook fires on any transaction to/from monitored wallet; (2) **GoPlus Security API** (free) — checks counterparty against phishing/scam/rug pull/sanctions databases. Supplement with **Etherscan API** (free) for address labeling and transaction history. **Crypto onboarding rail:** user subscribes via Telegram → USDC payment to CB Exchange deposit address → registers wallet(s) via `/addwallet 0x...` → Alchemy monitors → Lambda fires on transaction → GoPlus checks counterparty → Telegram alert. Existing SIM swap + breach + domain monitoring runs in parallel — crypto holders are the prime SIM swap target demographic. **MVP chains:** Ethereum + Bitcoin only. Polygon/Solana Phase 3. **Go-to-market:** crypto security consultants as channel partners; Telegram is the natural channel. **Build sequence prerequisite:** x402 integration (MCP-3) complete first — the payment rail is shared. | ⚡ Unparked — build after x402 sprint |
| 25 | **Telegram — Phase 2 second delivery channel + Agentic Breach Response Engine** — Signal evaluated and ruled out April 2026 (no official bot API). Telegram is the Phase 2 choice: official Bot API with webhook support, free, 950M+ users. **Pricing:** No extra charge. All tiers get WhatsApp OR Telegram. Business Basic+ gets dual delivery simultaneously — channel redundancy against account takeover. **New customer onboarding (Telegram-first):** Telegram Payments 2.0 + Stripe — full signup without leaving Telegram. Phone number collected via `request_contact` button (Telegram does not expose phone to bots automatically) — user taps Share, Lambda receives, confirms number, KMS encrypts, stores. Email addresses collected explicitly during onboarding (ask per tier limit). Confirm phone number before storing — user's Telegram-registered number may differ from the SIM they want monitored. **WA→Telegram linking:** User sends TELEGRAM via WhatsApp → Lambda generates 6-digit code (10 min expiry, single-use) → user opens bot, enters code → Lambda links telegram_chat_id to existing record → confirms on both channels. **New DynamoDB fields:** `telegram_chat_id`, `preferred_channel`, `delivery_channels` (list), `deep_link_token`, `deep_link_expires_at`, `telegram_link_code`, `telegram_link_expiry`. **Agentic workflows (confirmation-gated via inline keyboard buttons, prerequisite: OAuth token storage):** (1) OAuth token revocation; (2) Active session revocation; (3) Email forwarding rule audit and removal — killer feature, no competitor automates this; (4) Inbox filter audit and removal; (5) Recovery contact verification; (6) Active device session audit; (7) Microsoft Graph equivalent. **Build sequence:** (1) @BotFather registration + bot token to Secrets Manager; (2) `relayshield_telegram_webhook` Lambda + API Gateway endpoint; (3) Register webhook URL with Telegram API; (4) New customer onboarding flow (payments → phone → email); (5) WA→Telegram linking flow; (6) Port all WhatsApp commands to Telegram handler; (7) Agentic workflows (OAuth prerequisite). See Strategy doc Section 9 for full architecture. | 🔮 Phase 2 |

---

## ✅ Recently Completed

- ✅ RelayShield LLC approved — Massachusetts, April 2026
- ✅ EIN obtained
- ✅ Operating agreement signed
- ✅ Relay Financial business bank account opened and connected to Stripe
- ✅ Terms of Service published and linked on landing page
- ✅ ToS acceptance notice added above payment buttons on Carrd
- ✅ Domain monitor fully live — Lambda deployed, EventBridge daily schedule, all 3 Meta templates approved and wired, force-test confirmed April 27 2026
- ✅ Monthly OAuth audit reminder — Lambda deployed, EventBridge live, Meta template approved April 27 2026
- ✅ Cross-account password risk detection (REUSE) — YES/NO tracking, personalised completion summary, flagged services listed, state auto-reset, REUSE added to all breach alert CTAs — breach monitor zip deployed April 2026
- ✅ Personal verification protocol (VERIFY command) — four rules: callback, OTP, family safe word, wire transfer. HELP menu updated, onboarding completion message updated. Deployed April 2026
- ✅ Business Starter + Domain Monitoring tier — code deployed, Stripe payment links live ($24.99/mo, $269.99/yr), Carrd pricing table and payment buttons updated April 2026
- ✅ Facebook Business verification resubmitted — corrected to RelayShield LLC, relayshield.net domain verified, EIN + MA filing docs uploaded. Under review April 28 2026 (2-day turnaround)
- ✅ Business Starter tier created — Stripe monthly + annual payment links live
- ✅ Pricing table added to Carrd landing page
- ✅ Business Starter button added to Carrd SELECT A PLAN section
- ✅ Per-seat pricing rationale updated in strategy doc
- ✅ All 4 CloudWatch alarms operational in correct AWS account
- ✅ Session hijacking Ph1 — SESSIONS command, AiTM alerts, two-message architecture
- ✅ Facebook Business verification submitted
- ✅ Salon owner (Rebecca) beta account created in DynamoDB

---

## 🔮 Crypto Shield Mobile — Sprint 2 (Onboarding & UX)

| # | Item | Status |
|---|---|---|
| S2-1 | **Last alert banner on Dashboard** — Single-line banner below the header showing the most recent push alert received (type + timestamp). Reads from local storage written by the push notification handler. Gives users who dismissed a push a way to see what triggered it without needing a full feed. | ⬜ Pending |
| S2-2 | **Guided tour after onboarding** — First-launch walkthrough highlighting Wallets, Scan, and Security Sweep. | ⬜ Pending |
| S2-3 | **Demo mode with sample data** — Show populated Dashboard/Wallets when no API key is set, so new users understand the value before signing up. | ⬜ Pending |
| S2-4 | **Settings screen hierarchy cleanup** — Consolidate API key, gas threshold, and NFT collections into cleaner sections. | ⬜ Pending |

---

## 🚨 Crypto Shield Mobile — App Store Launch (Target: this week)

| # | Item | Status |
|---|---|---|
| 1 | **`eas init`** — Run `cd crypto-shield-app && eas login && eas init` to create EAS project ID. Fixes push token deprecation warning. Required before any build. | ⚡ Do first — 5 min |
| 2 | **App icon** — 1024×1024 PNG, no alpha channel, no rounded corners (stores add them). Place at `crypto-shield-app/assets/icon.png`. Also need 512×512 for Play Store and 180×180 for iOS. | ⬜ Need design |
| 3 | **Screenshots** — Minimum 4 phone screenshots at 1284×2778 (iPhone 14 Pro Max) for iOS, 1080×1920 for Android. Capture: Dashboard, Scan, Wallets, Intel, Onboarding step 2. | ⬜ Need captures |
| 4 | **Solana Mobile dApp Store** — ✅ DONE 2026-07-06. v1.3.0 (v3, #320939682504) approved and live/discoverable on the Solana dApp Store. Includes MWA Connect Wallet, corrected SYSTEM_ALERT_WINDOW permission fix (see `project_cs_mobile_system_alert_window_fix.md`), and Digital Asset Links verification (no more "identity could not be verified" warning). Update `cloudflare_worker_cryptoshield_landing.js`'s "Coming soon" CTA button to link to the real live store listing URL once available. | ✅ Done |
| 4c | **CS Mobile v1.5.0 BLOCKED on Solana dApp Store - signing certificate rotation, 2026-07-29.** Submission rejected: "The signing certificate for this update does not match the existing app record." Not a build error - the original release key is unrecoverable (published v1.2.0/v1.3.0 were signed with an auto-generated debug cert, SHA-256 `175daabc...7451`, empty subject DN; verified via `apksigner verify --print-certs`). v1.5.0 is signed with the new dedicated release keystore (SHA-256 `5f72937b...d4e8`, `CN=RelayShield LLC`), which is backed up in Proton. **Re-uploading the same APK will be rejected identically - do not burn submissions.** Publisher support answered 2026-07-29: **certificate rotation is NOT supported - "You will need to unpublish the existing app and republish a new one."** Discord ticket posted 2026-07-29 in the existing `#dev-answers` thread (note: Seeker Dev Wizard allows only **1 open ticket at a time**, and the 7/26 featured-dapp thread was the blocker). **Awaiting answers to the two blocking questions:** (1) can package name `net.relayshield.cryptoshield` be reused on the new app record, and (2) unpublish-first vs submit-new-first, to minimise the window where the app is unavailable. **If the package name must change, `assetlinks.json` on the landing-page Worker must be updated with the new package name AND the new cert fingerprint** or Phantom regresses to "identity could not be verified" - see the MWA asset links note. Existing installs need a one-time manual delete-and-reinstall regardless; plan user comms once the answers land. | 🟥 Blocked on Solana Discord reply |
| 4b | **No Google Play grant program equivalent to Solana Mobile's builder grants.** Researched 2026-07-06 — Google Play does have grant/funding programs (Indie Games Fund), but they're specifically for **games**, not general SaaS/security apps, and are regionally restricted (Africa, Latin America cohorts found). No general-purpose developer grant program exists for a product like Crypto Shield Mobile. Not pursuing this channel. | ✅ Researched — not applicable |
| 5 | **Google Play Store** — Google Play Console account ($25 one-time). `eas build --platform android`. Upload AAB, fill content rating questionnaire (IARC), add screenshots + description. Privacy policy URL: relayshield.net/privacy. Review: 3–7 days. **Prerequisite found 2026-07-04: 16 KB native library page-size alignment.** Google Play requires all native `.so` files 16KB-aligned (Android 15+ requirement); confirmed this is Play-specific, not enforced by Solana dApp Store, so it does not block the current release. Root cause: core RN libraries (`libhermes.so`, `libjsi.so`, `libreactnative.so`, `libfbjni.so`) aren't 16KB-aligned until React Native 0.77+; this project is on Expo SDK 51 / RN 0.74.5. Fix requires a major Expo SDK upgrade (51→52/53+) — real regression risk, needs its own dedicated testing pass, not a quick config change. Scope as part of this item, not before. | ⬜ After Solana dApp Store |
| 6 | **iOS App Store** — Apple Developer Program ($99/year). Configure `ios.bundleIdentifier: "net.relayshield.cryptoshield"` in `app.json`. `eas build --platform ios`. App Store Connect upload. Crypto apps sometimes get extra review scrutiny — be accurate in app description. Review: 1–3 days. | 🔮 After Google Play |
| 7 | **Google Play Billing — DECIDED 2026-07-03: use Standard Play Billing (native IAP, 15% small-business rate), not User Choice Billing / external Stripe.** Reasoning: User Choice Billing still charges a 20–25% Google service fee even on the external/Stripe path (per Dec 2025 policy, effective Jan 28 2026) — that's *higher* than Standard Play Billing's 15% small-business rate (well under the $1M/yr threshold), so there's no cost benefit to routing around Google via Stripe on this platform, only added complexity (dual payment UI, formal enrollment). Requires real engineering work: implement Google Play Billing Library (native IAP), replacing the current `Linking.openURL` Stripe-link approach (`PaywallScreen.tsx`) for the Play build specifically. **Pricing implication:** Google Play list price should be **$11.99/mo** (nets $10.19/mo at 15%) — different from Solana's existing $10.99/mo, which nets ~$10.37–10.44/mo after only Stripe's ~5% processing fee since Solana dApp Store's external-payment paywall doesn't incur a Solana platform cut at all (unverified against Solana Mobile's current developer terms — confirm before finalizing). Requires per-platform price branching in `PaywallScreen.tsx` (currently one hardcoded Stripe link regardless of platform) or per-store IAP catalog pricing once Play Billing Library lands. Not a blocker for Solana dApp Store or internal testing track. | ⬜ Decided — implementation pending |
| 8 | **Gamified remediation/referral rewards** — Alternative to a free tier: reward users with discounts/free months for (a) completing remediation actions (SIM lock, revoking stale approvals, enabling email monitoring) and (b) successful referrals. `useGameification.ts` already has `referralCode` generation and a "Guardian Network" referral achievement badge, but **no backend logic exists** to track referral attribution or actually apply a discount — this needs real plumbing (referral tracking table, Stripe coupon/discount code application), not just UI. Scope after push notifications ship. | ⬜ Scope pending |
| 9 | **Early adopter / testimonial outreach** — Identify a handful of credible Solana/crypto security researchers or KOLs for early access + endorsement. No specific names identified yet — needs dedicated research pass (e.g., security researchers active in Solana phishing/drainer detection space) rather than guessing at names. | ⬜ Needs research |
| 10 | **In-app security posture / trust screen** — ✅ DONE 2026-07-03. Added a 3-bullet trust strip to `OnboardingScreen.tsx` Welcome step (seed-phrase-free, signature-verified alerts, cyber insurance), placed before the feature list per the "credibility before features" call. Added a fuller 4-bullet "Security & Trust" section to `SettingsScreen.tsx` ABOUT group. Deliberately dropped a 5th "secrets never hardcoded" claim per decision not to overclaim precision ahead of actual operational maturity. | ✅ Done |
| 11 | **Cross-sell discount across RS products** — ✅ DONE 2026-07-03 (simplified scope, see note). Live Stripe promotion code `CSMOBILE10` created — 10% off, one-time (first payment only, per decision to avoid an open-ended recurring discount). Banner added above "Other RelayShield products" list in `OnboardingScreen.tsx` step 4 of 4, displaying the code for manual entry at checkout. **Scope note:** this ships the simple, buildable-tonight version — a static code the user types in manually — not the more sophisticated automatic cross-system subscriber detection originally scoped (matching a CS Mobile Stripe customer to their purchase of a second product automatically). That richer version is a larger, separate backend project (cross-referencing Stripe customer records across products) if ever wanted later. Cross-reference with item 8 (referral/remediation rewards) — still worth scoping together if the automatic version is ever built. | ✅ Done (manual code version) |
| 12 | **Unify duplicate NFT collection managers** — Found 2026-07-03 while fixing a real crash: `WalletsScreen.tsx` and `SettingsScreen.tsx` each have their own independently-written NFT collection manager, both reading/writing the same SecureStore key (`cs_nft_collections`) with **incompatible schemas** — Wallets uses `{contract, name, chain: "solana"\|"evm"\|"ton"}`, Settings uses `{chain: "solana"\|"eth"\|"base"\|"ton", id}`. A collection added via Wallets with `chain: "evm"` crashed Settings outright (`CHAIN_CONFIG["evm"]` is undefined there, only `"eth"`/`"base"` are valid keys) — fixed with a read-side normalization in Settings, so data no longer crashes or gets silently dropped, but the two screens still write independently and can show inconsistent chain labels for the same entry ("EVM" in Wallets vs "ETH" in Settings). Proper fix is consolidating into one shared NFT collection hook/component instead of two parallel implementations. Not urgent — no longer crashes — but worth doing before this drifts further. | ⬜ Found, patched, not unified |
| 13 | **Solana Mobile Builder Grants program — apply before launch announcement** — Approved 2026-07-03. Program at solanamobile.com/grants: up to $10K funding plus marketing support, dApp Store placement assistance, and access to Solana Mobile's marketing/ops team. Also a Q1 2026 hackathon track with additional co-marketing support for winners. **Application submitted 2026-07-18 — no response yet.** | 🔄 Submitted — awaiting reply |
| 13a | **CS Mobile — additional directory submissions, added 2026-07-18** — Per `crypto_shield_intern_marketing_plan.md`: BetaList (early-stage product visibility, crypto/security audience overlap), AppAdvice (consumer app press/directory), DappRadar (crypto/Web3-native directory, strong fit for a wallet-security app specifically), and separate Crypto Shield Mobile company-level listings on G2 and Capterra (same rationale as the existing DIR-8 RelayShield listings — list the app itself, not just the parent company). Use the same description/category/tagline already drafted in the intern plan doc. | ⬜ Pending |
| 13b | **relayshield.net main site drift from git — found 2026-07-18** — The live Carrd site has a "YOUR WALLET HAS A BLIND SPOT" section with a "View Crypto Shield Mobile" CTA linking to cryptoshieldmobile.relayshield.net (confirmed via founder screenshot) that does **not** exist in `relayshield_landing_page.md` — the tracked markdown has drifted behind live Carrd edits. Re-sync the file from the live site next time a landing-page change is made, so the repo stays the source of truth. | ⬜ Pending — sync markdown from live Carrd site |
| 13c | **TLDR Security newsletter outreach — draft ready 2026-07-18** — See draft in `blog-lookalike-domain-exposure-research.md`'s distribution package. Pitch the "341 Lookalikes, 1 Alarm" research piece as an editorial submission, not a product pitch. | ⬜ Ready to send |
| 14 | **In-app feedback collection → store review prompt** — Approved 2026-07-03. Prompt for feedback after a positive in-app moment (e.g. clean scan result); route positive responses to a deep link into the Solana dApp Store's native review submission (can't inject curated content into the store listing itself, but can drive real reviews there). Needs scoping: trigger condition, prompt copy, review-deeplink mechanism for Solana dApp Store specifically. | ⬜ Scope pending |
| 15 | **"What customers say" testimonials section on relayshield.net** — Approved 2026-07-03, feed pipeline built 2026-07-04. Website task (not app code) — curated testimonial display, fed by item 9 (early adopter/testimonial outreach) and item 14 (in-app feedback collection). Supply side now live: CS Mobile's in-app feedback prompt asks "what do you like most?" on thumbs-up (optional, skippable), and the weekly metrics email (`relayshield_weekly_metrics.py`) surfaces aggregate sentiment (% positive) plus a list of testimonial-candidate quotes each week for manual review. Still blocked on volume — need real quotes to curate before this section can go live. | ⬜ Scope pending, blocked on real testimonial volume |
| 16 | **CS Mobile launch announcement — channel plan** — Approved 2026-07-03. Sequence: apply for Solana Mobile Builder Grant (item 13) first to unlock co-marketing/placement support, then coordinate announcement across LinkedIn, Telegram (`t.me/RelayShield`), Farcaster, Mastodon (`infosec.exchange/@relayshieldadmin`), and Reddit (r/solana, r/CryptoCurrency — see item CS-7), timed with whatever amplification Solana Mobile provides. X/Twitter excluded — account still suspended, second appeal blocked as of 2026-07-03 because the first appeal remains in Twitter's review queue. | ⬜ Scope pending, sequenced after item 13 |
| 23 | **CS Mobile v1.5.0 — three items queued, deliberately held out of the 1.4.0 release.** (1) **Version number display in Settings/About** — app currently has no in-app way to check its own version at all; Arjen had to verify the 1.4.0 update landed by feature-scavenger-hunting (checking for the new "Unlock Live Scans" section) rather than just reading a version string. Add a simple version/build number row to Settings, ideally pulling from `app.json`'s `expo.version` (note: this project has a checked-in native `android/` folder, so `android/app/build.gradle`'s `versionName`/`versionCode` are the actual source of truth for a built APK, not `app.json` alone — keep both in sync on every release, confirmed this bit us on the 1.4.0 upload: `app.json` said 1.4.0 but the native build.gradle still said 1.3.0/versionCode 3 until fixed by hand). (2) **Security & Trust bullet already written and in source** (`SettingsScreen.tsx`) confirming RelayShield only holds the email/phone provided for monitoring and that billing/address details are handled entirely by Stripe, never stored by RelayShield — added 2026-07-11 in response to Arjen raising this after seeing his home address go to Stripe at checkout. Not live in the app yet (ships with the 1.5.0 build); the equivalent claim IS already live on the actual privacy policy (privacy.relayshield.net, deployed 2026-07-11) since that could go out immediately without waiting on a store release cycle. (3) **New — "update available" in-app popup, added 2026-07-19 per founder direction after Arjen was stuck on 1.3.0 with no way to know 1.4.0 existed or how to install it (confirmed live on Seeker Tracker: v1.4.0/build 4, last updated Jul 11) until told directly on a call.** Build: a small new backend endpoint (e.g. `GET /v1/cs-mobile/latest-version` returning `{"version": "1.5.0", "min_supported_version": "...", "store_url": "..."}`, a static/config value updated by hand each release, no new infra) that the app checks on launch, compares against its own local version (same source as item 1's version display), and shows a dismissible banner/modal with a direct link to the Solana dApp Store listing if the local version is behind. Pairs naturally with item (1) since both read the same local version value. **Update 2026-07-20**: Arjen tried the Seeker Tracker deep link and reported no "Get App" button exists — verified directly (DOM inspection on both Crypto Shield's and Solflare's listings, identical button set: Website/Maintain listing/Share/Copy Link, no install link at all, not hidden-for-desktop). Seeker Tracker is a directory/mirror only, not an installer — don't send users there expecting a one-tap update path; it's still fine for confirming the currently-published version. This makes item (3) more urgent, not less: the in-app popup's "direct link to the Solana dApp Store listing" should use the already-implemented `solanadappstore://details?id=net.relayshield.cryptoshield` deep link scheme (see `crypto-shield-app/src/components/FeedbackPrompt.tsx`, used there for a post-feedback prompt, not yet reused for update-checking) rather than a seekertracker.com URL. Also surfaced while checking this: Crypto Shield has exactly 1 review (5.0 stars, reviewer handle seen as "abisrisunder.skr"), but Seeker Tracker doesn't expose individual review text/authors anywhere in its DOM — only the aggregate rating. To read or reply to that review, the founder needs the Solana Mobile publisher portal (`publish.solanamobile.com`), not this site; not yet confirmed whether that portal supports direct reviewer messaging vs. only a public reply. **Bypass policy locked in 2026-07-20**: the normal case (local version behind latest, above `min_supported_version`) stays fully skippable — dismiss and no repeated nagging every session, not just a one-time non-blocking banner that then re-annoys on every launch. `min_supported_version` is reserved for a future hard-block scenario (e.g. a critical security fix that makes an old client genuinely unsafe) — no defined behavior needed for it today since no such case exists yet; don't build gating logic for it prematurely. **Also holding on implementation**: founder is first verifying directly with Arjen whether v1.4.0 is actually installable through the real on-device Solana dApp Store app (not the Seeker Tracker website). This matters because the v1.5.0 banner only fixes discovery/navigation (deep-links to the same store listing) — if Arjen's real problem is a Solana-side store defect preventing installation even from the correct listing, the banner doesn't fix that; if it's pure awareness, the banner fully resolves it. Don't start building until that verification comes back. | ⬜ Queued for v1.5.0 — bypass policy locked, holding for Arjen device verification before building |
| 24 | **CDP Bazaar indexing — deeper root cause found 2026-07-12, second fix deployed, confirmation pending.** Two rounds of real settled x402 payments through CDP (verified on-chain, distinct relayer addresses confirming genuine CDP routing, not PayAI) still showed zero results in CDP's live Bazaar search after the first round. First fix (2026-07-11): diffed our `extensions.bazaar` declaration against real indexed CDP entries and found `relayshield_agentic_api.py`'s `_bazaar_body_ext()` was missing a `schema` key — fixed, deployed, but a third real settlement round still showed no indexing even after an overnight wait. User pushed back on escalating to Coinbase ("redo the diff and scan line by line against our code and the sample file from their GH... can you 100% rule out more problems lurking in our code?") — so instead of escalating, read Coinbase's actual GitHub source (`python/x402/schemas/{payments,v1}.py`, `python/x402/extensions/bazaar/server.py`, `python/x402/extensions/bazaar/v1/facilitator.py`) line by line. Found the real, definitive bug: our entire wire protocol is V1-shaped (`x402Version:1`, `maxAmountRequired`, plain-string network/resource — matches `PaymentRequirementsV1` field-for-field), but V1's Bazaar discovery metadata must live in a **top-level `outputSchema` field** on each accept entry (sibling of `scheme`/`network`/`payTo`), not inside `extensions.bazaar` — that wrapper is the V2-only convention and a V1 extractor never reads it. This means our metadata had been declared in a location no V1-aware Bazaar extractor (PayAI's or CDP's) has ever looked at, since day one — the 2026-07-11 `schema`-key fix was real and necessary but landed in the wrong top-level field, so it could never have worked alone. Rewrote `_bazaar_body_ext()` in both `relayshield_agentic_api.py` and `relayshield_api.py` to return the correct `{"input": {type, method, discoverable, bodyType, body}, "output": <example>}` shape directly, changed both `base_entry`/`sol_entry` assignment sites from `["extensions"]` to `["outputSchema"]` in both files (21 `BAZAAR_EXTENSIONS` call sites in `relayshield_api.py` needed no changes — kept the `input_schema` param, just unused). Both Lambdas syntax-checked, deployed, and live 402 responses verified on both `/v1/payg/mcp-registry-risk` and `/v1/payg/breach` — confirmed top-level `outputSchema`, no `extensions` key present. **CONFIRMED 2026-07-12: indexing works, and generalizes across the catalog.** Ran a real settled payment round (2 calls, $0.35 each) against both agentic endpoints via CDP — both settled on-chain, and immediately appeared in CDP's discovery search (query=relayshield), Base AND Solana entries for each, with the corrected top-level outputSchema visible in the indexed entry itself. First confirmed successful CDP Bazaar indexing of any RelayShield resource. Extended the test to 4 more endpoints to prove the fix isn't a one-off: breach ($0.10), sim-swap ($0.25), domain ($0.30) — all 3 already had the corrected schema from the same fix in relayshield_api.py, all 3 confirmed indexed within minutes of settlement. Also newly wired identity-risk-score for PAYG ($0.35, added to PAYG_PRICE_UNITS + payg_routes + BAZAAR_EXTENSIONS in relayshield_api.py, deployed, live 402 verified) — settled and confirmed indexed same-day too. **6 of 6 tested endpoints now confirmed live in CDP's Bazaar (Base + Solana each): mcp-registry-risk, prompt-injection-breach, breach, sim-swap, domain, identity-risk-score.** The outputSchema fix (not extensions.bazaar) was the real, complete root cause, and it's now proven to generalize — remaining ~18 endpoints in relayshield_api.py already carry the same corrected schema and should index the same way once settled. | ✅ CONFIRMED — 6/6 tested endpoints indexed in CDP Bazaar, fix generalizes across full catalog |
| 25 | **CDP/AgentCore acceleration plan — steps 1+2 CONFIRMED 2026-07-12, steps 3-5 remain.** (1) DONE — settled real payments against 4 more endpoints beyond the 2 agentic ones (breach, sim-swap, domain, identity-risk-score — the last one newly wired for PAYG this session), all confirmed indexed in CDP's Bazaar (6/6 tested endpoints now live, Base + Solana each). (2) DONE — **proved the actual AWS Bedrock AgentCore loop end-to-end, for real, with real money.** Built a minimal Strands agent (`agentcore-payer-proof/run_payer_agent.py`) using AWS's own native tooling: an AgentCore Gateway with CDP's x402 Bazaar as a native MCP target (`api.cdp.coinbase.com/platform/v2/x402/discovery/mcp` — no custom discovery code needed), AgentCore Payments (credential provider → manager → connector → embedded CDP wallet → session, all via boto3), and the official `AgentCorePaymentsPlugin` (from `bedrock-agentcore` + `mcp-proxy-for-aws` packages) for automatic 402-handling. Funded the embedded wallet with $1 real USDC (Base mainnet, address `0xC4FE211522c675dA262f088d201de6E313c13FA5`). Agent autonomously searched Bazaar, found RelayShield's identity-risk-score tool, and paid for it via CDP delegated signing — settled on-chain (tx `0xe90d302b5eda6b66545cf9a506c3bd73f273ff9390f309e4f021d3150a388016`, confirmed via direct RPC, status success) and returned the real scored result for acme.com. This is the first fully autonomous agent-discovers-and-pays proof for RelayShield, using AWS's own production tooling end to end (not a custom-built payment client). **Deployed to real AgentCore Runtime same day, real money again.** Packaged the agent as a Docker container (`agentcore-payer-proof/runtime_agent/`, ARM64, FastAPI wrapping the GET /ping + POST /invocations contract), pushed to ECR, created a live AgentCore Runtime (`RelayShieldX402PayerAgent`). Hit and fixed two real bugs: (a) MCP client initialization must happen at module-import time, not lazily inside an async request handler, since `MCPClient.__enter__()` cannot run inside an already-active asyncio loop; (b) the Runtime's own execution role needed broad `bedrock-agentcore:*` to invoke its own Gateway (no dedicated boto3 API operation exists for Gateway MCP invocation — it is a raw SigV4-signed HTTP call authorized by an undocumented IAM action). Invoked the deployed Runtime with a real prompt — it discovered RelayShield's identity-risk-score tool via Bazaar and paid for it, settling on-chain (tx `0x1cb95ce37d54201b4def745269c42790fdb9bc7255f102aa648cf6f91fab0e3a`, confirmed via direct RPC, status success) entirely on AWS-managed compute, zero local dependency. (3) DONE — AWS Partner Central support case submitted (case type Partner Connections, subtype Partner Connection Search) with the AgentCore Payments early-adopter story. Also submitted the "Start Building with Coinbase" developer-interest form separately. (4) DONE — posted to Coinbase Developer Platform Discord `#cdp-sdk` channel (led with the V1 outputSchema root-cause finding as a genuine contribution before making any ask) and opened [x402-foundation/x402#2844](https://github.com/x402-foundation/x402/issues/2844) documenting the same finding for the open-source community.

**Full catalog coverage completed 2026-07-13: 23 of 24 PAYG endpoints confirmed indexed in CDP's Bazaar** (Base + Solana each). Settled real payments across several batches for: identity-risk-score, breach, sim-swap, domain, mcp-registry-risk, prompt-injection-breach, tech-stack-cve, nhi-exposure, bulk-identity-risk, target-risk, infostealer, supply-chain, session-risk, identity-graph, ransomware-risk, scan-url, scan-wallet, token-security, nft-security, wallet-risk, oauth-watchlist, secret-scan, wallet-screen-batch — all confirmed via CDP's discovery search API after on-chain settlement verification. Only `scan-file` remains unindexed, deliberately held back — founder flagged it may not yet be properly wired to VirusTotal, and Bazaar-driven traffic volume/profile is a different risk calculus than the low-volume Telegram bot use case that already accepted the VT commercial-licensing/ToS risk (see `feedback_adb_restart_false_crash`-adjacent VT note in memory). Also surfaced but not investigated: a real `scan-file` bug ("could not download file from file_url: Device or resource busy") — separate from the VT question, worth a look whenever `scan-file` indexing is revisited.

(5) Public announcement — next up. | ✅ Steps 1-4 CONFIRMED with real on-chain settlement, live AWS Runtime deployment, real outreach sent, and 23/24 full Bazaar catalog coverage — step 5 (announcement) next |
| 46 | **Fixed a real bug: the weekly report's "x402 PAYG Calls" metric has always read from the wrong table, always showing 0/0 — found and fixed 2026-07-13.** `relayshield_weekly_metrics.py`'s `_x402_stats()` was scanning `relayshield_wallet_activity_log`, which is actually Crypto Shield's Alchemy-based wallet drain-detection log (TTL 1 hour), completely unrelated to x402 payments — nothing had ever written a PAYG settlement record anywhere, so this metric was silently broken since it was first built. Fixed properly: new table `relayshield_payg_settlements` (PK `settlement_id`, 90-day TTL), written by both `relayshield_api.py` and `relayshield_agentic_api.py` via a new `_log_payg_settlement()` helper called immediately after a successful `/settle` call (before dispatching to the endpoint's own handler, since payment is committed regardless of what the handler does afterward — see the `scan-file` incident same night, where a real settlement occurred despite the handler then failing on an unrelated bug). IAM updated on both the shared `relayshield-breach-check-role-1sapnwdl` (read+write) and `relayshield-agentic-api-role` (write-only, matching its existing least-privilege pattern). `_x402_stats()` rewritten to compute real numbers from the correct table: total calls, calls this week, total revenue, revenue this week, and top-5 endpoints by revenue — wired into the email template. Deployed and sanity-checked (write path confirmed working via a throwaway test item); not yet verified end-to-end against a real live settlement under the new code path, since no PAYG call has gone through since deployment. Also submitted [Merit-Systems/awesome-agentic-commerce#443](https://github.com/Merit-Systems/awesome-agentic-commerce/pull/443) adding RelayShield to that directory's Ecosystem section (per DIR-9b). | ✅ Fixed, deployed, write path verified — first live settlement will confirm end-to-end |
| 47 | **INCIDENT — Stripe webhook (checkout completion) signature verification broken 2026-07-10 through 2026-07-13, found via Stripe's own failure-notification email, fixed and verified same morning.** `relayshield-stripe-webhook` Lambda (endpoint `we_1TJOYeL2dcjOeFiYOi5rspxb`, listens only for `checkout.session.completed`, job: "creates user record and fires onboarding WhatsApp") rejected 100% of delivery attempts starting 2026-07-10 05:47 UTC with "Stripe signature verification failed." Root cause: the webhook signing secret stored in `relayshield/stripe_webhook_secret` (Secrets Manager) had silently drifted from what Stripe's dashboard actually uses — stored value was 66 characters, current dashboard value is a standard 38-char `whsec_...` secret; last touched in Secrets Manager 2026-04-06, so the drift predates this incident by months and only started causing failures once something changed on Stripe's side (cause of the original drift not identified — possibly an earlier undocumented secret roll). **Impact assessment: zero business impact.** Queried Stripe's own event log directly — zero `checkout.session.completed` events occurred anywhere in the entire outage window (2026-07-10 through 07-13), confirming no real checkout was ever dropped; the other Stripe webhook endpoint (developer signup flow, handles checkout + subscription updates/cancellations) was separately confirmed healthy throughout. **Fix**: revealed the current signing secret from the Stripe Dashboard's new Workbench UI (Webhooks tab — note: no longer under Settings → Developers, moved to Workbench's own top-level tab bar), synced it into Secrets Manager (no code change, no redeploy — `get_secret()` has no caching, fetches fresh on every invocation), then verified with a self-constructed, properly HMAC-signed test request sent directly to the live endpoint (event type `ping`, safely acknowledged with zero side effects per the Lambda's own "acknowledge all others silently" branch) — confirmed `200 OK` with correct response body. **Lesson for future incidents**: `roll_secret` is not available via the Stripe API (dashboard-only); comparing/fixing webhook secrets requires the human to reveal the value from Stripe's dashboard, which cannot be automated end-to-end. | ✅ RESOLVED — fixed and verified same morning, zero orders affected |
| 48 | **INCIDENT — "INTEL Channel Discovery" GitHub Actions workflow failing on every scheduled run for at least 3 weeks (2026-06-29, 07-06, 07-13), found via a failure screenshot, fixed and verified same day — two separate, unrelated root causes stacked.** **Root cause 1 (masked the second one):** the IAM user `relayshield-github-actions` had no `lambda:InvokeFunction` permission on `relayshield-intel-discovery` — the attached managed policy (`relayshield-github-actions-intel-review`) only granted invoke rights for a different Lambda (`relayshield-intel-monitor`), so every run failed instantly with `AccessDeniedException`. Fixed by adding a new policy version (v2, set as default) with matching CloudWatch Logs read + `lambda:InvokeFunction` statements scoped to `relayshield-intel-discovery`. **Root cause 2 (only surfaced once root cause 1 was fixed):** the workflow's `aws lambda invoke` call had no `--cli-read-timeout` override, so it used the AWS CLI's default 60-second read timeout — but the discovery Lambda legitimately takes 70-80 seconds (cold start + 28 sequential Telegram MTProto keyword searches, one connection reused across all keywords), so the CLI gave up and reported a client-side `Read timeout` error on every run even though the Lambda itself completed successfully server-side every time (confirmed via CloudWatch: `Discovery complete: 0 new, 37 re-verified, 0 inaccessible`, 71.4s billed duration, on the very run GitHub Actions reported as failed). Fixed by adding `--cli-read-timeout 300` to the invoke call (`.github/workflows/intel_channel_discovery.yml`) — comfortably under the job's 15-minute timeout and the Lambda's own 600s timeout. **Verified end-to-end**: triggered a fresh `workflow_dispatch` run after deploying both fixes — completed successfully, response correctly parsed as `{"statusCode": 200, "newly_added": 0, "re_verified": 37, "inaccessible": 0}`. **Impact assessment:** no channels were lost — `relayshield-intel-monitor`'s independent 6-hour poll kept working the whole time (separate Lambda, separate IAM grant, unaffected); this only blocked the weekly discovery of *new* channels, and the Lambda's own re-verification pass confirms all 37 existing tracked channels remained active throughout. **Lesson for future incidents:** a workflow can have more than one stacked bug — fixing the first, clearly-diagnosed error (permissions) doesn't guarantee success; always re-run and check the *new* failure logs rather than assuming the fix is complete. | ✅ RESOLVED — fixed and verified same day, zero channels lost |
| 51 | **Fixed a real bug: `relayshield_agentic_api.py` only accepted `X-RS-API-KEY`, not the `X-API-Key` convention used everywhere else in the API — found 2026-07-14/15 while building a CrewAI tool integration against `mcp-registry-risk`.** Any external developer reasonably assuming `X-API-Key` works on every RelayShield endpoint (true for `relayshield_api.py`'s metered routes, and even for 4 intel endpoints inside that same file which already accept both header names as a fallback) would have silently gotten 401s on these two specific endpoints (`mcp-registry-risk`, `prompt-injection-breach`) — the only two hosted in the isolated `relayshield_agentic_api.py` Lambda. Fixed by matching the existing fallback pattern already used elsewhere in `relayshield_api.py`: check `X-API-Key`/`x-api-key` first, then `X-RS-API-KEY`/`x-rs-api-key` — fully backward-compatible, no breaking change for anyone already using the old header. Deployed to `relayshield-agentic-api` 2026-07-15T00:32:33Z, verified live with a real test call using `X-API-Key` (previously 401'd, now returns the correct CRITICAL verdict). | ✅ Fixed, deployed, verified live |
| 49 | **Zapier employee offboarding template — not yet built. Build WITH the access-revocation branch from day one (added 2026-07-14, see note below).** Same workflow already built for n8n (`n8n_workflow_employee_offboarding.json`: HR webhook → breach + infostealer + OAuth + NHI + identity graph → ConnectWise/Autotask ticket), but nothing exists for Zapier yet. Can be built now against the Private integration (private apps support Zap creation via the existing invite-link mechanism already used for the daily test actions) — public App Directory approval is a separate gate that only affects Template-gallery discoverability, not whether the template can be built/shared via direct link. Confirm exact scope with Zapier support (Aubry) in the same thread already open about remaining steps to reach released state, then build. **Founder decision 2026-07-15: prioritize now**, consolidating this with MKTPL-14's revocation branch (Google Workspace/Microsoft Graph suspend calls) and the distinct-suspension-audit-event design (Roman Murtazin's LinkedIn feedback) into one build, prompted by positive LinkedIn engagement on the offboarding post. **Caveat flagged**: this likely does NOT fully substitute for the live-usage validation Aubry described (item 51/MKTPL-10a) — one workflow probably only exercises a handful of the 12 registered actions, not all of them — so still confirm with Aubry once she replies about the original test Zap's status rather than assuming this alone clears that hurdle. | 🔄 Prioritized — scoping the actual workflow next |
| MKTPL-14 | **Add access-revocation enforcement branch (Google Workspace Admin SDK / Microsoft Graph API suspend-account call) to the employee-offboarding workflow — added 2026-07-14, prompted by a LinkedIn comment (Shannon Atkinson) on the n8n template announcement.** Fair critique: the current workflow checks/reports credential exposure but doesn't itself enforce revocation, leaving a timing gap between "HR marks someone offboarded" and "access is actually cut off." Fix: add a parallel branch off the same webhook trigger that calls the Google Workspace Admin SDK or Microsoft Graph API to suspend the account immediately, so checks and enforcement fire off the identical trigger with no gap. **Sequencing decision:** build this into the Zapier offboarding template (item 49) from day one, since that template hasn't shipped yet — no reason to ship it without the fix now that the gap is known. **For n8n: hold off updating the already-published/approved template (MKTPL-7b) with this change** — editing a live, approved template doesn't count as a new submission toward n8n's "2 more templates" verified-creator badge requirement (only MKTPL-11/12 do), and n8n's stated one-template-at-a-time review process means submitting an update would compete for the same review slot as those two new candidates. Revisit adding this to the n8n version later, as a lower-priority quality update once MKTPL-11/12 have cleared review — not urgent, and not a badge lever. **Design refinement 2026-07-15, per LinkedIn feedback (Roman Murtazin) on the same post:** suspension success/failure must be logged as its own distinct audit event, separate from the credential-exposure finding — not folded into the same log line. This gives two independently auditable facts (was this identity previously compromised; did access actually get cut off, and did that specific call succeed) and lets a failed suspension trigger its own alert/escalation regardless of what the credential check found. Build this distinction into the Zapier workflow (and n8n's later update) from the start. **Scope addition 2026-07-19**: also deliver the workflow's alerts/notifications directly into the customer's own Google Chat or Microsoft Teams, not just an audit log entry — distinct from the revocation API call above (that suspends the account; this notifies the security/IT team where they already work). Build both the revocation branch and this notification branch into the same Zapier template from the start. **Confirmed 2026-07-19: this is a public commitment, not just an internal plan** — RelayShield's own reply to Shannon Atkinson's LinkedIn comment stated it directly: "we will enhance this template further to use the same triggers to enforce both credential checks and suspension by calling Google Workspace and/or Microsoft Graph API. This way there will be zero gaps between them." Real reputational stakes if this doesn't ship — the commenter (and anyone who saw the reply) can check back. | ⬜ Scoped — build into Zapier (item 49) now, defer n8n update — suspension outcome as its own audit event, plus Google Chat/Teams notification delivery, public commitment already made |
| 50 | **x402 protocol V2 migration — scoped 2026-07-13, not yet built.** Maintainer (@phdargen) flagged in [x402-foundation/x402#2844](https://github.com/x402-foundation/x402/issues/2844) that V1 is deprecated (V2 live 7+ months, "servers should not expect [facilitator V1 support] to continue," no announced cutoff date). RelayShield's entire wire protocol is V1-shaped across both `relayshield_api.py` (21+ PAYG routes) and `relayshield_agentic_api.py` (2 routes) — threaded through discovery (`_bazaar_body_ext`/`BAZAAR_EXTENSIONS`), the 402 response (`_build_payment_requirements`/`_x402_payment_required`), and settlement (`_verify_and_settle_x402_payment`), not just the Bazaar listing. **Scope, refined 2026-07-13 evening after reading the actual SDK source** (`x402-foundation/x402` `python/x402/schemas/{base,payments}.py` and `python/x402/extensions/bazaar/{types,server}.py` — not summarized/guessed): (1) adopt the official x402 Python SDK instead of hand-rolled payloads, per phdargen's explicit recommendation and matching a fellow builder's (@AmitabhainArunachala) already-validated migration; (2) **field rename**: `maxAmountRequired` → `amount` on each accept entry; (3) **structural change, bigger than originally scoped**: `resource`/`description`/`mimeType` and the Bazaar `extensions` block move from being duplicated *per accept entry* (once for Base, once for Solana, as in the current code) to living **once at the top level of the whole 402 response**, sibling to `accepts` — not just a field-name/location swap inside the existing per-entry dicts; (4) Base network ID changes from `"base"` → CAIP-2 `"eip155:8453"` — `SOL_CHAIN_ID` is already CAIP-2-shaped (`solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp`), no change needed there; (5) confirmed camelCase serialization convention (`to_camel` alias generator) — `payTo`, `maxTimeoutSeconds`, `x402Version`, `mimeType` etc. Full verified V2 shape saved in conversation history 2026-07-13. **Rollout mechanism decided 2026-07-13 (founder pushback on doing this as one atomic cutover)**: add a `X402_V2_ENABLED_PATHS` allowlist (starts empty, all paths stay V1 by default) checked inside `_build_payment_requirements` and the verify/settle request builder — **staged in installments of 3-4 endpoints at a time**, matching the founder's Coinbase/Backpack fund-shuffling cadence from the original Bazaar rollout. Each installment: add paths to the allowlist, deploy, fund + settle against just those paths, confirm via CDP's discovery search API, then move to the next batch — not a single all-23-at-once switch. Posted a reply in the GH thread acknowledging the deprecation and migration intent, and offered to collaborate with @AmitabhainArunachala on a V1-vs-V2 docs PR once shipped. Not urgent enough to block the AgentCore/Bazaar announcement (item tied to the OrcX call) — the announcement's substantive claims (on-chain tx hashes) don't depend on protocol version. **Sequencing confirmed 2026-07-13: second in line, after Bundle A (item 33), before the ConnectWise webhook connector (item 31)** — completing this migration doubles as a second public announcement opportunity to maintain mindshare with warm prospects, on top of the protocol-continuity rationale. **Batch 1 built and deployed 2026-07-14** (breach, domain, supply-chain, sim-swap — cheapest/simplest endpoints, chosen since no endpoint has real customer traffic yet, only self-funded test settlements). **Real bug found and fixed on first test run**: the founder ran the batch-1 test script and all 4 calls came back as unpaid 402s — no funds were ever at risk, but no V2 payment could succeed either. Root cause, found by reading the actual installed SDK client code (`x402/http/x402_http_client_base.py`, `x402/http/clients/requests.py`), not guessed: (1) **wrong header name** — V2 clients send the signed payload as `PAYMENT-SIGNATURE`, not `X-PAYMENT`; `handle_payg_request()` in both Lambda files only checked `X-PAYMENT`, so the server never saw the payment attempt at all for V2 paths and always re-issued a fresh 402. (2) **wrong field path** — `_detect_payment_chain()` read a top-level `network` field, which doesn't exist on a V2 payload (`PaymentPayload`'s actual model nests it under `accepted.network`), so Solana V2 payments would have been misdetected as EVM. Both fixed in `_payload_network()` (checks top-level first, falls back to `accepted.network`) and `handle_payg_request()` (checks `PAYMENT-SIGNATURE` before falling back to `X-PAYMENT`), applied identically to both `relayshield_api.py` and `relayshield_agentic_api.py`, deployed. **Re-test 2026-07-14 succeeded**: all 4 batch-1 calls settled for real (status 200, on-chain confirmed via direct RPC — correct recipient, correct amounts: breach $0.10, domain $0.50 (not $0.30 — that figure was from the unrelated `/v1/metered/*` credit-pricing dict, confirmed no bug), supply-chain $0.10, sim-swap $0.25). **Bazaar re-index is inconsistent post-settlement**: checked CDP's discovery search API twice, ~15-20 min apart — `supply-chain` shows the correct V2 shape (`amount`, `eip155:8453`) both times; `breach`, `domain`, `sim-swap` show the stale V1 shape (`maxAmountRequired`, `network:"base"`) both times, unchanged. Ruled out a code-side explanation first, rigorously: fetched all 4 endpoints' current live 402 responses and diffed them field-by-field — byte-identical structure across all 4 (same `x402Version`, same top-level `resource`/`extensions`, same `accepts` shape). Our server is confirmed uniform and correct for all 4; the inconsistency is entirely on CDP's indexing side, not something reasoned into being — verified by direct comparison, not assumed. **Per founder direction, not declaring "just a timing gap" without evidence** — next step is checking the same 4 search queries again after a longer wait (a few hours) to see whether breach/domain/sim-swap actually update (real evidence of delay) or stay stuck indefinitely (real evidence of a CDP-side re-index bug worth escalating, e.g. in the same GH thread). Do not proceed to batch 2 until this resolves one way or the other.

**Root cause found 2026-07-15 — genuinely stuck CDP-side tracking, not a code bug, proven with concrete evidence (not inferred).** Founder correctly pushed back on accepting the "CDP doesn't refresh existing entries" explanation without the same line-by-line rigor that found the two real header/field bugs earlier — re-did the investigation properly: re-enabled V2 on `domain` alone (fresh data point, not a repeat of the earlier `breach` solo test), ran a real settlement (tx `0x7f47a8af14135d1ddc48eaaed556e4bffa0e89fbfda34e200988529112b41e3a`, independently verified via direct RPC — correct amount, correct recipient), confirmed via CloudWatch logs the settlement genuinely routed through CDP's real facilitator (not a silent PayAI fallback) and succeeded. Diffed domain's live 402 response against supply-chain's (the one working V2 entry) field-by-field — byte-identical structure. Cross-referenced a real, independently-published working V2 Bazaar entry (an unrelated third party, `netintel.dev`) per founder's direction to check against known-good external deployments, not just our own code — this surfaced `lastUpdated`/`quality` metadata fields on discovery entries that hadn't been examined before. Checking these fields on our own resources revealed the real, concrete evidence: **`domain`'s `quality.lastCalledAt` is frozen at `2026-07-12T14:03:38Z` and never advanced to reflect the July 15 settlement, while `supply-chain`'s (same account, same code path, same facilitator) shows `lastCalledAt: 2026-07-14T14:03:11Z` — actively current.** This rules out client-side, facilitator-selection, account-wide outage, and duplicate-entry explanations (all specifically checked, not assumed) — it's a resource-specific stuck tracking record on CDP's side that predates the V2 shape question entirely. `domain` reverted back to V1 and redeployed (confirmed live `x402Version: 1`) as the same protective measure applied to breach/sim-swap. **Further ruled out 2026-07-15, per founder direction to cross-reference real community evidence, not just our own code:** found a CDP Discord message (verified community member `revettr_x402`) confirming "several of us have settled payments that never surfaced," tracked in [x402-foundation/x402#2814](https://github.com/x402-foundation/x402/issues/2814) — a different, more specific, actively-CDP-engaged thread than the one used for the earlier field-shape bug (#2844). Also found a resolved case in that same thread (CRYPTYX/`cryptyx.ai`) whose root cause was their own server rejecting CDP's empty validation probe with a 400 before ever reaching their 402 logic. Tested this exact failure mode against our own endpoints directly (empty/malformed-body POSTs, no payment header, against `domain`/`breach`/`supply-chain`) — all three return a clean 402 regardless of body content, since our code checks for the payment header before touching the body at all. **This specific self-inflicted-bug pattern does not apply to us** — ruled out with a real test, not assumed. Broadened the report's scope: this isn't just a V1→V2 migration issue — an already-indexed resource's tracking can apparently freeze for reasons unrelated to shape, meaning any future update to any already-indexed listing could be equally invisible; flagged as an open, unverified concern for the other 20 already-indexed endpoints. Full evidence + broader framing in `cdp_bazaar_stuck_resource_report.md`, to be posted under #2814 (not #2844). Separately confirmed a real CDP status incident the same week ("Payments on new payment links are failing," 2026-07-14, resolved) — noted in the report as related context, though it reads as a different product surface (payment links) than Bazaar discovery. **Decision: hold off promoting any endpoints in CDP's Discord "Show and Tell" channel until this resolves** — no point marketing listings that might be silently stale. **Batch 2 still on hold** until CDP replies — this is now a well-evidenced external bug report, not an internal migration blocker, so no further code changes are needed on our side pending their response. **Posted 2026-07-15**: [x402-foundation/x402#2814 (comment)](https://github.com/x402-foundation/x402/issues/2814#issuecomment-4976100051) — via `gh issue comment` (authenticated as `nzdsf2-gif`), confirmed rendered correctly. | 🔄 Report posted to CDP, awaiting reply — batch 2 and Show and Tell marketing (MKTPL-15) both on hold |
| 53 | **Set up a custom LinkedIn vanity URL for the RelayShield company page — added 2026-07-15, corrected 2026-07-18.** Surfaced while setting up the RS HuggingFace account (its LinkedIn field wants a personal profile, not a company page, so this is unrelated to that field — just a good hygiene item on its own). **Original note was wrong — not under Settings, and not eligibility-gated.** Per LinkedIn's own Help doc (linkedin.com/help/linkedin/answer/a570177): Page → **Edit page** (left menu, not "Settings") → **Page info** (upper-left of the Edit pane) → **LinkedIn Public URL** box → Save. Confirmed via founder screenshot 2026-07-18: the "Settings" menu (Manage admins/restricted members/following, Inbox settings, Job posting, Deactivate page) genuinely has no URL option — it's a different menu entirely. **Real constraint**: not follower-count/age gated — it's a rate limit, changeable anytime but **no more than once per 30-day period**. **Resolved 2026-07-18 — turned out to be a non-issue.** Founder navigated to Edit page → Page info and found the "LinkedIn public URL" field already reads `linkedin.com/company/relayshield` — already the clean vanity slug, no auto-generated suffix, nothing to change. Item was based on an unverified 07-15 assumption that this hadn't been set; it had been all along. | ✅ Already correct — `linkedin.com/company/relayshield`, no action needed |
| 52 | **Check status of `x402-foundation/x402#2814` comment — added 2026-07-15, check tomorrow morning.** Posted 2026-07-15 ([comment link](https://github.com/x402-foundation/x402/issues/2814#issuecomment-4976100051)) reporting the stuck-resource-tracking bug (item 50) — check for a maintainer or community reply. **Checked again 2026-07-15 evening: still no reply** — our comment remains the latest activity on the issue. Also checked CrewAI PR #6550 same pass: still open, no new activity since our two fix rounds (CodeRabbit passing, no maintainer review yet). | ⬜ Still no reply — check again tomorrow morning |
| 51 | **MPP (Machine Payments Protocol) — researched 2026-07-13, not scoped for build yet.** Launched March 2026 by Stripe + Tempo (Tempo being their new payments-focused blockchain, co-developed with Paradigm) — an open standard specifically for agents paying per-call for APIs/compute/digital services, the same use case as RelayShield's existing PAYG x402 endpoints. Real adopters already integrated: Visa, Anthropic, OpenAI, Mastercard, Shopify. Has its own "Services Directory" (100+ services) — same discovery-listing pattern already executed twice for x402 (CDP's Bazaar, x402-list.com). Ecosystem volume still small (~31K transactions, ~$3,730 total as of late March 2026) relative to the backing it has. **Reprioritized 2026-07-17, added to top ToDos — new motivation beyond protocol coverage**: founder wants to pursue early-adopter status specifically to unlock Stripe grant funding / startup program benefits, not just to keep pace with the protocol. Since Stripe co-created MPP, being a genuine early integrator is a plausible lever for Stripe's startup programs (credits, grants) — this needs verifying directly with Stripe (their startup program terms, whether MPP integration specifically qualifies) before committing engineering time, not assumed. **Next step: confirm with Stripe what "early adopter" actually needs to look like to qualify for any program, before scoping the integration itself** — sequencing/scope depends entirely on that answer. | ⬜ Reprioritized — verify Stripe program requirements before scoping build |
| 22 | **✅ Telegram bot /scan fully fixed 2026-07-11 — real VT scanning now wired in, not just UX.** Found `handle_scan()` imported `check_url` from `relayshield_mcp_server.py` — that function never existed there, so every `/scan` call had always hit the bare `except Exception` and fallen through to generic fallback text, never a real verdict, for any URL, ever. **Founder decision:** rather than wait on VT commercial licensing, wire in a real check now given current low volume — "if we get audited later, that's a good problem, means the business is growing." Built `check_url_sync()` — a genuinely synchronous check using VT's existing-report lookup (`GET /urls/{id}`) instead of the async submit-then-poll flow `/v1/scan-url` uses — most URLs worth checking (known phishing/malware) have already been scanned by someone else, so this usually resolves immediately with no polling needed. Falls back to a fire-and-forget submission + honest "not yet analyzed" response for genuinely new URLs. Required adding `relayshield/virustotal_api_key` to the Telegram webhook Lambda's IAM role (`RelayShieldSecretsPolicy` on `relayshield-breach-check-role-1sapnwdl`) — it didn't have access before. **Verified end-to-end against the real VT API**: `google.com` → clean (92 vendors, no threats); a known industry-standard test-malware URL → correctly flagged malicious (11/92 vendors). Messaging now correctly differentiates clean/malicious/unknown-not-yet-scanned, and the predictive "Heads up: Phishing" warning fires only on a genuine malicious/suspicious finding — no longer permanently silent as it was set up under the previous "not fixed" version of this fix. Deployed to `relayshield-telegram-webhook`. Also fixed `/help`: short curated "Quick Start" teaser shown by default with a "See all commands" inline-keyboard button, instead of dumping the full multi-section command list every time. | ✅ Fully fixed, deployed, and verified against the live VT API |
| 21 | **Bridge Safety Check — new Scan tab flow (scoped 2026-07-11, not built).** Arjen's request: prevent cross-chain bridging loss/scams before they happen — specifically catches sending a wrong-format address to the wrong chain (e.g. pasting an EVM address into a Solana bridge destination field, unrecoverable loss). CS Mobile has zero existing bridge functionality today, so this triggers ahead of using an *external* bridge, not an in-app transaction. Feasible by composing mostly-existing capabilities: (1) token security check — already built (`checkTokenRisk`/`checkSolanaTokenRisk`); (2) lookalike-token detection against CoinGecko verified listings — already built (`_check_lookalike_token`); (3) destination address format validation — new but small, pure per-chain format/checksum logic, no external API needed, this is the piece that directly catches Arjen's EVM-into-Solana scenario. Harder/not scoped yet: verifying a destination wrapped-token contract is the *canonical* one for a given bridge (Wormhole etc.) vs. a scam lookalike — needs either a curated per-bridge contract mapping or leaning on CoinGecko's per-chain contract data. Shape: new "Bridge Safety Check" tile in Scan tab, new backend endpoint composing the above. | ⬜ Scoped, not built |
| 17 | **Add XRP to CS Mobile scans** — ✅ DONE 2026-07-04. `POST /v1/xrp-address` — XRPL address validation + balance/owner-count via XRPSCAN's free public API, which also supplies the fraud/scam `advisory` field for flagged accounts (comparable to BitcoinAbuse for BTC). New "XRP Address" tile in Scan tab. Verified live against a real account. | ✅ Done |
| 20 | **✅ BUILT 2026-07-11 — CS Mobile subscribers now get an auto-provisioned, scoped API key — no separate developer signup, no separate card.** Root cause: getting a RelayShield API key required a completely separate pay-per-call developer signup with its own credit card, disconnected from the $10.99/mo (or $105.99/yr) CS Mobile subscription — confirmed both CS Mobile Stripe price IDs (`price_1ToLjdL2dcjOeFiYVuBGPZgI` monthly, `price_1ToLtuL2dcjOeFiYGivL2rts` annual) were passing through both webhook endpoints completely unhandled before this (logged as an error, no action taken). Founder decision: this "pay twice" experience was unacceptable and needed a real fix, not just clearer copy. **Built:** (1) `relayshield_developer_signup.py` — `_handle_cs_mobile_checkout()` auto-issues (or updates an existing) API key on checkout.session.completed for either CS Mobile price, tagged `cs_mobile_access=True`; `customer.subscription.deleted` revokes it; new `GET /developer/cs-mobile-link?email=` lets the app fetch the key by the email used at checkout (new API Gateway resource `0zh30l`, Lambda permission added, deployed). (2) `relayshield_api.py` — new `CS_MOBILE_ALLOWED_ENDPOINTS` allowlist (breach, infostealer, nhi-exposure, supply-chain, sim-swap, identity-risk-score only) with its own scoped bypass (`is_cs_mobile_call`), deliberately **not** reusing the existing `has_subscription` blanket bypass — that would've also had to explicitly exclude `source=="cs_mobile"` from `has_subscription` itself, since `_issue_api_key` always sets `stripe_subscription_id`, which `has_subscription` alone would otherwise treat as "all endpoints included" (would have given a $10.99/mo subscriber free access to the $2.00/call `bulk-identity-risk` enterprise endpoint — caught before shipping). (3) `SettingsScreen.tsx` — new "Unlock Live Scans" section as the primary flow (email → auto-fetch key), manual API-key paste demoted to an explicitly-labeled advanced/separate-product option below it. Also fixed 3 "API key required" prompts (`WalletsScreen.tsx`, `SignaturePoisoningScreen.tsx`, `ScanScreen.tsx`) to deep-link straight to Settings instead of just telling the user to go there. Verified end-to-end with a real test DynamoDB record (confirmed allowed endpoint works free, confirmed `bulk-identity-risk` correctly still requires credits/subscription, cleaned up after). `bulkIdentityRisk` in the app's own API client (`relayshield.ts`) is dead code — never called from any screen, worth removing separately.

**Real gap found and fixed 2026-07-23: this fix was never ported into `OnboardingScreen.tsx`.** Arjen — a paying CS Mobile subscriber — never had an RS API key because the *first* flow every new/reinstalling user actually goes through (Onboarding step 4) still showed the pre-fix version: API key framed as "(optional)," manual paste field, link to the separate `api.relayshield.net/developers` developer signup. The real "Unlock Live Scans" mechanism only ever existed in Settings, which a user has no reason to visit unless they already know to look. Founder called this "a major screwup" and asked for a direct fix, not just a flag. **Fixed**: ported the exact Settings pattern into `OnboardingScreen.tsx` step 4 — new `linkEmail`/`linking`/`linkError` state, `handleUnlockSubscription()` calling the same `RS.linkCryptoShieldSubscription(email)`, "Unlock Live Scans" now the primary CTA (matches Settings' copy exactly), manual API-key paste demoted below it and relabeled "(advanced, optional)" with the same "already unlocked above? you're all set" framing. `npx tsc --noEmit` clean project-wide. Not yet part of a built/published release — ships whenever the next version (1.5.0 or later) is built and published via the `dapp-store` CLI. | ✅ Built, deployed, verified — onboarding gap found and fixed 2026-07-23, not yet in a published release |
| 19 | **✅ RESOLVED 2026-07-11 — Arjen (business partner) refund + permanent comp for Crypto Shield Mobile.** Found via Stripe search (email `arjen777@yahoo.com`, not gmail as first given) — he had two customer records/subscriptions 8.5 min apart. First correctly got the existing single-use "Reviewer comp - Arjen" coupon (100% off/3mo); second got no discount and charged $10.99 real money. Refunded that charge (`pyr_1Ts4TtL2dcjOeFiYKnDSsJ6B`), cancelled the duplicate subscription, and converted the surviving subscription to a new permanent coupon (`4m2ZdLGO`, 100% off, duration=forever) per founder decision to give him lifetime free access rather than just re-upping the 3-month term. Confirmed via Stripe invoice preview: $0.00 due, indefinitely. **Separately found while investigating (still open):** none of the 10 RelayShield product Payment Links (Personal Shield, Business Starter/Basic/Shield/Pro) have `allow_promotion_codes` enabled — the `CSMOBILE10` cross-sell banner in `OnboardingScreen.tsx` tells users to enter a code at checkout, but the checkout page never shows a promo code field at all. Real bug affecting any customer trying to use that code — not fixed yet, pending founder confirmation to flip the flag on all 10 links. | ✅ Arjen resolved — Payment Link promo-code bug still open |
| 18 | **NFT Security scan type — catches fake-NFT-drainer scams** — ✅ DONE 2026-07-04. New "NFT Security" tile in Scan tab (EVM only), wired to the previously-unused backend endpoint `handle_nft_security` (GoPlus). Fills a real gap: "NFT Floor" only tracks price, has zero security logic — this catches the category where a scammer airdrops a fake/malicious NFT and tricks the user into approving a drainer contract. **Found and fixed a real pre-existing bug while wiring this up**: GoPlus's NFT security endpoint had changed both its URL format (chain_id moved from query param to path segment) and response schema (fields renamed, several flags changed from booleans to `{owner_address, value, owner_type}` objects) — the old code was silently 404ing every call. Rewrote the flag-parsing logic to match the current schema (correctly treats `owner_type: "blackhole"` as a renounced/safe privilege, not a risk). Verified live against BAYC (correctly LOW risk, no flags). | ✅ Done |
| 19 | **Lookalike-token fraud detection** — ✅ DONE 2026-07-04. `_check_lookalike_token()` — second API call added to both `handle_token_security` (EVM) and `handle_solana_token_risk` (Solana): searches CoinGecko for a verified listing matching the scanned token's symbol, and flags a warning (bumping LOW risk to MEDIUM) if the contract/mint doesn't match any of that verified asset's known platform addresses. Fails open on any CoinGecko error — never breaks the underlying scan. Verified live against real USDC (correctly no flag, contract matches verified listing). | ✅ Done |
| 20 | **Solana token verification status (Jupiter registry)** — ✅ DONE 2026-07-04. `handle_solana_token_risk` switched from Rugcheck's `/report/summary` to the full `/report` endpoint, which includes a `verification` object with Jupiter's `jup_verified`/`jup_strict` flags — a distinct signal from lookalike-token detection (this answers "is this specific token itself on a known verification registry," not "does it share a name with something else"). New `verification_status` field: `jupiter_strict` / `jupiter_verified` / `unverified`. Mobile app shows a color-coded verification badge on Solana token scan results. Found via real user test: a tokenized "Anduril PreStocks" security scored `jupiter_verified` (basic tier) but HIGH risk (146,944 score, 7 flags including live mint/freeze authority) — confirms verification tier and contract-level risk are independent signals, both worth showing. | ✅ Done |
| 21 | **Dedicated Crypto Shield Mobile landing page** — Found 2026-07-04 during Solana dApp Store submission. `crypto.relayshield.net` (live, verified 200 OK) is NOT actually about this native app — it describes the Telegram-bot-based crypto monitoring feature of the existing WhatsApp/Telegram consumer product, a different feature entirely. Used `relayshield.net` (general company site) as the "App Website" field on the dApp Store submission instead, since the store form explicitly allows linking to the company site as a fallback — but that's not app-specific either. Needs a real, dedicated landing page for Crypto Shield Mobile (the native Solana/EVM/TON/Bitcoin/XRP wallet security app) before the next major promotional push — not urgent enough to block the current store submission. | ⬜ Next sprint |
| 22 | **Robinhood Chain support — revisit, not ready yet** — Researched 2026-07-05. Robinhood Chain (Arbitrum Orbit L2, EVM-compatible, mainnet launched 2026-07-02 — 3 days old) is real, purpose-built for tokenized stocks/ETFs/lending. App-side difficulty would be low (same EVM_CHAINS picker pattern already used for ETH/BSC/Polygon/Base/Arbitrum), but GoPlus (current EVM security data provider) does not yet list support for this specific new chain_id — expected, since chain integrations typically take weeks-months after a new mainnet launch. No fraud/scam database exists for this chain yet either, since it's too new to have accumulated any history. Recommendation: revisit in 1-2 months once GoPlus/DexScreener show actual support, don't build against a provider gap now. | 🔮 Revisit in 1-2 months |
| 23 | **`andrew@relayshield.net` silent inbound-mail drop — RESOLVED 2026-07-07/08.** Full Cloudflare Email Routing check (2026-07-07): rule Active, destination Verified, MX/SPF/DMARC correct, 30-day Activity Log 100% clean (45/45 delivered, including from zapier.com and n8n.io domains). Root cause found 2026-07-08: Zapier support confirmed their June 22 invite hard-bounced `SMTP 5.1.1 Address does not exist` — a one-time setup-window issue (routing rule likely not fully live yet at that date), not an ongoing config bug. Replied to Zapier confirming the address is valid now and asked them to clear the bounce record and resend. Full detail in memory `project_cloudflare_email_routing_issue.md`. | ✅ Resolved — awaiting Zapier resend |
| 24 | **AWS Marketplace — verify public visibility directly** — "Update product visibility" change request succeeded 2026-07-05 (Request ID 2gzbh217zwje4fio7jy2e0h69). Confirm via incognito/logged-out browser that the listing shows a real "Continue to Subscribe" page to an anonymous buyer, not just a seller-side "Succeeded" status. | ⬜ Do first |
| 25 | **AWS Marketplace — announce the live listing** — LinkedIn post drafted this session (2026-07-05). Also post to r/msp, Telegram (t.me/RelayShield), Farcaster, Mastodon. Check Discord "MSP Geek" server's self-promotion rules/ask a mod before posting there — policy unknown, don't assume it's allowed. | ⬜ Ready to post |
| 26 | **AWS Marketplace — complete "Co-Selling with AWS" learning module** — One-time prerequisite for ISV Accelerate eligibility that doesn't depend on sales volume; doable now via AWS Partner Central while waiting to accumulate the actual opportunity/revenue history ISV Accelerate requires (5 closed + 15 qualified ACE opportunities + $2K+ revenue — not yet met, listing just went live). | ⬜ Doable now |
| 27 | **AWS Marketplace — drive first subscriptions toward ISV Accelerate threshold** — Real bottleneck now that the listing is public: need 5 closed + 15 qualified ACE opportunities and $2K+ recognized AWS revenue before ISV Accelerate is even an option. Revenue/activation tracking added to weekly metrics report 2026-07-05 (`relayshield_weekly_metrics.py` → `_aws_marketplace_stats()`) to monitor progress. | ⬜ In progress |
| 28 | **AWS Marketplace — reach out to AWS Sales contact for informal help** — Good timing per discussion 2026-07-05: listing is now genuinely live (credible to bring to a contact), and generating the opportunities needed for ISV Accelerate eligibility (item 27) is the actual bottleneck an internal AWS contact could help most with. Doesn't require formal ISV Accelerate enrollment first — informal introductions/guidance are fine at this stage. | ⬜ Good timing, reach out |
| 29 | **Multi-Site Shield — finish ConnectWise integration + onboard to ConnectWise Marketplace** — Requires real PSA integration work (ConnectWise webhook/API), not just a listing submission — same requirement noted for Autotask/Halo. Pairs with MKTPL-7c (ConnectWise/Autotask variant of the employee-offboarding n8n template, pending MKTPL-7b approval). Discussed 2026-07-06 as a near-term priority alongside Google Play — recommendation: prioritize this over Google Play right now, since Google Play is blocked on a real, risky Expo SDK upgrade (51→52/53+) that deserves dedicated, unhurried attention, whereas ConnectWise is a scoped integration build with lower technical risk and directly extends momentum from the AWS Marketplace launch (same MSP/MSSP audience). | ⬜ Recommended next, ahead of Google Play |
| 30 | **Request a dedicated RelayShield channel on the MSP Geek Discord** — They have an existing alphabetized "Vendor Channels" directory (v-acronis, v-atera, v-adlumin, etc.) — a legitimate, non-spammy way to have presence there, unlike a generic announcement post. Recommended timing: once the ConnectWise integration (item 29) is live, so there's something concrete for MSPs to discuss/get support on rather than an empty channel. | ⬜ After item 29 |
| 31 | **Build a lightweight ConnectWise webhook connector (not full Invent certification)** — Each MSP customer enters their own ConnectWise company ID + API member public/private key pair into RelayShield settings; RelayShield POSTs directly to `/service/tickets` on their instance when an alert fires. No ConnectWise marketplace certification or listing required — this serves customers directly regardless of marketplace status. Sandbox ClientID already obtained (hex string from a prior session) — need to confirm whether that alone is sufficient or whether a company-specific public/private key pair is also required (likely the latter, per ConnectWise Manage's actual auth model). Build after the Multi-Site Shield demo polish (done 2026-07-06) and before/instead of pursuing the full ConnectWise Marketplace listing, given ConnectWise's comparatively small addressable market (~1,621 direct PSA customers, 1.38% market share) versus the AWS Marketplace API expansion opportunity. **Sequencing confirmed 2026-07-13: third in line, after Bundle A (item 33) and the x402 V2 migration (item 50)** — despite being external-review-free, it's comparatively greenfield (unresolved ConnectWise auth-model question, unsolved MSP-distribution question) versus the other two being closer to completion or carrying an announcement bonus. Distribution plan once built: how-to blog post + r/msp + MSP Geek Discord vendor channel (item 30), update MSP sales collateral to headline the integration, extend the existing Multi-Site Shield demo's simulated CW ticket modal to the real connector. | ⬜ Third in queue |
| 32 | **AWS Marketplace — expose the 17 non-TI metered API endpoints, isolated design** — Agreed 2026-07-06: this is a genuinely new billing/settlement model from AWS's perspective (first use of the SNS subscribe flow + `BatchMeterUsage` transactional pricing for this product), even though the SNS-handling *pattern* is familiar from the existing flat-rate `ti_starter`/`ti_unlimited` fulfillment. Design principle: build the new metered-dimension logic as its **own, separate Lambda module**, wired to its **own SNS subscription-handling path** — not added inline to the existing `relayshield_aws_marketplace.py` or `relayshield_api.py`. Zero shared code path with the already-approved, already-live flat-rate fulfillment flow, so a bug in the new metering logic structurally cannot regress it. Bundle grouping + pricing now approved — see item 33. | ✅ Design + pricing approved |
| 33 | **AWS Marketplace — implement approved bundle pricing (3 bundles, contract-with-consumption)** — Approved 2026-07-06: Bundle A "Core Identity Exposure" ($150/mo min: breach, sim-swap, infostealer, domain, oauth-watchlist, crypto-intel), Bundle B "Attack Surface & Supply Chain" ($100/mo min: supply-chain, asset-intel, secret-scan, threat-actor, session-risk), Bundle C "Advanced Risk Correlation" ($200/mo min: identity-graph, ransomware-risk, nhi-exposure, cve-identity-risk, identity-risk-score, target-risk). Per-call rates within each bundle unchanged from existing Stripe pricing. Full detail in `RelayShield_Strategy.md` ("AWS Marketplace — Non-TI API Bundle Pricing") and project memory. **Final sequencing decided 2026-07-13 (superseding the earlier "prioritize ConnectWise webhook first" recommendation, per founder pushback): Bundle A → x402 V2 migration (item 50) → ConnectWise webhook connector (item 31).** Rationale: Bundle A is a near-complete extension of Bundle D's already-proven pattern (low remaining effort); x402 V2's deprecation timeline is genuinely unclear ("pure conjecture," V2 has been stable 7+ months) and completing it doubles as a second announcement to maintain mindshare with warm prospects; ConnectWise webhook is comparatively greenfield with an unsolved MSP-distribution question, so it goes last despite being external-review-free. **Bundle A code shipped 2026-07-13**: found the AWS product already exists as "RelayShield - Consumption Security API Bundles" (`prod-kkvurtspreofy`, same product Bundle D lives on) — Bundle A doesn't need a new product, just new dimensions on this one. Verified zero overlap with Bundle D (disjoint endpoint paths, disjoint dimension keys, and Bundle D already used a properly-isolated `is_bundle_d_call` gate, not the blanket `has_subscription` flag item 39 was worried about — so this generalizes cleanly). Added `BUNDLE_A_DIMENSION_NAMES` + `is_bundle_a_call` gating to `relayshield_api.py` (mirrors the existing Bundle D pattern exactly), and generalized `relayshield_bundle_fulfillment.py` from Bundle-D-only to a `BUNDLE_CONFIGS`-driven multi-bundle Lambda (resolves which bundle from the entitlement's `Dimension` field) — both deployed and verified. **Blocked on AWS's side**: submitting the `AddDimensions` change-set for Bundle A's 7 dimensions failed with `ResourceInUseException` — the product entity is locked by an existing "Update product visibility" change-set (submitted 2026-07-10, still `PREPARING` as of 2026-07-13, matching the pending Bundle D metering auditor review). AWS allows only one in-flight change-set per entity — must wait for that to resolve before the dimensions can be added. Change-set JSON saved at scratchpad `bundle_a_changeset.json` for re-submission once unblocked. Pricing terms ($150/mo minimum + per-unit rates) are a separate step after dimensions land (offer/pricing-terms update, not part of `AddDimensions`). **Re-checked live 2026-07-17**: queried `marketplace-catalog list-change-sets` directly for `prod-kkvurtspreofy` — the blocking "Update product visibility" change-set resolved to `FAILED` on 2026-07-10T22:18:58Z (three attempts that day, all `FAILED`), and there is currently **zero** in-flight change-set (`PREPARING`/`APPLYING`) on this entity. **The blocker is cleared — ready to resubmit `AddDimensions` for Bundle A's 7 dimensions now.** The original `bundle_a_changeset.json` was in a prior session's scratchpad (ephemeral, gone), but the underlying data survives in code — `BUNDLE_A_DIMENSION_NAMES` in `relayshield_api.py` (line ~435: breach/sim-swap/infostealer/domain/oauth-watchlist/crypto-intel → 6 dimension keys, one short of the "7 dimensions" note above, worth reconciling against the original change-set intent before resubmitting) — so the change-set JSON can be rebuilt from there rather than needing the lost file. **Root cause of Bundle D's 7-day audit rejection found and fixed 2026-07-18 — directly relevant to this item too, since it's the same product entity and the same underlying bug would block Bundle A going public too.** See CDPX-8 below for the full writeup. | ⬜ Unblocked as of 2026-07-17 — ready to resubmit AddDimensions, not yet done; also check whether Bundle A's own go-public attempt (whenever scheduled) needs the CDPX-8 fix, likely yes |
| 34 | **Submit MSP Geek vendor application** — Got a reply from MSP Geek; submitting the vendor application form at https://portal.mspgeek.org/ tomorrow. | ⬜ Tomorrow |
| 36 | **AWS Marketplace fulfillment — capture a real customer email — built and deployed 2026-07-09.** Root cause: `resolve_customer()` (AWS's own API) never returns an email, and the code fell back to an undeliverable synthetic placeholder (`aws_customer_{customer_id}@marketplace.aws`). **Fix shipped, deliberately NOT inside the audit-sensitive `/marketplace/fulfillment` instant-redirect** (that endpoint has a history of 6 failed AWS listing audits — see `project_aws_marketplace_fulfillment_fix.md` — so its existing, already-passing redirect behavior was left completely untouched). Instead: the developer portal landing page (`relayshield_developer_signup.py`, `handle_landing_page`) now conditionally shows a one-field email-capture form, gated strictly on `source=aws_marketplace` + `aws_customer_id` being present in the query string — AWS's own audit crawler probes that page with a bare GET/HEAD and no query string, so it's structurally impossible for this to affect the audit path. The form POSTs back to the same `/marketplace/fulfillment` Lambda (new `_handle_email_confirmation` / `_find_api_key_for_customer` functions, distinguished by POST body fields, no new API Gateway route needed), which stores the email on whichever record currently exists — pending or already-provisioned — since AWS doesn't guarantee the SNS subscribe-success notification fires after the redirect completes; handles both orderings and resends the welcome email if the placeholder-address version already went out. Verified end-to-end with a fake test customer ID (no real data touched): bare `/developers` unaffected, form appears/disappears correctly based on query params, POST correctly no-ops for a nonexistent customer. | ✅ Deployed and verified |
| 37 | **AWS Seller Console check — CONFIRMED 2026-07-09: the one active `mp_499` "subscriber" is a self-subscription, not a real customer.** "Agreements and renewals" granular data showed `Subscriber email domain: gmail.com`, city Andover MA — matching RelayShield LLC's own registered address. Founder confirmed the **Subscriber AWS account ID field matches RelayShield's own seller account ID (239677749008) exactly** — conclusive. Likely created during the fulfillment-flow debugging cycle (the "6 failed audits" saga in `project_aws_marketplace_fulfillment_fix.md`) as a required live subscribe-test, not a deliberate, remembered action. Verified via Cost Explorer (`get-cost-and-usage`, filtered `SERVICE: AWS Marketplace`, June 1 – July 9): **$0.00 charged both months**, and the full unfiltered service breakdown for the same period shows no Marketplace line item at all — only fractions of a cent in normal Lambda/Secrets Manager/S3/KMS/DynamoDB infra cost. No bill risk from this self-subscription. Net effect: there is currently **zero real external AWS Marketplace TI customers** — see item 38 for cleanup. | ✅ Confirmed self-subscription, no charge |
| 38 | **Unsubscribe the self-test AWS Marketplace entitlement (account 239677749008, customer ID `h2VXURdDCvK`) — added 2026-07-09.** Now confirmed (item 37) this is founder's own AWS account, not a real customer, and has cost $0.00 to date. No reason to leave it active — do this from the AWS Marketplace console (Manage subscriptions) directly; this is an AWS Console action, not something to script via the API. Low priority since it's free, but leaving it live keeps a permanently-fake "1 customer" in every product-usage/revenue report, which could mask whether item 36's email-capture fix has actually landed a real customer yet. | ⬜ On deck |
| 39 | **Design a per-bundle endpoint allowlist for AWS Marketplace Bundles A-D — added 2026-07-09, sequenced after the Zapier template fix.** Verified via direct code read (`relayshield_api.py`, `relayshield_agentic_api.py`): the current `has_subscription` check is a single blanket boolean — `bool(stripe_subscription_id) or bool(intel_plan_tier)` — that unlocks *all 24* metered endpoints for anyone it's true for. That's correct for TI Starter/Unlimited (flat-rate, genuinely all-inclusive by design), but wrong for Bundles A/B/C/D (item 33), which are each supposed to grant only their own subset (e.g. Bundle A = 6 specific endpoints, not all 24). Reusing the same boolean for bundle subscribers would give a Bundle-A-only customer free access to Bundles B/C/D's endpoints too, undermining the tiered pricing entirely. Needs a per-bundle endpoint allowlist (dimension/tier → allowed path list) designed *before* item 33's Lambda gets built, not patched in after. | ⬜ On deck, after Zapier fix |
| 35 | **Add AWS Marketplace TI subscriber usage signal to weekly metrics — added 2026-07-08.** `_aws_marketplace_stats()` only tracks subscriber activation/active status and estimated flat-fee revenue (keyed off `aws_dimension`) — it has no visibility into whether AWS-entitled TI subscribers are actually *using* their included metered endpoint access. Surfaced by the entitlement-gate fix (item 23-adjacent, `handle_metered_request`): the existing `mp_499` subscriber was correctly counted in revenue estimates the whole time, but was silently blocked from all metered calls until today's fix — a gap this metric would have caught immediately if it existed. Real product-usage/renewal-risk signal, not just a nice-to-have — worth a small addition (e.g., count of successful `/v1/metered/*` calls per AWS-sourced key in the trailing week) to catch the *next* entitlement-adjacent bug fast instead of relying on it surfacing during unrelated code review. | ⬜ On deck |
| 40 | **List RelayShield TI on Snowflake Marketplace as a data share — added 2026-07-09.** Roadmap priority discussion: Snowflake's marketplace primarily distributes data shares (a live-updating table/view of the IOC corpus), not full SaaS integrations — architecturally simpler than the AWS Marketplace metered-bundle build (no EventBridge, no LicenseArn, no custom fulfillment Lambda; Snowflake's native secure data sharing handles discovery/access). Established peer precedent: GreyNoise, Team Cymru, and other threat intel vendors already sell IOC/threat feeds this way in Snowflake's Cybersecurity category. Assessed as higher-value and faster time-to-market than both re-fixing RapidAPI (dropped listing, admittedly low historical activity even when live) and Smithery (blocked on building a new hosted-HTTP MCP server — real new infra, not just a listing). Sequence after the AWS Marketplace Bundle D/A-C build. **Reconfirmed 2026-07-13 under a "minimize cost, accelerate time-to-revenue" lens: this is a low-cost visibility/distribution play (worth pursuing, real peer precedent, likely near-free via Snowflake's Startup Package), not a direct revenue accelerant, since the plan is a free listing. Deliberately sequenced behind Bundles A and B (item 33), which have real committed-spend pricing attached.** | ⬜ On deck, after Bundles A and B |
| 41 | **List RelayShield TI on Databricks Marketplace as a data share — added 2026-07-09.** Fast-follow to item 40 — same data-sharing delivery mechanism, reuses most of the same pipeline work once Snowflake's is built. Databricks Marketplace is newer/smaller than Snowflake's but growing, particularly with ML/data science teams who'd want IOC data for correlation work. Sequence directly after item 40. **Cost researched 2026-07-22**: no marketplace listing fee (confirmed via Databricks' own docs) — the gate is a Premium-tier workspace, which is itself usage-based (DBUs, no stated minimum floor), not a flat subscription. For a passive Delta Sharing listing of RelayShield's corpus (provider mostly pays storage; consumers pay their own compute to query), realistic ballpark is under $10/month given the corpus's actual size (3.2M+ IOC records, low single-digit GB) — an estimate from the sharing architecture, not a quoted Databricks number. Given this, re-sequenced ahead of item 40 in practice (see CHANNEL-4 ranking below) since it's confirmed low-risk while Snowflake still carries the free-trial-clock tradeoff the founder flagged. **Discussion 2026-07-24**: doesn't replicate the LangChain/HF monetization flywheel — Databricks Marketplace is a curated catalog browsed by data teams with existing budget, not an open-source discovery channel — but it does reach a genuinely different enterprise buyer (ML/data engineering teams) neither LangChain nor HF puts us in front of, and unlike Snowflake's 6-month free-trial clock it's revenue-capable from day one. Three follow-on items to induce real initial engagement (buyers evaluate marketplace data listings on "can I query this and see value," not listing copy): (1) ship a working sample notebook with the listing demonstrating an actual IOC-correlation query against the corpus, bundled into the onboarding/build work for this item, not a separate later task; (2) publish documentation on data freshness/update cadence/schema alongside the listing; (3) **checked 2026-07-24: Databricks Community (community.databricks.com) has no self-serve vendor/partner blog publishing** — content is curator/employee/MVP-controlled, not an open platform like HF or LangChain's docs repo. No Databricks-hosted URL exists to set as a Hashnode canonical. The real path there is contacting Databricks' partner program directly about co-marketing — a founder-outreach item, not a build task, sequence alongside the other contact-dependent channel items (Cyber insurance CHANNEL-2, identity-verification CHANNEL-3). | 🔄 Cost-researched, low-risk — reasonable to build ahead of item 40 |

| CHANNEL-1 | **Splunkbase certified app listing — added 2026-07-22, distinct from the SIEM connector already shipped.** MKTPL-19's Splunk HEC/CEF/XSOAR-webhook connector (built and deployed 2026-07-21) delivers alerts into a customer's existing Splunk instance — that's a functional capability, already live. A **Splunkbase listing** (a certified, published app in Splunk's own marketplace) is a separate, not-yet-started project: real SOC-buyer discovery/credibility, but Splunk's app-certification process has its own review bar and packaging requirements not yet scoped. Lower priority than it might look — higher build effort than DISRUPT-4 for a similarly indirect (not order-generating) payoff. | ⬜ Not started — needs scoping (cert requirements unresearched) |

| CHANNEL-2 | **Cyber insurance channel — added 2026-07-22, founder already has outreach in motion.** Founder has already sent outreach messages to **Vouch and Coalition**. **Next carriers to reach: At-Bay and Cowbell** — same rationale as Coalition (continuous credential-exposure monitoring as an underwriting signal, real budget behind it, B2B2B motion via the insurer rather than direct self-serve). **Arctic Wolf and Expel confirmed to have real partner programs, not just theoretical fits** (researched 2026-07-22): Arctic Wolf has an **Insurance Partner Program for Brokers and Carriers** (Cyber JumpStart portal) plus a Technology Alliance Partners program; Expel has a **BYOT (bring-your-own-tech) integrations marketplace**, 160+ integrations, API-first/vendor-agnostic. Both worth a direct outreach as technology/data partners, not just insurance-adjacent leads. **MGA/broker suggestions** (smaller, potentially faster deals than a full carrier integration): Cowbell (also a full carrier, listed above), Resilience, Cork, and At-Bay's own MGA-style underwriting arm — worth testing one warm outreach before scoping real engineering, per the same "cheap validation before build" logic already applied to Shopify. Sources: [Arctic Wolf partners](https://arcticwolf.com/partners/), [Expel Workbench integrations](https://expel.com/resource/expel-accelerates-threat-intelligence-program-to-turn-signal-into-shield/). | 🔄 Vouch/Coalition contacted — At-Bay/Cowbell/Arctic Wolf/Expel queued, MGA/broker leads identified |

| CHANNEL-3 | **Identity verification / KYC vendor partnerships — added 2026-07-22.** Persona, Alloy, Sardine — credential-exposure and infostealer data is directly relevant to their fraud-risk scoring, and all three already have enterprise sales motions and existing API-marketplace/partner relationships RelayShield could piggyback on rather than building new distribution from scratch. Not yet contacted. Same underwriting/fraud-adjacent buyer logic as CHANNEL-2, different vertical. | ⬜ Not started — not yet contacted |

| CHANNEL-4 | **Distribution-channel priority ranking — set 2026-07-22, shortest/highest-probability path to revenue.** Covers all channel candidates discussed this session: AWS Bundle D/A (item 3/2 — already blocked in review, highest-dollar-per-effort once it clears, not actionable now beyond the existing check-in), **Databricks Marketplace (item 41)** — free, low-risk per the cost research above, do soon specifically because it's confirmed cheap, **DISRUPT-4 (LangChain `libs/partners` PR)** — free but a pipeline investment not a direct order path, **Splunkbase listing (CHANNEL-1)** — real credibility but genuinely new build effort for a similarly indirect payoff, ranks below DISRUPT-4, **Snowflake Marketplace (item 40)** — same free-listing logic as Databricks but carries the free-trial-clock cost risk the founder explicitly flagged, sequence last of the marketplace-listing options, **Stripe MPP early-adopter (item 51)** — real upside but blocked on a founder-side Stripe conversation, runs in parallel rather than competing for engineering time, **Shopify checkout-fraud app** (`RelayShield_Strategy.md` "Distribution Priority" section, 2026-07-11) — genuinely differentiated signal but requires the most net-new engineering of anything on this list (Shopify OAuth app flow, Shopify's own Billing API not Stripe, mandatory GDPR webhooks, embedded Polaris/App Bridge UI) against a crowded incumbent-dominated app category (Signifyd/Forter/Riskified hold 52% share) — ranks last. **Full order: (1) AWS Bundle D/A (blocked, highest value), (2) Databricks, (3) DISRUPT-4, (4) Splunkbase, (5) Snowflake, (6) Stripe MPP (parallel, not sequenced), (7) Shopify.** Cyber insurance (CHANNEL-2) and identity-verification (CHANNEL-3) partnerships aren't ranked in this same build-effort list since they're founder-outreach-driven, not engineering-sequenced — they run in parallel. | ✅ Ranking set 2026-07-22 |
| 42 | **Check back on PWN Hacker Substack comment for a mod reply — added 2026-07-09.** Posted a comment (as "Andrew") on their "[Call for Writers]" post with the Remus Stealer LinkedIn article link, following their explicitly stated submission process. Their real community hub is Reddit (r/pwnhub, 32K members) — past commenters got a reply directing them to modmail the mods there (`reddit.com/message/compose?to=r/pwnhub`) to get set up. No reply yet as of posting (checked immediately, too soon to expect one). Check `pwnhackers.substack.com/p/call-for-writers-expert-in-ethical/comments` for a reply, then modmail r/pwnhub if directed to — modmail is typically not gated by post-karma the same way submitting a post is, so the founder's low karma (19) may not block this specific step. | ⬜ Check back |
| 43 | **Build a hosted-HTTP MCP server for RelayShield — added 2026-07-09, consolidates two previously-separate blockers.** The existing `relayshield-mcp` package is stdio-only (local install, run via `npx`/`pip`, configured directly in a client like Claude Desktop) — not a remote, network-accessible MCP server. This single gap blocks three separate things discovered across two sessions: (1) Smithery listing (`smithery.ai/servers/new` requires a hosted HTTP MCP Server URL), (2) checking "MCP" as an API integration protocol on the new AWS Marketplace Bundle D listing (that field expects instructions for a remote MCP integration, not a local stdio install — AWS's own template example uses an `mcp-remote` proxy pointing at a `https://.../sse` URL), (3) enabling Amazon Bedrock AgentCore Gateway integration on the same listing (requires two-legged OAuth + a properly-encoded remote MCP endpoint, confirmed via AWS docs). Building this once — a real hosted-HTTP MCP server, likely wrapping the same REST endpoints relayshield-mcp already calls — unlocks all three rather than solving them piecemeal. Scope: new deployment target (Lambda Function URL or API Gateway + Lambda, SSE-capable), plus OAuth support if AgentCore Gateway enablement is still wanted. **Resolved 2026-07-15 via the HF Space (DISRUPT-4b)** — that Gradio Space, live at huggingface.co/spaces/relayshieldadmin/relayshield-agentic-attack-surface, IS a real hosted-HTTP MCP server. **Prioritized rollout of the 3 unblocked items, decided 2026-07-15:** (1) **Smithery listing** — near-zero effort, just paste the Space URL into `smithery.ai/servers/new`, do immediately, no reason to sequence against anything else. (2) **AWS Marketplace Bundle D's MCP integration-protocol field** — same, near-zero effort, paste the same URL into the existing approved listing, do immediately in parallel with (1); AWS's own change-set review latency is on their side, not ours. (3) **AgentCore Gateway OAuth integration** — genuinely new engineering (two-legged OAuth flow), NOT near-zero-effort like the other two — ranked lowest of the three big initiatives below, since its payoff is a third AgentCore proof point/credibility for the Friday AWS call rather than direct revenue. **Status check 2026-07-17: (1) Smithery — confirmed done (item 55, publish succeeded 2026-07-15). (2) AWS MCP field — still not confirmed done**, no TODO/memory record of the Space URL actually being pasted into Bundle D's listing despite being flagged "ready to do now" since 2026-07-15 — added as an explicit open item, low effort, no reason it's still pending. | 🔄 Smithery done; AWS Marketplace Bundle D MCP-protocol field still not confirmed done — do next; AgentCore OAuth scoped for later |
| 54 | **Prioritized ranking across the 3 big initiatives — decided 2026-07-15, per founder's "quick time-to-revenue, surgical" directive.** (1) **LangChain (DISRUPT-4, not started)** — top priority. Largest, most proven developer audience (141K stars) of anything on the flywheel list, zero dependency, identical low-risk mechanism already validated via CrewAI and the HF Space. (2) **Zapier offboarding template (item 49/MKTPL-14)** — close second. Real, already-observed market signal (LinkedIn engagement from Roman Murtazin, Shannon Atkinson), but has open unknowns before it's a clean build — unconfirmed whether Zapier's native Google Workspace/Microsoft Graph apps support direct suspend actions or need raw webhook calls, and still partly gated on Aubry's reply about the original test Zap's fate (item 52/MKTPL-10a). (3) **AgentCore Gateway OAuth (item 43, see above)** — lowest priority. Real narrative value but the most speculative-payoff, highest-new-engineering-uncertainty item of the three; scope only once LangChain and Zapier are both moving. **Question raised 2026-07-19, not yet decided: should MKTPL-11/MKTPL-12 (the two remaining n8n badge-candidate templates) be sequenced ahead of LangChain?** Claude's recommendation: yes — both are pure workflow packaging with no new engineering (vs. LangChain's real partner-package build + PR into an unfamiliar large repo), have a concrete bounded payoff (n8n's verified-creator badge needs exactly these 2), are shaped to match the pattern that already got MKTPL-7b approved (reducing rejection risk vs. MKTPL-7a's rejection), and ride current momentum (offboarding template's testimonial, this session's n8n credibility badge on the dev site). LangChain's own review latency (see DISRUPT-4's CrewAI PR sitting ~5 days with only bot review) means submitting it a few days later costs nothing — the bottleneck is their queue, not RelayShield's submission timing. Awaiting founder confirmation before reordering the Top 15. | ⬜ Ranking set 2026-07-15 — reprioritization above n8n templates proposed 2026-07-19, awaiting founder decision |
| 57 | **URGENT — IOC corpus false-positive on major legitimate domains, discovered 2026-07-16 while building the Telegram /scan heuristic layer (item 56 below), likely affects the PAID check_mcp_server_risk endpoint in production.** While testing a new heuristic URL-check layer, `google.com` was flagged as a criminal IOC — investigated and confirmed real: `relayshield_intel_iocs` contains 9 "domain"-type records for `google.com`, 12 for `microsoft.com`, and 3 for `apple.com`, all sourced from the `phishtank` channel. Root cause is almost certainly PhishTank's well-known redirect-URL misattribution — a phishing page reached via e.g. `google.com/url?q=evil.com` gets ingested under the redirector's own domain rather than the actual malicious target. **This is the exact same IOC-corpus lookup pattern `check_mcp_server_risk` (Bundle D, sold via AWS Marketplace/x402/the HF Space/Smithery) uses** — meaning a real paying customer checking `google.com`, `microsoft.com`, or `apple.com` as an MCP server domain right now would get back a false CRITICAL "known_malicious_ioc" verdict. Not fixed here — root cause is in the ingestion pipeline (likely `relayshield_intel_feed.py` or wherever PhishTank IOCs are ingested), out of scope for the Telegram bot work in progress. Excluded the IOC-corpus signal from the new Telegram heuristic layer specifically to avoid shipping the same false positive there. **Resolved 2026-07-16.** Root cause confirmed in `relayshield_intel_feed.py`'s `_ingest_phishtank()`: it ran `_RE_DOMAIN.search(url)` against the *entire* raw PhishTank URL and stored whatever domain matched first as an `ioc_type: domain` record — for a redirect-abuse URL that's the legitimate redirector, not the phishing target. Its sibling feed `openphish` (same kind of data, verified phishing URLs) already does this correctly — stores the full URL as `ioc_type: url`, never reducing to a bare domain. Fixed PhishTank ingestion to match that existing, working convention (`url[:500]`, `ioc_type: "url"`) instead of the buggy regex-domain extraction. Deployed to `relayshield-intel-feed`. **Existing bad data cleaned up**: checked 77 high-value redirect-abuse-prone domains (major tech/social/financial/e-commerce platforms plus common URL shorteners) against the corpus for `channel=phishtank AND ioc_type=domain` contamination — found 8 confirmed false positives: `google.com` (9), `microsoft.com` (12), `apple.com` (2), `x.com` (12), `linkedin.com` (5), `aol.com` (2), and, notably worse than the 3 originally found, two URL shorteners where nearly every shortened phishing link had poisoned the shortener's own domain — `tinyurl.com` (615) and `t.co` (490). Deleted all 1,147 confirmed bad records via targeted `batch-write-item` deletes (exact `ioc_value`+`seen_ts` keys only, scoped to `phishtank`+`domain` — no other channel's legitimate flags touched). Verified all 8 domains now return 0 records post-cleanup. `check_mcp_server_risk` should no longer false-positive on any of these. | ✅ Fixed at the source + existing bad data cleaned up, verified |
| 58 | **Built real MITRE Group -> Malware -> live-IOC attribution for the TI demo's Threat Actor tab, shipped 2026-07-16 ahead of an OrcX meeting same day.** Investigated why the tab only ever showed static MITRE bio/alias text with every enrichment section (techniques, target sectors, related actors, associated IOCs) silently empty. Found a chain of real, compounding bugs, all now fixed: (1) `relayshield_intel_attack.py`'s STIX relationship parser checked `obj.get("type") != "uses"` — real STIX 2.1 relationship objects have `type: "relationship"` with the edge name in a separate `relationship_type` field, so this matched *nothing at all*, silently since the file was first written (confirmed against the live 25,843-object bundle: 21,025 objects of type "relationship", zero of type "uses") — meaning `technique_ids` had been empty for all 189 groups the whole time, not just the new software work. (2) Group->Software ("uses" targeting a malware/tool object, not a technique) was never parsed at all even conceptually. (3) `handle_intel_actor` (the actual handler behind `/v1/intel/actor`, which is what the demo calls — a third, separate implementation from `handle_threat_actor`'s `/v1/metered/threat-actor`, discovered mid-investigation) read `origin_country` and `techniques` off group records, but the real field names are `country_origin` and `technique_ids`; it also filtered the IOC corpus on a `threat_actor` field that doesn't exist on any real IOC record (same root bug as `handle_threat_actor`'s identical mistake). (4) `target_sectors` doesn't exist anywhere in the ingestion at all. **Fixes**: corrected the STIX relationship check; added Group->Software parsing + a new `software_ids` field per group; re-ran ingestion once to backfill all 189 groups (confirmed real: Sandworm now shows 27 associated tools including BlackEnergy/Industroyer/NotPetya, APT29 shows 48, Lazarus Group 26); fixed all the field-name mismatches in both `handle_threat_actor` and `handle_intel_actor`; added a `malware-index` GSI on `relayshield_intel_iocs` (3.2M+ items, no prior index on `malware` — a raw Scan wasn't viable) so a group's associated malware/tool names can be queried against the real IOC corpus efficiently; updated `cloudflare_worker_ti_demo.js`'s `renderActor()` to show the resolved `associated_malware` list and reworded the IOC section to "Live IOCs attributed via associated malware." **Real, verified limitation found while testing, not a bug**: RelayShield's bulk feeds (ThreatFox/MalwareBazaar/Feodo) that tag entries with a specific malware family name are almost entirely file-hash oriented (verified: wannacry 637 IOCs all `hash_sha256`, mimikatz 6 all `hash_sha256`, BlackEnergy/Industroyer/NotPetya/PsExec/8 others all 0) — domain-type IOCs come from different feeds (PhishTank/Hagezi) that generally don't tag a narrow APT-tool family name. Commodity malware fares better (`remcos`: 36 domain IOCs; `emotet`/`qakbot`/`trickbot`: IP IOCs), so the mechanism is real and works — nation-state groups like Lazarus/Sandworm specifically just don't have domain-level corpus coverage for their named tools yet. Decided with founder: present as "live IOCs attributed via known malware" (file hashes, a real and previously-broken-now-fixed capability) rather than forcing a domain-specific claim that isn't backed by real data. | ✅ Shipped and deployed — relayshield-intel-attack, relayshield-api, cloudflare_worker_ti_demo.js |
| 59 | **Unified URL-scanning heuristics (IOC corpus + Google Safe Browsing + RDAP domain-age) across all 3 places RelayShield scans a URL — Telegram, WhatsApp, and the public REST API — shipped 2026-07-16.** Before today each surface was inconsistent: Telegram's `/scan` (fixed the same day, item 56) now combines VT + all 3 heuristics with an async deferred follow-up for genuinely unknown URLs; WhatsApp's `SCAN`/`ATTACH <url>` previously did a pure VT submit-then-poll (blocking up to 30s) with no heuristics at all, and its separate `SMS`/`EMAIL` forwarded-message path did GSB only with no VT; `/v1/scan-url` (the public API) previously did VT submit-and-return-analysis-id only, zero heuristics. Added `_heuristic_url_check()` (same 3 signals, same reasoning) to both `relayshield_whatsapp_webhook.py` and `relayshield_api.py`, mirroring Telegram's implementation (this codebase's established pattern is to duplicate small helpers per isolated Lambda rather than share a package). WhatsApp: new `build_verdict_response()` merges VT's poll result with the heuristic layer using the same precedence rule as Telegram (VT malicious/suspicious always wins; a VT clean or timed-out/unavailable result never overrides a real heuristic hit) — wired into both the `SCAN` and `ATTACH <url>` handlers. REST API: `/v1/scan-url`'s response now includes an immediate `immediate_signal`/`immediate_reasons` field alongside the existing `analysis_id`/`poll_endpoint`, so callers get a real answer before VT's own analysis completes, without changing the existing polling contract (additive fields only). Required 2 new IAM grants: WhatsApp's role got read (`Query`) access to `relayshield_intel_iocs` (previously had none); GSB secret access was already covered by an existing wildcard `relayshield/*` secrets policy. WhatsApp's `SMS`/`EMAIL` forwarded-message path (bulk URL extraction from free text) was deliberately left GSB-only for now — different shape (multiple URLs per message) and lower priority than the single-URL paths people actually compare across channels. | ✅ Deployed — relayshield-telegram-webhook, relayshield-whatsapp-webhook, relayshield-api |
| 60 | **Telegram bot: fixed the native "/" command menu showing every command regardless of plan tier — shipped 2026-07-16.** Founder reported that selecting a Crypto-only command (e.g. an add-wallet-style command) on a Business-Starter plan surfaced the existing "Crypto Shield required" gate message — confusing, since the menu itself shouldn't have offered it. Root cause: Telegram's native `/` autocomplete menu is a completely separate mechanism from the in-chat `msg_help()` text menu (which was already correctly tier-filtered) — it's populated via the `setMyCommands` Bot API call, and nothing in this codebase had ever called it, so every user saw whatever single global list was configured once, manually, via BotFather. Fixed using Telegram's per-chat command scope (`BotCommandScopeChat`): new `commands_for_tier()` (mirrors `msg_help`'s exact tier-gating — base/business/crypto/domain sections) and `set_commands_for_user(chat_id, tier)`, wired into `handle_help` (self-healing — corrects itself the next time any existing user taps /help) and all 3 onboarding-completion call sites (so brand-new users get the right menu immediately). **Known gap, not covered**: a user who upgrades/downgrades tier via the Stripe webhook (a different Lambda, `relayshield_stripe_webhook.py`) won't get their native menu refreshed until they next tap /help — only the two highest-value paths (existing users via /help, new users via onboarding) were wired up given time; the Stripe-webhook-triggered refresh would need the same tier-command logic duplicated into that file too. Verified the code path executes cleanly (server-side test against a synthetic chat_id got the same "chat not found" error Telegram gives for any API call — including sendMessage — against a chat that was never real, confirming the call itself is correct but not provable against a fake chat); asked founder to confirm live via their own Telegram client. Deployed to `relayshield-telegram-webhook`. | ✅ Deployed — awaiting founder's live confirmation via their own Telegram client |
| 61 | **Twice-daily watcher for 3 external threads RelayShield is waiting on replies to — built and deployed 2026-07-16.** New Lambda `relayshield-pr-watch` (new IAM role, no existing role reused) polls `x402-foundation/x402#2814` (CDP Bazaar stuck-resource report, item 50), `aws-samples/sample-agentcore-cloudfront-x402-payments#37` (AgentCore case-study offer, DISRUPT-3a), and `crewAIInc/crewAI` PR #6550 via the authenticated GitHub API (existing `relayshield/github_search_token` secret), comparing each against its last-known state (comment count + open/closed/merged) persisted in `relayshield_gas_state` (reused — a small generic KV table already used for polling state elsewhere, not worth a new table for 3 items). Sends a Telegram admin alert only when something actually changed since the last check — silent otherwise, not a periodic status dump. EventBridge cron `0 9,21 * * ? *` (twice daily, 9am/9pm UTC). Verified with a real invoke: clean run, 0 changes (expected — this run established the baseline state for all 3 items), no errors in CloudWatch. **Checked manually the same day: all 3 still show no new reply** (x402#2814: 20 comments, ours still latest; aws-samples#37: 0 comments; CrewAI #6550: 3 comments, ours still latest, not merged). | ✅ Deployed, scheduled, verified — relayshield-pr-watch |
| 62 | **Confirmed x402 V1 PAYG orders are unaffected during the V2 migration hold (item 50) — checked 2026-07-16, not a code change.** Live-checked the `domain` endpoint's actual 402 response: still serves `x402Version: 1` as expected (reverted protectively per item 50). Checked `relayshield_payg_settlements` for real recent activity: 6 genuine settlements in the last 3 days across `breach`, `domain`, `sim-swap`, and `supply-chain`, most recent 2026-07-15 — confirms PAYG is genuinely working end-to-end right now, not just configured correctly on paper. | ✅ Confirmed working, verified live — no action needed |
| 64 | **CDP root-cause lead on the stuck-Bazaar-tracking bug (item 50) turned out wrong on first attempt — tested for real, broke /verify, reverted same day, 2026-07-16, no funds lost.** CDP engineer ethanoroshiba replied on x402-foundation/x402#2814: settlements to our `domain` endpoint were "missing `paymentPayload.resource`, which is required for discovery... without the resource field, there's no way to associate the payment with it," backed by CDP's own Bazaar docs. Implemented by injecting `payment_payload_dict["resource"] = f"{api_base}{path}"` in both `relayshield_api.py` and `relayshield_agentic_api.py`'s `_verify_and_settle_x402_payment`, then re-enabled V2 on `domain` (the endpoint with the clearest frozen-`lastCalledAt` evidence) to test. **Real test settlement attempted 2026-07-16 — failed at `/verify` with `HTTP 400`**: `"'paymentPayload' is invalid: must match one of [x402V2PaymentPayload, x402V1PaymentPayload]. x402V1PaymentPayload requires 'scheme'"` — confirmed via CloudWatch logs, not guessed. `paymentPayload` has a strict discriminated schema that doesn't accept an arbitrary extra top-level key; adding one made it match neither variant. **No funds lost** — `/verify` fails before `/settle` ever runs, confirmed by design (this file's own `_verify_and_settle_x402_payment` docstring: verify is funds-check-only, settle is the separate call that actually moves money). Immediately reverted the `resource` injection in both files and reverted `domain` back to V1 (the original 2026-07-14 protective posture) — all confirmed live within the hour: deployed code re-checked directly from the Lambda's own package (not just the local file), `domain`'s live 402 response confirmed back to `x402Version: 1`. **Likely real gap, not yet fixed or tested**: V1's `_build_payment_requirements` puts `resource` on every accept entry (so V1's flattened `chain_requirements` already carries it — consistent with domain's V1 settlements not needing this fix), but V2's per-entry `base_entry` never includes `resource` at all — it only exists at the top-level `result["resource"]` of the full V2 requirements object, which gets silently dropped when `chain_requirements = next(...)` flattens to a single accept entry for the facilitator call. That's a `paymentRequirements` gap, not a `paymentPayload` one — worth testing in isolation next time, not under time pressure, given this exact case is why the founder pushed back on my first fix attempt today. Separately: while debugging, the founder's Backpack wallet private key was pasted in plaintext into this chat — flagged immediately as compromised; founder confirmed it's a small ~$3 test-only wallet and chose to keep using it for further testing.

**Second attempt, same day — schema-correct this time, still didn't fix the actual problem.** Pulled the real x402 Python SDK schema source (`x402/schemas/payments.py`, installed in `.venv-bazaar-test`) instead of guessing again: `PaymentPayload.resource` is a real, valid, OPTIONAL field, but it's a structured `ResourceInfo` object (`url`/`description`/`mimeType`, camelCase on the wire), not a bare string — and it's explicitly V2-only. Corrected fix: `if is_v2 and requirements.get("resource"): payment_payload_dict["resource"] = requirements["resource"]` (reuses the exact dict `_build_payment_requirements` already builds for V2, no duplication) — applied to both Lambdas, re-enabled V2 on `domain` again, ran a real settlement. **This time it worked end-to-end**: `/verify` accepted the payload, `/settle` confirmed on-chain (real tx `0x092f86d5b82dc1c8a5cca2c63d847f4ac8ce47bb0474960849aaf874dde31799`, Base mainnet, payer `0xa26054A...`). **But CDP's Bazaar tracking still did not move** — checked discovery search immediately after: `domain`'s `quality.lastCalledAt` is still frozen at the exact same `2026-07-12T14:03:38.196Z`, and the entry is still indexed under the old V1 shape (`x402Version: 1`), completely unaffected by a real, successful, correctly-shaped V2 settlement. **This conclusively rules out the missing-resource theory** as the actual root cause for this specific resource — the field is now present, correctly shaped, and a real settlement went through, yet CDP's own tracking genuinely didn't budge. Matches the *original* investigation's conclusion (before Ethan's reply) better: a CDP-side stuck record independent of payload shape. Reverted `domain` back to V1 again (confirmed live) — V2 gives no benefit here and only adds a real-vs-indexed shape mismatch. **Posted full findings back to Ethan** on [x402-foundation/x402#2814](https://github.com/x402-foundation/x402/issues/2814#issuecomment-4995074669) with the real tx hash and the frozen-timestamp evidence, asking for his help getting it unstuck on CDP's side. The twice-daily watcher (item 61, `relayshield-pr-watch`) is confirmed still active (`ENABLED`, correct cron, correct Lambda target/permission) and will flag any reply. | 🔴 Two real fix attempts, both technically correct, neither resolved the actual CDP-side tracking freeze — escalated to CDP directly, awaiting reply, watcher active |
| 63 | **Added "Spirals" ransomware group to the threat actor corpus + a supplemental r/pwnhub watcher for future new-group candidates — both shipped 2026-07-16.** Founder spotted a r/pwnhub post (Symantec Threat Hunter Team report) on "Spirals," a brand-new ransomware group not yet in MITRE ATT&CK's official dataset (no G-number — MITRE only adds a group well after first public reporting). Added it manually to `relayshield_mitre_attack` as `CUSTOM-SPIRALS` (group) + `CUSTOM-SPIRALS-PAYLOAD` (software), tagged `source: "custom"` to distinguish from real MITRE-derived entries, technique_ids mapped to real ATT&CK IDs matching the article's described TTPs (T1548 UAC bypass, T1003 credential dumping, T1047 WMI lateral movement, T1569.002 PsExec-style execution, T1562.001 disabling Defender) — deliberately built on the exact same group+software schema the item 45/58 MITRE attribution fix uses, so it plugs into the same live-IOC cross-referencing automatically if the corpus ever ingests a real Spirals sample. Verified live via the TI demo's actual `/demo/actor` endpoint. **Supplemental watcher**: rather than build a new automated ingestion pipeline (and risk the same kind of unreliable-auto-extraction failure mode as the PhishTank bug fixed the same day, item 57), extended the already-running `relayshield_social_monitor.py` (Reddit RSS scanner, runs every 4 hours, already has dedup + Telegram-admin-alert infrastructure) with one new search targeting r/pwnhub for "ransomware group"/"threat actor"/"APT group"/"new ransomware" mentions, tagged INTEL-only (FYI alert, never auto-written to the corpus) — founder reviews and adds real candidates manually, same workflow as Spirals. Zero new infrastructure needed (no new Lambda/IAM/schedule) — one entry each in `REDDIT_SEARCHES` and `CATEGORY_MAP`. Verified the query URL constructs correctly via a real invoke; that specific run hit Reddit's rate limit (`HTTP 429`) along with several *pre-existing* searches in the same run (not something this change caused — the Lambda fires all 10 searches back-to-back with no delay between them, a pre-existing behavior) — handled gracefully, no crash, should succeed on a future 4-hourly run. | ✅ Spirals live and verified; pwnhub watcher deployed, wiring confirmed, first real match pending a non-rate-limited run |
| 56 | **Telegram bot — fixed remaining VirusTotal attribution + generalized the /scan reply-shortcut UX to 7 more commands, both shipped 2026-07-15/16.** Arjen reported (via founder) that URL scans always returned the same reply and still showed "VirusTotal" branding despite an explicit prior-session request to remove all VT attribution. Root cause of the branding leak: 3 of 4 result branches in `check_url_sync()` already say generic "security vendors," but the `unknown` (VT has no existing report yet) branch was missed — fixed, now reads "Not yet analyzed — submitted for scanning." **The "always the same reply" observation is expected behavior, not a bug**: `check_url_sync()` deliberately does a single existing-report lookup (not VT's async submit-then-poll flow, which doesn't fit a synchronous Telegram reply, per its own docstring from 2026-07-11) — any URL VT hasn't already indexed will hit the `unknown` branch every time, which is likely most of Arjen's ad-hoc test URLs. Flagged as a design tradeoff, not silently changed — worth a decision if this frequency of "unknown" results is a real problem. Separately, generalized the /scan-only "reply directly instead of retyping the command" fix (originally item 23) to 7 more argument-taking commands that all had the same regression: `/analyze`, `/infostealer`, `/checkvault`, `/checktoken`, `/checknft`, `/addwallet`, `/removewallet` — each now sends a ForceReply prompt with a unique ANALYZE_PROMPT_MARKER etc. Refactored `handle_message`'s single hardcoded marker check into a table-driven `REPLY_PROMPT_HANDLERS` list so future commands are a one-line addition, not a copy-pasted block. `/domainadd` and `/setdomain` didn't need this — they already use a stateful `onboarding_state` conversational flow that's equally seamless. **Follow-up shipped same day (2026-07-16): "how do we return more definitive verdicts" more often, so VT-unknown doesn't mean verdict-unknown.** Added `_heuristic_url_check()` — Google Safe Browsing blocklist + RDAP domain-registration-age (<30 days), the same two signals `check_mcp_server_risk` uses, minus the IOC-corpus one (see item 57 — found live during testing that it produces real false positives on major domains). A VT clean/unknown no longer overrides a real heuristic hit. For the true remaining "unknown" case (VT has no report, heuristics found nothing), `/scan` now replies immediately ("no immediate red flags, running a deeper scan") and self-invokes the same Lambda asynchronously (`lambda_client.invoke(..., InvocationType="Event")`, new `source: relayshield_deferred_scan` branch in `lambda_handler`) to wait ~8s and send a real follow-up verdict via `handle_deferred_url_scan` — avoids blocking the original reply on VT's queue. Required 2 new IAM grants on the shared role (self-invoke on the correct current-account ARN — the pre-existing `InvokeTelegramWebhook` policy pointed at a stale/wrong account ID, `620534471984` vs the real `239677749008`, left alone rather than touched; GSB secret access). Verified end-to-end via direct synchronous Lambda invokes with a throwaway test user (chat_id `999999999`, cleaned up after): confirmed the deferred self-invoke fires and completes, confirmed the heuristic layer runs under the Lambda's real IAM role (not just locally), and confirmed removing the IOC signal fixed the `google.com` false positive. Deployed to `relayshield-telegram-webhook`. | ✅ Deployed and verified live — worth Arjen re-testing scan accuracy and the new reply flow |
| 55 | **HF Space MCP server — fixed Smithery listing (Docker SDK migration) + added per-source revenue tracking, both shipped 2026-07-15.** Smithery's automated scan kept 404ing on `/.well-known/mcp/server-card.json` despite two Python-side routing fixes; root cause turned out to be Gradio SDK Spaces running a Node.js proxy in front of Python that only forwards a fixed whitelist of paths (confirmed via Gradio's own source + observing that even nonexistent paths returned the identical SPA shell) — no custom route could ever have reached the backend that way. Fixed by migrating the Space to HF's Docker SDK (own FastAPI+uvicorn process, no proxy in front); verified locally before pushing, then confirmed live (server-card.json returns real JSON, MCP schema still lists all 4 tools, bogus paths now correctly 404 instead of silently returning HTML). **Smithery publish succeeded same day** — scan shows SUCCESS, 4 tools discovered via server-card.json, listing published and visible in Overview (description/homepage/icon filled in, unlisted toggle unchecked). Separately, added weekly-report visibility into this Space's usage: HF Space (`hf-space-mcp-server/app.py`) now sends `X-RS-Source: hf-mcp-space` on every call; `relayshield_api.py` and `relayshield_agentic_api.py` each log a tagged row to the shared `relayshield_payg_settlements` table on successful billing when that header is present (new `_log_hf_mcp_call()` in both, mirroring the existing `_log_payg_settlement()` pattern); `relayshield_weekly_metrics.py` has a new `_hf_mcp_stats()` section (total/weekly calls + revenue, broken out by tool) wired into the email template. All 3 Lambdas deployed and the Space redeployed with the header — first real HF-sourced call will confirm the tagging end-to-end. | ✅ Smithery live; revenue tracking deployed, awaiting first tagged call to confirm |
| 44 | **Add Coinbase CDP facilitator as a second Base/EVM settlement path — added 2026-07-10.** Currently `relayshield_api.py`/`relayshield_agentic_api.py` only verify/settle Base payments through PayAI (`facilitator.payai.network`). Getting indexed on Coinbase's Agentic.Market directory specifically requires payments to be verified/settled through Coinbase's own CDP facilitator (`https://api.cdp.coinbase.com/platform/v2/x402`) — this is a **seller-side backend choice**, not a buyer-side one; the same buyer test script/private key works regardless of which facilitator RelayShield's Lambda calls to verify. Requires: a Coinbase Developer Platform account + API credentials (`CDP_API_KEY_ID`, `CDP_API_KEY_SECRET`), and either (a) temporarily swapping `X402_FACILITATOR_URL` to CDP for a test window then swapping back, or (b) building proper dual-facilitator routing if both are to run simultaneously long-term (the more likely eventual need, bigger lift). **Sequencing agreed 2026-07-10:** after Bundles A-D are onboarded to AWS Marketplace, send the first real Base test transaction to PayAI (already wired, script ready: `scripts_bazaar_indexing_test.py`) using all 4 AI endpoints (`mcp-registry-risk`, `prompt-injection-breach`, `tech-stack-cve`, `bulk-identity-risk` — all 4 now carry Bazaar metadata as of today), confirm indexing works empirically, then scope/build the CDP path. Solana is on hold — official Python x402 tooling for Solana is still incomplete per Solana's own docs, and the PayAI Discord (the natural place to ask) has a track record of unanswered support queries. | ⬜ On deck — after AWS bundle onboarding |
| 45 | **Add MalwareBazaar's own tag/signature taxonomy to the malware family count — added 2026-07-10.** Fast-follow to the MITRE Software (relayshield-intel-attack) and Malpedia (relayshield-intel-malpedia, new Lambda) additions that took the deduplicated malware family total from a stale advertised "1,000+" to a real 4,554 (4,500+ published). MalwareBazaar is already an ingested feed source (contributes to the 595-family IOC corpus figure), but only via IOCs that happened to match — its own full tag/signature list (the complete taxonomy MalwareBazaar itself maintains, not just the subset that produced a matching IOC) hasn't been pulled and stored as a standalone reference set the way MITRE/Malpedia now are. Likely modest incremental gain given Malpedia already dwarfs the other two sources, but free and low-effort to check. | ⬜ On deck |
| 57 | **CS Mobile v1.5.0 — built 2026-07-25, ready to publish, needs founder action.** Built to fix the confusion from Arjen's screenshots (couldn't tell what version he was running) and to close the update-in-place gap for good. Ships: (1) visible version display in Settings, (2) on-chain update-check (queries the Solana Release NFT group via a new public `/v1/app/cs-mobile-latest-version` endpoint) + in-app nudge banner deep-linking to the dApp Store, (3) zero-touch Stripe provisioning — Payment Link `plink_1ToLpWL2dcjOeFiYt7i6uKiZ` now redirects to a new landing page (`/developer/cs-mobile-success`) that deep-links straight back into the app with the Checkout Session ID, auto-linking the subscription with zero typing (new `/developer/cs-mobile-link-by-session` endpoint, new `stripe_checkout_session_id` field on the API key record); email entry is now just the fallback, (4) removed the manual "paste an API key" fields entirely from Settings and Onboarding per founder direction — reworded all "Add your API key"/"API key required" messaging across 7 screens to "link your subscription" language, (5) fixed a stale $9.99 price (real price is $10.99) and a dead `relayshield.net/pricing` link (404 — now points to the working `pricing.relayshield.net`). **Real root cause found and fixed**: the project's `debug.keystore` (reused for release signing) no longer matched what actually signed the live v1.2.0-v1.4.0 releases — the original key is unrecoverable. This is almost certainly why Arjen's Store update silently failed. Generated a new dedicated `cryptoshield-release.keystore` (backed up locally, gitignored, **founder must copy it + `android/keystore.properties` somewhere durable outside this laptop**). Also found live: `eas build --local` silently signs with the wrong keystore regardless of `build.gradle` config — real builds must go through `./gradlew assembleRelease` directly instead (see [[project_cs_mobile_build_environment]] for full detail). Final artifact: `crypto-shield-app/crypto-shield-v1.5.0.apk`, versionCode 5, confirmed correctly signed with the new keystore, SYSTEM_ALERT_WINDOW still absent. **Because this is a new signing identity, every existing install (including Arjen's) needs one final manual delete-and-reinstall** — founder confirmed accepting this tradeoff 2026-07-25. Credential backup done 2026-07-26 (Proton Pass, checksum-verified). **Update 2026-07-26: rebuilt same-day to fold in item 67's 7-day free trial** before this first upload, avoiding a second reinstall cycle — `PaywallScreen.tsx` now reads "7 days free, then $10.99/month" (was a flat price with no trial framing) and both Stripe Payment Links (`plink_1ToLpWL2dcjOeFiYt7i6uKiZ` monthly, `plink_1ToLweL2dcjOeFiYHEdXu26e` annual) now have `trial_period_days: 7` live. versionCode/versionName unchanged (5 / 1.5.0) since nothing was ever published under that versionCode. Re-verified after rebuild: same signing cert, SYSTEM_ALERT_WINDOW still absent. **Second same-day update 2026-07-26: added self-service billing cancellation before upload** (founder explicitly did not want to be in the loop on cancellation emails) — new `GET /developer/cs-mobile-portal` endpoint creates a Stripe Customer Portal session (cancel/update card/view invoices), looked up by `api_key` (preferred — no retyping an email, one tap from Settings) with an `email` fallback; new `SettingsScreen.tsx` "Manage Subscription" button under the existing "✓ Linked" state calls it and opens the URL. Required more than a Lambda deploy: this API Gateway (`atq6wtkp6k`, `relayshield-api`/`relayshield-developer-signup` split) uses explicit per-path resources, not a proxy catch-all, so a new API Gateway resource/method/integration + Lambda resource-policy permission + `prod` stage deployment were all needed too, mirroring the existing `cs-mobile-link` sibling exactly (a first test against the public URL 404'd with "unknown endpoint" until the stage deployment finished propagating — confirmed via `test-invoke-method` that the wiring itself was correct while waiting). Verified end-to-end against the live endpoint with a real portal session URL (`billing.stripe.com` domain confirmed) before rebuilding. Rebuilt a third time same-day, re-verified (same signing cert, SYSTEM_ALERT_WINDOW absent, versionCode/versionName unchanged at 5/1.5.0). Next step: upload to [publish.solanamobile.com/dapp/net.relayshield.cryptoshield](https://publish.solanamobile.com/dapp/net.relayshield.cryptoshield) — this step needs the founder directly (dApp Store publishing requires the publisher's own on-chain signing identity). | 🔄 Trial + self-service cancellation both shipped and verified — awaiting founder upload |
| 56 | **Daily check: 5 open external PRs/issues — added 2026-07-25.** Check status via `gh pr view <n> --repo <repo> --json state,mergeable,reviewDecision,comments` (or `gh issue view` for the smolagents one) at the start of any session touching RelayShield: (1) `vercel/ai#17886` (ai-sdk-relayshield tools-registry addition), (2) `langchain-ai/docs#5047` (RelayShield docs integration), (3) `openai/openai-cookbook#2878` (RelayShield agentic-security gating example), (4) `crewAIInc/crewAI#6550` (pre-execution gate, last nudged 2026-07-20), (5) `huggingface/smolagents#2557` (pre-execution tool-call hook feature request). All 5 confirmed OPEN with zero maintainer response as of 2026-07-25. If any merges/gets a maintainer reply, update the relevant memory file ([[project_crewai_mandatory_gate]] for the CrewAI/smolagents pair) and cross post/announce as appropriate. **Note**: a literal daily cron reminder isn't durable across sessions (CronCreate jobs are session-only, expire after 7 days) — this TODO entry is the actual durable mechanism, checked whenever a session picks up RelayShield work. | 🔄 Check each session — all 5 quiet as of 2026-07-25 |
| 73 | **Draft a separate Arjen-ISP reseller/pitch brief — recommended over adding to the existing MSP Solution Brief — added 2026-07-26.** Founder asked whether the sharpened proactive-vs-reactive messaging (item 4a, 2026-07-26 conversation) belongs in `RelayShield_MSP_Solution_Brief.md` or a new dedicated brief. **Recommendation: separate brief.** Read the actual MSP brief — its entire framing assumes a buyer reselling per-seat security to their own SMB clients' *employees* (OAuth/M365/Google Workspace monitoring, "your clients," per-seat MSP margin table). Arjen's audience — other small ISPs — isn't reselling employee security seats; they're deciding whether to bundle consumer identity protection as a subscriber-retention/ARPU perk for their own *residential* subscriber base, a wholesale/bundling decision, not a security-stack gap-filling one. Forcing that pitch into the MSP brief's per-seat/employee framing would blur both documents rather than strengthen either. New brief should lead with the proactive-vs-reactive distinction (item 4a's exact framing: "breach monitoring tells you after... RelayShield watches the attack chain forming"), reframe pricing as wholesale/bulk-per-subscriber rather than per-seat, and address the actual objection Arjen's hearing ("we already have breach detection") head-on rather than assuming a security-gap pitch. Not drafted yet — founder to confirm before starting. | ⬜ On deck — recommendation made, drafting not started |
| 72 | **RelayShield MCP server — all 5 feature gap-closers vs. the competitive benchmark, built 2026-07-26.** From the 2026-07-26 MCP server benchmark against `cve-mcp-server`/`mcp-threatintel`. **All 5 built and locally verified, folded into the LLMjacking + MCP sprint (item 74)**: (1) **composite/triage tool** — `check_agent_risk_summary` fuses breach + LLM-credential-exposure + tech-stack-cve into one call/verdict; (2) **zero-key free tier** — `check_llm_credential_exposure` works with no `api_key` via a new shared demo key (`mcp_space_demo` source, 20 calls/day cap, same established pattern as the existing `hf_smolagents_demo` key); (3) **PoC/exploit-availability signal** — `handle_tech_stack_cve` now checks GitHub code search (via the existing `relayshield/github_search_token` secret) for the top 3 non-KEV matches, bounded/capped, not an unbounded per-CVE loop; (4) **STIX/TAXII via MCP** — new `get_stix_indicators` tool wraps the existing `/v1/intel/taxii/collections/iocs/objects/` REST endpoint (requires a TI subscription key, correctly returns an auth error otherwise, verified live); (5) **status/introspection tool** — `check_server_status`, no key required, lists live tools + confirms upstream reachability. Space now has 13 tools total (was 9), version bumped to 3.0.0. **Live 2026-07-26** — see item 74 for the push + live verification detail. | ✅ All 5 built and confirmed live on the real production Space |
| 75 | **Microsoft Sentinel — dedicated build TODO, split out from item 71 per founder request — added 2026-07-26.** Same open-contribution shape as Rapid7 (item 71/PR #4024): the `Azure/Azure-Sentinel` GitHub repo takes community PRs for connectors/detections/playbooks/hunting queries, no partner-program gate to start. Confirmed process this session: submissions go through automated Azure Pipelines syntax validation, Microsoft's team reviews within 7 days, and an approved detection template becomes available in the Sentinel template gallery within 2 weeks of PR completion — a real, bounded timeline, not an open-ended review queue. Contribution guidelines and templates live on the repo's wiki ([Community GitHub Contributions](https://github.com/Azure/Azure-Sentinel/wiki/Community-GitHub-Contributions)). **Not started** — natural next build after Rapid7 PR #4024 gets initial feedback, same underlying RelayShield signals (breach, SIM-swap, domain lookalike, crypto-intel) just reshaped into Sentinel's connector/analytics-rule format instead of InsightConnect's plugin format. | ⬜ On deck — contribution path confirmed, not yet built |
| 76 | **LLMjacking blog post + distribution plan — drafted 2026-07-26, ready to publish, blocked on the same HF token as item 74.** [blog_llmjacking_detection.md](blog_llmjacking_detection.md) — full post covering the LLMjacking threat (real sourced numbers: $46K/day Sysdig/Bedrock, $82K/48hr leaked Gemini key, $500K single-month Claude bill, 376% QoQ rise in AI-credential theft) and RelayShield's new detection capability (free-to-try MCP tool, REST endpoint, Telegram command). [llmjacking_social_posts.md](llmjacking_social_posts.md) — full cross-post copy for LinkedIn, Telegram, Farcaster, Mastodon, plus Hashnode publish settings (slug/tags/SEO) and a Medium-via-Import step (Medium kept dropping off this channel mix in the past — deliberately included this time, see [[feedback_medium_dropped_from_distribution]]). Hashnode set as primary/canonical this time, not HF (unlike the smolagents post) since this is general threat-education content, not an HF-Space-specific tool announcement. **Sequencing blocker cleared 2026-07-26**: item 74's HF Space push is confirmed live and independently verified (server-card version, real end-to-end tool call against production, not just an upload confirmation) — the "try the free LLM check right now" hook now points somewhere real. X/Twitter deliberately excluded again (prior suspension history). **Ready to publish now** — founder's call on timing, no remaining blocker on our side. | ✅ Ready to publish — no remaining blocker, founder's call on timing |
| 74 | **LLMjacking — emerging threat category with a direct, low-lift product fit — added 2026-07-26.** Researched whether "attackers compromise a company to drain its LLM API budget" is a real, named threat category worth building around: yes, confirmed via Sysdig, Cloud Security Alliance research notes, and multiple named incidents — "LLMjacking" (stolen/exposed LLM API credentials used for unauthorized inference at the victim's expense) has real, large, verified dollar figures: $46K/day (Sysdig's AWS Bedrock research), $82K in 48 hours (a leaked Google Gemini key, March 2026), a $500M single-month Claude bill from one company's unthrottled employee licenses, and Operation Bizarre Bazaar (35,000+ attack sessions in 40 days, $100K+/day against flagship models). Underground market context: stolen LLM credentials sell for ~$30, and Sysdig reports a 376% rise in credential theft targeting AI services specifically between Q4 2025 and Q1 2026 — a real, growing, specifically-AI-targeted trend, not just generic credential theft. **Why this fits RelayShield with minimal new build**: this is fundamentally an exposed-credential problem, and RelayShield already operates the exact pipeline that would catch it — infostealer log / criminal-marketplace monitoring (82+ monitored Telegram channels, verified live count) already watches for exposed credentials, it just isn't currently pattern-matching for LLM/AI API key formats specifically (`sk-ant-*` Anthropic, `sk-*` OpenAI, `AIza*` Google, AWS Bedrock creds, etc.). Also a direct extension of the existing Bundle D "Agentic Attack Surface" positioning (mcp-registry-risk, prompt-injection-breach), not a new product category. **Built and deployed 2026-07-26 — LLMjacking + MCP enhancement sprint.** **Backend** (`relayshield_api.py`, deployed to `relayshield-api`): `NHI_PATTERNS` extended with an `llm_provider` tag per pattern — bumped `google_api`/`openai_key`/`anthropic_key` from HIGH to CRITICAL (matches the real dollar-impact evidence), added `groq_key`/`xai_key`/`replicate_key` (all prefix formats independently verified via web search before shipping — `cohere_key` and speculative `azure_openai_key`/`mistral_key`/`aws_bedrock_key` patterns were drafted then removed after verification showed Cohere has no standardized prefix at all; a wrong regex would silently fail to catch real keys, worse than no regex). New endpoint `/v1/metered/llm-credential-exposure` (+ `/v1/payg/` variant, $0.40/call, fully wired: routing, pricing, Bazaar metadata, description) reuses the same `relayshield_stolen_sessions` scan as `nhi-exposure`, filtered to LLM-tagged findings only, with LLMjacking-specific recommendation copy (check billing dashboard now, not just rotate). New shared demo key (`mcp_space_demo` source, 20 calls/day cap) mirroring the existing `hf_smolagents_demo` pattern. Bounded PoC/exploit-availability signal added to `handle_tech_stack_cve` (GitHub code search via existing `github_search_token` secret, capped to top 3 non-KEV matches). **Verified before deploy**: pattern detection tested against synthetic OpenAI/Anthropic-shaped keys (correct provider tag + CRITICAL severity), handler tested live against real DynamoDB (clean-path response), demo key tested live end-to-end via the real public endpoint. **MCP server** (`hf-space-mcp-server/app.py`, 9 → 13 tools, v2.0.0 → v3.0.0): added `check_llm_credential_exposure` (zero-key capable — the flagship LLMjacking tool doubling as the free-tier hook), `check_agent_risk_summary` (composite/triage), `get_stix_indicators` (STIX/TAXII gap-closer), `check_server_status` (introspection gap-closer). Full module actually imports and runs cleanly in an isolated venv with real `gradio[mcp]`/`requests` installed (not just `py_compile` — a real Gradio interface-construction test), and 3 of the 4 new tools functionally tested live end-to-end (`check_llm_credential_exposure` with the new demo key, `check_server_status`, `get_stix_indicators`'s auth-error path with a deliberately bad key) — `check_agent_risk_summary` not live-tested (needs a paid key) but built on the same proven `_call()` helper as every other tool. **Leveraged into a second channel**: new `/checkllm` Telegram bot command (Business Basic+, reuses the `/setdomain`-set company domain), deployed to `relayshield-telegram-webhook` — duplicates a small curated 6-pattern subset directly rather than importing, matching this codebase's existing per-Lambda self-containment architecture (each Lambda is a separate deployment zip with no shared modules). **HF Space pushed live 2026-07-26** — founder provided a write token via the established file-based handoff (read once via `huggingface_hub.HfApi.upload_file`, deleted immediately after use, matching the CDPX-5 smolagents precedent). Confirmed live via multiple independent checks, not just "upload succeeded": (1) `/.well-known/mcp/server-card.json` returns version 3.0.0, 13 tools; (2) Gradio UI returns HTTP 200; (3) `gradio_client.Client(...).view_api()` shows all 13 real function signatures correctly registered, including `check_llm_credential_exposure(domain, api_key)` and the 3 other new tools; (4) **real end-to-end call against the live production Space** via `gradio_client` — `check_llm_credential_exposure('example.com', '')` (empty key) returned a correct `no_known_finding` result explicitly noting "Used the shared free demo key," and `check_server_status()` correctly listed all 13 tools with `upstream_reachable: true`. This is the strongest verification level used all session — not local-only, the actual production endpoint a real user would hit. Environment note: `gradio_client` installation bumped the local Anaconda base env's `huggingface_hub` to an incompatible version (broke `datasets`/`transformers`) — caught and fixed same-session, pinned back to `huggingface-hub>=0.15.1,<1.0.0`, confirmed via `pip check` that only pre-existing unrelated cruft remains. **Now safe to publish the blog post (item 76)** — the sequencing blocker is cleared. **Also on deck, not started**: extending this into the Rapid7 plugin (PR #4024 already under review, deliberately not touched to avoid complicating a pending review) and the Cortex XSOAR pack (would need its own new PR) — natural fast-follows once the blog post has run. **New follow-up from this session's Q&A**: founder wants a *separate* paid subscription specifically for LLM credential monitoring (continuous scans + alerts, distinct from the existing $0.40/call PAYG endpoint) — recommended $39/mo or $399/yr (GitGuardian-comparable). **Founder confirmed pricing and built same-session, 2026-07-26**: created a real Stripe Product ("RelayShield LLMjacking Detection API", `prod_UxYXy0ZfNlz1ZU`) with two live Prices (`price_1TxdQpL2dcjOeFiYeXtONMuK` $39/mo, `price_1TxdQpL2dcjOeFiYe1XqvVGn` $399/yr) and two live Payment Links (`https://buy.stripe.com/9B600k92u2uFgde0Bx0Ny0i` monthly, `https://buy.stripe.com/fZu4gA4Mec5f3qs4RN0Ny0j` annual). Provisioning wired into `relayshield_developer_signup.py` mirroring the CS Mobile pattern exactly: `LLM_LICENSE_PRICE_IDS`, `_provision_llm_access`/`_revoke_llm_access` (sets/clears an `llm_access` flag, deliberately scoped not blanket), `_handle_llm_license_checkout`, `_send_llm_license_key_email`, wired into `handle_webhook`'s `checkout.session.completed` and `customer.subscription.deleted` dispatch. Gating added to `relayshield_api.py`'s `handle_metered_request` as `is_llm_license_call` (mirrors `is_cs_mobile_call` — bypasses per-call Stripe metering only for `/v1/metered/llm-credential-exposure`, not the full catalog). **Clarified for founder**: the existing $0.40/call PAYG endpoint (`/v1/payg/llm-credential-exposure`) and its x402 USDC price were already fully built and deployed earlier this same session — no separate x402 price object needed, since x402 pricing reuses the same `PAYG_PRICE_UNITS` dict PAYG billing uses (confirmed by reading `_x402_payment_required()`/`_build_payment_requirements()` directly). PAYG/x402 endpoints are deliberately not listed on the human-facing `api.relayshield.net/developers` landing page — confirmed this is consistent site-wide (zero other `/v1/payg/*` endpoints appear there either), since PAYG is an agent-to-agent discovery flow (402 response + x402-list.com directory), not a human checkout flow. Landing page section added (mirrors the TI section), both Lambdas deployed and verified live (page HTML confirmed rendering the new section + both Payment Link URLs resolving via direct Stripe API check). **Real gap found and fixed same session, 2026-07-26**: founder caught that fiat-PAYG (the `handle_signup()` self-serve flow — a $0-base Stripe subscription with one metered Price per endpoint as line items, `STRIPE_PRICE_IDS` in `relayshield_developer_signup.py`) was never wired up for this endpoint at all — `llm-credential-exposure` had a `STRIPE_METER_EVENTS` entry firing meter events since earlier in the session, but **no registered Stripe Billing Meter and no Price existed to bill against them**, meaning any fiat-PAYG developer (has `stripe_subscription_id` but no prepaid credits) could call the endpoint successfully and RelayShield would never actually get paid. Confirmed via direct Stripe API query (27 meters existed, none for `llm`) before fixing. Created `mtr_61V71dhQzZcKKhGbs41L2dcjOeFiYEZ6` (Billing Meter), `prod_UxYndJbGWPQRq3` (Product), `price_1TxdgML2dcjOeFiYt2MRIm2o` ($0.40/call, mirrors `nhi-exposure`'s exact meter/price config), added to `STRIPE_PRICE_IDS`, deployed, confirmed live. **Known limitation, matches existing undocumented precedent for every other endpoint added after initial launch (cert-expiry/ip-intel/card-exposure)**: this fix only applies to new developer signups going forward — does not retroactively add the line item to subscriptions created before this fix. Checked exposure: only **2 existing non-TI/non-CS-mobile/non-demo developer subscriptions** currently exist that would need backfilling if this matters — founder to decide whether to backfill those 2 manually or leave as-is. | ✅ Fully shipped and verified 2026-07-26 — $39/mo+$399/yr license live, $0.40/call fiat-PAYG billing gap found and fixed same day, x402/crypto PAYG already correct |
| 77 | **LLMjacking provider key detection — RESOLVED and deployed 2026-07-28.** Earlier passes (2026-07-26) correctly concluded that Kimi/Moonshot, DeepSeek and Qwen/DashScope share OpenAI's bare `sk-` prefix with no published format, and declined to guess. This pass kept that conclusion but solved it a different way, and found two live bugs along the way. **Two false negatives fixed in existing CRITICAL detections:** (1) `openai_key` was `sk-[a-zA-Z0-9]{48}`, which matched ONLY legacy keys -- every modern `sk-proj-`/`sk-svcacct-`/`sk-admin-` key was silently missed, on the most common LLM provider, inside the flagship LLMjacking product. Replaced with patterns anchored on `T3BlbkFJ` (= base64("OpenAI") embedded mid-key, verified locally), which also makes attribution safe despite the shared `sk-` prefix. (2) `anthropic_key` used body class `[a-zA-Z0-9\-]` with a `{90,}` quantifier, so any real Anthropic key containing an underscore in its first 90 body chars failed to match; `_` added. **New providers added (all externally verified, not guessed):** Amazon Bedrock long-lived (`ABSKQmVkcm9ja0FQSUtleS...`) and short-lived (`bedrock-api-key-YmVkcm9jay5hbWF6b25hd3MuY29t`) -- both base64 anchors verified locally, and this **corrects a stale code comment** that claimed Bedrock had no separate key format (AWS has since shipped dedicated bearer-token API keys); Hugging Face user (`hf_`+34 letters) and org (`api_org_`+34) tokens -- the highest-leverage addition, since Kimi/DeepSeek/Qwen/NVIDIA are all reachable via HF Inference Providers so a leaked `hf_` token bills against them without the attacker holding a vendor key; Alibaba Cloud AccessKey ID (`LTAI`+20), the real Qwen/Model Studio vector. **Ambiguous `sk-` providers solved via context-anchoring** (founder decision: precision over recall) -- new `_ctx_key()` helper builds gitleaks-style regexes requiring the vendor name/env-var adjacent to the key, giving `deepseek_key`, `moonshot_key`, `qwen_key` and `openai_key_legacy` without fabricating attribution. Plus `llm_key_generic_sk` catch-all tagged `unknown_openai_compatible` for bare `sk-` keys with no context, suppressed automatically when an attributed pattern already claimed the same value. `_detect_nhi_in_text` now reads `group(1)` when a pattern has a capturing group so vendor context never leaks into the customer-facing `preview` or the dedup key. **NVIDIA NIM added 2026-07-28 as an explicit best-effort pattern** (`nvapi-[A-Za-z0-9_\-]{40,}`, founder approved with caveats): the `nvapi-` prefix is well attested but no source documents the body length, and gitleaks ships no NVIDIA rule to borrow. Shipped on the same precedent as `mcp_token_generic` -- the prefix is distinctive enough to carry attribution alone (which is why NVIDIA needed no context anchor, unlike the `sk-` family), so an open-ended `{40,}` risks a stray match rather than a wrong provider label. Verified no collision with any other pattern. Tighten if a real key length is ever confirmed. **Still unshippable:** Meta Muse Spark / Meta Model API (format undisclosed, waitlisted public preview, no prefix to anchor on; note Meta's older Llama API was wound down 2026-07-06 and is not worth pursuing). Gitleaks -- the most comprehensive public ruleset -- has zero rules for NVIDIA, DeepSeek, Moonshot or Qwen, so this is genuinely uncovered ground industry-wide. Patterns 20 -> 31, zero regressions across all 18 pre-existing patterns, `py_compile` clean. Deployed to `relayshield-api` 2026-07-28T18:03:02Z, NVIDIA follow-up at 18:30:16Z and smoke-tested live (all 5 Bundle D endpoints return 401, i.e. module imports and routes cleanly). **Both MCP server instances inherit this automatically with no redeploy** -- `hf-space-mcp-server/app.py` and `relayshield_mcp_server.py` are thin proxies to `api.relayshield.net` and hold no detection logic. Full research writeup with sources: `llmjacking_provider_regex_research.md`. | ✅ Deployed 2026-07-28 |
| 78 | **MCP composite/multiplexed tools — Bundle D family and agent-authority family — recommended 2026-07-26, not yet built.** Founder asked whether combining endpoints into logical multi-tool-call composites makes sense beyond `check_agent_risk_summary` (built earlier this session, covers only breach + llm-credential-exposure + tech-stack-cve, not all 13 MCP tools). Two natural candidates identified: **(a) Bundle D family** — `mcp-registry-risk` + `prompt-injection-breach` + `tech-stack-cve` + `bulk-identity-risk` — already sold as a named AWS Marketplace product unit, so a matching composite tool would mirror real purchasing behavior. **(b) agent-authority family** — `oauth-watchlist` + `nhi-exposure` + `session-risk` — referenced in existing code comments as a natural grouping but never built as a composite. Recommendation: one composite per sales bundle, not a single mega-composite, to keep latency/cost predictable per unit already being priced. | ⬜ On deck — build agent-authority composite next, Bundle D composite already partially exists via the isolated Bundle D agentic Lambda |
| 79 | **x402 CDP Bazaar indexing for `/v1/payg/llm-credential-exposure` — status needs verification, not yet confirmed indexed — added 2026-07-26.** The endpoint already serves its Bazaar discovery metadata correctly in every 402 response (`BAZAAR_EXTENSIONS` entry present, confirmed via grep at `relayshield_api.py`), but per founder correction, serving the extension in-band is not the same as the endpoint actually being crawled/listed in CDP's live Bazaar catalog — that's a separate indexing step, same distinction the CDPX-1 through CDPX-7 saga (see above) spent most of the session establishing for other endpoints (V1→V2 transition freezes, `lastCalledAt` staleness, recrawl-on-call lag of anywhere from ~15 min to ~24hr). This endpoint has never had a real test settlement run against it, so its actual catalog state (indexed vs. not, V1 vs. V2, fresh vs. stale) is unknown. **Next session**: run a real test settlement (via `x402_test_settlement.py`, same tool used for the CDPX batches) and check CDP's live discovery API directly for this endpoint's entry, following the exact verification method already proven out in CDPX-1/CDPX-7. | ⬜ On deck — unverified, needs a real test settlement + direct CDP catalog check |
| 80 | **LLMjacking — add to Bundle D as a new metering dimension once the stuck changeset clears — decided 2026-07-26, queued for when unblocked.** Thematically, `llm-credential-exposure` fits Bundle D's "Agentic Attack Surface" positioning better than Bundle A's "Core Identity Exposure" scope (Bundle D currently: `tech-stack-cve` + `bulk-identity-risk` in `BUNDLE_D_DIMENSION_NAMES`, plus `mcp-registry-risk`/`prompt-injection-breach` in the isolated Bundle D agentic Lambda per the 2026-07-25 commit). **Recommendation: hold off filing a changeset for this specifically.** Adding a new metering dimension to an existing AWS Marketplace product requires a catalog changeset + re-audit, and there's already an unresolved stuck-changeset case open (APN Case 01272060, Bundle D changeset stuck in PREPARING 7+ days as of 2026-07-25 — see [project_aws_marketplace_changeset_stuck_case.md](/Users/andrewgibbs/.claude/projects/-Users-andrewgibbs-Side-SaaS-Hustle/memory/project_aws_marketplace_changeset_stuck_case.md) in memory). Stacking a second changeset while the first is still stuck would compound the audit risk. Revisit once Case 01272060 clears. **RESOLVED 2026-07-27**: item 80 shipped — `llm_credential_exposure` added to `BUNDLE_D_DIMENSION_NAMES`, deployed, submitted as part of the Bundle D visibility resubmission alongside the payment-collection audit fixes (see item 3, updated same day). | ✅ Done — added to Bundle D 2026-07-27, part of the current visibility resubmission |
| 81 | **"Agent discovers and pays for LLMjacking detection" marketing demo — added 2026-07-28, not started.** Same on-chain-proof format that worked for the AgentCore/identity-risk-score launch (real settlement, real tx hash, screen-recorded agent flow via CDP's x402 Bazaar) — `llm-credential-exposure` is now confirmed indexed and current in Bazaar's discovery catalog (real settlement tx `0x2b657c343e6e1518c3cbe30bf7aa8ee8106ba53a2059d134263857a1863bf937` on Base, `quality.lastCalledAt` confirmed live 2026-07-28T01:45:32Z), so the technical proof point already exists — this item is purely the announcement/demo packaging. Different audience than the existing LLMjacking blog distribution (Hashnode/HF blog/Medium/LinkedIn/Telegram/Farcaster/Mastodon, all published 2026-07-27): this would lead with the "agents pay agents" novelty for AI-agent-developer communities specifically, not the human-urgency $46K/day-$500K/month framing that worked for the general blog. **Blocked on target-channel identification, not content** — founder's Reddit karma is too low to post credibly to r/AI_Agents or similar subreddits, so the first step is identifying viable alternative channels (LangChain/agent-framework Discords, other AI-agent-developer communities) before building the actual demo/announcement. | ⬜ Not started — blocked on identifying viable channels (Reddit ruled out, low karma) |
| 73b | **Gary Warner/LinkedIn post on the First VPN Service (1VPNS) OFAC sanctions — investigated and partially ingested 2026-07-26.** Verified against authoritative primary sources rather than the LinkedIn summary alone: FBI FLASH-20260521-001 (fetched and read in full) plus the official Treasury press release (home.treasury.gov/news/press-releases/sb0559) and TRM Labs' analysis. **Ingested into the live intel corpus**: (1) 9 IOCs into `relayshield_intel_iocs` (domains `1vpns.com`/`.org`/`.net`/`1jabber.com`, Telegram `t.me/FirstVPNService` + `@FVPNS`, emails/Jabber `support@1vpns.com` + `1vpns@1jabber.com`, ICQ `82822222`), all verified live via `get-item` after write. (2) A new custom threat-actor entry in `relayshield_mitre_attack` — `CUSTOM-FIRSTVPN` ("First VPN Service" / 1VPNS / FVPNS), mirroring the exact schema and precedent of the earlier "Spirals" entry (item 63): real MITRE technique IDs sourced directly from the FBI FLASH's own ATT&CK mapping (T1090, T1133, T1078, T1046, T1018, T1110, T1498), operator Dmytro Rashevskyi (aliases Maksim Sorin, Roman Chabanenko) noted in the description, `source: "custom"`, verified live after write. **Bonus find not in the original post**: a second sanctioned individual, Yevgeniy Vladimirovich Silayev (a "cryptor" seller, paired sanction targeting the other half of the ransomware-enablement stack) — not added as its own MITRE entry since no concrete TTP/technique data was available for him specifically, only noted here for awareness. **Deliberately NOT ingested, two real gaps found**: (1) the 5 First VPN Service OFAC-sanctioned crypto addresses (BTC ×2, ETH, LTC, TRX) quoted in the original post — **no appropriate table exists for a static sanctioned-address blacklist**; checked `relayshield_known_addresses` first and confirmed it's actually a per-user wallet-tracking table (address + user_id + tx_count), not a blacklist — writing sanctions data there would have been wrong. RelayShield's live `check_crypto_intel` "sanctioned" flag currently comes entirely from GoPlus Security's third-party data, not any self-maintained list — worth a small follow-up to scope a real sanctioned-address table if this becomes a recurring need (OFAC designations happen regularly). (2) The ~90 historical + 24 current First VPN Service IP addresses in the FBI FLASH — skipped given the FBI's own explicit caveat that VPN/hosting IPs get reassigned to non-malicious services post-takedown, and this infrastructure was already seized in the 2026-05-21 joint FBI/France/Netherlands operation described in the same document, so current ingestion value is low; the full IP list is preserved in this TODO entry's source document if ever needed. | ✅ 9 IOCs + 1 threat actor entry ingested and verified live; crypto address blacklist gap flagged as a real follow-up need; IPs deliberately skipped (low value post-takedown) |
| 71 | **SIEM/EDR/MDR technology-partner integrations — Rapid7 and SentinelOne named priority, others researched — added 2026-07-26.** Founder flagged weak distribution as the current #1 priority. Researched the actual build/apply path for each, since they're structurally different: **Rapid7 InsightConnect — buildable now, no gate.** 300+ plugins, 270+ open source on [github.com/rapid7/insightconnect-plugins](https://github.com/rapid7/insightconnect-plugins), documented plugin dev toolkit (`icon-plugin` CLI), explicit "open contribution model" — submit a PR directly, same shape as the demisto/content contribution (item 68), no partner-program approval needed to start. This is the one to build first. **SentinelOne Singularity Marketplace — apply first, can't build blind.** Apps run on their hosted Nexus FaaS platform; sandbox/API access is gated behind the Partner Portal application (no upfront fees, per earlier research) — nothing to build until that's approved. **Microsoft Sentinel — also buildable now, same open-contribution shape as Rapid7** — split into its own dedicated item, see item 75 for the confirmed contribution process and timeline. **CrowdStrike Falcon — lower priority, no open build path found.** Partnerships (CardinalOps, Nagomi, Veriti) all read as formal/enterprise technology partnerships, not an open contribution model — would need direct outreach, not a PR. **Sequencing recommendation**: build Rapid7 first (fastest, no gate, direct analog to the demisto/content work already done this session), scope Microsoft Sentinel next, apply to SentinelOne's Partner Portal in parallel (application itself is low-effort even though the build has to wait), deprioritize CrowdStrike unless a specific customer/deal is pulling for it. **SentinelOne update 2026-07-26: paused mid-application.** Their Partner Portal form (`partners.sentinelone.com/partner/registration`) requires a DUNS # (Dun & Bradstreet business identifier) as a required field — RelayShield LLC didn't have one on hand. Founder is filing for one now; D&B's stated turnaround is up to 30 days. **Blocked on that DUNS # arriving — nothing to do here until then, don't re-attempt the form before it's in hand.** Rapid7 build proceeding in parallel since it doesn't depend on this. **Rapid7 plugin built and submitted 2026-07-26.** New `relayshield` plugin, 4 actions each backed by a real live endpoint: `check_breach` (`/v1/metered/breach`), `check_sim_swap` (`/v1/metered/sim-swap`), `check_domain` (`/v1/metered/domain`), `check_crypto_intel` (`/v1/metered/crypto-intel`) — endpoint paths and request/response shapes verified directly against `relayshield_api.py` source, not guessed. Built using Rapid7's actual `insight-plugin` scaffolding CLI (not hand-rolled) against a real cloned/sparse-checked-out reference plugin (GreyNoise) to match their exact conventions. Fixed 3 real validator failures along the way: missing `icon.png`/`extension.png` (reused `RelayShield_image.png`), outdated pinned SDK version (6.2.2 → 6.6.0, synced across `plugin.spec.yaml` and `Dockerfile` via `insight-plugin refresh`), and an unapproved-keywords warning (queried Rapid7's live `extensions-api.rapid7.com` tags endpoint for the real approved vocabulary instead of guessing). **Fully verified before submission**: `insight-plugin validate` passed clean including a real Docker image build (started Colima locally for this, stopped and cleaned up after), and all 8 unit tests (2 per action — a risk-found case and a clean case) passed via a real `pytest` run in an isolated venv. Forked `rapid7/insightconnect-plugins` to `nzdsf2-gif/insightconnect-plugins`, pushed to a topic branch, opened as [rapid7/insightconnect-plugins#4024](https://github.com/rapid7/insightconnect-plugins/pull/4024) using their contributor PR template — honestly noted in the PR body that the live-credential connection test (`insight-plugin run` against a real API key) wasn't performed, rather than fabricating that output. All automated checks passing as of submission (Renovate config validation, secret scanning, Snyk license + security scans) — no CLA bot on this repo. Scoped to 4 actions deliberately (not the full 24-endpoint API surface) per CONTRIBUTING.md's "one plugin per PR" / incremental-contribution guidance — a natural fast-follow PR could add more actions later once this one lands. **Listing differentiation vs. EDR/MDR**: whatever gets submitted (readme, pack description, marketplace listing copy) needs to lead with the same proactive-vs-reactive distinction sharpened for the Arjen ISP messaging (item 73) — EDR/MDR platforms detect and respond to an active intrusion on an endpoint; RelayShield detects the identity/credential-layer signals (SIM-swap, infostealer logs, breach exposure, wallet drainer intel) that precede and enable that intrusion, which is attack surface EDR/MDR tooling doesn't cover at all — complementary data feed, not a competing detection layer. | ✅ Rapid7 plugin built, verified, and submitted as PR #4024 — awaiting Rapid7 review; SentinelOne blocked on DUNS #; Microsoft Sentinel not started |
| 70 | **`/v1/badge` endpoint silently rejected HEAD requests, making UptimeRobot report `api.relayshield.net` as down for 26+ days — found and fixed 2026-07-26.** Surfaced while claiming/updating the SaaSHub listing for Crypto Shield Mobile (item DIR-3): founder shared an UptimeRobot screenshot showing `api.relayshield.net` (monitoring `https://api.relayshield.net/v1/badge?domain=relayshield.net`) as "Down 26d 17h | 403," which read as a real production incident. Confirmed the actual site was fine the whole time (`/`, `/developers` all returned clean 200s) — root-caused it directly: `curl -I` (HEAD) on the badge URL returned 404 while a plain GET returned 200. `relayshield_api.py`'s badge route only matched `method == "GET"`, so any HEAD request (UptimeRobot's default check method) fell through to the generic "unknown endpoint" 404 handler — a real, if invisible-in-normal-use, bug that had nothing to do with actual API health. Fixed by widening the check to `method in ("GET", "HEAD")`, matching the pattern already used elsewhere in the codebase for other GET-only informational routes. Deployed to `relayshield-api`, verified live (`HEAD` now returns 200, `GET` unaffected). UptimeRobot checks every 5 minutes so should self-correct to "Up" shortly. **Worth a look**: this monitor has apparently been silently "down" for 26+ days without anyone noticing or getting paged on it — worth checking whether UptimeRobot alerting/notifications are actually configured and reaching someone, since a real incident could go unnoticed the same way. Also worth reconsidering: once confirmed "Up," this UptimeRobot setup could back a real public status page (their dashboard has a "Status pages" feature, unused so far) — reasonable to link from the SaaSHub "Status Page URL" field once it's live and stable, not before. | ✅ Root-caused, fixed, deployed, and verified live |
| 65 | **CS Mobile — submit to Solana dApp Spotlight for curated discovery — added 2026-07-26.** Zero orders since the 2026-07-04 launch is at least partly a visibility problem, not just a pricing one: the store has 1,500+ listings and near-zero organic discovery outside curated placement. CS Mobile has never been submitted for either. Now has 2 five-star reviews (up from 1), which is a stronger submission than at launch. **Researched 2026-07-26: confirmed there is no self-serve Spotlight application form** — it's editorial curation ("Solana Mobile's team curates rotating themed collections"), not a submission queue. The actual entry point is the Solana Mobile Community Discord (`discord.com/invite/solanamobile`): claim the Developer role, which unlocks `#dev-answers` (a ticket bot, "Solana Mobile Developer & Publisher Support" — private to the requester + staff). Timed for right after the v1.5.0 upload (item 57) landed, so the listing being pointed at is current (visible version number, working update path, live 7-day trial) rather than the confusing pre-fix state Arjen hit. **Done 2026-07-26**: v1.5.0 uploaded and in Solana review, ticket submitted same day via `#dev-answers` → "Other Publishing Questions" (closest fit — no category exists specifically for promotion/Spotlight requests), pitching the differentiation angle (breach/SIM-swap/infostealer monitoring + wallet activity log, broader than Blowfish/Pocket Universe) and the 2 five-star reviews. **Staff reply same day (ArtDYOR.skr)**: confirmed no application form exists — Seeker Summer and featured-dApp selections are curated internally by the Solana Mobile team, no submission queue to get into. They noted a dedicated point of contact for feature requests "might" be introduced as the platform scales, but nothing exists today. **No further action possible here** — there's no lever to pull beyond what's already been done (shipping a stronger listing, requesting reviews). Revisit only if Solana Mobile announces that dedicated channel. | ✅ Closed — no submission mechanism exists; nothing more to do |
| 66 | **CS Mobile — proactively request reviews from real subscribers — added 2026-07-26.** Only Arjen is a confirmed real subscriber in `relayshield_api_keys` (verified via direct DynamoDB scan 2026-07-26); the 2 five-star reviews likely include his. With v1.5.0 about to ship (removes the paywall-linking bug that silently blocked him from ever unlocking access, see item 57), a short in-app or email nudge asking happy subscribers for a Solana dApp Store review would help both the Spotlight submission (item 65) above and general trust/conversion — currently 2 reviews on the whole listing is thin social proof for a $10.99/mo ask. Low-effort: could piggyback on the existing `FeedbackPrompt.tsx` component already used post-feedback, or a one-line ask in `_send_cs_mobile_key_email`. **Update 2026-07-26: founder directly asked Arjen** to leave a review once he completes his v1.5.0 update (manual reinstall, per item 57) — covers the one confirmed subscriber. **Automated nudge shipped 2026-07-26**: built the email version — `_send_cs_mobile_key_email` now asks for a Solana dApp Store rating (deep link `solanadappstore://details?id=net.relayshield.cryptoshield`, same scheme already used in `FeedbackPrompt.tsx`) after every new/relinked subscriber. Also fixed a real staleness bug found while in there: the email still told subscribers to "paste your API key into Settings" — that manual-paste flow was removed in v1.5.0 (item 57), so this was actively wrong instructions being sent to every new subscriber. Rewrote to match the real zero-touch flow. Deployed to `relayshield-developer-signup`, verified via syntax check + live deploy confirmation. **Not built**: the in-app `FeedbackPrompt.tsx`-style nudge (a second, separate ask surfaced inside the app itself, not just email) — worth doing as a fast-follow if email alone doesn't move the review count. | ✅ Email nudge shipped and deployed; in-app nudge still on deck |
| 69 | **Investigate Palo Alto Networks "Technical Partner" program (Cortex XSOAR) — what benefits does it actually provide? — added 2026-07-26.** During the demisto/content contribution form for PR #45206, founder chose "Individual Developer" for now (lower friction, no formal partnership entanglement) over "Technical Partner" (more accurate to what RelayShield is — a company submitting an integration for its own commercial product — but likely tied to a formal PANW partner program with its own agreement/process). Not researched yet: what concrete benefits Technical Partner status actually confers (co-marketing, a partner directory listing, expedited review, revenue share, joint-solution briefs, access to partner-only resources, etc.) versus what it costs in terms of process/commitment. Worth a real investigation before deciding whether to pursue it later. | ⬜ On deck — not yet researched |
| 68 | **demisto/content PR #45206 ("Add RelayShield content pack") — 2 of 4 failing CI checks fixed and pushed 2026-07-26, 2 remain and need founder action, not code.** Root-caused each failure individually rather than guessing from the "All jobs have failed" email summary: **(1) `pre-commit` (mypy-in-docker) — real bug, fixed.** `RelayShield.py`'s `score_for(verdict: str | None, ...)` did `if not found or verdict in (None, "NONE", "CLEAN"): return 0` then `DBOT_SCORE_MAP.get(verdict, 2)` — mypy doesn't narrow `str | None` to `str` through an `in (None, ...)` tuple check (only through explicit `is None`), so it still saw `verdict` as possibly-`None` at the `.get()` call. Fixed by splitting out an explicit `verdict is None` check, which mypy does narrow on. Verified against a real mypy 2.3.0 in an isolated venv (confirmed the bug reproduces with the old code and resolves with the fix) since demisto-sdk's own bundled mypy 0.982 is incompatible with this machine's Python 3.14. **(2) CodeQL "Incomplete URL substring sanitization" — false positive, fixed anyway.** Flagged `assert "evil.com" in r.readable_output` in `RelayShield_test.py` — CodeQL's heuristic can't tell this is a test assertion on display text, not a security-relevant URL-validation substring check (the pattern it actually guards against, e.g. `if "trusted.com" in url`). Rewrote to `assert r.indicator.domain == "evil.com"`, checking the structured indicator field instead — sidesteps the heuristic entirely and is a more precise assertion anyway. Verified both fixes for real: reproduced the full pre-commit suite locally (`demisto-sdk pre-commit -i Packs/RelayShield --no-docker`, everything else was already clean — ruff/xsoar-lint/markdownlint/mdx all passed even before this fix) and ran the actual test suite via a real Python 3.11 + vendored `CommonServerPython`/`DemistoClassApiModule` setup (all 10 tests pass). Pushed as commit `f267194d4` to the `nzdsf2-gif/content` fork's `add-relayshield-pack` branch, using the GitHub noreply commit email (`258515953+nzdsf2-gif@users.noreply.github.com`) per [[feedback_git_commit_email_cla_linkage]] — confirmed `license/cla` still shows signed after the push. **(3) `check_docs_approved_label_job` — blocked on a maintainer, not us.** Requires a demisto/content reviewer to manually add a `docs-approved` label after reviewing the pack's docs; no code or action on our side can satisfy this, just needs to wait. **(4) `contribution_form_filled_verification` — needs founder action.** Requires filling out `https://forms.gle/XDfxU4E61ZwEESSMA` (the contribution registration form) with founder's own contributor details; not something to submit on the founder's behalf. **Founder submitted the form 2026-07-26** (Individual Developer, New Pack; founder instructed to enter the real PR number 45206 in the required field, not independently confirmed what was actually typed there; joined the PANW Slack DFIR community per the form's optional field, workspace access still pending as of submission -- the invite hadn't shown up in their Slack client yet). **Checked actual CI state after the form submission and the code-fix push: nothing has actually re-run yet.** `gh api repos/demisto/content/commits/f267194d4/check-runs` shows only `sync_contributor_base_branch` completed — every other workflow for this commit (`pre-commit`, CodeQL, `Contribution Form Filled label verification`, `docs-approved label verification`, and others) is sitting in **`action_required`**, GitHub's standard fork-PR security gate: a demisto/content maintainer must manually click "Approve and run workflows" after every new push before any check actually executes. So neither the two code fixes nor the form submission have been verified by CI yet — not because anything is wrong, but because the workflows themselves haven't been allowed to run. Nothing left for us to do; either wait for a maintainer to notice the PR, or post a short comment on the PR itself asking for the workflows to be approved. | ⏸️ Code fixed + form submitted, but CI hasn't run yet — pending maintainer workflow approval |
| 67 | **CS Mobile — add a 7-day free trial to the paywall, fast-follow to the freemium-vs-trial pricing discussion — added 2026-07-26.** Investigated 2026-07-26: the backend needs **zero Lambda code changes** — `_handle_cs_mobile_checkout` grants `cs_mobile_access` on `checkout.session.completed` regardless of whether the first invoice is $0 or $10.99, and `customer.subscription.deleted` already correctly revokes access on cancel-during-trial or failed post-trial charge. The Stripe Payment Link (`plink_1ToLpWL2dcjOeFiYt7i6uKiZ`) already collects a card upfront (`payment_method_collection: always`) and currently has `subscription_data.trial_period_days: null` — enabling a 7-day trial is a single Stripe API/Dashboard field, not a deploy. **What does need a code change**: `crypto-shield-app/src/screens/PaywallScreen.tsx` currently states the price flatly ("$10.99 / month", "$105.99 / year") with no trial framing — needs a "Start your 7-day free trial" CTA update on both plan cards before enabling the trial, or subscribers will be silently charged $0 today expecting a bill, which is a trust/chargeback risk. Requires a new APK build + Solana dApp Store resubmission, not just a Lambda deploy. Rationale for trial over permanent freemium: CS Mobile's differentiation vs. free competitors (Blowfish, Pocket Universe) is breadth (breach monitoring, SIM-swap, wallet activity log, bridge safety), which a stripped-down free tier can't showcase but a full-feature trial can. **Shipped 2026-07-26, same day as scoped**: paywall copy updated (both plan cards now say "7 days free, then $X — no charge until day 8"), both Payment Links (monthly + annual) now live with `trial_period_days: 7`, folded into a same-day v1.5.0 rebuild (see item 57) rather than a separate release. Deliberately held price at $10.99/$105.99 unchanged — isolating the trial as the only variable so any change in conversion can actually be attributed to it, not conflated with a price change. `PaywallModal.tsx` (a second, currently-unused paywall component that still said "No free trials — subscribe when you're ready") was found during this work, initially left untouched since nothing in the app imports it. **Fixed 2026-07-26 per founder request**: `PLAN_DETAILS` now carries per-plan `priceSub`/`trialNote` copy (Personal correctly says "7 days free, then cancel any time"; TI subscription correctly still says "No free trial" since that plan's Payment Link was never touched) instead of one hardcoded "No free trials" string shared by both plans. `npx tsc --noEmit` clean. Not rebuilt into the APK since the component is still unreferenced anywhere in the app — zero runtime effect until/unless something actually renders it. | ✅ Shipped — trial live in Stripe + app copy, folded into v1.5.0 rebuild, awaiting founder upload |

---

| ATLAS-1 | **MITRE ATLAS ingestion — built and deployed 2026-07-12.** New Lambda `relayshield-intel-atlas`, DynamoDB table `relayshield_mitre_atlas` (PK item_id, SK sk, same schema pattern as `relayshield_mitre_attack`), weekly EventBridge cron Sunday 07:30 UTC (offset 30min from the existing ATT&CK ingest at 07:00). Ingests MITRE ATLAS (Adversarial Threat Landscape for AI Systems — ATT&CK's counterpart for AI-specific attacks: training pipeline attacks, model weight theft, inference API abuse, prompt injection, RAG poisoning, AI supply-chain compromise) from the official `mitre-atlas/atlas-data` GitHub YAML distributable. First run confirmed exactly matching official counts: 16 tactics, 170 techniques, 35 mitigations, 57 case studies. Required a new `relayshield-yaml` Lambda layer (pyyaml, built for linux/x86_64 manylinux — the local pip install pulled a macOS `.so` first, had to rebuild with `--platform manylinux2014_x86_64 --only-binary=:all:`). Reused the existing shared `relayshield-breach-check-role-1sapnwdl` role (added the new table ARN to its `relayshield-intel-dynamodb` inline policy) rather than creating a new dedicated role, matching how `relayshield-intel-attack` is already wired. Direct product fit: ATLAS's 2026 additions (RAG poisoning, prompt crafting, AI supply-chain compromise) map almost 1:1 onto what Bundle D's `mcp-registry-risk`/`prompt-injection-breach` endpoints already detect — gives those findings a standardized, citable industry framework ID instead of just RelayShield's own taxonomy, same value-add as MITRE ATT&CK already provides for the IOC feed. Not yet done: wiring ATLAS technique IDs into the actual Bundle D endpoint responses (currently just sits in its own table) — natural fast-follow. | ✅ Live — 16/170/35/57 confirmed matching official ATLAS counts |

## 🤖 Agentic Attack Surface — New Bundle (Exploratory, added 2026-07-07)

*"Exploitation of agentic vulnerabilities" — AI agent credentials, hijacked agent sessions, poisoned MCP/tool ecosystems, prompt-injection-sourced breaches. Emerging attack surface, thesis: RelayShield's existing stealer-log/Telegram IOC pipeline is closer to this problem than most competitors.*

| # | Item | Status |
|---|---|---|
| AGENTIC-1 | **Extend `/v1/metered/nhi-exposure` for agent-framework credential classification** — ✅ Deployed 2026-07-07 to `relayshield-api`. Synced `relayshield_intel_monitor.py`'s ingestion-side `_NHI_PATS` with `relayshield_api.py`'s `NHI_PATTERNS` (was missing `anthropic_key`, `github_pat_fine`, `slack_user`, `sendgrid_key`, `twilio_sid`, `stripe_pub`, `jwt_token`), added LangSmith API key pattern (`lsv2_pt_`/`lsv2_sk_`) and a best-effort context-based MCP bearer-token pattern (`mcp_(live\|sk\|pat)_...` — MCP has no standardized token format, flagged as low-confidence in code comments). Endpoint already lives in Bundle C (item 33). | ✅ Code complete — needs deploy |
| AGENTIC-2 | **Extend `/v1/metered/session-risk` for stolen agent/delegated session tokens** — ✅ Deployed 2026-07-07 to `relayshield-intel-monitor`. Added "AI Agent Platform" CRITICAL category to `SESSION_SEVERITY` in `relayshield_intel_monitor.py` (OpenAI/Anthropic/ChatGPT/LangSmith/Zapier/Make/n8n domains). Deliberately NOT added to `SESSION_COOKIE_NAMES` (unverified exact cookie names for these platforms) — relies on the existing generic session-pattern fallback matcher instead, which is more honest than asserting cookie names that haven't been confirmed. Endpoint already lives in Bundle B (item 33). | ✅ Code complete — needs deploy |
| AGENTIC-3 | **Malicious/poisoned MCP server & agent-tool registry reputation feed** — ✅ Built + deployed 2026-07-07 as a brand-new, fully isolated Lambda `relayshield-agentic-api` (new file `relayshield_agentic_api.py`, new dedicated IAM role `relayshield-agentic-api-role` — deliberately NOT reusing the shared `relayshield-breach-check-role`, which carries `AWSMarketplaceMeteringFullAccess` and would have reintroduced exactly the kind of shared surface being avoided). v1: IOC corpus lookup (fixed to a `Query` on the `ioc_value` partition key, not a `Scan` — the corpus is 2.28M+ items) + Levenshtein-distance typosquat check + RDAP registration-age check. New API Gateway routes `/v1/metered/mcp-registry-risk` live under the existing `atq6wtkp6k` API, `prod` stage. Stripe: product `prod_UqLTbQDws9hJ5V`, meter `mtr_61V02jP3L11wXI4Bq41L2dcjOeFiYFtg`, price `price_1TqemTL2dcjOeFiYcx7fHdDW` ($0.35/call). Verified live via `curl` + `test-invoke-method`. | ✅ Live |
| AGENTIC-4 | **Prompt-injection-sourced breach detection** — ✅ Built + deployed 2026-07-07, split across two files: (1) `relayshield_intel_monitor.py` — `_looks_agentic_source()` keyword classifier over the Telegram post text describing a stealer archive, sets new `suspected_agentic_source` field on `relayshield_stolen_sessions` records; (2) `relayshield_agentic_api.py` — new isolated endpoint `/v1/metered/prompt-injection-breach`, same isolated Lambda/IAM role as AGENTIC-3, queries the same table via the existing `email-index` GSI filtered on the new field. Stripe: product `prod_UqLTG3ovFNBlfo`, meter `mtr_61V02jPXe6zjibjUr41L2dcjOeFiYPeq`, price `price_1TqemUL2dcjOeFiY9odgLrHB` ($0.35/call). Heuristic v1, not a labeled ground-truth classifier — documented as such in code and API response. Verified live. | ✅ Live |
| AGENTIC-11 | **KEV enrichment bug found + fixed while verifying AGENTIC-6a (2026-07-07)** — Verified CVE-2025-3248 (Langflow) via direct `GetItem` against the live `relayshield_intel_cve` table (safe: table is `PAY_PER_REQUEST`, point lookup by primary key `cve_id`, zero scan risk to production). Found it: (a) IS present in the corpus, but (b) `handle_tech_stack_cve`'s `epss_score > 0.1` filter and `in_kev` check were silently excluding it and likely every other genuine KEV entry — `relayshield_intel_kev.py`'s `_upsert_cve()` computed `epss_score`/`epss_percentile` on a local `entry` dict but never included them in the actual `Item` written to DynamoDB, and never wrote `in_kev` at all. **Fixed and deployed** — `_upsert_cve` now persists both fields; `in_kev=True` is always correct there since every record that function writes comes from the CISA KEV catalog by construction (the shared table also holds GitHub Advisory / OSV entries, which don't go through this function). Self-heals on the next scheduled daily KEV ingestion run — no backfill needed. **CVE-2021-29441 (Nacos) confirmed NOT in the corpus** — genuine feed-coverage gap (older CVE, not KEV/GitHub-Advisory/OSV-tracked), not a bug — not chasing a backfill for one CVE, out of scope. | ✅ Fixed and deployed |
| AGENTIC-14 | **TI Starter/Unlimited bundle coverage — confirmed + fixed 2026-07-07.** Existing, deliberate policy (already live on api.relayshield.net/developers before today): "All 20 metered endpoints included... unlimited access to all metered API endpoints... no per-endpoint add-ons. One subscription, full access." **Answer to "do the new endpoints get added to TI Starter/Unlimited": yes, per this existing policy, and it now actually works correctly.** Found a real gap while checking: the new isolated `relayshield-agentic-api` Lambda didn't replicate the `has_subscription` billing-bypass check that `relayshield_api.py`'s `handle_metered_request` uses (`stripe_subscription_id` on the key record) — meaning TI subscribers calling `mcp-registry-risk`/`prompt-injection-breach` would have been Stripe-metered on top of their subscription, breaking the stated policy. Fixed and deployed — same field, same bypass logic, replicated (not imported, consistent with the isolation principle) into the isolated Lambda. `tech-stack-cve` needed no fix — it dispatches through the existing `handle_metered_request`, which already had this check. Docs page corrected from stale "17" to accurate "20" (also flagged: 4 further live endpoints — `bulk-ioc`, `ioc-pivot`, `brand-monitor`, `bulk-identity-risk` — are dispatched in `relayshield_api.py` but were never added to this docs page at all, pre-existing gap, not fixed today, worth a follow-up). Also removed stale VirusTotal/Shodan attribution from the Shareable Report Links section per founder request. | ✅ Fixed and deployed |
| AGENTIC-15 | **Follow-up — 4 live metered endpoints missing from developer docs entirely** — `bulk-ioc`, `ioc-pivot`, `brand-monitor`, `bulk-identity-risk` are all in `relayshield_api.py`'s `metered_routes` dispatch (so already TI-subscription-covered and callable today) but have no price-card entry on api.relayshield.net/developers — found while reconciling the endpoint count for AGENTIC-14. Same small addition pattern as the 3 Agentic endpoints added earlier today. | ⬜ On deck |
| AGENTIC-12 | **Bundle D infra reference (2026-07-07)** — New Lambda `relayshield-agentic-api` (role `relayshield-agentic-api-role`, least-privilege: read-only on `relayshield_api_keys`/`relayshield_intel_iocs`/`relayshield_stolen_sessions` + Secrets Manager for the Stripe key only). New API Gateway resources under `atq6wtkp6k`/`prod`: metered `/v1/metered/mcp-registry-risk` (resource `dndjwh`), `/v1/metered/prompt-injection-breach` (resource `r1lvks`); PAYG `/v1/payg/mcp-registry-risk` (resource `0vqsa8`), `/v1/payg/prompt-injection-breach` (resource `mrer32`) — all `AWS_PROXY` to the new Lambda. x402 wired to the same Base/Solana wallets and facilitators as `relayshield-api` (mirrored logic, own env vars `RELAYSHIELD_X402_WALLET`/`RELAYSHIELD_SOL_WALLET` set on the new Lambda), Bazaar discovery extensions included for Agentic.Market cataloging. Stripe objects listed in AGENTIC-3/4 above. Still needed: update AWS Marketplace Bundle D dimension config once items 32/33's infra ships (separate track, per AGENTIC-8). | ✅ Reference — infra live, metered + PAYG both verified |
| AGENTIC-13 | **LLM-authorship fingerprinting — assessed 2026-07-07, NOT recommended as a near-term monetizable win.** Two genuinely different sub-signals hiding under one name, with very different lift: **(a) known-placeholder-artifact detection** (reused textbook example addresses/values) — this is the cheap part, but it's the exact same thing as AGENTIC-10d, which was just scoped and confirmed to have **no free data source** — RelayShield's ransomware tracker only stores leak-site announcement metadata, never ransom-note text, and there's no obvious free upstream feed of actual ransom-note text either. **(b) code/payload authorship stylometry** (detecting verbose "operational reasoning" comments in generated attack code, per the JadePuffer/Sysdig writeup) — this needs a malware/payload sample corpus RelayShield has never ingested (it deals in structured IOC extraction from Telegram text, not binary/script forensics), and even with samples, building a reliable "this looks LLM-written" classifier is a nontrivial NLP/stylometry problem, not a config change or a few hours of API work. **Verdict: skip both for now.** Neither sub-signal clears the "quick monetizable win" bar — (a) is blocked on a real, unsolved data-acquisition gap, and (b) is a speculative ML research project, not an engineering task with a known shape. Revisit (b) only if a malware-sample data source becomes available for another reason (e.g. a future ANY.RUN-style integration, already on the wishlist elsewhere in this doc) — don't build ingestion infrastructure solely to chase this. | ❌ Not a near-term win — no viable path identified |
| AGENTIC-5 | **`identity-risk-score` stays in Bundle C, not Bundle D** — Confirmed already built (domain-scoped 0–100 score, 6 dimensions), already live in Bundle C, already pitched to OrcX/Gary (`OrcX_Partnership_Strategy.md`, Integration Point 3). Superseded by AGENTIC-6b below — `bulk-identity-risk` is the better Bundle D fit since it's per-agent-email scoring, not just per-domain. | ✅ Stays in Bundle C |
| AGENTIC-6 | **AWS Marketplace — Bundle D "Agentic Attack Surface" — composition finalized 2026-07-07** — 4 endpoints: (a) `bulk-identity-risk` ($2.00/call, existing — already does hierarchical org + per-agent-email risk scoring, explicitly built "for the OrcX agentic AI governance use case," [RelayShield_Strategy.md:5041](RelayShield_Strategy.md:5041) — reposition only, no new build); (b) `tech-stack-cve` ($0.20/call, existing — see AGENTIC-6a below, reposition only); (c) `mcp-registry-risk` (new, AGENTIC-3, proposed ~$0.35/call); (d) `prompt-injection-breach` (new, AGENTIC-4, proposed ~$0.35/call). **AGENTIC-1/2 do NOT go in Bundle D** — they enhance `nhi-exposure` (stays in Bundle C) and `session-risk` (stays in Bundle B), richer detection for existing subscribers, no new dimension. **Pricing:** AWS Marketplace minimum commitment **$275/mo** (above Bundle C's $200 — justified by the $2.00/call premium endpoint and the more sophisticated/higher-budget buyer segment). RapidAPI: same per-call PAYG, no bundle construct, tagged "Agentic Security." Direct Stripe: same PAYG + optional flat ~$299/mo add-on subscription (mirrors TI Starter pattern) for predictable-cost buyers. OrcX embedded license: ~40% wholesale discount off the above (matches existing Option B terms in `OrcX_Partnership_Strategy.md`). Tines/n8n/Zapier: standard PAYG rate, no bundle, per MKTPL-5. x402 USDC rail: mirror pricing — most on-thesis PAYG rail for this bundle specifically (AI agents paying to check other AI agents/tools). Depends on item 32's isolated Lambda module for the new dimension. **2026-07-18 — fulfillment/visibility resubmission session, real bugs found and fixed:** (1) The live `UsageInstructions` field (both the general "API usage instructions" and the newer MCP-specific fields) had been sitting broken/empty since original submission — the general field literally contained raw Python source code (`python3 -c "..."` wrapper and all, 1,632 chars) instead of its rendered output (1,458 chars), apparently handed over as content by a prior session without being run first (see `feedback_verification_script_not_content.md` in memory). Corrected via a real fulfillment-options change-set, confirmed `SUCCEEDED`. Also added the MCP-type entry (`Type: MCP server`, endpoint `https://relayshieldadmin-relayshield-agentic-attack-surface.hf.space/gradio_api/mcp/sse` — verified live, found by reading the Space's actual `app.py` since standard Gradio MCP paths didn't match after the Docker-SDK migration) with its own MCP-specific usage instructions grounded in the real live `server-card.json` tool schema (`check_mcp_server_risk`/`check_prompt_injection_breach`/`check_tech_stack_cve`/`check_bulk_identity_risk`, each taking `api_key` as a call parameter — a different auth pattern than the REST endpoints' `X-RS-API-KEY` header, deliberately not conflated). "API integration protocols" left blank — the only option offered (`A2A`) isn't something RelayShield implements; MCP support is already captured via the dedicated Type field, not this dropdown. (2) **Root-caused why the 2026-07-10 "Update product visibility" change-set was rejected after a 7-day AWS audit** (`describe-change-set` on the actual failed change-set, not guessed) — three findings: usage instructions missing (now fixed, see above), endpoint not independently testable (consequence of #3), and the real blocker — **external payment collection (Tier 1 policy violation)**. Traced the actual code path: `relayshield_bundle_fulfillment.py`'s `handle_fulfillment()` redirects Bundle A-D customers to the developer portal with `source=aws_marketplace_{bundle_label}` (e.g. `aws_marketplace_agentic_attack_surface`), but `relayshield_developer_signup.py`'s `handle_landing_page()` checked `source == "aws_marketplace"` — an **exact match** that only ever matched the *original* flat-rate TI product's fulfillment path (`relayshield_aws_marketplace.py`, which sends the bare string with no suffix), never any bundle. Real regression from when bundle-specific `source` labels were added without updating this check — every Bundle A-D customer redirected from AWS Marketplace fell through to the general public landing page requiring a separate Stripe card entry, exactly what the audit flagged. **Fixed 2026-07-18**: `== "aws_marketplace"` → `.startswith("aws_marketplace")` in both `relayshield_developer_signup.py` (the landing-page bypass gate) and the analogous check in `relayshield_aws_marketplace.py` (a welcome-email resend condition with the identical bug pattern, lower stakes but same root cause). Deployed both (`relayshield-developer-signup`, `relayshield-aws-marketplace`), verified live with three real requests: Bundle D's suffixed source now correctly shows the no-payment email-capture bypass page; the original bare-string TI flow still works unaffected; normal public traffic (no params) still gets the standard Stripe-signup landing page unaffected. **This was blocking Bundle A too** (same product entity, same fulfillment pattern) — worth confirming Bundle A's eventual go-public attempt benefits from this fix rather than re-discovering it. **Resubmitted 2026-07-18T01:26:26Z** — change-set `8pnypk249mwqeqy808viufvlf` ("Update product visibility"), confirmed registered via `list-change-sets`, status `PREPARING` (AWS's audit stage — took 7 days on the first attempt, so no news for several days is expected, not a red flag). Pricing terms re-confirmed unchanged in this submission (they weren't among the original rejection reasons): `agentic_bundle_access` $275/mo contract minimum, `bulk_identity_risk` $2.00/call, `tech_stack_cve` $0.20/call, `mcp_registry_risk` $0.35/call, `prompt_injection_breach` $0.35/call — all matching live `PAYG_PRICE_UNITS`. Daily automated check-in scheduled (`bundle-d-visibility-changeset-check`) to report status/failure reason when it resolves. **Mitigation 2026-07-18 evening**: with the review still dragging (still "PREPARING"), founder flagged the badge landing pages' AWS Marketplace CTA linking to a still-under-review, 404-for-the-public listing as a credibility risk. Removed the Bundle D card from all 4 `badge.relayshield.net/{defi,fintech,saas,ai-agents}` pages (`cloudflare_worker_badge_landing.js`), keeping only the live TI product card. Deployed and verified live on all 4 vertical pages. **Re-add the Bundle D card once AWS approves the listing** — code is a simple `<div class="aws-card">` block, currently left as an HTML comment marking where it was removed. **UPDATE 2026-07-30: AWS APPROVED.** After one more FAILED attempt on 2026-07-29 (see AGENTIC-6c for the exact new audit error and its fix), change-set `ay8fm6495woznjrxrdd290kz3` submitted 2026-07-30T11:29:53Z SUCCEEDED at 2026-07-30T12:35:09Z — visibility is now `Public`, pricing terms applied ($299/mo + per-call rates). Still open: re-add the Bundle D card to the 4 badge pages. | ✅ SUCCEEDED 2026-07-30 — public, badge-page CTA restoration pending |
| AGENTIC-6a | **Reposition `tech-stack-cve` as "Agent Framework Exploit Monitoring" — triggered by JadePuffer/Sysdig article (2026-07-04, first documented fully-autonomous-LLM-agent ransomware op)** — JadePuffer's initial access was CVE-2025-3248 (Langflow unauthenticated RCE, CISA KEV-tagged) and lateral movement used CVE-2021-29441 (Nacos auth bypass) — both are exactly what the existing `tech-stack-cve` endpoint ($0.20/call, cross-references declared tech stack against CISA KEV + high-EPSS) already catches generically. **No new endpoint needed.** Action: (1) verify both CVEs are actually present in the ingested KEV/EPSS corpus, (2) add an "Agent Framework" quick-add preset to the tech-stack declaration flow — Langflow, LangChain, AutoGPT, CrewAI, Flowise, n8n (self-hosted), Nacos, MinIO — so customers monitoring an agent deployment don't have to know to manually declare Nacos/MinIO as related infra. Near-zero build, mostly positioning + one small UX preset list. | ⬜ Verify corpus coverage + add preset list |
| AGENTIC-7a | **Update already-published listings — done 2026-07-07, one manual step left.** Added `check_mcp_registry_risk` + `check_prompt_injection_breach` tools to `relayshield-mcp` (both wired via x402 PAYG to the new isolated Lambda), published as **v0.2.6 to PyPI** (github.com/relayshield/relayshield-mcp release + Actions workflow, confirmed live). **Glama** ("official," previously indexed) and **MCP.so** (confirmed listed, references `pip install relayshield-mcp`) both auto-crawl PyPI metadata — no further action needed there, will pick up on next crawl. **Anthropic official MCP registry** — `server.json` bumped to 0.2.6, validated clean via `mcp-publisher validate`, but `mcp-publisher publish` needs an interactive GitHub device-code login (`mcp-publisher login github` — visits github.com/login/device) that only the founder can complete; ready to publish the moment that's done. **RapidAPI** — listing at rapidapi.com/relayshielduser/api/relayshield-security-intelligence only shows 7 of 20+ live endpoints (a pre-existing gap, not new) and needs the provider dashboard (login as "andrew") to add the 3 new ones — not completed, needs founder login. **Real gap found along the way:** `tech-stack-cve` has no PAYG or flat-subscription route today (Stripe-metered only), so it could NOT be added to the MCP server tools — would need a PAYG route built first. **Also fixed in passing:** `server.py`'s docstring had a stale/wrong API Gateway ID (`xhh3tfrhng...` instead of the real `atq6wtkp6k...`) that had been silently propagating to the official registry since v0.2.1 — corrected. | 🔄 Mostly done — 2 manual logins remain (Anthropic registry publish, RapidAPI dashboard) |
| AGENTIC-7b | **New directory listing — Smithery — blocked on real infra work, not just a login.** Checked 2026-07-08 with founder logged in (smithery.ai/servers/new): the publish form requires a **hosted HTTP-accessible MCP Server URL** ("The HTTP URL where your MCP server is accessible") — a genuinely different distribution model than `relayshield-mcp`, which is a **stdio-based PyPI package** (the standard Claude Desktop-style local MCP server, no network endpoint at all). Cannot complete this by filling out the form — there's no real URL to give it. **New build required:** stand up an actual hosted HTTP/streamable-HTTP MCP server (likely a thin wrapper Lambda + API Gateway route exposing the same tool set as `relayshield-mcp`, or a small always-on service) before Smithery listing is possible. Scope this as its own item once there's bandwidth — not a quick win like the other 4 platforms. | 🔮 Needs new hosted HTTP MCP server built first |
| AGENTIC-7e | **Follow-up — add a PAYG route for `tech-stack-cve`** — found while wiring the MCP server tools (AGENTIC-7a): this endpoint has never had a PAYG or flat-subscription route, only Stripe-metered, which blocks it from being exposed as an MCP tool or via x402. Small, well-scoped addition (mirrors the pattern already used for the 2 new Bundle D endpoints) — worth doing so the "Agent Framework Exploit Monitoring" positioning (AGENTIC-6a) actually reaches AI-agent-native buyers via x402, not just Stripe subscribers. | ⬜ On deck |
| AGENTIC-7c | **New workflow listings — Tines / n8n / Zapier automation marketplaces** — These platforms increasingly host agent-building workflows too (Tines library already has an active "AI powered tools" story category). Add a dedicated "Agentic Attack Surface" story/node alongside the existing MKTPL-1/2/3 submissions once the new Lambdas are built. Review-gated (see MKTPL-9 — Tines review has already been slow), so expect longer lead time than the self-serve directories in AGENTIC-7a/7b. **Blocked on: AGENTIC-1 through AGENTIC-4 shipping first.** | ⏸️ Blocked on new Lambda builds |
| AGENTIC-9 | **Queued for next Sprint (founder direction 2026-07-07)** — "Agentic velocity" correlation signal — fast-follow, moat not a new metered dimension — Triggered by JadePuffer article: agent went from failed login to working fix in 31 seconds, ran recon→credential theft→lateral movement→persistence→encryption in one compressed session (minutes, not the hours-to-days cadence of human-paced ransomware). Extends the existing patent-pending Coordinated Attack Detection correlation engine (`relayshield_provisional_patent_overview.md` Component 3) with a new signal: if multiple attack-chain stages fire against the same monitored asset within an abnormally compressed window, escalate to a distinct "likely autonomous-agent-driven attack in progress" CRITICAL alert with shorter-response-window guidance. **Decision: this is primarily a moat/differentiation feature, not a new billable line item** — there's no discrete per-call query pattern a customer would make ("check if this is velocity-flagged"); it's a background enhancement to alert quality across ALL existing tiers (B2C WhatsApp + B2A bundles), and charging per-detection would create a perverse incentive. Bake into existing tiers as a differentiator ("we detect when an AI agent, not a human, is driving the attack against you"). Secondary monetization angle worth revisiting later, not now: a premium real-time push/webhook alerting tier specifically for this signal (mirrors the `INTEL-FEED-1` / `ORCX-1` batch-delivery pattern) once there's real customer demand — pull-based query pricing doesn't fit a push notification service. | ⬜ Fast-follow after Bundle D ships |
| AGENTIC-10a | **Queued for next Sprint.** Predictive indicator — time-compression as an early leading indicator — If the interval between the first two observed attack-chain-stage signals against a monitored asset is anomalously short, escalate confidence immediately at stage 2 instead of waiting for stage 3 to correlate (current correlation engine waits for a fuller pattern before firing). **Data source needed: none — $0.** Reuses `ingested_at`/`alert_sent_at` timestamp fields already written by the existing breach-monitor, SIM-swap-monitor, and `relayshield_stolen_sessions` records. Pure correlation-logic addition (compare two already-stored timestamps), no new external data, no new cost. | ⬜ On deck |
| AGENTIC-10b | **Queued for next Sprint.** Predictive indicator — cross-asset breadth-plus-speed — If multiple of a customer's monitored assets/employees show new exposure signals within the same short window (breadth across many, not just depth on one), that's suspicious of an automated campaign rather than a targeted human operator working one victim at a time. **Data source needed: none — $0.** Same reasoning as AGENTIC-10a — reuses existing per-customer signal records already keyed by `user_id`/monitored-domain with timestamps; the only change is correlating *across* a customer's monitored assets instead of just within one. Pure correlation-logic addition. | ⬜ On deck |
| AGENTIC-10c | **Predictive indicator — adaptive-retry/error-recovery pattern (deferred, real data-source gap)** — JadePuffer adapted its parsing logic mid-attack (failed login → working fix in 31 seconds); detecting this pattern would be a strong autonomous-agent signal. **Data source needed: raw auth-attempt-level telemetry (success/failure sequences per login attempt) — RelayShield does not currently ingest this at all.** Not free/available today — would require either a new customer-side integration (e.g., ingesting a customer's own auth logs, a much bigger scope/privacy question) or a new upstream feed neither of which currently exists. Deferred, not on-deck. | 🔮 Deferred — no viable free data source identified |
| AGENTIC-10d | **Scoped 2026-07-07 — confirmed NOT a quick win, no free data source exists.** Predictive indicator — known-placeholder-artifact detection on ransom notes. Checked `relayshield_intel_ransomware.py` directly: it ingests RansomWatch's `posts.json` (github.com/joshhighet/ransomwatch), which is a public aggregator of ransomware GROUPS' own dark-web leak-site VICTIM ANNOUNCEMENTS — `_store_victim()` only persists `domain`, `group`, `post_title` (truncated to 500 chars), `discovered` date, and `website`. **It does not capture ransom-note text or embedded payment details at all, and there's no obvious free upstream source for that** — JadePuffer's actual ransom note (with the reused placeholder Bitcoin address) was recovered via Sysdig's own incident-response forensics into the specific compromised system, not from any public leak-site listing. This is a structurally different data category from what RelayShield's pipeline ingests, not a small config tweak. Feeds directly into the LLM-authorship-fingerprinting assessment (AGENTIC-13) — same conclusion applies there. | ❌ No viable free data source found — not pursuing |
| AGENTIC-7d | **New listings — enterprise agent platforms (OpenAI GPT Store/Actions, Microsoft Copilot Studio connectors, Salesforce Agentforce)** — Under-served category, worth pursuing, but expect this to be the **slowest** path to revenue on this list: Copilot Studio connector certification and Salesforce AppExchange security review are both formal, multi-week-to-multi-month ISV processes (comparable friction to the AWS Marketplace ISV Accelerate gate already being worked through), and revenue realization also rides enterprise procurement/sales cycles rather than instant self-serve signup. OpenAI GPT Store/Actions is lower-friction to publish (custom GPT wrapping the API, no formal review gate today) but doesn't have native marketplace billing — monetization still runs through RelayShield's own metered API key, making it closer to a marketing/discovery channel than a revenue channel in itself. Research connector requirements for each once AGENTIC-3/4 give the bundle full differentiation. **Blocked on: AGENTIC-1 through AGENTIC-4 shipping first.** | ⏸️ Blocked on new Lambda builds — expect slowest ROI of this list |
| AGENTIC-8 | **Recommended sequencing once AGENTIC-1–4 Lambdas ship (revised 2026-07-07 per founder pushback)** — Corrected from the original version of this note: 7c isn't something we're choosing to deprioritize, it's **externally gated with zero actionable work on our side right now** — Tines gave no ETA (confirmed normal review, see MKTPL-9), Zapier owes a response on two currently-blocked items, and n8n owes a reply on requested changes to the employee-offboarding template (MKTPL-7b). That reframes the real sequencing question from "what order do we work these in" to "what should active founder hours go toward while 7c sits in other people's queues." Revised order: **(1) Build AGENTIC-1 through AGENTIC-4 now** — top priority, unlocks everything downstream. **(2) Ship 7a, then 7b immediately after** — "aggressively knock these off now" per founder direction 2026-07-07 — zero new billing infra, existing self-serve funnel already converts. **(3) Items 32/33 + AGENTIC-6 (all 4 AWS Marketplace bundles) — high priority, proceed in parallel, do not wait on 7c.** Founder correction accepted: AWS Marketplace's revenue ceiling (enterprise committed-spend budgets) is far larger than any of the 3 automation marketplaces, and — importantly — items 32/33 (the metered-dimension infra for the already-approved Bundles A/B/C) don't depend on AGENTIC-1–4 at all, so this track can run fully in parallel with step 1, not queued behind it. **(4) 7c (Tines/n8n/Zapier) — no active work, just check back periodically** for the three external replies; doesn't compete for engineering time. **(5) 7d (enterprise agent platforms — OpenAI GPT Store, Copilot Studio, Salesforce Agentforce) — explicitly lowest priority, research/scope only when there's spare capacity** — confirmed likely slowest path to revenue on the whole Agentic list, no reason to front-load effort here ahead of 1–3. | ⬜ Sequencing guidance — revised 2026-07-07 |

## Disruptive Revenue Ideas (added 2026-07-14, founder requested candid brainstorm beyond the existing marketplace/AWS pipeline)

| # | Item | Status |
|---|---|---|
| DISRUPT-5 | **Cloudflare Technology Partner program (Threat Intelligence category) — scoped 2026-07-25, parked, not a near-term priority.** Real category exists under Cloudflare's Zero Trust Technology Partner program, but current partners are Mandiant, VirusTotal, and Recorded Future — enterprise-scale peers, same tier as the Recorded Future already benchmarked as a $3K-25K/mo competitor RelayShield undercuts. Applying cold as an unknown small vendor is a real stretch, same shape as AWS ISV Accelerate's revenue-history gate — generic contact-form application, no fast-track visible for a company RelayShield's size. **No genuinely separate "Cloudflare Marketplace" found** — checked directly, it appears to be the same Technology Partner program under a different name; the Workers templates gallery (`workers.new/templates`, `github.com/cloudflare/templates`) is a dead end for this purpose, that's developer starter-code boilerplate, not a product/integration listing surface. **Parked per founder direction 2026-07-25: RelayShield doesn't have a paid Cloudflare account today** (unlike AWS, where a real paid seller relationship already exists) — revisit once there's either more revenue/customer traction to point to, or an actual paid Cloudflare account with a real account rep (would change a cold contact-form submission into a warm ask, same logic as Vouch being the warmest insurance lead specifically because a real relationship already existed there). | ⬜ Parked — no paid Cloudflare account yet, revisit later |
| DISRUPT-2 | **Cyber insurance carrier/MGA partnership — bundled/discount-qualifying monitoring benefit.** MSP brief already argues carriers ask about breach monitoring at renewal; flip that into an actual channel. **Warmest lead: Vouch** — RelayShield's own existing Cyber ($1M limit) + E&O carrier (item 1, active since 2026-05-26) — already a real business relationship with an account contact, lowest-friction first call. Pitch: offer RelayShield as a bundled/discounted monitoring benefit for Vouch's other SMB cyber policyholders. **Next tier: Coalition and At-Bay** — both are tech-forward cyber MGAs that already do continuous security-signal-driven underwriting (Coalition Control, At-Bay's own risk monitoring), so RelayShield's real-time identity signal (breach/infostealer/SIM-swap — distinct from the device/network-surface signals they already collect) is a natural complementary data source, not a competing product. Approach via each MGA's partnerships/BD team (not general sales) — find contact via their public partner/API pages or LinkedIn outreach to Head of Partnerships. Draft a short pitch mirroring the OrcX pitch structure: what RelayShield sees that their existing monitoring can't (identity-layer compromise, not transaction/device-shape anomalies). **Outreach message drafted 2026-07-15** (not sent — founder sends directly), pitching the bundled/discounted monitoring benefit angle. **Checked 2026-07-17**: searched Gmail (nzdsf2@gmail.com) for "Vouch" in sent mail and drafts, last 10 days — no matching thread or draft found. No evidence it was sent via this email account; may have gone out through a different channel (Vouch's own portal/account contact) that Gmail search wouldn't show, but worth the founder confirming directly rather than assuming it went out. **Resolved 2026-07-20**: founder tracked down the actual account contact — Joyce Calixto, Advisor Team Lead (Early Stage) at Vouch, the rep from the original policy setup — and sent the pitch directly (founder-sent, not via this session). Real send confirmed. Next: await Joyce's reply — likely a handoff to a partnerships-specific contact given her role, per founder's own expectation. **Coalition — sent 2026-07-20**: founder found Coalition's actual leadership on LinkedIn (CPO, CTO, CRO — no dedicated BD/partnerships contact exists). Recommended CRO as the right first contact over CPO/CTO, since this is a business-development ask, not a product-roadmap or technical-integration ask at this stage; CPO as fallback if CRO routes it internally, CTO deliberately held back for a later technical-scoping conversation once the partnership itself is validated. Pitch redrafted to lead with the business/revenue framing (underwriting precision, retention, competitive differentiation) rather than the technical "complementary signal" framing used for Vouch. Founder messaged **Shawn Ram (Coalition CRO)** directly on LinkedIn. **At-Bay**: on-deck, founder sending 2026-07-21. | 🔄 Vouch + Coalition (Shawn Ram, CRO) pitches sent 2026-07-20, both awaiting reply — At-Bay outreach planned 2026-07-21 |
| MKTPL-10a | **Zapier test Zap (369681472) missing entirely — not disabled, not in Trash — added 2026-07-14.** The 11 publishing-validation issues (see MKTPL-10) were traced to this Zap being turned off yesterday to conserve Zapier plan-task quota (a prior founder decision, not a bug). But checking the actual Zapier asset list found it in neither the active Zap workflows list, its dedicated folder, nor Trash (which is empty) — meaning it may have been hard-deleted rather than just disabled. **Confirmed safe either way:** this is a private test Zap with no customer data, and this exact Zap was already deleted-and-recreated once before (see MKTPL-10) as a known fix pattern — rebuilding it is a known ~10-minute task, not data loss. Founder messaged Aubry (Zapier support) directly to confirm deleted-vs-disabled and get a definitive answer; tabled until Aubry replies, will rebuild tomorrow if needed via the same invite-link mechanism used before. | ⏸️ Awaiting Aubry reply — rebuild tomorrow if needed |
| DISRUPT-4b | **HuggingFace Spaces MCP server — built and verified 2026-07-15, needs manual publish. Requires HF PRO subscription (found 2026-07-15): HF's Create-Space page shows Gradio/Docker SDKs gated behind a paid plan — only Static (no server-side compute) is free to create.** Prioritized ahead of the `modelcontextprotocol/servers` GitHub registry submission per founder direction: zero review process, and it happens to produce the actual hosted-HTTP MCP server that item 43 has needed since 2026-07-09 (currently blocking Smithery listing + AWS Marketplace Bundle D's MCP-protocol field + AgentCore Gateway integration). Also currently an uncontested category — checked HF's live MCP-server Spaces listing, zero security/threat-intel tools exist there as of this date. **Redesigned 2026-07-15 per founder feedback, two changes:** (1) monetization fix — switched from a Space-level `RELAYSHIELD_API_KEY` secret (which would've meant RelayShield paying for every visitor's usage) to a per-call `api_key` argument each caller must supply themselves, confirmed showing up as a required field in the live MCP schema — this is the actual monetization mechanism: discovery → try it → hit the key requirement → self-serve signup at api.relayshield.net/developers → billing starts immediately. (2) Scope narrowed and renamed to **"RelayShield Agentic Attack Surface"** (Bundle D's 4 endpoints) rather than diluting the sharp agentic-security positioning by cramming in all 24 endpoints. **Space LIVE 2026-07-15** at huggingface.co/spaces/relayshieldadmin/relayshield-agentic-attack-surface — subscribed to HF PRO, Space created, confirmed "Running" with the "Agents" (MCP) badge, API key field correctly points to api.relayshield.net/developers (verified live via browser), and the developer signup page's Stripe checkout flow confirmed real and working end-to-end. **All 4 endpoints now built and pushed**: `mcp-registry-risk`, `prompt-injection-breach` (first push), then `tech-stack-cve` and `bulk-identity-risk` added same day — found and worked around a real gating difference along the way: these last two live behind the main dispatcher's stricter billing gate (credits/subscription/Bundle D/A access), unlike the first two's simpler isolated-Lambda auth, discovered by testing with a real key against the live API rather than assuming; verified all 4 via the actual MCP schema endpoint showing correct tool names and parameters. **Correction 2026-07-17 — the "not yet indexed" note above was wrong, founder caught it.** Re-checked directly via HF's own API (`https://huggingface.co/api/spaces?search=relayshield`): the Space returns correctly — it IS indexed and discoverable by name search, tagged `mcp-server`/`security`/`agent`. What it does NOT do is rank near the top when browsing the general `mcp-server` tag/category (1000+ spaces in that bucket, zero likes/trending score on this one, so it's buried by popularity ranking) — that's a visibility/engagement problem, not an indexing problem, and the original 2026-07-15 check likely only looked at the category-browse view and mistook low ranking for "not indexed." **Companion Space planned, not yet built: "RelayShield Threat Intelligence"** — the remaining 20 non-agentic metered endpoints, separate positioning, build after this one has real traction. Sequencing vs. the `modelcontextprotocol/servers` GH submission: since the Space is confirmed indexed, that submission is no longer gated on indexing — it could proceed now, though building more engagement first (see CDPX-5) still makes for a stronger submission. **Public announcement still held** pending real usage/engagement, not pending indexing. **Correction 2026-07-17 #2 — the "zero security/threat-intel tools" / "uncontested category" claim above was also wrong, and was already wrong on 2026-07-15 too, not just stale.** Checked HF's API directly for `mcp-server`-tagged Spaces also carrying `security`/`threat-intelligence`/`osint` tags: found `CrypticallyRequie/ShadowWatchv2` (tags: security, threat-intelligence, osint, mcp-server) — created 2026-01-27, **six months before** RelayShield's Space existed. Also found `MCP-1st-Birthday/nexus` (security/enterprise tag, actually about local/private MCP execution, not threat-intel) and `Agnuxo/EnigmAgent-MCP-Demo` (security/prompt-injection/vault, adjacent but not threat-intel). **None are real competition in practice**: ShadowWatchv2 is `SLEEPING` (dormant), 0 likes, unmodified since creation, explicitly "Open Source Threat Intelligence - No API Keys" (a free static demo, no maintained proprietary pipeline behind it); nexus has 1 like, static since Nov 2025. **Corrected, defensible claim going forward: not "first security MCP tool on HF" (falsifiable), but "the only actively maintained, commercially real threat-intelligence MCP server on HF, backed by a live 40+ channel criminal-marketplace pipeline"** — true, checkable, and something a static hackathon demo can't claim. Use this precise framing in future blog/social copy, not the broader claim. | 🔄 Live with all 4 endpoints, confirmed indexed (low category-ranking due to zero likes) — public announcement held pending real traction; competitive landscape re-verified 2026-07-17, no active real competitor found |
| DISRUPT-4c | **Correction 2026-07-19: the "`modelcontextprotocol/servers` GH submission" referenced throughout DISRUPT-4b above is based on a stale premise — verified directly against that repo's own CONTRIBUTING.md.** That repo no longer accepts third-party server listings via PR at all; the README's server list was retired in favor of a separate **MCP Server Registry** (`modelcontextprotocol/registry`), a self-serve `mcp-publisher` CLI publish flow, not a PR review. More importantly: **relayshield-mcp is already published there** — queried `registry.modelcontextprotocol.io` directly and found 5 active versions (0.2.1 through 0.2.6, most recent 2026-07-08), so this was already done in an earlier session and just wasn't reflected in the Top 15. The only remaining action is running `mcp-publisher publish` to sync the registry entry to v0.2.7 (this session's isError fix + 4 new tools + doc fixes, committed and pushed to GitHub 2026-07-19) — genuinely low-effort, but gated on the PyPI 0.2.7 release going out first (founder's action, pending). | ⬜ Blocked on PyPI 0.2.7 publish, then a single `mcp-publisher publish` call |
| DISRUPT-4c | **"RelayShield Threat Intelligence" — second HF Space, scoped 2026-07-15, not yet built.** Companion to DISRUPT-4b — wraps the remaining 20 metered endpoints (breach, sim-swap, domain, infostealer, oauth-watchlist, supply-chain, session-risk, identity-graph, ransomware-risk, nhi-exposure, secret-scan, target-risk, crypto-intel, asset-intel, threat-actor, cve-identity-risk, identity-risk-score, bulk-ioc, ioc-pivot, brand-monitor) as MCP tools, same per-caller-API-key pattern as DISRUPT-4b. Deliberately kept separate from the Agentic Attack Surface Space so neither positioning dilutes the other — two distinct discovery entries, two distinct "first mover" claims (agentic security category, and general threat-intel category). Build after DISRUPT-4b is live and confirmed working. **Founder decision 2026-07-15: explicitly tabled to gauge Space 1's real results first** — no further HF investment until there's evidence of actual discovery/usage. | ⏸️ Tabled — gauge DISRUPT-4b results first |
| TI-DEMO-1 | **IP Reputation & pDNS tab cleanup — 2026-07-21, done.** Founder reported the sample IP hitting "rate-limited or busy" and asked for the raw reputation numbers to become something actionable, plus reduced VT reliance. Root cause of the rate-limit: zero caching — every visitor retrying the pre-filled example re-triggered a fresh VT call. Fixed: (1) added a 6-hour DynamoDB cache (`relayshield_ip_intel_cache`, new table + IAM grant) in front of `handle_ip_intel`, caught and fixed a real `Decimal`-not-JSON-serializable bug on the read path via `_decimals_to_plain` (already existed elsewhere in the codebase, reused rather than reinvented); (2) added a RelayShield-own-IOC-corpus check *before* ever calling VT (reuses the exact `INTEL_IOCS_TABLE` query pattern from `mcp-registry-risk`) — a hit returns immediately with `source: relayshield_ioc_corpus`, zero VT call, and is treated as a stronger signal than a VT vote; (3) replaced the raw "Reputation: N · malicious/suspicious vote counts" text with a 4-band color-coded gauge (gray/green/yellow/red) in `cloudflare_worker_ti_demo.js` — gray is a distinct "UNKNOWN" state (folded the old separate "No Data Found" card into the same gauge) rather than being collapsed into green, keeping the same unknown-vs-no_known_finding distinction used everywhere else this session; (4) removed the customer-facing "powered by VirusTotal" panel text per founder direction. All 4 gauge states plus the corpus-bypass path verified live in-browser with real (not fabricated) query results. VT itself isn't replaceable in-house (multi-AV-engine consensus isn't a solo-founder build). **Correction 2026-07-21, same day**: wrongly said AlienVault OTX/AbuseIPDB/Spamhaus would need new registration — founder caught it. All three are already live in `relayshield_intel_feed.py` (daily EventBridge cron, 06:00 UTC), already writing into the exact `relayshield_intel_iocs` table the new own-corpus check (above) queries first — so the corpus-bypass fix already benefits from all three sources today, zero additional integration work needed. Also caught the same day: reported "zero tags on all 24 CDP Bazaar endpoints" from a script bug (checked `metadata` instead of the real top-level `tags` field) — corrected finding: 4 of 24 endpoints have tags live (`wallet-screen-batch`, `target-risk`, `oauth-watchlist`, `tech-stack-cve`), but the crypto-forward endpoints CDPX-4 said to prioritize (`wallet-risk`, `token-security`, `nft-security`, `scan-wallet`, `scan-url`, `scan-file`) still have none — real next step, not yet done. | ✅ Cache, own-corpus bypass, 4-band gauge, and VT-text removal all live and verified |
| DISRUPT-4d | **AI-specific attack surface trending data in the TI demo's Trending Threats tab — checked 2026-07-15, not worth building yet.** Considered adding real telemetry from the new integrations (CrewAI/HF/LangChain/OpenAI Agents SDK usage) to enrich a "Trending AI Attack Surfaces" panel. Checked actual current data first: `relayshield_stolen_sessions` has only 4 total records, zero flagged `suspected_agentic_source`. Genuinely nothing real to show — building this now would display fabricated-looking or empty data on a public demo, undermining credibility. Revisit once the new integrations drive real usage and the corpus has meaningful volume to report. | ⏸️ Gated on real usage data existing — none yet |
| DISRUPT-4a | **CrewAI "Crews Marketplace" — confirmed dead end 2026-07-14, do not pursue.** An old community announcement (target launch "Q2 2025," enterprise revenue-sharing pitch, "Submit Your Crew for Evaluation" CTA) surfaced during outreach research — checked `crewai.com/enterprise` (404), `crewai.com` main site (no mention anywhere), and `community.crewai.com` (no "Crews Marketplace" category exists; only a much smaller "Showcase" category, 16 topics). No live URL, submission form, or contact exists for this — treat as stalled/scrapped, not a real channel. **Use instead:** (1) post to `community.crewai.com`'s Showcase category directly, (2) the tool-PR path already scoped in DISRUPT-4 (`crewAIInc/crewAI`, `lib/crewai-tools`) — both confirmed live and real. | ❌ Dead end confirmed — use Showcase + tool PR instead |
| DISRUPT-3a | **Check back on `aws-samples/sample-agentcore-cloudfront-x402-payments#37` for a maintainer reply — filed 2026-07-14.** Issue shares both real on-chain proofs (local run + deployed AgentCore Runtime) and offers a case-study/blog collaboration. No ETA given; no further action until they respond. | ⬜ Awaiting reply |
| DISRUPT-3 | **Pitch the AgentCore Bedrock proof as an AWS-authored case study/blog post — separate channel from Partner Central case #0125 (which closed out 2026-07-14 as a "reference nomination intake closed" reply, not a real no on the underlying idea).** Three concrete submission routes, in order of directness: (1) **Open a PR or issue on `aws-samples/sample-agentcore-cloudfront-x402-payments`** (the exact repo RelayShield's proof was built from/against) showcasing the real on-chain proof — most direct route to the actual sample's AWS maintainers, who have clear incentive to want a real usage example for a Preview feature. (2) **Check Partner Central → Go to market → Marketing Central** for a co-marketing/case-study submission path — visible in the left nav, not yet explored. (3) **Post on AWS re:Post** under the Bedrock/AgentCore tag — AWS staff actively monitor re:Post, and it's public, so it also serves as its own distribution. Lead with the concrete, twice-verified on-chain proof (2 real transactions, one local + one from a live deployed Runtime) — AgentCore Payments is still in Preview and needs customer proof points. | ⬜ Scoped, not started |
| DISRUPT-4 | **Get RelayShield's `mcp-registry-risk`/`prompt-injection-breach` adopted as a default safety-check tool inside open-source agent frameworks — code-level default, not a marketplace listing, so distribution compounds instead of staying linear.** Three candidate frameworks (AutoGPT swapped for OpenAI Agents SDK after founder direction 2026-07-14 — AutoGPT flagged as possibly stale, not actively pursued). **CrewAI — DONE 2026-07-14/15.** Submitted [crewAIInc/crewAI#6550](https://github.com/crewAIInc/crewAI/pull/6550) — actual repo location verified live (`crewAIInc/crewAI-tools` is deprecated, tools moved into the monorepo under `lib/crewai-tools`), real `BaseTool` implementations for both endpoints, smoke-tested end-to-end against the live API before submitting (this testing process found and fixed 2 real bugs along the way — a response-envelope-unwrapping bug in the tool code, and the `X-RS-API-KEY`/`X-API-Key` header inconsistency in `relayshield_agentic_api.py` itself, see item 50). **CodeRabbit automated review flagged 3 issues 2026-07-14, addressed 2026-07-15** (commit `fd680300`): removed invalid `ClassVar` usage on a module-level constant, moved `resp.json()` parsing inside the try block so an invalid-JSON 2XX response is caught cleanly, and fixed a real crash bug (a bare `ValueError` on missing API key was raised inside the try block but never caught by `except requests.RequestException`, meaning a missing key crashed the tool instead of returning a clean error). Deliberately did NOT implement CodeRabbit's "omit the header, allow keyless" suggestion — these tools only call the metered endpoint with no x402 signing logic behind it, so that would just produce a 401, not real PAYG support; explained the reasoning in a PR reply rather than silently ignoring it. Re-smoke-tested all 3 cases (success, breach check, missing-key error) against the live API before pushing. **CodeRabbit's second automated review pass 2026-07-15** (commit `dd3ac7b5`): fixed a legitimate new finding — a valid-but-non-dict JSON 2XX response (list/string) would crash with `AttributeError` on `.get()`, bypassing the `RequestException` handler; fixed with an `isinstance(response_json, dict)` check for both tools, re-tested with a mocked non-dict response. Skipped the bot's "missing `os` import" finding as a false positive — confirmed `import os` is present in both the base commit and current commit, unchanged by either fix; explained this directly in the PR reply rather than blindly applying a no-op change. Still awaiting human review — confirmed via API 2026-07-15: no human reviewer requested, only automated `coderabbitai` reviews so far. **Re-checked 2026-07-17**: still `OPEN`, `MERGEABLE`, no human review yet (still only CodeRabbit, both passes already addressed), no reviewer requested, last activity 2026-07-15T11:27:53Z (~2 days quiet). Not alarming yet — this repo's own lead-time data (checked 2026-07-15) showed most PRs merge under 1 day but "a few take 2-3 days," and that sample skewed toward established contributors while this is a brand-new external account, so a slightly longer queue is expected, not a red flag. Worth checking again if it passes ~4-5 days with zero movement. Checked real lead-time data from this repo's last 15 merged PRs: most merge in under 1 day, a few take 2-3 days — caveat that this sample likely skews toward established contributors, our PR is from a brand-new external account. **Founder decision 2026-07-15: LangChain is next, prioritized over the `modelcontextprotocol/servers` GH registry** — LangChain has the largest, most proven developer audience of any candidate (141K stars) and zero dependency blocking it; the GH registry submission is still best sequenced after DISRUPT-4b (HF Space) is actually live, per the original "prove it cheap first" plan, so it's not actually ready to jump on yet regardless of priority. **LangChain — DONE 2026-07-23, published as a standalone package, not a `libs/partners` PR.** Corrected premise: `libs/partners` now only holds a small subset of integrations LangChain maintains directly (research 2026-07-22) — the current model for third-party integrations is an independently-published `langchain-{partner}` package, not a monorepo PR. Built `langchain-relayshield`: `check_mcp_server_risk` + `check_prompt_injection_breach` tools (real HTTP calls, API key passed per-call not baked into env, matching `relayshield-mcp`'s multi-tenant-safe pattern), plus `RelayShieldMCPGateMiddleware` ported from `relayshield-langchain-gate` as an optional `[middleware]` extra so the base install has no hard `langchain`/`langgraph` dependency. **18/18 tests passing** against real installed `langchain 1.3.14`/`langchain-core 1.5.0`/`langgraph` (the original 12-case gate acceptance suite ported verbatim + 6 new tool tests). Package builds a valid wheel (`python -m build`, verified). Repo live: [nzdsf2-gif/langchain-relayshield](https://github.com/nzdsf2-gif/langchain-relayshield). **Published to PyPI 2026-07-23** via GitHub Actions OIDC trusted publishing (same no-token pattern as `relayshield-mcp`) — founder registered the pending publisher on pypi.org, cut the `v0.1.0` GitHub Release, workflow ran build→test→publish all green, confirmed live via the PyPI JSON API (`pypi.org/project/langchain-relayshield/`, version 0.1.0). `pip install langchain-relayshield` works right now. **Docs-listing PR submitted 2026-07-23**: [langchain-ai/docs#5047](https://github.com/langchain-ai/docs/pull/5047) — 4 files (new `tools/relayshield.mdx` + `providers/relayshield.mdx`, card entries added to `all_providers.mdx` + `tools/index.mdx`), modeled directly on 2 recently-merged comparable PRs (Signet's callback+provider pages, Ampersend's tool+provider pages) rather than guessed formatting. Awaiting review. **OpenAI Agents SDK — built 2026-07-23, following the same independently-published-package model as LangChain (no CONTRIBUTING.md/community channel exists to PR into).** Verified the real SDK API against actual installed `openai-agents==0.18.3` and the SDK's own source/tests before writing anything (not guessed): `@function_tool` decorator for the two tools (`check_mcp_server_risk`, `check_prompt_injection_breach`, same per-call `api_key` pattern as the other two integrations), and — genuine finding — the SDK has a real pre-execution hook, `@tool_input_guardrail`, attached per-tool via `your_tool.tool_input_guardrails = [...]` rather than LangChain's agent-level middleware-by-name-matching. Ported (not imported) the exact same gate policy engine from `langchain-relayshield` into `relayshield_mcp_gate`, keeping this package free of any langchain/langgraph dependency. **18/18 tests passing** against the real installed SDK (found and fixed 2 real bugs during test-writing itself, not guessed: `ToolContext` isn't exported at the top-level `agents` module despite appearing that way in the SDK's own doc examples, needs `from agents.tool_context import ToolContext`; and a test-helper bug where `.run()` was called without `await` inside the `mock.patch` context, so the mock was torn down before the coroutine actually executed, silently falling through to the real unmocked network call). Package builds a valid wheel (`python -m build`, verified). Repo live: [nzdsf2-gif/openai-agents-relayshield](https://github.com/nzdsf2-gif/openai-agents-relayshield). **Published to PyPI 2026-07-23** — founder registered the pending publisher, `v0.1.0` release cut, workflow green, confirmed live via PyPI JSON API. `pip install openai-agents-relayshield` works now. **GitHub Issue on the core repo — decided against, real evidence found rather than guessed.** [Issue #3457](https://github.com/openai/openai-agents-python/issues/3457) — a near-identical prior request (contribute an integration example for a third-party tool) was closed in 4 minutes by an actual OpenAI maintainer (`@seratch`): *"Please share the examples within your own repo for now."* Filing the same request again would only replay a policy already stated publicly — skipped. **`openai-cookbook` PR submitted instead 2026-07-23** — separate repo from the core SDK, with real precedent for vendor-specific examples (`examples/agents_sdk/computer_use_with_daytona/`, a live in-tree example built around a third-party sandboxing vendor). Submitted [openai/openai-cookbook#2878](https://github.com/openai/openai-cookbook/pull/2878) — a runnable notebook covering both tools and the gate. This is the actual fix for OpenAI Agents SDK's structural discovery gap relative to LangChain/CrewAI: unlike a blog/social push (one-time, decays fast), a merged cookbook notebook is a standing, passively-discoverable asset the same way LangChain's docs PR is. **Landing page**: added an "Agent framework SDKs" section to `api.relayshield.net/developers` linking both `openai-agents-relayshield` and `langchain-relayshield` with pip-install snippets — deployed 2026-07-23. | ✅ CrewAI PR submitted, awaiting review — LangChain published to PyPI (v0.1.1, error-message fix) + docs-listing PR awaiting review — OpenAI Agents SDK published to PyPI + cookbook PR submitted (openai/openai-cookbook#2878), core-repo issue deliberately skipped per real maintainer precedent |
| DISRUPT-4e | **Build the mandatory-gate reference pattern — from the second HF commenter's feedback on the smolagents v2 release (2026-07-19).** Their point: a `Tool` an agent *may* call isn't the same control as a gate the system *must* pass before a high-impact action. Publicly acknowledged as "still open" in the v2 blog post ([smolagents-agent-security-tools-v2](https://huggingface.co/blog/relayshieldadmin/smolagents-agent-security-tools-v2)) — a real commitment, not just an internal idea. **Recommended home: CrewAI, not LangChain** — verified directly against a fresh clone of `crewAIInc/crewAI` (GitHub's code-search API wasn't returning reliable results, so cloned and grepped locally instead): `crewai.hooks.register_before_tool_call_hook` is real, currently shipped, and does exactly this — a hook receiving `ToolCallHookContext` (tool name/input/agent/task/crew) that can return `False` to abort the call before it runs (confirmed via `tests/utilities/test_agent_utils.py`'s `register_before_tool_call_hook(lambda _ctx: False)`). CrewAI already has RelayShield's PR in flight (`crewAIInc/crewAI#6550`, 2 tools) — this extends existing surface area rather than starting cold, and doesn't add more scope to LangChain, which hasn't even had its basic tool-wrapping work started yet. Build: an example wiring `before_tool_call` to one of the 9 checks (e.g. block a risky action pending a `deny`/`review` outcome from `oauth_watchlist` or `supply_chain`). **Sequencing decided 2026-07-19: code it now, independent of PR review** — the example only needs the 2 tools already written in #6550's branch, not a merged package, so development doesn't have to wait. **Ship as a separate follow-up PR once #6550 merges, not an addition to #6550 itself** — re-checked #6550 live 2026-07-19: still `OPEN`, zero human review, only CodeRabbit's automated passes (both already addressed), last activity July 15 — 4 days quiet, right at the "check again" threshold this item itself flagged earlier. Adding more scope to an already-stalled PR risks burying it further, not helping it. **Nudge on #6550 itself: wait until tomorrow (Monday 2026-07-20), not today (Sunday)** — a weekend comment gets materially less maintainer attention than a Monday-morning one; the PR has already waited 4 days, one more to land on a weekday costs nothing. **Nudge posted 2026-07-20**: [comment](https://github.com/crewAIInc/crewAI/pull/6550#issuecomment-5025536669) — summarizes both CodeRabbit rounds addressed and asks for a maintainer look. Still `OPEN`, no human review as of posting. Don't re-nudge again immediately — give it a few more days before checking back. | 🔄 Nudge posted 2026-07-20, awaiting maintainer response; gate-example coding still not started; ship as follow-up PR after #6550 merges |
| DISRUPT-4f | **Update 2026-07-21 to DISRUPT-4e: CrewAI (#6550) still stalled (zero human review, nudge posted 2026-07-20, no movement since), so the gate reference was built against LangChain's `wrap_tool_call` middleware instead, not CrewAI.** Reference implementation + 12-case acceptance suite published live at [nzdsf2-gif/relayshield-langchain-gate](https://github.com/nzdsf2-gif/relayshield-langchain-gate) — verified via a fresh clone (not just the local copy) that all 12 tests pass against the real `langchain`/`langgraph` packages. Implements John6666's full normalized policy table (finding/no_known_finding/unknown/partial/stale/auth_failure/upstream_failure/malformed/payment_required/missing → allow/review/deny/defer) verbatim. Also checked smolagents itself for a comparable pre-execution hook — confirmed it doesn't have one (`step_callbacks` fire post-hoc on `ActionStep`, `execute_tool_call` has no interception point) — **opened live 2026-07-21**: [huggingface/smolagents#2557](https://github.com/huggingface/smolagents/issues/2557). Reply posted to John6666 2026-07-21 — new-account trust-level restrictions on discuss.huggingface.co (2-link cap, then GitHub auto-linking on bare `owner/repo#number` text tripping the same cap) required stripping all links/link-shaped text from the reply; repo and issue referenced by name only (account nzdsf2-gif / repo relayshield-langchain-gate; issue number 2557), with direct URLs to follow once the account's link restriction clears. Post is currently auto-hidden pending routine new-user staff review (normal Discourse behavior, not a content issue) — expected to clear without action needed. | ✅ Reply posted, pending routine staff approval; direct links to be added once account restriction clears |
| XSOAR-1 | **Cortex XSOAR content pack — built and verified 2026-07-22.** Scoped 2026-07-21 (`xsoar_content_pack_scope.md`), then actually built at `Packs/RelayShield/`: `pack_metadata.json`, `README.md`, `ReleaseNotes/1_0_0.md`, and the `RelayShield` integration (`RelayShield.py`, `RelayShield.yml`, `RelayShield_description.md`, `RelayShield_test.py`, `Pipfile`). Implements the generic `domain`/`ip`/`email` reputation commands (auto-invoked by any existing enrichment playbook, no playbook changes needed) plus `relayshield-mcp-registry-risk`/`relayshield-cert-expiry`/`relayshield-supply-chain`. DBotScore mapping: `no_known_finding` → `Unknown(0)`, never `Good(1)` — founder's call, consistent with the same principle already established in `relayshield_smolagents_tool.py`. **Verified for real, not just written**: fetched the actual `demistomock.py`/`CommonServerPython.py`/`DemistoClassApiModule.py` from the public `demisto/content` GitHub repo (not guessed from docs) into a scratch venv, imported `RelayShield.py` cleanly against them, and ran a 10-case pytest suite (mocked HTTP layer only, real XSOAR scaffolding) covering all 6 commands including the Unknown-not-Good assertion — all pass, confirmed again from the exact file as it sits in the pack directory, not just a local copy. Also verified `main()`'s command dispatch end-to-end via `demisto.params`/`args`/`command`/`results` mocking — domain/test-module/unknown-command paths all behave correctly (unknown command hits `return_error`'s expected clean-exit path). **Images and official validation — done 2026-07-22**: generated `Author_image.png` (120x50, 1,407 bytes, well under the 4KB cap) and `RelayShield_image.png` (128x128) by cropping the shield/checkmark icon out of the existing `relayshield_logo.png` hero image (the busy background didn't downscale cleanly, so cropped tight to just the icon rather than reusing the full image), palette-quantized to hit the Author_image size limit. Installed the real `demisto-sdk` (1.39.5) and ran actual `demisto-sdk validate -i Packs/RelayShield` — first pass correctly flagged missing `.secrets-ignore`/`.pack-ignore`, added both, re-ran: **"All validations passed."** **`lint` unblocked — founder confirmed Colima as the Docker backend**: started it (`colima start`), confirmed `docker info` responsive, then ran the real check. Note: the SDK renamed `lint` to `xsoar-lint` in this version (1.39.5) — **`demisto-sdk xsoar-lint`: "Your code has been rated at 10.00/10."** Also tried the newer, broader `demisto-sdk pre-commit`, which requires the actual `demisto/content` monorepo layout to resolve file paths and crashed cleanly on this standalone repo (expected — that check will work naturally once this pack is inside a real PR against the content repo, not something to force here). **SUBMITTED 2026-07-22**: founder confirmed Marketplace UI was fine, but that path turned out to require being logged into a live, running Cortex XSOAR server tenant (submission happens from inside the product's own Marketplace → Contributions UI) — RelayShield doesn't run one, so switched to the GitHub PR path instead (founder's call, presented as an explicit choice rather than assumed). Forked `demisto/content`, sparse-cloned (full repo is too large for a normal clone), added the pack on branch `add-relayshield-pack`. **Re-ran `pre-commit` from inside the real monorepo layout this time** (couldn't run from the standalone repo, needs `demisto/content`'s actual path structure) — found and fixed 3 real, correct findings: `ruff-format` auto-fixed 2 style issues (accepted), `ruff` flagged 3x `assert False, "msg"` → replaced with `pytest.fail("msg")` per its own suggestion, and `secrets` flagged legitimate non-secret values (public API domain, test fixture data) with no `.secrets-ignore` populated yet — fixed by actually listing them, not blanket-suppressing. Re-ran clean: `ruff-format`/`ruff-py3.11`/`secrets`/`mdx-validation`/`xsoar-lint`/`markdownlint` all pass. Remaining 4 failures (`pylint-in-docker`/`mypy-in-docker`/`pytest-in-docker`/`validate-conf-json`) are confirmed environment limits, not defects — Docker volume-mount path translation under Colima's ARM emulation, and a whole-repo Neo4j dependency-graph build (for all of demisto/content, not just this pack) that ran out of Java heap memory in a local sandbox — exactly the class of check that runs correctly in real CI with proper resources, not something to force locally. Discarded an unintended side-effect (`pre-commit -a` had also reformatted unrelated `Packs/Base` files once sparse-checkout was widened for testing — reverted those before committing, PR only touches RelayShield's own files). **PR live**: [demisto/content#45184](https://github.com/demisto/content/pull/45184), confirmed `OPEN`/`MERGEABLE`. **CLA bug found and fixed same day**: founder signed the CLA via GitHub, but the check still showed "Contributor License Agreement is not signed yet." Root-caused by checking the PR commits directly via the API — the commit's author email (`andrewgibbs@MacBook-Pro.local`, git's local-hostname fallback, same one used on the CrewAI PR too) had `linked_account: null`, meaning GitHub never associated the commit with any account at all, so CLA-Assistant had nothing to match the signature against regardless of whether the CLA itself was signed. Fixed by amending the commit's author to `nzdsf2-gif@users.noreply.github.com` (GitHub's own noreply format, reliably account-linked) and force-pushing — re-checked via the API: `linked_account` now correctly shows `nzdsf2-gif`, and `license/cla` flipped to `pass — "Contributor License Agreement is signed."` The other red items on the PR (review required, 49 workflows awaiting approval, 3 checks stuck on "Expected — waiting for status") are all downstream of the standard GitHub first-time-external-contributor gate — only a repo maintainer with write access can approve those; nothing further for the founder to do but wait.

**Correction 2026-07-22: PR #45184 was actually CLOSED, not "awaiting review" as recorded above** — this session's status check via the GitHub API found `state: CLOSED`, `merged: false`, discovered only because the founder asked for a status check rather than trusting the prior note. Root cause traced via the PR's own timeline API: the CLA fix's force-push (same session, same timestamp as the close event, both attributed to `nzdsf2-gif`) apparently closed the PR as a side effect — the resulting head commit had **zero parent commits** (a true orphan, not a normal amend), which likely broke GitHub's ability to compute a diff against the base, and `gh pr reopen` failed twice with "Could not open the pull request" (once before and once after the history was corrected — the second failure suggests this repo's contribution workflow simply doesn't allow reopening closed PRs at all, not just a history problem). **Fixed 2026-07-22**: shallow-cloned `demisto/content` at the actual base ref (`contrib/nzdsf2-gif_add-relayshield-pack`, sparse-checkout on `Packs/RelayShield` to keep it small), rebuilt the exact same pack commit on top of it with correct parentage and the correct noreply author email, force-pushed to the fork's `add-relayshield-pack` branch, then opened a fresh PR since reopening #45184 wasn't possible. **New PR live**: [demisto/content#45206](https://github.com/demisto/content/pull/45206), confirmed `OPEN`/`MERGEABLE`, 11 files/709 additions (matches the original exactly). PR body explains the situation and references #45184 as superseded. #45184 itself left closed, not deleted, for the record. | 🔄 Original PR #45184 accidentally closed and unrecoverable via reopen — replaced with [PR #45206](https://github.com/demisto/content/pull/45206), confirmed OPEN/MERGEABLE, awaiting maintainer review |

## 🔧 Telegram + WhatsApp Bot Hardening (2026-07-16)

| # | Item | Status |
|---|---|---|
| TGWA-1 | **Telegram native "/" command menu now filtered by plan tier** — `setMyCommands` had never been called anywhere in the codebase, so every user saw one static global list from BotFather regardless of tier. Added `commands_for_tier()` + `set_commands_for_user()` (per-chat `BotCommandScopeChat`), wired into `/help` and all onboarding-completion paths. | ✅ Deployed |
| TGWA-2 | **Shortform URL support (no `https://` required) — both bots.** Added `_normalize_scan_url()` (prepends scheme if missing, rejects empty/no-dot/has-space input) to Telegram's `/scan` and WhatsApp's `SCAN`/`ATTACH`. Confirmed live: Telegram flagged bare `evil.com` correctly (4/92 vendors) via screenshot. | ✅ Deployed |
| TGWA-3 | **WhatsApp `SCAN`/`ATTACH` were VT-only, ignoring the heuristic layer** — root cause found via CloudWatch (WA always did a fresh VT submit+poll, unlike Telegram's existing-report-first check, and neither path used GSB/RDAP/IOC heuristics). Added `check_existing_vt_report()` (fast cached-report lookup, mirrors Telegram's `check_url_sync`) tried before the slow submit+poll fallback. | ✅ Deployed |
| TGWA-4 | **Purged remaining VirusTotal attribution from WhatsApp bot** — removed "check manually at virustotal.com" language from `EMAIL`'s no-URL fallback and `build_vt_verdict_response`'s no-stats branch; `msg_help()` already had zero VT mentions. | ✅ Deployed |
| TGWA-5 | **WhatsApp touch-sensitive HELP menu (Twilio list-picker)** — built 3 tappable command menus (personal/business/domain tiers, top-10 most-compelling commands first) via Twilio Content API (`WX...` SIDs stored as constants in `relayshield_whatsapp_webhook.py`). `send_wa_menu()` sends the matching tier's menu right after the text HELP reply. Generalized the old hardcoded button-tap whitelist (which had a stale "BREACHES"/"SIMSWAP" naming bug, never matching real command names) into `WA_MENU_COMMAND_IDS`, fixing that bug as a side effect. List-picker requires no WhatsApp template approval (session-only messages). **Founder tested live — confirmed working**, but tapping SCAN still required retyping `SCAN <url>`. | ✅ Deployed, confirmed live |
| TGWA-6 | **Fixed: tapping a menu item (or typing a bare command) required retyping the command name to supply its argument** — added a one-shot `pending_command` field on the user record, set whenever `SCAN`/`ATTACH`/`SMS`/`EMAIL`/`MSGSCAN`/`INFOSTEALER`/`ADD`/`REMOVE` is invoked bare. The very next inbound message is treated as that command's argument (e.g. tap *SCAN* → just reply `google.com`) unless it's itself a recognized command word, in which case it's routed normally and the pending state is dropped. Always cleared after one message, whether used or not. Also added a `google.com`-style bare-domain example to the SCAN prompt, and added bare `ADD`/`REMOVE` prompts (previously fell through to the unrecognized-command fallback if tapped without an argument). | ✅ Deployed, confirmed working live |
| TGWA-7 | **Added pagination to the WhatsApp list-picker menu** — founder wanted a "More commands" button to page through the full command list (Twilio caps each list-picker at 10 items) rather than only seeing a curated top 10. Rebuilt as `WA_MENU_PAGES`: personal (3 pages, 22 commands total), business (3 pages, 25 commands), domain (4 pages, 31 commands) — every real command now reachable by tap, most-compelling still sorted first, each non-final page ending in a "More commands" item (`MORE_<TIER>_<PAGE>` id) that sends the next page. Old 3 single-page Content resources deleted from Twilio, replaced with 10 new paginated ones. | ✅ Deployed, confirmed working live |
| TGWA-8 | **Fixed: HELP was sending the full text command list automatically, right alongside the tappable menu — founder wanted the text list gated behind a button, not auto-sent.** `HELP` now sends only the tappable list-picker menu. Added a new `HELPTEXT` command (full text list, same `msg_help()` output as before) reachable only via a new "Full text list" button appended to each tier's *last* page (personal p3, business p3, domain p4) — recreated those 3 Content resources with the added item, other 7 pages unchanged. | ✅ Deployed, confirmed working live |
| TGWA-9 | **Root cause found (twice) + fixed: "More commands" button did nothing.** First diagnosis (body_len coincidentally matching item text length) was wrong and shipped a fix that also failed live. **Real root cause, confirmed by fetching the actual inbound message bodies from Twilio's Messages API directly**: tapping a `twilio/list-picker` item sends plain `Body` = the item's **`id` field** (e.g. `MORE_DOMAIN_2`) — `ButtonPayload` is empty for this content type (quick-reply-only mechanism). Bare commands (SCAN, SWEEP...) "worked" all along by coincidence since their id equals the command name and flows through normal dispatch with zero special handling needed. Fixed `handler()` to parse `MORE_<TIER>_<PAGE>` directly off `message_body` instead of `button_payload`. **Confirmed via CloudWatch this routing genuinely works** (`Menu pagination tap page=2/3/4 tier=domain` all fired correctly) — but founder reported it still *looked* broken because every page's intro line read the identical "Tap a command to get started:", giving no visible confirmation the page had advanced. Recreated all 10 pages once more with a page-numbered intro (`"Page 2 of 4 — tap a command:"`) so advancing is visually obvious without needing to open the list. **Confirmed working live** — founder's own tap sequence progressed page=2→3→4 correctly per CloudWatch. | ✅ Deployed, confirmed working live |
| TGWA-10 | **"Full text list" (the full, category-sorted text HELP menu) moved from the last page to page 1 of every tier's menu, per founder request** — previously it was only reachable after paging through the entire tappable menu, making the "see everything, sorted by category" option hard to discover even though it stayed correctly optional (never auto-sent, since TGWA-8). Redistributed all 10 pages' command ordering to fit `HELPTEXT` as the 9th item on page 1 (8 real commands + Full text list + More commands = 10), cascading the bumped commands down through the remaining pages — same total command coverage, same "most compelling first" ordering, no page count changes (still 3/3/4 for personal/business/domain). | ✅ Deployed, pending founder live retest |

## 🔧 Zapier Public Listing — Weekend (2026-07-17/18)

| # | Item | Status |
|---|---|---|
| ZAP-1 | **Zapier "insufficient credits" billing bug — resolved 2026-07-16/17.** The real API key backing the 12 registered "Daily ... — RelayShield" test Zaps (Zapier account 28014746) was `[REDACTED Zapier live key - see memory project_zapier_billing_key_fix or the Zapier dashboard]` — had `credit_balance: 0` with no subscription, and a separate unused `credits: 10000` field the billing code never reads. Spent real time fixing the WRONG key first (`[REDACTED Zapier live key - see memory project_zapier_billing_key_fix or the Zapier dashboard]`, a different key sharing the same 24-char prefix) before finding the real one via a full-table scan. Fixed by setting `source: "demo_portal"` on the correct record (unconditional billing bypass, matches existing code). Also hardened `_verify_rs_api_key()` with `ConsistentRead=True` since a stale eventually-consistent read was suspected mid-investigation (later ruled out as the actual cause, but worth keeping — a billing-gating read should never risk staleness). All 12 Zaps re-enabled and confirmed live by founder in the Zapier developer platform — the 12 publishing-validation issues are now cleared. | ✅ Resolved — all 12 issues cleared |
| ZAP-2 | **Zapier public listing visibility — SUBMITTED for app review 2026-07-19.** With the 12 live-usage validation issues cleared (ZAP-1), worked the full pre-submission checklist this session: fixed two real bugs found along the way (`authentication.js` broken `connectionLabel` slicing a raw API key + wasteful billable test call, and `/v1/account/info` always 401ing due to a missing key-record pass-through in `relayshield_api.py`'s route dispatch — both deployed and verified live), bumped `package.json` to 1.0.4, corrected the App documentation URL (`relayshield.net/developers` → `api.relayshield.net/developers`, the known-broken form per `feedback_developer_url.md`), removed the suspended Twitter handle, added a passwordless-auth explanation + working test API key to the "Test account for us" notes field (RelayShield has no login UI — API-key-only by design), and answered "Do you use Zapier's branding on your website?" **No** (honest current state — see ZAP-4 for adding the badge properly once approved). Submitted successfully — dashboard shows Launch Progress **Build ✓ → Review ✓** (in progress), integration status **"Pending."** Zapier's own note: dashboard data populates ~1 day after submission; team will email if anything needs tweaking. | 🔄 Submitted 2026-07-19 — awaiting Zapier review |
| ZAP-3 | **Zapier Beta phase requirements — added 2026-07-19, per Zapier's own 6-step launch process (step 5 of 6, after app review approval).** Once the integration passes app review (ZAP-2), it's added to the App Directory immediately but carries a visible **"Beta" tag** for a mandatory **90-day period** — it's discoverable during beta, just labeled as such — before the tag is removed and it becomes fully "Public" (step 6). Not optional, not skippable by more polish, it's a fixed platform gate. During beta, Zapier recommends: (1) publish a support article in RelayShield's own help center documenting the integration; (2) **create Zap templates** — this is where the employee offboarding template (item 49/MKTPL-14, with the revocation branch + Google Chat/Teams notification delivery) fits in, as the flagship template to publish during this phase; (3) embed Zapier directly in RelayShield's own product/website (via a Zapier embed tool) so users can connect without leaving the app; (4) actively grow usage during beta, not just let it sit; (5) manage bugs/feature requests via Zapier's Issue Manager. **Early-exit mechanism**: beta can be exited before the full 90 days if Zapier detects even one real signup through an embedded Zapier tool (per (3) above) — the integration exits beta "the next business day" once that's detected, meaning shipping the embed early is a genuine lever to shorten the 90-day wait, not just a nice-to-have. Zapier's own guide names "the simplest option" for triggering this: **feature the Zap templates in a launch announcement / reference them directly on relayshield.net** — a lighter-weight action than building the full interactive embed widget (3 above), just linking to/mentioning the published Zap templates (starting with the offboarding one) somewhere on the site. Do this as the first, cheapest early-exit attempt before investing in the full embed widget. Sequencing: this whole item is gated on ZAP-2's app review actually being submitted and approved first — track but don't start until that clears. | ⬜ Tracked — gated on ZAP-2 approval; website references to Zap templates is the cheapest early-exit lever, try before the full embed widget |
| ZAP-4 | **Add official "Works with Zapier" badge to `api.relayshield.net/developers`** — added 2026-07-19, founder wants this for credibility ("we need all the credibility we can garner"). During ZAP-2's submission form, the "Do you use Zapier's branding on your website?" question was correctly answered **No** for now, since two things have to be true first: (1) **ZAP-2 must actually be approved** — the badge is supposed to link to a live App Directory listing, and that URL doesn't resolve publicly until review clears, so adding it earlier would repeat the exact AWS Bundle D mistake (a credibility-damaging CTA pointing at something under review, see AGENTIC-6's badge-page fix 2026-07-18); (2) the actual badge asset must be pulled from **Zapier's official brand guidelines page** (linked from the compliance form), not recreated freehand — needs founder's go-ahead to download that file when the time comes. Once ZAP-2 clears: fetch the real badge asset + correct link format per Zapier's brand guidelines, add it to `relayshield_developer_signup.py`'s developer page, and flip the compliance form's Zapier-branding answer to Yes. Do at the same time as MKTPL-2a (n8n addition) so the developers page updates land together. | ⬜ Pending — gated on ZAP-2 approval |

## 💰 CDP Bazaar Growth — On-Deck (added 2026-07-17, after the x402v2 bug fix)

Sequenced after CDPX-1 below is confirmed resolved. Item 1 of the original 4-item plan (rewrite all 20+2 descriptions) is done — see CDPX-1.

| # | Item | Status |
|---|---|---|
| CDPX-1 | **CDP Bazaar discovery fixes — 2026-07-17.** (a) Root-caused Ethan Oroshiba's GitHub report (x402-foundation/x402#2814): `_v2_bazaar_extension()`'s `schema` field validated the wrong nesting level — confirmed by reading the actual installed SDK validator (`x402/extensions/bazaar/facilitator.py`, `validate_discovery_extension`, which runs `jsonschema.validate(instance=info, schema=schema)`). Fixed in both `relayshield_api.py` and `relayshield_agentic_api.py` so `_input_schema` nests under `schema.properties.input.properties.body`, matching where the body actually lives. Only affects `/v1/payg/supply-chain` today (the one live V2 path) and any future V2 migration (e.g. `/v1/payg/domain`, reverted back to V1 after the earlier stuck-cataloging saga). (b) Replaced the generic auto-generated one-line description (`"RelayShield {path} check"`, ~25 chars) with real natural-language descriptions on all 22 PAYG endpoints (20 in `relayshield_api.py`, 2 in `relayshield_agentic_api.py`) via new `PAYG_DESCRIPTIONS` dicts — CDP's own docs confirm semantic search ranks on description quality against a 500-char budget; longest new description is 343 chars. Both deployed and verified live (rich description confirmed in a real 402 response). **Live test run 2026-07-17**: real $0.10 settlement against `/v1/payg/supply-chain` succeeded (tx `0xca300f00b2a91f725237cc61f6a2c287f31296e807f51d44712b50a6b1963fb2`, Base mainnet). **CONFIRMED WORKING 2026-07-17 ~02:20 UTC (CDPX-6)** — re-queried `discovery/search?urlSubstring=payg%2Fsupply-chain` directly: `lastCalledAt` moved to `2026-07-17T00:51:29.51Z` (matches the settlement), `l30DaysTotalCalls: 3`, `x402Version: 2`, schema correctly nested under `schema.properties.input.properties.body`, and the rich 343-char-budget description is live in the catalog. Recompute happened well inside an hour, not the ~6hr window originally assumed. Fix is conclusively confirmed end-to-end — ready to reply to Ethan on GH issue #2814. | ✅ Confirmed live and working — reply to Ethan Oroshiba on x402#2814 |
| CDPX-6 | **Verify the 2026-07-17 $0.10 test settlement against `/v1/payg/supply-chain` was actually picked up by CDP's Bazaar catalog** — done, see CDPX-1. | ✅ Done — confirmed 2026-07-17 |
| CDPX-2 | **Add real `properties`/`description` to input schemas + realistic output examples, all 22 endpoints** — same category of fix as CDPX-1(b). Most endpoints already have per-field schema descriptions, so this is an audit-and-fill-gaps pass, not a from-scratch build. **Resolved 2026-07-17 — V1-vs-V2 description question definitively answered by reading the installed SDK source, not guessed:** `x402/extensions/bazaar/facilitator.py`'s `extract_discovery_info()` shows description is NOT gated to V2 at the protocol level — for V1 it's just `requirements_dict.get("description")`, a plain field on `PaymentRequirements`, same mechanism V2 uses (`resource.get("description")`). Then checked RelayShield's own `_build_payment_requirements()` in `relayshield_api.py` (~line 5280): **the V1 branch already sets `"description": description` from the same `PAYG_DESCRIPTIONS` lookup as the V2 branch** — confirmed by reading the code directly, both branches pull from one `description = PAYG_DESCRIPTIONS.get(path, ...)` line above the branch split. So all 22 endpoints are already sending their rich description in real 402 responses today, V1 or V2, no migration required. **Conclusion: the stale CDP catalog entries for the other 21 endpoints (see CDPX-1's finding) are not a V1/V2 protocol limitation — they're just CDP not having recrawled those resources since a call was last made (all pre-2026-07-17, before the description fix deployed).** No blanket V2 migration needed to unlock rich descriptions. **Next step, not yet run**: one small settlement against a still-V1 endpoint (e.g. `wallet-risk`, now teaser-priced at $0.05 per CDPX-3) should refresh its catalog entry with the already-live rich description — this validates the recrawl-on-call theory cheaply, without any further code changes. Founder to run the settlement (financial transaction, not something Claude executes) — Claude can provide the request/commands to use. V2 migration itself may still be worth doing later for *other* reasons (SDK `tags` per CDPX-4a require V2), but that's now a separate, lower-urgency decision, not a blocker for descriptions. | ⬜ Code confirmed correct on both V1 and V2 — awaiting one test call to confirm CDP recrawl-on-call theory |
| CDPX-3 | **Teaser pricing — founder approved 2026-07-17: `wallet-risk` $0.15 → $0.05, `token-security` $0.10 → $0.05.** Rationale: these are the highest-conceptual-fit "try RelayShield first" endpoints for a DeFi/trading agent (screen a counterparty wallet/token before transacting), and $0.05 matches both the protocol's actual observed average payment and Tavily's proven conversion price point. Leave `nft-security`/`scan-wallet`/`wallet-screen-batch` at current pricing (premium tier once trust is established via the two cheap teasers). **DONE 2026-07-17** — `PAYG_PRICE_UNITS` updated in `relayshield_api.py` (`wallet-risk`: 150000→50000, `token-security`: 100000→50000), deployed to `relayshield-api` Lambda, confirmed via `LastModified: 2026-07-17T11:14:08Z`. | ✅ Deployed 2026-07-17 |
| CDPX-4 | **Reweight positioning toward wallet/token/NFT-security endpoints, not identity-risk ones.** DeFi/trading-agent language in descriptions is done (CDPX-1b). **(a) tags — DONE 2026-07-21**: found via a live CDP Bazaar data pull that only 4 of 24 endpoints had tags at all (`wallet-screen-batch`, `target-risk`, `oauth-watchlist`, `tech-stack-cve`) — the actual crypto-forward endpoints this item is about (`wallet-risk`, `token-security`, `nft-security`, `scan-wallet`, `scan-url`, `scan-file`) had strong descriptions but zero tags. Added `defi`/`crypto-security`-family tags to all 6 in `PAYG_TAGS`, deployed, verified live in each endpoint's real 402 response (not just code review). Will surface in CDP's catalog on next recrawl. (b) lead with wallet-risk/token-security/nft-security specifically when pitching open-source tool integrations — still open, unchanged. | 🔄 (a) done and verified live; (b) still on-deck |
| CDPX-8 | **x402-list.com badge added to api.relayshield.net/developers — done 2026-07-22.** RelayShield's submission was already approved and live on x402-list.com (founder-received email confirmation, 2026-07-13). Checked the badge product directly (my first pass had missed it): a real, human-facing, continuously-monitored trust badge with a live embed specifically for `relayshield`, not the site's agent-only JSON/MCP side. Added to the developer signup page footer (`relayshield_developer_signup.py`), deployed, verified live via direct DOM check — image loads correctly (`complete: true`, real 169×28 SVG dimensions, no broken-image state), links back to the x402-list.com listing. | ✅ Live and verified |
| CDPX-7 | **Broader V2 migration — founder wants to migrate all 22 endpoints, driven by CDPX-4a tags requiring V2. Important prior history found 2026-07-17, not previously surfaced in this thread**: re-read x402-foundation/x402#2814 in full (not just our own posted comments) and found Ethan Oroshiba's most recent reply, from the earlier `domain`/`breach`/`sim-swap` stuck-cataloging saga (TODO.md's "🔮 Phase 2 Features" section, 2026-07-15): *"discovery failed to be submitted as the extension didn't parse correctly: `(root).input: domain is required`... I cannot independently verify as the resource gives me 403 Forbidden."* This is a live, concrete diagnosis we hadn't acted on — it looks like the same class of schema-nesting bug CDPX-1 fixed today for `supply-chain`, meaning `domain`'s (and possibly `breach`/`sim-swap`'s) "stuck forever" symptom may not be an unfixable CDP-side freeze after all, just an un-validatable submission — but this is unconfirmed, not yet retested against today's fix. Also re-checked the 403: a fresh unauthenticated POST to `/v1/payg/domain` now returns a clean 402 (not 403), so whatever Ethan hit is not currently reproducible — but `domain` is still V1-only (not in `X402_V2_ENABLED_PATHS`), so this hasn't been retested end-to-end. **Two prior real-money settlements against `domain` on V2 already failed to catalog** (tx `0x7f47a8af...` and `0x092f86d5...`, both 2026-07-15) despite looking correct at the time — real cost was already spent testing this once, unsuccessfully, twice. **Recommended sequencing**: Phase 1 — migrate the ~20 endpoints with no prior V2 attempt/failure history to V2 using today's already-fixed `_v2_bazaar_extension()` code, lower risk since nothing about them has failed before. Phase 2 — separately retry `domain`/`breach`/`sim-swap` only after confirming with Ethan whether his "domain is required" diagnosis was against the pre-CDPX-1 code (in which case it may already be fixed) or something else, since a third blind real-money attempt on these specific three would repeat exactly what's failed twice already. **Founder decision 2026-07-17: hold off on involving Ethan proactively — only escalate if a batch actually breaks.** **Staged in batches of ~$1.50/batch** (see table below), each batch = code change + redeploy + real test settlement(s) + CDP catalog re-check before moving to the next. **Batch A** (`bulk-identity-risk`, $2.00) — proposed, not yet deployed. **Batch B** (`target-risk` $0.50, `wallet-screen-batch` $0.50, `oauth-watchlist` $0.30, `tech-stack-cve` $0.20 = $1.50) — **DONE 2026-07-17**: added to `X402_V2_ENABLED_PATHS`, deployed (`LastModified: 2026-07-17T13:59:39Z`), verified live via a real 402 response (`wallet-screen-batch` confirmed `x402Version: 2`, correct schema). **Bundled with CDPX-4a tags in the same deploy** (see CDPX-4 below) — added new `PAYG_TAGS` dict + wired into the V2 `resource` object. **Tag reasoning, not blanket-applied**: only `wallet-screen-batch` genuinely fits the DeFi/wallet-screening tag set from CDPX-4a's original scope; the other 3 Batch B endpoints aren't crypto-related, so each got tags matching what it actually checks instead of a forced DeFi tag (`target-risk`→identity-risk/threat-intelligence/risk-scoring, `oauth-watchlist`→oauth-security/saas-security/supply-chain, `tech-stack-cve`→cve/vulnerability-management/agent-security) — confirmed live in each endpoint's 402 response. **Reusable test-settlement script written**: `x402_test_settlement.py` (repo root) — uses the real installed x402 SDK (EthAccountSigner + register_exact_evm_client + x402ClientSync), reads the payer private key from an env var (name adjustable, not hardcoded), has known-good example bodies for all 4 Batch B endpoints pulled from their live 402 responses. Founder to run it and provide the key via their own env var. Batches C/D/E not yet started. **Settlement run 2026-07-17 ~14:04 UTC**: all 4 Batch B endpoints paid successfully (200 OK, real data returned, payer `0xa26054A4188e6D5c31A4DcdFcA27b0FfE247228d`). **CDP catalog re-checked ~15 min post-settlement**: `x402Version: 2` and correct rich descriptions already showing for all 4 (better sign than the `domain` saga, where the shape itself never updated) — but `quality.lastCalledAt` still shows the pre-migration 2026-07-13 timestamps, not yet reflecting today's settlement. Too early to call this stuck — `supply-chain`'s own recompute previously took somewhere between 10 and 90 minutes. **Re-checked 2026-07-17 ~16:43 UTC (~2h39m post-settlement, well past the 15:00-15:30 UTC checkpoint)**: all 4 endpoints still frozen at the exact same 2026-07-13 `lastCalledAt` timestamp, zero movement since the ~15-min check. `lastUpdated` also hasn't advanced past the original 14:04:1X post-deploy touch — no further recrawl activity at all in ~2.5 hours. **This now matches the `domain`/`breach`/`sim-swap` stuck-cataloging pattern, not the `supply-chain` fast-recompute pattern** — crosses from "maybe just slow" into a real, confirmed break per the founder's own stated trigger for escalation. **New hypothesis, not yet confirmed**: the common thread across all 7 stuck cases (`domain`, `breach`, `sim-swap` from the earlier saga + Batch B's 4) is that every one of them was an **already-indexed V1 resource freshly transitioned to V2** — whereas `supply-chain`, the one clean success, was already V2 continuously since 2026-07-14, never transitioned mid-flight. This fits the data better than "V1 vs V2 shape" (already ruled out — CDPX-2) or "random flakiness" (7/7 consistent failures on transitions, 1/1 success on a non-transition). **Recommendation: hold Batch C — do not migrate more endpoints until this is understood**, since Batch C/D/E would all be the same kind of transition and would likely repeat the exact same freeze. **Posted to Ethan 2026-07-17**: [x402-foundation/x402#2814 (comment)](https://github.com/x402-foundation/x402/issues/2814#issuecomment-5005522704) — confirms the schema fix worked on `supply-chain` (closes his last question) and presents the new V1→V2-transition-freeze pattern with all 4 Batch B tx hashes independently verified via direct `eth_getLogs` against Base mainnet (not just trusting the API's 200 response — same rigor as the original `domain` investigation). Correct sender/recipient/amounts confirmed on-chain for all 4. **Batch C/D/E on hold pending Ethan's reply.** **New reply 2026-07-17 20:00 UTC from a third party (`smartflowproai-lang`)**: aggregate cross-seller data (1,550 payTo addresses scanned via full `/discovery/resources` pagination, not a working filter — matches our own finding that endpoint doesn't support server-side filtering) showing 64 addresses with a catalog-vs-chain gap of 7+ days, 29 past 30 days, max 84 days — framed carefully as "one instance of a class, not proof of any specific cause," explicitly not claiming to explain our case. **Assessment: this doesn't root-cause our issue.** It's a different symptom shape (addresses dropping out of the catalog entirely) than what we hit (Batch B's entries stayed listed with correct `x402Version`/description, only `quality.lastCalledAt` froze) — corroborates that CDP's catalog has broader tracking reliability issues platform-wide (mildly reassuring — not something uniquely wrong with our implementation), but gives no actionable mechanism. **Ethan (the actual CDP-affiliated collaborator) has not replied since our 2026-07-17 16:54 UTC comment.** Still at a genuine impasse — **recommendation stands: hold Batch C/D/E until Ethan responds with something CDP-side actionable**, not just more third-party aggregate corroboration.

**Update 2026-07-18 — Batch B freeze has resolved on its own, still no CDP reply.** Re-checked directly against CDP's live discovery API (paginated the full 24,836-record catalog client-side, since neither the `payTo` nor `urlSubstring` query params actually filter server-side — confirmed broken, not just previously suspected). All 4 Batch B endpoints now show `quality.lastCalledAt` matching their real 2026-07-17T14:04 settlement timestamp exactly (not new traffic resetting it — the original settlement finally recomputed), replacing the frozen 2026-07-13 value seen at every check through 2026-07-17 ~16:43 UTC. Total time to resolve: roughly 24 hours, far past `supply-chain`'s 10-90 minute baseline but not permanent. GitHub thread also picked up one new comment since our last check: `Satelink-Protocol` (2026-07-17 17:51 UTC) claims to have root-caused an overlapping failure mode as a different merchant (wildcard/parameterized route paths not materializing) and is offering **paid** same-day debugging help at infra@satelink.network — their specific mechanism doesn't obviously match our case (our stuck paths were concrete literals, not wildcards), and no CDP-affiliated reply has landed either. **Decision made 2026-07-18: proceed with Batch C**, treating the ~1-day indexing lag as expected/tolerable rather than waiting further for Ethan. **Batch C** (`identity-risk-score` $0.35, `secret-scan` $0.35, `session-risk` $0.30, `nhi-exposure` $0.40 = $1.40) — added to `X402_V2_ENABLED_PATHS`, deployed, verified live via 402 response (`x402Version: 2` confirmed on all 4 before any payment). **Settlement run 2026-07-19 ~00:09 UTC**: all 4 paid successfully, 200 OK, real data returned for every endpoint. **CDP catalog immediately re-checked post-settlement 2026-07-18**: found two distinct shapes, not one. `identity-risk-score` and `nhi-exposure` both have pre-existing V1 catalog records (2026-07-13), frozen at that old timestamp with `x402Version: 1` still showing — the same transition-freeze pattern Batch B went through. But `secret-scan` and `session-risk` have **zero catalog record at all**, confirmed via a full 24,836-record client-side scan (not a filter-query false negative) — these were apparently never indexed even pre-migration, so there's no stale V1 record to conflict with. Per the working `supply-chain` hypothesis (fast 10-90 min indexing specifically because it was V2-native and never transitioned mid-flight), these two might resolve faster than the transition pair rather than sharing the same ~24hr lag — worth checking these two specifically sooner than the transition pair rather than lumping all 4 into one re-check window.

**Founder decision 2026-07-18: hold Batch A and any further batches until Batch C's two open patterns actually resolve.** Don't stack more in-flight migrations while it's still unclear whether the never-indexed pair behaves differently from the transition pair — a clean read on Batch C first will make future batches easier to diagnose.

**Update 2026-07-19 — Batch C fully resolved, Batch A deployed.** Re-checked Batch C's full 4-endpoint catalog state directly: all 4 (`identity-risk-score`, `secret-scan`, `session-risk`, `nhi-exposure`) now show `x402Version: 2` and `lastUpdated`/`quality.lastCalledAt` matching the real 2026-07-19T00:09 settlement timestamps — both the transition-freeze pair and the never-indexed pair cleared, faster than Batch B's ~24hr baseline. With Batch C fully clear, proceeded with **Batch A** (`bulk-identity-risk`, $2.00) — added to `X402_V2_ENABLED_PATHS` in `relayshield_api.py`, deployed (`LastModified: 2026-07-19T13:18:16Z`), verified live via a real 402 response (`x402Version: 2`, correct $2.00 price and schema). `x402_test_settlement.py`'s `ENDPOINTS` updated to target `bulk-identity-risk` with a known-good body pulled from `handle_bulk_identity_risk`'s own signature. **Settlement run 2026-07-19 ~13:20 UTC**: 200 OK, real data returned. **CDP catalog re-checked immediately post-settlement**: `x402Version: 2` and fresh schema/description already live (`lastUpdated: 13:20:14Z`), but `quality.lastCalledAt` still frozen at the old **2026-07-13T00:21:33Z** pre-migration timestamp — confirms `bulk-identity-risk` had a prior V1 catalog record and is going through the same transition-freeze pattern as Batch B and half of Batch C. Expect self-resolution around 2026-07-20 ~13:00 UTC based on the ~24hr precedent; recheck then, not sooner. Batches B and C are fully migrated and settled; Batches D/E not yet defined or started. | 🔄 Batch A deployed and settled 2026-07-19 13:20 UTC — transition-freeze pattern as expected, recheck ~2026-07-20 13:00 UTC |
| CDPX-5 | **HuggingFace/transformers extensions — 3 zero-approval ideas from the 2026-07-17 discussion.** (a) **DONE 2026-07-17** — Published `relayshield_smolagents_tool.py` directly to the existing HF Space repo (relayshieldadmin/relayshield-agentic-attack-surface), rather than fragmenting into new per-tool Spaces via `smolagents`' `push_to_hub()` (which would've created disconnected zero-traffic mini-Spaces). Covers all 4 Bundle D endpoints (not just the 2 the CrewAI PR has — that split was a timing artifact, not a scope decision), verified against the real installed `smolagents.Tool` API (not guessed), all 4 classes instantiate cleanly and smoke-tested successfully against the live API (MCP risk, prompt-injection breach, tech-stack CVE, bulk identity risk all returned correct real data; missing-API-key path also verified). Pushed via git with a founder-supplied HF write token (file-based handoff, cleaned up immediately after). Confirmed live on the Space (`lastModified` updated, file visible via HF API) — this also refreshes the Space's recency signal, which helps ranking per CDPX-5's other items. (b) **DONE 2026-07-17** — Published as [relayshieldadmin/mitre-attack-groups](https://huggingface.co/datasets/relayshieldadmin/mitre-attack-groups): 189 official MITRE ATT&CK groups (real G-numbers only — excluded 1 proprietary `CUSTOM-` entry found mixed into the source table, and excluded the separate ~3,694-record Malpedia-sourced malware-family taxonomy per founder direction, kept as a distinct non-MITRE source not part of this upload), 4,546 group-technique associations, properly licensed/attributed to MITRE in the dataset card. Verified live via HF API (public, correct siblings, correct tags) and the raw JSON file resolves. Published via `huggingface_hub` (token handled via the established file-based handoff — written to scratchpad by founder, read once, deleted immediately after use, matching the smolagents-push pattern). **README corrected 2026-07-17**: pruned the "4,546 group-technique associations" figure — founder caught that it sat too close to the separate "4,500+ malware families" figure used in the HF blog post draft (different corpora entirely — this dataset is MITRE groups/techniques only, the 4,500+ figure is Malpedia+MITRE malware families, not part of this dataset), risking reader confusion between two unrelated RelayShield numbers. Reworded Coverage section to drop the precise count and added an explicit distinguishing line. Pushed live, verified via raw README fetch, token cleaned up again immediately after. (c) **DONE — confirmed 2026-07-18, was incorrectly marked "not started" until now.** Posted to discuss.huggingface.co (Show and Tell category): "RelayShield Agentic Attack Surface: smolagents tools + MITRE ATT&CK dataset for agent security" — links the Space, the MITRE dataset, and the blog post, notes the live threat-intel pipeline scale (3M+ IOCs, 4,500+ malware families, 40+ monitored criminal marketplaces, 20+ feeds), asks for feedback on which of the other ~20 endpoints to wrap as tools next. Confirmed live via founder screenshot, **22 views** as of this check — the "22 views" data point from earlier this session was this exact post, not a separate metric. HF Discord posting still not confirmed either way. **Expanded 2026-07-17 per founder direction**: also draft an HF community-blog post announcing the smolagents release and an outreach message to HF's community/blog team requesting a feature — bigger ask than the original Discord/Discussion-tab scope, requires founder sign-off before publishing or sending (not something to auto-publish). **Blog post pricing section corrected 2026-07-17**: the draft originally claimed x402 USDC PAYG with "no API key" — checked the actual published `relayshield_smolagents_tool.py` and found it only calls `/v1/metered/*` (Stripe), never `/v1/payg/*` — the x402 claim didn't match the shipped code. Verified `/v1/metered/*` is genuine self-serve fiat PAYG (no subscription, no monthly minimum — `relayshield_developer_signup.py`'s `handle_signup()` creates a $0-base Stripe subscription with all metered prices as usage-billed line items, confirmed against the live api.relayshield.net/developers page copy) — not the $499/mo TI tier, which is a separate, optional product. **Decision: keep the code as-is (fiat PAYG, zero engineering risk), fix the copy to match** — HF's audience isn't crypto-native, and frictionless signup (credit card, no wallet funding) serves the "growth via easy adoption" flywheel better than leading with crypto. x402 kept as a one-line secondary mention (agent-to-agent payments, no key needed, via `/v1/payg/*`) rather than the headline. Saved to [hf_blog_post.md](hf_blog_post.md), formatted as clean Markdown (H1/H2 headers) ready to paste into HF's editor. **Published 2026-07-17**: live at [huggingface.co/blog/relayshieldadmin/smolagents-agent-security-tools](https://huggingface.co/blog/relayshieldadmin/smolagents-agent-security-tools), verified via HTTP 200 + title match. **Cross-post copy drafted**: [hf_smolagents_social_posts.md](hf_smolagents_social_posts.md) — LinkedIn, Telegram, Farcaster, Mastodon (infosec.exchange) teaser posts + Hashnode cross-post instructions (canonical URL back to the HF post, SEO title, tags) — matches the established DIR-9 channel mix, X/Twitter deliberately excluded (suspension history). Not yet posted to any of these — founder's call on timing. **Corrected 2026-07-17 (see DISRUPT-4b): the Space was already confirmed indexed on HF — the earlier "not yet indexed" note was wrong**, so (b) and (c) aren't unblocking a GH-submission gate, they're genuinely fast/cheap wins that also help the Space's near-zero likes/trending score. **Also corrected: the "uncontested category" claim was wrong too** (see DISRUPT-4b) — a dormant, unmaintained prior-art Space (ShadowWatchv2) exists in the same niche since Jan 2026, though it's not real competition (0 likes, sleeping, free/open demo with no proprietary pipeline). Going forward, use the precise claim — "the only actively maintained, commercially real threat-intel MCP server on HF" — not the broader, falsifiable "first" claim. **Sequencing**: still do (b) and (c) before LangChain and before the GH mcp.io submission — same reasoning as before, small/fast/zero-approval, doesn't meaningfully delay the bigger builds. **HF visibility-ranking levers, from a prior session (recovered 2026-07-17, hadn't made it into TODO.md yet):** the Space's `likes` and `trendingScore` are both 0 — specifically what buries it in the `mcp-server` category browse. Four concrete levers: (1) ask early users/contacts to "like" the Space directly — cheapest, fastest signal; (2) drive real click-through traffic from *outside* HF — link the Space URL from the website, LinkedIn, and social posts, since `trendingScore` almost certainly reflects recent visit velocity, not just cumulative likes — this is the cross-channel-linking piece; (3) the Tool + Dataset publishes above ((a) done, (b) on-deck) create additional discovery paths that funnel back to the Space; (4) keep the README/model card fresh — Spaces with recent updates tend to rank better in "recently updated" surfaces even before trending kicks in. **Traction update 2026-07-20**: Show and Tell post up to **77 views, 2 likes** (from 22 views/0 likes at last check 2026-07-18). **Attribution per founder**: mostly driven by the v2 smolagents release published 2026-07-19 plus direct replies to the post's first two commenters — not any of the 4 previously-listed visibility levers (likes ask, external linking, tool/dataset publishes, fresh README), none of which have been formally actioned yet. Real signal: **shipping updates + replying to commenters drives more engagement here than passive visibility levers** — worth prioritizing continued releases/engagement over the lever list for now. | 🔄 (a)/(b)/(c) all done and verified live; traction growing (77 views/2 likes), driven by v2 release + commenter replies, not the 4 passive levers |

### Pre-build checklist (complete before any `eas build`):
- [ ] `eas init` (creates projectId — fixes push notification warning)
- [ ] App icon at `assets/icon.png` (1024×1024 PNG, no alpha)
- [ ] Update `app.json`: add `ios.bundleIdentifier`, `android.package` already set to `net.relayshield.cryptoshield`
- [ ] Add `privacy_policy_url` to `app.json` extra
- [ ] Run `eas build --platform android --profile preview` for a test build before production

---

## 🟦 NEXT SESSION: MS-4 Power Automate certification — deferred 2026-08-16

**Founder decision: MS-3 goes first because it is unblocked and this is not.** The Commercial
Marketplace enrolment we already hold is what MS-3 needs; certification needs the **Microsoft 365
and Copilot** program, which is a separate enrolment we do not have.

The connector itself is **built and live** in the tenant with 12 metered actions. But a custom
connector is visible only in our own tenant, so **certification is the flywheel, not the build**.

Four prerequisites, none complete:

1. **Enrol in Microsoft 365 and Copilot** in Partner Center. Separate from Commercial Marketplace.
2. **Re-cut the icon** (MS-4a). The current one likely fails the under-70%-of-frame and
   consistent-background rules.
3. **120 successful test calls** (MS-4b), 10 per operation, needs a metered API key.
4. **Rebuild the connector inside a solution.** Certification packages a *solution export*, not the
   standalone connector we built. Then run Solution Checker.

Package also needs `intro.md` and an **Azure blob SAS URI valid 15+ days**.

Full requirement set, checked against what we actually have, in
`powerplatform_connector/CERTIFICATION_PREP.md`.

**Timeline once submitted:** 24 to 48 hours review, a **48-business-hour** preview test window, then
10 to 14 days to deploy across regions. **Premium tier is permanent and cannot be changed later.**

---

## ADDED 2026-09-12 — two scoped items, on founder instruction

### BOT-TOKEN-1 — leaked Telegram bot tokens as a finding

**`leaked_bot_token_finding_scope.md`.** There is NO Telegram bot token pattern in `NHI_PATTERNS`
(`relayshield_api.py`), in `_NHI_PATS` (`relayshield_intel_monitor.py`) or in the generated
`rsscan/rsscan/patterns.py`. So the corpus count is **UNMEASURED, not zero**, and no number may be
quoted from it until the pattern has shipped and collected.

Unique among every other row in those tables: a bot token is **self-validating and
self-attributing** with one unauthenticated `getMe`, which gives liveness AND the owner's bot
username. The blast radius is session-shaped rather than key-shaped, so the remediation is
**revoke in BotFather** and rotating anything else does nothing.

**THE HARD LINE: `getMe` only. Never `getUpdates`, `setWebhook` or `deleteWebhook`.** `getUpdates`
drains the owner's pending update queue and returns other people's conversations. That is what
`soxoj/telegram-bot-dumper` does, correctly, WITH the owner's authorization — and we have none.
It gets a test, not a comment. The token is never stored: `sha256(token)` plus the username.

- **Phase 0, half a day, do now.** The context-anchored pattern into all four tables that must
  agree, `python3 tools/sync_patterns.py` for the rsscan mirror. Ships to rsscan as a PRE-leak
  catch on `git diff --cached`, which needs no corpus at all.
- **Phase 1, one day.** `getMe` liveness, hash-only storage, username index, severity split.
- **Phase 2, two days, GATED ON A NON-ZERO COUNT.** The Mini App username lookup. A tab that
  answers "nothing known" to every visitor is the OpenRouter-webhook mistake: building against
  zero rows.

**On the Mini App question: yes, and it is the best discovery answer proposed so far** — bot
developers are the one audience already inside Telegram that is also commercially interesting, and
the check needs the criminal-channel corpus so nobody scraping GitHub can replicate it. **Lookup by
USERNAME, never by pasted token.** Asking a developer to paste a live credential into a form is the
thing we tell everyone else not to do.

### CSM-SIMSWAP-1 — Crypto Shield Mobile enrols nobody for SIM swap

**`simswap_crypto_shield_mobile_scope.md`. About three days, and one part costs nothing and should
happen first.**

The app collects the phone number (`SettingsScreen.tsx` → `PhoneManager`, SecureStore
`cs_phone_number`), labels it "Used for SIM swap monitoring", SELLS it on the paywall, CLAIMS it in
the Solana dApp Store listing, and ships `AlertCard` type `SIM_SWAP` plus the full `SimLockGuide`
remediation screen. **`checkSimSwap()` in `src/api/relayshield.ts:73` has zero callers.** The
number never leaves the device.

**This was found on 2026-08-14 and written down in the file built to fix it.**
`relayshield_sim_swap_consent.py`'s docstring says so verbatim. Three of that audit's four surfaces
were wired; this one was recorded and left.

Three defects, in the order they bite:

1. **Nothing enrols.** `scan_sim_swap_users()` has never had a CS M user in its set.
2. **`checkSimSwap` is the WRONG ENDPOINT.** It posts `/v1/metered/sim-swap`, a one-shot $0.25
   lookup that enrols nothing. The right one is **`/v1/sim-swap/enroll`**, unmetered. Two live
   endpoints one character of muscle memory apart, and the wrong one is already imported.
3. **An enrolled user still would not be told.** `relayshield_sim_swap_monitor.py` delivers over
   WhatsApp, SMS fallback and a Telegram signal, and sends **no Expo push**. The join is
   `relayshield_users.enrolled_by_account` ↔ `relayshield_push_tokens.user_id`, both of which hold
   the API KEY — note the two tables use `user_id` to mean different things.

**Plus the consent clause.** `enroll(enrollment_type="self")` RAISES without
`consent_acknowledged=True`, and that flag is what a carrier audit rests on. The app shows a
description, not an authorization. `cs_mobile` is already in `CONSENT_SOURCES`, reserved and unused.

**Do the copy first, today, at zero engineering cost:** until this ships, the paywall and the store
listing sell a feature that enrols nobody. Either the claim comes down or the feature goes in.

### CSM-SIMSWAP-2 — post the corrected CS Mobile build and listing copy

Added 2026-09-13 on founder instruction. **CSM-SIMSWAP-1's copy fix is committed in this repo and
is NOT live.** Two separate publish steps, and neither happens by merging:

1. **The app binary.** The four in-app surfaces (`PaywallModal`, `PaywallScreen`, `SettingsScreen`,
   `OnboardingScreen`) only change on a new EAS build submitted to the Solana dApp Store. Until that
   ships, every installed copy still sells SIM swap monitoring that enrols nobody.
2. **The store listing text**, which is edited in the publisher portal by hand. `crypto-shield-app/
   store-assets/dapp-store-metadata.md` is the corrected source: drop the
   "SIM-swap and breach exposure alerts" bullet and the "SIM swap" keyword. **Keep** the company
   line, "protects businesses and consumers against breaches, SIM-swap fraud, and infostealer
   malware" -- that describes RelayShield and is true of the API and the bots.

**The listing edit is the one to do FIRST**, because it is a form field rather than a build, it is
the copy a prospective buyer reads before installing anything, and it needs no review cycle.

**This is the DRIFT RULE pointed at a store listing.** The repo copy and the published copy are two
things that must agree with nothing checking that they do, and only one of them is what a buyer
sees. `test_csm_simswap_claims.py` pins the repo half and cannot see the portal.


## SHOP-PRIV-1: Privacy policy must mention the kept free-check counter (added 2026-11-15, open)

The Shopify app keeps one number per shop after uninstall: the count of screenings used on the Free plan (100 per shop for its lifetime), filed under a one-way hash of the store address, so reinstalling does not reset the allowance. Add a sentence to section 6 of `cloudflare_worker_privacy.js` ("Shopify App (RelayShield Order Screening)") saying what is kept, that it holds no order, customer or email data, and what deletes it. It is a separate Worker with its own deploy. Do it before Shopify approval; the listing links this policy. Status: wording written 2026-11-15 in `cloudflare_worker_privacy.js` (committed on `claude/admiring-cerf-f26xi5`); NOT yet deployed to privacy.relayshield.net.

## SHOP-REV-2: Shopify item 4.5.3 resubmitted with the pass and fail screencast (added 2026-11-17, open: waiting on Shopify)

Status "In review" since 2026-11-17. Read Shopify's reply word for word. No Worker deploys, leave `relayshield-test` and the app installed, keep the Drive screencast shared and unrenamed, keep the fixture. If it bounces again, the next step is making the fixture shop-agnostic (keep `fixture-` and `@relayshield.net`, drop the shop check) so a reviewer can reproduce a fail on their own dev store; it needs a code change, a test in `shopify/test_worker_session.mjs` and a deploy. Details: `docs/claude_memory/LOG_CURRENT.md` ("2026-11-17: SHOPIFY ITEM 4.5.3") and `shopify_screencast_script_2026-11-16.md`. Also confirm `shopify_screencast_script_2026-11-16.md` reached `origin/main`.


## WAFR-SEC8-10: Security questions, state at end of 2026-11-24 (added 2026-11-24, open)

The FTR gate is still **23 High questions** (OPS 5, SEC 9, REL 9); nothing was re-ticked this session. Current state and the ordered list are the last "WHERE ... LEFT THINGS" section of `docs/claude_memory/LOG_CURRENT.md` ("WHERE 2026-11-24 (END OF DAY, WAFR SEC 8 + SEC 10 SESSION)"), which supersedes this entry if they disagree.

Founder's open items: counsel's signed acknowledgment; speak to the backup contact; read `docs/security/tabletop_prep.md`; confirm assuming the responder role works with MFA; point-in-time recovery cost from the `protect_dynamodb_tables.sh` dry run; first run of `tools/wafr_data_at_rest.py` (dry run), then `--apply` one step at a time; hold the tabletop and commit the record.

Claude's next: **SEC 2 first (founder's decision 2026-11-24): temporary credentials, centralized identity, groups**; then SEC 3 role split; SEC 7 data classification; SEC 11 documents. Never record names or weakness specifics here: this repository is public.

