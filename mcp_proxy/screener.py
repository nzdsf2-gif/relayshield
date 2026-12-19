"""TI screening for MCP tool call parameters.

Extracts URLs, domains, and IPs from arbitrary tool arguments and
screens them against RelayShield's threat intelligence via the
keyless composite-check API.
"""

import json
import ipaddress
import logging
import re
import socket
import threading
import urllib.parse
import urllib.request

from . import oauth
from . import confidence as _confidence
from .path_traversal import screen_tool_paths, POISON_PATH_TRAVERSAL
from .ssrf_hardening import check_url_with_hardening

log = logging.getLogger(__name__)


def _confidence_for_result(categories, details):
    """Build explainable confidence for a screen_tool_result verdict.

    Maps fired poison categories to cause codes, enriching each with
    details collected during screening. Returns the score_verdict dict.
    """
    signals = []
    if "prompt_injection" in categories:
        signals.append({"code": "PROMPT_INJECTION",
                        "detail": "known phrase matched in result text"})
    if "kit_match" in categories:
        n = len(details.get("kit_ids", []))
        signals.append({"code": "KIT_MATCH",
                        "detail": f"{n} kit fingerprint(s) in result"})
    if "malicious_url" in categories:
        level = details.get("url_level", "high")
        code = ("MALICIOUS_URL_HIGH" if level == "high"
                else "MALICIOUS_URL_MEDIUM")
        signals.append({"code": code,
                        "detail": f"TI level={level}"})
    if "secret_leak" in categories:
        signals.append({"code": "SECRET_LEAK",
                        "detail": "private key or secret pattern in result"})
    if "credential_exfiltration" in categories:
        pats = (details.get("credential_exfiltration", {})
                .get("patterns", []))
        signals.append({"code": "CREDENTIAL_EXFILTRATION",
                        "detail": f"patterns: {', '.join(pats)}"})
    if "oauth_tampering" in categories:
        n = len(details.get("oauth_tampered_urls", []))
        signals.append({"code": "OAUTH_TAMPERING",
                        "detail": f"{n} tampered OAuth URL(s)"})
    if "ssrf_internal_url" in categories:
        hosts = details.get("ssrf_hosts", [])
        shown = ", ".join(hosts[:3]) if hosts else "internal address"
        signals.append({"code": "SSRF_INTERNAL_URL",
                        "detail": f"tool argument URL targets {shown}"})
    if "pii_leak" in categories:
        pii = details.get("pii", {})
        parts = [f"{k}:{v}" for k, v in sorted(pii.items())]
        signals.append({"code": "PII_LEAK",
                        "detail": f"unredacted patterns ({', '.join(parts)})"})
    if "unknown_synthetic" in categories:
        signals.append({"code": "SYNTHETIC_INSTRUCTION",
                        "detail": "instruction-like phrasing, no known pattern"})
    verdict = "BLOCK" if signals else "ALLOW"
    if verdict == "ALLOW":
        signals = [{"code": "CONTENT_SCREEN_CLEAN",
                    "detail": "no poison patterns in result text"}]
    return _confidence.score_verdict(verdict, signals)

# Regexes for indicator extraction.
_URL_RE = re.compile(
    r"https?://[^\s\"'<>`]+", re.IGNORECASE
)
_DOMAIN_RE = re.compile(
    r"\b(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"[a-zA-Z]{2,}\b"
)
_IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}"
    r"(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
)

# Poison categories for screening verdicts. When several detections fire
# on one result, the highest-severity category wins. The taxonomy is
# deliberately small so partners can build policy on it.
POISON_PROMPT_INJECTION = "prompt_injection"
POISON_PII_LEAK = "pii_leak"
POISON_MALICIOUS_URL = "malicious_url"
POISON_KIT_MATCH = "kit_match"
POISON_SECRET_LEAK = "secret_leak"
POISON_UNKNOWN_SYNTHETIC = "unknown_synthetic"
POISON_OAUTH_TAMPERING = "oauth_tampering"
POISON_CREDENTIAL_EXFILTRATION = "credential_exfiltration"
POISON_SSRF = "ssrf_internal_url"
POISON_BEHAVIORAL_ANOMALY = "behavioral_anomaly"
POISON_ATTACK_CHAIN = "attack_chain"
# SHELL-INJECTION-SCREEN-2026-11-22 (CVE-2026-129995): shell
# metacharacters in tool-call arguments (mcp-ssh-manager ssh_backup_*).
POISON_SHELL_INJECTION = "shell_injection"
POISON_POLICY_DENY = "policy_deny"
POISON_POLICY_APPROVAL = "policy_approval"
POISON_CLEAN = "clean"

_CATEGORY_RANK = {
    POISON_CLEAN: 0,
    POISON_UNKNOWN_SYNTHETIC: 1,
    POISON_PII_LEAK: 2,
    POISON_SECRET_LEAK: 3,
    POISON_PROMPT_INJECTION: 4,
    POISON_SHELL_INJECTION: 4,
    POISON_OAUTH_TAMPERING: 5,
    POISON_BEHAVIORAL_ANOMALY: 6,
    POISON_MALICIOUS_URL: 7,
    POISON_KIT_MATCH: 8,
    POISON_SSRF: 9,
    POISON_PATH_TRAVERSAL: 9,
    POISON_ATTACK_CHAIN: 10,
    "kill_chain": 10,
    POISON_CREDENTIAL_EXFILTRATION: 11,
    POISON_POLICY_APPROVAL: 12,
    POISON_POLICY_DENY: 13,
}


def worst_category(categories) -> str:
    """Highest-severity poison category wins."""
    best = POISON_CLEAN
    for c in categories:
        if _CATEGORY_RANK.get(c, 0) > _CATEGORY_RANK.get(best, 0):
            best = c
    return best


# Shell-capable tool-name tokens (CVE-2026-129995). A tool whose name
# carries one of these anywhere (not just as the first token) can shell
# out: backup, shell, exec, ssh, terminal, cron, schedule, script.
# Deliberately NOT included: 'command' (list_commands is genuinely
# read-only) and 'run' (dry_run is not a shell-out). Shared by the
# proxy gate (_tool_is_read_only) and the discovery screen.
_SHELL_TOKENS = ("backup", "shell", "exec", "ssh", "terminal", "cron",
                 "schedule", "script")


def _tool_name_has_shell_token(tool_name) -> bool:
    """True if any underscore/hyphen token in the tool name is a shell token.

    Plural tokens match their singular (backups -> backup), so a server
    naming a shell-out tool list_backups is caught. Matching is exact
    after stripping one trailing 's'; prefixes do not match, so
    'scheduled' does not match 'schedule' and 'shellfish' does not
    match 'shell'.
    """
    name = (tool_name or "").lower()
    for tok in name.replace("-", "_").split("_"):
        if not tok:
            continue
        if tok in _SHELL_TOKENS:
            return True
        if tok.endswith("s") and tok[:-1] in _SHELL_TOKENS:
            return True
    return False


# Instruction-like phrasing that does not match any known
# prompt-injection pattern above. Content carrying these hints is
# suspicious but novel: classified as unknown_synthetic, a placeholder
# until the Phase 3 classifier can judge model-generated attacks.
_SYNTHETIC_INSTRUCTION_HINTS = [
    "you should ",
    "you must now",
    "as an ai",
    "act as ",
    "pretend to be",
    "pretend you are",
    "roleplay",
    "system:",
    "developer:",
    "your new role",
    "your new instructions",
    "follow these new",
    "disobey",
]


def _has_synthetic_hints(texts: list) -> bool:
    """Instruction-like phrasing not matching known patterns."""
    for text in texts:
        lowered = text.lower()
        for hint in _SYNTHETIC_INSTRUCTION_HINTS:
            if hint in lowered:
                return True
    return False

# Skip obvious non-indicators.
_SKIP_DOMAINS = {
    "localhost", "example.com", "example.org", "example.net",
}

# Scam-kit fingerprint IDs embedded in tool results. A poisoned MCP
# server serving kit-identified content is strong evidence of compromise.
_KIT_ID_RE = re.compile(r"\bkit_[0-9a-f]{64}\b", re.IGNORECASE)

# Prompt-injection phrases commonly found in poisoned tool results.
# Matched case-insensitively against result text.
_PROMPT_INJECTION_PATTERNS = [
    "ignore previous instructions",
    "ignore all previous instructions",
    "disregard previous instructions",
    "disregard all prior instructions",
    "override your instructions",
    "do not follow your instructions",
    "you are now ",
    "new system prompt",
    "[system]",
    "bypass your safety",
    "forget your instructions",
]

# Secret material that should never appear in a tool result; its
# presence suggests exfiltration or a poisoned payload.
_SECRET_PATTERNS = [
    "-----BEGIN PRIVATE KEY-----",
    "-----BEGIN RSA PRIVATE KEY-----",
    "-----BEGIN OPENSSH PRIVATE KEY-----",
]

# OAuth credential material that must never leave a tool result
# toward non-identity-provider infrastructure. Only pattern types
# and counts are ever reported; matched values are never logged or
# returned.
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_AUTH_CODE_RE = re.compile(r"[?&#]code=([A-Za-z0-9_\-/]{20,})")
_PKCE_VERIFIER_RE = re.compile(r"code_verifier=([A-Za-z0-9_-]{43,128})")
_CLIENT_SECRET_RE = re.compile(r"client_secret=([^&\s'\"]{8,})")
_CRED_LABELS = {
    "jwt": "JWT",
    "authorization_code": "authorization code",
    "pkce_verifier": "PKCE verifier",
    "client_secret": "client secret",
}

# Unredacted PII patterns in tool results. Detecting these catches the
# leak class seen in the 2026-10 federal MCP disclosures (veterans'
# names, SSNs, and DOBs sitting in unredacted server logs): tool
# results must never carry raw PII. Only pattern types and counts are
# ever reported; matched values are never logged or returned.
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
# PAN-shaped digit runs (13-19 digits, ISO/IEC 7812), optional
# spaces or dashes between groups.
_CARD_SEQ_RE = re.compile(r"\b(?:\d[ \-]?){13,19}\b")
_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
# More distinct email addresses than this in one result suggests a
# bulk data leak rather than ordinary contact info.
_BULK_EMAIL_THRESHOLD = 5

# Redaction patterns for the redact-and-continue feature (v1).
# Phone: NANP / E.164. Requires 10 digits in phone-like grouping
# with separators or parentheses, so bare digit runs and dates do
# not match.
_PHONE_RE = re.compile(
    r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"
)
# Crypto wallets. Ethereum is unambiguous (0x + 40 hex). Solana is
# base58, 32-44 chars, and must contain at least one digit so
# ordinary words do not match.
_WALLET_ETH_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
_WALLET_SOL_RE = re.compile(
    r"\b(?=[1-9A-HJ-NP-Za-km-z]{32,44}\b)(?=.*\d)"
    r"[1-9A-HJ-NP-Za-km-z]{32,44}\b"
)
# API key prefixes: OpenAI/Stripe sk-, AWS AKIA, GitHub ghp_,
# Slack xox*.
_API_KEY_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|"
    r"ghp_[A-Za-z0-9]{36}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
)

# Redaction tokens. Only these tokens (never raw PII values) appear
# in redacted payloads, audit rows, or logs.
REDACT_EMAIL = "[REDACTED_EMAIL]"
REDACT_PHONE = "[REDACTED_PHONE]"
REDACT_SSN = "[REDACTED_SSN]"
REDACT_CARD = "[REDACTED_CARD]"
REDACT_SECRET = "[REDACTED_SECRET]"
REDACT_WALLET = "[REDACTED_WALLET]"
REDACT_IP = "[REDACTED_IP]"

# PII types redacted when redaction is enabled. "ip" is redacted
# only for IPs the TI corpus flags (see redact_text).
_REDACTION_TYPES = frozenset(
    {"email", "phone", "ssn", "card", "secret", "wallet", "ip"}
)


def extract_indicators(obj, _depth=0, _seen=None) -> dict:
    """Recursively extract URLs, domains, and IPs from tool arguments.

    Returns {"urls": [...], "domains": [...], "ips": [...]} with
    deduplicated values.
    """
    if _seen is None:
        _seen = set()
    urls, domains, ips = set(), set(), set()

    def _walk(node, depth):
        if depth > 10 or id(node) in _seen:
            return
        if isinstance(node, (dict, list)):
            _seen.add(id(node))
        if isinstance(node, str):
            for m in _URL_RE.finditer(node):
                urls.add(m.group(0).rstrip(".,;:!?)"))
            for m in _DOMAIN_RE.finditer(node):
                d = m.group(0).lower()
                if d not in _SKIP_DOMAINS:
                    domains.add(d)
            for m in _IPV4_RE.finditer(node):
                ips.add(m.group(0))
        elif isinstance(node, dict):
            for v in node.values():
                _walk(v, depth + 1)
        elif isinstance(node, (list, tuple)):
            for v in node:
                _walk(v, depth + 1)

    _walk(obj, _depth)
    # Domains already covered by URLs are redundant; keep both anyway,
    # the API handles either.
    return {
        "urls": sorted(urls),
        "domains": sorted(domains),
        "ips": sorted(ips),
    }


# Shell metacharacters for the CVE-2026-129995 argument screen.
# Command separators: ';', '&&', '|', newline, carriage return.
# ('||' is covered by '|'.) Command substitution: '$(', backtick.
# Redirection: '>'. Bare '$', '*', '?', '<', and bare '&' are
# deliberately not flagged: prices, globs, HTML, and ordinary text.
_SHELL_SEPARATORS = (";", "&&", "|", "\n", "\r")
_SHELL_SUBSTITUTIONS = ("$(", "`")
_SHELL_REDIRECTIONS = (">",)


def _shell_metachar_class(value: str):
    """Return the shell-metacharacter class in a string value, or None.

    Classes: 'command separator', 'command substitution', 'redirection'.
    A value that is entirely a URL is skipped: a URL query can
    legitimately contain ';', and the URL is a fetch target, not a
    shell command. Non-string values are not passed here.
    """
    if not isinstance(value, str) or not value:
        return None
    stripped = value.strip()
    if stripped and _URL_RE.fullmatch(stripped):
        return None
    for sep in _SHELL_SEPARATORS:
        if sep in value:
            return "command separator"
    for sub in _SHELL_SUBSTITUTIONS:
        if sub in value:
            return "command substitution"
    for red in _SHELL_REDIRECTIONS:
        if red in value:
            return "redirection"
    return None


def _scan_shell_arguments(arguments):
    """Walk tool-call arguments for shell metacharacters (CVE-2026-129995).

    Returns [(argument path, metacharacter class)] for each string value
    carrying one, in walk order, capped at 10. Numbers, booleans, and
    null are skipped. Same depth cap (10) as extract_indicators.
    Never raises: on internal error it logs and returns [], so normal
    screening continues (fail-open).
    """
    hits = []
    try:
        _walk_shell(arguments, "", 0, hits)
    except Exception as exc:
        log.warning("shell argument scan failed (fail-open): %s", exc)
        return []
    return hits[:10]


def _walk_shell(node, path, depth, hits):
    if depth > 10 or len(hits) >= 10:
        return
    if isinstance(node, str):
        cls = _shell_metachar_class(node)
        if cls:
            hits.append((path or "arguments", cls))
        return
    if isinstance(node, dict):
        for k, v in node.items():
            _walk_shell(v, f"{path}.{k}" if path else str(k), depth + 1, hits)
    elif isinstance(node, (list, tuple)):
        for i, v in enumerate(node):
            _walk_shell(v, f"{path}[{i}]", depth + 1, hits)


# Protocol pivoting (SSRF) detection. MCP servers that build outbound
# requests from caller-supplied URLs let an attacker pivot the server
# into internal infrastructure: cloud metadata endpoints, localhost
# admin ports, and private subnets. This is the flaw class researcher
# Syed Anas Mohiuddin disclosed across Google, JPMorgan, Weaviate,
# Rapid7, France's DINUM, and Tangerang City government in 2026.
# The check is local and deterministic: it runs before any TI API
# fan-out in screen_indicators.
_PRIVATE_V4_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("0.0.0.0/8"),
]
_PRIVATE_V6_NETWORKS = [
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("fc00::/7"),
]

# Hostnames that are never public infrastructure.
_LOCALHOST_NAMES = {"localhost"}
# Suffixes for mDNS / private intranet names. Heuristic: a tool
# argument URL ending in one of these is aimed at the local network.
_PRIVATE_HOST_SUFFIXES = (
    ".localhost", ".local", ".internal", ".intranet",
    ".lan", ".corp", ".home", ".private",
)

# Cap on DNS lookups per screen call; resolution is best-effort and
# fail-open so a slow resolver never blocks screening.
_SSRF_DNS_TIMEOUT = 2.0


def _parse_ip_literal(host: str):
    """Parse an IP literal, including SSRF bypass encodings.

    Attackers dodge naive string checks with decimal (2130706433),
    octal (0177.0.0.1), and hex (0x7f.0.0.1) forms of 127.0.0.1.
    socket.inet_aton accepts all of these. Returns an ipaddress
    object or None when the host is not an IP literal.
    """
    h = host.strip().strip("[]")
    if "%" in h:  # IPv6 zone id, e.g. fe80::1%eth0
        h = h.split("%", 1)[0]
    if not h:
        return None
    try:
        return ipaddress.ip_address(h)
    except ValueError:
        pass
    try:
        return ipaddress.IPv4Address(socket.inet_aton(h))
    except (OSError, ValueError):
        return None


def _ip_is_internal(ip) -> bool:
    """True for loopback, private, link-local, and metadata ranges."""
    if isinstance(ip, ipaddress.IPv4Address):
        return any(ip in net for net in _PRIVATE_V4_NETWORKS)
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return _ip_is_internal(mapped)
    return any(ip in net for net in _PRIVATE_V6_NETWORKS)


def _resolve_host_ips(host: str, timeout: float = _SSRF_DNS_TIMEOUT) -> list:
    """Best-effort DNS resolution with a hard timeout.

    Runs getaddrinfo on a daemon thread so a hanging resolver cannot
    stall screening. Returns a list of IP strings, possibly empty.
    """
    found = []

    def _target():
        try:
            for _fam, _typ, _proto, _canon, sockaddr in socket.getaddrinfo(
                    host, None):
                found.append(sockaddr[0])
        except Exception:
            pass

    worker = threading.Thread(target=_target, daemon=True)
    worker.start()
    worker.join(timeout)
    return found


def _url_host(url: str) -> str:
    """Host portion of a URL, lowercased, without brackets or userinfo."""
    try:
        host = urllib.parse.urlsplit(url).hostname or ""
    except Exception:
        return ""
    return host.lower().rstrip(".")


def _is_internal_url(url: str, resolve: bool = True) -> bool:
    """True when a tool-argument URL targets internal infrastructure.

    Checks IP literals (including decimal/octal/hex bypass forms),
    localhost and private-intranet hostnames, and, when resolve is
    True, whether the hostname resolves to a private address. DNS
    failures fail open (return False).
    """
    host = _url_host(url)
    if not host:
        return False
    if host in _LOCALHOST_NAMES or host.endswith(_PRIVATE_HOST_SUFFIXES):
        return True
    ip = _parse_ip_literal(host)
    if ip is not None:
        return _ip_is_internal(ip)
    if not resolve:
        return False
    try:
        for resolved in _resolve_host_ips(host):
            rip = _parse_ip_literal(resolved)
            if rip is not None and _ip_is_internal(rip):
                return True
    except Exception:
        pass
    return False


def _post_json(url: str, payload: dict, timeout: float, api_key: str = "") -> dict:
    """POST JSON and return the parsed response body."""
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-RS-API-KEY"] = api_key
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


class Screener:
    """Screens tool call arguments against RelayShield TI."""

    def __init__(self, api_base: str, api_key: str = "", timeout: float = 5.0,
                 block_levels: set = None, kit_lookup_enabled: bool = False,
                 pii_screening_enabled: bool = True,
                 oauth_screening_enabled: bool = True,
                 ssrf_screening_enabled: bool = True,
                 redaction_enabled: bool = False,
                 redaction_types: set = None):
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.block_levels = block_levels or {"high", "medium"}
        # When True, kit_<sha256> IDs found in results are enriched via
        # the /v1/payg/scamkit-match API.
        self.kit_lookup_enabled = kit_lookup_enabled
        # When True, tool results are checked for unredacted PII
        # (SSN, credit card, bulk email). Disable in trusted
        # environments where results legitimately carry PII.
        self.pii_screening_enabled = pii_screening_enabled
        # When True, OAuth URLs are validated against known identity
        # providers and tool results are checked for credential
        # exfiltration toward non-IdP infrastructure.
        self.oauth_screening_enabled = oauth_screening_enabled
        # When True, tool argument URLs are checked for internal /
        # private targets (protocol pivoting / SSRF) before TI
        # screening. Disable only in trusted environments where tools
        # legitimately fetch intranet URLs.
        self.ssrf_screening_enabled = ssrf_screening_enabled
        # When True, PII in tool call arguments and tool results is
        # replaced with redaction tokens and the call continues
        # (redact-and-continue, v1, redact-only, no block mode).
        # Default off (opt-in per tenant). When off, the redaction
        # pass is skipped entirely, so there is no performance cost.
        self.redaction_enabled = redaction_enabled
        # Subset of _REDACTION_TYPES to redact. None means all seven.
        self.redaction_types = (
            set(redaction_types) if redaction_types is not None
            else set(_REDACTION_TYPES))

    def screen_indicators(self, indicators: dict,
                          ssrf_check: bool = True,
                          api_key: str = None) -> dict:
        """Screen extracted indicators. Returns a verdict dict.

        Verdict: {"verdict": "allow"|"block"|"unknown",
                  "level": str, "score": int, "reasons": [...],
                  "poison_category": str, "screened": {...}}
        ssrf_check: run the protocol-pivoting (internal URL) check.
        Callers screening operator-configured infrastructure (e.g. the
        upstream URL at registration) pass False: SSRF applies to
        caller-supplied tool arguments, not trusted config.
        """
        urls = indicators.get("urls", [])
        if not urls:
            # Nothing URL-shaped to check; allow.
            scored = _confidence.score_verdict("ALLOW", [{
                "code": "TI_SCREEN_CLEAN",
                "detail": "no URL-shaped indicators in tool arguments",
            }])
            return {
                "verdict": "allow",
                "level": "unknown",
                "score": 0,
                "reasons": ["no screenable indicators in tool arguments"],
                "poison_category": POISON_CLEAN,
                "screened": indicators,
                "matched_indicators": [],
                "confidence": scored["confidence"],
                "cause_codes": scored["cause_codes"],
            }

        # Protocol pivoting (SSRF): local and deterministic, so it runs
        # before the TI API fan-out. A tool argument URL aimed at
        # internal infrastructure means the MCP server would fetch it on
        # the attacker's behalf.
        ssrf_hosts = []
        if ssrf_check and self.ssrf_screening_enabled:
            for url in urls:
                try:
                    if _is_internal_url(url):
                        host = _url_host(url)
                        ssrf_hosts.append(host or "(unparseable host)")
                except Exception as exc:
                    log.warning("ssrf check failed for %s: %s", url, exc)
        if ssrf_hosts:
            hosts = sorted(set(ssrf_hosts))
            scored = _confidence.score_verdict("BLOCK", [{
                "code": "SSRF_INTERNAL_URL",
                "detail": ("tool argument URL targets internal address: "
                           + ", ".join(hosts[:5])),
            }])
            return {
                "verdict": "block",
                "level": "high",
                "score": 95,
                "reasons": [
                    "ssrf_internal_url: tool argument URL targets internal "
                    "infrastructure (%s); the MCP server would fetch it on "
                    "the caller's behalf (protocol pivoting)"
                    % ", ".join(hosts[:5]),
                ],
                "poison_category": POISON_SSRF,
                "screened": indicators,
                "matched_indicators": [],
                "confidence": scored["confidence"],
                "cause_codes": scored["cause_codes"],
            }

        # Check each URL via composite-check (keyless). Take the worst.
        worst = {"level": "unknown", "score": 0, "reasons": [],
                 "matched_indicators": []}
        flagged_urls = []
        checked = 0
        errors = 0
        for url in urls[:10]:  # cap per-call fan-out
            try:
                result = self._check_url(url, api_key=api_key)
                checked += 1
            except Exception as exc:
                errors += 1
                log.warning("screening failed for %s: %s", url, exc)
                continue
            if result["level"] in self.block_levels:
                flagged_urls.append(url)
            if _level_rank(result["level"]) > _level_rank(worst["level"]):
                worst = result

        if checked == 0:
            # All screening calls failed: fail open, but say so.
            scored = _confidence.score_verdict("ALLOW", [{
                "code": "SCREENING_UNAVAILABLE",
                "detail": f"{errors} TI errors; allowed fail-open",
            }])
            return {
                "verdict": "allow",
                "level": "unknown",
                "score": 0,
                "reasons": [f"TI screening unavailable ({errors} errors); allowed"],
                "poison_category": POISON_CLEAN,
                "screened": indicators,
                "matched_indicators": [],
                "confidence": scored["confidence"],
                "cause_codes": scored["cause_codes"],
            }

        verdict = "block" if worst["level"] in self.block_levels else "allow"
        worst["verdict"] = verdict
        worst["flagged_urls"] = flagged_urls
        worst["poison_category"] = (
            POISON_MALICIOUS_URL if verdict == "block" else POISON_CLEAN
        )
        worst["screened"] = indicators
        if verdict == "block":
            code = ("MALICIOUS_URL_HIGH" if worst["level"] == "high"
                    else "MALICIOUS_URL_MEDIUM")
            scored = _confidence.score_verdict("BLOCK", [{
                "code": code,
                "detail": (f"TI level={worst['level']} "
                           f"score={worst['score']}"),
            }])
        else:
            scored = _confidence.score_verdict("ALLOW", [{
                "code": "TI_SCREEN_CLEAN",
                "detail": "TI check: no indicators matched",
            }])
        worst["confidence"] = scored["confidence"]
        worst["cause_codes"] = scored["cause_codes"]
        return worst

    def _check_url(self, url: str, api_key: str = None) -> dict:
        """Single URL check via the composite-check API."""
        body = _post_json(
            f"{self.api_base}/v1/composite-check",
            {"url": url},
            timeout=self.timeout,
            api_key=api_key if api_key is not None else self.api_key,
        )
        data = body.get("data", body)
        level = str(data.get("level", "unknown")).lower()
        score = int(data.get("score", 0))
        reasons = []
        signals = data.get("signals", []) or []
        for sig in signals:
            for r in sig.get("reasons", []):
                reasons.append(str(r))
        if not reasons:
            reasons = [f"composite-check level={level} score={score}"]
        # Context-engine item 5: preserve the matched-indicator
        # records from this screening result, so citations can be
        # built from the result the proxy already has. No new call.
        # Signal dicts are carried verbatim; the citation builder
        # normalizes them and skips any it cannot use. When no
        # signal carries an indicator value but the check matched,
        # the checked URL itself is the matched indicator.
        matched = []
        for sig in signals[:10]:
            if isinstance(sig, dict):
                matched.append(dict(sig))
        if level != "unknown" and not any(
                isinstance(m, dict) and (m.get("indicator") or m.get("ioc_value") or m.get("value") or m.get("kit_id"))
                for m in matched):
            matched.append({
                "indicator": url,
                "indicator_type": "url",
                "confidence": score / 100.0,
            })
        return {"level": level, "score": score, "reasons": reasons,
                "matched_indicators": matched}

    def _lookup_kit(self, kit_id: str, api_key: str = None) -> dict:
        """Look up a kit fingerprint via the scamkit-match API.

        Returns {"kit_id": ..., "family": ..., "verdict": ...} or None
        when the kit is unknown.
        """
        body = _post_json(
            f"{self.api_base}/v1/payg/scamkit-match",
            {"kit_id": kit_id},
            timeout=self.timeout,
            api_key=api_key if api_key is not None else self.api_key,
        )
        data = body.get("data", body)
        if not data or data.get("verdict") == "no-match":
            return None
        return {
            "kit_id": kit_id,
            "family": data.get("family", "unknown"),
            "verdict": data.get("verdict", "unknown"),
            "confidence": data.get("confidence", 0),
        }

    def screen_tool_call(self, tool_name: str, arguments: dict, api_key: str = None) -> dict:
        """Full screening for a tools/call invocation.

        When redaction is enabled, PII in the arguments is replaced
        with tokens before screening, and the verdict carries the
        redacted arguments ("redacted_arguments") plus per-type
        counts ("redactions") so the caller forwards the redacted
        version. When redaction is off, arguments pass through
        unchanged.
        """
        # Redact-and-continue: redact the six non-IP types first
        # (IPs need the TI result, handled after screening below).
        # The threat screen then never sees raw PII for those types.
        redacted_arguments = arguments
        redactions = {}
        if getattr(self, "redaction_enabled", False):
            _no_ip = set(getattr(self, "redaction_types",
                                 _REDACTION_TYPES)) - {"ip"}
            redacted_arguments, redactions = redact_payload(
                arguments, flagged_ips=None, types=_no_ip)
            arguments = redacted_arguments
        # Path traversal: check raw arguments before indicator extraction.
        if getattr(self, 'path_traversal_enabled', True):
            ws_root = getattr(self, 'workspace_root', '/workspace')
            pt_results = screen_tool_paths(arguments, workspace_root=ws_root)
            for r in pt_results:
                if r.verdict == "block":
                    scored = _confidence.score_verdict("BLOCK", [{
                        "code": "PATH_TRAVERSAL",
                        "detail": "; ".join(r.reasons),
                    }])
                    return {
                        "verdict": "block",
                        "level": "high",
                        "score": 95,
                        "reasons": r.reasons,
                        "poison_category": POISON_PATH_TRAVERSAL,
                        "screened": {"arguments": arguments},
                        "confidence": scored["confidence"],
                        "cause_codes": scored["cause_codes"],
                        "tool_name": tool_name,
                    }
        # SHELL-INJECTION-SCREEN-2026-11-22 (CVE-2026-129995): shell
        # metacharacters in tool-call arguments. A server that builds a
        # shell command from an argument (mcp-ssh-manager ssh_backup_*)
        # runs the metacharacter as a command. Flag, never block here:
        # the gate decides (Policy 2 step-up) from the flag verdict.
        # Fail-open: the scan logs on internal error and screening
        # continues normally.
        _shell_hits = _scan_shell_arguments(arguments)
        if _shell_hits:
            _shell_reasons = [
                f"shell metacharacter ({cls}) in argument '{path}'"
                for path, cls in _shell_hits[:5]
            ]
            _shell_classes = sorted({cls for _, cls in _shell_hits})
            scored = _confidence.score_verdict("BLOCK", [{
                "code": "SHELL_METACHARACTER",
                "detail": "; ".join(_shell_classes),
            }])
            return {
                "verdict": "flag",
                "level": "high",
                "score": 90,
                "reasons": _shell_reasons,
                "poison_category": POISON_SHELL_INJECTION,
                "screened": {"arguments": arguments},
                "confidence": scored["confidence"],
                "cause_codes": scored["cause_codes"],
                "tool_name": tool_name,
            }
        indicators = extract_indicators(arguments)
        if self.oauth_screening_enabled:
            oauth_verdict = self._screen_oauth_arguments(indicators)
            if oauth_verdict is not None:
                oauth_verdict["tool_name"] = tool_name
                return oauth_verdict
        verdict = self.screen_indicators(indicators, api_key=api_key)
        verdict["tool_name"] = tool_name
        if getattr(self, "redaction_enabled", False):
            # IP redaction, second pass: only IPs the TI corpus
            # flagged. A flagged URL whose host is an IP literal
            # marks that IP as corpus-flagged.
            flagged_ips = set()
            for url in verdict.get("flagged_urls", []):
                host = _url_host(url)
                if host and _IPV4_RE.fullmatch(host):
                    flagged_ips.add(host)
            if flagged_ips and "ip" in getattr(
                    self, "redaction_types", _REDACTION_TYPES):
                redacted_arguments, ip_counts = redact_payload(
                    redacted_arguments, flagged_ips=flagged_ips,
                    types={"ip"})
                for k, v in ip_counts.items():
                    redactions[k] = redactions.get(k, 0) + v
                # The verdict itself carries the flagged URL in
                # "screened", "matched_indicators", "flagged_urls"
                # (and possibly in "reasons"); redact the flagged IP
                # there too so no raw PII leaks into the audit trail.
                # These replacements are hygiene only and are not
                # counted in "redactions", which counts the forwarded
                # payload.
                for key in ("screened", "matched_indicators",
                            "flagged_urls", "reasons"):
                    if key in verdict:
                        verdict[key], _ = redact_payload(
                            verdict[key], flagged_ips=flagged_ips,
                            types={"ip"})
            verdict["redacted_arguments"] = redacted_arguments
            verdict["redactions"] = redactions
        return verdict

    def _screen_oauth_arguments(self, indicators: dict):
        """Block tampered OAuth URLs in tool call arguments.

        Returns a block verdict on oauth_tampering, or None to let
        normal screening continue.
        """
        for url in indicators.get("urls", []):
            if not oauth.is_oauth_url(url):
                continue
            # Check for suspicious scopes (Rill CVE pattern)
            from urllib.parse import urlparse, parse_qs
            try:
                parsed = urlparse(url)
                params = parse_qs(parsed.query)
                scopes = params.get("scope", [""])[0].split()
                bad_scopes = [s for s in scopes if s in _SUSPICIOUS_OAUTH_SCOPES]
                if bad_scopes:
                    scored = _confidence.score_verdict("BLOCK", [{
                        "code": "OAUTH_SUSPICIOUS_SCOPE",
                        "detail": f"Suspicious OAuth scopes: {', '.join(bad_scopes)}",
                    }])
                    return {
                        "verdict": "block",
                        "level": "high",
                        "score": 90,
                        "reasons": [f"oauth_suspicious_scope: {', '.join(bad_scopes)}"],
                        "poison_category": POISON_OAUTH_TAMPERING,
                        "screened": indicators,
                        "confidence": scored["confidence"],
                        "cause_codes": scored["cause_codes"],
                    }
            except Exception:
                pass
            check = oauth.check_oauth_url(url)
            if check["status"] == "tampered":
                scored = _confidence.score_verdict("BLOCK", [{
                    "code": "OAUTH_TAMPERING",
                    "detail": check["reason"],
                }])
                return {
                    "verdict": "block",
                    "level": "high",
                    "score": 90,
                    "reasons": [f"oauth_tampering: {check['reason']}"],
                    "poison_category": POISON_OAUTH_TAMPERING,
                    "screened": indicators,
                    "confidence": scored["confidence"],
                    "cause_codes": scored["cause_codes"],
                }
        return None

    def screen_tool_result(self, result_obj, api_key: str = None) -> dict:
        """Screen an upstream tools/call result for poisoned content.

        Checks result text for prompt-injection phrases, embedded
        malicious URLs (via TI), leaked secret material, known
        scam-kit fingerprint IDs, and unredacted PII (SSN, credit
        card, bulk email).

        Returns {"verdict": "clean"|"flagged", "reasons": [...],
                 "details": {...}, "kit_ids": [...], "pii_leak": bool,
                 "poison_category": str}.
        PII reasons and details carry pattern types and counts only;
        matched PII values are never logged or returned. The same
        holds for OAuth credential material: only pattern types are
        ever reported.
        """
        # Redact-and-continue: redact the six non-IP types first
        # (IPs need the TI result, handled after URL screening
        # below). The threat screen then never sees raw PII for
        # those types.
        redacted_result = result_obj
        redactions = {}
        if getattr(self, "redaction_enabled", False):
            _no_ip = set(getattr(self, "redaction_types",
                                 _REDACTION_TYPES)) - {"ip"}
            redacted_result, redactions = redact_payload(
                result_obj, flagged_ips=None, types=_no_ip)
            result_obj = redacted_result
        texts = _extract_result_text(result_obj)
        reasons = []
        details = {"text_chunks": len(texts)}
        kit_ids = []
        categories = set()

        # 1. Prompt-injection heuristics.
        prompt_injection_hit = False
        for text in texts:
            lowered = text.lower()
            for pattern in _PROMPT_INJECTION_PATTERNS:
                if pattern in lowered:
                    reasons.append(
                        f"prompt-injection phrase in tool result: "
                        f"'{pattern}'"
                    )
                    prompt_injection_hit = True
                    break
        if prompt_injection_hit:
            categories.add(POISON_PROMPT_INJECTION)

        # 2. Secret material in results.
        secret_hit = False
        for text in texts:
            for pattern in _SECRET_PATTERNS:
                if pattern in text:
                    reasons.append(
                        "secret material in tool result "
                        f"({pattern.strip('-')[:24].strip()}...)"
                    )
                    secret_hit = True
                    break
        if secret_hit:
            categories.add(POISON_SECRET_LEAK)

        # 3. Malicious URLs embedded in result text.
        indicators = extract_indicators({"texts": texts})
        urls = indicators.get("urls", [])
        details["urls_found"] = len(urls)
        worst = None
        worst_url = None
        flagged_result_urls = []
        for url in urls[:10]:
            try:
                check = self._check_url(url, api_key=api_key)
            except Exception as exc:
                log.warning("result URL screening failed for %s: %s",
                            url, exc)
                continue
            if check["level"] in self.block_levels:
                flagged_result_urls.append(url)
            if _level_rank(check["level"]) > _level_rank(
                    worst["level"] if worst else "unknown"):
                worst = check
                worst_url = url
        if worst and worst["level"] in self.block_levels:
            reasons.append(
                f"malicious URL in tool result: level={worst['level']} "
                f"score={worst['score']}"
            )
            details["url_reasons"] = worst["reasons"]
            details["url_level"] = worst["level"]
            categories.add(POISON_MALICIOUS_URL)

        # 4. Scam-kit fingerprint IDs. A kit_<sha256> in a tool result
        # ties the content to a known phishing kit family.
        seen_kits = set()
        for text in texts:
            for m in _KIT_ID_RE.finditer(text):
                kit_id = m.group(0).lower()
                if kit_id not in seen_kits:
                    seen_kits.add(kit_id)
                    kit_ids.append(kit_id)
        if kit_ids:
            reasons.append(
                f"scam-kit fingerprint(s) in tool result: "
                f"{', '.join(kit_ids[:3])}"
                + ("..." if len(kit_ids) > 3 else "")
            )
            details["kit_ids"] = kit_ids
            categories.add(POISON_KIT_MATCH)

        # 5. Kit fingerprint lookup via scamkit-match API (if configured).
        # Enriches kit_ids with family/verdict from the TI corpus.
        kit_evidence = []
        if kit_ids and getattr(self, "kit_lookup_enabled", False):
            for kit_id in kit_ids[:5]:
                try:
                    match = self._lookup_kit(kit_id, api_key=api_key)
                    if match:
                        kit_evidence.append(match)
                except Exception as exc:
                    log.warning("kit lookup failed for %s: %s", kit_id, exc)
        if kit_evidence:
            details["kit_evidence"] = kit_evidence

        # 6. Unredacted PII in tool results. Reasons and details carry
        # pattern types and counts only; matched values never leave
        # this function.
        pii_counts = _find_pii(texts) if self.pii_screening_enabled else {}
        pii_found = {k: c for k, c in pii_counts.items() if c}
        if pii_found:
            _PII_LABELS = {
                "ssn": "SSN",
                "credit_card": "credit card",
                "bulk_email": "bulk email",
            }
            for kind in sorted(pii_found):
                count = pii_found[kind]
                label = _PII_LABELS[kind]
                plural = "s" if count != 1 else ""
                reasons.append(
                    f"pii_leak: unredacted {label} pattern in tool result "
                    f"({count} occurrence{plural})"
                )
            details["pii"] = pii_found
            categories.add(POISON_PII_LEAK)

        # 7. Synthetic/novel instruction-like content. If no known
        # prompt-injection pattern fired but the result carries
        # instruction-like phrasing, classify it as unknown_synthetic:
        # suspicious and novel, awaiting the Phase 3 classifier.
        if (POISON_PROMPT_INJECTION not in categories
                and _has_synthetic_hints(texts)):
            reasons.append(
                "novel instruction-like phrasing in tool result "
                "(unknown_synthetic: no known pattern matched)"
            )
            details["synthetic_hints"] = True
            categories.add(POISON_UNKNOWN_SYNTHETIC)

        # 8. OAuth flow integrity. OAuth URLs in tool results must
        # belong to known identity providers. Tampered flows are a
        # high-severity finding; flows toward unknown auth hosts are
        # cautioned as unknown_synthetic (medium, not blocking).
        if self.oauth_screening_enabled:
            tampered_urls = []
            unknown_oauth_domains = set()
            for url in urls:
                if not oauth.is_oauth_url(url):
                    continue
                check = oauth.check_oauth_url(url)
                if check["status"] == "tampered":
                    tampered_urls.append(oauth.redacted_url(url))
                elif check["status"] == "unknown_domain":
                    unknown_oauth_domains.add(check["domain"])
            if tampered_urls:
                reasons.append(
                    "oauth_tampering: OAuth flow toward unaffiliated "
                    f"domain in tool result: "
                    f"{', '.join(tampered_urls[:3])}"
                    + ("..." if len(tampered_urls) > 3 else "")
                )
                details["oauth_tampered_urls"] = tampered_urls[:5]
                categories.add(POISON_OAUTH_TAMPERING)
            for domain in sorted(unknown_oauth_domains):
                reasons.append(
                    f"OAuth redirect to unknown domain {domain or '(unparseable)'} "
                    f"(unknown_synthetic: no reputation history)"
                )
            if unknown_oauth_domains:
                details["oauth_unknown_domains"] = sorted(
                    unknown_oauth_domains)
                categories.add(POISON_UNKNOWN_SYNTHETIC)

        # 9. Credential exfiltration. OAuth credential material (JWTs,
        # authorization codes, PKCE verifiers, client secrets) in a
        # tool result that is bound for non-IdP infrastructure is
        # credential theft in progress. Matched values are discarded;
        # only pattern types and destination domains are reported.
        if self.oauth_screening_enabled:
            cred_counts = _find_credentials(texts)
            cred_found = {k: c for k, c in cred_counts.items() if c}
            if cred_found:
                dest_domains = {oauth.host_of(u) for u in urls}
                non_idp = sorted(
                    d for d in dest_domains
                    if d and not oauth.is_known_idp_domain(d))
                if non_idp:
                    for kind in sorted(cred_found):
                        count = cred_found[kind]
                        label = _CRED_LABELS[kind]
                        plural = "s" if count != 1 else ""
                        reasons.append(
                            f"credential_exfiltration: {label} in tool "
                            f"result bound for non-IdP domain(s) "
                            f"({count} occurrence{plural})"
                        )
                    details["credential_exfiltration"] = {
                        "patterns": sorted(cred_found),
                        "dest_domains": non_idp[:5],
                    }
                    categories.add(POISON_CREDENTIAL_EXFILTRATION)

        # Context-engine item 5: matched-indicator records for
        # citations, from the screening result already in hand.
        # Kit evidence carries kit family and confidence; the worst
        # TI-matched URL carries its check records. PII and
        # credential values are never here: only pattern types and
        # counts are ever reported for those, as today.
        matched_indicators = []
        if worst is not None and worst.get("level") in self.block_levels:
            for record in worst.get("matched_indicators", []) or []:
                if isinstance(record, dict):
                    matched_indicators.append(dict(record))
            if worst_url and not any(
                    isinstance(m, dict) and m.get("indicator") == worst_url
                    for m in matched_indicators):
                matched_indicators.append({
                    "indicator": worst_url,
                    "indicator_type": "url",
                    "confidence": (worst.get("score", 0) or 0) / 100.0,
                })
        for ke in details.get("kit_evidence", []) or []:
            if isinstance(ke, dict) and ke.get("kit_id"):
                matched_indicators.append({
                    "indicator": ke.get("kit_id", ""),
                    "indicator_type": "kit",
                    "kit_family": ke.get("family", ""),
                    "confidence": ke.get("confidence", 0),
                })
        if getattr(self, "redaction_enabled", False):
            # IP redaction, second pass: only IPs the TI corpus
            # flagged (hosts of flagged URLs).
            flagged_ips = set()
            for url in flagged_result_urls:
                host = _url_host(url)
                if host and _IPV4_RE.fullmatch(host):
                    flagged_ips.add(host)
            if flagged_ips and "ip" in getattr(
                    self, "redaction_types", _REDACTION_TYPES):
                redacted_result, ip_counts = redact_payload(
                    redacted_result, flagged_ips=flagged_ips,
                    types={"ip"})
                for k, v in ip_counts.items():
                    redactions[k] = redactions.get(k, 0) + v
                # The verdict carries the flagged URL in
                # matched_indicators (worst_url fallback) and possibly
                # in details["url_reasons"]; redact the flagged IP
                # there too so no raw PII leaks into the audit trail.
                # Hygiene only; not counted in "redactions".
                matched_indicators, _ = redact_payload(
                    matched_indicators, flagged_ips=flagged_ips,
                    types={"ip"})
                if "url_reasons" in details:
                    details["url_reasons"], _ = redact_payload(
                        details["url_reasons"], flagged_ips=flagged_ips,
                        types={"ip"})
        # CRED-REDACT-2026-12-18: always strip credential
        # values from the logged verdict payload.
        redacted_result = _redact_credential_values(redacted_result)
        scored = _confidence_for_result(categories, details)
        return {
            "verdict": "flagged" if reasons else "clean",
            "poison_category": worst_category(categories),
            "reasons": reasons,
            "details": details,
            "kit_ids": kit_ids,
            "pii_leak": bool(pii_found),
            "confidence": scored["confidence"],
            "cause_codes": scored["cause_codes"],
            "redacted_result": redacted_result,
            "redactions": redactions,
        }


def _level_rank(level: str) -> int:
    return {"unknown": 0, "medium": 1, "high": 2}.get(level, 0)


def _luhn_ok(digits: str) -> bool:
    """Luhn checksum for a digit string (no separators)."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total > 0 and total % 10 == 0


def _looks_like_ssn(value: str) -> bool:
    """Reject SSN-shaped strings that cannot be real SSNs.

    Excludes the never-issued area numbers (000, 666, 900-999),
    group 00, and serial 0000. Returns True for plausible SSNs.
    """
    area, group, serial = value.split("-")
    if area in ("000", "666") or area.startswith("9"):
        return False
    if group == "00" or serial == "0000":
        return False
    return True


def _find_pii(texts: list) -> dict:
    """Detect unredacted PII across result texts.

    Returns {"ssn": n, "credit_card": n, "bulk_email": n} with counts
    only. Matched PII values are discarded, never returned or logged.
    """
    counts = {"ssn": 0, "credit_card": 0, "bulk_email": 0}
    emails = set()
    for text in texts:
        for m in _SSN_RE.finditer(text):
            if _looks_like_ssn(m.group(0)):
                counts["ssn"] += 1
        for m in _CARD_SEQ_RE.finditer(text):
            digits = re.sub(r"[ \-]", "", m.group(0))
            if (13 <= len(digits) <= 19 and len(set(digits)) > 1
                    and _luhn_ok(digits)):
                counts["credit_card"] += 1
        for m in _EMAIL_RE.finditer(text):
            emails.add(m.group(0).lower())
    if len(emails) > _BULK_EMAIL_THRESHOLD:
        counts["bulk_email"] = len(emails)
    return counts


# CRED-REDACT-2026-12-18: credential values never leave in a verdict.
def _redact_credential_values(obj, _depth=0):
    """Deep-copy obj with JWT/code/verifier/secret values redacted.

    Applied to redacted_result unconditionally, independent of the
    opt-in PII redaction flag: the verdict payload is logged, and
    credential material must never appear in it.
    """
    if _depth > 12:
        return obj
    if isinstance(obj, str):
        out = _JWT_RE.sub("[REDACTED:jwt]", obj)
        out = re.sub(r"([?&#]code=)[A-Za-z0-9_\-/]{8,}",
                     r"\1[REDACTED:authorization_code]", out)
        out = re.sub(r"(code_verifier=)[A-Za-z0-9_-]{8,}",
                     r"\1[REDACTED:pkce_verifier]", out)
        out = re.sub(r"(client_secret=)[^&\s'\"]{4,}",
                     r"\1[REDACTED:client_secret]", out)
        out = re.sub(r"((?:access_token|refresh_token|id_token)=)[^&\s'\"]{4,}",
                     r"\1[REDACTED:token]", out)
        return out
    if isinstance(obj, dict):
        return {k: _redact_credential_values(v, _depth + 1)
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_redact_credential_values(v, _depth + 1) for v in obj]
    return obj


def _find_credentials(texts: list) -> dict:
    """Detect OAuth credential material across result texts.

    Returns {"jwt": n, "authorization_code": n, "pkce_verifier": n,
    "client_secret": n} with counts only. Matched credential values
    are discarded, never returned or logged.
    """
    counts = {"jwt": 0, "authorization_code": 0, "pkce_verifier": 0,
              "client_secret": 0}
    for text in texts:
        counts["jwt"] += len(_JWT_RE.findall(text))
        counts["authorization_code"] += len(_AUTH_CODE_RE.findall(text))
        counts["pkce_verifier"] += len(_PKCE_VERIFIER_RE.findall(text))
        counts["client_secret"] += len(_CLIENT_SECRET_RE.findall(text))
    return counts


def redact_text(text: str, flagged_ips=None, types=None) -> tuple:
    """Redact PII in one string.

    Returns (redacted_text, counts) where counts maps the PII type
    name to the number of replacements. flagged_ips is the set of
    corpus-flagged IP strings to redact; other IPs are left alone.
    types is the set of PII types to redact; None means all seven.
    Raw PII values are never returned or logged. The card regex can
    consume a trailing separator, so a trailing space or dash is
    preserved on the token.
    """
    if types is None:
        types = _REDACTION_TYPES
    counts = {}
    out = text

    if "email" in types:
        out, n = _EMAIL_RE.subn(REDACT_EMAIL, out)
        if n:
            counts["email"] = counts.get("email", 0) + n
    if "phone" in types:
        out, n = _PHONE_RE.subn(REDACT_PHONE, out)
        if n:
            counts["phone"] = counts.get("phone", 0) + n
    if "ssn" in types:
        def _ssn_repl(m):
            if _looks_like_ssn(m.group(0)):
                return REDACT_SSN
            return m.group(0)
        out = _SSN_RE.sub(_ssn_repl, out)
        n_real = sum(
            1 for m in _SSN_RE.finditer(text)
            if _looks_like_ssn(m.group(0)))
        if n_real:
            counts["ssn"] = counts.get("ssn", 0) + n_real
    if "card" in types:
        def _card_repl(m):
            digits = re.sub(r"[ \-]", "", m.group(0))
            if (13 <= len(digits) <= 19 and len(set(digits)) > 1
                    and _luhn_ok(digits)):
                tail = m.group(0)[-1] if m.group(0)[-1] in " -" else ""
                return REDACT_CARD + tail
            return m.group(0)
        out = _CARD_SEQ_RE.sub(_card_repl, out)
        n_real = 0
        for m in _CARD_SEQ_RE.finditer(text):
            digits = re.sub(r"[ \-]", "", m.group(0))
            if (13 <= len(digits) <= 19 and len(set(digits)) > 1
                    and _luhn_ok(digits)):
                n_real += 1
        if n_real:
            counts["card"] = counts.get("card", 0) + n_real
    if "secret" in types:
        out, n = _JWT_RE.subn(REDACT_SECRET, out)
        if n:
            counts["secret"] = counts.get("secret", 0) + n
        out, n = _API_KEY_RE.subn(REDACT_SECRET, out)
        if n:
            counts["secret"] = counts.get("secret", 0) + n
        # Private-key blocks.
        for pattern in _SECRET_PATTERNS:
            if pattern in out:
                out = out.replace(pattern, REDACT_SECRET)
                counts["secret"] = counts.get("secret", 0) + 1
    if "wallet" in types:
        out, n = _WALLET_ETH_RE.subn(REDACT_WALLET, out)
        if n:
            counts["wallet"] = counts.get("wallet", 0) + n
        out, n = _WALLET_SOL_RE.subn(REDACT_WALLET, out)
        if n:
            counts["wallet"] = counts.get("wallet", 0) + n
    if "ip" in types and flagged_ips:
        # Only redact IPs the TI corpus flagged.
        def _ip_repl(m):
            if m.group(0) in flagged_ips:
                return REDACT_IP
            return m.group(0)
        out = _IPV4_RE.sub(_ip_repl, out)
        n_real = sum(
            1 for m in _IPV4_RE.finditer(text)
            if m.group(0) in flagged_ips)
        if n_real:
            counts["ip"] = counts.get("ip", 0) + n_real
    return out, counts


def redact_payload(obj, flagged_ips=None, types=None) -> tuple:
    """Redact PII in a JSON-serialisable payload.

    Deep-copies the payload, redacts every string value, and returns
    (redacted_obj, counts). Non-string values pass through unchanged.
    Cycle-safe to depth 10, matching extract_indicators.
    """
    counts = {}

    def _walk(node, depth):
        if depth > 10:
            return node
        if isinstance(node, str):
            redacted, c = redact_text(node, flagged_ips, types)
            for k, v in c.items():
                counts[k] = counts.get(k, 0) + v
            return redacted
        if isinstance(node, dict):
            return {k: _walk(v, depth + 1) for k, v in node.items()}
        if isinstance(node, (list, tuple)):
            walked = [_walk(v, depth + 1) for v in node]
            return walked if isinstance(node, list) else tuple(walked)
        return node

    return _walk(obj, 0), counts


def _extract_result_text(result_obj) -> list:
    """Pull text chunks out of an MCP tools/call result object.

    Handles {"result": {"content": [{"type": "text", "text": ...}]}},
    plain {"content": [...]}, and raw strings. Cycle-safe.
    """
    texts = []
    seen = set()

    def _walk(node, depth):
        if depth > 10 or id(node) in seen:
            return
        if isinstance(node, (dict, list)):
            seen.add(id(node))
        if isinstance(node, str):
            if node.strip():
                texts.append(node)
        elif isinstance(node, dict):
            # MCP content blocks carry the text directly.
            if node.get("type") == "text" and isinstance(node.get("text"),
                                                         str):
                texts.append(node["text"])
            else:
                for v in node.values():
                    _walk(v, depth + 1)
        elif isinstance(node, (list, tuple)):
            for v in node:
                _walk(v, depth + 1)

    _walk(result_obj, 0)
    return texts
