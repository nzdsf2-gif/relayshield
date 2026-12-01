"""
RelayShield MSP Weekly Digest

Sends a weekly threat intelligence summary to TI subscribers ($499/$999/mo)
showing what RelayShield detected this week — proving ongoing value and surfacing
trends that inform their client conversations.

Delivered via: SES email to the subscriber's registered email address.

Digest includes:
  • Total IOC corpus size and new IOCs added this week
  • Top malware families active this week (by ThreatFox/MalwareBazaar hits)
  • Ransomware groups active this week (from ransomwatch victim list)
  • Pre-ransomware credential counts
  • Threat actor attribution highlights
  • New infostealer families detected

Architecture:
  EventBridge cron (Mondays 09:00 UTC — after intel-feed daily run)
  → Lambda (this file)
      → Scan relayshield_api_keys for intel_access=True subscribers
      → Aggregate stats from relayshield_intel_iocs + relayshield_intel_ransomware
      → Send branded HTML email via SES

Secrets:
  relayshield/telegram_bot_token — for admin digest notification
"""

import json
import logging
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

INTEL_IOCS_TABLE    = "relayshield_intel_iocs"
RANSOMWARE_TABLE    = "relayshield_intel_ransomware"
API_KEYS_TABLE      = "relayshield_api_keys"
FROM_EMAIL          = "noreply@relayshield.net"
TG_SECRET_NAME      = "relayshield/telegram_bot_token"
ADMIN_CHAT_ID       = int(os.environ.get("ADMIN_CHAT_ID", "1729226804"))

# IOC scan budget (see _aggregate_ioc_stats). 8 parallel segments; the scan may
# use at most half the remaining time, or all but SCAN_RESERVE_S, whichever is
# larger. SEND_MIN_REMAINING_S: stop claiming new subscribers below this, so the
# loop ends cleanly (200, no retries) and a re-invoke only sends to the rest.
SCAN_SEGMENTS          = 8
SCAN_RESERVE_S         = 60
SCAN_DEFAULT_BUDGET_S  = 240
SEND_MIN_REMAINING_S   = 15

# Threat actor map (mirrors relayshield_api.py)
THREAT_ACTOR_MAP = {
    "qakbot": "TA505", "emotet": "TA542 (Mealybug)", "trickbot": "Wizard Spider",
    "dridex": "Evil Corp", "icedid": "Shatak (TA551)", "bumblebee": "Exotic Lily",
    "lummac2": "Multiple actors (MaaS)", "redline": "Multiple actors (MaaS)",
    "pikabot": "Water Curupira", "bazarloader": "Wizard Spider",
    "clearfake": "SocGholish operators", "cobalt_strike": "Multiple (post-exploitation)",
}

_secrets  = boto3.client("secretsmanager", region_name="us-east-1")
_dynamodb = boto3.resource("dynamodb",      region_name="us-east-1")
_ses      = boto3.client("ses",             region_name="us-east-1")

# ---------------------------------------------------------------------------
# Send idempotency (per-user, per-period markers)
# ---------------------------------------------------------------------------
# A second invocation for the same period must not re-send. Before sending
# to a user, claim a marker in relayshield_send_markers with a conditional
# write; only the invocation that wins the claim sends. The ci.import-probe
# guard above is layer one (probe); this is the durable layer two.

SEND_MARKERS_TABLE = "relayshield_send_markers"
SEND_TYPE = "msp-weekly"
MARKER_TTL_SECONDS = 120 * 24 * 3600  # 120 days


def _claim_send_marker(marker_id: str, user_id: str, period: str) -> bool:
    """Claim the marker for (user, period). True if this invocation owns the send."""
    now = datetime.now(timezone.utc)
    try:
        _dynamodb.Table(SEND_MARKERS_TABLE).put_item(
            Item={
                "marker_id": marker_id,
                "user_id": user_id,
                "send_type": SEND_TYPE,
                "period": period,
                "status": "claimed",
                "claimed_at": now.isoformat(),
                "expires_at": int(now.timestamp()) + MARKER_TTL_SECONDS,
            },
            ConditionExpression="attribute_not_exists(marker_id)",
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            logger.info("Send marker already claimed marker_id=%s — skipping.", marker_id)
            return False
        raise


def _mark_send_sent(marker_id: str, message_id: str = "") -> None:
    """Mark a claimed marker as sent. Best effort; a failure here does not resend."""
    try:
        _dynamodb.Table(SEND_MARKERS_TABLE).update_item(
            Key={"marker_id": marker_id},
            UpdateExpression="SET #st = :sent, sent_at = :now, message_id = :mid",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":sent": "sent",
                ":now": datetime.now(timezone.utc).isoformat(),
                ":mid": message_id,
            },
        )
    except Exception as exc:
        logger.warning("Failed to mark send marker sent marker_id=%s: %s", marker_id, exc)


def _tg_token() -> str:
    raw = _secrets.get_secret_value(SecretId=TG_SECRET_NAME)["SecretString"]
    return json.loads(raw)["telegram_bot_token"]


def _send_telegram(chat_id: int, text: str) -> None:
    import urllib.request
    token = _tg_token()
    url   = f"https://api.telegram.org/bot{token}/sendMessage"
    body  = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}).encode()
    req   = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception as exc:
        logger.warning("Telegram digest notify failed: %s", exc)


# ---------------------------------------------------------------------------
# Stats aggregation
# ---------------------------------------------------------------------------

def _week_start() -> str:
    """ISO timestamp for 7 days ago."""
    return (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()


def _remaining_s(context) -> float | None:
    """Seconds of Lambda time left, or None when there is no context (tests, local runs)."""
    getter = getattr(context, "get_remaining_time_in_millis", None)
    if not callable(getter):
        return None
    try:
        return getter() / 1000.0
    except Exception:
        return None


def _scan_budget_s(context) -> float:
    """How long the IOC scan may run. Never the whole invocation: the ransomware
    scan, subscriber lookup, SES sends and the Telegram note still have to fit."""
    left = _remaining_s(context)
    if left is None:
        return SCAN_DEFAULT_BUDGET_S
    return max(left * 0.5, left - SCAN_RESERVE_S)


def _scan_segment(client, segment: int, week_ago: str, deadline: float) -> dict:
    """One parallel-scan segment of the IOC table. Never raises: a segment that
    throttles or errors is reported as incomplete, with whatever it counted."""
    malware_counter: Counter = Counter()
    source_counter:  Counter = Counter()
    total = 0
    complete = True
    kwargs = {
        "TableName": INTEL_IOCS_TABLE,
        "FilterExpression": "seen_ts >= :w",
        "ExpressionAttributeValues": {":w": week_ago},
        "ProjectionExpression": "malware, channel",
        "Segment": segment,
        "TotalSegments": SCAN_SEGMENTS,
    }
    try:
        while True:
            if time.monotonic() >= deadline:
                complete = False
                break
            resp = client.scan(**kwargs)
            items = resp.get("Items", [])
            total += len(items)
            for item in items:
                m = (item.get("malware") or "").strip()
                s = (item.get("channel") or "unknown").strip()
                if m and m not in ("None", "n/a", ""):
                    # Split compound tags
                    for family in m.split(","):
                        family = family.strip().lower()
                        if family and family not in ("none", "n/a", "opendir", "elf", "rat",
                                                      "encoded", "ascii", "sh", "apk"):
                            malware_counter[family] += 1
                if s:
                    source_counter[s] += 1
            last = resp.get("LastEvaluatedKey")
            if not last:
                break
            kwargs["ExclusiveStartKey"] = last
    except Exception as exc:  # noqa: BLE001 -- a partial digest beats no digest
        logger.warning("IOC scan segment %d failed: %s", segment, exc)
        complete = False
    return {"total": total, "malware": malware_counter, "sources": source_counter,
            "complete": complete}


def _aggregate_ioc_stats(context=None) -> dict:
    """Scan recent IOCs for top malware families, source breakdown, total count.

    relayshield_intel_iocs is keyed (ioc_value HASH, seen_ts RANGE) with no index
    on seen_ts, so "seen in the last 7 days" can only be answered by reading the
    whole table. That used to run as one sequential scan and, as the table grew
    past 3 million rows, outran the Lambda timeout: every Monday run failed and
    was retried twice (2026-11-30). It is now a parallel scan under a time
    budget. If the budget runs out the result is returned flagged
    `scan_complete: False` and the email says so, instead of the function timing
    out and sending nothing. The durable fix is a precomputed weekly counter
    written at ingest time, which this file cannot do on its own."""
    table    = _dynamodb.Table(INTEL_IOCS_TABLE)
    week_ago = _week_start()
    deadline = time.monotonic() + _scan_budget_s(context)
    client   = _dynamodb.meta.client

    with ThreadPoolExecutor(max_workers=SCAN_SEGMENTS) as pool:
        results = list(pool.map(
            lambda seg: _scan_segment(client, seg, week_ago, deadline),
            range(SCAN_SEGMENTS)))

    malware_counter: Counter = Counter()
    source_counter:  Counter = Counter()
    total_new = 0
    for r in results:
        total_new += r["total"]
        malware_counter.update(r["malware"])
        source_counter.update(r["sources"])
    segments_complete = sum(1 for r in results if r["complete"])
    scan_complete = segments_complete == SCAN_SEGMENTS
    if not scan_complete:
        logger.warning("IOC scan incomplete: %d of %d segments finished",
                       segments_complete, SCAN_SEGMENTS)

    top_malware  = malware_counter.most_common(10)
    top_sources  = source_counter.most_common(5)

    # Total corpus size (approximate via item count)
    try:
        total_corpus = table.item_count  # DynamoDB approximate count (updated every 6h)
    except Exception:
        total_corpus = 0

    return {
        "total_new_iocs":    total_new,
        "total_corpus":      total_corpus,
        "top_malware":       top_malware,
        "top_sources":       top_sources,
        "scan_complete":     scan_complete,
        "segments_complete": segments_complete,
    }


def _aggregate_ransomware_stats() -> dict:
    """Get ransomware victims listed this week."""
    table    = _dynamodb.Table(RANSOMWARE_TABLE)
    week_ago = _week_start()
    victims  = []
    groups:  Counter = Counter()

    kwargs = {
        "FilterExpression": Attr("ingested_at").gte(week_ago),
        "ProjectionExpression": "#d, #g, discovered",
        "ExpressionAttributeNames": {"#d": "domain", "#g": "group"},
    }
    while True:
        resp = table.scan(**kwargs)
        for item in resp.get("Items", []):
            victims.append({"domain": item.get("domain", ""), "group": item.get("group", "")})
            if item.get("group"):
                groups[item["group"]] += 1
        last = resp.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last

    return {
        "new_victims":   len(victims),
        "victims":       victims[:10],   # cap for email length
        "active_groups": groups.most_common(5),
    }


# ---------------------------------------------------------------------------
# Email rendering
# ---------------------------------------------------------------------------

PARTIAL_NOTE = ("This week's full scan did not finish in time, so the new IOC count is a "
                "lower bound and the malware table reflects the part that was scanned.")


def _new_iocs_label(stats: dict) -> str:
    """The new-IOC count, with a trailing + when the scan did not finish."""
    return f"{stats['total_new_iocs']:,}" + ("" if stats.get("scan_complete", True) else "+")


def _build_html(stats: dict, ransomware: dict, week_label: str) -> str:
    partial_html = "" if stats.get("scan_complete", True) else (
        f"<p style='color:#92400e;background:#fffbeb;border:1px solid #fde68a;"
        f"border-radius:6px;padding:8px 12px;font-size:0.85rem;margin:0 0 24px'>"
        f"{PARTIAL_NOTE}</p>")
    malware_rows = "".join(
        f"<tr><td style='padding:6px 12px;border-bottom:1px solid #e5e7eb'>{fam}</td>"
        f"<td style='padding:6px 12px;border-bottom:1px solid #e5e7eb;text-align:right'>{cnt}</td>"
        f"<td style='padding:6px 12px;border-bottom:1px solid #e5e7eb;color:#6b7280;font-size:0.85em'>"
        f"{THREAT_ACTOR_MAP.get(fam, '')}</td></tr>"
        for fam, cnt in stats["top_malware"]
    )
    victim_rows = "".join(
        f"<tr><td style='padding:6px 12px;border-bottom:1px solid #e5e7eb'>{v['domain']}</td>"
        f"<td style='padding:6px 12px;border-bottom:1px solid #e5e7eb;color:#dc2626'>{v['group']}</td></tr>"
        for v in ransomware["victims"]
    )
    ransomware_section = f"""
    <h2 style='color:#0f1f3d;font-size:1rem;margin:24px 0 8px'>🦠 Ransomware Activity</h2>
    <p style='color:#374151;margin:0 0 8px'>{ransomware['new_victims']} new victim listing(s) this week.</p>
    {'<table style="width:100%;border-collapse:collapse;font-size:0.9rem"><thead><tr><th style="text-align:left;padding:6px 12px;background:#f3f4f6">Domain</th><th style="text-align:left;padding:6px 12px;background:#f3f4f6">Group</th></tr></thead><tbody>' + victim_rows + '</tbody></table>' if ransomware['victims'] else '<p style="color:#6b7280">No new victim listings this week.</p>'}
    """ if ransomware["new_victims"] > 0 else ""

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f9fafb;margin:0;padding:24px">
<div style="max-width:640px;margin:0 auto;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.1)">
  <div style="background:#0f1f3d;padding:24px 32px">
    <div style="color:#00b5a5;font-size:1.4rem;font-weight:700">RelayShield</div>
    <div style="color:#a0b4cc;font-size:0.9rem;margin-top:4px">Weekly Threat Intelligence Digest — {week_label}</div>
  </div>
  <div style="padding:28px 32px">
    <h2 style="color:#0f1f3d;font-size:1rem;margin:0 0 16px">📊 IOC Corpus</h2>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:24px">
      <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:16px;text-align:center">
        <div style="font-size:1.6rem;font-weight:700;color:#15803d">{_new_iocs_label(stats)}</div>
        <div style="color:#6b7280;font-size:0.85rem">New IOCs this week</div>
      </div>
      <div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:8px;padding:16px;text-align:center">
        <div style="font-size:1.6rem;font-weight:700;color:#1d4ed8">{stats['total_corpus']:,}</div>
        <div style="color:#6b7280;font-size:0.85rem">Total corpus</div>
      </div>
    </div>
    {partial_html}

    <h2 style="color:#0f1f3d;font-size:1rem;margin:0 0 8px">🦠 Top Malware Families</h2>
    <table style="width:100%;border-collapse:collapse;font-size:0.9rem;margin-bottom:24px">
      <thead><tr>
        <th style="text-align:left;padding:6px 12px;background:#f3f4f6">Family</th>
        <th style="text-align:right;padding:6px 12px;background:#f3f4f6">IOCs</th>
        <th style="text-align:left;padding:6px 12px;background:#f3f4f6">Threat Actor</th>
      </tr></thead>
      <tbody>{malware_rows if malware_rows else '<tr><td colspan="3" style="padding:12px;color:#6b7280;text-align:center">No malware-tagged IOCs this week</td></tr>'}</tbody>
    </table>

    {ransomware_section}

    <div style="margin-top:24px;padding:16px;background:#f8fafc;border-radius:8px;border-left:4px solid #00b5a5">
      <div style="font-size:0.85rem;color:#374151">
        <strong>Query your IOC feed:</strong> POST /v1/intel/telegram with any domain, IP, email, or phone.<br>
        <strong>STIX/TAXII:</strong> GET /v1/intel/taxii/collections/iocs/objects/ for SIEM ingestion.<br>
        <strong>Ransomware risk:</strong> POST /v1/metered/ransomware-risk for per-domain victim + pre-credential check.
      </div>
    </div>
  </div>
  <div style="padding:16px 32px;background:#f9fafb;border-top:1px solid #e5e7eb;font-size:0.8rem;color:#9ca3af;text-align:center">
    RelayShield — relayshield.net · Unsubscribe: reply with UNSUBSCRIBE
  </div>
</div></body></html>"""


def _build_text(stats: dict, ransomware: dict, week_label: str) -> str:
    malware_lines = "\n".join(
        f"  {fam}: {cnt} IOCs{' — ' + THREAT_ACTOR_MAP[fam] if fam in THREAT_ACTOR_MAP else ''}"
        for fam, cnt in stats["top_malware"]
    )
    victim_lines = "\n".join(
        f"  {v['domain']} — {v['group']}" for v in ransomware["victims"]
    )
    return f"""RelayShield Weekly Threat Intelligence Digest — {week_label}

IOC CORPUS
  New this week: {_new_iocs_label(stats)}
  Total corpus: {stats['total_corpus']:,}
{'  Note: ' + PARTIAL_NOTE if not stats.get('scan_complete', True) else ''}

TOP MALWARE FAMILIES
{malware_lines or '  None detected this week'}

RANSOMWARE ACTIVITY ({ransomware['new_victims']} new victims)
{victim_lines or '  No new victim listings'}

Query your feed: POST /v1/intel/telegram
STIX/TAXII: GET /v1/intel/taxii/collections/iocs/objects/
Ransomware risk: POST /v1/metered/ransomware-risk

— RelayShield (relayshield.net)
"""


# ---------------------------------------------------------------------------
# Subscriber lookup + email send
# ---------------------------------------------------------------------------

def _get_ti_subscribers() -> list[dict]:
    """Return all active TI subscribers (intel_access=True)."""
    table = _dynamodb.Table(API_KEYS_TABLE)
    subs  = []
    kwargs = {"FilterExpression": Attr("intel_access").eq(True)}
    while True:
        resp = table.scan(**kwargs)
        subs.extend(resp.get("Items", []))
        last = resp.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last
    return subs


def _send_digest_email(email: str, subject: str, html: str, text: str) -> bool:
    try:
        _ses.send_email(
            Source=FROM_EMAIL,
            Destination={"ToAddresses": [email]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Text": {"Data": text,  "Charset": "UTF-8"},
                    "Html": {"Data": html,  "Charset": "UTF-8"},
                },
            },
        )
        return True
    except Exception as exc:
        logger.error("Digest email failed email=%s: %s", email, exc)
        return False


# ---------------------------------------------------------------------------
# Lambda handler
# ---------------------------------------------------------------------------

def lambda_handler(event, context):
    # ci.import-probe guard: the Deploy Changed Lambdas smoke step
    # invokes every deployed function with {"source": "ci.import-probe"}.
    # Without this early return the probe sends a real message to all
    # subscribers. Mirrors the guard in relayshield_intel_feed.py.
    if isinstance(event, dict) and event.get("source") == "ci.import-probe":
        logger.info("ci.import-probe: module imported, returning without sending")
        return {"statusCode": 200, "probe": "ok"}
    logger.info("MSP weekly digest starting")
    week_label = datetime.now(timezone.utc).strftime("Week of %B %d, %Y")
    # Idempotency period: ISO year-week (e.g. 2026-W45).
    _iso = datetime.now(timezone.utc).isocalendar()
    period = f"{_iso[0]}-W{_iso[1]:02d}"
    subject    = f"RelayShield Weekly TI Digest — {datetime.now(timezone.utc).strftime('%b %d')}"

    stats      = _aggregate_ioc_stats(context)
    ransomware = _aggregate_ransomware_stats()
    html       = _build_html(stats, ransomware, week_label)
    text       = _build_text(stats, ransomware, week_label)

    subscribers = _get_ti_subscribers()
    sent = 0
    stopped_early = False
    for sub in subscribers:
        left = _remaining_s(context)
        if left is not None and left < SEND_MIN_REMAINING_S:
            # Out of time. Stop BEFORE claiming a marker, so the unsent
            # subscribers stay unclaimed and a re-invoke sends only to them.
            stopped_early = True
            logger.warning("Digest send stopped early: %.0fs left", left)
            break
        email = sub.get("developer_email") or sub.get("email", "")
        if email and "@" in email:
            # Idempotency: claim the per-subscriber, per-week marker
            # before sending. Only the invocation that wins the claim sends.
            marker_id = f"msp-weekly#{email}#{period}"
            try:
                claimed = _claim_send_marker(marker_id, email, period)
            except Exception as exc:
                logger.error("Send marker claim failed email=%s: %s", email, exc)
                continue
            if not claimed:
                continue
            if _send_digest_email(email, subject, html, text):
                _mark_send_sent(marker_id)
                sent += 1
                logger.info("Digest sent to %s", email)

    summary = (
        f"📊 *MSP Weekly Digest sent*\n\n"
        f"Week: {week_label}\n"
        f"Subscribers notified: {sent}/{len(subscribers)}\n"
        f"New IOCs this week: {_new_iocs_label(stats)}\n"
        f"Ransomware victims: {ransomware['new_victims']}\n"
        f"Top family: {stats['top_malware'][0][0] if stats['top_malware'] else 'none'}\n"
        + ("" if stats["scan_complete"] else
           f"⚠️ IOC scan PARTIAL: {stats['segments_complete']}/{SCAN_SEGMENTS} segments finished\n")
        + ("⚠️ Send stopped early (out of time), re-invoke to finish the rest\n" if stopped_early else "")
        + f"\n_RelayShield — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}_"
    )
    _send_telegram(ADMIN_CHAT_ID, summary)

    return {
        "statusCode":    200,
        "sent":          sent,
        "subscribers":   len(subscribers),
        "new_iocs":      stats["total_new_iocs"],
        "new_victims":   ransomware["new_victims"],
        "scan_complete": stats["scan_complete"],
        "stopped_early": stopped_early,
    }

# Deployed by deploy_lambdas.yml from 2026-12-01 (previously hand-deployed).
