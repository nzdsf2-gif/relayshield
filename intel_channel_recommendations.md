# Intel channel recommendations — OSINT sweep

> **STATUS, 2026-11-16 (added when this file was first merged to main). Read before the paragraph below.**
> This file lived only on the unmerged branch `claude/daily-todo-summary-7zpsvv` from 2026-08-22 until now. The
> paragraph below describes the original set-up (push to that branch, no pull request) and is out of date: each
> sweep now starts a fresh branch from latest `main` and opens a pull request for Andrew to review and merge.
> The sweep 001, 001b and 002 keywords were also missing from `main` and were ported in the same pull request.
> The category-drift test and `INTEL_CATEGORIES`, mentioned in Sweep 002, exist only on that branch and are NOT on
> main; the category list on main is `VALID_CATEGORIES` in `relayshield_intel_classifier.py`. Sweep 003 is at the
> end of this file. The next sweep is **004**. (Sweep 004 was added 2026-12-01; the next is **005**.) Earlier sweeps below are unchanged.

**Sweep 001 · 2026-08-21**

Runs automatically on the **1st and 15th of each month at 09:00 UTC** (Routine
`trig_012eVHz4xEby12AJAXQRG8N2`, first fire 2026-09-01). Each run appends a new numbered section
here, pushes to `claude/daily-todo-summary-7zpsvv`, and notifies by push and email. It does not open
a pull request and it does not rewrite earlier sweeps.

Standing replacement for subjective channel picks. Each sweep produces candidates with a published
source and a rationale, so the decision to activate rests on evidence rather than a guess.

---

## Read this before acting on anything below

**No handle here has been verified as live.** This sandbox has no Telegram access and no AWS
credentials. Everything below is sourced from published threat-intelligence reporting and is a
**lead**, in the same sense as `pending_review` — it becomes a monitored channel only after
`tools/triage_channels.py` or the OSINT-2 classifier has looked at it.

**Named channels rot fast, and that is the central finding of this sweep.** Reporting is explicit
that these operations survive takedowns by *rotating channel names, running mirrors, and keeping
backup groups*, and that many have moved to request-to-join gating specifically to defeat automated
crawling. A hand-curated list of handles is therefore worth little a month from now.

**So the primary deliverable of this sweep is keywords, not handles.** A keyword feeds
`relayshield_intel_discovery.py`, which finds whatever the current name is, queues it as
`pending_review`, and hands it to the classifier. That loop keeps working after the handle changes.
Handles are the secondary output.

---

## A. Keyword additions — shipped this sweep

Added to `SEARCH_KEYWORDS` in `relayshield_intel_discovery.py`. Malware-family and platform brand
names, following the 2026-07-24 finding that a bio containing "StealC" is a far stronger signal than
one containing "stealer logs".

| Keyword | Category | Why it earns a slot |
|---|---|---|
| `omega cloud` | `infostealer` | Named in current reporting as a Telegram-based stealer-log distribution platform. Platform brand, so it survives channel renames |
| `moon cloud` | `infostealer` | Named as a high-traffic channel circulating infostealer credentials |
| `bidencash` | `card_shop` | Runs automated bots surfacing stolen card data in real time — and it exercises the `card_shop` category that until today nothing could produce |
| `darcula` | `phaas` | The dominant smishing PhaaS platform; reporting attributes ~80% of US phishing texts to Darcula / Magic Cat |
| `magic cat` | `phaas` | The same operation's other tracked name. Both are needed — reporting uses them interchangeably |
| `otp bot` | `sim_swap` | OTP-interception services operate as Telegram bots or run customer support on a Telegram channel. Directly upstream of the SIM-swap product |
| `sim swap service` | `sim_swap` | The literal phrasing these listings use, distinct from the existing `sim swap` |

**Rationale for weighting toward `phaas`, `sim_swap` and `card_shop`:** those three are the thinnest
categories in the corpus. The seeded channel list is 13 `general`, 7 `infostealer`, 4 `crypto`,
3 `credential_dump`, 2 `ransomware` — and **zero** of the other three. Adding another infostealer
channel improves a category that is already the strongest; adding a PhaaS channel creates coverage
that does not exist.

## B. Named entity leads — verification required

Given as entity names, not `@handles`. **I will not invent a handle**, and reporting names the
operations without consistently publishing current channel identifiers. Feed the name to the
discovery crawl, or search it directly in Telegram.

| Entity | Category | Basis | Confidence |
|---|---|---|---|
| **Omega Cloud** | `infostealer` | Telegram platform distributing stealer logs from infostealer infections | Medium — named in reporting, current handle unknown |
| **Moon Cloud** | `infostealer` | High-traffic channel circulating infostealer-derived credentials | Medium — same caveat |
| **BidenCash CVV** | `card_shop` | Marketing arm for a larger carding marketplace, automated card-data bots | Medium — long-lived brand, channel identifier unverified |
| **Darcula / Magic Cat** | `phaas` | Chinese-language PhaaS, 20,000+ counterfeit domains, 200+ templates | Medium — group exists and is documented; Chinese-language, so expect our extractors to underperform |

⚠️ **Darcula operates in Chinese.** `extract_iocs()` is regex-driven over Latin-script patterns, so
URLs, wallets and hashes will extract normally but the surrounding context will not classify well.
Worth monitoring for the infrastructure; do not expect the narrative signal.

## C. Structural findings worth more than any single channel

**1. The public-channel surface is shrinking, and our collection model assumes it isn't.**
Reporting describes a deliberate migration to request-to-join gating, precisely to defeat automated
crawling. The 27 unreachable channels in the current digest are consistent with that, not with
random attrition. **This should inform how the 122-active number is read**: the collectible
population is contracting, so flat collection over time is a real decline. Worth a metric.

**2. Vidar and LummaC2 reportedly account for 60%+ of documented credential theft in 2026.** Both
are already in `SEARCH_KEYWORDS`. That is a coverage confirmation, not a gap — worth recording so it
is not re-researched next sweep.

**3. Forum-to-Telegram migration continues** post-BreachForums and LeakBase enforcement. This
supports continued investment in Telegram collection over forum scraping, which is the more
expensive path.

---

---

# Sweep 001b — 2026-08-22

Follow-up to the "recommend channels worth adding" question. **The honest headline: I can recommend
what to hunt for, and I have shipped that. I cannot hand over verified handles from this sandbox,
and the automated answer is a source, not a list.**

## A. Shipped — the 2026 ransomware cohort was missing entirely

The existing ransomware keywords are the **2024–2025 cohort**: LockBit, ALPHV/BlackCat, Cl0p, Play,
RansomHub, Akira. Current reporting names the most active groups of 2026 as **Qilin, TheGentlemen,
DragonForce and Akira** — so three of the top four could not be discovered at all, and two of them
(Qilin, DragonForce) post-date every keyword in the file.

Added to `SEARCH_KEYWORDS`: `qilin`, `dragonforce`, `thegentlemen`, `babuk`.

**This is the highest-value item in either sweep.** Ransomware is also one of the thinnest categories
in the seeded list — 2 channels against 7 infostealer — so this creates coverage rather than depth.
**The general lesson: a keyword list decays as the leaderboard turns over, and nothing was checking.
That is what this sweep is for.**

## B. The automation answer: wire a public aggregator, do not curate by hand

Asking me for handles produces a list that is stale in weeks — that was sweep 001's central finding
and it has not changed. **The automated answer is to add a source that publishes them continuously.**

**[RansomLook](https://www.ransomlook.io)** is the strongest candidate: a public, free aggregator
that tracks ransomware groups **including their Telegram channels**, with an API surface
(`/api/groups`, and an apparent Telegram listing). Feeding it into `relayshield_intel_discovery.py`
would give a self-updating supply of ransomware-group channels with no hand-curation and no vendor.

⚠️ **`ransomlook.io` is blocked by this sandbox's egress proxy** (403 on CONNECT), so I could not
confirm the endpoint paths, the response shape, or whether the Telegram listing is exposed via API
at all. **Verify from an unblocked machine before scoping**, exactly as the BB-3 lesson requires:

    curl -sS "https://www.ransomlook.io/api/groups" | head -c 2000

If it holds up, this is a small, high-yield addition — a `_ingest_ransomlook_channels()` alongside
the existing keyword search, writing candidates as `pending_review` for the classifier. Same pattern
as `_queue_discovered_channels()`, different source.

## C. Named leads, unchanged and still unverified

Sweep 001's four entities stand: **Omega Cloud** and **Moon Cloud** (infostealer), **BidenCash CVV**
(card_shop), **Darcula / Magic Cat** (phaas). Published reporting names the operations but does not
publish current channel identifiers.

**Two sources that do publish channel lists are both egress-blocked here** — `socradar.io` and
`breachsense.com`. Both are reachable from an ordinary browser and both maintain running lists of
infostealer and threat-actor Telegram channels. **That is the fastest manual path to verified
handles**, and it is a ten-minute job from the Mac, not a research problem.

## D. One verified operator handle — different destination

**`@bjorkanesiaaaa`** — published as the current administrator of **Babuk**.

**This belongs in `relayshield_operator_identities`, not the channel list.** It is a person, not a
room; there is nothing to monitor. It is worth recording because it is exactly the indicator class
the operator-identity work was built for, and the class no public feed publishes — infrastructure is
published, people are not. Add it as a seed once the table exists.

## Scoreboard

| Sweep | Date | Keywords added | Entity leads | Confirmed active later |
|---|---|---|---|---|
| 001 | 2026-08-21 | 7 | 4 | *pending — needs a discovery + classifier run* |
| 001b | 2026-08-22 | 4 | 0 (1 operator handle) | *pending* |

---

---

# Sweep 002 — 2026-08-21, founder-supplied (SOCRadar)

Named channels from SOCRadar's stealer-log and top-groups tables. **This is the sweep working as
intended**: a source I cannot reach was read in a browser, and the names came back.

## Shipped as keywords

Added as **keywords, not channel rows**, because SOCRadar publishes display names rather than
`@handles` and the rule against inventing one holds. A brand name also survives the renames these
operations rely on.

| Keyword | Category | Why |
|---|---|---|
| `moon cloud` | infostealer | Curates and republishes other channels' logs — an aggregator, so it reaches further than its own sources |
| `daisy cloud` | infostealer | "Fresh one-hand logs", mostly RedLine, banking/crypto/enterprise creds |
| `log sync` | infostealer | Free and premium tiers, community uploads |
| `observer cloud` | credential_dump | Long-standing combo-list distribution |
| `alien txtbase` | credential_dump | The large infostealer-derived dump. Inflated, but contains valid credentials |
| `data leak monitoring` | credential_dump | SOCRadar rates activity "very high" |
| `mailpass` | credential_dump | EMP/mailpass/sqli chat |
| `bidencash shop` | card_shop | Refines the `bidencash` keyword from sweep 001 |
| `cti now` | general | News tracking. Low direct value, useful as a cross-promotion seed |
| `noname057` | **hacktivist** | DDoS / geopolitical |
| `rippersec` | **hacktivist** | DDoS |
| `dark storm team` | **hacktivist** | DDoS / hacking services |
| `z-pentest` | **hacktivist** | OT intrusion — the most operationally serious of the four |

**Not added: bare `alien`.** It is an ordinary English word and would match hundreds of unrelated
channels. That is the generic-phrase trap this list has been burned by once already; `alien txtbase`
is the operation's actual name.

## New category: `hacktivist`

Four of SOCRadar's ten most active groups are hacktivist crews, and **none of the existing eight
categories fit** — they run DDoS and OT-intrusion campaigns rather than selling credentials. Forcing
them into `general` would have made the corpus's most active segment invisible to any
category-aware query.

Added to `INTEL_CATEGORIES` and the classifier vocabulary, at **MEDIUM, not HIGH**, deliberately:
for an identity-protection customer a hacktivist mention is context, not an account compromise. The
*collection* value is high — they publish target lists and leaked data early — but per-user alert
value is not, and the severity has to say which. `test_intel_category_drift.py` passes.

## What the founder should notice about this sweep

**Two of the five stealer-log channels supplied were already covered.** `omega cloud` and
`bidencash` went in with sweep 001 from open reporting. That is a useful calibration: the automated
sweep and a manual browse of SOCRadar overlap meaningfully, so the manual pass is worth doing
fortnightly rather than weekly.

**`observer cloud` was mis-categorised on first pass.** Reporting describes it as log aggregation,
which reads as infostealer, but SOCRadar's own threat-type column says *credential leaks / combo
lists*. Combo lists are a distinct product from raw stealer logs, so it is `credential_dump`. Worth
recording because the same ambiguity will recur for every "cloud"-branded channel.

## Scoreboard

| Sweep | Date | Keywords added | Entity leads | Confirmed active later |
|---|---|---|---|---|
| 001 | 2026-08-21 | 7 | 4 | *pending — needs a discovery + classifier run* |
| 001b | 2026-08-22 | 4 | 0 (1 operator handle) | *pending* |
| 002 | 2026-08-21 | 13 | 0 (all became keywords) | *pending* |

---

## Method, so each sweep is comparable

1. Search current published threat-intelligence reporting for named Telegram operations, per
   category, weighted toward the thinnest categories in the corpus.
2. Discard anything without a published source. **Never invent a handle.**
3. Convert durable brands (malware families, platform names) into `SEARCH_KEYWORDS` entries —
   these outlive channel renames.
4. List named entities separately as verification-required leads.
5. Record structural findings about the collection surface itself.
6. Re-check whether the previous sweep's keywords produced anything.

## Closing the loop

**Closing the loop matters more than the sweep.** A keyword that has produced nothing after two
discovery runs should be removed, not left to accumulate. Check
`relayshield_intel_channels` for rows whose `keyword_match` is one of this sweep's additions before
the next sweep, and record the result above.

---

# Sweep 003 — keywords written 2026-08-30, rebuilt 2026-09-01 (recorded here 2026-11-16)

**What this is.** The original sweep-003 commit (`a08104f`) was stranded in a session that could not push. Commit
`0e0334b` rebuilt the keywords from the surviving record and they are live in `SEARCH_KEYWORDS` in
`relayshield_intel_discovery.py`, under the comment "OSINT sweep 003, 2026-08-30 (rebuilt)". There was never a
section for it in this file, which is why the 2026-11-15 scheduled run reported "last recorded sweep is 002".

**Shipped as keywords: 16.** The original commit message said 17. The 17th is not recoverable and is deliberately
not invented.

| Category | Keywords |
|---|---|
| sim_swap | astro otp, sms buster, smsranger |
| phaas | tycoon 2fa, lucid panel, lighthouse phishing, evilproxy, sneaky 2fa, xinxin group |
| card_shop | brians club, b1acks stash |
| hacktivist | serverkillers, cyb3rdrag0nz, cyber fattah team, handala hack team, conquerors electronic army |

**Why brand names.** sim_swap, phaas, card_shop and hacktivist still held zero channels after sweeps 001 to 002,
whose keywords were generic. Operators advertise the product, not the category. Sources named in the code comment:
Intel 471, Proofpoint, Microsoft, Netcraft, DomainTools, Bitsight.

**Not verified.** Whether any of these produced channels. That needs AWS (`relayshield_intel_channels`), which
scheduled sessions do not have.

## Scoreboard

| Sweep | Date | Keywords | Channels produced | Result |
|---|---|---|---|---|
| 001 | 2026-08-21 | 7 (+3 card shop) | not measured | *pending, needs a founder query* |
| 001b | 2026-08-22 | 4 | not measured | *pending* |
| 002 | 2026-08-21 | 13 | not measured | *pending* |
| 003 | 2026-08-30 | 16 | not measured | *pending* |

## Gap found when this file was merged

Six fortnightly runs (2026-09-01 to 2026-11-15) produced no record. The scheduled task had no repository attached,
so every push was refused with a 403. The runs were not at fault; the task's configuration was. Repository attached
on 2026-11-16.

## Not ported, and why

Present on the old branch only, deliberately left out of this pull request because each changes production Lambda
behaviour and needs its own review: the RansomLook ingest (`ingest_ransomlook_channels()` and its hooks in
`relayshield_intel_discovery.py`), the category-drift test, and the monitor and classifier changes that add
`hacktivist` to the classifier vocabulary. With this pull request, 33 of 112 keywords carry a category that is not in
`VALID_CATEGORIES` (24 of 86 before it; `android_banking`, `hacktivist`, `card_shop`). The alert formatter in
`relayshield_intel_monitor.py` falls back to the raw category name and a generic severity for any category it has no
label for (`CATEGORY_LABELS.get(category, category)`), so this is cosmetic there. Not traced: whether the classifier's
`VALID_CATEGORIES` check changes anything for a channel found by one of these keywords.

---

# Sweep 004 — 2026-12-01 (scheduled run)

**Headline: `crypto` and `sim_swap` were the thinnest categories that the classifier accepts, and every `crypto` keyword
was a generic phrase. This sweep adds 11 brand-name keywords, 10 of them in those two categories.** Nothing here has
been verified against Telegram or AWS; this session has neither.

## Coverage before the sweep

Counted from `main` at `5e61c7f`. `SEARCH_KEYWORDS` per category: infostealer 17, android_banking 17, credential_dump 16,
phaas 15, ransomware 11, hacktivist 9, sim_swap 8, crypto 7, card_shop 7, general 5 (112 total). Seeded
`MONITORED_CHANNELS` (33): general 15, infostealer 7, credential_dump 4, crypto 4, ransomware 3; phaas and sim_swap still
zero. `general` was not targeted: it is the lowest-value category and already dominates the seed list.

## A. Shipped as keywords (11)

| Keyword | Category | Source | Why |
|---|---|---|---|
| `xinbi guarantee` | crypto | [Elliptic](https://www.elliptic.co/blog/telegram-dark-markets-expand-to-fill-the-gap-left-by-huione-guarantee), [Recorded Future](https://www.recordedfuture.com/research/evolution-of-the-chinese-language), [RUSI](https://rusi.org/explore-our-research/publications/commentary/multi-billion-dollar-guarantee-marketplaces-exploit-stablecoins-scams) | Banned by Telegram May 2025, since rebuilt; reported as the largest surviving Telegram guarantee market |
| `dabai guarantee` | crypto | [Recorded Future (Insikt)](https://www.recordedfuture.com/research/tajin-group-gurantee-marketplace), [SecurityOnline](https://securityonline.info/dabai-guarantee-chinese-cybercrime-retail-fraud-network/) | Emerged as a major Chinese-language market after Huione; thousands of public and private groups |
| `inferno drainer` | crypto | [Group-IB](https://www.group-ib.com/blog/inferno-drainer/), [Check Point Research 2025](https://research.checkpoint.com/2025/inferno-drainer-reloaded-deep-dive-into-the-return-of-the-most-sophisticated-crypto-drainer/) | Announced shutdown in 2023, kept operating; historically promoted through a Telegram channel |
| `lucifer drainer` | crypto | [BleepingComputer (Flare research)](https://www.bleepingcomputer.com/news/security/inside-a-crypto-drainer-how-to-spot-it-before-it-empties-your-wallet/amp/) | ~700 posts Jan 2025 to early 2026; recruits affiliates on Telegram; told users to make new bots after an Aug 2025 bot ban |
| `angel drainer` | crypto | [PhishDestroy](https://phishdestroy.io/crypto-drainer-networks) | Reseller teardown targeting TRON and Solana. Weakest source of the six |
| `rublevka team` | crypto | [Recorded Future](https://www.recordedfuture.com/research/rublevka-team-anatomy-russian-crypto-drainer-operation) | Drainer operation run through Telegram bots |
| `otp boss` | sim_swap | [Cyble](https://cyble.com/blog/cybercriminals-targeting-two-factor-authentication/) | Named OTP-interception service |
| `pizzaotp` | sim_swap | Cyble, same report | Named OTP-interception service |
| `pepeotp` | sim_swap | Cyble, same report | Named OTP-interception service |
| `generaly otp` | sim_swap | [CloudSEK](https://www.cloudsek.com/pt-br/threatintelligence/generaly-otp-bot-setup-for-mfa-bypass-affecting-p2p-services) | Captures OTP, CVV and PIN; targets P2P services |
| `tajin group` | card_shop | [Recorded Future (Insikt)](https://www.recordedfuture.com/research/tajin-group-gurantee-marketplace) | Guarantee-market vendor running phishing, carding and cash-out. Could equally be `phaas` |

**Deliberately not added:** bare `lucifer`, `angel`, `venom` (common words); `medusa drainer` (collides with the Medusa
Android family and the Medusa ransomware group); `n0n` (new ransomware brand in [Bitdefender's November 2026
debrief](https://bitdefender.com/en-us/blog/businessinsights/bitdefender-threat-debrief-november-2026), but four characters
is too short to search, and Bitdefender judges its victim count inflated); `the gentlemen` spaced (too generic, see C.3);
`vclub`, `pp24` card shops named by [Outpost24](https://outpost24.com/?p=9767) (too short and generic); `tudou guarantee`
(closed January 2026); Chinese-script names for Xinbi and Dabai (not confirmed from a source this session could read).

**The OTP-bot sources are old.** Cyble's and Intel 471's naming of these bots dates mostly from 2021 to 2023 and no 2025-26
report naming a new bank-targeting OTP bot was found. They are added because `sim_swap` has no brand coverage beyond sweep
003's three, and a keyword that finds nothing will show as zero in `tools/keyword_yield.py` and should then be retired.

## B. Named leads, verification required

| Lead | Category | Basis | Confidence |
|---|---|---|---|
| **Tajin Group, `@ttjt`** | card_shop / phaas | Handle published by [SecurityOnline](https://securityonline.info/tajin-group-phishing-network/) citing Recorded Future; usernames bought on Fragment | Medium. Handle is published, not verified live |
| **Xinbi Guarantee**, **Dabai Guarantee** | crypto | Above | Brand confirmed; current channel handles unverified. **Chinese-language**: same extractor caveat as Darcula (sweep 001) |
| **Venom Drainer**, **Medusa drainer** | crypto | Named only in passing as brands Lucifer recruits alongside (Flare via BleepingComputer) | Low |
| **VClub**, **PP24** | card_shop | Listed by Outpost24 in 2025 carding analysis | Low; may be dead |

## C. Structural findings

**1. Telegram's own enforcement is now the dominant force on the collection surface.** Check Point's 2026 report
([blog](https://blog.checkpoint.com/research/telegrams-crackdown-in-2026-and-why-cyber-criminals-are-still-winning/)) puts
2025 blocks at 43.5M channels and groups, with 80,000 to 140,000 a day in early 2026. It finds no meaningful migration
to other platforms; instead operators pre-build backup channels, gate with request-to-join, and write bios falsely claiming
compliance. **Read for us:** a falling count of reachable monitored channels is expected and is not by itself a collection
failure; a brand-name keyword is the instrument that survives this; and a "we comply with ToS" bio is not a negative signal
for the classifier.

**2. Guarantee marketplaces are a category the classifier has no word for.** They are crypto-settled bazaars selling
laundering, carding, phishing and data in one place, at a scale (Xinbi reported at $21B cumulative by RUSI) larger than any
single-product channel. They are filed as `crypto` here because that is the nearest valid category. **Recommendation, not
done in this sweep:** if any of these keywords produces channels, consider a `guarantee_market` (or `fraud_market`) category
in a separate, reviewed change to the classifier and monitor.

**3. `thegentlemen` (sweep 001b) may never match.** Reporting writes the group as "The Gentlemen", and Qilin plus The
Gentlemen drove most of the 30% Q3 2026 rise in leak-site listings
([IT Brief](https://itbrief.co.uk/story/ransomware-leak-site-listings-surge-30-in-quarter)). If `keyword_yield.py` shows zero
for `thegentlemen`, the likely cause is the missing space rather than absence of channels; a spaced form was not added
because "the gentlemen" alone is too generic.

**4. The guarantee markets were taken down by the platform once and came back.** Huione and Xinbi were removed in May 2025;
Xinbi was rebuilt and vendors (Tajin Group) moved between markets. That is the same rotation pattern as sweep 001's finding,
at marketplace scale, and supports keywords over handles.

## D. Closing the loop on sweep 003

**Unverified.** Whether any sweep 003 keyword (or any earlier one) produced a channel needs `relayshield_intel_channels`
in AWS account 239677749008, which this scheduled session cannot reach. The founder measures it with `tools/keyword_yield.py`,
which is on the open pull request 59 and **not yet on `main`**, so `test_keyword_yield.py` could not be run from `main`. It was
run against this branch's `relayshield_intel_discovery.py` using that pull request's copies of the script and test: it passes,
and the parser attributes exactly 11 keywords to `sweep 004` and leaves the zh/ko block as baseline. **When pull request 59
merges, add `"004"` to `SWEEP_ORDER` in `tools/keyword_yield.py` and `assert len(by["sweep 004"]) == 11` to the test.**

Merging this sweep does not deploy it: `relayshield_intel_discovery.py` is not in `deploy_lambdas.yml`'s `LAMBDA_MAP`.

## Scoreboard

| Sweep | Date | Keywords | Channels produced | Result |
|---|---|---|---|---|
| 001 | 2026-08-21 | 7 (+3 card shop) | not measured | *pending, needs a founder query* |
| 001b | 2026-08-22 | 4 | not measured | *pending* |
| 002 | 2026-08-21 | 13 | not measured | *pending* |
| 003 | 2026-08-30 | 16 | not measured | *pending* |
| 004 | 2026-12-01 | 11 | not measured | *pending; not deployed* |

---

# Keyword check 2026-12 — 2026-12-03 (scheduled run)

**Headline: the question "did the sweep keywords produce channels" is not yet answerable, because discovery has not
run since at least 2026-09-07.** Every GitHub-dispatched invocation of `relayshield-intel-discovery` from 2026-09-07 to
2026-12-02 (13 scheduled runs plus one manual dispatch) returned `{"statusCode": 200, "skipped": "lock_held"}`, and the
workflow reported each one as a success. Logs before 2026-09-07 have expired from Actions, so the 2026-08-31 run cannot
be checked. Source: the job logs of `intel_channel_discovery.yml`, read through the GitHub API this session.

## What that means for the scoreboard

* **Sweep 003 (repo 2026-09-01) and sweep 004 (deployed 2026-12-02, run `46783027904`) have never had a discovery run
  that got past the lock**, as far as the Actions logs show. Zero rows for them would say nothing about the keywords.
* **Sweeps 001, 001b and 002** could have had at most the 2026-08-24 run (which failed) and the 2026-08-31 run (logs
  expired), and only if they were in the hand-deployed package at the time, which cannot be established now: since
  2026-12-02 the deployed package is `main`, so the deployed-code check in `tools/keyword_yield.py` now reports every
  keyword as live and no longer tells you what was live in September.
* **Not ruled out:** an EventBridge rule invoking discovery on its own schedule (the lock comment in
  `relayshield_intel_discovery.py` records a stale monthly rule doing exactly that in July). If one exists and wins the
  lock, keyword rows may exist after all. The founder query below settles both points.

**Root cause of the lock: not determined from here.** Discovery shares the `singleton` row in
`relayshield_intel_monitor_lock` with `relayshield-intel-monitor` (deliberately, since 2026-08-24). Two explanations fit
fourteen skips in a row: the monitor holds the lock whenever discovery is invoked, or the row is stuck (for example a
`ttl` stored as a string, which the `#ttl < :now` condition can never pass). `tools/keyword_yield.py --lock` tells them
apart. No code change to the lock was made; it protects the Telegram session and needs its own reviewed fix once the
cause is known.

## Changed in this pull request

* `tools/keyword_yield.py` and `test_keyword_yield.py` ported from pull request 59 (which has no merge base with `main`
  and cannot merge as is), with `"004"` added to `SWEEP_ORDER` and the 11-keyword assertion for sweep 004.
* New `--lock` mode: reads the lock row and counts, from CloudWatch over 90 days, discovery invocations started versus
  skipped and monitor runs completed versus skipped. Its AWS calls were checked against the real boto3 models with
  `botocore.stub.Stubber` in a scratch venv (GetItem and paged FilterLogEvents); the repo test covers the pure parts and
  asserts the log strings it filters on exist verbatim in both handlers. The yield (Scan) path was not re-stubbed here.
* `intel_channel_discovery.yml` now fails the job when the Lambda returns `skipped`, so a run that did nothing goes red
  instead of green. Validated with `test_workflows_parse.py`.

## RansomLook ingest

`grep -n ingest_ransomlook_channels relayshield_intel_discovery.py` on `main` (`612ccf0`): no match. Still not ported;
the upstream API was not re-read, as there is no code of ours to compare it to.

## Retirement candidates

**None can be retired on evidence, and none should be.** The two-month rule assumes discovery ran for two months; it
has not run since at least 2026-09-07, so every keyword's clock starts at the first run that gets past the lock. Watch
list for when it does, from earlier sweeps' own notes: `thegentlemen` (001b; spacing likely never matches), `otp boss`,
`pizzaotp`, `pepeotp` (004; sources date from 2021 to 2023), `angel drainer` (004; weakest source).

## Founder query

Two read-only commands, in this order (the first decides whether the second means anything). Both are on this pull
request's branch until it merges; the merge block fetches it. UNVERIFIED: not run against AWS from here (no
credentials); the AWS calls were checked with Stubber only.

```zsh
cd ~/dev/relayshield
git checkout main
git --no-pager fetch origin claude/vibrant-brown-n8telb
git stash push --include-untracked -m "pre-merge untracked"
git -c pull.rebase=false merge --no-edit FETCH_HEAD
test -x ~/.rsvenv/bin/python || python3 -m venv ~/.rsvenv
~/.rsvenv/bin/pip install -q boto3
AWS_PROFILE=relayshield aws --no-cli-pager sts get-caller-identity --query Account --output text
AWS_PROFILE=relayshield ~/.rsvenv/bin/python tools/keyword_yield.py --lock
```

EXPECT: `239677749008`, then a "Lock row" block and two count lines. STOP IF: the merge reports a conflict in anything
other than `docs/claude_memory/LOG_CURRENT.md` or `docs/claude_memory/INDEX.md`; or "Refusing to run: ... account
620534471984" (the profile was not applied). If "actually ran" is above zero, rows can exist; then:

```zsh
cd ~/dev/relayshield
AWS_PROFILE=relayshield ~/.rsvenv/bin/python tools/keyword_yield.py
```

EXPECT: one block per sweep (001, 001b, 002, 003, 004) with a row count per keyword, and a "Newest keyword-matched row"
date. A zero for any keyword is only meaningful for weeks in which `--lock` shows discovery actually ran.

## Scoreboard

| Sweep | Date | Keywords | Channels produced | Result |
|---|---|---|---|---|
| 001 | 2026-08-21 | 7 (+3 card shop) | pending, founder query | at most 1 discovery run ever reached the keywords (2026-08-31, unverifiable) |
| 001b | 2026-08-22 | 4 | pending, founder query | as 001 |
| 002 | 2026-08-21 | 13 | pending, founder query | as 001 |
| 003 | 2026-08-30 | 16 | pending, founder query | no run past the lock since added, per Actions logs |
| 004 | 2026-12-01 | 11 | pending, founder query | deployed 2026-12-02; no run past the lock yet |
