"""
RelayShield WhatsApp Webhook Lambda
Receives all inbound WhatsApp messages via Twilio and routes them based
on the user's current onboarding_state.

Onboarding state machine:
  AWAITING_EMAIL_1       → validate + store first email, ask for more
  AWAITING_MORE_EMAILS   → add email (up to tier limit) or DONE → next stage
  AWAITING_PASSWORD_MANAGER → YES/NO → set flag → confirm + activate
  ACTIVE                 → handle reply commands

Reply commands (ACTIVE users):
  SWEEP    — Email Security Sweep instructions
  RESET    — Strong password guide
  REUSE    — Cross-account password reuse walkthrough (next account in sequence)
  MANAGER  — Bitwarden setup guide
  PHONE    — Carrier hardening steps (SIM swap + smishing defence)
  OTP      — User received an unexpected OTP they did not request
  WASCAM   — User received a suspicious WhatsApp message (bank/carrier/family impersonation)
  SMS <text> — User forwards a suspicious text for analysis
  SESSIONS — Revoke active sessions and OAuth tokens (Google, Microsoft, social media)
  SAFE     — Vishing warning acknowledged
  CALL     — User received a suspicious call
  VERIFY   — Personal Verification Protocol: four rules to set before an attack (callback rule,
             OTP rule, family safe word, wire transfer rule)
  RESOLVED — User confirms remediation complete after a breach incident — clears breach_alert
             signals from recent_signals to prevent re-triggering coordinated attack alerts
  SCAN <url> — Scan a suspicious link for malware or phishing (VirusTotal)
  INFOSTEALER <email> — Check if email credentials were stolen by infostealer malware
  HELP     — List all available commands
  ADD +1XXXXXXXXXX — Business tier: add employee phone number (admin only)

Employee onboarding (Business tiers):
  Admin sends: ADD +16175551234
  RelayShield messages that number with abbreviated onboarding:
    AWAITING_EMPLOYEE_EMAIL_1 → AWAITING_EMPLOYEE_MORE_EMAILS → EMPLOYEE_ACTIVE
  Employee is linked to admin's account via admin_user_id field.
"""

import base64
import concurrent.futures
import hashlib
import hmac
import json
import logging
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Attr, Key

# Shared with relayshield_telegram_webhook.py. Provenance analysis for
# forwarded messages plus the Quickstart card.
#
# READ ITS DOCSTRING BEFORE CHANGING ANYTHING HERE. The two bots are NOT
# symmetric and the module exists to stop that asymmetry being papered over:
# Telegram hands us the original sender, WhatsApp hands us two booleans and no
# sender at all. The WhatsApp reply must therefore SAY it cannot identify the
# sender, and that wording lives in the shared renderer rather than in this
# file precisely so it cannot be edited away on one platform only.
import relayshield_forward_analysis as fwd
import relayshield_vt_budget as _vt_budget  # shared 500/day VirusTotal allowance

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# AWS clients
# ---------------------------------------------------------------------------

secrets_client = boto3.client("secretsmanager")
dynamodb = boto3.resource("dynamodb")
kms_client = boto3.client("kms")

# KMS key alias for field-level encryption (email + phone).
# Key must exist in the same region as the Lambda.
KMS_EMAIL_KEY_ALIAS = "alias/relayshield-data-key"
KMS_PHONE_KEY_ALIAS = "alias/relayshield-data-key"

# GSI name for phone number hash lookup
PHONE_HASH_INDEX = "phone_hash-index"

import relayshield_sim_swap_consent as simswap_consent
import relayshield_community_reports as community_reports
# Corpus cross-correlation for verdicts ("seen in N criminal marketplaces,
# linked to M wallets, kit family X"). Lazy boto3 inside; packaged via the
# deploy workflow's transitive relayshield_* import resolution.
import relayshield_corpus_provenance as _provenance

USERS_TABLE = "relayshield_users"
MONITORED_EMAILS_TABLE = "relayshield_monitored_emails"


# RS-WRITER-ATTRIBUTION-2026-12-08: monitored-email signup attribution.
# First-touch only, copied from the user record (attribution object or
# acquisition_source set by /start SRC_<channel> / WhatsApp source token)
# or an explicit attribution argument. Allowlisted fields only; never
# stores IP address or user agent. Returns None when nothing is known,
# so legacy records stay unattributed rather than guessed.
_ATTRIBUTION_FIELDS = (
    "channel", "utm_source", "utm_medium", "utm_campaign",
    "referrer_host", "landing_path", "captured_at",
)


def _monitored_email_attribution(user=None, attribution=None):
    raw = attribution if isinstance(attribution, dict) else None
    if raw is None and isinstance(user, dict):
        raw = user.get("attribution") if isinstance(user.get("attribution"), dict) else None
    cleaned = {}
    if raw:
        for field in _ATTRIBUTION_FIELDS:
            value = raw.get(field)
            if isinstance(value, str) and value.strip():
                cleaned[field] = value.strip().lower()[:128] if field != "captured_at" else value.strip()[:64]
    if not cleaned.get("channel") and isinstance(user, dict):
        source = user.get("acquisition_source")
        if isinstance(source, str) and source.strip():
            cleaned["channel"] = source.strip().lower()[:128]
    if not cleaned.get("channel"):
        return None
    cleaned.setdefault("captured_at", datetime.now(timezone.utc).isoformat())
    return cleaned


# ---------------------------------------------------------------------------
# Secrets
# ---------------------------------------------------------------------------

TWILIO_SID_SECRET = "relayshield/twilio_account_sid"
TWILIO_TOKEN_SECRET = "relayshield/twilio_auth_token"
TWILIO_FROM_SECRET = "relayshield/twilio_whatsapp_number"
TWILIO_AUTH_TOKEN_SECRET = "relayshield/twilio_auth_token"
GSB_SECRET_NAME = "relayshield/google_safe_browsing"
GSB_SECRET_KEY = "google_safe_browsing_api_key"
VT_SECRET_NAME = "relayshield/virustotal_api_key"
VT_SECRET_KEY = "virustotal_api_key"

TWILIO_MESSAGES_URL = (
    "https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
)

# Twilio Content API list-picker menus — tappable, paginated command shortcuts.
# Created 2026-07-16 via one-off script (since removed); each page is a
# twilio/list-picker resource with up to 10 items (9 commands + a "More
# commands" continuation item on every page but the last), safe to use
# in-session without WhatsApp template approval. See msg_help()'s tiers for
# the equivalent text menu these mirror — every real command appears exactly
# once across a tier's pages, most-compelling first.
WA_MENU_PAGES = {
    "personal": [
        "HX0fb2dc6b89c983f04652c5de3338ce24",
        "HX6815404ceba836b600585b6817e171e5",
        "HXd6dc7aa697289648d1ec32e99c7b782d",
    ],
    "business": [
        "HXfa344d207e09bb7e9f3cef50bee940e8",
        "HX386456bf1049a30a26a233d70f02fe16",
        "HXad7cb851c2ef257abf0fe83b3deddaf7",
    ],
    "domain": [
        "HXe2317fe82a6d3df57659ab1a8c788ca3",
        "HX7228cd884b89b11fd65249af672fc211",
        "HX13642d8f8a1d2b795b6ebc51005f2a67",
        "HXb02275518442fe8e0cd498718e7fe211",
    ],
}

# Every command id used across all list-picker pages above — a tap sends
# this back as ButtonPayload, and it should route exactly like the user
# having typed the bare command.
WA_MENU_COMMAND_IDS = frozenset({
    "SCAN", "SWEEP", "BREACH", "SESSIONS", "OTP", "INFOSTEALER", "WASCAM",
    "MSGSCAN", "SIM", "STATUS", "VERIFY", "ATTACH", "SMS", "EMAIL", "OAUTH",
    "RESET", "REUSE", "MANAGER", "RESOLVED", "CALL", "PHONE", "VISHING",
    "PLAN", "ADD", "REMOVE", "DOMAIN", "DOMAIN SCAN", "DOMAIN REGISTER",
    "SETDOMAIN", "DELEGATE", "REVOKE", "HELPTEXT",
    # Routes a QUICKSTART tap the moment such an item exists. The list-picker
    # items themselves live in Twilio Content resources (WA_MENU_PAGES below is
    # just their SIDs), so putting QUICKSTART on a menu page is a Twilio-side
    # change nobody can make from this repo. Typed QUICKSTART works today
    # either way; this line only means the tap will not be dropped later.
    "QUICKSTART",
})

# First token of every recognized WhatsApp command — used to tell a fresh
# command apart from a bare argument reply to a pending_command prompt.
ALL_COMMAND_KEYWORDS = frozenset({
    "BREACH", "SIM", "INFOSTEALER", "SWEEP", "SESSIONS", "OAUTH", "RESET",
    "REUSE", "MANAGER", "RESOLVED", "SMS", "EMAIL", "MSGSCAN", "EMAILSCAN",
    "SCAN", "ATTACH", "OTP", "WASCAM", "CALL", "VERIFY", "PHONE", "VISHING",
    "PLAN", "LICENSE", "LICTYPE", "ADD", "REMOVE", "STATUS", "DOMAIN",
    "SETDOMAIN", "DELEGATE", "REVOKE", "HELP", "HELPTEXT", "YES", "NO", "DONE", "ACK",
    "ADDTECH", "MYTECH", "REMOVETECH", "LINKEDDEVICES", "SAFE",
    "QUICKSTART", "REPORT",
})
GSB_URL = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
VT_BASE_URL = "https://www.virustotal.com/api/v3"

# VirusTotal polling config
# URL scans typically complete in 10–20 s; file scans up to 40 s.
# Lambda timeout must be set to 60 s to accommodate worst-case file scans.
VT_POLL_INTERVAL = 3   # seconds between status checks
VT_URL_MAX_WAIT  = 30  # max seconds to wait for URL analysis (increased for cold-start headroom)
VT_FILE_MAX_WAIT = 45  # max seconds to wait for file analysis

# Twilio media content-type → safe filename mapping
VT_FILENAME_MAP = {
    "application/pdf":      "attachment.pdf",
    "application/zip":      "attachment.zip",
    "application/x-zip-compressed": "attachment.zip",
    "application/msword":   "attachment.doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "attachment.docx",
    "application/vnd.ms-excel": "attachment.xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "attachment.xlsx",
    "image/jpeg": "attachment.jpg",
    "image/png":  "attachment.png",
    "text/plain": "attachment.txt",
}

# ---------------------------------------------------------------------------
# Tier constants
# ---------------------------------------------------------------------------

TIER_PERSONAL        = "personal_shield"
TIER_STARTER         = "business_starter"
TIER_STARTER_DOMAIN  = "starter_domain"
TIER_BASIC           = "business_basic"
TIER_SHIELD          = "business_shield"
TIER_PRO             = "business_shield_pro"

BUSINESS_TIERS = {TIER_STARTER, TIER_STARTER_DOMAIN, TIER_BASIC, TIER_SHIELD, TIER_PRO}

PLAN_LABELS = {
    TIER_PERSONAL:       "Personal Shield",
    TIER_STARTER:        "Business Starter",
    TIER_STARTER_DOMAIN: "Starter + Domain",
    TIER_BASIC:          "Business Basic",
    TIER_SHIELD:         "Business Shield",
    TIER_PRO:            "Business Shield Pro",
}

# Max emails per subscriber (personal) or per employee (business)
EMAIL_LIMITS = {
    TIER_PERSONAL:       3,
    TIER_STARTER:        3,
    TIER_STARTER_DOMAIN: 3,
    TIER_BASIC:          2,
    TIER_SHIELD:         2,
    TIER_PRO:            2,
}

# Max employee seats per business tier (starter_domain is solo-only — no seats)
SEAT_LIMITS = {
    TIER_STARTER: 2,
    TIER_BASIC:   5,
    TIER_SHIELD:  10,
    TIER_PRO:     25,
}

# Domain monitoring — eligible tiers and per-tier domain limits
DOMAIN_TIERS = {TIER_STARTER_DOMAIN, TIER_BASIC, TIER_SHIELD, TIER_PRO}
DOMAIN_LIMITS = {
    TIER_STARTER_DOMAIN: 1,
    TIER_BASIC:          2,
    TIER_SHIELD:         2,
    TIER_PRO:            2,
}

# Free email providers — domain cannot be extracted as a business domain
FREE_EMAIL_PROVIDERS = {
    "gmail.com", "googlemail.com",
    "yahoo.com", "yahoo.co.uk", "yahoo.ca", "yahoo.com.au",
    "hotmail.com", "hotmail.co.uk", "hotmail.fr",
    "outlook.com", "outlook.co.uk",
    "live.com", "live.co.uk",
    "icloud.com", "me.com", "mac.com",
    "aol.com", "aol.co.uk",
    "protonmail.com", "proton.me", "pm.me",
    "mail.com", "gmx.com", "gmx.net",
    "yandex.com", "yandex.ru",
    "zoho.com",
    "msn.com",
    "comcast.net", "verizon.net", "att.net", "sbcglobal.net",
    "bellsouth.net", "cox.net",
}

# Onboarding states
STATE_EMAIL_1 = "AWAITING_EMAIL_1"
STATE_MORE_EMAILS = "AWAITING_MORE_EMAILS"
STATE_PASSWORD_MANAGER = "AWAITING_PASSWORD_MANAGER"
STATE_SIMSWAP_CONSENT = "AWAITING_SIMSWAP_CONSENT"
STATE_ACTIVE = "ACTIVE"

# Commands that should always break out of mid-onboarding states and route normally
ONBOARDING_ESCAPE_COMMANDS = {
    "BREACH", "SIM", "PHONE", "HELP", "PLAN", "STATUS", "SWEEP", "OAUTH", "LINKEDDEVICES",
    "SESSIONS", "RESET", "REUSE", "MANAGER", "SCAN", "INFOSTEALER", "DOMAIN",
    "OTP", "WASCAM", "CALL", "VERIFY", "VISHING", "RESOLVED",
}

# Employee onboarding states
STATE_EMP_EMAIL_1 = "AWAITING_EMPLOYEE_EMAIL_1"
STATE_EMP_MORE_EMAILS = "AWAITING_EMPLOYEE_MORE_EMAILS"
STATE_EMP_ACTIVE = "EMPLOYEE_ACTIVE"

# ---------------------------------------------------------------------------
# Cross-account reuse walkthrough
# ---------------------------------------------------------------------------

CROSS_ACCOUNT_SERVICES = [
    ("Gmail / Outlook / Yahoo Mail", "email — the master key to every other account"),
    ("Banking and financial apps", "direct access to money"),
    ("Amazon / PayPal / shopping accounts", "saved payment cards"),
    ("Apple ID / Google Account", "device access and app purchases"),
    ("Facebook / LinkedIn / social media", "identity and contact data"),
    ("Square / payment processing tools", "business bank account access"),
]


# ---------------------------------------------------------------------------
# Secret helpers
# ---------------------------------------------------------------------------

def get_secret(secret_name: str) -> str:
    response = secrets_client.get_secret_value(SecretId=secret_name)
    return response["SecretString"].strip()


def get_secret_json(secret_name: str, key: str) -> str:
    raw = get_secret(secret_name)
    try:
        data = json.loads(raw)
        return data[key]
    except (json.JSONDecodeError, KeyError):
        return raw


def get_twilio_credentials() -> tuple[str, str, str]:
    """Return (account_sid, auth_token, from_whatsapp_number)."""
    account_sid = get_secret_json(TWILIO_SID_SECRET, "TWILIO_ACCOUNT_SID")
    auth_token = get_secret_json(TWILIO_TOKEN_SECRET, "TWILIO_AUTH_TOKEN")
    from_number = get_secret_json(TWILIO_FROM_SECRET, "TWILIO_WHATSAPP_NUMBER")
    return account_sid, auth_token, from_number


def get_gsb_api_key() -> str:
    """Retrieve Google Safe Browsing API key from Secrets Manager."""
    return get_secret_json(GSB_SECRET_NAME, GSB_SECRET_KEY)


def get_vt_api_key() -> str:
    """Retrieve VirusTotal API key from Secrets Manager."""
    return get_secret_json(VT_SECRET_NAME, VT_SECRET_KEY)


# ---------------------------------------------------------------------------
# Google Safe Browsing URL analysis
# ---------------------------------------------------------------------------

def extract_urls(text: str) -> list[str]:
    """
    Extract all http/https URLs from a text string.
    Returns a deduplicated list, preserving order of first appearance.
    """
    found = re.findall(r'https?://[^\s<>"\']+', text)
    seen = set()
    unique = []
    for url in found:
        # Strip trailing punctuation that may have been captured
        url = url.rstrip(".,;:!?)")
        if url not in seen:
            seen.add(url)
            unique.append(url)
    return unique


def check_urls_safe_browsing(urls: list[str], api_key: str) -> dict:
    """
    Submit a list of URLs to Google Safe Browsing API v4.
    Returns a dict with keys:
      "matches"  — list of threat match dicts (empty if all clean)
      "error"    — error message string if API call failed, else None

    Uses urllib.request to stay consistent with the rest of the codebase.
    POST to GSB_URL?key={api_key} with JSON body.
    """
    payload = json.dumps({
        "client": {
            "clientId": "relayshield",
            "clientVersion": "1.0",
        },
        "threatInfo": {
            "threatTypes": [
                "MALWARE",
                "SOCIAL_ENGINEERING",
                "UNWANTED_SOFTWARE",
                "POTENTIALLY_HARMFUL_APPLICATION",
            ],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": u} for u in urls],
        },
    }).encode("utf-8")

    url_with_key = f"{GSB_URL}?key={api_key}"
    headers = {
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(
        url_with_key,
        data=payload,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read())
            # GSB returns {} when no threats found; "matches" key only present
            # when threats are detected.
            return {"matches": body.get("matches", []), "error": None}
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        logger.error("GSB API HTTPError %s: %s", e.code, error_body)
        return {"matches": [], "error": f"HTTP {e.code}"}
    except urllib.error.URLError as e:
        logger.error("GSB API URLError: %s", e.reason)
        return {"matches": [], "error": str(e.reason)}
    except Exception as e:
        logger.error("GSB API unexpected error: %s", e)
        return {"matches": [], "error": str(e)}


RDAP_URL = "https://rdap.org/domain/{domain}"


def _rdap_registration_age_days(domain: str) -> int | None:
    """Mirrors relayshield_telegram_webhook.py's / relayshield_agentic_api.py's
    helper of the same name."""
    url = RDAP_URL.format(domain=urllib.parse.quote(domain))
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read())
        for event in data.get("events", []):
            if event.get("eventAction") == "registration":
                reg_str = event.get("eventDate", "")
                if reg_str:
                    reg_dt = datetime.fromisoformat(reg_str.replace("Z", "+00:00"))
                    return (datetime.now(timezone.utc) - reg_dt).days
    except Exception as exc:
        logger.warning("RDAP lookup failed for %s: %s", domain, exc)
    return None


def _heuristic_url_check(url: str) -> dict:
    """Fast, VT-independent red-flag check — unifies WhatsApp's SCAN/ATTACH
    URL scan with the same three signals Telegram's /scan and
    check_mcp_server_risk already use: RelayShield's own criminal IOC
    corpus, Google Safe Browsing's real-time blocklist, and very recent
    domain registration. Added 2026-07-16. Not as authoritative as a real
    multi-engine VT verdict — callers should word a heuristic-only
    "flagged" result more cautiously than a VT one.
    Returns {"flagged": bool, "reasons": [str, ...]}."""
    try:
        domain = urllib.parse.urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
    except Exception:
        domain = ""

    reasons: list[str] = []
    if not domain:
        return {"flagged": False, "reasons": reasons}

    try:
        table = dynamodb.Table("relayshield_intel_iocs")
        resp = table.query(
            KeyConditionExpression=Key("ioc_value").eq(domain),
            FilterExpression=Attr("ioc_type").is_in(["domain", "url"]),
            Limit=5,
        )
        if resp.get("Items"):
            reasons.append("this domain appears in RelayShield's criminal IOC corpus")
    except Exception as exc:
        logger.warning("Heuristic IOC lookup failed domain=%s: %s", domain, exc)

    try:
        gsb_api_key = get_gsb_api_key()
        gsb_result = check_urls_safe_browsing([url], gsb_api_key)
        if gsb_result.get("matches"):
            reasons.append("Google Safe Browsing flags this domain")
    except Exception as exc:
        logger.warning("Heuristic GSB check failed for %s: %s", url, exc)

    age_days = _rdap_registration_age_days(domain)
    if age_days is not None and age_days < 30:
        reasons.append(f"the domain was registered only {age_days} day{'s' if age_days != 1 else ''} ago")

    return {"flagged": bool(reasons), "reasons": reasons}


# ---------------------------------------------------------------------------
# Shareable verdict card (approved 2026-10-24, text v1 only). Same header,
# footer, and badge set as Telegram. Classification mirrors the old branches
# exactly, so no verdict change: VT malicious/suspicious wins (strongest
# signal); a VT clean or unavailable/timed-out result never overrides a
# real heuristic hit (e.g. a domain actually on Google's blocklist
# shouldn't get called clean just because VT hasn't caught up, or timed
# out). No em dashes in card text; no cumulative corpus counts in the
# footer. The old "— RelayShield" sign-off is gone, replaced by the footer.
# The Reply REPORT line is NOT built here: it rides in _wa_report_extras,
# appended by the SCAN call site exactly as before, so it appears only
# when the reports flag is on and the scan was remembered (i.e. only when
# REPORT actually routes). The ATTACH call site never had extras, and
# still doesn't.
# v1.1 (2026-10-24): footer gains a per-bot link line (wa.me/17407373961),
# and the target line is wrapped in a triple-backtick monospace span, the
# WhatsApp-native code span: monospace content is not parsed for * _ ~
# formatting, so metacharacters in a URL cannot misrender. (WhatsApp has
# no parse-failure mode, unlike Telegram's 400, so the WA risk was always
# cosmetic only; the span removes even that.) An embedded backtick would
# break the span, so it becomes an apostrophe first.
# v1.2 (2026-10-24): footer gains a web-check line (relayshield.net/check)
# below the bot link line, in the same card only, so a forwarded card
# reaches recipients without Telegram or WhatsApp.
# v1.3 (2026-10-25): the forward text line becomes a mailto link labeled
# "Forward this verdict by email", opening an email draft whose body is
# the card itself (without the forward line) and whose subject names the
# target. No CTA URL button: its body is capped at 1024 characters (the
# card is longer), its label at 20 characters (this label is 29), and
# this bot sends plain-text session messages via Twilio, not interactive
# templates. Plain-text messages have no labeled-link syntax, so the line
# is the label text plus the mailto: URL, whose URL part is the tappable
# element. The old forward text constant is removed; the try-it lines
# are unchanged.
# Forward fix (2026-10-27): the raw mailto: URL is dropped from WhatsApp
# cards. It dumped ~700 characters of percent-encoding into the chat,
# WhatsApp did not linkify it as one link, and it linkified the scanned
# target substring inside it. The forward line is now an instruction to
# long-press, tap Forward, and pick a contact or group; the forwarded
# copy carries the full card text including the wa.me bot line.
# ---------------------------------------------------------------------------

WA_CARD_HEADER = "🛡️ RelayShield Verdict"
WA_CARD_FOOTER_CORPUS = "Checked against a growing threat intelligence corpus with over 129 monitored marketplaces."
WA_FORWARD_LINE = "Forward this verdict: long-press this message, tap Forward, and pick a contact or group to send it to."
WA_CARD_BOT_LINK = "Try it yourself: https://wa.me/17407373961"
WA_CARD_WEBCHECK_LINK = "Try it on the web: https://relayshield.net/check"


def _forward_email_line(subject_target: str, card_lines: list) -> str:
    """Forward line for a WhatsApp card: an instruction, not a link.
    Plain-text WhatsApp messages cannot carry a labeled mailto link, and
    the raw mailto: URL dumped percent-encoded garbage into the chat and
    linkified the scanned target substring inside it. The user long-presses
    this message, taps Forward, and picks a contact or group; the forwarded
    copy carries the full card text including the wa.me bot line, so the
    recipient gets the join link. subject_target and card_lines are kept
    for call-site compatibility and are not used."""
    return WA_FORWARD_LINE


def _wa_code_span(text: str) -> str:
    """Triple-backtick monospace span for WhatsApp: the span content is
    not parsed for inline formatting. An embedded backtick would break
    the span, so it becomes an apostrophe first."""
    return "```" + (text or "").replace("`", "'") + "```"


def build_verdict_response(stats: dict | None, heuristics: dict, target_label: str, target: str | None = None) -> str:
    """URL verdict as a shareable card. target is the scanned URL when the
    caller has it (shown in full, per the spec example); target_label is
    the fallback ("that URL"). Callers: the SCAN and ATTACH URL paths
    only. The file-scan path still uses build_vt_verdict_response
    directly and is unchanged."""
    shown = target if target else target_label
    if stats is not None and stats.get("malicious", 0) > 0:
        malicious = stats.get("malicious", 0)
        total = (stats.get("malicious", 0) + stats.get("suspicious", 0)
                 + stats.get("harmless", 0) + stats.get("undetected", 0))
        badge = "⛔ THREAT DETECTED"
        why = f"{malicious} of {total} security engines confirmed a threat."
        action = "Do not click this link. Delete the message if it was sent to you."
    elif stats is not None and stats.get("suspicious", 0) > 0:
        suspicious = stats.get("suspicious", 0)
        total = (stats.get("malicious", 0) + stats.get("suspicious", 0)
                 + stats.get("harmless", 0) + stats.get("undetected", 0))
        badge = "⚠️ SUSPICIOUS"
        why = f"{suspicious} of {total} engines flagged as suspicious."
        action = ("Do not click this link or enter any information on the page. "
                  "Reply SWEEP if you already interacted with it.")
    elif heuristics.get("flagged"):
        reasons = "; ".join(heuristics["reasons"][:2])
        badge = "⚠️ SUSPICIOUS"
        why = f"{reasons.capitalize()}."
        action = ("Do not click this link or enter any information on the page. "
                  "Reply SWEEP if you already interacted with it.")
    elif stats is None:
        badge = "❓ UNCHECKED"
        why = "Analysis took longer than expected or could not complete."
        action = "Treat it as potentially unsafe until verified."
    else:
        total = (stats.get("malicious", 0) + stats.get("suspicious", 0)
                 + stats.get("harmless", 0) + stats.get("undetected", 0))
        clean = stats.get("harmless", 0) + stats.get("undetected", 0)
        badge = "✅ NO FLAGS FOUND"
        why = f"{clean} of {total} engines found no threats."
        action = ("No suspicious scam signals detected in this check. That is not "
                  "a guarantee: new scam pages appear daily.")
    lines = [
        WA_CARD_HEADER,
        badge,
        "",
        f"Link: {_wa_code_span(shown)}",
        f"Why: {why}",
        "",
        action,
        "",
        WA_CARD_FOOTER_CORPUS,
    ]
    lines.append(_forward_email_line(
        shown, lines + [WA_CARD_BOT_LINK, WA_CARD_WEBCHECK_LINK]))
    lines.append(WA_CARD_BOT_LINK)
    lines.append(WA_CARD_WEBCHECK_LINK)
    return "\n".join(lines)


def _analyze_sms_text(text: str) -> dict:
    """
    Pattern-based social engineering analysis of SMS message body.
    Returns a dict with keys:
      flags       — list of detected pattern descriptions
      callback_numbers — list of phone numbers found in the text
      brands      — list of impersonated brand names detected
      severity    — "HIGH" | "MEDIUM" | "LOW"
    """
    import re as _re
    t = text.lower()

    flags = []
    brands = []
    callback_numbers = []

    # --- Brand / authority impersonation ---
    BRAND_PATTERNS = [
        # Financial
        ("crypto.com", "Crypto.com"), ("coinbase", "Coinbase"), ("binance", "Binance"),
        ("paypal", "PayPal"), ("cash app", "Cash App"), ("venmo", "Venmo"),
        ("zelle", "Zelle"), ("wise", "Wise"), ("stripe", "Stripe"),
        # Banks
        ("bank of america", "Bank of America"), ("chase", "Chase"),
        ("wells fargo", "Wells Fargo"), ("citibank", "Citibank"),
        ("td bank", "TD Bank"), ("capital one", "Capital One"),
        # Carriers
        ("at&t", "AT&T"), ("t-mobile", "T-Mobile"), ("verizon", "Verizon"),
        ("xfinity", "Xfinity"), ("spectrum", "Spectrum"),
        # Big tech
        ("apple", "Apple"), ("google", "Google"), ("microsoft", "Microsoft"),
        ("amazon", "Amazon"), ("netflix", "Netflix"), ("meta", "Meta"),
        # Government
        ("irs", "IRS"), ("social security", "Social Security"),
        ("medicare", "Medicare"), ("usps", "USPS"), ("fedex", "FedEx"),
        ("ups", "UPS"), ("dhl", "DHL"),
        # Crypto / Web3
        ("metamask", "MetaMask"), ("ledger", "Ledger"), ("trezor", "Trezor"),
        ("blockchain", "Blockchain.com"), ("kraken", "Kraken"),
        # Tech support / security software brands (common refund/renewal scam targets)
        ("geek squad", "Geek Squad"), ("best buy", "Best Buy"),
        ("norton", "Norton"), ("mcafee", "McAfee"), ("kaspersky", "Kaspersky"),
        ("avg", "AVG"), ("avast", "Avast"), ("malwarebytes", "Malwarebytes"),
        ("pc support", "PC Support"), ("tech support", "Tech Support"),
        # --- International couriers / postal operators (added 2026-08-19) ---
        # A parcel-fee lure impersonates whatever carrier is local to the
        # victim. A US-only carrier list is why the SPL case scored zero.
        ("dhl", "DHL"), ("tnt", "TNT"), ("dpd", "DPD"), ("gls", "GLS"),
        ("aramex", "Aramex"), ("smsa", "SMSA Express"), ("naqel", "Naqel Express"),
        ("spl", "SPL (Saudi Post)"), ("saudi post", "Saudi Post"),
        ("emirates post", "Emirates Post"), ("qatar post", "Qatar Post"),
        ("royal mail", "Royal Mail"), ("evri", "Evri"), ("hermes", "Hermes"),
        ("yodel", "Yodel"), ("parcelforce", "Parcelforce"), ("an post", "An Post"),
        ("postnl", "PostNL"), ("poste italiane", "Poste Italiane"),
        ("correos", "Correos"), ("correios", "Correios"),
        ("la poste", "La Poste"), ("colissimo", "Colissimo"),
        ("chronopost", "Chronopost"), ("deutsche post", "Deutsche Post"),
        ("canada post", "Canada Post"), ("purolator", "Purolator"),
        ("australia post", "Australia Post"), ("auspost", "AusPost"),
        ("nz post", "NZ Post"), ("singpost", "SingPost"),
        ("pos malaysia", "Pos Malaysia"), ("j&t", "J&T Express"),
        ("sf express", "SF Express"), ("china post", "China Post"),
        ("cainiao", "Cainiao"), ("india post", "India Post"),
        ("blue dart", "Blue Dart"), ("bluedart", "Blue Dart"),
        ("delhivery", "Delhivery"), ("ptt kargo", "PTT Kargo"),
        # --- Non-US banks / payment rails ---
        ("hsbc", "HSBC"), ("barclays", "Barclays"), ("lloyds", "Lloyds"),
        ("natwest", "NatWest"), ("halifax", "Halifax"), ("monzo", "Monzo"),
        ("revolut", "Revolut"), ("santander", "Santander"), ("bbva", "BBVA"),
        ("caixabank", "CaixaBank"), ("deutsche bank", "Deutsche Bank"),
        ("rabobank", "Rabobank"), ("emirates nbd", "Emirates NBD"),
        ("al rajhi", "Al Rajhi Bank"), ("alrajhi", "Al Rajhi Bank"),
        ("saudi national bank", "Saudi National Bank"), ("riyad bank", "Riyad Bank"),
        ("qnb", "QNB"), ("adcb", "ADCB"), ("mashreq", "Mashreq"),
        ("interac", "Interac"), ("commonwealth bank", "Commonwealth Bank"),
        ("westpac", "Westpac"), ("anz", "ANZ"), ("icici", "ICICI"),
        ("hdfc", "HDFC"), ("paytm", "Paytm"), ("m-pesa", "M-Pesa"),
        ("mpesa", "M-Pesa"), ("nubank", "Nubank"),
        # --- Non-US carriers / telcos ---
        ("vodafone", "Vodafone"), ("stc", "STC"), ("mobily", "Mobily"),
        ("zain", "Zain"), ("etisalat", "Etisalat"), ("airtel", "Airtel"),
        ("jio", "Jio"), ("mtn", "MTN"), ("safaricom", "Safaricom"),
        ("telstra", "Telstra"), ("optus", "Optus"), ("telus", "Telus"),
        ("swisscom", "Swisscom"), ("movistar", "Movistar"), ("telcel", "Telcel"),
        # --- Non-US government / tax authorities ---
        ("hmrc", "HMRC"), ("dvla", "DVLA"), ("dwp", "DWP"), ("gov.uk", "GOV.UK"),
        ("service canada", "Service Canada"), ("absher", "Absher"),
        ("tawakkalna", "Tawakkalna"), ("nhs", "NHS"),
        # --- Non-US exchanges / wallets ---
        ("bybit", "Bybit"), ("okx", "OKX"), ("kucoin", "KuCoin"),
        ("bitfinex", "Bitfinex"), ("trust wallet", "Trust Wallet"),
        ("phantom", "Phantom"), ("trezor", "Trezor"),
    ]
    # Word-boundary match, not substring: substring matching silently produced
    # false positives ("ups" inside "groups"/"signups") and would have made the
    # short international tokens above ("spl", "dpd", "anz") unusable.
    for keyword, display in BRAND_PATTERNS:
        if _re.search(r"(?<![a-z0-9])" + _re.escape(keyword) + r"(?![a-z0-9])", t):
            if display not in brands:
                brands.append(display)

    if brands:
        flags.append(f"impersonates a known brand: {', '.join(brands)}")

    # --- Parcel / delivery-fee lure (added 2026-08-19) ---
    # Mirrors the Telegram fix after a real miss reported by Arjen: an OCR'd
    # SPL (Saudi Post) "a handling fee is required to complete the delivery"
    # screenshot scored ZERO flags under every category above.
    DELIVERY_CONTEXT = [
        "shipment", "parcel", "package", "delivery", "courier", "tracking",
        "consignment", "customs", "shipping", "postal", "post office",
        "pickup point", "collection point", "regional facility",
    ]
    FEE_DEMAND = [
        "handling fee", "customs fee", "customs duty", "customs charge",
        "delivery fee", "shipping fee", "service fee", "clearance fee",
        "import fee", "import duty", "unpaid fee", "outstanding fee",
        "small fee", "fee is required", "fee to complete", "pay for fees",
        "pay the fee", "pay this fee", "amount due", "payment is required",
        "payment required", "complete the delivery", "complete your delivery",
        "redelivery", "re-delivery", "reschedule your delivery",
        "reschedule the delivery", "view payment details", "unpaid shipping",
        "incomplete address", "address is incomplete",
    ]
    # Any currency, not just dollars - the missed message was priced in SAR.
    CURRENCY_AMOUNT = _re.compile(
        r"(?:(?:sar|aed|qar|kwd|bhd|omr|jod|egp|usd|eur|gbp|cad|aud|nzd|chf|sek|nok"
        r"|dkk|pln|try|inr|pkr|bdt|lkr|ngn|kes|zar|ghs|mad|dzd|tnd|myr|sgd|thb|php"
        r"|idr|vnd|jpy|cny|krw|brl|mxn|ars|clp|cop)\s?\d|[$€£¥₹₦₺₩₪₱฿]\s?\d)",
        _re.IGNORECASE,
    )
    delivery_hits = [phrase for phrase in DELIVERY_CONTEXT if phrase in t]
    fee_hits = [phrase for phrase in FEE_DEMAND if phrase in t]
    fee_lure = bool(fee_hits or (delivery_hits and CURRENCY_AMOUNT.search(text)))
    if fee_lure:
        detail = fee_hits[0] if fee_hits else delivery_hits[0]
        flags.append(
            f"parcel/delivery fee lure ('{detail}') — a delivery notice that asks for "
            "a payment is the most-copied scam template in the world; real couriers collect "
            "customs or handling charges through their own app or at the door, never through "
            "a link in an unexpected message"
        )

    # --- Callback phone number (vishing escalation) ---
    phone_matches = _re.findall(
        r"\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}", text
    )
    if phone_matches:
        callback_numbers = phone_matches
        flags.append(
            f"contains a callback number ({', '.join(phone_matches)}) — "
            "legitimate companies never ask you to call a number in an unsolicited text"
        )

    # --- Account security pretense ---
    ACCOUNT_PRETENSE = [
        "new device", "unauthorized", "unusual activity", "suspicious login",
        "account suspended", "account locked", "account compromised",
        "security alert", "security notice", "verify your account",
        "confirm your identity", "your account has been", "access your account",
        "unauthorized login", "unrecognized device",
    ]
    for phrase in ACCOUNT_PRETENSE:
        if phrase in t:
            flags.append(f"uses account security pretense ('{phrase}')")
            break

    # --- Urgency / threat language ---
    URGENCY_PHRASES = [
        "immediately", "urgent", "act now", "within 24 hours", "right away",
        "as soon as possible", "limited time", "expires soon", "last chance",
        "failure to", "will be suspended", "will be terminated",
        "prevent unauthorized", "secure your account",
    ]
    urgency_hits = [p for p in URGENCY_PHRASES if p in t]
    if urgency_hits:
        flags.append(f"urgency/threat language: '{urgency_hits[0]}'")

    # --- Credential / personal info request ---
    CREDENTIAL_PHRASES = [
        "enter your pin", "confirm your pin", "social security",
        "credit card", "bank account", "routing number", "password",
        "login code", "verification code", "seed phrase", "private key",
    ]
    for phrase in CREDENTIAL_PHRASES:
        if phrase in t:
            flags.append(f"requests sensitive information ('{phrase}')")
            break

    # --- Reward / gift / prize bait ---
    REWARD_PHRASES = [
        "you have won", "congratulations", "selected", "prize", "gift card",
        "free", "claim your", "reward", "airdrop", "giveaway",
    ]
    for phrase in REWARD_PHRASES:
        if phrase in t:
            flags.append(f"reward/prize bait ('{phrase}')")
            break

    # --- Tech support / refund / renewal scam patterns ---
    TECH_SUPPORT_PHRASES = [
        "renewal amount", "auto-renew", "auto renewal", "subscription renewing",
        "order received", "order id", "order date", "subscription id",
        "call us", "call immediately", "call our", "helpline", "toll-free",
        "to cancel", "to stop", "cancel your subscription", "cancel this charge",
        "refund", "we have charged", "you have been charged", "charged to your account",
        "3 year", "2 year", "annual subscription", "yearly subscription",
    ]
    tech_hits = [p for p in TECH_SUPPORT_PHRASES if p in t]
    if tech_hits:
        flags.append(f"tech support/refund scam pattern: '{tech_hits[0]}'")

    # --- Personal/nostalgic bait (hijacked-contact or romance-scam lure) ---
    # Distinct from brand impersonation / account pretense — this targets a
    # stranger or hijacked contact posing as someone familiar, with a vague
    # "look at these" pretext leading to a link. Added 2026-07-22 after a
    # real example (spoofed display name + fresh-looking domain + "pics you
    # might remember" + link) scored zero flags under every prior category.
    BAIT_PHRASES = [
        "pics you might remember", "photos you might remember",
        "thought you'd want to see", "thought you would want to see",
        "check this out", "look what i found", "you might remember",
        "take a look at these", "remember this one", "remember these",
    ]
    bait_hits = [p for p in BAIT_PHRASES if p in t]
    if bait_hits:
        flags.append(
            f"personal/nostalgic bait phrase ('{bait_hits[0]}') paired with a link — "
            "a known pattern for hijacked-contact or romance-scam phishing, not just corporate impersonation"
        )

    # --- Sender display-name / email-domain mismatch (spoofed or hijacked sender) ---
    # Only fires when the OCR'd/pasted text includes a "From:" header, which
    # is the common case for a forwarded/screenshotted email. A personal-
    # looking display name (e.g. "J. Gibbs") paired with an unrelated domain
    # is the single strongest signal in the case that prompted this fix, and
    # was invisible to every keyword category above.
    sender_match = _re.search(
        r'from:\s*"?([^"<\n]{2,60}?)"?\s*<([^<>\s]+@[^<>\s]+)>',
        text, _re.IGNORECASE,
    )
    if sender_match:
        display_name = sender_match.group(1).strip().strip("'\"")
        sender_email = sender_match.group(2).strip().lower()
        sender_domain = sender_email.split("@")[-1] if "@" in sender_email else ""
        KNOWN_WEBMAIL = {
            "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com",
            "aol.com", "live.com", "msn.com", "me.com", "protonmail.com",
        }
        name_tokens = [tok.lower() for tok in _re.findall(r"[a-zA-Z]+", display_name) if len(tok) > 1]
        is_brand_name = any(b.lower() in display_name.lower() for _, b in BRAND_PATTERNS)
        name_in_domain = bool(name_tokens) and any(tok in sender_domain for tok in name_tokens)
        if (
            sender_domain
            and name_tokens
            and not is_brand_name
            and sender_domain not in KNOWN_WEBMAIL
            and not name_in_domain
        ):
            flags.append(
                f"sender display name (\"{display_name}\") does not match the actual "
                f"email address ({sender_email}) — a classic spoofed-sender or "
                "hijacked-account pattern, especially if you know a real person by that name"
            )

    # Severity rating
    n = len(flags)
    # A parcel/delivery fee demand is HIGH on its own: in an unsolicited
    # message it is essentially never legitimate.
    severity = "HIGH" if (n >= 3 or fee_lure) else "MEDIUM" if n >= 1 else "LOW"

    return {
        "flags": flags,
        "callback_numbers": callback_numbers,
        "brands": brands,
        "severity": severity,
    }


def _build_msgscan_response(source_text: str, forward_note: str = "") -> str:
    """
    Shared response builder for MSGSCAN/EMAILSCAN — used by both the
    text-paste and screenshot-OCR paths, which previously duplicated the
    same incomplete logic independently.

    forward_note is the provenance block from relayshield_forward_analysis,
    set when this text arrived as a WhatsApp forward. It is prepended in BOTH
    branches on purpose. The no-signals branch is where it matters most: on
    WhatsApp that branch is one message away from reading as "checked, and the
    sender is fine", when in fact no sender was ever visible to check.

    Added 2026-07-22: prior versions of both call sites ran only
    _analyze_sms_text() (keyword patterns) and never checked any URL found
    in the message — a real gap, since a message with no matching keyword
    but a fresh phishing link (the common case for a spoofed-sender "look
    at these pics" lure) scored zero flags and returned a false-reassuring
    "no automatic fraud signals detected." This now also runs every
    extracted URL through _heuristic_url_check() (RelayShield's own IOC
    corpus + Google Safe Browsing + domain-registration-age), the same
    multi-signal check already used by SCAN/ATTACH — not just plain GSB,
    since a same-day-registered throwaway domain is exactly the case GSB
    alone is slowest to catch.
    """
    fwd_block = f"{forward_note}\n\n———\n\n" if forward_note else ""

    analysis = _analyze_sms_text(source_text)
    flags = list(analysis["flags"])
    severity = analysis["severity"]
    callback_numbers = analysis["callback_numbers"]

    urls = extract_urls(source_text)
    flagged_url_reasons: list[tuple[str, list[str]]] = []
    clean_urls: list[str] = []
    for url in urls:
        try:
            result = _heuristic_url_check(url)
        except Exception as exc:
            logger.warning("MSGSCAN heuristic URL check failed url=%s: %s", url, exc)
            result = {"flagged": False, "reasons": []}
        if result["flagged"]:
            flagged_url_reasons.append((url, result["reasons"]))
        else:
            clean_urls.append(url)

    if flagged_url_reasons:
        severity = "HIGH"

    if not flags and not flagged_url_reasons:
        no_link_note = ""
        if clean_urls:
            no_link_note = (
                f"\nChecked {len(clean_urls)} link(s) in the message — none matched a known "
                "threat, but a clean result never guarantees safety; new phishing domains can "
                "take hours to appear in any threat database.\n"
            )
        return (
            f"{fwd_block}"
            "📧 *Message Analysis*\n\n"
            "✅ No automatic fraud signals detected in the message.\n"
            f"{no_link_note}\n"
            "This doesn't guarantee the message is safe — always verify unexpected "
            "requests by going directly to the company's official website. And no "
            "dollar signs doesn't mean it's genuine — a stranger building rapport "
            "fast, or a familiar name paired with a link, is a manipulation pattern too. "
            "If you don't know them, consider blocking."
        )

    icon = "🚨" if severity == "HIGH" else "⚠️"
    flag_lines = "\n".join(f"🚩 {f}" for f in flags) if flags else ""
    url_lines = "\n".join(
        f"🚩 link {url} — {'; '.join(reasons)}" for url, reasons in flagged_url_reasons
    )
    combined_lines = "\n".join(x for x in (flag_lines, url_lines) if x)
    total_signals = len(flags) + len(flagged_url_reasons)

    callback_warn = ""
    if callback_numbers:
        callback_warn = (
            f"\n*Do NOT call {', '.join(callback_numbers)}.* "
            "Look up the real company number on their official website independently.\n"
        )

    link_warn = ""
    if flagged_url_reasons:
        link_warn = "\n*Do NOT click any links in this message* — one or more were flagged above.\n"

    return (
        f"{fwd_block}"
        f"📧 *Message Analysis — {severity} RISK* {icon}\n\n"
        f"*{total_signals} fraud signal(s) detected:*\n{combined_lines}\n"
        f"{callback_warn}"
        f"{link_warn}\n"
        "*Recommended actions:*\n"
        "→ Do not call any number in this message\n"
        "→ Do not click any links in this message\n"
        "→ Verify independently at the company's official website — or, if it names a "
        "specific person, contact them directly through a channel you already trust\n"
        "→ Report to the FTC: reportfraud.ftc.gov\n"
        "→ Mark as spam and delete"
    )


def build_sms_analysis_response(
    forwarded_text: str,
    urls: list[str],
    gsb_result: dict,
) -> str:
    """
    Build the WhatsApp response for the SMS command.
    Four outcomes:
      1. No URLs — full text pattern analysis (smishing signals, callback numbers, brands)
      2. URLs found, all clean — low-risk guidance
      3. URLs found, threats detected — CRITICAL warning
      4. GSB error — guidance without verdict
    Always falls back gracefully if GSB errored.
    """
    immediate_steps = (
        "→ Do not click any links in the message\n"
        "→ Do not reply to the sender\n"
        "→ Block the sender on your phone\n"
        "→ Report to your carrier: forward the text to *7726* (SPAM) — "
        "works on AT&T, T-Mobile, and Verizon\n"
        "→ Report to the FTC: reportfraud.ftc.gov\n"
    )

    if not urls:
        analysis = _analyze_sms_text(forwarded_text)
        flags    = analysis["flags"]
        severity = analysis["severity"]
        brands   = analysis["brands"]
        numbers  = analysis["callback_numbers"]

        if severity == "LOW" or not flags:
            return (
                "📨 *Suspicious text received — no URLs detected.*\n\n"
                "No links or known smishing patterns were found. "
                "If the message asked you to call a number or share personal details, "
                "still treat it as a smishing attempt.\n\n"
                + immediate_steps
                + "\nReply *OTP* if you received a verification code, "
                "or *CALL* if you also received a suspicious call.\n\n"
                "— RelayShield"
            )

        icon   = "🚨" if severity == "HIGH" else "⚠️"
        label  = "HIGH CONFIDENCE SMISHING" if severity == "HIGH" else "SUSPICIOUS TEXT"
        flag_lines = "\n".join(f"🚩 {f}" for f in flags)

        callback_block = ""
        if numbers:
            callback_block = (
                f"\n*Do NOT call these numbers:*\n"
                + "\n".join(f"⛔ {n}" for n in numbers)
                + "\nIf you need to contact the real company, look up their number "
                "on their official website — never use a number from an unsolicited text.\n"
            )

        brand_block = ""
        if brands:
            brand_block = (
                f"\n*Impersonated brand(s):* {', '.join(brands)}\n"
                "Verify any account concern by logging in directly to the official app or website.\n"
            )

        return (
            f"{icon} *{label} DETECTED*\n\n"
            f"RelayShield analyzed the text and found *{len(flags)} social engineering signal(s):*\n\n"
            f"{flag_lines}\n"
            f"{brand_block}"
            f"{callback_block}\n"
            "*What to do:*\n"
            + immediate_steps
            + "\nReply *CALL* if you already called the number in this message.\n"
            "Reply *OTP* if you received a verification code from this sender.\n\n"
            "— RelayShield"
        )

    if gsb_result["error"]:
        # API failed — return guidance without a verdict rather than crash
        logger.warning("GSB analysis skipped due to error: %s", gsb_result["error"])
        return (
            "📨 *Suspicious text received.*\n\n"
            f"Found {len(urls)} link(s) — automated analysis temporarily unavailable. "
            "Treat the link(s) as unsafe until you can verify them.\n\n"
            + immediate_steps
            + "\nReply *OTP* if you received a verification code, "
            "or *CALL* if you also received a suspicious call.\n\n"
            "— RelayShield"
        )

    matches = gsb_result["matches"]
    flagged_urls = {m["threat"]["url"] for m in matches}

    if flagged_urls:
        url_list = "\n".join(f"⛔ {u}" for u in flagged_urls)
        return (
            "🚨 *MALICIOUS LINK DETECTED*\n\n"
            f"RelayShield flagged {len(flagged_urls)} of the "
            f"{len(urls)} link(s) in that text as a confirmed threat "
            "(malware, phishing, or social engineering):\n\n"
            f"{url_list}\n\n"
            "*Do NOT click these links under any circumstances.*\n\n"
            + immediate_steps
            + "\nIf you already clicked the link:\n"
            "→ Do not enter any information on the page that opened\n"
            "→ Close the browser tab immediately\n"
            "→ Reply *SWEEP* to check your email accounts for backdoors\n"
            "→ Reply *SESSIONS* to revoke active sessions on your accounts\n\n"
            "— RelayShield"
        )

    # URLs found, all clean
    url_list = "\n".join(f"✅ {u}" for u in urls)
    return (
        "📨 *Suspicious text analyzed — no known threats detected.*\n\n"
        f"RelayShield checked {len(urls)} link(s) and found no "
        "confirmed malware or phishing:\n\n"
        f"{url_list}\n\n"
        "⚠️ *A clean result does not guarantee the link is safe.* "
        "New phishing sites can take hours to appear in threat databases. "
        "If the text was unexpected or asked for personal information, "
        "treat it with caution regardless.\n\n"
        + immediate_steps
        + "\n— RelayShield"
    )


def build_email_analysis_response(
    urls: list[str],
    gsb_result: dict,
) -> str:
    """
    Build the WhatsApp response for the EMAIL command based on URL analysis results.
    Same three outcomes as build_sms_analysis_response() but with email-specific
    framing: attachment warning, phishing report steps, no SMS carrier reporting.
    """
    immediate_steps = (
        "→ Do not click any links in the email\n"
        "→ Do not open any attachments — even PDFs can execute malicious code when opened\n"
        "→ Do not reply to the sender\n"
        "→ Report as phishing in your email client:\n"
        "   Gmail: three-dot menu → *Report phishing*\n"
        "   Outlook: three-dot menu → *Report* → *Report phishing*\n"
        "→ Report to the FTC: reportfraud.ftc.gov\n"
    )

    if not urls:
        return (
            "📧 *Suspicious email received — no URLs detected in the text you sent.*\n\n"
            "No links were found to analyze. If the email contains an attachment, "
            "do not open it. To check an attachment safely:\n"
            "→ In Gmail: right-click the attachment → *Copy link address* → "
            "reply *ATTACH* followed by that link to scan it (no download needed)\n"
            "→ Do not download the file to open it — opening is when malware executes\n\n"
            + immediate_steps
            + "\nReply *SWEEP* to check your email accounts for backdoors, "
            "or *SESSIONS* if you clicked anything.\n\n"
            "— RelayShield"
        )

    if gsb_result["error"]:
        logger.warning("GSB analysis skipped due to error: %s", gsb_result["error"])
        return (
            "📧 *Suspicious email received.*\n\n"
            f"Found {len(urls)} link(s) — automated analysis temporarily unavailable. "
            "Treat all links and attachments as unsafe until verified.\n\n"
            + immediate_steps
            + "\nReply *SWEEP* to check your email accounts for backdoors.\n\n"
            "— RelayShield"
        )

    matches = gsb_result["matches"]
    flagged_urls = {m["threat"]["url"] for m in matches}

    if flagged_urls:
        url_list = "\n".join(f"⛔ {u}" for u in flagged_urls)
        return (
            "🚨 *MALICIOUS LINK DETECTED IN EMAIL*\n\n"
            f"RelayShield flagged {len(flagged_urls)} of the "
            f"{len(urls)} link(s) as a confirmed threat "
            "(malware, phishing, or social engineering):\n\n"
            f"{url_list}\n\n"
            "*Do NOT click these links or open any attachments in this email.*\n\n"
            + immediate_steps
            + "\nIf you already clicked a link or opened an attachment:\n"
            "→ Do not enter any information on any page that opened\n"
            "→ Close all browser tabs immediately\n"
            "→ Reply *SWEEP* to check your email accounts for backdoors\n"
            "→ Reply *SESSIONS* to revoke active sessions on your accounts\n\n"
            "— RelayShield"
        )

    url_list = "\n".join(f"✅ {u}" for u in urls)
    return (
        "📧 *Suspicious email analyzed — no known threats detected in links.*\n\n"
        f"RelayShield checked {len(urls)} link(s) and found no confirmed "
        "malware or phishing:\n\n"
        f"{url_list}\n\n"
        "⚠️ *A clean link result does not make the email safe.* "
        "New phishing sites can take hours to appear in threat databases. "
        "If the email was unexpected, came from an unfamiliar sender, or contains "
        "an attachment — treat it with caution regardless.\n\n"
        + immediate_steps
        + "\n— RelayShield"
    )


# ---------------------------------------------------------------------------
# VirusTotal scanning helpers
# ---------------------------------------------------------------------------

def _normalize_scan_url(raw: str) -> str | None:
    """Accepts a shortform domain (e.g. "evil.com") as well as a full URL —
    added 2026-07-16, users shouldn't have to type https:// themselves.
    Prepends https:// when no scheme is given. Returns None if the input
    doesn't look like a URL/domain at all (e.g. empty, or no dot)."""
    raw = raw.strip()
    if not raw:
        return None
    if raw.startswith(("http://", "https://")):
        return raw
    if "." not in raw or " " in raw:
        return None
    return f"https://{raw}"


def check_existing_vt_report(url: str, api_key: str) -> dict | None:
    """Fast existing-report lookup (GET /urls/{id}) — mirrors
    relayshield_telegram_webhook.py's check_url_sync. Added 2026-07-16:
    SCAN/ATTACH previously always did a fresh submit_url_to_vt +
    poll_vt_analysis, ignoring any report VT already had cached — for a
    URL VT has already scanned (the common case for anything actually
    circulating as a scam/malware link), a NEW analysis job can take
    longer than VT_URL_MAX_WAIT, timing out with stats=None even though
    a real, complete verdict already existed. Checking the existing
    report first (same fast GET Telegram already uses successfully)
    avoids that unnecessary wait. Returns the same stats dict shape as
    poll_vt_analysis (malicious/suspicious/harmless/undetected), or None
    if VT has no existing report (404) or the lookup failed."""
    url_id = base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")
    if not _vt_budget.charge("whatsapp", "report"):
        return None
    req = urllib.request.Request(
        f"{VT_BASE_URL}/urls/{url_id}",
        headers={"x-apikey": api_key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            attrs = json.loads(resp.read()).get("data", {}).get("attributes", {})
            return attrs.get("last_analysis_stats", {})
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            logger.warning("VT existing-report lookup HTTP %d for %s", exc.code, url)
        return None
    except Exception as exc:
        logger.warning("VT existing-report lookup failed for %s: %s", url, exc)
        return None


def submit_url_to_vt(url: str, api_key: str) -> str | None:
    """
    Submit a URL to VirusTotal for analysis.
    POST /urls with form-encoded url= parameter.
    Returns the analysis ID string, or None on failure.
    """
    if not _vt_budget.charge("whatsapp", "submit"):
        return None
    payload = urllib.parse.urlencode({"url": url}).encode("utf-8")
    req = urllib.request.Request(
        f"{VT_BASE_URL}/urls",
        data=payload,
        headers={
            "x-apikey": api_key,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            return data.get("data", {}).get("id")
    except Exception as exc:
        logger.error("VT URL submission failed for %s: %s", url, exc)
        return None


def download_twilio_media(media_url: str, account_sid: str, auth_token: str) -> bytes | None:
    """
    Download a Twilio media attachment using Basic auth.
    Returns raw bytes or None on failure.
    """
    credentials = base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode()
    req = urllib.request.Request(
        media_url,
        headers={"Authorization": f"Basic {credentials}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read()
    except Exception as exc:
        logger.error("Failed to download Twilio media from %s: %s", media_url, exc)
        return None


def run_textract_ocr(image_bytes: bytes) -> str | None:
    """
    Extract text from an image using AWS Rekognition DetectText.
    Returns all LINE detections joined as a single string, or None on failure.
    """
    try:
        client = boto3.client("rekognition")
        response = client.detect_text(Image={"Bytes": image_bytes})
        lines = [
            d["DetectedText"]
            for d in response.get("TextDetections", [])
            if d.get("Type") == "LINE"
        ]
        return " ".join(lines) if lines else None
    except Exception as exc:
        logger.error("Rekognition OCR failed: %s", exc)
        return None


def submit_file_to_vt(
    file_bytes: bytes,
    filename: str,
    content_type: str,
    api_key: str,
) -> str | None:
    """
    Submit a file binary to VirusTotal via multipart/form-data POST to /files.
    Returns the analysis ID string, or None on failure.
    """
    if not _vt_budget.charge("whatsapp", "submit-file"):
        return None
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n"
        "\r\n"
    ).encode() + file_bytes + f"\r\n--{boundary}--\r\n".encode()

    req = urllib.request.Request(
        f"{VT_BASE_URL}/files",
        data=body,
        headers={
            "x-apikey": api_key,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
            return data.get("data", {}).get("id")
    except Exception as exc:
        logger.error("VT file submission failed: %s", exc)
        return None


def poll_vt_analysis(analysis_id: str, api_key: str, max_wait: int = VT_URL_MAX_WAIT) -> dict | None:
    """
    Poll GET /analyses/{id} until status is 'completed' or max_wait exceeded.
    Returns the stats dict (malicious/suspicious/harmless/undetected keys) or None.
    """
    req = urllib.request.Request(
        f"{VT_BASE_URL}/analyses/{analysis_id}",
        headers={"x-apikey": api_key},
        method="GET",
    )
    waited = 0
    while waited <= max_wait:
        if not _vt_budget.charge("whatsapp", "poll"):
            return None
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
                attrs = data.get("data", {}).get("attributes", {})
                if attrs.get("status") == "completed":
                    return attrs.get("stats", {})
        except Exception as exc:
            logger.error("VT poll error for analysis %s: %s", analysis_id, exc)
            return None
        time.sleep(VT_POLL_INTERVAL)
        waited += VT_POLL_INTERVAL
    logger.warning("VT analysis %s did not complete within %ds.", analysis_id, max_wait)
    return None


def build_vt_verdict_response(stats: dict | None, target_label: str) -> str:
    """
    Build WhatsApp response from VirusTotal analysis stats.
    Four outcomes: malicious, suspicious, clean, or timed out / unavailable.
    target_label: short description e.g. "that URL" or "that file".
    """
    if stats is None:
        return (
            "🔍 *RelayShield scan — result not available.*\n\n"
            f"Analysis of {target_label} took longer than expected or could not complete. "
            "Treat it as potentially unsafe until verified.\n\n"
            "— RelayShield"
        )

    malicious  = stats.get("malicious", 0)
    suspicious = stats.get("suspicious", 0)
    harmless   = stats.get("harmless", 0)
    undetected = stats.get("undetected", 0)
    total      = malicious + suspicious + harmless + undetected

    if malicious > 0:
        return (
            f"🚨 *MALICIOUS — {malicious} of {total} security engines confirmed a threat*\n\n"
            f"RelayShield detected {target_label} as malicious "
            "(malware, phishing, or trojan).\n\n"
            "*If you have NOT opened the file:*\n"
            "→ Delete it immediately — do not open, forward, or share it\n"
            "→ Report the email or message it arrived in as phishing\n"
            "→ Block the sender\n\n"
            "*If you already opened it:*\n"
            "→ Disconnect from Wi-Fi immediately\n"
            "→ Run a free device scan: download *Malwarebytes* at malwarebytes.com\n"
            "→ Reply *SESSIONS* to revoke active account sessions before an attacker uses them\n"
            "→ Reply *SWEEP* to check your email for backdoors planted by the malware\n"
            "→ Call your bank's fraud line if any financial accounts were open at the time\n"
            "→ If this is a work device — notify your IT contact immediately\n\n"
            "— RelayShield"
        )

    if suspicious > 0:
        return (
            f"⚠️ *SUSPICIOUS — {suspicious} of {total} engines flagged as suspicious*\n\n"
            f"RelayShield detected low-confidence threat signals on {target_label}. "
            "This may be a false positive — treat it with caution.\n\n"
            "→ Do not open the file or enter any information on the page\n"
            "→ If this arrived in an unexpected email, report the email as phishing\n"
            "→ Reply *SWEEP* if you already interacted with it\n\n"
            "— RelayShield"
        )

    return (
        f"✅ *No threats detected — {harmless + undetected} of {total} "
        f"engines found {target_label} clean.*\n\n"
        "⚠️ A clean result does not guarantee safety. "
        "Zero-day threats and newly created malicious files may not yet appear "
        "in threat databases. If this arrived unexpectedly, treat it with caution regardless.\n\n"
        "— RelayShield"
    )


# ---------------------------------------------------------------------------
# Twilio signature verification
# ---------------------------------------------------------------------------

def verify_twilio_signature(
    auth_token: str,
    signature: str,
    url: str,
    params: dict,
) -> bool:
    """
    Verify the X-Twilio-Signature header.
    Twilio signs: URL + sorted POST params (key+value concatenated).
    """
    try:
        sorted_params = "".join(
            f"{k}{v}" for k, v in sorted(params.items())
        )
        signed_data = url + sorted_params
        expected = base64.b64encode(
            hmac.new(
                auth_token.encode("utf-8"),
                signed_data.encode("utf-8"),
                hashlib.sha1,
            ).digest()
        ).decode("utf-8")
        return hmac.compare_digest(expected, signature)
    except Exception as exc:
        logger.exception("Twilio signature verification error: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Phone number helpers
# ---------------------------------------------------------------------------

# --- Acquisition source on the WhatsApp front door -------------------------
#
# WHATSAPP HAS NO USERNAME NAMESPACE AND NO DEEP LINK PAYLOAD. Telegram gives
# us `t.me/<bot>?start=SRC_<key>` and hands the payload to the handler; the
# only equivalent WhatsApp offers is `wa.me/<number>?text=<prefilled message>`,
# which puts the token in the message BODY. So the token arrives as ordinary
# text that the user can see, edit or delete before sending, and the parser has
# to be tolerant of that rather than assume it survived.
#
# SAME `SRC_` PREFIX AND SAME LOG LINE AS THE TELEGRAM SIDE, deliberately. The
# funnel counts `acquisition source=` out of a log group; a second spelling
# would mean a second filter, and this repo has already paid for a filter
# written against what the code SHOULD log rather than what it does.
WA_SOURCE_RE = re.compile(r"^\s*SRC[_-]([A-Za-z0-9_-]{1,40})\b[.,!]?\s*", re.I)


def parse_wa_source(body: str) -> tuple[str, str]:
    """Return (source_key, body_without_the_token).

    THE TOKEN IS STRIPPED FROM THE BODY, and that is not tidiness. The prefill
    is the user's first message, so whatever is left after the token is what
    they actually typed -- and if the token were left in place every front-door
    arrival would have its first real instruction prefixed by a string our own
    command parsing has never seen. A front door that breaks the first command
    is worse than no front door.

    Accepts SRC- as well as SRC_ because some clients and some humans retype a
    prefill, and a hyphen is the likelier slip when every key we register is
    itself hyphenated (wa-blog, wa-miniapp). Cheap to accept, silent to miss.
    """
    if not body:
        return "", body
    m = WA_SOURCE_RE.match(body)
    if not m:
        return "", body
    return m.group(1).lower()[:32], body[m.end():].strip()


def normalise_phone(phone: str) -> str:
    """Strip whatsapp: prefix and normalise to E.164."""
    phone = phone.replace("whatsapp:", "").strip()
    cleaned = "".join(c for c in phone if c.isdigit() or c == "+")
    if not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    return cleaned


def to_whatsapp_number(phone: str) -> str:
    """Prefix E.164 number with whatsapp: for Twilio (idempotent)."""
    if phone.startswith("whatsapp:"):
        return phone
    return f"whatsapp:{phone}"


def is_valid_email(email: str) -> bool:
    """Basic email format validation."""
    pattern = r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email.strip()))


def is_valid_phone(phone: str) -> bool:
    """Validate E.164 phone number."""
    cleaned = "".join(c for c in phone if c.isdigit() or c == "+")
    return cleaned.startswith("+") and len(cleaned) >= 8


# ---------------------------------------------------------------------------
# KMS email encryption helpers
# ---------------------------------------------------------------------------

def hash_email(email: str) -> str:
    """SHA-256 of normalised email — deterministic, safe to use in DynamoDB filters."""
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def encrypt_email(email: str) -> str:
    """Encrypt a normalised email via KMS. Returns base64-encoded ciphertext."""
    response = kms_client.encrypt(
        KeyId=KMS_EMAIL_KEY_ALIAS,
        Plaintext=email.strip().lower().encode(),
    )
    return base64.b64encode(response["CiphertextBlob"]).decode()


def decrypt_email(ciphertext_b64: str) -> str:
    """Decrypt a KMS-encrypted email ciphertext (base64). Returns plaintext string."""
    response = kms_client.decrypt(
        CiphertextBlob=base64.b64decode(ciphertext_b64),
    )
    return response["Plaintext"].decode()


# ---------------------------------------------------------------------------
# KMS phone encryption helpers
# ---------------------------------------------------------------------------

def hash_phone(phone: str) -> str:
    """SHA-256 of normalised E.164 phone — deterministic GSI lookup key."""
    normalised = phone.strip().replace("whatsapp:", "")
    return hashlib.sha256(normalised.encode()).hexdigest()


def encrypt_phone(phone: str) -> str:
    """Encrypt normalised E.164 phone via KMS. Returns base64-encoded ciphertext."""
    normalised = phone.strip().replace("whatsapp:", "")
    response = kms_client.encrypt(
        KeyId=KMS_PHONE_KEY_ALIAS,
        Plaintext=normalised.encode(),
    )
    return base64.b64encode(response["CiphertextBlob"]).decode()


def decrypt_phone(ciphertext_b64: str) -> str:
    """Decrypt KMS-encrypted phone ciphertext (base64). Returns E.164 string."""
    response = kms_client.decrypt(
        CiphertextBlob=base64.b64decode(ciphertext_b64),
    )
    return response["Plaintext"].decode()


def get_user_whatsapp_number(user: dict) -> str:
    """
    Return the whatsapp:-prefixed number for outbound sends.
    Decrypts from KMS for new encrypted records.
    Falls back to legacy plaintext whatsapp_number for pre-migration records.
    """
    if "phone_encrypted" in user:
        return to_whatsapp_number(decrypt_phone(user["phone_encrypted"]))
    return user.get("whatsapp_number", "")


# ---------------------------------------------------------------------------
# DynamoDB helpers
# ---------------------------------------------------------------------------

def get_user_by_whatsapp(whatsapp_number: str) -> dict | None:
    """
    Look up a user record by their WhatsApp number.
    Primary path: GSI query on phone_hash (encrypted records).
    Fallback: full table scan on plaintext whatsapp_number (pre-migration records).
    """
    table = dynamodb.Table(USERS_TABLE)
    normalised = normalise_phone(whatsapp_number).replace("whatsapp:", "")
    ph = hash_phone(normalised)

    # Primary: GSI lookup — O(1), works for all encrypted records
    response = table.query(
        IndexName=PHONE_HASH_INDEX,
        KeyConditionExpression=Key("phone_hash").eq(ph),
    )
    items = response.get("Items", [])
    if items:
        return items[0]

    # Fallback: scan for legacy plaintext records (removed once migration complete)
    wa = to_whatsapp_number(normalise_phone(whatsapp_number))
    response = table.scan(
        FilterExpression=Attr("whatsapp_number").eq(wa),
    )
    items = response.get("Items", [])
    return items[0] if items else None


def update_user(user_id: str, updates: dict) -> None:
    """Apply a dict of attribute updates to a user record."""
    table = dynamodb.Table(USERS_TABLE)
    now = datetime.now(timezone.utc).isoformat()
    updates["updated_at"] = now

    expr_parts = []
    attr_names: dict = {}
    attr_values: dict = {}

    for i, (k, v) in enumerate(updates.items()):
        placeholder = f"#a{i}"
        value_key = f":v{i}"
        attr_names[placeholder] = k
        attr_values[value_key] = v
        expr_parts.append(f"{placeholder} = {value_key}")

    table.update_item(
        Key={"user_id": user_id},
        UpdateExpression="SET " + ", ".join(expr_parts),
        ExpressionAttributeNames=attr_names,
        ExpressionAttributeValues=attr_values,
    )


def add_monitored_email(user_id: str, email_address: str, attribution=None, user=None) -> str:
    """
    Add an email to relayshield_monitored_emails.
    The plaintext email address is never written to DynamoDB — only the
    KMS ciphertext (email_encrypted) and its SHA-256 hash (email_hash).
    Returns the new email_id.
    """
    email_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    normalised = email_address.strip().lower()
    table = dynamodb.Table(MONITORED_EMAILS_TABLE)
    item = {
        "email_id": email_id,
        "user_id": user_id,
        "email_encrypted": encrypt_email(normalised),
        "email_hash": hash_email(normalised),
        "created_at": now,
        "last_checked": None,
        "active": True,
    }
    if user is None and attribution is None:
        try:
            user = get_user_record_by_id(user_id)
        except Exception:
            user = None
    _me_attr = _monitored_email_attribution(user=user, attribution=attribution)
    if _me_attr:
        item["attribution"] = _me_attr
    table.put_item(Item=item)
    logger.info("Monitored email added — user_id=%s hash=%s", user_id, hash_email(normalised)[:8])
    return email_id


def count_monitored_emails(user_id: str) -> int:
    """Count active monitored emails for a user."""
    table = dynamodb.Table(MONITORED_EMAILS_TABLE)
    response = table.scan(
        FilterExpression=Attr("user_id").eq(user_id) & Attr("active").eq(True),
        Select="COUNT",
    )
    return response.get("Count", 0)


def email_already_monitored(user_id: str, email_address: str) -> bool:
    """
    Check if this email is already being monitored for this user.
    Uses the SHA-256 hash for the DynamoDB filter — KMS ciphertext is
    non-deterministic and cannot be used for equality comparisons.
    """
    table = dynamodb.Table(MONITORED_EMAILS_TABLE)
    eh = hash_email(email_address)
    response = table.scan(
        FilterExpression=(
            Attr("user_id").eq(user_id)
            & Attr("email_hash").eq(eh)
            & Attr("active").eq(True)
        ),
        Limit=1,
    )
    return len(response.get("Items", [])) > 0


# ---------------------------------------------------------------------------
# Domain monitoring helpers
# ---------------------------------------------------------------------------

def extract_business_domain(email: str) -> str | None:
    """
    Extract the domain portion from an email address.
    Returns None if the address is from a known free email provider,
    or if the email is malformed. Gmail addresses (and similar) are not
    business domains and should not be auto-registered for monitoring.
    """
    email = email.strip().lower()
    if "@" not in email:
        return None
    domain = email.split("@", 1)[1]
    if domain in FREE_EMAIL_PROVIDERS:
        return None
    return domain


def is_valid_domain(domain: str) -> bool:
    """Basic format validation for a domain string."""
    pattern = r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"
    return bool(re.match(pattern, domain)) and len(domain) <= 253


def load_domain_state(user: dict) -> dict:
    raw = user.get("domain_monitor_state", "")
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {}


def save_domain_state(user_id: str, state: dict) -> None:
    table = dynamodb.Table(USERS_TABLE)
    now   = datetime.now(timezone.utc).isoformat()
    table.update_item(
        Key={"user_id": user_id},
        UpdateExpression="SET domain_monitor_state = :s, updated_at = :t",
        ExpressionAttributeValues={":s": json.dumps(state), ":t": now},
    )


def auto_register_domain(user_id: str, email: str, tier: str) -> str | None:
    """
    If the email has a business domain and the user has no monitored domains yet,
    auto-register that domain. Returns the domain string, or None if skipped.
    Called during onboarding when the admin provides their first email.
    """
    if tier not in DOMAIN_TIERS:
        return None
    domain = extract_business_domain(email)
    if not domain:
        return None
    # Only auto-register if no domains exist yet (don't overwrite manual registrations)
    table    = dynamodb.Table(USERS_TABLE)
    response = table.get_item(Key={"user_id": user_id})
    user     = response.get("Item", {})
    if user.get("monitored_domains"):
        return None
    # Store as a list for DynamoDB
    table.update_item(
        Key={"user_id": user_id},
        UpdateExpression="SET monitored_domains = :d, updated_at = :t",
        ExpressionAttributeValues={
            ":d": [domain],
            ":t": datetime.now(timezone.utc).isoformat(),
        },
    )
    logger.info("Auto-registered domain=%s for user_id=%s tier=%s", domain, user_id, tier)
    return domain


def _doh_mx_fingerprint(domain: str) -> str | None:
    """Quick MX check via Cloudflare DoH. Returns sorted fingerprint string or None."""
    url = f"https://cloudflare-dns.com/dns-query?name={urllib.parse.quote(domain)}&type=MX"
    req = urllib.request.Request(url, headers={"Accept": "application/dns-json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data    = json.loads(resp.read())
            answers = [a["data"].strip().lower() for a in data.get("Answer", [])]
            return ",".join(sorted(answers)) if answers else ""
    except Exception as exc:
        logger.warning("DoH MX check failed for %s: %s", domain, exc)
        return None


def _rdap_days_until_expiry(domain: str) -> int | None:
    """RDAP expiry lookup. Returns days until expiry or None if unavailable."""
    url = f"https://rdap.org/domain/{urllib.parse.quote(domain)}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read())
        for event in data.get("events", []):
            if event.get("eventAction") == "expiration":
                expiry_str = event.get("eventDate", "")
                if expiry_str:
                    expiry_dt = datetime.fromisoformat(expiry_str.replace("Z", "+00:00"))
                    return (expiry_dt - datetime.now(timezone.utc)).days
    except Exception as exc:
        logger.warning("RDAP check failed for %s: %s", domain, exc)
    return None


def _dns_resolves(domain: str, dns_timeout: float = 2.5) -> bool:
    old = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(dns_timeout)
        socket.gethostbyname(domain)
        return True
    except (socket.gaierror, OSError):
        return False
    finally:
        socket.setdefaulttimeout(old)


def _quick_typosquat_check(domain: str, known: list[str], budget_seconds: float = 25.0) -> list[str]:
    """
    Lightweight inline typosquat check for on-demand DOMAIN SCAN.
    Generates permutations and DNS-resolves in parallel.
    Returns newly active lookalikes not in known list.
    """
    if "." not in domain:
        return []
    dot_pos = domain.rfind(".")
    name    = domain[:dot_pos]
    tld     = domain[dot_pos:]

    candidates: set[str] = set()
    # Character omission
    for i in range(len(name)):
        c = name[:i] + name[i + 1:]
        if c:
            candidates.add(c + tld)
    # Character repetition
    for i, ch in enumerate(name):
        candidates.add(name[:i] + ch + ch + name[i + 1:] + tld)
    # Transposition
    for i in range(len(name) - 1):
        t = list(name); t[i], t[i + 1] = t[i + 1], t[i]
        candidates.add("".join(t) + tld)
    # Common homoglyphs
    for i, ch in enumerate(name):
        if ch == "o":   candidates.add(name[:i] + "0" + name[i + 1:] + tld)
        elif ch == "l": candidates.add(name[:i] + "1" + name[i + 1:] + tld)
        elif ch == "i": candidates.add(name[:i] + "1" + name[i + 1:] + tld)
    # TLD swaps
    for alt in [".net", ".org", ".co", ".io", ".biz"]:
        if alt != tld:
            candidates.add(name + alt)
    # Phishing prefixes/suffixes
    for pfx in ["secure-", "login-", "my-"]:
        candidates.add(pfx + name + tld)
    for sfx in ["-secure", "-login", "-online"]:
        candidates.add(name + sfx + tld)
    # www-typo
    candidates.add("www" + domain)
    candidates.discard(domain)

    known_set  = set(known)
    to_check   = [d for d in candidates if d not in known_set]

    registered: list[str] = []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            fm = {ex.submit(_dns_resolves, d): d for d in to_check}
            for f in concurrent.futures.as_completed(fm, timeout=budget_seconds):
                d = fm[f]
                try:
                    if f.result():
                        registered.append(d)
                except Exception:
                    pass
    except concurrent.futures.TimeoutError:
        logger.warning("Quick typosquat DNS budget exceeded for domain=%s", domain)

    return sorted(registered)


def msg_domain_status(domains: list[str], domain_state: dict, tier: str) -> str:
    """Return the DOMAIN command status message."""
    limit = DOMAIN_LIMITS.get(tier, 1)
    if not domains:
        cmd = "DOMAIN REGISTER yourdomain.com"
        return (
            "🌐 *Domain Security Monitoring*\n\n"
            "No business domain registered.\n\n"
            f"Reply *{cmd}* to start monitoring your business domain.\n\n"
            f"Domain monitoring checks for:\n"
            "• Lookalike/typosquat domains used for phishing\n"
            "• Email configuration (MX) changes\n"
            "• Domain expiry risk\n\n"
            f"Your plan supports up to *{limit}* domain{'s' if limit > 1 else ''}.\n\n"
            "🛡️ RelayShield"
        )

    lines = []
    for d in domains:
        entry        = domain_state.get(d, {})
        last_scanned = entry.get("last_scanned")
        scan_label   = "Never scanned" if not last_scanned else (
            datetime.fromisoformat(last_scanned).strftime("%-d %b %Y") if last_scanned else "Unknown"
        )
        lookalikes   = entry.get("known_lookalikes") or []
        mx_set       = entry.get("mx_fingerprint") is not None
        expiry_alerted = entry.get("expiry_days_alerted")

        if lookalikes:
            names = ", ".join(f"`{lk}`" for lk in lookalikes[:5])
            more  = f" +{len(lookalikes) - 5} more" if len(lookalikes) > 5 else ""
            lookalike_line = f"⚠️ {len(lookalikes)} lookalike domain{'s' if len(lookalikes) != 1 else ''} on record: {names}{more}"
        else:
            lookalike_line = "✅ No lookalike domains detected"
        mx_line        = "✅ Email configuration baseline recorded" if mx_set else "⏳ Email configuration baseline pending (next scan)"
        expiry_line    = (
            f"⚠️ Expiry alert sent ({expiry_alerted}d threshold)" if expiry_alerted else "✅ No expiry warning"
        )
        lines.append(
            f"*{d}*\n"
            f"  Last scan: {scan_label}\n"
            f"  {lookalike_line}\n"
            f"  {mx_line}\n"
            f"  {expiry_line}"
        )

    domain_block = "\n\n".join(lines)
    usage        = f"{len(domains)} of {limit} domain{'s' if limit > 1 else ''} in use"
    return (
        f"🌐 *Domain Security Status* — {usage}\n\n"
        f"{domain_block}\n\n"
        f"Reply *DOMAIN SCAN* to run a fresh check now.\n"
        f"Reply *DOMAIN REGISTER domain.com* to add a domain.\n\n"
        "🛡️ RelayShield"
    )


def count_employees(admin_user_id: str) -> int:
    """Count active employee accounts linked to an admin."""
    table = dynamodb.Table(USERS_TABLE)
    response = table.scan(
        FilterExpression=(
            Attr("admin_user_id").eq(admin_user_id)
            & Attr("active").eq(True)
        ),
        Select="COUNT",
    )
    return response.get("Count", 0)


def create_employee_record(
    phone_number: str,
    admin_user_id: str,
    subscription_tier: str,
    employee_name: str = "",
) -> str:
    """
    Create an employee user record linked to the admin's account.
    Optionally stores employee_name if provided via ADD +1XXXXXXXXXX Name.
    Returns the new user_id.
    """
    user_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    table = dynamodb.Table(USERS_TABLE)
    item = {
        "user_id": user_id,
        "phone_encrypted": encrypt_phone(phone_number),
        "phone_hash": hash_phone(phone_number),
        "subscription_tier": subscription_tier,
        "admin_user_id": admin_user_id,
        "onboarding_state": STATE_EMP_EMAIL_1,
        "emails_added": 0,
        "password_manager_user": False,
        # CHANGED 2026-08-14. This used to be True, which meant an admin adding
        # an employee silently enrolled SOMEONE ELSE's phone number for carrier
        # SIM swap lookups. That contradicts our published Terms 1a ("You may
        # not enroll a number belonging to anyone else") and Privacy section 2
        # ("we never accept a number submitted by one person about another"),
        # and it is not covered by the carrier consent clause, which reads "YOU
        # authorize your wireless carrier" and therefore means the subscriber.
        #
        # The invariant now enforced across the whole service:
        #   sim_swap_monitoring == True MEANS this number's own owner consented.
        # Nothing else may set it. scan_sim_swap_users() needs no change because
        # a PENDING record simply does not match its filter.
        #
        # To enable monitoring for an employee, run the double opt-in in
        # relayshield_api.handle_sim_swap_enroll(enrollment_type="third_party")
        # and let the employee confirm on their own number.
        "sim_swap_monitoring": False,
        "consent_state": "PENDING",
        "active": True,
        "created_at": now,
        "updated_at": now,
    }
    if employee_name:
        item["employee_name"] = employee_name.strip()
    table.put_item(Item=item)
    logger.info(
        "Employee record created — user_id=%s admin=%s name=%r (phone encrypted)",
        user_id, admin_user_id, employee_name or "(none)",
    )
    return user_id


def get_employee_by_phone_and_admin(phone: str, admin_user_id: str) -> dict | None:
    """
    Find an active employee record by phone hash that belongs to this admin.
    Used by REMOVE command to verify ownership before deactivating.
    """
    table = dynamodb.Table(USERS_TABLE)
    ph = hash_phone(phone)
    response = table.query(
        IndexName=PHONE_HASH_INDEX,
        KeyConditionExpression=Key("phone_hash").eq(ph),
    )
    for item in response.get("Items", []):
        if item.get("admin_user_id") == admin_user_id and item.get("active", False):
            return item
    return None


def get_employees_for_admin(admin_user_id: str) -> list[dict]:
    """Return all active employee records linked to this admin."""
    table = dynamodb.Table(USERS_TABLE)
    response = table.scan(
        FilterExpression=(
            Attr("admin_user_id").eq(admin_user_id)
            & Attr("active").eq(True)
        ),
    )
    return response.get("Items", [])


def get_user_record_by_id(user_id: str) -> dict | None:
    """Fetch a user record directly by user_id."""
    table = dynamodb.Table(USERS_TABLE)
    resp  = table.get_item(Key={"user_id": user_id})
    return resp.get("Item")


def _wa_is_delegate(user: dict) -> bool:
    """True if this user has delegated admin access granted by their team admin."""
    admin_id = user.get("admin_user_id")
    if not admin_id:
        return False
    admin = get_user_record_by_id(admin_id)
    if not admin:
        return False
    return user.get("user_id", "") in admin.get("delegated_admin_ids", [])


def _wa_effective_admin_id(user: dict) -> str:
    """Return the user_id of the team admin for both admins and delegates."""
    return user["user_id"] if user.get("is_team_admin") else user.get("admin_user_id", "")


def deactivate_employee_emails(user_id: str) -> int:
    """
    Set active=False on all monitored emails for this employee.
    Called on REMOVE to stop monitoring deactivated team members.
    Returns count of emails deactivated.
    """
    table = dynamodb.Table(MONITORED_EMAILS_TABLE)
    response = table.scan(
        FilterExpression=Attr("user_id").eq(user_id) & Attr("active").eq(True),
    )
    items = response.get("Items", [])
    now = datetime.now(timezone.utc).isoformat()
    for item in items:
        table.update_item(
            Key={"email_id": item["email_id"]},
            UpdateExpression="SET active = :f, updated_at = :t",
            ExpressionAttributeValues={":f": False, ":t": now},
        )
    return len(items)


# ---------------------------------------------------------------------------
# Coordinated attack detection — signal recording and correlation
# ---------------------------------------------------------------------------

CORRELATION_WINDOW_HOURS = 72
CORRELATION_DEDUP_HOURS  = 48

ATTACK_CHAINS = [
    {
        "chain":    "smishing_to_sim_swap",
        "signals":  {"suspicious_sms", "sim_swap"},
        "severity": "CRITICAL",
        "label":    "Smishing → SIM Swap",
        "what": (
            "Attackers typically send a phishing link first to capture credentials, "
            "then swap or port your SIM to intercept 2FA codes. This is a known "
            "two-stage attack chain."
        ),
    },
    {
        "chain":    "breach_sim_swap",
        "signals":  {"breach_alert", "sim_swap"},
        "severity": "CRITICAL",
        "label":    "Credential Breach + SIM Swap",
        "what": (
            "Your credentials were found in a breach and your SIM was swapped or ported "
            "within the same attack window. Attackers may hold both your password and "
            "control of your phone number — all SMS 2FA is compromised."
        ),
    },
    {
        "chain":    "breach_otp_intercept",
        "signals":  {"breach_alert", "otp_warning"},
        "severity": "HIGH",
        "label":    "Credential Breach + OTP Interception",
        "what": (
            "Your credentials were recently found in a breach and you received an "
            "unexpected OTP. This pattern suggests an active account takeover attempt — "
            "an attacker may be logging into your accounts right now."
        ),
    },
    {
        "chain":    "domain_phishing_breach",
        "signals":  {"domain_lookalike", "breach_alert"},
        "severity": "CRITICAL",
        "label":    "Phishing Domain + Credential Breach",
        "what": (
            "A domain impersonating your business was registered while your credentials "
            "are actively exposed in a breach. Attackers stand up fake login pages on "
            "lookalike domains after obtaining credentials — your employees and customers "
            "may already be targeted with phishing emails from this domain."
        ),
    },
    {
        "chain":    "oauth_breach_plus_credentials",
        "signals":  {"oauth_app_breach", "breach_alert"},
        "severity": "HIGH",
        "label":    "OAuth App Breach + Credential Exposure",
        "what": (
            "A SaaS app you may use for OAuth single sign-on was breached at the same "
            "time your credentials are exposed. Attackers who hold both your password "
            "and a compromised OAuth token can bypass 2FA entirely. Revoke OAuth grants "
            "immediately and rotate passwords on all accounts connected to the breached app."
        ),
    },
    {
        "chain":    "oauth_breach_plus_sim_swap",
        "signals":  {"oauth_app_breach", "sim_swap"},
        "severity": "CRITICAL",
        "label":    "OAuth App Breach + SIM Swap",
        "what": (
            "A SIM swap was detected on your account in the same window as a breach of "
            "a major OAuth provider. If you use SMS-based 2FA on apps connected to that "
            "provider, both authentication factors are potentially in attacker hands. "
            "Revoke all OAuth grants, lock your SIM, and sign out of all active sessions."
        ),
    },
    # --- Crypto asset surface chains ---
    {
        "chain":    "sim_swap_wallet_flag",
        "signals":  {"sim_swap", "wallet_risk_flag"},
        "severity": "CRITICAL",
        "label":    "SIM Swap + Flagged Wallet Counterparty",
        "what": (
            "Your phone number is being hijacked at the same time your wallet received a "
            "transaction from an address flagged as malicious. This is the most common "
            "crypto theft chain: SIM swap to bypass exchange 2FA, then drain the wallet. "
            "Do not approve any pending transactions or sign anything until your SIM is locked."
        ),
    },
    {
        "chain":    "breach_wallet_flag",
        "signals":  {"breach_alert", "wallet_risk_flag"},
        "severity": "HIGH",
        "label":    "Credential Breach + Flagged Wallet Counterparty",
        "what": (
            "Your credentials were found in a breach while your wallet has a flagged "
            "transaction counterparty. Attackers who compromise exchange login credentials "
            "alongside wallet-adjacent malicious addresses may be coordinating a combined "
            "identity and asset drain. Change exchange passwords and revoke active sessions now."
        ),
    },
    {
        "chain":    "port_out_wallet_flag",
        "signals":  {"port_out", "wallet_risk_flag"},
        "severity": "CRITICAL",
        "label":    "Port-Out Fraud + Flagged Wallet Counterparty",
        "what": (
            "Your phone number has been ported to another carrier while your wallet has a "
            "flagged transaction counterparty. Port-out fraud gives attackers complete control "
            "of your SMS-based 2FA. Combined with a malicious wallet contact, this is an "
            "active coordinated crypto theft chain. Act immediately: call your carrier, "
            "freeze all exchange accounts, and do not sign any wallet transactions."
        ),
    },
]

_SESSIONS_INLINE = (
    "🔐 *Revoke sessions now — before changing passwords:*\n"
    "→ Google devices: myaccount.google.com/device-activity\n"
    "→ Google apps: myaccount.google.com/permissions\n"
    "→ Microsoft: account.microsoft.com/privacy/activity\n"
    "→ Facebook/Instagram: Settings → Security → Login Activity\n"
    "Sign out of every device and session you don't recognise."
)


def _fmt_delta(seconds: float) -> str:
    """Format elapsed seconds as 'Xh Ym ago'."""
    m = int(seconds // 60)
    h, m = divmod(m, 60)
    return f"{h}h {m}m ago" if h else f"{m}m ago"


PREDICTIVE_WARNINGS = {
    "breach_sim_swap": {
        "breach_alert": (
            "⚠️ *Heads up:* Credential breaches are frequently followed by SIM swap attempts "
            "within 72 hours. Attackers use stolen credentials to pass carrier identity checks.\n\n"
            "Contact your carrier now and request a *SIM lock / port freeze* on your account."
        ),
        "sim_swap": (
            "⚠️ *Heads up:* SIM swap activity has been detected on your line. Attackers who "
            "already hold breached credentials sometimes trigger a SIM swap to intercept your "
            "2FA codes and complete account takeovers.\n\n"
            "Check your email and banking apps for unauthorised login attempts immediately."
        ),
    },
    "smishing_to_sim_swap": {
        "suspicious_sms": (
            "⚠️ *Heads up:* Smishing campaigns are sometimes the first step in a SIM swap attack. "
            "Attackers harvest personal details from victims who click links, then use that "
            "information to impersonate you with your carrier.\n\n"
            "Do not click any links in unexpected texts, and consider placing a *SIM lock* on "
            "your account as a precaution."
        ),
        "sim_swap": (
            "⚠️ *Heads up:* A SIM swap attempt has been detected. If you recently received "
            "suspicious texts, the two events may be connected — attackers often use smishing "
            "to collect the personal details needed to pass carrier security checks.\n\n"
            "Report the suspicious text to your carrier immediately."
        ),
    },
    "breach_otp_intercept": {
        "breach_alert": (
            "⚠️ *Heads up:* After a credential breach, attackers sometimes trigger unexpected "
            "OTP codes to test which accounts they can access. If you receive any login codes "
            "you did not request, reply *OTP* immediately."
        ),
        "otp_warning": (
            "⚠️ *Heads up:* To trigger this OTP, someone already has your username and password "
            "for that account. They are now trying to get past your 2FA.\n\n"
            "→ Change the password for that account immediately — before they try again\n"
            "→ If you reuse that password elsewhere, change it on those accounts too — reply *REUSE* for a guided check\n"
            "→ Switch that account's 2FA from SMS codes to an authenticator app if possible"
        ),
    },
    "domain_phishing_breach": {
        "domain_lookalike": (
            "⚠️ *Heads up:* A lookalike domain has been registered near your business. "
            "Attackers who set up phishing domains often pair them with credential breach "
            "campaigns — your customers or employees may receive convincing phishing emails "
            "from this domain within the next 24–72 hours.\n\n"
            "Warn your team not to click unexpected login links."
        ),
        "breach_alert": (
            "⚠️ *Heads up:* A credential breach has been detected while a lookalike domain "
            "is active near your business. Attackers may direct breach victims to the fake "
            "domain to harvest additional credentials.\n\n"
            "Ensure all staff have changed passwords and enabled MFA."
        ),
    },
    "oauth_breach_plus_credentials": {
        "oauth_app_breach": (
            "⚠️ *Heads up:* A SaaS app used for OAuth login was just breached. Your credentials "
            "are also currently exposed. If you use this app for single sign-on, an attacker may "
            "be able to access your accounts without needing your password.\n\n"
            "Reply *SESSIONS* to revoke all active sessions now.\n"
            "Revoke OAuth grants: myaccount.google.com/permissions"
        ),
        "breach_alert": (
            "⚠️ *Heads up:* Your credentials are exposed in a breach. A major OAuth provider "
            "was recently breached in the same window. If you use OAuth/SSO to log in to apps, "
            "those sessions may be accessible to attackers without your password.\n\n"
            "Revoke OAuth grants on any breached app immediately. Reply *OAUTH* for steps."
        ),
    },
    "oauth_breach_plus_sim_swap": {
        "oauth_app_breach": (
            "⚠️ *Heads up:* A major OAuth provider was just breached. A SIM swap was also "
            "detected on your account recently. If you use SMS-based 2FA on apps connected to "
            "this provider, both your authentication factors may be compromised.\n\n"
            "Reply *PHONE* for SIM lock steps.\n"
            "Revoke OAuth grants: myaccount.google.com/permissions"
        ),
        "sim_swap": (
            "⚠️ *Heads up:* A SIM swap was detected on your line. A major OAuth provider was "
            "also recently breached. Together these create a high-risk window — attackers with "
            "your SIM can intercept 2FA codes for any OAuth-connected app.\n\n"
            "Lock your SIM immediately and reply *OAUTH* to audit all OAuth grants."
        ),
    },
    # --- Crypto asset surface predictive warnings ---
    "sim_swap_wallet_flag": {
        "sim_swap": (
            "⚠️ *Heads up:* SIM swap activity detected. If you hold crypto assets, this is "
            "the primary method attackers use to bypass exchange 2FA before draining wallets. "
            "Secure your carrier account immediately and review any pending wallet transactions."
        ),
        "wallet_risk_flag": (
            "⚠️ *Heads up:* A malicious address interacted with your wallet. SIM swap is "
            "the most common way attackers then access your exchange accounts to complete "
            "an asset drain. Reply *PHONE* to lock your SIM as a precaution."
        ),
    },
    "breach_wallet_flag": {
        "breach_alert": (
            "⚠️ *Heads up:* Your credentials are exposed in a breach. If those credentials "
            "include exchange logins, attackers may coordinate an exchange account takeover "
            "alongside any wallet-level activity. Change exchange passwords now."
        ),
        "wallet_risk_flag": (
            "⚠️ *Heads up:* A flagged address interacted with your wallet. If your exchange "
            "credentials are also exposed in any breach, this could be the start of a "
            "coordinated identity + asset attack. Reply *SWEEP* to check your breach exposure."
        ),
    },
    "port_out_wallet_flag": {
        "port_out": (
            "⚠️ *Heads up:* Port-out fraud detected on your number. This gives attackers "
            "full control of SMS 2FA on any exchange account linked to this phone number. "
            "Freeze all exchange accounts immediately and contact your new carrier to reverse the port."
        ),
        "wallet_risk_flag": (
            "⚠️ *Heads up:* A malicious address interacted with your wallet. Port-out fraud "
            "is sometimes used in the same attack window to bypass exchange 2FA. Check your "
            "carrier account for any unauthorised porting activity."
        ),
    },
}


def check_and_warn_predictive(
    user_id: str,
    new_signal_type: str,
    signals: list,
    to_number: str,
    account_sid: str,
    auth_token: str,
    from_number: str,
    max_warnings: int | None = None,
) -> None:
    signal_types = {s.get("type") for s in signals if isinstance(s, dict)}
    sent = 0
    for chain in ATTACK_CHAINS:
        if max_warnings is not None and sent >= max_warnings:
            break
        required = set(chain["signals"])
        if new_signal_type not in required:
            continue
        present = required & signal_types
        if len(present) != 1:
            continue
        warning = PREDICTIVE_WARNINGS.get(chain["chain"], {}).get(new_signal_type)
        if warning:
            send_whatsapp(to_number, warning, account_sid, auth_token, from_number)
            sent += 1


def record_signal(user_id: str, signal_type: str, metadata: dict | None = None) -> list:
    """
    Append a timestamped security signal to recent_signals on the user record.
    Prunes entries older than CORRELATION_WINDOW_HOURS in the same write.
    Returns the updated signal list.
    """
    table  = dynamodb.Table(USERS_TABLE)
    now    = datetime.now(timezone.utc)
    cutoff = (now - timedelta(hours=CORRELATION_WINDOW_HOURS)).isoformat()

    existing = table.get_item(Key={"user_id": user_id}).get("Item", {}).get("recent_signals", [])
    pruned   = [s for s in existing if isinstance(s, dict) and s.get("ts", "") > cutoff]
    pruned.append({"type": signal_type, "ts": now.isoformat(), "meta": metadata or {}})

    table.update_item(
        Key={"user_id": user_id},
        UpdateExpression="SET recent_signals = :s",
        ExpressionAttributeValues={":s": pruned},
    )
    logger.info("Signal recorded — user_id=%s type=%s", user_id, signal_type)
    return pruned


def _send_coordinated(
    to_number: str, body: str, account_sid: str, auth_token: str, from_number: str,
) -> bool:
    return send_whatsapp(to_number, body, account_sid, auth_token, from_number)


def _build_coordinated_alert(chain: dict, signals: list) -> str:
    now           = datetime.now(timezone.utc)
    chain_signals = chain["signals"]
    relevant      = sorted(
        [s for s in signals if isinstance(s, dict) and s.get("type") in chain_signals],
        key=lambda s: s.get("ts", ""),
    )

    lines = []
    for sig in relevant:
        try:
            ts  = datetime.fromisoformat(sig["ts"].replace("Z", "+00:00"))
            tsl = ts.strftime("%-d %b %H:%M UTC")
            age = _fmt_delta((now - ts).total_seconds())
        except Exception:
            tsl, age = "recently", ""
        label = sig["type"].replace("_", " ").title()
        lines.append(f"→ {label} — {tsl} ({age})" if age else f"→ {label} — {tsl}")

    # Inter-signal timeline for smishing_to_sim_swap
    timeline = ""
    if chain["chain"] == "smishing_to_sim_swap" and len(relevant) >= 2:
        try:
            t0     = datetime.fromisoformat(relevant[0]["ts"].replace("Z", "+00:00"))
            t1     = datetime.fromisoformat(relevant[1]["ts"].replace("Z", "+00:00"))
            gap_m  = int((t1 - t0).total_seconds() / 60)
            gap_h, gap_m = divmod(gap_m, 60)
            gap_str = f"{gap_h}h {gap_m}m" if gap_h else f"{gap_m}m"
            timeline = (
                f"\n*Attack timeline:* Smishing link sent {gap_str} before SIM swap "
                f"— confirming a two-stage attack sequence.\n"
            )
        except Exception:
            pass

    # Lookalike domains for domain_phishing_breach
    lookalike_block = ""
    if chain["chain"] == "domain_phishing_breach":
        for sig in relevant:
            if sig.get("type") == "domain_lookalike":
                lookalikes = sig.get("meta", {}).get("lookalikes", [])
                if lookalikes:
                    domain_lines = "\n".join(f"  • *{d}*" for d in lookalikes[:5])
                    lookalike_block = (
                        f"\n*Impersonating domain(s) detected:*\n{domain_lines}\n"
                        f"These domains may already be sending phishing emails "
                        f"to your employees and customers.\n"
                    )
                break

    # Attacker URLs for smishing_to_sim_swap
    url_block = ""
    if chain["chain"] == "smishing_to_sim_swap":
        for sig in relevant:
            if sig.get("type") == "suspicious_sms":
                urls = sig.get("meta", {}).get("urls", [])
                if urls:
                    url_lines = "\n".join(f"  • {u}" for u in urls[:5])
                    url_block = (
                        f"\n*Attacker link(s) from the phishing SMS:*\n{url_lines}\n"
                        f"Do not click these links.\n"
                    )
                break

    icon          = "🚨" if chain["severity"] == "CRITICAL" else "⚠️"
    signals_block = "\n".join(lines) if lines else "→ Multiple signals detected"

    if chain["severity"] == "CRITICAL":
        action_block = (
            f"*Act immediately — in this order:*\n"
            f"{_SESSIONS_INLINE}\n\n"
            f"2️⃣ Reply *SWEEP* — close email backdoors the attacker may have planted\n"
            f"3️⃣ Reply *PHONE* — lock your SIM against further swaps or ports\n"
            f"4️⃣ Do not enter any one-time codes you receive"
        )
    else:
        action_block = (
            f"*Act immediately — in this order:*\n"
            f"1️⃣ Reply *SESSIONS* — revoke all active sessions before changing passwords\n"
            f"2️⃣ Reply *SWEEP* — close email backdoors the attacker may have planted\n"
            f"3️⃣ Reply *PHONE* — lock your SIM against further swaps or ports\n"
            f"4️⃣ Do not enter any one-time codes you receive"
        )

    return (
        f"{icon} *{chain['severity']} — Coordinated Attack Detected*\n\n"
        f"RelayShield has identified a *{chain['label']}* attack pattern "
        f"targeting your identity.\n\n"
        f"*Signals detected:*\n{signals_block}\n"
        f"{timeline}"
        f"{lookalike_block}"
        f"{url_block}\n"
        f"*What this means:*\n{chain['what']}\n\n"
        f"{action_block}\n\n"
        f"Reply *RESOLVED* once you have completed the steps above to clear this alert.\n\n"
        f"🛡️ RelayShield — Coordinated Attack Detection"
    )


def check_and_fire_correlation(
    user_id: str,
    signals: list,
    to_number: str,
    account_sid: str,
    auth_token: str,
    from_number: str,
) -> bool:
    """
    Evaluate the current signal set against known attack chains.
    Sends a composite alert and stamps dedup timestamp if a chain is matched.
    Returns True if a composite alert was fired.
    """
    table        = dynamodb.Table(USERS_TABLE)
    signal_types = {s["type"] for s in signals if isinstance(s, dict)}

    for chain in ATTACK_CHAINS:
        if not chain["signals"].issubset(signal_types):
            continue

        last_ts = table.get_item(Key={"user_id": user_id}).get("Item", {}).get(
            "last_coordinated_alert_at", ""
        )
        if last_ts:
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(
                    last_ts.replace("Z", "+00:00")
                )).total_seconds()
                if age < CORRELATION_DEDUP_HOURS * 3600:
                    logger.info(
                        "Coordinated alert suppressed (dedup) — user_id=%s chain=%s",
                        user_id, chain["chain"],
                    )
                    continue
            except (ValueError, TypeError):
                pass

        sent = _send_coordinated(to_number, _build_coordinated_alert(chain, signals),
                                 account_sid, auth_token, from_number)
        if sent:
            table.update_item(
                Key={"user_id": user_id},
                UpdateExpression="SET last_coordinated_alert_at = :t",
                ExpressionAttributeValues={":t": datetime.now(timezone.utc).isoformat()},
            )
            logger.warning("COORDINATED ALERT SENT — user_id=%s chain=%s", user_id, chain["chain"])
        else:
            logger.error("Coordinated alert FAILED — user_id=%s chain=%s", user_id, chain["chain"])
        return sent

    return False


# ---------------------------------------------------------------------------
# Twilio WhatsApp sender
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# KEYLESS CHECK FOR A STRANGER. Added 2026-09-21.
# ---------------------------------------------------------------------------
#
# WHY IT EXISTS. Until now the `if not user` branch could only describe the
# product. A directory listing or a wa.me link that lands a stranger in a chat
# which cannot answer their question spends the arrival to deliver homework,
# and that is worse than not being listed: the listing is a standing shelf and
# the first impression is the only one.
#
# /v1/link-check and /v1/wallet-risk are KEYLESS by design -- no signup, no
# card, capped per source IP rather than billed -- so there was never a
# commercial reason for this branch to refuse. It was simply not wired.
#
# CLASSIFICATION IS DELIBERATELY MINIMAL AND THE SERVER DECIDES THE CHAIN.
# relayshield_api.py's _detect_chain_api re-detects it anyway, so a fourth copy
# of the chain patterns here would be a fourth thing to keep in step with the
# other three (relayshield_api.py, the JS widget, the Python widget) for no
# gain. All this needs to know is "URL-ish or address-ish", and a disagreement
# costs one rejected call rather than a wrong verdict.
#
# TWO RULES INHERITED FROM widget/relayshield_widget.py, AND NEITHER IS
# OPTIONAL:
#   1. IT NEVER RAISES. Every failure path returns a string. A stranger's first
#      message must not produce a stack trace and silence.
#   2. IT NEVER SAYS "SAFE". The ceiling on a clean answer is "nothing known
#      against it". An absence of evidence across three sources is not proof,
#      and a checker that says safe is training somebody to trust the one it
#      misses.
#
# KNOWN LIMIT, RECORDED RATHER THAN DISCOVERED LATER: the keyless cap is PER
# SOURCE IP, and every call from here leaves through the Lambda's egress
# address, so heavy use could throttle the whole WhatsApp front door against
# itself. That is the same NAT problem that decided relayshield_watchlist_
# monitor.py imports its handler instead of calling the public endpoint. The
# 429 is handled explicitly below rather than folded into a generic failure,
# so the log says which of the two happened; the fix, if it ever fires, is an
# internal API key from Secrets Manager rather than a retry.

_WA_URLISH = re.compile(
    r"^(?:https?://\S+"
    r"|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}(?:[/?#]\S*)?)$",
    re.I,
)
# Phone-number reputation front door (2026-09-30): a bare phone-looking number
# routes to the KEYLESS /v1/phone-reputation endpoint — corpus + attack-graph
# only, never Twilio. Grouped with the voice/phone family (CALL/PHONE/VISHING/
# SIM): the CALL flow prompts for the caller's number and it lands here.
_WA_PHONEISH = re.compile(r"^\+?[1-9][\d\s\-().]{6,20}$")
# One permissive pattern covering EVM, TON friendly and raw, Bitcoin, Solana
# and XRP. ronin: is stripped because every wallet regex rejects the prefix and
# the address behind it is ordinary EVM -- a rejected message that should have
# been a checked one.
_WA_ADDRESSISH = re.compile(
    r"^(?:ronin:)?(?:"
    r"0x[0-9a-fA-F]{40}"
    r"|[EUeu][Qq][A-Za-z0-9_-]{46}"
    r"|-?\d+:[0-9a-fA-F]{64}"
    r"|(?:bc1|[13])[a-zA-HJ-NP-Z0-9]{6,87}"
    r"|[1-9A-HJ-NP-Za-km-z]{32,44}"
    r"|r[1-9A-HJ-NP-Za-km-z]{24,34}"
    r")$"
)

KEYLESS_API_BASE = "https://api.relayshield.net"
KEYLESS_SOURCE = "wa-frontdoor"


def keyless_check(text: str) -> str:
    """A verdict for a stranger, or "" when there is nothing checkable.

    Never raises. Never says safe.
    """
    target = (text or "").strip()
    if not target or len(target) > 512:
        return ""
    ronin = re.match(r"^ronin:(0x[0-9a-fA-F]{40})$", target, re.I)
    if ronin:
        target = ronin.group(1)

    if _WA_URLISH.match(target):
        path, payload = "/v1/link-check", {"url": target}
        if not target.lower().startswith(("http://", "https://")):
            payload = {"url": "https://" + target}
    elif _WA_ADDRESSISH.match(target):
        path, payload = "/v1/wallet-risk", {"address": target}
    elif _WA_PHONEISH.match(target):
        # Phone reputation front door: keyless tier only (corpus + attack-graph,
        # never Twilio). Server re-validates strict E.164 and 4xx-rejects
        # anything that only looked phone-ish.
        path, payload = "/v1/phone-reputation", {"phone": target}
    else:
        return ""
    payload["source"] = KEYLESS_SOURCE

    try:
        req = urllib.request.Request(
            KEYLESS_API_BASE + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "User-Agent": "relayshield-wa/1.0"},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            # A real answer, not an outage, and it must not read as a clean
            # result. Named separately so the log distinguishes the daily cap
            # from an unreachable API.
            logger.warning("keyless check hit the per-IP cap path=%s", path)
            return ("We could not check that one right now, the free check is "
                    "busy. Treat it as *unchecked*, not as safe, and try again "
                    "shortly.")
        logger.warning("keyless check failed path=%s code=%s", path, exc.code)
        return ("We could not complete that check. Treat it as *unchecked*, "
                "not as safe.")
    except Exception as exc:
        logger.warning("keyless check failed path=%s error=%s", path, exc)
        return ("We could not complete that check. Treat it as *unchecked*, "
                "not as safe.")

    if not isinstance(body, dict) or not body.get("ok"):
        return ("We could not complete that check. Treat it as *unchecked*, "
                "not as safe.")

    data = body.get("data") or {}
    level = str(data.get("level") or data.get("risk_level") or "unknown").lower()
    if level == "clean":
        level = "low"
    reasons = data.get("reasons") or data.get("risk_flags") or []
    if not isinstance(reasons, list):
        reasons = []
    reasons = [str(r).replace("_", " ") for r in reasons][:4]

    heads = {
        "critical": "⛔ *Critical risk.* Do not proceed.",
        "high":     "⚠️ *High risk.* Do not proceed.",
        "medium":   "⚠️ *Treat with caution.*",
        "low":      "No known red flags.",
        "unknown":  "Nothing known against it.",
    }
    lines = [heads.get(level, heads["unknown"]), "", target]
    if reasons:
        lines.append("")
        lines.extend("• " + r for r in reasons)
    if level in ("low", "unknown"):
        lines += ["", "_An absence of flags is not proof of safety._"]
    if path == "/v1/phone-reputation":
        # Keyless/keyed distinction, stated plainly. No "safe" anywhere.
        lines += ["",
                  "_Free check: criminal-corpus and attack-graph evidence only — "
                  "no SIM-swap or line-type lookup. The full number check adds those._"]
    return "\n".join(lines)


def send_whatsapp(
    to_number: str,
    body: str,
    account_sid: str,
    auth_token: str,
    from_number: str,
) -> bool:
    """Send a WhatsApp message via Twilio REST API. Returns True on success."""
    url = TWILIO_MESSAGES_URL.format(account_sid=account_sid)
    credentials = base64.b64encode(
        f"{account_sid}:{auth_token}".encode()
    ).decode()

    payload = urllib.parse.urlencode({
        "From": to_whatsapp_number(from_number),
        "To": to_whatsapp_number(to_number),
        "Body": body,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read())
            logger.info(
                "WhatsApp sent to %s — SID: %s", to_number, result.get("sid")
            )
            return True
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        logger.error("Twilio HTTP %d to %s: %s", exc.code, to_number, error_body)
        return False
    except Exception as exc:
        logger.exception("Twilio send failed to %s: %s", to_number, exc)
        return False


def wa_menu_tier_key(is_business: bool, is_domain_tier: bool) -> str:
    if is_domain_tier:
        return "domain"
    if is_business:
        return "business"
    return "personal"


def send_wa_menu(
    to_number: str,
    tier_key: str,
    account_sid: str,
    auth_token: str,
    from_number: str,
    page: int = 1,
) -> bool:
    """Send page `page` (1-indexed) of the tappable list-picker command menu
    for the given tier ("personal" / "business" / "domain")."""
    pages = WA_MENU_PAGES[tier_key]
    content_sid = pages[min(page, len(pages)) - 1]

    url = TWILIO_MESSAGES_URL.format(account_sid=account_sid)
    credentials = base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode()

    payload = urllib.parse.urlencode({
        "From": to_whatsapp_number(from_number),
        "To": to_whatsapp_number(to_number),
        "ContentSid": content_sid,
        "ContentVariables": "{}",
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read())
            logger.info("WA menu sent to %s — SID: %s", to_number, result.get("sid"))
            return True
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        logger.error("Twilio menu HTTP %d to %s: %s", exc.code, to_number, error_body)
        return False
    except Exception as exc:
        logger.exception("Twilio menu send failed to %s: %s", to_number, exc)
        return False


# ---------------------------------------------------------------------------
# Response message builders
# ---------------------------------------------------------------------------

def msg_ask_for_more_emails(emails_added: int, email_limit: int) -> str:
    remaining = email_limit - emails_added
    return (
        f"✅ Got it. You have {remaining} email slot{'s' if remaining != 1 else ''} "
        f"remaining.\n\n"
        f"Send another email address to monitor, or reply *DONE* to continue."
    )


def msg_ask_password_manager() -> str:
    return (
        "One quick question to personalise your protection:\n\n"
        "Do you use a password manager like *Bitwarden*, *1Password*, *LastPass*, *Dashlane*, or *Proton Pass*?\n\n"
        "Reply *YES* or *NO*."
    )


def msg_onboarding_complete(email_limit: int, is_business: bool) -> str:
    business_note = (
        "\n\nTo add a team member, reply *ADD* followed by their phone number "
        "(e.g. *ADD +16175551234*). They'll receive their own onboarding message."
        if is_business else ""
    )
    return (
        "🛡️ *You're all set.*\n\n"
        "Your first breach scan runs within the hour. If I find anything, "
        "I'll alert you here with a severity score and walk you through exactly what to do.\n\n"
        "⚠️ *One thing to know before you go:*\n"
        "Attackers increasingly use WhatsApp to impersonate banks, carriers, and "
        "family members — often enabling disappearing messages to destroy evidence. "
        "Three rules that will protect you:\n"
        "→ RelayShield will never ask for an OTP, PIN, or password — ever\n"
        "→ Screenshot any WhatsApp message asking for money or a verification code "
        "before you do anything else\n"
        "→ If a message feels urgent, that urgency is the attack — slow down and verify "
        "through a separate channel\n\n"
        "Reply *VERIFY* to get your personal verification protocol (four rules to share "
        "with your family now), *WASCAM* if you receive a suspicious WhatsApp message, "
        "*OTP* if you receive an unexpected verification code, "
        f"or *HELP* any time to see all available commands.{business_note}"
    )


def msg_help(is_business: bool, is_employee: bool = False, is_domain_tier: bool = False, has_seats: bool = True) -> str:
    commands = (
        "*🛡️ RelayShield — Commands*\n\n"

        # The two no-command actions come FIRST, phrased as things you DO.
        # Founder direction 2026-09-01: a feature the user is never told about
        # does not exist. "from your contacts" is the load-bearing half — the
        # instinct is to forward only messages from strangers, but a hijacked
        # contact is where the victim's own judgement is weakest.
        # WhatsApp has no @handle to name, so the concrete instruction is the
        # gesture plus "this chat". Saying "forward me" without saying HOW is the
        # same defect the Telegram card had: it assumes the reader already knows.
        "*📨 Just send me anything that looks off* — paste it, forward it, or "
        "screenshot it. A text, a link, or a message from someone in your "
        "contacts. No command needed, and pasting is easiest: copy the message, "
        "paste it here, send. A hijacked account still shows up as your friend, "
        "so messages from people you know are worth checking too.\n"
        "_WhatsApp does not tell me who originally sent a forwarded message, so "
        "I analyse the text but can never check the sender._\n"
        "*📸 Paste a screenshot of a suspicious text* — send the picture with the "
        "caption *MSGSCAN*. Best for an SMS you cannot forward into WhatsApp.\n"
        "• *QUICKSTART* — Three things you can do right now\n\n"

        "*🔍 Identity Monitoring*\n"
        "• *BREACH* — Check emails for data breach exposure\n"
        "• *SIM* — Check SIM swap / carrier monitoring status\n"
        "• *INFOSTEALER* <email> — Malware log check\n\n"

        "*🔐 Breach Response*\n"
        "• *SWEEP* — Close email backdoors\n"
        "• *SESSIONS* — Revoke active sessions\n"
        "• *OAUTH* — Audit connected app access\n"
        "• *RESET* — Password reset guide\n"
        "• *REUSE* — Cross-account reuse check\n"
        "• *MANAGER* — Password manager setup\n"
        "• *RESOLVED* — Mark incident resolved\n\n"

        "*🚨 Threat Analysis*\n"
        "• *SMS* <text> — Analyse suspicious text\n"
        "• *EMAIL* <text> — Scan links in an email\n"
        "• *MSGSCAN* — Email & SMS fraud scan — paste text or send a screenshot\n"
        "• *SCAN* <url> — Scan a link for phishing\n"
        "• *ATTACH* — Send file attachment to scan\n"
        "• *OTP* — Unexpected verification code\n"
        "• *WASCAM* — Suspicious WA/call/browser scam\n"
        "• *CALL* — Suspicious phone call guidance\n"
        "• *VERIFY* — Verification protocol\n"
        + ("• *REPORT* — Report a missed scam after a scan\n" if community_reports.reports_enabled() else "")
        + "\n"

        "*📡 Phone Protection*\n"
        "• *PHONE* — SIM swap + smishing hardening\n"
        "• *VISHING* — Voice phishing guidance\n"

        "\n*⚙️ Account*\n"
        "• *PLAN* — View your license type and upgrade options\n"
    )

    if is_business and not is_employee and has_seats:
        commands += (
            "\n*🏢 Team*\n"
            "• *ADD +1XXXXXXXXXX Name* — Add member\n"
            "• *REMOVE +1XXXXXXXXXX* — Remove member\n"
            "• *STATUS* — Team security overview\n"
        )

    if is_domain_tier:
        commands += (
            "\n*🌐 Domain*\n"
            "• *DOMAIN* — Domain security status\n"
            "• *DOMAIN SCAN* — Run full domain scan\n"
        )
        if not is_employee:
            commands += (
                "• *DOMAIN REGISTER domain.com* — Add domain\n"
                "• *SETDOMAIN company.com* — Set team domain\n"
                "• *DELEGATE / REVOKE +1XXXXXXXXXX*\n"
            )

    commands += "\nReply any command to get started."
    return commands


def msg_oauth(is_business: bool = False, is_employee: bool = False) -> str:
    """
    OAUTH command — guided OAuth grant audit for Google and Microsoft.
    Tiered: Personal Shield gets individual guidance; Business Basic+ admins
    get additional team and Google Workspace admin steps.
    """
    base = (
        "🔐 *OAuth Security Audit — Connected Apps*\n\n"
        "Third-party apps with access to your Google or Microsoft account can be used "
        "to breach you even without your password. An attacker who compromises a connected "
        "app inherits its OAuth access to your account — no credentials needed.\n\n"
        "*Step 1 — Audit Google OAuth grants*\n"
        "→ Go to: myaccount.google.com/permissions\n"
        "→ Remove anything you don't recognise, no longer actively use, or that has "
        "broader access than it needs\n\n"
        "*Step 2 — Audit Microsoft OAuth grants*\n"
        "→ Go to: myapps.microsoft.com\n"
        "→ Same process — remove unrecognised or unnecessary apps\n\n"
        "*What to remove immediately:*\n"
        "→ AI tools and productivity apps you no longer use\n"
        "→ Any app requesting *Read all mail* or *Read all files* you don't actively rely on\n"
        "→ Developer tools, integrations, and bots with broad scopes\n"
        "→ Apps you haven't used in 6+ months\n\n"
        "*Rule:* If you don't recognise it or don't need it — revoke it now.\n\n"
        "Run this audit every 90 days. Reply *SWEEP* to also close email backdoors.\n\n"
        "🛡️ RelayShield"
    )

    if is_business and not is_employee:
        team_block = (
            "\n\n*For your team (admin):*\n"
            "→ Each team member should run this same audit on their work accounts\n"
            "→ Google Workspace admins: review org-wide OAuth grants at "
            "admin.google.com → Security → API controls → Manage third-party app access\n"
            "→ AI tools with broad OAuth access are the highest-risk grants — "
            "review these first\n"
            "→ Reply *STATUS* to see which team members have completed onboarding"
        )
        return base + team_block

    return base


def msg_sweep_part1() -> str:
    return (
        "🔍 *Email Security Sweep — 5 Steps*\n\n"
        "Attackers plant backdoors after a breach. They survive password resets.\n\n"
        "✅ *Steps 2, 4 and 5 work on any device — phone, tablet, or computer.*\n\n"
        "*Step 2 — Check recovery email and phone*\n"
        "Gmail: myaccount.google.com/security\n"
        "Yahoo: login.yahoo.com/account/security\n"
        "→ Remove any recovery contact you do not recognise.\n\n"
        "*Step 4 — Review connected apps*\n"
        "Gmail: myaccount.google.com/permissions\n"
        "Yahoo: login.yahoo.com/account/security → \"External connections\"\n"
        "→ Revoke anything unrecognised.\n\n"
        "*Step 5 — Check active sessions*\n"
        "Gmail: myaccount.google.com/device-activity\n"
        "Yahoo: login.yahoo.com/account/security → \"Recent activity\"\n"
        "→ Sign out of all unknown sessions.\n\n"
        "_(Steps 1 & 3 follow in the next message)_"
    )


def msg_sweep_part2() -> str:
    return (
        "📋 *Steps 1 & 3 — Forwarding Rules & Inbox Filters*\n\n"
        "💻 *On a computer:* Open mail.google.com in any browser — no extra steps needed.\n\n"
        "📱 *On a phone or tablet:* The Gmail app cannot access these settings. "
        "Use Chrome or Safari with desktop view enabled:\n"
        "🍎 *iOS Safari:* mail.google.com → tap aA → Request Desktop Website\n"
        "🍎 *iOS Chrome:* tap ••• → Request Desktop Site\n"
        "🤖 *Android Chrome:* tap ⋮ → Request Desktop Site\n\n"
        "*Step 1 — Forwarding rules*\n"
        "Attackers plant a forwarding address so every email is silently copied to them — it survives password resets.\n"
        "Gmail: Settings → See all settings → Forwarding and POP/IMAP\n"
        "Outlook: Settings → Mail → Forwarding\n"
        "Yahoo: Settings → Mailboxes → your address → Forwarding\n"
        "✅ Safe: no forwarding addresses listed.\n"
        "⚠️ If you see an address you didn't add: disable it → remove → Save.\n\n"
        "*Step 3 — Inbox filters*\n"
        "Silent rules can hide breach warnings and delete bank alerts.\n"
        "Gmail: Settings → See all settings → Filters and Blocked Addresses\n"
        "Outlook: Settings → Rules → delete unknown rules.\n"
        "→ Delete any filter you did not create.\n\n"
        "✅ *Sweep complete. All 5 checks done.*\n\n"
        "*Going forward — use a masked email alias*\n"
        "Your real address is a breach risk every time you share it. "
        "A masked alias forwards to your inbox — delete it if it leaks.\n"
        "→ *SimpleLogin* — free, open source (simplelogin.io)\n"
        "→ *Apple Hide My Email* — built into iCloud\n"
        "→ *Gmail* — youraddress+sitename@gmail.com as a workaround\n\n"
        "Reply *RESET* for a strong password guide.\n"
        "Reply *MANAGER* for a free Bitwarden setup guide."
    )


def msg_sweep_part3() -> str:
    """Retained for backward compatibility — no longer sent by default."""
    return ""


def msg_sweep() -> str:
    """Retained for any internal references — returns part 1 only. Use send_sweep() for full delivery."""
    return msg_sweep_part1()


def msg_reset() -> str:
    return (
        "🔑 *Strong Password Guide — reset after your sweep*\n\n"
        "Now that you have closed every inbox backdoor, reset your password for "
        "the breached service.\n\n"
        "*Rules for a strong password:*\n"
        "→ Minimum 16 characters\n"
        "→ Use a passphrase: 3 random words + a number + a symbol "
        "(e.g. *Coffee-Balloon-River7!*)\n"
        "→ Never reuse this password on any other service\n"
        "→ Never share it — not by SMS, not by call, not by email\n\n"
        "*Where to reset:*\n"
        "Go directly to the breached service's website — "
        "do not click a reset link in an email unless you requested it yourself.\n\n"
        "*After resetting:*\n"
        "→ Enable two-factor authentication (use an authenticator app, not SMS if possible)\n"
        "→ If you reused this password elsewhere, change it on those accounts too\n\n"
        "Reply *MANAGER* to set up Bitwarden — a free password manager that generates and "
        "remembers strong unique passwords for every service.\n\n"
        "Reply *HELP* to see all available commands."
    )


def msg_reuse_step(step_index: int, flagged: list[str] | None = None) -> str:
    """Return the cross-account reuse check for a given step index."""
    if step_index >= len(CROSS_ACCOUNT_SERVICES):
        flagged = flagged or []
        if not flagged:
            return (
                "✅ *Cross-account check complete.*\n\n"
                "No reused passwords flagged — good discipline.\n\n"
                "Reply *MANAGER* to set up Bitwarden so every account "
                "gets a unique password automatically."
            )
        flagged_list = "\n".join(f"→ {svc}" for svc in flagged)
        return (
            "⚠️ *Cross-account check complete.*\n\n"
            f"You flagged {len(flagged)} account(s) using the same password:\n\n"
            f"{flagged_list}\n\n"
            "*Change each of these now* — go directly to the service website, "
            "not via any email link. Use a unique password for each one.\n\n"
            "Reply *MANAGER* to set up Bitwarden — it generates and remembers "
            "strong unique passwords for every account so this never happens again."
        )
    service, risk = CROSS_ACCOUNT_SERVICES[step_index]
    return (
        f"*Account {step_index + 1} of {len(CROSS_ACCOUNT_SERVICES)}*\n\n"
        f"*{service}*\n"
        f"_{risk}_\n\n"
        f"Did you use the same password here as the breached account?\n"
        f"Reply *YES* to flag it for a change, or *NO* to continue."
    )


def msg_manager() -> str:
    return (
        "🔐 *Free Password Manager Setup — Bitwarden*\n\n"
        "Bitwarden is free, open-source, and independently audited. "
        "Here's how to get started in 5 minutes:\n\n"
        "*Step 1* — Go to bitwarden.com and create a free account\n"
        "*Step 2* — Choose a strong master password (use a passphrase: "
        "3 random words + a number)\n"
        "*Step 3* — Install the browser extension (Chrome/Firefox/Safari)\n"
        "*Step 4* — Install the mobile app (iOS or Android)\n"
        "*Step 5* — Enable biometric unlock (Face ID / fingerprint)\n"
        "*Step 6* — As you log into sites, let Bitwarden save each password\n"
        "*Step 7* — Enable the Bitwarden breach report "
        "(Tools → Breach Report in the web vault)\n\n"
        "💡 *Master password tip:* Write it on paper and store it somewhere "
        "physically safe — not in email.\n\n"
        "Reply *HELP* to see all available commands."
    )


def msg_phone_hardening_part1(subscription_tier: str) -> str:
    """Carrier hardening steps — part 1 of 2 (keeps under Twilio 1600-char limit)."""
    base = (
        "📱 *Phone Number Protection — Carrier Hardening Steps*\n\n"
        "Your phone number is a target for two attacks:\n"
        "→ *SIM swap* — attacker moves your number to their SIM, intercepting every SMS code\n"
        "→ *Smishing* — fraudulent texts gather your carrier PIN to enable a SIM swap\n\n"
        "⚠️ *Your carrier will never text or call asking for your PIN.*\n\n"
    )
    if subscription_tier in (TIER_SHIELD, TIER_PRO):
        carrier_steps = (
            "*AT&T*\n"
            "→ Enable Wireless Account Lock: att.com/accountlock\n"
            "→ Add a passcode to your account\n"
            "→ Review eSIM profiles: myAT&T app → Account → Device Management\n\n"
            "*T-Mobile*\n"
            "→ Enable SIM Protection: account.t-mobile.com → Profile → SIM Protection\n"
            "→ Set a PIN/passcode on your account\n"
            "→ Audit eSIM Profiles: T-Mobile app → Account → SIM & eSIM\n\n"
            "*Verizon*\n"
            "→ Enable Number Lock: verizon.com/myverizon → Account → Number Lock\n"
            "→ Set a PIN/passcode on your account\n"
            "→ Review eSIM: My Verizon app → Devices → Manage eSIM\n\n"
            "*All carriers*\n"
            "→ Never give out your account PIN on a call — carriers will never ask\n"
            "→ Set a unique carrier PIN not used anywhere else"
        )
    elif subscription_tier in (TIER_STARTER, TIER_STARTER_DOMAIN, TIER_BASIC):
        carrier_steps = (
            "*AT&T*\n"
            "→ Enable Wireless Account Lock: att.com/accountlock\n"
            "→ Add a passcode to your account\n\n"
            "*T-Mobile*\n"
            "→ Enable SIM Protection: account.t-mobile.com → Profile → SIM Protection\n"
            "→ Set a PIN/passcode on your account\n\n"
            "*Verizon*\n"
            "→ Enable Number Lock: verizon.com/myverizon → Account → Number Lock\n"
            "→ Set a PIN/passcode on your account\n\n"
            "*All carriers*\n"
            "→ Never give out your account PIN on a call — carriers will never ask\n"
            "→ Set a unique carrier PIN not used anywhere else\n\n"
            "💡 Business Shield includes eSIM profile audit guidance."
        )
    else:
        carrier_steps = (
            "• AT&T: att.com/accountlock — enable Wireless Account Lock\n"
            "• T-Mobile: account.t-mobile.com → Profile → SIM Protection\n"
            "• Verizon: verizon.com/myverizon → Number Lock\n\n"
            "→ Set a unique PIN on your carrier account\n"
            "→ Never share it — carriers will never call to ask for it\n\n"
            "💡 Business plans include full carrier walkthroughs and eSIM audit guidance."
        )
    return base + carrier_steps


def msg_phone_hardening_part2() -> str:
    """eSIM myth explainer — part 2 of 2."""
    return (
        "⚠️ *eSIM myth: \"eSIM protects against SIM swap\"*\n\n"
        "It doesn't. eSIM changes _how_ the attack happens — not whether it can.\n\n"
        "Physical SIM: attacker walks into a carrier store and social-engineers a rep.\n"
        "eSIM: attacker calls the carrier and does the same thing remotely — arguably easier.\n\n"
        "Some carriers have loosened eSIM verification to reduce friction. That helps attackers.\n\n"
        "eSIM prevents physical card theft — real but rare. SIM swap is almost always social "
        "engineering, and eSIM doesn't touch that.\n\n"
        "✅ *Same defences protect both physical SIM and eSIM:*\n"
        "carrier PIN + number lock + authenticator app 2FA.\n\n"
        "Reply *HELP* to see all commands."
    )


def msg_employee_welcome(admin_tier: str) -> str:
    email_limit = EMAIL_LIMITS.get(admin_tier, 2)
    return (
        "🛡️ *Welcome to RelayShield — your employer has added you for protection.*\n\n"
        "I'm an AI security assistant. I'll monitor your work credentials, "
        "alert you here if anything is found, and walk you through every fix.\n\n"
        f"To get started: what's your work email address? "
        f"You can add up to {email_limit} addresses."
    )


def msg_vishing_safe() -> str:
    return (
        "✅ *Good. You are prepared.*\n\n"
        "Keep these rules in mind for any unexpected call:\n"
        "→ Never confirm personal details to an inbound caller\n"
        "→ Never read an OTP code — no legitimate company asks for this\n"
        "→ Hang up and call back on the official number\n"
        "→ Urgency is the attack — slow down\n\n"
        "Reply *SWEEP* to run your Email Security Sweep, or *HELP* to see all commands."
    )


def msg_resolved() -> str:
    """
    RESOLVED command — user confirms they have completed remediation steps.
    Clears breach_alert signals from recent_signals to prevent re-triggering
    coordinated attack alerts for the same incident.
    """
    return (
        "✅ *Incident marked as resolved.*\n\n"
        "Your breach alert signals have been cleared. RelayShield will continue "
        "monitoring your accounts and will alert you if new threats are detected.\n\n"
        "*Stay protected:*\n"
        "→ Run *SWEEP* any time to re-check for email backdoors\n"
        "→ Run *REUSE* to verify no other accounts are at risk\n"
        "→ Run *OAUTH* to audit connected apps\n\n"
        "🛡️ RelayShield"
    )


def msg_verify() -> str:
    """
    VERIFY command — Personal Verification Protocol.
    Four rules to establish before an attack, not after.
    All tiers. Share with family.
    """
    return (
        "🔐 *Personal Verification Protocol — RelayShield*\n\n"
        "Set these four rules with your family *before* an attack — "
        "not after. Attackers are trained to bypass your instincts in the moment.\n\n"
        "*Rule 1 — Callback Rule*\n"
        "If anyone calls claiming to be your bank, carrier, or the IRS: hang up. "
        "Call the official number on the back of your card or their website. "
        "Never call back a number they give you.\n\n"
        "*Rule 2 — OTP Rule*\n"
        "No legitimate organisation will ever ask you to read an OTP back to them. "
        "If anyone asks — hang up immediately. You are being socially engineered.\n\n"
        "*Rule 3 — Family Safe Word*\n"
        "Choose a word only your family knows. If anyone calls claiming to be a "
        "family member in distress, they must say the word — or you hang up. "
        "Discuss and agree on this word with your family today.\n\n"
        "*Rule 4 — Wire Transfer Rule*\n"
        "No legitimate contact will ever ask you to redirect a wire transfer or "
        "change bank details by phone or email alone. Always verify by calling "
        "a known number directly — never one they provide.\n\n"
        "📲 *Forward this message to your family now* — these rules only work "
        "if everyone knows them before the call comes.\n\n"
        "Reply *CALL* if you received a suspicious call.\n"
        "Reply *WASCAM* if you received a suspicious WhatsApp message.\n\n"
        "🛡️ RelayShield"
    )


def msg_vishing() -> str:
    return (
        "📞 *Vishing — Voice Phishing Defence*\n\n"
        "Vishing is fraud conducted over the phone. The caller impersonates a trusted "
        "authority — a bank, government agency, carrier, tech company, or professional service. "
        "The goal is always the same: pressure you into acting before you think.\n\n"
        "*How to recognise an attack in progress:*\n"
        "• Unsolicited call, urgent or threatening — account suspended, overdue payment, "
        "action required within 24 hours\n"
        "• Caller already knows some of your details and uses them to build false trust\n"
        "• Request to read back a code you just received — the attacker triggered it\n"
        "• Pressure to stay on the line or keep the call confidential\n"
        "• Asked to pay by gift card, wire transfer, or cryptocurrency\n"
        "• Transferred to a 'supervisor' who increases the pressure\n\n"
        "*✅ Do:*\n"
        "→ Hang up and call back on the official number from the company's website\n"
        "→ Tell someone else about the call before taking any action\n"
        "→ Report: FTC reportfraud.ftc.gov / FCC fcc.gov/consumers\n\n"
        "*🚫 Don't:*\n"
        "→ Read back any OTP or verification code\n"
        "→ Allow remote access to your device\n"
        "→ Confirm personal details the caller seems to already know\n"
        "→ Act within any time limit they set — urgency is the weapon\n\n"
        "After a suspected call:\n"
        "→ Reply *CALL* — step-by-step recovery actions, then check the caller's number\n"
        "→ Reply *SWEEP* — check for inbox backdoors\n"
        "→ Reply *VERIFY* — set up your Callback Rule and Safe Word\n\n"
        "🛡️ RelayShield"
    )


def msg_vishing_call() -> str:
    return (
        "🚨 *If you believe you have received a vishing call — act now.*\n\n"
        "*Step 1 — Do not call them back on any number they gave you.*\n"
        "Look up the official number on the company's website independently.\n\n"
        "*Step 2 — Did you share any of these?*\n"
        "→ OTP or verification code → Contact the service immediately to lock your account\n"
        "→ Bank details → Call your bank's fraud line from the number on your card\n"
        "→ Account PIN or password → Change it now before doing anything else\n"
        "→ Remote access granted → Disconnect internet, contact your bank and carrier\n\n"
        "*Step 3 — Report the call*\n"
        "→ FTC (US): reportfraud.ftc.gov\n"
        "→ FCC (carrier impersonation): fcc.gov/consumers/guides/filing-informal-complaint\n"
        "→ Your carrier fraud line: AT&T 1-800-331-0500 / T-Mobile 1-877-778-2106 / Verizon 1-800-922-0204\n\n"
        "*Step 4 — Run your Email Security Sweep*\n"
        "Vishing often runs alongside inbox takeover. Reply *SWEEP* to check for backdoors now.\n\n"
        "*Step 5 — Check the caller's number*\n"
        "Reply with the phone number that called you (e.g. +15551234567) and I'll look it up "
        "in our criminal threat-intelligence corpus — marketplace posts, linked wallets and kits.\n\n"
        "— RelayShield"
    )


def msg_unexpected_otp_part1() -> str:
    """
    Part 1 of 2: Unexpected OTP — immediate actions (Steps 1–3).
    Kept under 1600 chars to comply with Twilio WhatsApp message limit.
    """
    return (
        "🚨 *Unexpected OTP — an account takeover attempt may be in progress.*\n\n"
        "An OTP you did not request means someone is actively trying to log in to one "
        "of your accounts using your credentials right now.\n\n"
        "*Step 1 — Do NOT share the OTP with anyone.*\n"
        "No legitimate company — not your bank, not your carrier, not any tech support — "
        "will ever call or text asking you to read back an OTP. "
        "If anyone contacts you asking for this code, that contact is the attack.\n\n"
        "*Step 2 — Identify which service sent the OTP.*\n"
        "The sender name or message content will indicate the service. "
        "Go directly to that service by typing the URL — do not click any link in the text.\n\n"
        "⚠️ *If the OTP is a WhatsApp verification code — act immediately.*\n"
        "A stolen WhatsApp OTP gives an attacker full control of your account. "
        "They can read your messages, impersonate you to every contact, take over your groups, "
        "and use your identity to steal OTPs from people you know.\n"
        "Do NOT share the code. Enable Two-Step Verification: "
        "WhatsApp Settings → Account → Two-Step Verification."
    )


def msg_unexpected_otp_part2() -> str:
    """
    Part 2 of 2: Unexpected OTP — lock down and sweep (Steps 3–4).
    Kept under 1600 chars to comply with Twilio WhatsApp message limit.
    """
    return (
        "*🔒 Lock the account immediately*\n"
        "→ Change your password for that account now\n"
        "→ Check for active sessions you don't recognise — reply *SESSIONS* for a guided walkthrough\n"
        "→ If it's your bank — call the fraud line on the back of your card\n"
        "→ If it's your mobile carrier — call them immediately; this may be a SIM swap attempt\n\n"
        "*📧 Run your Email Security Sweep*\n"
        "If an attacker has your credentials, they may also have inbox access. "
        "Reply *SWEEP* to check for forwarding rules and backdoors.\n\n"
        "Reply *CALL* if you also received a suspicious phone call alongside this OTP.\n\n"
        "— RelayShield"
    )


def msg_wascam_part1() -> str:
    """
    Part 1 of 2: Suspicious WhatsApp message — financial and carrier fraud vectors.
    Covers bank impersonation, carrier impersonation, and family/friend scams.
    Kept under 1600 chars to comply with Twilio WhatsApp message limit.
    """
    return (
        "🚨 *Suspicious WhatsApp message — fraud pattern detected.*\n\n"
        "Match your situation below and act immediately.\n\n"

        "*🏦 Bank or financial institution impersonation*\n"
        "Signs: urgent message about a frozen account, suspicious transaction, or payment needed. "
        "Asks you to click a link, call a number, or share a verification code.\n"
        "→ Do not click any link — your bank will never contact you this way\n"
        "→ Do not call any number provided in the message\n"
        "→ Call your bank directly using the number on the back of your card\n"
        "→ Forward any link to RelayShield for analysis — reply *SMS* followed by the link\n\n"

        "*📡 Mobile carrier impersonation*\n"
        "Signs: message claiming your account is suspended, a SIM change was requested, "
        "or you need to verify your identity to avoid service interruption.\n"
        "→ This is a SIM swap setup — do not respond or click any link\n"
        "→ Call your carrier directly from the number on your bill\n"
        "→ Ask them to confirm no changes were requested on your account\n"
        "→ Reply *PHONE* for carrier PIN hardening steps to block this attack\n\n"

        "*👨‍👩‍👦 Family or friend impersonation (Hi Mum / Hi Dad)*\n"
        "Signs: message from an unknown number claiming to be a family member — "
        "'I lost my phone, this is my new number, I need money urgently.'\n"
        "→ Do not send money — this is one of the fastest-growing WhatsApp scams\n"
        "→ Call the family member directly on their known number to verify\n"
        "→ The real person will not be offended that you checked\n"
        "→ Screenshot the message before it disappears\n\n"
        "(continued...)"
    )


def msg_wascam_part2() -> str:
    """
    Part 2 of 2: Suspicious WhatsApp message — disappearing messages, verification, reporting.
    Kept under 1600 chars to comply with Twilio WhatsApp message limit.
    """
    return (
        "*⏱ Disappearing messages + urgency*\n"
        "If the sender has enabled disappearing messages, it is almost always deliberate — "
        "they are destroying evidence.\n"
        "→ Screenshot everything immediately before it disappears\n"
        "→ Urgency is the weapon — any message demanding you act within minutes is an attack\n"
        "→ Slow down, verify through a separate channel, then act\n\n"

        "*✅ How to verify any suspicious WhatsApp message*\n"
        "→ Call the person or organisation directly using a number you already have — "
        "not one provided in the message\n"
        "→ Check the sender's number — legitimate banks and carriers do not use personal "
        "WhatsApp numbers\n"
        "→ If a verification code arrived alongside the message, reply *OTP* immediately\n\n"

        "*📋 Report the scam*\n"
        "→ Screenshot the conversation before it disappears\n"
        "→ Report to WhatsApp: open the chat → tap the contact name → Report\n"
        "→ Report to the FTC (US): reportfraud.ftc.gov\n\n"

        "— RelayShield"
    )


def msg_wascam_part3() -> str:
    """
    Part 3 of 3: Browser-based social engineering patterns.
    Covers fake CAPTCHAs (SMS charge fraud), fake browser security alerts, and ClickFix.
    Kept under 1600 chars to comply with Twilio WhatsApp message limit.
    """
    return (
        "*🌐 Browser scams — when a webpage tries to manipulate you*\n\n"
        "These attacks happen in your browser, not WhatsApp. "
        "The pattern is the same: manufactured urgency to make you act before you think.\n\n"

        "*📱 Fake CAPTCHA — SMS charge fraud*\n"
        "A webpage asks you to 'prove you're human' by sending a text message. "
        "Tapping the button opens your SMS app pre-filled with international numbers. "
        "Each 'confirmation step' sends another text — victims can be charged up to $30 "
        "in international SMS fees before the bill arrives weeks later.\n"
        "→ Legitimate CAPTCHAs never ask you to send a text message\n"
        "→ Close the page immediately\n\n"

        "*🖥️ Fake browser security alert*\n"
        "A full-screen pop-up claims your computer is infected and displays a phone number "
        "to call 'immediately'. The number connects to a scam call centre.\n"
        "→ Legitimate browsers and Microsoft never display phone numbers in security alerts\n"
        "→ Close the tab — if the page blocks closing, force-quit the browser\n\n"

        "*💻 ClickFix — paste-and-run attack*\n"
        "A page instructs you to open your terminal or Windows Run dialog and paste a "
        "command 'to fix a problem' or 'verify your identity'. The command installs malware.\n"
        "→ No legitimate website will ever ask you to run a command on your computer\n"
        "→ Close the page immediately and do not paste anything\n\n"

        "The rule across all three: *legitimate services never ask you to send a text, "
        "run a command, or call a number to prove you are human.*\n\n"
        "— RelayShield"
    )


def msg_sessions() -> str:
    """
    Guided active session revocation across Google, Microsoft, and social media.
    Triggered by SESSIONS command or when session token exposure detected in a breach.
    Critical ordering note: revoke BEFORE changing password so attacker is forced
    out immediately regardless of whether they already have the password.
    """
    return (
        "🔐 *Active Session Audit — revoke access before an attacker uses it*\n\n"
        "A stolen session token gives full account access — no password or 2FA needed. "
        "Complete all 4 steps in order.\n\n"
        "*Step 1 — Google: sign out unknown devices*\n"
        "→ myaccount.google.com/device-activity\n"
        "→ Sign out of every device you don't recognise\n\n"
        "*Step 2 — Google: revoke third-party app access*\n"
        "→ myaccount.google.com/permissions\n"
        "→ Remove any app you don't recognise or no longer use\n\n"
        "*Step 3 — Microsoft: sign out unknown sessions*\n"
        "→ account.microsoft.com/privacy/activity\n"
        "→ Sign out of all unknown sessions\n"
        "→ account.microsoft.com/permissions → remove unknown apps\n\n"
        "*Step 4 — Social media*\n"
        "Facebook: Settings → Security and Login → Where You're Logged In\n"
        "Instagram: Settings → Security → Login Activity\n"
        "→ Log out of all sessions you don't recognise\n\n"
        "⚠️ *Complete steps 1–3 BEFORE changing your password.*\n"
        "Revoking the session forces the attacker out immediately.\n"
        "Changing the password first does nothing if they already have your session token.\n\n"
        "✅ *Session audit complete.*\n\n"
        "Reply *SWEEP* to also check for email backdoors (forwarding rules, rogue recovery options).\n"
        "Reply *HELP* to see all available commands.\n\n"
        "— RelayShield"
    )


def msg_unknown_command() -> str:
    return (
        "I didn't recognise that.\n\n"
        "If you wanted a message checked, *paste the whole thing* and send it — "
        "no command needed. Or reply *HELP* to see everything I can do."
    )


# ---------------------------------------------------------------------------
# Onboarding handlers
# ---------------------------------------------------------------------------

def _escape_onboarding_to_active(user: dict, twilio_creds: tuple) -> None:
    """Advance a stuck onboarding account to ACTIVE so the next command routes normally."""
    account_sid, auth_token, from_number = twilio_creds
    to_number = get_user_whatsapp_number(user)
    update_user(user["user_id"], {"onboarding_state": STATE_ACTIVE})
    send_whatsapp(
        to_number,
        "✅ Setup complete. Reply *HELP* to see all available commands.",
        account_sid, auth_token, from_number,
    )


def handle_awaiting_email_1(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
) -> str:
    """First email address — validate, store, ask for more or move on."""
    account_sid, auth_token, from_number = twilio_creds
    user_id = user["user_id"]
    tier = user.get("subscription_tier", TIER_PERSONAL)
    email_limit = EMAIL_LIMITS.get(tier, 3)
    to_number = get_user_whatsapp_number(user)
    body = message_body.strip()
    email = body.lower()

    if body.upper() in ONBOARDING_ESCAPE_COMMANDS:
        _escape_onboarding_to_active(user, twilio_creds)
        return "escape_to_active"

    if not is_valid_email(email):
        reply = (
            "That doesn't look like a valid email address. "
            "Please send your email address (e.g. *name@example.com*)."
        )
        send_whatsapp(to_number, reply, account_sid, auth_token, from_number)
        return "invalid_email"

    add_monitored_email(user_id, email)

    # Auto-register business domain from first email for domain-monitoring tiers.
    # Free provider addresses (gmail.com etc.) are skipped automatically.
    if not bool(user.get("admin_user_id")):   # admin accounts only
        domain = auto_register_domain(user_id, email, tier)
        if domain:
            logger.info("Domain auto-registered at onboarding: domain=%s user_id=%s", domain, user_id)

    if email_limit == 1:
        # Edge case: move straight to password manager question
        update_user(user_id, {
            "onboarding_state": STATE_PASSWORD_MANAGER,
            "emails_added": 1,
        })
        send_whatsapp(to_number, msg_ask_password_manager(), account_sid, auth_token, from_number)
    else:
        update_user(user_id, {
            "onboarding_state": STATE_MORE_EMAILS,
            "emails_added": 1,
        })
        send_whatsapp(
            to_number,
            msg_ask_for_more_emails(1, email_limit),
            account_sid, auth_token, from_number,
        )
    return "email_1_added"


def handle_awaiting_more_emails(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
) -> str:
    """Subsequent emails or DONE command."""
    account_sid, auth_token, from_number = twilio_creds
    user_id = user["user_id"]
    tier = user.get("subscription_tier", TIER_PERSONAL)
    email_limit = EMAIL_LIMITS.get(tier, 3)
    emails_added = int(user.get("emails_added", 1))
    to_number = get_user_whatsapp_number(user)
    body = message_body.strip()

    if body.upper() == "DONE":
        update_user(user_id, {"onboarding_state": STATE_PASSWORD_MANAGER})
        send_whatsapp(to_number, msg_ask_password_manager(), account_sid, auth_token, from_number)
        return "done_collecting_emails"

    if body.upper() in ONBOARDING_ESCAPE_COMMANDS:
        _escape_onboarding_to_active(user, twilio_creds)
        return "escape_to_active"

    email = body.lower()
    if not is_valid_email(email):
        reply = (
            "That doesn't look like a valid email address.\n\n"
            "Send another email to monitor, or reply *DONE* to continue."
        )
        send_whatsapp(to_number, reply, account_sid, auth_token, from_number)
        return "invalid_email"

    if email_already_monitored(user_id, email):
        reply = (
            f"*{email}* is already being monitored.\n\n"
            "Send another email, or reply *DONE* to continue."
        )
        send_whatsapp(to_number, reply, account_sid, auth_token, from_number)
        return "duplicate_email"

    add_monitored_email(user_id, email)
    emails_added += 1

    if emails_added >= email_limit:
        # Tier limit reached — move to next stage automatically
        update_user(user_id, {
            "onboarding_state": STATE_PASSWORD_MANAGER,
            "emails_added": emails_added,
        })
        limit_msg = (
            f"✅ *{email}* added. You've reached your {email_limit}-email limit.\n\n"
        )
        send_whatsapp(
            to_number,
            limit_msg + msg_ask_password_manager(),
            account_sid, auth_token, from_number,
        )
    else:
        update_user(user_id, {"emails_added": emails_added})
        send_whatsapp(
            to_number,
            msg_ask_for_more_emails(emails_added, email_limit),
            account_sid, auth_token, from_number,
        )
    return f"email_{emails_added}_added"


def handle_awaiting_password_manager(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
) -> str:
    """YES/NO password manager question."""
    account_sid, auth_token, from_number = twilio_creds
    user_id = user["user_id"]
    tier = user.get("subscription_tier", TIER_PERSONAL)
    to_number = get_user_whatsapp_number(user)
    body = message_body.strip().upper()

    if body in ONBOARDING_ESCAPE_COMMANDS:
        _escape_onboarding_to_active(user, twilio_creds)
        return "escape_to_active"

    if body not in ("YES", "NO"):
        send_whatsapp(
            to_number,
            "Please reply *YES* or *NO* — do you use a password manager?",
            account_sid, auth_token, from_number,
        )
        return "invalid_response"

    pm_user = body == "YES"
    # Onboarding now ends at the SIM swap consent step rather than ACTIVE.
    # Added 2026-08-14: the Stripe checkout that creates these accounts captures
    # no consent of any kind, so this is the first and only point where the
    # person is actually asked. Until they answer, sim_swap_monitoring stays
    # False and no carrier lookup can happen for their number.
    update_user(user_id, {
        "onboarding_state": STATE_SIMSWAP_CONSENT,
        "password_manager_user": pm_user,
    })

    is_business = tier in BUSINESS_TIERS
    email_limit = EMAIL_LIMITS.get(tier, 3)
    completion_msg = msg_onboarding_complete(email_limit, is_business)

    if pm_user:
        completion_msg += (
            "\n\n💡 Since you use a password manager, I'll include a master password "
            "alert if your credentials ever appear in a breach."
        )

    send_whatsapp(to_number, completion_msg, account_sid, auth_token, from_number)
    send_whatsapp(to_number, msg_simswap_consent(), account_sid, auth_token, from_number)
    logger.info(
        "Onboarding complete, awaiting SIM swap consent — user_id=%s tier=%s pm_user=%s",
        user_id, tier, pm_user,
    )
    return "awaiting_simswap_consent"


def msg_simswap_consent() -> str:
    """The consent prompt. Carrier wording is quoted verbatim from the shared
    module so all four surfaces show identical text and it cannot drift."""
    return (
        "*One last thing: SIM swap monitoring*\n\n"
        "A SIM swap lets an attacker receive your SMS one-time passcodes, which is "
        "how most account takeovers start. We can watch this number for SIM and "
        "carrier changes and alert you.\n\n"
        "To do that we need your permission:\n\n"
        f"_{simswap_consent.CARRIER_CONSENT_TEXT}_\n\n"
        "Full terms: https://terms.relayshield.net\n\n"
        "Reply *YES* to turn it on, or *NO* to skip. You can change your mind "
        "any time by replying STOPSIM."
    )


def handle_awaiting_simswap_consent(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
) -> str:
    """YES/NO consent for SIM swap monitoring.

    The number enrolled is the one this WhatsApp message arrived FROM, which is
    the strongest consent provenance available: the person is replying from the
    handset whose carrier we would query. That is a self enrollment by any
    reasonable reading, and it is what the carrier clause means by "you".
    """
    account_sid, auth_token, from_number = twilio_creds
    user_id   = user["user_id"]
    to_number = get_user_whatsapp_number(user)
    body      = message_body.strip().upper()

    if body not in ("YES", "NO"):
        send_whatsapp(
            to_number,
            "Please reply *YES* to enable SIM swap monitoring, or *NO* to skip it.",
            account_sid, auth_token, from_number,
        )
        return "invalid_response"

    if body == "NO":
        update_user(user_id, {
            "onboarding_state":    STATE_ACTIVE,
            "sim_swap_monitoring": False,
            "consent_state":       "DECLINED",
        })
        send_whatsapp(
            to_number,
            "No problem, SIM swap monitoring is off. Everything else is active.\n\n"
            "Reply SIMSWAP at any time if you change your mind.",
            account_sid, auth_token, from_number,
        )
        return "simswap_declined"

    phone = simswap_consent.normalise_e164(to_number)
    try:
        # Consent belongs to the NUMBER, session state belongs to THIS record,
        # and they are not always the same row. Found 2026-08-14 during the
        # Twilio evidence capture: this used to pass onboarding_state through
        # enroll(), which applies attributes to whichever record the phone_hash
        # lookup returns. The founder's number is on two records, so the state
        # advanced on the enrolled one while his WhatsApp session stayed in
        # AWAITING_SIMSWAP_CONSENT and the next command fell through to the
        # YES/NO branch. Update the session record explicitly instead.
        simswap_consent.enroll(
            phone,
            enrollment_type="self",
            consent_source="whatsapp",
            consent_acknowledged=True,
        )
        update_user(user_id, {"onboarding_state": STATE_ACTIVE})
    except Exception as exc:
        logger.error("whatsapp simswap consent enrollment failed user=%s: %s", user_id, exc)
        update_user(user_id, {"onboarding_state": STATE_ACTIVE})
        # Never claim protection that was not switched on.
        send_whatsapp(
            to_number,
            "⚠️ We couldn't switch SIM swap monitoring on just now, and we won't tell "
            "you it's active when it isn't. Our team has been alerted. Everything else "
            "is working. Reply SIMSWAP to try again.",
            account_sid, auth_token, from_number,
        )
        return "simswap_enroll_failed"

    send_whatsapp(
        to_number,
        "✅ SIM swap monitoring is on for this number.\n\n"
        "We'll alert you if your SIM or carrier changes unexpectedly. "
        "Reply STOPSIM at any time to turn it off.",
        account_sid, auth_token, from_number,
    )
    logger.info("simswap consent granted — user_id=%s phone=%s",
                user_id, simswap_consent.redact(phone))
    return "simswap_enrolled"


# ---------------------------------------------------------------------------
# Employee onboarding handlers
# ---------------------------------------------------------------------------

def handle_employee_email_1(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
) -> str:
    """Employee first email collection."""
    account_sid, auth_token, from_number = twilio_creds
    user_id = user["user_id"]
    admin_user_id = user.get("admin_user_id", "")
    tier = user.get("subscription_tier", TIER_BASIC)
    email_limit = EMAIL_LIMITS.get(tier, 2)
    to_number = get_user_whatsapp_number(user)
    email = message_body.strip().lower()

    if not is_valid_email(email):
        send_whatsapp(
            to_number,
            "That doesn't look like a valid email. Please send your work email address.",
            account_sid, auth_token, from_number,
        )
        return "invalid_email"

    add_monitored_email(user_id, email)

    if email_limit == 1:
        update_user(user_id, {
            "onboarding_state": STATE_EMP_ACTIVE,
            "emails_added": 1,
        })
        send_whatsapp(
            to_number,
            "✅ You're all set. I'll alert you here if your credentials appear in a breach.",
            account_sid, auth_token, from_number,
        )
    else:
        update_user(user_id, {
            "onboarding_state": STATE_EMP_MORE_EMAILS,
            "emails_added": 1,
        })
        send_whatsapp(
            to_number,
            msg_ask_for_more_emails(1, email_limit),
            account_sid, auth_token, from_number,
        )
    return "employee_email_1_added"


def handle_employee_more_emails(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
) -> str:
    """Employee additional email or DONE."""
    account_sid, auth_token, from_number = twilio_creds
    user_id = user["user_id"]
    tier = user.get("subscription_tier", TIER_BASIC)
    email_limit = EMAIL_LIMITS.get(tier, 2)
    emails_added = int(user.get("emails_added", 1))
    to_number = get_user_whatsapp_number(user)
    body = message_body.strip()

    if body.upper() == "DONE":
        update_user(user_id, {"onboarding_state": STATE_EMP_ACTIVE})
        send_whatsapp(
            to_number,
            "✅ You're all set. I'll alert you here if your credentials appear in a breach.\n\n"
            "Reply *HELP* to see available commands.",
            account_sid, auth_token, from_number,
        )
        return "employee_done"

    email = body.lower()
    if not is_valid_email(email):
        send_whatsapp(
            to_number,
            "That doesn't look like a valid email. Send another or reply *DONE* to continue.",
            account_sid, auth_token, from_number,
        )
        return "invalid_email"

    if email_already_monitored(user_id, email):
        send_whatsapp(
            to_number,
            f"*{email}* is already being monitored. Send another or reply *DONE*.",
            account_sid, auth_token, from_number,
        )
        return "duplicate_email"

    add_monitored_email(user_id, email)
    emails_added += 1

    if emails_added >= email_limit:
        update_user(user_id, {
            "onboarding_state": STATE_EMP_ACTIVE,
            "emails_added": emails_added,
        })
        send_whatsapp(
            to_number,
            f"✅ *{email}* added. You've reached your {email_limit}-email limit. "
            "I'll alert you here if your credentials appear in a breach.\n\n"
            "Reply *HELP* to see available commands.",
            account_sid, auth_token, from_number,
        )
    else:
        update_user(user_id, {"emails_added": emails_added})
        send_whatsapp(
            to_number,
            msg_ask_for_more_emails(emails_added, email_limit),
            account_sid, auth_token, from_number,
        )
    return f"employee_email_{emails_added}_added"


# ---------------------------------------------------------------------------
# Active command handlers
# ---------------------------------------------------------------------------

# --- Community reports ("Report this") -------------------------------------
# Quarantined community reports for the WhatsApp bot. Reports land in the
# quarantine table only -- never in relayshield_intel_iocs -- and sit behind
# the COMMUNITY_REPORTS_ENABLED feature flag (default off).

WA_REPORT_HINT_TEXT = (
    "\n\n🚩 Think we missed a scam? Reply *REPORT* — it goes to a human "
    "review queue. Community reports are never added to our threat data "
    "automatically."
)


def _wa_remember_scan_for_report(user_id: str, indicator: str,
                                 indicator_type: str, verdict: str) -> None:
    """Stash the just-scanned indicator on the user record so REPORT knows
    what is being reported. No-op unless the feature flag is on. Never
    raises -- a reporting affordance must not break a scan reply."""
    if not community_reports.reports_enabled():
        return
    try:
        update_user(user_id, {"last_scan": {
            "indicator": indicator,
            "indicator_type": indicator_type,
            "verdict": verdict,
            "ts": datetime.now(timezone.utc).isoformat(),
        }})
    except Exception as exc:
        logger.warning("WA last_scan stash failed user_id=%s: %s", user_id, exc)


def _wa_provenance_suffix(target: str) -> str:
    """Corpus cross-correlation line for a WhatsApp scan verdict, e.g.::

        📊 Corpus cross-check: Seen in 3 criminal marketplaces · linked to
        2 wallets · kit family milk-dragon

    Best-effort: returns "" when the corpus knows nothing about the target
    (or the lookup fails). Tries the full URL, then falls back to the bare
    domain, since corpus rows key URLs by their complete ioc_value and
    domains separately.
    """
    target = (target or "").strip()
    if not target:
        return ""
    summary = None
    try:
        summary = _provenance.corpus_provenance_summary(target, "url").get("summary")
        if not summary:
            try:
                netloc = urllib.parse.urlparse(
                    target if "://" in target else "https://" + target
                ).netloc.lower().split("@")[-1].split(":")[0]
                if netloc.startswith("www."):
                    netloc = netloc[4:]
            except Exception:
                netloc = ""
            if netloc and netloc != target.strip().lower():
                summary = _provenance.corpus_provenance_summary(
                    netloc, "domain").get("summary")
    except Exception as exc:
        logger.warning("WA scan provenance lookup failed target=%s: %s",
                       target[:80], exc)
        return ""
    return ("\n\n📊 Corpus cross-check: " + summary) if summary else ""


def _wa_report_extras(indicator: str, indicator_type: str) -> str:
    """Labeled demand-side count for a scan verdict. Never verdict-affecting,
    never raises."""
    if not community_reports.reports_enabled():
        return ""
    try:
        count = community_reports.community_report_count(indicator, indicator_type)
        label = community_reports.demand_side_label(count)
    except Exception as exc:
        logger.warning("WA community report count failed: %s", exc)
        label = ""
    return label + WA_REPORT_HINT_TEXT


def handle_wa_report_command(user: dict, to_number: str, account_sid: str,
                             auth_token: str, from_number: str) -> str:
    """REPORT — file a quarantined community report for the user's last scan."""
    user_id = user["user_id"]
    if not community_reports.reports_enabled():
        send_whatsapp(to_number,
                      "Reporting isn't available right now.",
                      account_sid, auth_token, from_number)
        return "report_disabled"
    last = user.get("last_scan") or {}
    indicator = last.get("indicator")
    if not indicator:
        send_whatsapp(
            to_number,
            "There's nothing recent to report — run *SCAN* on a link or "
            "*MSGSCAN* on a suspicious message first, then reply *REPORT*.",
            account_sid, auth_token, from_number,
        )
        return "report_no_recent_scan"
    try:
        report = community_reports.submit_report(
            indicator,
            channel="wa",
            user_id=user_id,
            verdict_at_report=last.get("verdict", "unknown"),
            indicator_type=last.get("indicator_type"),
        )
        send_whatsapp(
            to_number,
            "🚩 *Report received.*\n\n"
            "It's queued for human review. Community reports are never added "
            "to our threat data automatically — thanks for flagging it.",
            account_sid, auth_token, from_number,
        )
        logger.info("WA community report filed pk=%s reporter=%.12s",
                    report["pk"], report["reporter_hash"])
        return "report_filed"
    except community_reports.RateLimited:
        send_whatsapp(
            to_number,
            "You've hit the daily report limit (10 per 24h). Try again tomorrow — "
            "and thanks for the vigilance.",
            account_sid, auth_token, from_number,
        )
        return "report_rate_limited"
    except community_reports.ReportRefused as exc:
        send_whatsapp(to_number, f"Couldn't file that report: {exc}",
                      account_sid, auth_token, from_number)
        return "report_refused"
    except Exception as exc:
        logger.warning("WA report command failed user_id=%s: %s", user_id, exc)
        send_whatsapp(to_number,
                      "Something went wrong filing the report — please try again.",
                      account_sid, auth_token, from_number)
        return "report_failed"


def handle_active_message(
    user: dict,
    message_body: str,
    twilio_creds: tuple,
    media_info: dict | None = None,
    forward_origin=None,
) -> str:
    """Route commands for fully onboarded users.

    forward_origin is a relayshield_forward_analysis.ForwardOrigin when Twilio
    flagged this inbound message as forwarded, else None. It carries no sender
    — WhatsApp does not provide one — so it is used for two things only: to
    treat a bare forward as a scan request, and to attach the provenance note
    that says so out loud.
    """
    account_sid, auth_token, from_number = twilio_creds
    user_id = user["user_id"]
    tier = user.get("subscription_tier", TIER_PERSONAL)
    to_number = get_user_whatsapp_number(user)
    is_business = tier in BUSINESS_TIERS
    is_employee = bool(user.get("admin_user_id"))
    body = message_body.strip().upper()
    media_info = media_info or {}
    num_media = int(media_info.get("num_media", 0))

    # Built once here so both the image path and the bare-forward path below
    # attach the same note. Never fatal: provenance is an enrichment, and the
    # content verdict is the part that says do not click.
    forward_note = ""
    if forward_origin is not None:
        try:
            forward_note = fwd.render_forward_note(
                fwd.analyze_forward(forward_origin), fwd.PLATFORM_WHATSAPP)
        except Exception as exc:
            logger.warning("Forward provenance failed user_id=%s: %s", user_id, exc)
            forward_note = ""

    # --- Pending Claude analysis delivery ---
    # If the breach monitor stored an analysis that couldn't be sent due to
    # Twilio 63016 (no active session at alert time), deliver it now.
    # The user's reply opens the session window. We return immediately after
    # delivery so command routing doesn't fire on the triggering message.
    # REMOVE is used instead of SET "" because DynamoDB may silently reject
    # empty string writes depending on the SDK version in the Lambda runtime.
    pending_analysis = user.get("pending_analysis", "")
    if pending_analysis:
        send_whatsapp(to_number, pending_analysis, account_sid, auth_token, from_number)
        _table = dynamodb.Table(USERS_TABLE)
        _table.update_item(
            Key={"user_id": user_id},
            UpdateExpression="REMOVE pending_analysis SET updated_at = :t",
            ExpressionAttributeValues={
                ":t": datetime.now(timezone.utc).isoformat()
            },
        )
        logger.info("Delivered pending Claude analysis to user_id=%s.", user_id)
        return "pending_analysis_delivered"

    # --- Resolve a pending argument reply ---
    # Tapping SCAN/ATTACH/SMS/EMAIL/MSGSCAN/INFOSTEALER from the list-picker menu
    # (or typing the bare word) sets pending_command and prompts for the argument.
    # This lets the very next message be just the URL/email/text, without the
    # user re-typing the command name. One-shot: always cleared after this
    # single message, whether or not it ends up being used as an argument.
    pending_command = user.get("pending_command", "")
    if pending_command:
        dynamodb.Table(USERS_TABLE).update_item(
            Key={"user_id": user_id},
            UpdateExpression="REMOVE pending_command",
        )
        first_token = body.split()[0] if body else ""
        if num_media == 0 and body and first_token not in ALL_COMMAND_KEYWORDS:
            message_body = f"{pending_command} {message_body.strip()}"
            body = message_body.strip().upper()
        elif num_media > 0 and pending_command in ("MSGSCAN", "EMAILSCAN") and not body:
            message_body = pending_command
            body = pending_command

    # --- MSGSCAN image — Textract OCR + fraud pattern analysis ---
    # Triggered when user sends a screenshot of a suspicious email or SMS with caption MSGSCAN.
    # Downloads the image, extracts text via AWS Textract, then runs it through
    # _build_msgscan_response() — pattern analysis AND URL checking (see that
    # function's docstring for why this changed 2026-07-22).
    if num_media > 0 and body in ("MSGSCAN", "EMAILSCAN"):
        media_url = media_info.get("media_url", "")
        media_content_type = media_info.get("media_content_type", "")
        if media_content_type.startswith("image/"):
            send_whatsapp(
                to_number,
                "🔍 *Scanning your message screenshot...* This may take a few seconds.",
                account_sid, auth_token, from_number,
            )
            file_bytes = download_twilio_media(media_url, account_sid, auth_token)
            extracted_text = run_textract_ocr(file_bytes) if file_bytes else None
            if extracted_text:
                response = _build_msgscan_response(extracted_text, forward_note=forward_note)
            else:
                response = (
                    "⚠️ *Could not read text from that image.*\n\n"
                    "Try taking a clearer screenshot, or paste the email text directly:\n"
                    "*MSGSCAN* <paste email or SMS text here>"
                )
            send_whatsapp(to_number, response, account_sid, auth_token, from_number)
            return "emailscan_image_complete"

    # --- WhatsApp file attachment — VirusTotal file scan ---
    # Triggered when user sends a file (PDF, zip, doc, image) directly via WhatsApp.
    # Twilio populates NumMedia + MediaUrl0 + MediaContentType0 in the POST body.
    # Lambda timeout must be 60 s to accommodate worst-case VT file analysis.
    if num_media > 0:
        media_url = media_info.get("media_url", "")
        media_content_type = media_info.get("media_content_type", "application/octet-stream")
        filename = VT_FILENAME_MAP.get(media_content_type, "attachment.bin")

        send_whatsapp(
            to_number,
            "📎 *RelayShield is scanning that file...* This may take up to 30 seconds.",
            account_sid, auth_token, from_number,
        )
        try:
            vt_api_key = get_vt_api_key()
            file_bytes = download_twilio_media(media_url, account_sid, auth_token)
            if file_bytes:
                analysis_id = submit_file_to_vt(file_bytes, filename, media_content_type, vt_api_key)
                stats = poll_vt_analysis(analysis_id, vt_api_key, max_wait=VT_FILE_MAX_WAIT) if analysis_id else None
            else:
                stats = None
        except Exception as exc:
            logger.error("VT file scan pipeline failed: %s", exc)
            stats = None

        verdict = build_vt_verdict_response(stats, "that file")
        send_whatsapp(to_number, verdict, account_sid, auth_token, from_number)
        logger.info(
            "VT file scan complete — content_type=%s stats=%s",
            media_content_type, stats,
        )
        return "vt_file_scanned"

    # --- QUICKSTART ---
    # Separate from HELP on purpose. HELP answers "what commands are there";
    # this answers "what do I do with the thing in my hand right now", and its
    # first line is the one action that needs no command at all. Without it the
    # forward handling below is a feature nobody is told about.
    if body == "QUICKSTART":
        send_whatsapp(
            to_number, fwd.quickstart_text(fwd.PLATFORM_WHATSAPP),
            account_sid, auth_token, from_number,
        )
        return "quickstart_sent"

    # --- Bare forwarded message → fraud analysis ---
    # Forwarding the message IS the request. Before this, a forwarded scam with
    # no command word hit the unknown-command reply at the bottom of this
    # function -- "I didn't recognise that command" in answer to the single
    # most common thing a worried person does.
    #
    # Ordered AFTER command dispatch would be wrong (the analysis would never
    # run); ordered before it without the keyword guard would also be wrong,
    # since someone forwarding the literal word "SWEEP" from a previous chat
    # should still get SWEEP. So: only when the body is not a command.
    #
    # This is the WhatsApp half of the asymmetry. There is no sender to check
    # here and never will be, so unlike Telegram this path analyses text only,
    # and the note prepended to it says exactly that.
    # A PASTED message counts too, not only a forwarded one. Founder direction
    # 2026-09-01, and it is the fix that makes this usable by a non-technical
    # user at all.
    #
    # Teaching someone to forward is teaching a gesture AND requiring RelayShield
    # to already be in their contacts, or "pick RelayShield" fails at the last
    # step. Copy-and-paste needs neither. Before this, a pasted scam text hit the
    # unknown-command reply at the bottom of this function -- "I didn't recognise
    # that command" in answer to someone pasting the thing that frightened them.
    #
    # Telegram has behaved this way since 810d9e0 via _looks_like_message. This
    # is that same rule, on the platform that needed it more.
    _looks_like_a_message = (
        len(message_body.strip()) >= 40
        or bool(re.search(r"https?://|\bwww\.", message_body, re.I))
    )
    if (message_body.strip()
            and body.split()[0] not in ALL_COMMAND_KEYWORDS
            and (forward_origin is not None or _looks_like_a_message)):
        send_whatsapp(
            to_number,
            "🔍 *Checking that forwarded message...* This may take a few seconds.",
            account_sid, auth_token, from_number,
        )
        send_whatsapp(
            to_number,
            _build_msgscan_response(message_body.strip(), forward_note=forward_note),
            account_sid, auth_token, from_number,
        )
        logger.info("Inbound message analysed user_id=%s forwarded=%s",
                    user_id, forward_origin is not None)
        return "forwarded_message_analysed" if forward_origin else "pasted_message_analysed"

    # --- SWEEP ---
    if body == "LINKEDDEVICES":
        msg = (
            "🔗 *Linked Device Audit*\n\n"
            "Attackers use fake QR codes to silently link their device to your messaging accounts — "
            "reading every message without you knowing.\n\n"
            "*TELEGRAM*\n"
            "Settings → Devices → remove unrecognised sessions\n"
            "→ Tap 'Terminate All Other Sessions' if unsure\n\n"
            "*WHATSAPP*\n"
            "Settings → Linked Devices → log out unfamiliar entries\n"
            "⚠️ WhatsApp sends NO alert when a new device links\n\n"
            "*SIGNAL*\n"
            "Settings → Account → Linked Devices\n"
            "→ Tap minus to unlink unrecognised devices\n\n"
            "*KEY RULE:* Never scan a QR code from a message link. "
            "Telegram, WhatsApp and Signal never send QR codes via message.\n\n"
            "If you found an unrecognised device — reply *BREACH* immediately.\n\n"
            "📢 t.me/RelayShield\n"
            "🛡️ RelayShield"
        )
        send_whatsapp(to_number, msg, account_sid, auth_token, from_number)
        return "linkeddevices_sent"

    if body == "SWEEP":
        send_whatsapp(to_number, msg_sweep_part1(), account_sid, auth_token, from_number)
        time.sleep(1)
        send_whatsapp(to_number, msg_sweep_part2(), account_sid, auth_token, from_number)
        return "sweep_sent"

    # --- RESET ---
    if body == "RESET":
        send_whatsapp(to_number, msg_reset(), account_sid, auth_token, from_number)
        return "reset_sent"

    # --- REUSE ---
    if body == "REUSE":
        reuse_step = int(user.get("reuse_step", 0))
        update_user(user_id, {"reuse_step": 1})
        send_whatsapp(
            to_number, msg_reuse_step(0), account_sid, auth_token, from_number
        )
        return "reuse_started"

    # --- REUSE YES/NO continuation ---
    if body in ("YES", "NO"):
        reuse_step = int(user.get("reuse_step", 0))
        if reuse_step > 0:
            # Load existing flagged list
            try:
                flagged = json.loads(user.get("reuse_flagged") or "[]")
            except (json.JSONDecodeError, TypeError):
                flagged = []

            # The step the user just answered is reuse_step - 1
            answered_index = reuse_step - 1
            if body == "YES" and answered_index < len(CROSS_ACCOUNT_SERVICES):
                flagged.append(CROSS_ACCOUNT_SERVICES[answered_index][0])

            next_step = reuse_step  # next step to display (0-based index)
            at_end = next_step >= len(CROSS_ACCOUNT_SERVICES)

            updates = {
                "reuse_step": 0 if at_end else next_step + 1,
                "reuse_flagged": json.dumps(flagged),
            }
            update_user(user_id, updates)
            send_whatsapp(
                to_number,
                msg_reuse_step(next_step, flagged),
                account_sid, auth_token, from_number,
            )
            return f"reuse_step_{next_step}_answered"

    # --- MANAGER ---
    if body == "MANAGER":
        send_whatsapp(to_number, msg_manager(), account_sid, auth_token, from_number)
        return "manager_sent"

    # --- PHONE ---
    if body == "PHONE":
        send_whatsapp(to_number, msg_phone_hardening_part1(tier), account_sid, auth_token, from_number)
        time.sleep(1)
        send_whatsapp(to_number, msg_phone_hardening_part2(), account_sid, auth_token, from_number)
        return "phone_hardening_sent"

    # --- SESSIONS (active session revocation walkthrough) ---
    if body == "SESSIONS":
        send_whatsapp(to_number, msg_sessions(), account_sid, auth_token, from_number)
        return "sessions_audit_sent"

    # --- OAUTH (OAuth grant audit — Google + Microsoft connected apps) ---
    if body == "OAUTH":
        send_whatsapp(
            to_number,
            msg_oauth(is_business=is_business, is_employee=is_employee),
            account_sid, auth_token, from_number,
        )
        return "oauth_audit_sent"

    # --- SAFE (vishing warning acknowledged) ---
    if body == "SAFE":
        send_whatsapp(to_number, msg_vishing_safe(), account_sid, auth_token, from_number)
        return "vishing_safe_ack"

    # --- VISHING (voice phishing education — proactive hardening) ---
    if body == "VISHING":
        send_whatsapp(to_number, msg_vishing(), account_sid, auth_token, from_number)
        return "vishing_guide_sent"

    # --- CALL (user received a suspicious call) ---
    # Grouped number check: bare CALL sends the vishing guide and arms a
    # one-shot pending_command, so the user's next message — the caller's
    # number — arrives as "CALL <number>" and is checked against the keyless
    # phone-reputation endpoint (corpus + attack-graph, never Twilio). No new
    # top-level command: this lives inside the existing voice/phone family.
    if body == "CALL" or body.startswith("CALL "):
        call_arg = body[4:].strip()
        if call_arg:
            verdict = keyless_check(call_arg)
            if not verdict:
                send_whatsapp(
                    to_number,
                    "That doesn't look like a phone number. Reply with the caller's "
                    "number in international format, e.g. +15551234567, and I'll check it.",
                    account_sid, auth_token, from_number,
                )
            else:
                send_whatsapp(to_number, verdict, account_sid, auth_token, from_number)
            return "caller_number_checked"
        send_whatsapp(to_number, msg_vishing_call(), account_sid, auth_token, from_number)
        update_user(user_id, {"pending_command": "CALL"})
        return "vishing_call_reported"

    # --- VERIFY (personal verification protocol — four rules to set before an attack) ---
    if body == "VERIFY":
        send_whatsapp(to_number, msg_verify(), account_sid, auth_token, from_number)
        return "verify_protocol_sent"

    # --- RESOLVED (user confirms remediation complete — clears breach signals) ---
    if body == "RESOLVED":
        try:
            table    = dynamodb.Table(USERS_TABLE)
            existing = table.get_item(Key={"user_id": user_id}).get("Item", {}).get("recent_signals", [])
            cleared  = [s for s in existing if isinstance(s, dict) and s.get("type") != "breach_alert"]
            table.update_item(
                Key={"user_id": user_id},
                UpdateExpression="SET recent_signals = :s",
                ExpressionAttributeValues={":s": cleared},
            )
            logger.info("Breach signals cleared — user_id=%s remaining_signals=%d", user_id, len(cleared))
        except Exception as exc:
            logger.exception("Failed to clear breach signals user_id=%s: %s", user_id, exc)
        send_whatsapp(to_number, msg_resolved(), account_sid, auth_token, from_number)
        return "incident_resolved"

    # --- OTP (user received an unexpected OTP they did not request) ---
    if body == "OTP":
        send_whatsapp(to_number, msg_unexpected_otp_part1(), account_sid, auth_token, from_number)
        time.sleep(1)
        send_whatsapp(to_number, msg_unexpected_otp_part2(), account_sid, auth_token, from_number)
        try:
            signals = record_signal(user_id, "otp_warning")
            check_and_warn_predictive(user_id, "otp_warning", signals, to_number, account_sid, auth_token, from_number)
            check_and_fire_correlation(user_id, signals, to_number, account_sid, auth_token, from_number)
        except Exception as exc:
            logger.exception("Coordinated attack check failed user_id=%s: %s", user_id, exc)
        return "unexpected_otp_reported"

    # --- WASCAM (user received a suspicious WhatsApp message) ---
    if body == "WASCAM":
        send_whatsapp(to_number, msg_wascam_part1(), account_sid, auth_token, from_number)
        time.sleep(1)
        send_whatsapp(to_number, msg_wascam_part2(), account_sid, auth_token, from_number)
        time.sleep(1)
        send_whatsapp(to_number, msg_wascam_part3(), account_sid, auth_token, from_number)
        return "wascam_reported"

    # --- SMS with no content — prompt user to include the message ---
    if body == "SMS":
        send_whatsapp(
            to_number,
            "📨 *To analyze a suspicious text, reply with SMS followed by the message.*\n\n"
            "Example: *SMS https://suspicious-link.com* or paste the full text of the message.\n\n"
            "RelayShield will check any links for malware and phishing.",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "SMS"})
        return "sms_prompt_sent"

    # --- SMS (user forwards a suspicious text for analysis) ---
    # Extracts URLs from the forwarded text, checks via Google Safe Browsing
    # API v4, and returns a verdict: malicious / clean / no URLs found.
    # Falls back to guidance-only response if GSB API is unavailable.
    if body.startswith("SMS "):
        forwarded_text = message_body.strip()[4:].strip()
        urls = extract_urls(forwarded_text)

        if urls:
            try:
                gsb_api_key = get_gsb_api_key()
                gsb_result = check_urls_safe_browsing(urls, gsb_api_key)
            except Exception as e:
                logger.error("Failed to retrieve GSB API key or run analysis: %s", e)
                gsb_result = {"matches": [], "error": str(e)}
        else:
            gsb_result = {"matches": [], "error": None}

        response_text = build_sms_analysis_response(forwarded_text, urls, gsb_result)
        send_whatsapp(to_number, response_text, account_sid, auth_token, from_number)
        logger.info(
            "SMS analysis complete — urls_found=%d threats=%d error=%s",
            len(urls),
            len(gsb_result.get("matches", [])),
            gsb_result.get("error"),
        )
        try:
            signals = record_signal(user_id, "suspicious_sms", {"urls_found": len(urls), "urls": urls[:5]})
            check_and_warn_predictive(user_id, "suspicious_sms", signals, to_number, account_sid, auth_token, from_number)
            check_and_fire_correlation(user_id, signals, to_number, account_sid, auth_token, from_number)
        except Exception as exc:
            logger.exception("Coordinated attack check failed user_id=%s: %s", user_id, exc)
        return "suspicious_sms_analyzed"

    # --- EMAIL with no content — prompt user to include the email body ---
    if body == "EMAIL":
        send_whatsapp(
            to_number,
            "📧 *To analyze a suspicious email, reply with EMAIL followed by the email body text.*\n\n"
            "Paste the text of the email (including any links). "
            "RelayShield will check all links for malware and phishing.\n\n"
            "Example: *EMAIL Your account has been suspended. Click here: https://example.com*\n\n"
            "⚠️ Do not open any attachments in the email before sending.",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "EMAIL"})
        return "email_prompt_sent"

    # --- EMAIL (user pastes suspicious email body for analysis) ---
    # Extracts URLs from the email body text, checks via Google Safe Browsing
    # API v4, returns email-specific verdict and remediation guidance.
    # Reuses the same URL extraction and GSB pipeline as the SMS command.
    if body.startswith("EMAIL "):
        email_text = message_body.strip()[6:].strip()
        urls = extract_urls(email_text)

        if urls:
            try:
                gsb_api_key = get_gsb_api_key()
                gsb_result = check_urls_safe_browsing(urls, gsb_api_key)
            except Exception as e:
                logger.error("Failed to retrieve GSB API key or run analysis: %s", e)
                gsb_result = {"matches": [], "error": str(e)}
        else:
            gsb_result = {"matches": [], "error": None}

        response_text = build_email_analysis_response(urls, gsb_result)
        send_whatsapp(to_number, response_text, account_sid, auth_token, from_number)
        logger.info(
            "EMAIL analysis complete — urls_found=%d threats=%d error=%s",
            len(urls),
            len(gsb_result.get("matches", [])),
            gsb_result.get("error"),
        )
        return "suspicious_email_analyzed"

    # --- Community reports ("Report this") — quarantined, dark unless
    # COMMUNITY_REPORTS_ENABLED is set. See relayshield_community_reports.py.
    if body == "REPORT":
        return handle_wa_report_command(user, to_number, account_sid,
                                       auth_token, from_number)

    # --- MSGSCAN — paste email/SMS body or send screenshot for fraud pattern analysis ---
    if body in ("MSGSCAN", "EMAILSCAN"):
        send_whatsapp(
            to_number,
            "🔍 *Email & SMS Fraud Scanner*\n\n"
            "*Option 1 — Screenshot:*\n"
            "Take a screenshot of the suspicious email or SMS, then send it as an "
            "attachment with *MSGSCAN* as the caption.\n\n"
            "*Option 2 — Paste text:*\n"
            "MSGSCAN Dear customer, your Geek Squad renewal of $649.99...\n\n"
            "I'll scan for brand impersonation, fake order IDs, callback numbers, "
            "urgency tactics, and refund/renewal scam patterns.",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "MSGSCAN"})
        return "msgscan_prompt_sent"

    if body.startswith("MSGSCAN ") or body.startswith("EMAILSCAN "):
        prefix_len = 8 if body.startswith("MSGSCAN ") else 10
        email_body_text = message_body.strip()[prefix_len:].strip()
        response = _build_msgscan_response(email_body_text)
        response += _wa_report_extras(email_body_text, "message")
        _wa_remember_scan_for_report(user_id, email_body_text, "message",
                                     "unknown")
        send_whatsapp(to_number, response, account_sid, auth_token, from_number)
        return "emailscan_complete"

    # --- ATTACH with no content — safe guidance + usage instructions ---
    # --- SCAN <url> — standalone URL scan ---
    if body == "SCAN":
        send_whatsapp(
            to_number,
            "🔍 *Link Scanner*\n\n"
            "Reply with the URL you want to check for malware or phishing — no need to type *SCAN* again.\n\n"
            "Example: *suspicious-link.com* or *google.com* — just the domain works, no *https://* needed.\n\n"
            "💡 *To scan a file attachment*, use *ATTACH* and send the file directly.",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "SCAN"})
        return "scan_prompt_sent"

    if body.startswith("SCAN "):
        scan_url = _normalize_scan_url(message_body.strip()[5:].strip())

        if not scan_url:
            send_whatsapp(
                to_number,
                "That doesn't look like a URL.\n\n"
                "Example: *SCAN suspicious-link.com* or *SCAN https://suspicious-link.com*",
                account_sid, auth_token, from_number,
            )
            return "scan_invalid_url"

        send_whatsapp(
            to_number,
            "🔍 *RelayShield is scanning that link...* This may take up to 30 seconds.",
            account_sid, auth_token, from_number,
        )

        try:
            vt_api_key = get_vt_api_key()
            stats = check_existing_vt_report(scan_url, vt_api_key)
            if stats is None:
                analysis_id = submit_url_to_vt(scan_url, vt_api_key)
                stats = poll_vt_analysis(analysis_id, vt_api_key, max_wait=VT_URL_MAX_WAIT) if analysis_id else None
        except Exception as exc:
            logger.error("VT URL scan failed for %s: %s", scan_url, exc)
            stats = None
        heuristics = _heuristic_url_check(scan_url)

        verdict = build_verdict_response(stats, heuristics, "that URL", scan_url)
        verdict += _wa_provenance_suffix(scan_url)
        verdict += _wa_report_extras(scan_url, "url")
        _wa_remember_scan_for_report(user_id, scan_url, "url", "unknown")
        send_whatsapp(to_number, verdict, account_sid, auth_token, from_number)
        logger.info("VT URL scan complete — url=%s stats=%s heuristics=%s", scan_url, stats, heuristics)
        return "vt_url_scanned"

    if body == "ATTACH":
        send_whatsapp(
            to_number,
            "📎 *File Scanner*\n\n"
            "Send the suspicious file directly as a WhatsApp attachment and RelayShield will scan it for malware.\n\n"
            "💡 *To scan a link instead*, just reply with the URL — e.g. *suspicious-link.com* or *google.com*.",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "ATTACH"})
        return "attach_prompt_sent"

    # --- ATTACH <url> — VirusTotal URL scan ---
    # User pastes a direct link to a file or a suspicious URL.
    # Synchronous with VT_URL_MAX_WAIT polling window.
    if body.startswith("ATTACH "):
        attach_url = _normalize_scan_url(message_body.strip()[7:].strip())

        if not attach_url:
            send_whatsapp(
                to_number,
                "That doesn't look like a URL.\n\n"
                "Example: *ATTACH example.com/invoice.pdf* or *ATTACH https://example.com/invoice.pdf*",
                account_sid, auth_token, from_number,
            )
            return "attach_invalid_url"

        send_whatsapp(
            to_number,
            "🔍 *RelayShield is scanning that link...* This may take up to 30 seconds.",
            account_sid, auth_token, from_number,
        )

        try:
            vt_api_key = get_vt_api_key()
            stats = check_existing_vt_report(attach_url, vt_api_key)
            if stats is None:
                analysis_id = submit_url_to_vt(attach_url, vt_api_key)
                stats = poll_vt_analysis(analysis_id, vt_api_key, max_wait=VT_URL_MAX_WAIT) if analysis_id else None
        except Exception as exc:
            logger.error("VT URL scan failed for %s: %s", attach_url, exc)
            stats = None
        heuristics = _heuristic_url_check(attach_url)

        verdict = build_verdict_response(stats, heuristics, "that URL", attach_url)
        send_whatsapp(to_number, verdict, account_sid, auth_token, from_number)
        logger.info(
            "VT URL scan complete — url=%s stats=%s",
            attach_url, stats,
        )
        return "vt_url_scanned"

    # --- INFOSTEALER <email> — infostealer malware credential check ---
    if body == "INFOSTEALER":
        send_whatsapp(
            to_number,
            "🦠 *Infostealer Check*\n\n"
            "Infostealer malware infects a device and silently exfiltrates everything the "
            "browser holds — saved passwords for every site, active session cookies "
            "(bypassing 2FA), credit card autofill, and crypto wallet keys.\n\n"
            "Check your own email to see if your device was compromised, or check a "
            "suspicious sender's email to see if their account may have been hijacked.\n\n"
            "Just reply with the email address — no need to type *INFOSTEALER* again.",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "INFOSTEALER"})
        return "stealer_prompt_sent"

    if body.startswith("INFOSTEALER "):
        stealer_email = message_body.strip()[12:].strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", stealer_email):
            send_whatsapp(
                to_number,
                "Please provide a valid email address.\n\n"
                "Example: *INFOSTEALER you@example.com*",
                account_sid, auth_token, from_number,
            )
            return "stealer_invalid_email"

        send_whatsapp(
            to_number,
            f"🔍 Checking {stealer_email} for infostealer exposure...",
            account_sid, auth_token, from_number,
        )

        encoded = urllib.parse.quote(stealer_email, safe="")
        url = f"https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-login?email={encoded}"
        req = urllib.request.Request(url, headers={"User-Agent": "RelayShield/1.0"})

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read())
            stealers = data.get("stealers", [])
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                stealers = []
            else:
                logger.error("infostealer API error: %s", exc)
                send_whatsapp(
                    to_number,
                    "⚠️ Infostealer check temporarily unavailable. Please try again later.",
                    account_sid, auth_token, from_number,
                )
                return "stealer_api_error"
        except Exception as exc:
            logger.error("infostealer API error: %s", exc)
            send_whatsapp(
                to_number,
                "⚠️ Infostealer check temporarily unavailable. Please try again later.",
                account_sid, auth_token, from_number,
            )
            return "stealer_api_error"

        if not stealers:
            send_whatsapp(
                to_number,
                f"✅ *{stealer_email}* was not found in any infostealer logs.\n\n"
                "Infostealer malware silently exfiltrates everything a browser holds — "
                "saved passwords for every site, active session cookies (bypassing 2FA), "
                "credit card autofill, and crypto wallet keys. A clean result here means "
                "no known infections were detected for this email.\n\n"
                "*As a precaution:*\n"
                "→ Check for suspicious browser extensions: go to chrome://extensions (Chrome) "
                "or about:addons (Firefox) and remove anything unfamiliar\n"
                "→ Reply *SESSIONS* to review active login sessions\n"
                "→ Reply *SWEEP* to check for email backdoors",
                account_sid, auth_token, from_number,
            )
            logger.info("stealer-check clean — email=%s", stealer_email)
            return "stealer_clean"

        count = len(stealers)
        lines = [f"🦠 *{stealer_email}* found in *{count}* infostealer log{'s' if count != 1 else ''}:\n"]
        for s in stealers[:3]:
            date  = s.get("date_compromised", "unknown date")
            os_   = s.get("operating_system", "unknown OS")
            corp  = s.get("total_corporate_services", 0)
            user_ = s.get("total_user_services", 0)
            lines.append(
                f"• {date} — {os_}\n"
                f"  {corp} work + {user_} personal site credentials exfiltrated"
            )
        if count > 3:
            lines.append(f"…and {count - 3} more.")

        lines.append(
            "\n*What was stolen:*\n"
            "Infostealer malware silently exfiltrates everything the browser holds — saved passwords "
            "for every site, active session cookies (bypassing 2FA without needing a password), "
            "credit card autofill, and crypto wallet keys.\n\n"
            "*Step 1 — Isolate the infected device now:*\n"
            "→ Disconnect it from Wi-Fi and unplug ethernet\n"
            "→ Do NOT log into any accounts on it until it is cleaned\n\n"
            "*Step 2 — From a different clean device:*\n"
            "→ Change all passwords — email, banking, social, crypto\n"
            "→ Revoke active sessions: reply *SESSIONS*\n"
            "→ Close email backdoors: reply *SWEEP*\n"
            "→ Enable 2FA on every account\n\n"
            "*Step 3 — Clean the infected device:*\n"
            "→ Download Malwarebytes Free (malwarebytes.com) on a USB from a clean device\n"
            "→ Run a full scan and remove everything flagged\n"
            "→ For a severe infection, a full OS reinstall is the safest option\n\n"
            "*Step 4 — After cleaning:*\n"
            "→ Update your OS and all software\n"
            "→ Remove unfamiliar browser extensions\n"
            "→ Reconnect to the internet\n\n"
            "Reply *HELP* to see all commands."
        )

        send_whatsapp(to_number, "\n".join(lines), account_sid, auth_token, from_number)
        logger.info("stealer-check hit — email=%s count=%d", stealer_email, count)
        return "stealer_found"

    # --- BREACH — monitored email status + live HIBP check ---
    if body == "BREACH":
        me_table = dynamodb.Table(MONITORED_EMAILS_TABLE)
        try:
            response = me_table.scan(
                FilterExpression=Attr("user_id").eq(user.get("user_id")),
            )
            enrolled = response.get("Items", [])
        except Exception:
            enrolled = []

        email_limit = EMAIL_LIMITS.get(tier, 3)
        if not enrolled:
            per_label = "per member" if tier in SEAT_LIMITS else "per account"
            send_whatsapp(
                to_number,
                "🔍 *Breach Monitoring — No emails enrolled*\n\n"
                f"You can monitor up to {email_limit} email addresses {per_label}. "
                "You'll receive an alert the moment any enrolled address appears in a breach.\n\n"
                "Reply: *ADD EMAIL your@email.com*",
                account_sid, auth_token, from_number,
            )
            return "breach_status_sent"

        # Send a "checking…" acknowledgement first — HIBP calls can take a few seconds
        count = len(enrolled)
        remaining = max(0, email_limit - count)
        send_whatsapp(
            to_number,
            f"🔍 Checking {count} enrolled address{'es' if count != 1 else ''} for breach exposure…",
            account_sid, auth_token, from_number,
        )

        # Decrypt each email and run HIBP
        try:
            hibp_api_key = get_secret_json("relayshield/hibp_api_key", "HIBP_API_KEY")
        except Exception:
            hibp_api_key = None

        lines = [f"🔍 *Breach Monitoring — {count} email{'s' if count != 1 else ''} enrolled*\n"]
        any_breaches = False

        for item in enrolled:
            active = item.get("active", True)
            status_icon = "✅" if active else "⏸"
            enrolled_date = item.get("created_at", "")[:10]

            # Decrypt to run HIBP check
            try:
                email_plain = decrypt_email(item["email_encrypted"])
            except Exception:
                email_plain = None

            if email_plain and hibp_api_key and active:
                try:
                    encoded = urllib.parse.quote(email_plain, safe="")
                    hibp_url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{encoded}?truncateResponse=false"
                    req = urllib.request.Request(hibp_url, headers={
                        "hibp-api-key": hibp_api_key,
                        "user-agent": "RelayShield/1.0",
                    })
                    with urllib.request.urlopen(req, timeout=12) as resp:
                        breaches = json.loads(resp.read())
                except urllib.error.HTTPError as exc:
                    breaches = [] if exc.code == 404 else None
                except Exception:
                    breaches = None

                # Mask email for display: j***@gmail.com
                at_idx = email_plain.index("@")
                masked = email_plain[0] + "***" + email_plain[at_idx:]

                if breaches is None:
                    lines.append(f"{status_icon} {masked} — ⚠️ check unavailable (since {enrolled_date})")
                elif not breaches:
                    lines.append(f"{status_icon} {masked} — ✅ No breaches found (since {enrolled_date})")
                else:
                    any_breaches = True
                    bcount = len(breaches)
                    recent = sorted(breaches, key=lambda b: b.get("BreachDate", ""), reverse=True)[:3]
                    breach_names = ", ".join(b["Name"] for b in recent)
                    if bcount > 3:
                        breach_names += f" +{bcount - 3} more"
                    lines.append(f"⚠️ {masked} — found in *{bcount} breach{'es' if bcount != 1 else ''}*: {breach_names} (since {enrolled_date})")
            else:
                lines.append(f"{status_icon} (enrolled {enrolled_date})")

        lines.append("\nAlerts fire automatically when any address appears in a new breach.")
        if any_breaches:
            lines.append("\n*Recommended:* Reply *SWEEP* to close email backdoors, *REUSE* to check password reuse.")
        if remaining > 0:
            lines.append(f"\nReply *ADD EMAIL your@email.com* to add {remaining} more address{'es' if remaining != 1 else ''}.")
        lines.append("🛡️ RelayShield")
        send_whatsapp(to_number, "\n".join(lines), account_sid, auth_token, from_number)
        return "breach_status_sent"

    # --- SIM — live Twilio Lookup v2 carrier check ---
    if body == "SIM":
        send_whatsapp(
            to_number,
            "📡 Checking your number at the carrier level…",
            account_sid, auth_token, from_number,
        )

        # Twilio Lookup v2 — reuse the same credentials already loaded
        phone_e164 = to_number  # WA from-number is already E.164
        lookup_url = (
            f"https://lookups.twilio.com/v2/PhoneNumbers/{urllib.parse.quote(phone_e164, safe='')}?Fields=sim_swap"
        )
        import base64
        credentials = base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode()
        lookup_req = urllib.request.Request(
            lookup_url,
            headers={"Authorization": f"Basic {credentials}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(lookup_req, timeout=15) as lookup_resp:
                lookup_body   = json.loads(lookup_resp.read())
                sim_swap_obj  = lookup_body.get("sim_swap") or {}
                last_swap     = sim_swap_obj.get("last_sim_swap") or {}
                swapped       = bool(last_swap.get("swapped_in_period", False))
                swap_ts       = last_swap.get("last_sim_swap_date", "")
                carrier_name  = sim_swap_obj.get("carrier_name", "your carrier")
            lookup_ok = True
        except Exception:
            lookup_ok = False
            swapped = False
            carrier_name = ""

        if not lookup_ok:
            send_whatsapp(
                to_number,
                "📡 *SIM Swap Monitoring — Active*\n\n"
                "Carrier check temporarily unavailable — ongoing monitoring is active and will alert you immediately if a swap is detected.\n\n"
                "Reply *PHONE* for SIM lock hardening steps.\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
        elif swapped:
            swap_time = f" at {swap_ts[:16].replace('T', ' ')} UTC" if swap_ts else ""
            send_whatsapp(
                to_number,
                f"🚨 *SIM Swap Detected — IMMEDIATE ACTION REQUIRED*\n\n"
                f"A SIM swap or port event was recorded on your number{swap_time} via {carrier_name}.\n\n"
                "*Do this now:*\n"
                f"→ Call {carrier_name} fraud line and report an unauthorized SIM swap\n"
                "→ Ask them to reverse the swap and place a SIM lock / port freeze on your account\n"
                "→ Change passwords on your bank, email, and any account that uses SMS 2FA\n\n"
                "Reply *PHONE* for your carrier's exact fraud contact numbers.\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
        else:
            carrier_display = f" on {carrier_name}" if carrier_name else ""
            send_whatsapp(
                to_number,
                f"✅ *SIM Swap Monitoring — No swap detected*\n\n"
                f"Your number{carrier_display} shows no SIM swap or port activity in the last 24 hours.\n\n"
                "RelayShield monitors your number continuously — you'll receive an alert the moment any carrier-level change is detected, before the attacker can intercept your 2FA codes.\n\n"
                "Reply *PHONE* for SIM lock hardening steps to make your number harder to swap.\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
        return "sim_status_sent"

    # --- SIMSWAP / STOPSIM ---
    # Added 2026-08-14. These were referenced in five user-facing messages
    # ("Reply SIMSWAP...", "Reply STOPSIM...") before they existed, which is the
    # same false-promise defect this whole workstream is about. They are also
    # the supported way to re-show the consent prompt, which is what makes the
    # flow reproducible for a carrier evidence capture.
    if body in ("SIMSWAP", "SIM SWAP", "SIMON"):
        update_user(user_id, {"onboarding_state": STATE_SIMSWAP_CONSENT})
        send_whatsapp(to_number, msg_simswap_consent(), account_sid, auth_token, from_number)
        return "simswap_consent_prompt_sent"

    if body in ("STOPSIM", "STOP SIM"):
        try:
            simswap_consent.withdraw(simswap_consent.normalise_e164(to_number))
            send_whatsapp(
                to_number,
                "SIM swap monitoring is now *off* for this number and we've stopped "
                "all carrier lookups for it.\n\nReply SIMSWAP if you want it back on.",
                account_sid, auth_token, from_number,
            )
            return "simswap_withdrawn"
        except LookupError:
            send_whatsapp(
                to_number,
                "SIM swap monitoring isn't currently on for this number.\n\n"
                "Reply SIMSWAP if you'd like to enable it.",
                account_sid, auth_token, from_number,
            )
            return "simswap_not_enrolled"
        except Exception as exc:
            logger.error("STOPSIM withdrawal failed user=%s: %s", user_id, exc)
            send_whatsapp(
                to_number,
                "⚠️ We couldn't turn it off just now and we won't pretend we did. "
                "Our team has been alerted. Email support@relayshield.net and we'll "
                "stop it manually.",
                account_sid, auth_token, from_number,
            )
            return "simswap_withdraw_failed"

    # --- HELP ---
    if body == "HELP":
        # The hint goes FIRST, as its own message, and this is the only place it
        # can go. The menu below is a Twilio Content resource -- its "Page 1 of 4
        # - tap a command" wording lives in Twilio and cannot be changed from
        # this repo. Before this, HELP sent that card and nothing else, so every
        # word in msg_help() was unreachable: it is shown only by HELPTEXT,
        # behind a button on the LAST page of the menu. A user typing HELP saw a
        # command list and was never told the fastest thing they can do.
        send_whatsapp(
            to_number, fwd.paste_hint(fwd.PLATFORM_WHATSAPP),
            account_sid, auth_token, from_number,
        )
        send_wa_menu(to_number, wa_menu_tier_key(is_business, tier in DOMAIN_TIERS), account_sid, auth_token, from_number)
        return "help_sent"

    # --- HELPTEXT — full command list as plain text, reached only via the
    # "Full text list" button on the last page of the tappable menu above ---
    if body == "HELPTEXT":
        send_whatsapp(
            to_number, msg_help(is_business, is_employee, is_domain_tier=tier in DOMAIN_TIERS, has_seats=tier in SEAT_LIMITS), account_sid, auth_token, from_number
        )
        return "helptext_sent"

    # --- ADDTECH / MYTECH / REMOVETECH — tech stack onboarding for CVE targeting ---
    # ADDTECH ConnectWise, Cisco, Apache → adds products to tech_stack field
    # MYTECH → lists current tech stack
    # REMOVETECH ConnectWise → removes one product
    if body.startswith("ADDTECH "):
        products_raw = message_body.strip()[8:].strip()
        products     = [p.strip() for p in products_raw.replace(",", "\n").splitlines() if p.strip()]
        if not products:
            send_whatsapp(to_number, "Usage: *ADDTECH ConnectWise* (or comma-separated list)\n\nYou'll receive alerts when new CVEs affect declared products.", account_sid, auth_token, from_number)
            return "addtech_usage"
        existing = list(user.get("tech_stack") or [])
        added    = [p for p in products if p not in existing]
        updated  = existing + added
        dynamodb.Table(USERS_TABLE).update_item(
            Key={"user_id": user_id},
            UpdateExpression="SET tech_stack = :ts",
            ExpressionAttributeValues={":ts": updated},
        )
        send_whatsapp(
            to_number,
            f"✅ *Tech stack updated*\n\nAdded: {', '.join(added) if added else 'already in list'}\n"
            f"Monitoring: {', '.join(updated)}\n\n"
            "You'll receive CRITICAL alerts when new actively-exploited CVEs affect these products.\n"
            "Reply *MYTECH* to view or *REMOVETECH [product]* to remove one.",
            account_sid, auth_token, from_number,
        )
        return "addtech_done"

    if body == "MYTECH":
        stack = list(user.get("tech_stack") or [])
        if stack:
            msg = f"🛠️ *Your monitored tech stack:*\n\n" + "\n".join(f"• {p}" for p in stack) + \
                  "\n\nReply *ADDTECH [product]* to add or *REMOVETECH [product]* to remove."
        else:
            msg = "No tech stack declared yet.\n\nReply *ADDTECH ConnectWise* (or any product) to start receiving CVE targeting alerts."
        send_whatsapp(to_number, msg, account_sid, auth_token, from_number)
        return "mytech_sent"

    if body.startswith("REMOVETECH "):
        product = message_body.strip()[11:].strip()
        existing = list(user.get("tech_stack") or [])
        updated  = [p for p in existing if p.lower() != product.lower()]
        dynamodb.Table(USERS_TABLE).update_item(
            Key={"user_id": user_id},
            UpdateExpression="SET tech_stack = :ts",
            ExpressionAttributeValues={":ts": updated},
        )
        removed = len(existing) - len(updated)
        send_whatsapp(
            to_number,
            f"{'✅ Removed *' + product + '* from your tech stack.' if removed else f'*{product}* was not in your tech stack.'}\n"
            f"Remaining: {', '.join(updated) if updated else 'none'}",
            account_sid, auth_token, from_number,
        )
        return "removetech_done"

    # --- ADD (Business tier admin only) ---
    # Syntax: ADD +16175551234 [Optional Name]
    # --- ADD EMAIL <address> — add a monitored email address ---
    if body.startswith("ADD EMAIL "):
        new_email = message_body.strip()[10:].strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", new_email):
            send_whatsapp(
                to_number,
                "That doesn't look like a valid email address.\n\n"
                "Example: *ADD EMAIL you@example.com*",
                account_sid, auth_token, from_number,
            )
            return "add_email_invalid"

        if email_already_monitored(user.get("user_id"), new_email):
            send_whatsapp(
                to_number,
                f"✅ That address is already being monitored.\n\n"
                "Reply *BREACH* to see all enrolled emails.",
                account_sid, auth_token, from_number,
            )
            return "add_email_duplicate"

        email_limit = EMAIL_LIMITS.get(tier, 3)
        current_count = count_monitored_emails(user.get("user_id"))
        if current_count >= email_limit:
            send_whatsapp(
                to_number,
                f"You've reached your {email_limit}-email limit on this plan.\n\n"
                "Reply *PLAN* to see upgrade options.",
                account_sid, auth_token, from_number,
            )
            return "add_email_limit_reached"

        add_monitored_email(user.get("user_id"), new_email)
        remaining = email_limit - current_count - 1
        more_msg = f"\n\nReply *ADD EMAIL your@email.com* to add {remaining} more." if remaining > 0 else ""

        # Acknowledge enrollment immediately, then run HIBP
        send_whatsapp(
            to_number,
            f"✅ *{new_email}* enrolled. Checking for known breaches…",
            account_sid, auth_token, from_number,
        )

        try:
            hibp_api_key = get_secret_json("relayshield/hibp_api_key", "HIBP_API_KEY")
            encoded = urllib.parse.quote(new_email, safe="")
            hibp_url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{encoded}?truncateResponse=false"
            req = urllib.request.Request(hibp_url, headers={
                "hibp-api-key": hibp_api_key,
                "user-agent": "RelayShield/1.0",
            })
            with urllib.request.urlopen(req, timeout=12) as resp:
                breaches = json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            breaches = [] if exc.code == 404 else None
        except Exception:
            breaches = None

        if breaches is None:
            send_whatsapp(
                to_number,
                f"⚠️ Breach check temporarily unavailable — monitoring is active and will alert you automatically.{more_msg}\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
        elif not breaches:
            send_whatsapp(
                to_number,
                f"✅ *No breaches found* for {new_email}.\n\nOngoing monitoring is active — you'll be alerted the moment this changes.{more_msg}\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
        else:
            bcount = len(breaches)
            recent = sorted(breaches, key=lambda b: b.get("BreachDate", ""), reverse=True)[:3]
            breach_names = ", ".join(b["Name"] for b in recent)
            if bcount > 3:
                breach_names += f" +{bcount - 3} more"
            lines = [
                f"⚠️ *{new_email}* found in *{bcount} breach{'es' if bcount != 1 else ''}*: {breach_names}\n",
                "*Recommended actions:*",
                "→ Reply *SWEEP* — close email backdoors attackers may have planted",
                "→ Reply *REUSE* — check cross-account password reuse",
                "→ Reply *SESSIONS* — revoke all active sessions",
            ]
            lines.append(more_msg)
            lines.append("\n🛡️ RelayShield")
            send_whatsapp(to_number, "\n".join(lines), account_sid, auth_token, from_number)

        return "add_email_success"

    if body.startswith("ADD ") and tier == TIER_STARTER_DOMAIN and not is_employee:
        send_whatsapp(
            to_number,
            "The Domain Monitoring add-on is a solo licence — team seats are not included.\n\n"
            "To add team members, upgrade to *Business Basic* which includes up to 5 seats "
            "and domain monitoring.\n\n"
            "Reply *HELP* to see your current plan commands.",
            account_sid, auth_token, from_number,
        )
        return "starter_domain_no_seats"

    if body == "ADD" and is_business and (not is_employee or _wa_is_delegate(user)):
        send_whatsapp(
            to_number,
            "👥 *Add Team Member*\n\n"
            "Reply with their phone number (and optionally their name) — no need to type *ADD* again.\n\n"
            "Example: *+16175551234 Jane Smith* or just *+16175551234*",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "ADD"})
        return "add_prompt_sent"

    if body.startswith("ADD ") and is_business and (not is_employee or _wa_is_delegate(user)):
        if is_employee and not _wa_is_delegate(user):
            send_whatsapp(to_number, "🔒 Only the account admin or a delegated admin can add team members.", account_sid, auth_token, from_number)
            return "add_denied"

        effective_admin_id   = _wa_effective_admin_id(user)
        effective_admin_user = user if not is_employee else (get_user_record_by_id(effective_admin_id) or user)
        effective_tier       = effective_admin_user.get("subscription_tier", tier)

        add_args = message_body.strip()[4:].strip()
        parts = add_args.split(None, 1)  # split on first whitespace only
        raw_phone = parts[0]
        employee_name = parts[1].strip() if len(parts) > 1 else ""
        phone = normalise_phone(raw_phone)

        if not is_valid_phone(phone):
            send_whatsapp(
                to_number,
                "Please provide a valid phone number in international format.\n"
                "Example: *ADD +16175551234 Jane Smith*",
                account_sid, auth_token, from_number,
            )
            return "invalid_employee_phone"

        # Check seat limit against the main admin's tier and count
        seat_limit = SEAT_LIMITS.get(effective_tier, 5)
        current_employees = count_employees(effective_admin_id)
        if current_employees >= seat_limit:
            send_whatsapp(
                to_number,
                f"You've reached your {seat_limit}-seat limit for your plan.\n\n"
                "Contact us to upgrade to a higher tier.",
                account_sid, auth_token, from_number,
            )
            return "seat_limit_reached"

        # Create employee record under the main admin's account
        employee_id = create_employee_record(phone, effective_admin_id, effective_tier, employee_name)
        display = f"*{employee_name}* ({phone})" if employee_name else f"*{phone}*"

        # Confirm to admin
        send_whatsapp(
            to_number,
            f"✅ {display} added. They'll receive an onboarding message shortly.\n\n"
            "Reply *STATUS* to see your full team.",
            account_sid, auth_token, from_number,
        )

        # Send welcome to employee
        send_whatsapp(
            phone,
            msg_employee_welcome(tier),
            account_sid, auth_token, from_number,
        )

        logger.info(
            "Employee added — admin_user_id=%s employee_user_id=%s phone=%s name=%r",
            user_id, employee_id, phone, employee_name or "(none)",
        )
        return "employee_added"

    # --- REMOVE (Business tier admin and delegates) ---
    # Syntax: REMOVE +16175551234
    if body == "REMOVE" and is_business and (not is_employee or _wa_is_delegate(user)):
        send_whatsapp(
            to_number,
            "👥 *Remove Team Member*\n\n"
            "Reply with their phone number — no need to type *REMOVE* again.\n\n"
            "Example: *+16175551234*",
            account_sid, auth_token, from_number,
        )
        update_user(user_id, {"pending_command": "REMOVE"})
        return "remove_prompt_sent"

    if body.startswith("REMOVE ") and is_business and (not is_employee or _wa_is_delegate(user)):
        if is_employee and not _wa_is_delegate(user):
            send_whatsapp(to_number, "🔒 Only the account admin or a delegated admin can remove team members.", account_sid, auth_token, from_number)
            return "remove_denied"

        effective_admin_id = _wa_effective_admin_id(user)
        raw_phone = message_body.strip()[7:].strip()
        phone = normalise_phone(raw_phone)

        if not is_valid_phone(phone):
            send_whatsapp(
                to_number,
                "Please provide a valid phone number.\n"
                "Example: *REMOVE +16175551234*",
                account_sid, auth_token, from_number,
            )
            return "invalid_remove_phone"

        employee = get_employee_by_phone_and_admin(phone, effective_admin_id)
        if not employee:
            send_whatsapp(
                to_number,
                f"No active team member found with number {phone}.\n\n"
                "Reply *STATUS* to see your current team.",
                account_sid, auth_token, from_number,
            )
            return "employee_not_found"

        emp_user_id = employee["user_id"]
        emp_name = employee.get("employee_name", "")
        display = f"*{emp_name}* ({phone})" if emp_name else f"*{phone}*"

        # Deactivate employee record and monitored emails
        update_user(emp_user_id, {"active": False})
        emails_removed = deactivate_employee_emails(emp_user_id)

        send_whatsapp(
            to_number,
            f"✅ {display} has been removed from your RelayShield account.\n\n"
            f"{emails_removed} monitored email{'s' if emails_removed != 1 else ''} deactivated.\n\n"
            "Reply *STATUS* to see your updated team.",
            account_sid, auth_token, from_number,
        )

        # Second message: post-offboarding security checklist
        name_str = emp_name if emp_name else phone
        send_whatsapp(
            to_number,
            f"🔐 *Post-Offboarding Security Checklist — {name_str}*\n\n"
            "Complete these steps to close access fully:\n\n"
            "1️⃣ *Deactivate company email* — suspend or delete their account in Google Workspace or M365 admin panel\n\n"
            "2️⃣ *Remove from shared accounts* — review any shared logins (social media, tools, portals) they had access to\n\n"
            "3️⃣ *Rotate shared credentials* — change any passwords they knew, especially shared admin accounts\n\n"
            "4️⃣ *Revoke OAuth access* — go to myaccount.google.com/permissions and remove any apps they authorised on company accounts\n\n"
            "5️⃣ *Audit SaaS admin rights* — check Slack, Notion, GitHub, Zapier, and any other tools for lingering admin or member access\n\n"
            "6️⃣ *Recover company devices* — confirm any company laptop, phone, or token has been returned or wiped\n\n"
            "Reply *STATUS* to confirm your updated seat count.",
            account_sid, auth_token, from_number,
        )

        logger.info(
            "Employee removed — admin_user_id=%s employee_user_id=%s phone=%s emails_deactivated=%d",
            user_id, emp_user_id, phone, emails_removed,
        )
        return "employee_removed"

    # --- PLAN / LICENSE TYPE (all tiers — license type + upgrade nudge) ---
    # PLAN / LICENSE / LICTYPE — always show plan view.
    # STATUS also routes here for solo tiers (no seats): Personal Shield and Starter + Domain.
    if body in ("PLAN", "LICENSE", "LICTYPE") or (body == "STATUS" and tier not in SEAT_LIMITS):
        plan_label = PLAN_LABELS.get(tier, tier.replace("_", " ").title())
        emails     = user.get("monitored_emails", [])
        domains    = user.get("monitored_domains") or []

        _upgrade_nudges = {
            TIER_PERSONAL:       "💡 *Add team coverage* — share breach alerts, SIM monitoring, and incident response across your whole team → relayshield.net",
            TIER_STARTER_DOMAIN: "💡 *Add team seats* — Business Basic extends breach, SIM, and domain monitoring to every member of your team → relayshield.net",
        }
        nudge = _upgrade_nudges.get(tier, "")

        msg = f"🪪 *License Type:* {plan_label}\n"
        msg += f"📧 *Monitored emails:* {len(emails)}\n"
        if tier in DOMAIN_TIERS:
            if domains:
                domain_list = ", ".join(f"`{d}`" for d in domains)
                msg += f"🌐 *Domain monitoring:* {domain_list}\n"
            else:
                msg += "🌐 *Domain monitoring:* ⚠️ No domain registered — reply *DOMAIN REGISTER yourdomain.com* to activate\n"
        if nudge:
            msg += f"\n{nudge}"
        msg += "\n\nReply *HELP* to see all available commands."

        send_whatsapp(to_number, msg, account_sid, auth_token, from_number)
        return "plan_shown"

    # --- STATUS (Business tier admin and delegates — seat-managed tiers only) ---
    # starter_domain is solo-only (not in SEAT_LIMITS) so STATUS is handled above in the PLAN block.
    if body == "STATUS" and is_business and tier in SEAT_LIMITS and (not is_employee or _wa_is_delegate(user)):
        effective_admin_id = _wa_effective_admin_id(user)
        employees  = get_employees_for_admin(effective_admin_id)
        admin_user = user if not is_employee else (get_user_record_by_id(effective_admin_id) or user)
        seat_limit = SEAT_LIMITS.get(admin_user.get("subscription_tier", tier), 5)
        seat_count = len(employees)

        if not employees:
            send_whatsapp(
                to_number,
                f"📊 *Team Status — {seat_count} of {seat_limit} seats in use*\n\n"
                "No team members added yet.\n\n"
                "Reply *ADD +1XXXXXXXXXX Name* to add your first team member.",
                account_sid, auth_token, from_number,
            )
            return "status_empty"

        lines = []
        for i, emp in enumerate(employees, 1):
            name = emp.get("employee_name", "")
            state = emp.get("onboarding_state", "")
            emails = int(emp.get("emails_added", 0))

            if state in (STATE_EMP_ACTIVE, STATE_ACTIVE):
                icon, label = "✅", "Active"
            elif state in (STATE_EMP_EMAIL_1, STATE_EMP_MORE_EMAILS):
                icon, label = "⏳", "Onboarding"
            else:
                icon, label = "❓", "Pending"

            display = f"*{name}*" if name else f"*Member {i}*"
            lines.append(
                f"{icon} {display} — {label} · "
                f"{emails} email{'s' if emails != 1 else ''} monitored"
            )

        team_list = "\n".join(lines)
        send_whatsapp(
            to_number,
            f"📊 *Team Status — {seat_count} of {seat_limit} seats in use*\n\n"
            f"{team_list}\n\n"
            "Reply *ADD +1XXXXXXXXXX Name* to add a team member, "
            "or *REMOVE +1XXXXXXXXXX* to offboard one.",
            account_sid, auth_token, from_number,
        )
        return "status_sent"

    # --- DELEGATE (Business tier admin only) ---
    if body.startswith("DELEGATE") and is_business and not is_employee:
        members   = get_employees_for_admin(user_id)
        delegated = user.get("delegated_admin_ids", [])

        parts = body.split(maxsplit=1)
        target_phone = normalise_phone(parts[1].strip()) if len(parts) > 1 else None

        if not members:
            send_whatsapp(to_number, "No team members enrolled yet. Use *ADD +1XXXXXXXXXX* to invite someone first.", account_sid, auth_token, from_number)
            return "delegate_no_members"

        if target_phone:
            employee = get_employee_by_phone_and_admin(target_phone, user_id)
            if not employee:
                send_whatsapp(to_number, f"No active team member found with number {target_phone}.\n\nReply *STATUS* to see your team.", account_sid, auth_token, from_number)
                return "delegate_not_found"
            emp_id = employee["user_id"]
            if emp_id in delegated:
                send_whatsapp(to_number, f"That member already has delegate access.\n\nReply *REVOKE +1XXXXXXXXXX* to remove it.", account_sid, auth_token, from_number)
                return "delegate_already"
            current = [uid for uid in delegated if uid != emp_id]
            current.append(emp_id)
            update_user(user_id, {"delegated_admin_ids": current})
            emp_name = employee.get("employee_name", target_phone)
            emp_wa = employee.get("user_id", "")
            if emp_wa.startswith("whatsapp:"):
                send_whatsapp(emp_wa, "🔑 *Delegate Access Granted*\n\nYour admin has granted you delegate access on RelayShield.\n\nYou can now use: ADD, REMOVE, STATUS\n\n🛡️ RelayShield", account_sid, auth_token, from_number)
            send_whatsapp(to_number, f"✅ *{emp_name}* is now a delegate admin.\n\nThey can add/remove team members and view team status.\nReply *REVOKE {target_phone}* to remove their access.", account_sid, auth_token, from_number)
            logger.info("DELEGATE granted — admin=%s delegate=%s", user_id, emp_id)
            return "delegate_granted"

        # No phone given — list eligible members
        eligible = [m for m in members if m["user_id"] not in delegated]
        if not eligible:
            send_whatsapp(to_number, "All team members already have delegate access.\n\nReply *REVOKE +1XXXXXXXXXX* to remove someone's access.", account_sid, auth_token, from_number)
            return "delegate_all_have"
        lines = [f"• {m.get('employee_name', 'Member')} — *DELEGATE {m.get('user_id','').replace('whatsapp:','')}*" for m in eligible]
        send_whatsapp(to_number, "🔑 *Grant Delegate Access*\n\nReply with the command for the member you want to promote:\n\n" + "\n".join(lines) + "\n\nDelegates can: ADD, REMOVE, STATUS", account_sid, auth_token, from_number)
        return "delegate_list_sent"

    # --- REVOKE (Business tier admin only) ---
    if body.startswith("REVOKE") and is_business and not is_employee:
        delegated = user.get("delegated_admin_ids", [])

        parts = body.split(maxsplit=1)
        target_phone = normalise_phone(parts[1].strip()) if len(parts) > 1 else None

        if not delegated:
            send_whatsapp(to_number, "No delegates currently set.\n\nReply *DELEGATE +1XXXXXXXXXX* to grant access.", account_sid, auth_token, from_number)
            return "revoke_none"

        if target_phone:
            employee = get_employee_by_phone_and_admin(target_phone, user_id)
            if not employee or employee["user_id"] not in delegated:
                send_whatsapp(to_number, f"{target_phone} is not a current delegate.\n\nReply *STATUS* to see your team.", account_sid, auth_token, from_number)
                return "revoke_not_found"
            emp_id   = employee["user_id"]
            current  = [uid for uid in delegated if uid != emp_id]
            update_user(user_id, {"delegated_admin_ids": current})
            emp_name = employee.get("employee_name", target_phone)
            emp_wa = employee.get("user_id", "")
            if emp_wa.startswith("whatsapp:"):
                send_whatsapp(emp_wa, "🔔 *Delegate Access Removed*\n\nYour admin has removed your delegate access on RelayShield.\n\n🛡️ RelayShield", account_sid, auth_token, from_number)
            send_whatsapp(to_number, f"✅ Delegate access removed from *{emp_name}*.\n\nReply *DELEGATE +1XXXXXXXXXX* to grant access to another member.", account_sid, auth_token, from_number)
            logger.info("REVOKE delegate — admin=%s revoked=%s", user_id, emp_id)
            return "revoke_done"

        # No phone — list current delegates
        lines = []
        for uid in delegated:
            rec = get_user_record_by_id(uid)
            if rec and rec.get("active"):
                wa_id = rec.get("user_id", "")
                ph    = wa_id.replace("whatsapp:", "") if wa_id.startswith("whatsapp:") else "?"
                lines.append(f"• {rec.get('employee_name', 'Member')} — *REVOKE {ph}*")
        if not lines:
            update_user(user_id, {"delegated_admin_ids": []})
            send_whatsapp(to_number, "No active delegates found. List has been cleared.", account_sid, auth_token, from_number)
            return "revoke_cleared"
        send_whatsapp(to_number, "🔒 *Revoke Delegate Access*\n\nReply with the command for the delegate to remove:\n\n" + "\n".join(lines), account_sid, auth_token, from_number)
        return "revoke_list_sent"

    # --- SETDOMAIN (Business Basic / Shield / Shield Pro admin only) ---
    if body.startswith("SETDOMAIN") and is_business and not is_employee:
        COMPANY_DOMAIN_TIERS = {TIER_BASIC, TIER_SHIELD, TIER_PRO}
        if tier not in COMPANY_DOMAIN_TIERS:
            send_whatsapp(
                to_number,
                "🏢 *Company Domain Monitoring* is available on Business Basic and higher plans.\n\n"
                "Upgrade to Business Basic to enable shared domain monitoring for your entire team.",
                account_sid, auth_token, from_number,
            )
            return "setdomain_tier_denied"

        parts = body.split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            current = user.get("company_domain", "")
            if current:
                send_whatsapp(
                    to_number,
                    f"🏢 *Company Domain* currently set to: `{current}`\n\n"
                    "Reply *SETDOMAIN yourdomain.com* to update it.",
                    account_sid, auth_token, from_number,
                )
            else:
                send_whatsapp(
                    to_number,
                    "🏢 *Company Domain Monitoring*\n\n"
                    "No company domain set yet.\n\n"
                    "Reply *SETDOMAIN yourdomain.com* to set your company domain.\n"
                    "RelayShield will scan for lookalikes and alert your entire team if a phishing domain is detected.",
                    account_sid, auth_token, from_number,
                )
            return "setdomain_usage"

        raw_domain = parts[1].strip().lower()
        raw_domain = raw_domain.removeprefix("https://").removeprefix("http://").rstrip("/")
        if "." not in raw_domain or len(raw_domain) < 4:
            send_whatsapp(
                to_number,
                f"❌ *Invalid domain:* `{raw_domain}`\n\n"
                "Please use a plain domain name, e.g. *SETDOMAIN yourcompany.com*",
                account_sid, auth_token, from_number,
            )
            return "setdomain_invalid"

        update_user(user_id, {"company_domain": raw_domain})
        send_whatsapp(
            to_number,
            f"✅ *Company domain set to* `{raw_domain}`\n\n"
            "RelayShield will now monitor this domain for lookalike/typosquat threats and alert you and your entire team if a phishing domain is detected.\n\n"
            "The next scheduled scan will pick it up automatically.\n\n"
            "🛡️ RelayShield",
            account_sid, auth_token, from_number,
        )
        logger.info("SETDOMAIN — user_id=%s domain=%s", user_id, raw_domain)
        return "setdomain_set"

    # --- DOMAIN (Business Basic / Shield / Shield Pro only) ---
    # Employees see status and can run scans. Only admins can register/remove.
    if body == "DOMAIN" or body.startswith("DOMAIN "):
        # Gate: domain monitoring is not available on Personal Shield or Business Starter
        if tier not in DOMAIN_TIERS:
            send_whatsapp(
                to_number,
                "🌐 *Domain Monitoring* is available on Business Basic and higher plans.\n\n"
                "Contact us to upgrade.",
                account_sid, auth_token, from_number,
            )
            return "domain_tier_gate"

        # For employee accounts, look up the admin's monitored_domains
        if is_employee:
            admin_id   = user.get("admin_user_id")
            admin_rec  = dynamodb.Table(USERS_TABLE).get_item(Key={"user_id": admin_id}).get("Item", {})
            domains      = admin_rec.get("monitored_domains") or []
            domain_state = load_domain_state(admin_rec)
            state_owner_id = admin_id
        else:
            domains      = user.get("monitored_domains") or []
            domain_state = load_domain_state(user)
            state_owner_id = user_id

        domain_limit = DOMAIN_LIMITS.get(tier, 1)

        # ── DOMAIN (status) ───────────────────────────────────────────────
        if body == "DOMAIN":
            send_whatsapp(
                to_number,
                msg_domain_status(domains, domain_state, tier),
                account_sid, auth_token, from_number,
            )
            return "domain_status_sent"

        # ── DOMAIN REGISTER <domain> (admin only) ─────────────────────────
        if body.startswith("DOMAIN REGISTER ") and not is_employee:
            raw_domain = message_body.strip()[16:].strip().lower()

            if not is_valid_domain(raw_domain):
                send_whatsapp(
                    to_number,
                    "That doesn't look like a valid domain. Please use the format:\n\n"
                    "*DOMAIN REGISTER yourdomain.com*",
                    account_sid, auth_token, from_number,
                )
                return "domain_invalid"

            if raw_domain in domains:
                send_whatsapp(
                    to_number,
                    f"*{raw_domain}* is already registered for monitoring.\n\n"
                    "Reply *DOMAIN* to see your full status.",
                    account_sid, auth_token, from_number,
                )
                return "domain_already_registered"

            if len(domains) >= domain_limit:
                send_whatsapp(
                    to_number,
                    f"You've reached your {domain_limit}-domain limit for your plan.\n\n"
                    "Reply *DOMAIN REMOVE old-domain.com* to remove one first,\n"
                    "or contact us to discuss your options.",
                    account_sid, auth_token, from_number,
                )
                return "domain_limit_reached"

            # Add domain and initialise state
            new_domains = domains + [raw_domain]
            table = dynamodb.Table(USERS_TABLE)
            table.update_item(
                Key={"user_id": user_id},
                UpdateExpression="SET monitored_domains = :d, updated_at = :t",
                ExpressionAttributeValues={
                    ":d": new_domains,
                    ":t": datetime.now(timezone.utc).isoformat(),
                },
            )
            domain_state[raw_domain] = {
                "registered_at":     datetime.now(timezone.utc).isoformat(),
                "last_scanned":      None,
                "known_lookalikes":  [],
                "mx_fingerprint":    None,
                "expiry_days_alerted": None,
            }
            save_domain_state(user_id, domain_state)

            # Acknowledge then run immediate scan
            send_whatsapp(
                to_number,
                f"✅ *{raw_domain}* registered. Running first scan now — this may take up to 30 seconds…",
                account_sid, auth_token, from_number,
            )
            logger.info("Domain registered — user_id=%s domain=%s", user_id, raw_domain)

            # Immediate typosquat + MX + expiry scan
            findings: list[str] = []
            entry = domain_state[raw_domain]

            new_lookalikes = _quick_typosquat_check(raw_domain, [])
            if new_lookalikes:
                entry["known_lookalikes"] = new_lookalikes
                total   = len(new_lookalikes)
                listing = "\n".join(f"  • `{lk}`" for lk in sorted(new_lookalikes)[:10])
                more    = f"\n  (+{total - 10} more)" if total > 10 else ""
                findings.append(
                    f"⚠️ *{total} lookalike domain{'s' if total != 1 else ''} already registered:*\n"
                    f"{listing}{more}\n"
                    "→ Attackers use these to send phishing email that appears to come from you.\n"
                    "→ Consider registering these yourself or reporting to the registrar abuse team."
                )
            else:
                findings.append(f"✅ No lookalike domains found for *{raw_domain}*.")

            current_mx = _doh_mx_fingerprint(raw_domain)
            if current_mx:
                entry["mx_fingerprint"] = current_mx
                findings.append(f"✅ Email configuration baseline recorded for *{raw_domain}*.")
            else:
                findings.append(f"ℹ️ Email configuration check pending — will be recorded on next scan.")

            days = _rdap_days_until_expiry(raw_domain)
            if days is None:
                findings.append(f"ℹ️ Expiry data unavailable (ccTLD or RDAP unsupported).")
            elif days <= 30:
                findings.append(f"⚠️ *{raw_domain}* expires in *{days} days* — renew soon.")
            else:
                findings.append(f"✅ Domain expiry: {days} days away.")

            entry["last_scanned"] = datetime.now(timezone.utc).isoformat()
            domain_state[raw_domain] = entry
            save_domain_state(user_id, domain_state)

            body_text = "\n\n".join(findings)
            send_whatsapp(
                to_number,
                f"🌐 *{raw_domain} — Initial Scan Complete*\n\n{body_text}\n\n"
                "Ongoing daily monitoring is now active.\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
            return "domain_registered"

        # ── DOMAIN REMOVE <domain> (admin only) ───────────────────────────
        if body.startswith("DOMAIN REMOVE ") and not is_employee:
            raw_domain = message_body.strip()[14:].strip().lower()

            if raw_domain not in domains:
                send_whatsapp(
                    to_number,
                    f"*{raw_domain}* is not in your monitored domains.\n\n"
                    "Reply *DOMAIN* to see what's registered.",
                    account_sid, auth_token, from_number,
                )
                return "domain_not_found"

            new_domains = [d for d in domains if d != raw_domain]
            table = dynamodb.Table(USERS_TABLE)
            table.update_item(
                Key={"user_id": user_id},
                UpdateExpression="SET monitored_domains = :d, updated_at = :t",
                ExpressionAttributeValues={
                    ":d": new_domains,
                    ":t": datetime.now(timezone.utc).isoformat(),
                },
            )
            domain_state.pop(raw_domain, None)
            save_domain_state(user_id, domain_state)

            send_whatsapp(
                to_number,
                f"✅ *{raw_domain}* removed from domain monitoring.",
                account_sid, auth_token, from_number,
            )
            logger.info("Domain removed — user_id=%s domain=%s", user_id, raw_domain)
            return "domain_removed"

        # ── DOMAIN SCAN (admin + employee) ────────────────────────────────
        if body == "DOMAIN SCAN":
            if not domains:
                send_whatsapp(
                    to_number,
                    "No domains registered.\n\n"
                    "Reply *DOMAIN REGISTER yourdomain.com* to add one.",
                    account_sid, auth_token, from_number,
                )
                return "domain_scan_no_domains"

            send_whatsapp(
                to_number,
                f"🔍 *Scanning {len(domains)} domain{'s' if len(domains) > 1 else ''}...* "
                "This may take up to 30 seconds.",
                account_sid, auth_token, from_number,
            )

            findings: list[str] = []
            for domain in domains:
                entry = domain_state.get(domain) or {
                    "registered_at": datetime.now(timezone.utc).isoformat(),
                    "last_scanned": None,
                    "known_lookalikes": [],
                    "mx_fingerprint": None,
                    "expiry_days_alerted": None,
                }
                known = entry.get("known_lookalikes") or []

                # Typosquat (inline, time-boxed)
                new_lookalikes = _quick_typosquat_check(domain, known)
                all_lookalikes = list(set(known) | set(new_lookalikes))
                if new_lookalikes:
                    entry["known_lookalikes"] = all_lookalikes
                if all_lookalikes:
                    total   = len(all_lookalikes)
                    listing = "\n".join(f"  • `{lk}`" for lk in sorted(all_lookalikes)[:10])
                    more    = f"\n  (+{total - 10} more)" if total > 10 else ""
                    new_tag = f" — *{len(new_lookalikes)} new*" if new_lookalikes else ""
                    findings.append(
                        f"⚠️ *{total} lookalike domain{'s' if total != 1 else ''} registered for {domain}{new_tag}:*\n"
                        f"{listing}{more}\n"
                        "→ Attackers use these to send phishing email that appears to come from you.\n"
                        "→ Report to registrar abuse team; consider registering yourself."
                    )
                else:
                    findings.append(f"✅ *{domain}* — no lookalike domains found.")

                # MX check
                current_mx = _doh_mx_fingerprint(domain)
                stored_mx  = entry.get("mx_fingerprint")
                if current_mx is None:
                    findings.append(f"⚠️ Email configuration check unavailable for *{domain}* — retry later.")
                elif stored_mx is None:
                    entry["mx_fingerprint"] = current_mx
                    findings.append(f"✅ *{domain}* email configuration baseline recorded.")
                elif current_mx != stored_mx:
                    entry["mx_fingerprint"] = current_mx
                    findings.append(
                        f"🔴 *Email configuration change detected on {domain}!*\n"
                        "→ Log into your registrar NOW and verify your DNS settings.\n"
                        "→ Unexpected email configuration changes may indicate DNS hijacking.\n"
                        "→ Change your registrar password and enable 2FA immediately."
                    )
                else:
                    findings.append(f"✅ *{domain}* email configuration unchanged.")

                # Expiry check
                days = _rdap_days_until_expiry(domain)
                if days is None:
                    findings.append(f"ℹ️ Expiry data unavailable for *{domain}* (ccTLD or RDAP unsupported).")
                elif days <= 7:
                    findings.append(
                        f"🔴 *CRITICAL — {domain} expires in {days} day{'s' if days != 1 else ''}!*\n"
                        "→ Renew immediately at your registrar."
                    )
                elif days <= 14:
                    findings.append(
                        f"🟠 *{domain} expires in {days} days.*\n"
                        "→ Renew within 24 hours."
                    )
                elif days <= 30:
                    findings.append(
                        f"⚠️ *{domain} expires in {days} days.*\n"
                        "→ Renew now and enable auto-renew."
                    )
                else:
                    findings.append(f"✅ *{domain}* expiry: {days} days away.")

                entry["last_scanned"] = datetime.now(timezone.utc).isoformat()
                domain_state[domain] = entry

            # Persist updated state
            save_domain_state(state_owner_id, domain_state)

            body_text = "\n\n".join(findings) if findings else "✅ No issues detected."
            send_whatsapp(
                to_number,
                f"🌐 *Domain Scan Complete*\n\n{body_text}\n\n"
                "Reply *DOMAIN* for full status.\n\n🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
            logger.info("DOMAIN SCAN complete — user_id=%s domains=%s", user_id, domains)
            return "domain_scan_complete"

        # ── DOMAIN WARN <domain> (admin only) — broadcast warning to all employees ──
        if body.startswith("DOMAIN WARN ") and not is_employee:
            warn_domain = body[12:].strip().lower()

            if tier == TIER_STARTER_DOMAIN:
                # Starter-domain: solo plan, no employee seats — give direct action steps
                send_whatsapp(
                    to_number,
                    f"⚠️ *Domain Warning: {warn_domain}*\n\n"
                    f"Your plan doesn't include employee seats, so there's no team to broadcast to.\n\n"
                    f"*What you can do right now:*\n"
                    f"→ Report to the registrar's abuse team: look up the registrar at "
                    f"lookup.icann.org then file an abuse report\n"
                    f"→ Defensively register *{warn_domain}* yourself to prevent it being weaponised\n"
                    f"→ If you have a business website, post a notice warning visitors about the fake domain\n"
                    f"→ Upgrade to Business Basic to add employee seats and enable team broadcasts\n\n"
                    f"🛡️ RelayShield",
                    account_sid, auth_token, from_number,
                )
                return "domain_warn_no_employees"

            # Business tier: scan for active employees linked to this admin
            emp_resp  = dynamodb.Table(USERS_TABLE).scan(
                FilterExpression=Attr("admin_user_id").eq(user_id) & Attr("active").eq(True)
            )
            employees = emp_resp.get("Items", [])

            if not employees:
                send_whatsapp(
                    to_number,
                    f"⚠️ *{warn_domain}* — no active employees found to notify.\n\n"
                    f"Add employees first with *ADD +1XXXXXXXXXX*.\n\n"
                    f"🛡️ RelayShield",
                    account_sid, auth_token, from_number,
                )
                return "domain_warn_no_employees"

            warn_body = (
                f"⚠️ *Security Alert from your admin*\n\n"
                f"Do not click any links or open attachments from *{warn_domain}*.\n\n"
                f"This domain is impersonating your company and may be used to send "
                f"phishing emails or fake login pages.\n\n"
                f"If you receive any message from this domain:\n"
                f"→ Do not click any links\n"
                f"→ Do not enter any credentials\n"
                f"→ Forward it to your admin immediately\n\n"
                f"🛡️ RelayShield"
            )
            sent_count = 0
            for emp in employees:
                try:
                    emp_num = get_user_whatsapp_number(emp)
                    if emp_num and send_whatsapp(emp_num, warn_body, account_sid, auth_token, from_number):
                        sent_count += 1
                except Exception as exc:
                    logger.exception("DOMAIN WARN failed for employee user_id=%s: %s", emp.get("user_id"), exc)

            send_whatsapp(
                to_number,
                f"✅ *Domain warning broadcast sent.*\n\n"
                f"Warning about *{warn_domain}* sent to {sent_count} of {len(employees)} employee(s).\n\n"
                f"🛡️ RelayShield",
                account_sid, auth_token, from_number,
            )
            logger.info(
                "DOMAIN WARN sent — user_id=%s domain=%s employees=%d sent=%d",
                user_id, warn_domain, len(employees), sent_count,
            )
            return "domain_warn_sent"

        # Unrecognised DOMAIN sub-command — show usage
        send_whatsapp(
            to_number,
            "🌐 *Domain Monitoring — Available commands:*\n\n"
            "• *DOMAIN* — View registered domains and security status\n"
            "• *DOMAIN SCAN* — Run a full security scan now\n"
            "• *DOMAIN REGISTER yourdomain.com* — Add a domain to monitor\n"
            "• *DOMAIN REMOVE yourdomain.com* — Remove a monitored domain\n"
            "• *DOMAIN WARN lookalike.com* — Broadcast a phishing warning to all employees\n\n"
            "🛡️ RelayShield",
            account_sid, auth_token, from_number,
        )
        return "domain_usage_sent"

    # --- Unknown ---
    send_whatsapp(
        to_number, msg_unknown_command(), account_sid, auth_token, from_number
    )
    return "unknown_command"


# ---------------------------------------------------------------------------
# Lambda handler
# ---------------------------------------------------------------------------

def handler(event, context):
    """
    Entry point for API Gateway → Lambda (Twilio inbound webhook).

    Twilio sends form-encoded POST body with fields including:
      From  — sender's WhatsApp number (whatsapp:+1XXXXXXXXXX)
      Body  — message text
      X-Twilio-Signature header for verification
    """
    # --- Parse form-encoded body ---
    raw_body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw_body = base64.b64decode(raw_body).decode("utf-8")

    # keep_blank_values=True: Twilio includes blank fields (e.g. Body= with no
    # caption on a media message) in the signed payload. Dropping them here
    # would make our recomputed signature diverge from Twilio's and reject
    # every no-caption media message.
    params = dict(urllib.parse.parse_qsl(raw_body, keep_blank_values=True))
    from_number  = params.get("From", "")
    message_body = params.get("Body", "").strip()
    num_media    = int(params.get("NumMedia", "0"))
    media_url    = params.get("MediaUrl0", "")
    media_content_type = params.get("MediaContentType0", "")

    # Quick-reply button taps — Twilio sends ButtonPayload for interactive messages
    button_payload = params.get("ButtonPayload", "").strip().upper()

    # Forwarded-message metadata. Twilio adds Forwarded / FrequentlyForwarded
    # to the inbound callback, each as the STRING "true", and OMITS the
    # parameter entirely when false. Parsing lives in the shared module so the
    # "absence means false" and case handling cannot diverge from the Telegram
    # side's own parser.
    #
    # This is everything WhatsApp gives us about a forward: two booleans. No
    # original sender, no id, no name. Not withheld by a privacy setting the
    # way Telegram's hidden_user is -- simply not carried by the API.
    forward_origin = fwd.parse_whatsapp_forward(params)

    # HASHED, not raw. This line wrote a customer's phone number in the clear
    # into CloudWatch on every inbound message. A phone number is personal
    # data and log retention is not a place we get to decide it stops being
    # that; every other identifier in this file is hashed or encrypted, and
    # this one was the exception because it was written first.
    logger.info(
        "Inbound WhatsApp from=%s body_len=%d num_media=%d",
        hash_phone(from_number), len(message_body), num_media,
    )

    if not from_number:
        logger.warning("No From number in webhook payload.")
        return {"statusCode": 400, "body": "Missing From number"}

    # --- Retrieve Twilio credentials ---
    try:
        account_sid, auth_token, twilio_from = get_twilio_credentials()
    except Exception as exc:
        logger.exception("Failed to retrieve Twilio credentials: %s", exc)
        return {"statusCode": 500, "body": "Credential retrieval failed"}

    twilio_creds = (account_sid, auth_token, twilio_from)

    # --- Verify Twilio signature ---
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    twilio_sig = headers.get("x-twilio-signature", "")
    # HTTP API v2.0 uses rawPath which includes the stage prefix (/prod/webhook/whatsapp)
    # This must match the exact URL Twilio used when computing the signature
    raw_path = (
        event.get("rawPath")
        or event.get("requestContext", {}).get("http", {}).get("path")
        or "/prod/webhook/whatsapp"
    )
    webhook_url = f"https://{headers.get('host', '')}{raw_path}"
    logger.info("Twilio signature check — url=%s sig=%s", webhook_url, twilio_sig[:10] if twilio_sig else "none")

    if not twilio_sig or not verify_twilio_signature(auth_token, twilio_sig, webhook_url, params):
        logger.warning("Twilio signature verification failed — request rejected. url=%s", webhook_url)
        return {"statusCode": 403, "body": "Invalid Twilio signature"}

    # --- Acquisition source, BEFORE the user lookup ------------------------
    #
    # THE ORDERING IS THE WHOLE POINT AND IT IS EASY TO GET BACKWARDS. A
    # front-door arrival is BY DEFINITION somebody we have never seen, so it
    # lands in the `if not user` branch a few lines below, which returns 200
    # and stops. Parsing the token after the lookup would therefore attribute
    # every arrival the link ever produces to nothing, forever, while looking
    # completely correct in the diff -- a key that is sent, accepted and never
    # logged, which is FD-8's shape and four months of it.
    #
    # It is also stripped here rather than inside a command branch, so every
    # path below sees the message the user actually typed.
    wa_source, message_body = parse_wa_source(message_body)
    if wa_source:
        # Source names are channel labels we choose, never user data, so they
        # are safe to log in the clear. The number is hashed, as everywhere.
        logger.info("acquisition source=%s wa=%s", wa_source, hash_phone(from_number))

    # --- Look up user ---
    user = get_user_by_whatsapp(from_number)

    if wa_source and user and not user.get("acquisition_source"):
        # Only set once. The first touch is the one that earned the arrival;
        # overwriting on a later visit would credit the wrong channel. Same
        # rule as the Telegram side, and the same reason.
        try:
            update_user(user["user_id"], {"acquisition_source": wa_source})
        except Exception as exc:
            logger.warning("acquisition source store failed: %s", exc)

    if not user:
        logger.warning("No user found for WhatsApp number: %s", hash_phone(from_number))
        # A STRANGER WHO TAPPED OUR OWN LINK IS NOT AN ERROR, and this branch
        # used to treat them as one: "your account isn't set up yet, visit
        # relayshield.net". Bouncing somebody to a website one message after
        # they opened a chat is worse than having no link at all -- they came
        # here to ask about a thing, and we answered with homework.
        #
        # IT CAN NOW RUN A CHECK FOR THEM, which is what turns this from a
        # signup wall into a product. If the first thing they sent is a link or
        # a wallet address, answer it before saying anything about ourselves:
        # they came here to ask about a thing, and an answer is a better
        # introduction than a description.
        verdict = keyless_check(message_body)
        if verdict:
            send_whatsapp(
                from_number,
                verdict + "\n\n"
                "\u2014\n"
                "Checked free by *RelayShield*, no account needed. Send another "
                "link or wallet address any time.\n\n"
                "We also watch your email, phone and wallets for breaches, "
                "infostealer logs and SIM-swap attempts, and alert you here. "
                "Set that up at *relayshield.net*.",
                account_sid, auth_token, twilio_from,
            )
            return {"statusCode": 200, "body": "Keyless check served"}

        # Nothing checkable in the message. Name the capability first and put
        # the signup last: leading with a wall is what this branch used to do.
        send_whatsapp(
            from_number,
            "👋 *RelayShield*\n\n"
            "*Send me a link or a wallet address* and I will check it, free, "
            "with no account. I will never tell you something is safe, only "
            "that nothing is known against it, because an absence of evidence "
            "is not proof.\n\n"
            "We also monitor your email, phone and wallets for breaches, "
            "infostealer logs and SIM-swap attempts, and alert you here the "
            "moment something surfaces. Set that up at *relayshield.net*.",
            account_sid, auth_token, twilio_from,
        )
        return {"statusCode": 200, "body": "No user found"}

    onboarding_state = user.get("onboarding_state", STATE_ACTIVE)

    # --- Log last inbound timestamp — used by monitor Lambdas to assess window state ---
    try:
        dynamodb.Table(USERS_TABLE).update_item(
            Key={"user_id": user["user_id"]},
            UpdateExpression="SET last_wa_inbound = :ts",
            ExpressionAttributeValues={":ts": datetime.now(timezone.utc).isoformat()},
        )
    except Exception as exc:
        logger.warning("Failed to update last_wa_inbound user_id=%s: %s", user.get("user_id"), exc)

    # --- Handle quick-reply button taps ---
    # ButtonPayload is set when the user taps a quick-reply button on a
    # Content API template message. ACK = acknowledge receipt (✓ Got it
    # button) — log and confirm, no further action.
    if button_payload == "ACK":
        logger.info("ACK button tap from user_id=%s", user.get("user_id"))
        account_sid, auth_token, twilio_from = get_twilio_credentials()
        send_whatsapp(from_number, "✓ Got it — your alerts are active.", account_sid, auth_token, twilio_from)
        return {"statusCode": 200, "body": ""}

    if button_payload in WA_MENU_COMMAND_IDS:
        # Some quick-reply-style templates do set ButtonPayload to the id —
        # route those exactly like the user having typed the bare command.
        logger.info("Button tap payload=%s from user_id=%s", button_payload, user.get("user_id"))
        message_body = button_payload

    # --- Handle list-picker taps ---
    # Confirmed via Twilio's Messages API on 2026-07-16 (fetched the actual
    # inbound message bodies after a live test): tapping a twilio/list-picker
    # item arrives as plain Body = the item's `id` field — NOT via
    # ButtonPayload (that param is empty for this content type; it's a
    # quick-reply-only mechanism). E.g. tapping "More commands" sent
    # Body="MORE_DOMAIN_2" directly. Bare commands (SCAN, SWEEP, etc.) work
    # because their id equals the command name, so they flow through the
    # normal body-matching dispatch below with no special handling needed —
    # only the "More commands" pagination id needs its own parse here.
    menu_more_match = re.match(r"^MORE_([A-Z]+)_(\d+)$", message_body.strip().upper())
    if menu_more_match:
        menu_tier_key = menu_more_match.group(1).lower()
        menu_page = int(menu_more_match.group(2))
        if menu_tier_key in WA_MENU_PAGES:
            logger.info("Menu pagination tap page=%d tier=%s user_id=%s", menu_page, menu_tier_key, user.get("user_id"))
            send_wa_menu(from_number, menu_tier_key, account_sid, auth_token, twilio_from, page=menu_page)
            return {"statusCode": 200, "body": ""}

    # --- Clear SMS fallback flag — inbound message proves WhatsApp session is active ---
    if user.get("pending_sms_fallback"):
        try:
            dynamodb.Table(USERS_TABLE).update_item(
                Key={"user_id": user["user_id"]},
                UpdateExpression="REMOVE pending_sms_fallback, pending_sms_fallback_at",
            )
        except Exception as exc:
            logger.warning("Failed to clear pending_sms_fallback: %s", exc)

    # --- Route by state ---
    if onboarding_state == STATE_EMAIL_1:
        result = handle_awaiting_email_1(user, message_body, twilio_creds)

    elif onboarding_state == STATE_MORE_EMAILS:
        result = handle_awaiting_more_emails(user, message_body, twilio_creds)

    elif onboarding_state == STATE_PASSWORD_MANAGER:
        result = handle_awaiting_password_manager(user, message_body, twilio_creds)

    elif onboarding_state == STATE_SIMSWAP_CONSENT:
        result = handle_awaiting_simswap_consent(user, message_body, twilio_creds)

    elif onboarding_state == STATE_EMP_EMAIL_1:
        result = handle_employee_email_1(user, message_body, twilio_creds)

    elif onboarding_state == STATE_EMP_MORE_EMAILS:
        result = handle_employee_more_emails(user, message_body, twilio_creds)

    elif onboarding_state in (STATE_ACTIVE, STATE_EMP_ACTIVE):
        result = handle_active_message(
            user, message_body, twilio_creds,
            media_info={
                "num_media": num_media,
                "media_url": media_url,
                "media_content_type": media_content_type,
            },
            forward_origin=forward_origin,
        )

    else:
        # Unrecognised state (e.g. manually-provisioned accounts with state="DONE").
        # Treat as ACTIVE so all commands work rather than silently dropping the message.
        logger.warning(
            "Unknown onboarding_state '%s' for user_id=%s — routing as ACTIVE",
            onboarding_state, user.get("user_id"),
        )
        result = handle_active_message(
            user, message_body, twilio_creds,
            media_info={
                "num_media": num_media,
                "media_url": media_url,
                "media_content_type": media_content_type,
            },
            forward_origin=forward_origin,
        )

    logger.info(
        "Handled message from=%s state=%s result=%s",
        hash_phone(from_number), onboarding_state, result,
    )

    # Twilio expects a 200 with TwiML or empty body
    return {"statusCode": 200, "body": ""}
