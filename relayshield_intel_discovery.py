"""
RelayShield INTEL-DISCOVERY — Telegram Channel Discovery

Searches Telegram for public channels matching threat-intel keywords using
Telethon's SearchGlobalRequest. Verifies each discovered channel is accessible
(get_entity succeeds), then writes confirmed channels to the
relayshield_intel_channels DynamoDB table.

At runtime, relayshield_intel_monitor reads its channel list from DynamoDB
instead of a hardcoded list — so new discoveries go live without a redeploy.

Architecture:
  EventBridge cron (1st of month, 08:00 UTC) OR GitHub Actions workflow_dispatch
  → Lambda (this file)
      → Telethon SearchGlobalRequest for each SEARCH_KEYWORDS term
      → get_entity() to verify accessibility
      → Write verified channels to relayshield_intel_channels
      → Telegram digest to ADMIN_CHAT_ID with new discoveries

DynamoDB table: relayshield_intel_channels
  PK: username (S)       — channel username (no @)
  category (S)           — inferred from keyword match
  description (S)
  member_count (N)
  first_seen (S)         — ISO timestamp
  last_verified (S)      — ISO timestamp
  active (BOOL)          — false = inaccessible on last check
"""

import asyncio
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CHANNELS_TABLE   = "relayshield_intel_channels"
TELETHON_SECRET  = "relayshield/telethon_session"
TG_SECRET_NAME   = "relayshield/telegram_bot_token"
TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}/{method}"
ADMIN_CHAT_ID    = int(os.environ.get("ADMIN_CHAT_ID", "1729226804"))

# Max results per keyword search (Telegram caps at ~100)
MAX_PER_KEYWORD = 50

# Cross-promotion crawl (added 2026-07-22) — bounded messages read per
# already-tracked channel, to keep runtime and Telegram API load predictable
# regardless of how large the tracked-channel list grows.
MAX_MESSAGES_PER_CHANNEL = 100

# Matches both t.me/<username> links and bare @<username> mentions inside a
# message. Doesn't attempt to resolve t.me/joinchat/... private invite links
# (no username to extract — would need to actually join to resolve, out of
# scope for a read-only crawl).
TG_LINK_RE    = re.compile(r"(?:https?://)?t\.me/(\w{5,32})", re.IGNORECASE)
TG_MENTION_RE = re.compile(r"@(\w{5,32})")

# Keyword → inferred category
SEARCH_KEYWORDS = [
    ("stealer logs",        "infostealer"),
    ("infostealer logs",    "infostealer"),
    ("lummac2",             "infostealer"),
    ("redline stealer",     "infostealer"),

    # Malware-family / threat-actor brand names, added 2026-07-24. Higher
    # precision than the generic phrases above -- a channel bio literally
    # containing "StealC" or "LockBit" is a much stronger signal than one
    # containing "stealer logs". Dominant 2025-2026 stealer families and
    # active ransomware gangs not already covered.
    ("vidar stealer",       "infostealer"),
    ("raccoon stealer",     "infostealer"),
    ("meta stealer",        "infostealer"),
    ("stealc",              "infostealer"),
    ("lockbit",             "ransomware"),
    ("blackcat ransomware", "ransomware"),
    ("alphv",               "ransomware"),
    ("ransomhub",           "ransomware"),
    ("akira ransomware",    "ransomware"),
    ("play ransomware",     "ransomware"),
    ("cl0p",                "ransomware"),

    # Android banking trojans, added 2026-08-26. The corpus carries ZERO
    # indicators for this class: measured 2026-08-25 against the malware-index
    # for ToxicPanda plus Octo, Cerberus, Anubis, Hook and Medusa, and again
    # across an 80,000-record sample of every distinct family label. All zero.
    # That measurement is now published, so the gap is a public, dated claim.
    #
    # Family brand names rather than generic phrases, for the reason proved on
    # 2026-07-24: a channel bio containing "Cerberus" is a far stronger signal
    # than one containing "android malware". These land as pending_review like
    # any other discovery and still need triage before they are ever polled.
    ("toxicpanda",          "android_banking"),
    ("octo android",        "android_banking"),
    ("cerberus android",    "android_banking"),
    ("anubis android",      "android_banking"),
    ("hook android",        "android_banking"),
    ("ermac",               "android_banking"),
    ("godfather android",   "android_banking"),
    ("anatsa",              "android_banking"),
    ("teabot",              "android_banking"),
    ("vultur android",      "android_banking"),
    ("xenomorph android",   "android_banking"),
    ("brata android",       "android_banking"),
    ("spynote",             "android_banking"),
    ("craxs rat",           "android_banking"),
    ("android banking overlay", "android_banking"),
    ("apk crypter",         "android_banking"),
    ("android botnet",      "android_banking"),

    ("credential dump",     "credential_dump"),
    ("data breach",         "credential_dump"),
    ("leaked database",     "credential_dump"),
    ("combolist",           "credential_dump"),
    ("sim swap",            "sim_swap"),
    ("port out fraud",      "sim_swap"),
    ("crypto drainer",      "crypto"),
    ("wallet drainer",      "crypto"),
    ("web3 security",       "crypto"),
    ("rug pull",            "crypto"),
    ("threat intelligence", "general"),
    ("darkfeed",            "general"),
    ("malware analysis",    "general"),
    ("phishing kit",        "phaas"),
    ("phishing as a service", "phaas"),
    ("smishing kit",        "phaas"),
    ("scam page builder",   "phaas"),

    # Non-English keywords, added 2026-07-22 — the English-only list above
    # plateaued around ~40 channels since it can only find channels whose
    # name/bio literally contains one of these phrases. Russian, Portuguese,
    # and Spanish-language criminal Telegram markets are a real, documented
    # segment this couldn't reach at all. Direct translations/transliterations
    # of the same concepts above — a first pass, not a claimed-authoritative
    # slang lexicon. English loanwords are genuinely common even in non-English
    # criminal channels (e.g. "стиллер" is a transliteration, not translation),
    # so both forms are included where that's the more realistic real-world term.
    ("логи стилера",        "infostealer"),   # RU: stealer logs
    ("стиллер логи",        "infostealer"),   # RU: stealer logs (transliterated)
    ("logs de stealer",     "infostealer"),   # PT/ES: stealer logs
    ("дамп базы",           "credential_dump"),  # RU: database dump
    ("комболист",           "credential_dump"),  # RU: combolist (transliterated)
    ("lista combo",         "credential_dump"),  # PT/ES: combolist
    ("base de dados vazada", "credential_dump"), # PT: leaked database
    ("base de datos filtrada", "credential_dump"), # ES: leaked database
    ("дренер кошельков",    "crypto"),          # RU: wallet drainer (transliterated)
    ("drainer de carteira", "crypto"),          # PT: wallet drainer
    ("drainer de billetera", "crypto"),         # ES: wallet drainer
    ("фишинг кит",          "phaas"),           # RU: phishing kit (transliterated)
    ("kit de phishing",     "phaas"),           # PT/ES: phishing kit
    ("phishing como servico", "phaas"),         # PT: phishing as a service
    ("sim swap fraude",     "sim_swap"),        # PT/ES: SIM swap fraud

    # Sweeps 001, 001b and 002 below were recovered from the unmerged branch
    # claude/daily-todo-summary-7zpsvv on 2026-11-16. They were written on
    # 2026-08-21/22 and never reached main. Sweep 003 follows them.
    # --- OSINT sweep 002, 2026-08-21: SOCRadar named channels (founder-supplied) ---
    # Real channel NAMES from SOCRadar's stealer-log and top-groups tables.
    # Added as keywords rather than as channel rows because SOCRadar publishes
    # display names, not @handles, and this document's own rule is never to
    # invent one. A brand name also survives the renames these operations rely
    # on, which handles do not.
    #
    # Stealer-log distribution and credential aggregation:
    ("moon cloud",          "infostealer"),   # curates + republishes other channels' logs
    ("daisy cloud",         "infostealer"),   # "fresh one-hand logs", mostly RedLine
    ("log sync",            "infostealer"),   # free + premium tiers, community uploads
    ("observer cloud",      "credential_dump"),  # long-standing combo-list distribution
    ("alien txtbase",       "credential_dump"),  # the massive infostealer-derived dump
    ("data leak monitoring","credential_dump"),  # SOCRadar rates activity "very high"
    ("mailpass",            "credential_dump"),  # EMP/mailpass/sqli chat
    ("bidencash shop",      "card_shop"),
    ("cti now",             "general"),          # news tracking, useful as a cross-promo seed
    #
    # Hacktivist crews — four of SOCRadar's ten most active groups. New
    # category; see Sweep 002 in intel_channel_recommendations.md for why these
    # are MEDIUM rather than HIGH.
    ("noname057",           "hacktivist"),
    ("rippersec",           "hacktivist"),
    ("dark storm team",     "hacktivist"),
    ("z-pentest",           "hacktivist"),
    #
    # NOT added: bare "alien". It is an ordinary English word and would match
    # hundreds of unrelated channels — the generic-phrase trap this list has
    # already been burned by once. "alien txtbase" is the operation's actual
    # name and is specific.

    # --- OSINT sweep 001b, 2026-08-22 ---
    # The four most active ransomware operations of 2026 per current reporting,
    # NONE of which were in this list: the existing ransomware keywords are the
    # 2024-2025 cohort (LockBit, ALPHV, Cl0p, Play), and the leaderboard has
    # moved. Qilin and DragonForce in particular post-date every keyword here.
    #
    # Ransomware is also one of the thinnest categories in the seeded channel
    # list -- 2 channels against 7 infostealer -- so this is coverage that does
    # not exist rather than depth on a category that is already strong.
    ("qilin",               "ransomware"),
    ("dragonforce",         "ransomware"),
    ("thegentlemen",        "ransomware"),
    ("babuk",               "ransomware"),

    # --- OSINT sweep 001, 2026-08-21 (intel_channel_recommendations.md) ---
    # Platform and operation BRAND names, not generic phrases. Reporting is
    # explicit that these operations survive takedowns by rotating channel
    # names and running mirrors, so a hand-curated handle list decays within
    # weeks. A brand name keeps finding whatever the current channel is called,
    # which is the whole reason the sweep outputs keywords rather than handles.
    #
    # Weighted deliberately toward phaas / sim_swap / card_shop: the seeded
    # channel list carries ZERO of all three, so these create coverage that does
    # not exist rather than deepening infostealer, which is already the
    # strongest category.
    ("omega cloud",         "infostealer"),
    # ("moon cloud") is already listed under sweep 002 above.
    ("bidencash",           "card_shop"),
    ("darcula",             "phaas"),
    ("magic cat",           "phaas"),
    ("otp bot",             "sim_swap"),
    ("sim swap service",    "sim_swap"),

    # Card-shop keywords added 2026-08-21. The monitor has carried a label and a
    # severity for "card_shop" since it was written, but no discovery path and
    # no classifier vocabulary could ever produce one, so the category existed
    # only as a dead branch in the alert formatter.
    ("cc shop",             "card_shop"),
    ("dumps and pins",      "card_shop"),
    ("fullz",               "card_shop"),

    # --- OSINT sweep 003, 2026-08-30 (rebuilt) -------------------------------
    # Reconstructed after the original commit (a08104f) was stranded in a
    # session that could not push. See the push-path rule in CLAUDE.md.
    #
    # WHY BRAND NAMES. sim_swap, phaas, card_shop and hacktivist still held zero
    # channels after two sweeps whose keywords were all generic ("sim swap",
    # "phishing kit"). Operators do not advertise the category, they advertise
    # the product, so this sweep targets the named kits and shops that current
    # TI reporting says are actually trading. Sources: Intel 471, Proofpoint,
    # Microsoft, Netcraft, DomainTools, Bitsight.
    #
    # NOTE ON THE COUNT: the original commit message said 17 new keywords. The
    # surviving record of it names 16, listed below. The 17th is not recoverable
    # and is deliberately NOT invented -- a keyword nobody can cite is exactly
    # what the measurement doctrine forbids.
    ("astro otp",                    "sim_swap"),
    ("sms buster",                   "sim_swap"),
    ("smsranger",                    "sim_swap"),
    ("tycoon 2fa",                   "phaas"),
    ("lucid panel",                  "phaas"),
    ("lighthouse phishing",          "phaas"),
    ("evilproxy",                    "phaas"),
    ("sneaky 2fa",                   "phaas"),
    ("xinxin group",                 "phaas"),
    ("brians club",                  "card_shop"),
    ("b1acks stash",                 "card_shop"),
    ("serverkillers",                "hacktivist"),
    ("cyb3rdrag0nz",                 "hacktivist"),
    ("cyber fattah team",            "hacktivist"),
    ("handala hack team",            "hacktivist"),
    ("conquerors electronic army",   "hacktivist"),

    # --- OSINT sweep 004, 2026-12-01 (intel_channel_recommendations.md) -------
    # Weighted to the thinnest categories that ARE in VALID_CATEGORIES: crypto
    # (7 keywords, all generic phrases such as "wallet drainer") and sim_swap
    # (8). Brand names only, for the same reason as sweeps 001 to 003. Check
    # Point's 2026 Telegram report: operators pre-build backup channels and gate
    # with request-to-join, so a handle decays and a brand name does not.
    #
    # crypto, Chinese-language guarantee marketplaces. Huione and Xinbi were
    # banned by Telegram in May 2025; Tudou shut in January 2026; Xinbi was
    # rebuilt and Dabai emerged (Elliptic, Recorded Future Insikt, RUSI, TRM).
    # These are laundering/fraud bazaars, closest valid category is crypto.
    ("xinbi guarantee",              "crypto"),
    ("dabai guarantee",              "crypto"),
    # crypto, drainer-as-a-service brands sold and supported via Telegram.
    # Inferno: Group-IB, Check Point Research 2025. Lucifer: Flare, Jan 2025 to
    # early 2026. Rublevka Team: Recorded Future. Angel: PhishDestroy reseller
    # teardown. Bare "lucifer"/"angel" deliberately NOT added (common words).
    ("inferno drainer",              "crypto"),
    ("lucifer drainer",              "crypto"),
    ("angel drainer",                "crypto"),
    ("rublevka team",                "crypto"),
    # sim_swap, OTP-interception bot brands (Cyble; CloudSEK for Generaly).
    ("otp boss",                     "sim_swap"),
    ("pizzaotp",                     "sim_swap"),
    ("pepeotp",                      "sim_swap"),
    ("generaly otp",                 "sim_swap"),
    # card_shop, Tajin Group: guarantee-market vendor running phishing, carding
    # and cash-out (Recorded Future Insikt). Could equally be phaas.
    ("tajin group",                  "card_shop"),

    # --- OSINT sweep 005, 2026-12-15 (intel_channel_recommendations.md) -------
    # Weighted to ransomware, now the thinnest category in VALID_CATEGORIES
    # after general (11 keywords, mostly the 2024-25 cohort), and to phaas and
    # sim_swap, which still hold ZERO seeded MONITORED_CHANNELS. Brand names
    # only, each tied to published reporting that the operation runs on
    # Telegram. Reasoning and rejects are in the sweep 005 section.
    #
    # ransomware / extortion crews whose operations are Telegram-centred:
    # CyberVolk / VolkLocker: negotiation and sales via a Telegram bot, Telegram
    #   C2 in the payload (SentinelOne, The Register, Dec 2025).
    # Key Group: ransom note and file extension name "keygroup777"; negotiation
    #   channel named after it (EclecticIQ, SonicWall, Securelist).
    # RasCorp: "Ransomware Corporation Group", Telegram-first, part of the
    #   PERSEPHONE alliance (StealthMole, Mar 2026; single vendor).
    # Scattered LAPSUS$ Hunters / ShinyHunters: extortion run through Telegram
    #   channels recreated 16+ times since Aug 2025 (Krebs Feb 2026, Unit 42).
    ("cybervolk",                    "ransomware"),
    ("volklocker",                   "ransomware"),
    ("keygroup777",                  "ransomware"),
    ("rascorp",                      "ransomware"),
    ("scattered lapsus",             "ransomware"),
    ("shinyhunters",                 "ransomware"),
    # phaas, device-code phishing kits sold on Telegram in 2026:
    # EvilTokens (Proofpoint, Sekoia, Mimecast: first advertised on Telegram,
    #   Feb 2026). Kali365 (FBI IC3 PSA 2026-05-21: distributed via Telegram).
    ("eviltokens",                   "phaas"),
    ("kali365",                      "phaas"),
    # sim_swap: SMSBypassBot, OTP bot advertised on a fraud Telegram channel
    #   and tested by Recorded Future. Older source; retire if yield is zero.
    ("smsbypassbot",                 "sim_swap"),

    # Chinese + Korean keywords, added 2026-07-24 — same "first pass, not an
    # authoritative slang lexicon" caveat as the RU/PT/ES batch above. Chinese
    # is the stronger addition: a real, documented overseas/diaspora criminal
    # Telegram ecosystem (carding, crypto "pig-butchering" scam operations,
    # credential-stuffing crews) that GFW blocking domestic access doesn't
    # prevent. Korean's documented Telegram-criminal footprint is thinner —
    # included on the same near-zero marginal cost basis, not a strong claim
    # of expected yield. Worth a native-speaker sanity check on results if
    # either language starts surfacing real candidates.
    ("撞库",                "credential_dump"),  # ZH: credential stuffing (precise infosec term, not a vague translation)
    ("料子",                "credential_dump"),  # ZH: carding/personal-data slang for "goods"
    ("肉鸡",                "general"),          # ZH: botnet/compromised host ("meat chicken")
    ("窃密木马",             "infostealer"),      # ZH: info-stealer trojan
    ("스틸러 로그",          "infostealer"),      # KO: stealer logs
    ("유출 데이터",          "credential_dump"),  # KO: leaked data
]

# ---------------------------------------------------------------------------
# AWS / Telethon helpers (mirror of intel_monitor pattern)
# ---------------------------------------------------------------------------

_sm      = boto3.client("secretsmanager", region_name="us-east-1")
_dynamodb = boto3.resource("dynamodb", region_name="us-east-1")

# Single-flight lock — shares the same table as relayshield_intel_monitor.py's
# own lock (relayshield_intel_monitor_lock) but a distinct lock_id, since this
# is a separate Lambda that also opens the same shared Telethon session.
# Added 2026-07-27 after two overlapping invocations (EventBridge's stale
# monthly rule + the GH Actions weekly workflow, both targeting this same
# function) triggered AuthKeyDuplicatedError — same failure class as
# INCIDENT-4, which is why intel_monitor.py already has this pattern and this
# file didn't.
#
# Corrected 2026-08-24: LOCK_ID used to be "discovery_singleton", a different
# partition key from relayshield_intel_monitor.py's "singleton" in the same
# table. That only serialised this function against itself -- it did nothing
# to stop this function and relayshield-intel-monitor running at the same
# time, and both build a TelegramClient from the identical StringSession.
# That is exactly what happened: intel-discovery was invoked by hand at
# 08:50:18 UTC while intel-monitor's scheduled run was still finishing,
# giving two live sessions on two different Lambda execution environments
# (two IPs) and triggering Telegram's "used under two different IP addresses
# simultaneously" revocation. Sharing the same LOCK_ID makes the two
# functions mutually exclusive, at the cost of a monitor run occasionally
# seeing lock_held and skipping one hourly poll while a discovery run is in
# progress -- an acceptable trade against losing the session again.
#
# TTL must exceed the LONGER of the two Lambda timeouts now sharing this
# lock (this function's 600s, intel-monitor's 300s) -- see the matching
# constant and comment in relayshield_intel_monitor.py, which must be kept
# in sync with this one.
#
# RECONCILED 2026-12-01: this block was live-only (hand-deployed 2026-08-24)
# and main still carried the old "discovery_singleton" / 580. Copied from the
# live package verbatim after tools/handler_drift.sh showed the diff, so the
# next deploy cannot revert it.
LOCK_TABLE       = "relayshield_intel_monitor_lock"
LOCK_ID          = "singleton"
LOCK_TTL_SECONDS = 620


def _acquire_lock() -> bool:
    now = int(time.time())
    try:
        _dynamodb.Table(LOCK_TABLE).put_item(
            Item={"lock_id": LOCK_ID, "ttl": Decimal(now + LOCK_TTL_SECONDS), "acquired_at": now},
            ConditionExpression="attribute_not_exists(lock_id) OR #ttl < :now",
            ExpressionAttributeNames={"#ttl": "ttl"},
            ExpressionAttributeValues={":now": now},
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        raise


def _release_lock() -> None:
    try:
        _dynamodb.Table(LOCK_TABLE).delete_item(Key={"lock_id": LOCK_ID})
    except Exception:
        logger.warning("Failed to release intel-discovery lock", exc_info=True)


def _get_secret(name: str) -> dict:
    return json.loads(_sm.get_secret_value(SecretId=name)["SecretString"])


def _get_bot_token() -> str:
    return _get_secret(TG_SECRET_NAME)["telegram_bot_token"]


def _send_telegram(token: str, chat_id: int, text: str) -> None:
    import urllib.request, urllib.error
    url = TELEGRAM_API_BASE.format(token=token, method="sendMessage")
    payload = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "HTML"}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception as exc:
        logger.error("Telegram notify failed: %s", exc)


# ---------------------------------------------------------------------------
# Core discovery logic (async — runs inside asyncio.run())
# ---------------------------------------------------------------------------

async def _get_member_count(client, entity) -> int:
    """participants_count isn't populated on the basic entity get_entity()
    returns — it only comes back on a full GetFullChannelRequest lookup."""
    from telethon.tl.functions.channels import GetFullChannelRequest

    try:
        full = await client(GetFullChannelRequest(entity))
        return getattr(full.full_chat, "participants_count", 0) or 0
    except Exception as exc:
        logger.info("Could not fetch member count for @%s: %s", getattr(entity, "username", entity), exc)
        return 0


async def _discover(session_data: dict) -> dict:
    from telethon import TelegramClient
    from telethon.tl.functions.contacts import SearchRequest
    from telethon.sessions import StringSession

    api_id      = int(session_data["api_id"])
    api_hash    = session_data["api_hash"]
    session_str = session_data["session_string"]

    client = TelegramClient(StringSession(session_str), api_id, api_hash)
    await client.connect()

    table = _dynamodb.Table(CHANNELS_TABLE)
    now_ts = datetime.now(timezone.utc).isoformat()

    seen_usernames: set[str] = set()
    newly_added: list[dict] = []
    re_verified: list[str]  = []
    inaccessible: list[str] = []

    for keyword, category in SEARCH_KEYWORDS:
        logger.info("Searching keyword: %s", keyword)
        try:
            result = await client(SearchRequest(q=keyword, limit=MAX_PER_KEYWORD))
        except Exception as exc:
            logger.warning("Search failed for '%s': %s", keyword, exc)
            await asyncio.sleep(2)
            continue

        for chat in getattr(result, "chats", []):
            username = getattr(chat, "username", None)
            if not username:
                continue
            username = username.lower()
            if username in seen_usernames:
                continue
            seen_usernames.add(username)

            # Check if already in table
            existing = table.get_item(Key={"username": username}).get("Item")
            if existing and existing.get("active"):
                re_verified.append(username)
                table.update_item(
                    Key={"username": username},
                    UpdateExpression="SET last_verified = :ts",
                    ExpressionAttributeValues={":ts": now_ts},
                )
                continue

            # A channel already queued or rejected is left exactly as it is: a
            # search hit must not re-queue what the classifier already decided,
            # nor reactivate what it rejected.
            if existing and existing.get("category") in ("pending_review", "rejected_by_classifier"):
                continue

            # Verify accessibility
            try:
                entity = await client.get_entity(username)
            except Exception as exc:
                logger.info("Inaccessible: @%s — %s", username, exc)
                inaccessible.append(username)
                await asyncio.sleep(1)
                continue
            member_count = await _get_member_count(client, entity)

            description = getattr(chat, "title", username)
            # CHANGED 2026-12-01: a keyword search hit is a LEAD, not a decision.
            # Search returns up to MAX_PER_KEYWORD results per keyword and most
            # are unrelated channels that merely contain the word, but they used
            # to be written active=True and monitored immediately, with no
            # review. Now a NEW hit lands in pending_review, the queue the
            # OSINT-2 classifier (and tools/triage_channels.py) works from, with
            # the keyword's inferred category kept as keyword_category. A channel
            # that already exists and was accepted before keeps its category and
            # is re-verified as active, unchanged.
            if existing:
                item = {
                    "username":      username,
                    "category":      existing.get("category", category),
                    "description":   description,
                    "member_count":  member_count,
                    "first_seen":    existing.get("first_seen", now_ts),
                    "last_verified": now_ts,
                    "active":        True,
                    "keyword_match": keyword,
                }
                result_category = item["category"]
            else:
                item = {
                    "username":         username,
                    "category":         "pending_review",
                    "keyword_category": category,
                    "description":      description,
                    "member_count":     member_count,
                    "first_seen":       now_ts,
                    "last_verified":    now_ts,
                    "active":           False,
                    "keyword_match":    keyword,
                    "discovery_method": "keyword_search",
                }
                result_category = "pending_review"
            table.put_item(Item=item)
            newly_added.append({"username": username, "description": description, "members": member_count, "category": result_category})
            logger.info("Added channel: @%s (%d members, %s)", username, member_count, category)
            await asyncio.sleep(1)  # rate-limit courtesy pause

        await asyncio.sleep(3)  # pause between keyword searches

    # --- Cross-promotion graph crawl (added 2026-07-22) ---
    # Criminal channels routinely link/promote each other in pinned or recent
    # posts. A channel found this way doesn't need to match any keyword at
    # all — the already-tracked channel vouching for it is a stronger signal
    # than a generic keyword hit, and reaches channels the keyword search
    # structurally can't (coded names, slang, non-covered languages).
    crossp_added, crossp_inaccessible = await _crawl_cross_promotion(
        client, table, seen_usernames, now_ts,
    )
    newly_added.extend(crossp_added)
    inaccessible.extend(crossp_inaccessible)

    await client.disconnect()

    return {
        "newly_added":   newly_added,
        "re_verified":   re_verified,
        "inaccessible":  inaccessible,
    }



# Seed categories for the cross-promotion crawl, curated 2026-07-24 against
# real data from the OSINT-2 classifier run: of 141 pending_review candidates
# classified, every single approval (breachforums, evil_proxy, evilproxy)
# came from a credential_dump or phaas source; zero came from "crypto" or
# "general" sources, which together accounted for the bulk of the 138
# rejections (web3/rugpull chat participants, generic personal accounts).
# Crawling those two categories as seeds was mostly wasted Bedrock spend and
# Telegram API calls on candidates that were essentially always rejected.
CROSS_PROMOTION_SEED_CATEGORIES = {"infostealer", "credential_dump", "phaas", "ransomware", "sim_swap"}


async def _crawl_cross_promotion(client, table, seen_usernames: set[str], now_ts: str) -> tuple[list[dict], list[str]]:
    """
    Reads recent messages from already-tracked active channels in the
    curated CROSS_PROMOTION_SEED_CATEGORIES (see rationale above), looking
    for t.me links and @mentions pointing at channels not yet tracked.
    Bounded to MAX_MESSAGES_PER_CHANNEL per source channel to keep runtime
    and API load predictable as the tracked-channel list grows.
    """
    newly_added: list[dict] = []
    inaccessible: list[str] = []

    resp = table.scan(FilterExpression=Attr("active").eq(True) & Attr("category").is_in(list(CROSS_PROMOTION_SEED_CATEGORIES)))
    tracked = resp.get("Items", [])

    for source in tracked:
        source_username = source["username"]
        try:
            source_entity = await client.get_entity(source_username)
            messages = await client.get_messages(source_entity, limit=MAX_MESSAGES_PER_CHANNEL)
        except Exception as exc:
            logger.warning("Cross-promo crawl failed for @%s: %s", source_username, exc)
            await asyncio.sleep(1)
            continue

        candidates: set[str] = set()
        for msg in messages:
            text = getattr(msg, "message", "") or ""
            candidates.update(m.lower() for m in TG_LINK_RE.findall(text))
            candidates.update(m.lower() for m in TG_MENTION_RE.findall(text))
        # A channel mentioning itself isn't a cross-promotion find.
        candidates.discard(source_username.lower())

        for candidate in candidates:
            if candidate in seen_usernames:
                continue
            seen_usernames.add(candidate)

            existing = table.get_item(Key={"username": candidate}).get("Item")
            if existing and existing.get("active"):
                continue  # already tracked — the main keyword loop already re-verifies it

            try:
                cand_entity = await client.get_entity(candidate)
            except Exception as exc:
                logger.info("Cross-promo candidate inaccessible: @%s — %s", candidate, exc)
                inaccessible.append(candidate)
                await asyncio.sleep(1)
                continue
            member_count = await _get_member_count(client, cand_entity)

            description = getattr(cand_entity, "title", candidate)
            item = {
                "username":         candidate,
                # New candidates default to pending_review -- the same safe
                # queue _queue_discovered_channels and _extract_invite_links
                # already use -- so the OSINT-2 classifier (which only scans
                # category=pending_review) actually sees them. Bug found and
                # fixed 2026-07-24: this previously inherited the *source*
                # channel's real category (e.g. "crypto"), which made new
                # cross-promotion candidates invisible to the classifier --
                # inactive, but never queued for review, sitting inert
                # forever. Existing entries still preserve whatever category
                # they already have, unchanged.
                "category":         existing.get("category") if existing else "pending_review",
                "description":      description,
                "member_count":     member_count,
                "first_seen":       existing.get("first_seen", now_ts) if existing else now_ts,
                "last_verified":    now_ts,
                "active":           False,
                "discovery_method": "cross_promotion",
                "found_via":        source_username,
            }
            table.put_item(Item=item)
            newly_added.append({
                "username": candidate, "description": description,
                "members": member_count, "category": item["category"],
            })
            logger.info("Cross-promo added: @%s (via @%s, %d members)", candidate, source_username, member_count)
            await asyncio.sleep(1)  # rate-limit courtesy pause

        await asyncio.sleep(2)  # pause between source channels

    return newly_added, inaccessible


# ---------------------------------------------------------------------------
# Lambda handler
# ---------------------------------------------------------------------------

def lambda_handler(event, context):
    # ci.import-probe guard. deploy_lambdas.yml invokes every function it
    # deploys with {"source": "ci.import-probe"} to prove the module imports.
    # Without this return the probe would take the lock and run a full Telethon
    # discovery pass on the live session. Mirrors relayshield_intel_monitor.py.
    if isinstance(event, dict) and event.get("source") == "ci.import-probe":
        logger.info("ci.import-probe: module imported, returning without discovering")
        return {"statusCode": 200, "probe": "ok"}
    logger.info("INTEL-DISCOVERY starting")

    if not _acquire_lock():
        logger.warning("Another invocation already holds the discovery lock — exiting without touching the Telegram session")
        return {"statusCode": 200, "skipped": "lock_held"}

    try:
        session_data = _get_secret(TELETHON_SECRET)
        bot_token    = _get_bot_token()

        results = asyncio.run(_discover(session_data))

        newly_added  = results["newly_added"]
        re_verified  = results["re_verified"]
        inaccessible = results["inaccessible"]

        logger.info(
            "Discovery complete: %d new, %d re-verified, %d inaccessible",
            len(newly_added), len(re_verified), len(inaccessible),
        )

        # Build admin digest
        lines = ["<b>RelayShield INTEL-DISCOVERY</b>"]
        if newly_added:
            lines.append(f"\n<b>{len(newly_added)} new channels found:</b>")
            for ch in newly_added:
                lines.append(f"  @{ch['username']} — {ch['description']} ({ch['members']:,} members, {ch['category']})")
        else:
            lines.append("\nNo new channels discovered this run.")

        lines.append(f"\n{len(re_verified)} existing channels re-verified active.")
        if inaccessible:
            lines.append(f"{len(inaccessible)} channels inaccessible (private/banned).")

        _send_telegram(bot_token, ADMIN_CHAT_ID, "\n".join(lines))

        return {
            "statusCode": 200,
            "newly_added": len(newly_added),
            "re_verified": len(re_verified),
            "inaccessible": len(inaccessible),
        }
    finally:
        _release_lock()

# Deployed by deploy_lambdas.yml from 2026-12-02 (previously hand-deployed).
