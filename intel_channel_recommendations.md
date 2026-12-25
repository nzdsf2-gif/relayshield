# Intel channel recommendations — OSINT sweep

> **STATUS, 2026-11-16 (added when this file was first merged to main). Read before the paragraph below.**
> This file lived only on the unmerged branch `claude/daily-todo-summary-7zpsvv` from 2026-08-22 until now. The
> paragraph below describes the original set-up (push to that branch, no pull request) and is out of date: each
> sweep now starts a fresh branch from latest `main` and opens a pull request for Andrew to review and merge.
> The sweep 001, 001b and 002 keywords were also missing from `main` and were ported in the same pull request.
> The category-drift test and `INTEL_CATEGORIES`, mentioned in Sweep 002, exist only on that branch and are NOT on
> main; the category list on main is `VALID_CATEGORIES` in `relayshield_intel_classifier.py`. Sweep 003 is at the
> end of this file. The next sweep is **004**. (Sweep 004 was added 2026-12-01; the next is **005**.) (Sweep 005 was added 2026-12-15; the next is **006**.) Earlier sweeps below are unchanged.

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

# Sweep 005 — 2026-12-15 (scheduled run)

**Headline: sweep 004's keywords are LIVE, deployed 2026-12-02, so this is the first sweep whose predecessor can be
measured; and merging this one deploys it.** This sweep adds 9 brand-name keywords, 6 of them in `ransomware`, now the
thinnest category in `VALID_CATEGORIES` after `general`. Nothing here was verified against Telegram or AWS; this session
has neither.

## Coverage before the sweep

Counted from `main` at the branch point of this sweep. `SEARCH_KEYWORDS` per category (123 total): infostealer 17,
android_banking 17, credential_dump 16, phaas 15, crypto 13, sim_swap 12, ransomware 11, hacktivist 9, card_shop 8,
general 5. Seeded `MONITORED_CHANNELS` (33, unchanged): general 15, infostealer 7, credential_dump 4, crypto 4,
ransomware 3; **phaas and sim_swap still zero**. Sweep 004 lifted crypto and sim_swap, which left ransomware the thinnest
valid category, and its 11 keywords are mostly the 2024-25 cohort (LockBit, ALPHV, RansomHub, Play, Cl0p).

## A. Shipped as keywords (9)

| Keyword | Category | Source | Why |
|---|---|---|---|
| `cybervolk` | ransomware | [SentinelOne](https://www.sentinelone.com/blog/cybervolk-returns-flawed-volklocker-brings-new-features-with-growing-pains), [The Register](https://www.theregister.com/2025/12/11/cybervolk_ransomware_is_back/) | All sales, support and victim negotiation run through Telegram; dormant in 2025 because of Telegram enforcement, then returned |
| `volklocker` | ransomware | Same, plus [The Hacker News](https://thehackernews.com/2025/12/volklocker-ransomware-exposed-by-hard.html) | CyberVolk's 2025 RaaS product name ("CyberVolk 2.x"), with Telegram C2 built in |
| `keygroup777` | ransomware | [EclecticIQ](https://blog.eclecticiq.com/decrypting-key-group-ransomware-emerging-financially-motivated-cyber-crime-gang), [SonicWall](https://www.sonicwall.com/blog/key-group-russian-ransomware-gang-uses-extensive-multi-purpose-telegram-channel), [Securelist](https://securelist.com/key-group-ransomware-samples-and-telegram-schemes/114025/) | The group's self-chosen brand: ransom note, file extension and channel names all carry it. Bare "key group" rejected as generic |
| `rascorp` | ransomware | [StealthMole, Mar 2026](https://stealthmole-intelligence-hub.blogspot.com/2026/03/inside-rascorp-group-tracing-ransomware.html) | "Ransomware Corporation Group", Telegram-first, part of the PERSEPHONE alliance. **Single vendor source**, weakest in this sweep |
| `scattered lapsus` | ransomware | [Krebs, Feb 2026](https://krebsonsecurity.com/2026/02/please-dont-feed-the-scattered-lapsus-shiny-hunters/), [Unit 42](https://unit42.paloaltonetworks.com/scattered-lapsus-hunters-updates/) | Extortion conducted in Telegram channels recreated 16+ times since Aug 2025. Data extortion rather than encryption; `ransomware` is the nearest valid category |
| `shinyhunters` | ransomware | Same | The constituent brand the channels most often carry in their names |
| `eviltokens` | phaas | [Proofpoint](https://www.proofpoint.com/us/blog/threat-insight/device-code-phishing-evolution-identity-takeover), [Mimecast](https://www.mimecast.com/threat-intelligence-hub/oauth-device-code-phishing-campaigns/), [Netcraft](https://www.netcraft.com/blog/eviltokens-and-oauth-abuse) | Microsoft 365 device-code phishing kit, first advertised on Telegram Feb 2026 |
| `kali365` | phaas | [FBI IC3 PSA 2026-05-21](https://www.ic3.gov/psa/2026/psa260521), [Push Security](https://pushsecurity.com/threat-intelligence/kali365) | Device-code PhaaS "distributed mainly through Telegram" per the FBI |
| `smsbypassbot` | sim_swap | [Recorded Future](https://www.recordedfuture.com/de/research/bots-stealing-one-time-passwords-simplify-fraud-schemes) | OTP bot advertised on a fraud Telegram channel and tested by Recorded Future. Older source; retire if yield is zero |

**Deliberately not added:** `exfilsquad` (new 2026 extortion brand, but every source places it on Tor, torrents and Tox,
none on Telegram; [SOCRadar](https://socradar.io/blog/dark-web-profile-exfilsquad/), [Security Affairs](https://securityaffairs.com/197025/cyber-crime/exfilsquad-targets-new-victims-shares-data-via-torrents.html));
`forg365` (one Hacker News headline, no Telegram link confirmed); `kratos` and `phoenix` PhaaS kits
([KnowBe4](https://blog.knowbe4.com/kratos-phishing-as-a-service-kit), [Group-IB](https://www.group-ib.com/blog/phoenix-phaas-kit-smishing/)), both sold
via Telegram but single common words that would match unrelated channels; `outsider` kit (same problem); `persephone`
(collides with an unrelated 2020 ransomware strain of that name); bare `key group`.

## B. Named leads, verification required

| Lead | Category | Basis | Confidence |
|---|---|---|---|
| **Key Group, `@keygroup777Tg`** | ransomware | Handle published by EclecticIQ as the negotiation channel; SonicWall also names `keygroup777Rezerv1` and `@SpyWareSpyNet` | Low to medium. Published 2023-25, not verified live, and the `Rezerv` name is itself evidence of rotation |
| **CyberVolk bot, `CyberVolk_Kbot`** | ransomware | Named by SentinelOne as the main sales/negotiation bot | Medium. A **bot**, not a channel: the monitor reads channels, so this is a lead for a human, not a seed row |
| **Kratos**, **Phoenix**, **Outsider (ChenLun)** | phaas | KnowBe4, Group-IB (sources in A) | Brand confirmed, handles unverified, names too generic to search |
| **The PERSEPHONE alliance (RasCorp, VFVCT, ClayRat)** | ransomware | [StealthMole](https://stealthmole-intelligence-hub.blogspot.com/2026/03/the-persephone-ecosystem-uncovering.html) | Low; one vendor. StealthMole names a RasCorp admin account; deliberately not copied here |

## C. Structural findings

**1. Sweep 004 is live, and has been since 2026-12-02.** The 2026-12-01 section said "not deployed", which was true that
day. Commit `8a8a7a6` mapped `relayshield_intel_discovery.py` into `deploy_lambdas.yml`'s `LAMBDA_MAP` (and into
`lambda_drift_check.yml`) and touched the handler, so deploy run `46783027904` shipped `relayshield-intel-discovery` from a
`main` that already carried sweep 004, and its import probe passed. **Consequence: every keyword sweep merged from now on
deploys on merge**, subject to the `Tests` gate. The routine's standing instruction to say "merging does NOT deploy" is
out of date and this sweep does not repeat it.

**2. The device-code phishing wave is the 2026 PhaaS story, and it was sold on Telegram.** EvilTokens (Feb), Kali365 (Mar
to Apr, FBI PSA in May), plus copycats. Tycoon 2FA (sweep 003) was disrupted in March 2026 (Microsoft, Europol, Cloudflare;
330 domains), so a zero for `tycoon 2fa` in `keyword_yield.py` is more likely the takedown than a bad keyword.

**3. Extortion crews run their whole business on Telegram and are banned constantly.** Scattered LAPSUS$ Hunters' channels
were recreated 16+ times in about six months; CyberVolk went dormant for most of 2025 under Telegram enforcement and came
back with a new product name. This is sweep 004's C.1 again, from the ransomware side: the handle dies, the brand returns,
and keyword discovery is the instrument that follows it.

**4. Not every new brand is on Telegram.** ExfilSquad, one of the Q3 2026 leak-site newcomers, uses Tor, torrents and Tox.
The leak-site leaderboard is therefore not a keyword list: only brands with a published Telegram link belong here.

**No new category is needed for this sweep.** `scattered lapsus` and `shinyhunters` are extortion rather than encryption;
filed as `ransomware` because the classifier has no `extortion` category. If they produce channels, that is a reason to
consider one in a separate, reviewed classifier change.

## D. Closing the loop on sweep 004

**Unverified, but now measurable.** Sweep 004's 11 keywords have been live since 2026-12-02, so the weekly discovery runs on
2026-12-07 and 2026-12-14 (Mondays) should have used them. Whether any produced a channel needs `relayshield_intel_channels`
in account 239677749008, which this session cannot reach. The founder measures it with `tools/keyword_yield.py`, which is
still only on open pull request 59, not on `main`. This sweep ran pull request 59's `test_keyword_yield.py` against this
branch's discovery file, with `"004"` and `"005"` added to `SWEEP_ORDER`: it passes, attributing 11 keywords to sweep 004
and 9 to sweep 005, and leaves the zh/ko block as baseline. **When pull request 59 merges, add `"004", "005"` to
`SWEEP_ORDER` and assert the counts 11 and 9 in the test.** Sweeps 001 to 003 have been live for longer (they were in the
deployed package by 2026-12-02 at the latest) and remain unmeasured.

## Scoreboard

| Sweep | Date | Keywords | Channels produced | Result |
|---|---|---|---|---|
| 001 | 2026-08-21 | 7 (+3 card shop) | not measured | *pending, needs a founder query* |
| 001b | 2026-08-22 | 4 | not measured | *pending* |
| 002 | 2026-08-21 | 13 | not measured | *pending* |
| 003 | 2026-08-30 | 16 | not measured | *pending* |
| 004 | 2026-12-01 | 11 | not measured | *pending; live since 2026-12-02* |
| 005 | 2026-12-15 | 9 | not measured | *pending; deploys on merge* |
