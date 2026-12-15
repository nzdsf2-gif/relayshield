"""SSRF egress guard for the MCP Proxy Firewall upstream connection.

The proxy forwards JSON-RPC to a tenant/operator-configured upstream
URL. Without an egress guard that URL (or a redirect from it, or DNS
rebinding on its hostname) can pivot the proxy host into localhost,
private subnets, link-local space, or the cloud metadata service --
on a hosted tenant that is the EC2 host itself.

Enforcement, fail closed:
  * http/https only, no userinfo in the URL.
  * Localhost names, private-intranet suffixes, and any hostname
    resolving to a private/loopback/link-local/reserved/CGNAT/
    multicast/unspecified address are blocked. IP-literal bypass
    encodings (decimal, octal, hex, IPv4-mapped/NAT64 IPv6) are
    normalised before the check.
  * Cloud metadata endpoints are blocked unconditionally; they can
    never be allowlisted.
  * DNS is resolved twice: once to validate, and again at connect
    time. Both answer sets must be public (rebinding recheck), and
    the TCP connection is pinned to a validated IP from the second
    answer set, so the resolver is never consulted a third time by
    the HTTP stack. TLS still verifies against the original hostname
    (SNI + certificate hostname), not the pinned IP.
  * Redirects are not followed automatically. 307/308 are followed
    manually (max 3) with full revalidation and repinning per hop;
    other redirect codes are blocked.
  * Explicit allowlist exceptions via MCP_PROXY_EGRESS_ALLOWLIST
    (comma-separated exact host or host:port entries, no wildcards),
    e.g. a self-hosted upstream on localhost:
        MCP_PROXY_EGRESS_ALLOWLIST=localhost:3000
    Allowlisting a host permits private addresses for that exact
    host (and port, when given) only. Metadata stays blocked.
"""

import http.client
import ipaddress
import json
import os
import socket
import ssl
import urllib.parse

MARKER = "RS-SSRF-EGRESS-2026-12-14"

_BLOCKED_V4 = [ipaddress.ip_network(n) for n in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
    "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24",
    "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16",
    "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24",
    "224.0.0.0/4", "240.0.0.0/4", "255.255.255.255/32",
)]
_BLOCKED_V6 = [ipaddress.ip_network(n) for n in (
    "::/128", "::1/128", "64:ff9b::/96", "100::/64",
    "2001:db8::/32", "fc00::/7", "fe80::/10", "ff00::/8",
)]
_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("169.254.170.2"),
    ipaddress.ip_address("fd00:ec2::254"),
}
_METADATA_NAMES = {"metadata.google.internal", "metadata.goog"}
_LOCALHOST_NAMES = {"localhost"}
_PRIVATE_SUFFIXES = (
    ".localhost", ".local", ".internal", ".intranet",
    ".lan", ".corp", ".home", ".private",
)
_MAX_BODY = 10 * 1024 * 1024
_MAX_REDIRECTS = 3


class EgressBlocked(Exception):
    """Upstream egress refused by SSRF policy. Carries a reason code."""

    def __init__(self, reason, detail=""):
        self.reason = reason
        super().__init__(reason + (": " + detail if detail else ""))


def parse_allowlist(raw=None):
    """Parse MCP_PROXY_EGRESS_ALLOWLIST into {(host, port_or_None)}."""
    if raw is None:
        raw = os.environ.get("MCP_PROXY_EGRESS_ALLOWLIST", "")
    entries = set()
    for part in str(raw).split(","):
        part = part.strip().lower().rstrip(".")
        if not part:
            continue
        if part.startswith("[") and "]" in part:
            host, _, rest = part[1:].partition("]")
            port = int(rest[1:]) if rest.startswith(":") and rest[1:].isdigit() else None
        elif part.count(":") == 1 and part.rsplit(":", 1)[1].isdigit():
            host, port_s = part.rsplit(":", 1)
            port = int(port_s)
        else:
            host, port = part, None
        entries.add((host.rstrip("."), port))
    return entries


def _allowlisted(host, port, allowlist):
    return (host, port) in allowlist or (host, None) in allowlist


def _parse_ip_literal(host):
    h = host.strip().strip("[]")
    if "%" in h:
        h = h.split("%", 1)[0]
    if not h:
        return None
    try:
        return ipaddress.ip_address(h)
    except ValueError:
        pass
    # Decimal / octal / hex IPv4 forms, e.g. 2130706433, 0177.0.0.1.
    # Only attempt when every label looks numeric, so ordinary
    # hostnames are never misread as addresses.
    labels = h.split(".")
    if all(lbl and all(c in "0123456789abcdefxABCDEF" for c in lbl)
           for lbl in labels):
        try:
            return ipaddress.IPv4Address(socket.inet_aton(h))
        except (OSError, ValueError):
            return None
    return None


def _ip_blocked(ip):
    if ip in _METADATA_IPS:
        return True
    if isinstance(ip, ipaddress.IPv6Address):
        mapped = ip.ipv4_mapped
        if mapped is not None:
            return _ip_blocked(mapped)
        if ip.sixtofour is not None:
            return _ip_blocked(ip.sixtofour)
        return any(ip in net for net in _BLOCKED_V6)
    return any(ip in net for net in _BLOCKED_V4)


def _default_resolver(host, port):
    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    return [info[4][0] for info in infos]


def _validate_and_pin(url, allowlist, resolver):
    """Validate one URL hop; return (parts, host, port, pinned_ip)."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise EgressBlocked("egress_scheme_blocked", parts.scheme or "none")
    if parts.username or parts.password:
        raise EgressBlocked("egress_userinfo_blocked")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise EgressBlocked("egress_no_host")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        raise EgressBlocked("egress_bad_port")
    if host in _METADATA_NAMES:
        raise EgressBlocked("egress_metadata_blocked", host)
    allowed = _allowlisted(host, port, allowlist)
    if not allowed and (host in _LOCALHOST_NAMES
                        or host.endswith(_PRIVATE_SUFFIXES)):
        raise EgressBlocked("egress_localhost_blocked", host)
    literal = _parse_ip_literal(host)
    if literal is not None:
        if literal in _METADATA_IPS:
            raise EgressBlocked("egress_metadata_blocked", host)
        if _ip_blocked(literal) and not allowed:
            raise EgressBlocked("egress_private_ip_blocked", host)
        return parts, host, port, str(literal)
    # Hostname: resolve, validate, then re-resolve at connect time
    # and validate again. Pin to an address from the second answer.
    pinned = None
    for attempt in (1, 2):
        try:
            answers = resolver(host, port)
        except Exception as exc:
            raise EgressBlocked("egress_dns_failed", "%s: %s" % (host, exc))
        if not answers:
            raise EgressBlocked("egress_dns_failed", host)
        for answer in answers:
            ip = _parse_ip_literal(str(answer))
            if ip is None:
                raise EgressBlocked("egress_dns_bad_answer", str(answer))
            if ip in _METADATA_IPS:
                raise EgressBlocked("egress_metadata_blocked", host)
            if _ip_blocked(ip) and not allowed:
                reason = ("egress_dns_rebinding_blocked" if attempt == 2
                          else "egress_private_ip_blocked")
                raise EgressBlocked(reason, "%s -> %s" % (host, answer))
        pinned = str(answers[0])
    return parts, host, port, pinned


def _pinned_connector(parts, host, port, pinned_ip, body, headers, timeout):
    """POST to the pinned IP; TLS verifies against the hostname."""
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    sock = socket.create_connection((pinned_ip, port), timeout=timeout)
    try:
        if parts.scheme == "https":
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=host)
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        conn.sock = sock
        sock = None  # owned by conn now
        send_headers = dict(headers)
        send_headers["Host"] = host if port in (80, 443) else "%s:%d" % (host, port)
        conn.request("POST", path, body=body, headers=send_headers)
        resp = conn.getresponse()
        raw = resp.read(_MAX_BODY + 1)
        if len(raw) > _MAX_BODY:
            raise EgressBlocked("egress_response_too_large")
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, raw
    finally:
        if sock is not None:
            sock.close()


def forward_jsonrpc_guarded(upstream_url, payload, timeout=30.0,
                            allowlist=None, resolver=None, connector=None):
    """Forward JSON-RPC to upstream under the SSRF egress policy.

    Raises EgressBlocked when policy refuses the destination.
    """
    if allowlist is None:
        allowlist = parse_allowlist()
    resolver = resolver or _default_resolver
    connector = connector or _pinned_connector
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}
    url = upstream_url
    for hop in range(_MAX_REDIRECTS + 1):
        parts, host, port, pinned = _validate_and_pin(url, allowlist, resolver)
        status, resp_headers, raw = connector(
            parts, host, port, pinned, body, headers, timeout)
        if status in (307, 308):
            location = resp_headers.get("location")
            if not location or hop == _MAX_REDIRECTS:
                raise EgressBlocked("egress_redirect_blocked", str(status))
            url = urllib.parse.urljoin(url, location)
            continue
        if status in (301, 302, 303, 300, 304, 305):
            raise EgressBlocked("egress_redirect_blocked", str(status))
        if not raw.strip():
            return {}
        return json.loads(raw)
    raise EgressBlocked("egress_redirect_blocked", "too many hops")
