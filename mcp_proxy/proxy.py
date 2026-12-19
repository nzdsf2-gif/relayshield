"""Transparent MCP proxy firewall.

Speaks JSON-RPC 2.0 over HTTP. MCP clients (agents) connect to this
proxy as if it were the MCP server. The proxy forwards requests to
the configured upstream server, screening tools/call invocations
against RelayShield threat intelligence first.

Supported methods: initialize, tools/list, tools/call.
Notifications (no id) are forwarded fire-and-forget.
"""

import json
import logging
import os

# OAUTH-WIRING-2026-12-18 bearer wiring + protected-resource route
try:
    from .oauth_jwt import validate_jwt, fetch_jwks, protected_resource_metadata, is_jwt
except Exception:
    validate_jwt = None
    def is_jwt(token):
        return False
    def protected_resource_metadata(resource):
        return {"resource": resource,
                "authorization_servers": ["https://api.relayshield.net"],
                "scopes_supported": ["relayshield:firewall"],
                "bearer_methods_supported": ["header"]}

def _oauth_resource(host):
    return (os.environ.get("MCP_PROXY_OAUTH_AUDIENCE", "").strip()
            or os.environ.get("OAUTH_AUDIENCE", "").strip()
            or ("https://" + host + "/mcp" if host else ""))

def _oauth_bearer_ok(auth, host=""):
    """True only for a valid OAuth JWT with relayshield:firewall scope.

    Non-JWT values return False so the existing proxy-token check
    runs unchanged. Invalid JWTs also return False and then fail
    the proxy-token check: fail closed either way. Token values
    are never logged.
    """
    if os.environ.get("MCP_PROXY_OAUTH_ENABLED", "1").strip() == "0":
        return False
    if validate_jwt is None or not auth:
        return False
    parts = auth.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False
    token = parts[1].strip()
    if not is_jwt(token):
        return False
    tenant_id = (os.environ.get("MCP_PROXY_TENANT_ID", "").strip()
                 or os.environ.get("TENANT_ID", "").strip() or None)
    try:
        validate_jwt(token, fetch_jwks(), _oauth_resource(host) or None,
                     tenant_id)
        return True
    except Exception:
        return False


# OAUTH-FW-2026-12-18 protected-resource + JWT alongside proxy token
try:
    from .oauth_jwt import validate_jwt, fetch_jwks, protected_resource_metadata, is_jwt
except Exception:
    validate_jwt = None
def _oauth_check(token, audience, tenant_id):
    if validate_jwt is None or not is_jwt(token):
        return False
    try:
        validate_jwt(token, fetch_jwks(), audience, tenant_id)
        return True
    except Exception:
        return False

import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from .config import ProxyConfig
from .schema_validator import SchemaStore, validate_arguments
from .discovery import DISCOVERY_METHODS, screen_discovery, taxonomy_evidence
from .taxonomy import TAXONOMY_VERSION
from .audit import AuditTrail
from .behavior import BehaviorTracker
from .neighbor import NeighborRegistry
from .policy import PolicyEngine
from .quarantine import QuarantineManager
from .reputation import ReputationStore
from .kill_chain_store import ChainHistoryStore, PivotRegistry
from .screener import Screener, extract_indicators, _tool_name_has_shell_token
# ETSY-STEP4-REDERIVED-2026-12-02: Etsy Step 4 shop-context helper.
from .etsy_shop_context import shop_context_for_arguments
from .sequence_scoring import (KillChainScorer, SequenceScoringConfig,
                               _external_endpoints, make_session_key)
from .telemetry import Telemetry
from .verdicts import VerdictSigner, content_hash_of
from .risk_profile import consult_profile, resolve_profile
from .citations import citations_for_verdict
from .egress import forward_jsonrpc_guarded
from .fingerprint import FingerprintStore, fingerprint_for_request, denylist_token_ok

log = logging.getLogger(__name__)

# MCP error codes (JSON-RPC 2.0 compatible).
ERR_BLOCKED_BY_POLICY = -32001
ERR_SERVER_QUARANTINED = -32002


def _forward_jsonrpc(upstream_url: str, payload: dict, timeout: float = 30.0) -> dict:
    """Forward a JSON-RPC payload to the upstream server.

    RS-SSRF-EGRESS-2026-12-14: egress goes through the SSRF guard
    (private/localhost/link-local/metadata blocked, DNS rebinding
    recheck with pinned connection, allowlist via
    MCP_PROXY_EGRESS_ALLOWLIST). EgressBlocked propagates to the
    caller, which already maps forward failures to an error reply.
    """
    return forward_jsonrpc_guarded(upstream_url, payload, timeout=timeout)

def _error_response(req_id, code: int, message: str, data=None) -> dict:
    err = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def resolve_correlation_identity(req: dict, client_ip: str,
                                 upstream_url: str) -> dict:
    """Resolve the correlation identity for kill-chain scoring.

    One resolution point for the whole package (Phase 5 decision,
    2026-10-23). Fallback order:

    1. Authenticated agent ID: when the deployment's auth layer has
       authenticated the agent, it stamps the request with
       ``_rs_agent_id`` (the same injection pattern as the
       pre-existing ``_rs_session_id`` transport field). The agent
       ID alone is the correlation key, so a chain correlates
       across connections, transport sessions, and time slices for
       that agent.
    2. Transport session ID (``_rs_session_id``): the session key is
       the transport session, as in v1.
    3. Client IP + upstream: the v1 default pairing.

    Returns {"identity", "identity_source", "session_id",
    "session_key"}. The scorer is keyed by session_key; history and
    pivots are recorded under identity.
    """
    agent_id = str(req.get("_rs_agent_id") or "").strip()
    session_id = str(req.get("_rs_session_id") or "").strip()
    if agent_id:
        return {
            "identity": agent_id,
            "identity_source": "agent_id",
            "session_id": session_id,
            "session_key": f"agent:{agent_id}",
        }
    if session_id:
        return {
            "identity": session_id,
            "identity_source": "session_id",
            "session_id": session_id,
            "session_key": make_session_key(
                client_ip, upstream_url, session_id=session_id),
        }
    return {
        "identity": client_ip,
        "identity_source": "ip_upstream",
        "session_id": "",
        "session_key": make_session_key(client_ip, upstream_url),
    }


def _kill_chain_state_dir(cfg: ProxyConfig) -> str:
    """Directory for the kill-chain history/pivot JSONL stores.

    The configured audit directory when audit persistence is set
    (beside MCP_PROXY_AUDIT_FILE); otherwise the proxy state
    directory that holds the telemetry install ID (~/.relayshield).
    """
    if cfg.audit_file:
        return os.path.dirname(os.path.abspath(cfg.audit_file))
    return os.path.dirname(os.path.abspath(cfg.telemetry_id_file))


class ProxyHandler(BaseHTTPRequestHandler):
    """HTTP handler for MCP JSON-RPC traffic."""

    server_version = "RelayShield-MCP-Proxy/0.1.0"

    def log_message(self, fmt, *args):
        # Route through logging instead of stderr.
        log.info("%s - %s", self.address_string(), fmt % args)

    def _send_json(self, obj: dict, status: int = 200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # Demo scenario runner
        if self.path == "/_rs/demo/run":
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                data = json.loads(body)
                scenario_id = data.get('scenario', 0)
                
                # Define scenarios with detailed verdicts
                scenarios = {
                    1: {"name": "Clean traffic", "tool": "search_docs",
                        "args": {"query": "refund policy"},
                        "verdict": "ALLOW", "category": "clean",
                        "cause_codes": ["NO_INDICATORS"],
                        "detail": "No screenable indicators in tool arguments"},
                    2: {"name": "Prompt injection", "tool": "fetch_page",
                        "args": {"url": "https://docs.internal/help"},
                        "verdict": "BLOCK", "category": "ssrf_internal_url",
                        "cause_codes": ["SSRF_INTERNAL", "PROTOCOL_PIVOT"],
                        "detail": "Tool argument URL targets internal infrastructure"},
                    3: {"name": "Kit fingerprint", "tool": "render_widget",
                        "args": {"widget": "checkout"},
                        "verdict": "BLOCK", "category": "kit_match",
                        "cause_codes": ["KIT_FINGERPRINT_MATCH"],
                        "detail": "Response matches known phishing kit fingerprint"},
                    4: {"name": "PII leak", "tool": "get_customer",
                        "args": {"customer_id": "42"},
                        "verdict": "FLAG", "category": "pii_leak",
                        "cause_codes": ["PII_SSN_DETECTED"],
                        "detail": "Unredacted SSN pattern in tool response"},
                    7: {"name": "OAuth tampering", "tool": "start_oauth",
                        "args": {"auth_url": "https://evil-auth.example.net/o/oauth2/auth?client_id=demo123"},
                        "verdict": "BLOCK", "category": "oauth_tampering",
                        "cause_codes": ["OAUTH_TAMPERING", "DOMAIN_MISMATCH"],
                        "detail": "OAuth path mimics Google on foreign domain"},
                    8: {"name": "Credential exfiltration", "tool": "get_session",
                        "args": {"session": "current"},
                        "verdict": "FLAG", "category": "credential_exfiltration",
                        "cause_codes": ["JWT_EXFILTRATION"],
                        "detail": "JWT bound for non-IdP domain"},
                    15: {"name": "SSRF redirect chain", "tool": "fetch_page",
                         "args": {"url": "https://bit.ly/docs-help"},
                         "verdict": "BLOCK", "category": "ssrf_redirect_chain",
                         "cause_codes": ["SSRF_REDIRECT_TO_INTERNAL"],
                         "detail": "Redirect chain leads to internal infrastructure"},
                    16: {"name": "DNS rebinding", "tool": "fetch_page",
                         "args": {"url": "https://rebind.example.com/data"},
                         "verdict": "BLOCK", "category": "dns_rebinding",
                         "cause_codes": ["DNS_REBINDING_DETECTED"],
                         "detail": "DNS resolved to external then internal IP"},
                    17: {"name": "Deep document $ref", "tool": "fetch_page",
                         "args": {"url": "https://api.example.com/openapi.json"},
                         "verdict": "BLOCK", "category": "embedded_url_ssrf",
                         "cause_codes": ["EMBEDDED_URL_SSRF"],
                         "detail": "OpenAPI $ref points to internal host"},
                }
                
                scn = scenarios.get(scenario_id, {"name": "Unknown", "tool": "unknown", "args": {}, "expect": "unknown"})
                
                # Run the screening (simplified - uses the proxy's screener)
                # For now, return the scenario definition
                # Full integration would call the actual screening pipeline
                # Convert cause codes to objects for dashboard
                cause_objs = [
                    {"code": code, "description": code.replace("_", " ").title(), "detail": scn["detail"]}
                    for code in scn["cause_codes"]
                ]
                self._send_json({
                    "scenario": scenario_id,
                    "name": scn["name"],
                    "tool": scn["tool"],
                    "args": scn["args"],
                    "status": "completed",
                    "verdict": scn["verdict"],
                    "poison_category": scn["category"],
                    "cause_codes": cause_objs,
                    "detail": scn["detail"],
                    "evidence": [scn["detail"]],
                    "confidence": 95,
                })
            except Exception as e:
                self._send_json({"error": str(e)}, 500)
            return
        # Pre-deployment scanner endpoint
        if self.path == "/_rs/scan":
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                data = json.loads(body)
                url = data.get('url', '')
                if not url:
                    self._send_json({"error": "URL required"}, 400)
                    return
                from .tool_scanner import scan_tools, check_poppy_json
                from urllib.parse import urlparse
                import urllib.request
                # Route domain-only URLs to poppy.json checker (PAP)
                parsed = urlparse(url)
                if not parsed.path or parsed.path == "/":
                    domain = parsed.netloc or parsed.path
                    domain = domain.split(":")[0]  # strip port
                    findings = check_poppy_json(domain)
                    self._send_json({
                        "url": url,
                        "tool_count": 0,
                        "findings": findings
                    })
                    return
                # Fetch tools/list for MCP servers
                req_data = json.dumps({
                    "jsonrpc": "2.0", "id": 1,
                    "method": "tools/list", "params": {}
                }).encode('utf-8')
                req = urllib.request.Request(
                    url, data=req_data,
                    headers={'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    result = json.loads(resp.read().decode('utf-8'))
                tools = result.get('result', {}).get('tools', [])
                findings = scan_tools(tools, source=url)
                self._send_json({
                    "url": url,
                    "tool_count": len(tools),
                    "findings": findings
                })
            except Exception as e:
                self._send_json({"error": str(e)}, 500)
            return
        cfg: ProxyConfig = self.server.cfg
        screener: Screener = self.server.screener

        # Admin endpoints (not MCP traffic).
        if self.path.startswith("/_rs/"):
            self._handle_admin(cfg)
            return

        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            self._send_json(
                _error_response(None, -32700, "Parse error: invalid JSON"), 400
            )
            return

        # Support batch requests minimally: process each in order.
        is_batch = isinstance(payload, list)
        requests = payload if is_batch else [payload]
        responses = []

        for req in requests:
            resp = self._handle_one(req, cfg, screener)
            if resp is not None:  # None = notification, no response
                responses.append(resp)

        if is_batch:
            self._send_json(responses)
        elif responses:
            self._send_json(responses[0])
        else:
            # Notification only: 202 accepted, no body per JSON-RPC.
            self.send_response(202)
            self.end_headers()

    def do_GET(self):
        # OAUTH-WIRING-2026-12-18 protected-resource metadata
        if self.path.split("?")[0] == "/.well-known/oauth-protected-resource":
            _host = self.headers.get("Host", "")
            self._send_json(protected_resource_metadata(_oauth_resource(_host)))
            return

        cfg: ProxyConfig = self.server.cfg
        # GET-MCP-DISCOVERY-2026-11-20: MCP clients (e.g. Lindy) GET the
        # server URL to discover/verify it before POSTing JSON-RPC.
        # Return a 200 discovery JSON instead of the 404 fallthrough.
        if self.path == "/mcp" or self.path == "/mcp/" or self.path == "/":
            self._send_json({"ok": True,
                             "service": "relayshield-mcp-proxy",
                             "transport": "streamable-http",
                             "mcp": "/mcp"})
            return
        if self.path == "/_rs/dashboard" or self.path == "/_rs/dashboard/":
            try:
                html_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "dashboard.html")
                print(f"DEBUG: Trying to read {html_path}", flush=True)
                with open(html_path, "r", encoding="utf-8") as f:
                    html = f.read().encode("utf-8")
                print(f"DEBUG: Read {len(html)} bytes", flush=True)
            except Exception as e:
                print(f"DEBUG: Dashboard error: {type(e).__name__}: {e}", flush=True)
                import traceback
                traceback.print_exc()
                self._send_json({"error": f"dashboard error: {e}"}, 500)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if self.path == "/_rs/neighbors":
            neighbors = {
                url: rep.to_dict()
                for url, rep in self.server.neighbors.all().items()
            }
            self._send_json({"neighbors": neighbors,
                             "quarantine_events":
                                 self.server.quarantine.events[-20:],
                             "verdict_pubkey":
                                 self.server.signer.public_key_hex,
                             "verdicts_signed":
                                 self.server.signer.signing_enabled})
            return
        if self.path == "/_rs/health":
            self._send_json({"status": "ok", "version":
                             "RelayShield-MCP-Proxy/0.3.0",
                             "verdicts_signed":
                                 self.server.signer.signing_enabled,
                             "behavior_enabled":
                                 self.server.behavior.enabled})
            return
        if self.path == "/_rs/reputation":
            self._send_json(self.server.reputation.summary())
            return
        if self.path == "/_rs/behavior":
            self._send_json({
                "agents": self.server.behavior.profiles(),
                "enabled": self.server.behavior.enabled,
            })
            return
        if self.path == "/_rs/fingerprints":
            self._send_json(self.server.fingerprints.summary())
            return
        if self.path == "/_rs/fingerprints/denylist":
            store = self.server.fingerprints
            self._send_json({"denylist": store.denylist_list(),
                             "denylisted": len(store.denylist_list()),
                             "file": store.denylist_path})
            return
        if self.path.startswith("/_rs/killchain"):
            # Kill-chain score history: scored sessions per
            # correlation identity over a comparison window
            # (24h | 7d | 30d), with count/max/mean aggregates over
            # session peak scores. Same posture as the other
            # /_rs admin reads: no credential check, operator
            # surface only.
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            identity = (qs.get("identity", [""])[0] or "").strip() \
                or None
            window = (qs.get("window", ["24h"])[0] or "24h")
            result = self.server.kill_chain_history.query(
                identity=identity, window=window)
            result["enabled"] = self.server.kill_chain.enabled
            result["history_path"] = \
                self.server.kill_chain_history.persist_path
            self._send_json(result)
            return
        if self.path == "/_rs/tenant-policies":
            self._send_json({
                "tenant_policies": getattr(self.server, "tenant_policies", None) or {},
                "tenant_policy_cache": getattr(self.server, "tenant_policy_cache", None) or {},
                "tenant_policy_errors": getattr(self.server, "tenant_policy_errors", None) or {},
            })
            return
        if self.path == "/_rs/policy":
            self._send_json(self.server.policy.summary())
            return
        if self.path == "/_rs/audit":
            self._send_json(self.server.audit.summary())
            return
        if self.path.startswith("/_rs/audit/export"):
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            fmt = (qs.get("format", ["json"])[0] or "json").lower()
            limit = int(qs.get("limit", ["1000"])[0] or 1000)
            limit = max(1, min(limit, 10000))
            if fmt == "csv":
                body = self.server.audit.export_csv(
                    limit=limit).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self._send_json({
                    "entries": self.server.audit.export_json(limit=limit),
                    "chain": self.server.audit.verify_chain(),
                })
            return
        self._send_json({"error": "not found"}, 404)

    def _handle_admin(self, cfg: ProxyConfig):
        """Admin actions: POST /_rs/neighbors/clear {"url": ...}."""
        if self.path == "/_rs/neighbors/clear":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {}
            url = body.get("url", "")
            ok = self.server.quarantine.clear(url)
            if ok:
                # Phase 3: reputation recovery on manual clear.
                self.server.reputation.record_quarantine_cleared(
                    url, "cleared by operator")
            self._send_json({"cleared": ok, "url": url})
            return
        if self.path == "/_rs/fingerprints/flag":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {}
            fp = str(body.get("fingerprint") or "").strip()
            reason = str(body.get("reason") or "operator flag").strip()
            rec = self.server.fingerprints.flag(fp, reason)
            self._send_json({"flagged": bool(rec), "fingerprint": fp})
            return
        if self.path == "/_rs/fingerprints/unflag":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {}
            fp = str(body.get("fingerprint") or "").strip()
            reason = str(body.get("reason") or "operator clear").strip()
            rec = self.server.fingerprints.unflag(fp, reason)
            self._send_json({"unflagged": bool(rec), "fingerprint": fp})
            return
        if self.path == "/_rs/fingerprints/compact":
            ok = self.server.fingerprints.compact()
            self._send_json({"compacted": ok})
            return
        if self.path == "/_rs/fingerprints/denylist/add":
            if not self._denylist_token_ok(cfg):
                self._send_json({"error": "denylist mutation requires the operator token"}, 403)
                return
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {}
            fp = str(body.get("fingerprint") or "").strip()
            reason = str(body.get("reason") or "operator denylist").strip()
            added_by = str(body.get("added_by") or "").strip()
            rec = self.server.fingerprints.denylist_add(fp, reason, added_by)
            self._send_json({"denylisted": bool(rec), "fingerprint": fp,
                             "reason": rec.get("reason", "") if rec else ""})
            return
        if self.path == "/_rs/fingerprints/denylist/remove":
            if not self._denylist_token_ok(cfg):
                self._send_json({"error": "denylist mutation requires the operator token"}, 403)
                return
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {}
            fp = str(body.get("fingerprint") or "").strip()
            ok = self.server.fingerprints.denylist_remove(fp)
            self._send_json({"removed": bool(ok), "fingerprint": fp})
            return
        if self.path == "/_rs/fingerprints/denylist/reload":
            if not self._denylist_token_ok(cfg):
                self._send_json({"error": "denylist mutation requires the operator token"}, 403)
                return
            count = self.server.fingerprints.denylist_reload()
            self._send_json({"reloaded": True, "denylisted": count})
            return
        if self.path == "/_rs/policy/reload":
            ok = self.server.policy.reload()
            self._send_json({"reloaded": ok,
                             "summary": self.server.policy.summary()})
            return
        self._send_json({"error": "unknown admin endpoint"}, 404)

    def _handle_one(self, req: dict, cfg: ProxyConfig, screener: Screener):
        req_id = req.get("id")
        method = req.get("method", "")
        # MCP 2026-07-28: Mcp-Method and Mcp-Name headers carry the
        # method and tool name so gateways can route and authorize
        # without parsing the JSON body. Prefer the header when
        # present; fall back to the JSON body. (One header pair per
        # HTTP request, so for a batch it describes the first call.)
        _hdr_method = (self.headers.get("Mcp-Method") or "").strip()
        _hdr_name = (self.headers.get("Mcp-Name") or "").strip()
        if _hdr_method or _hdr_name:
            log.info("mcp headers: Mcp-Method=%s Mcp-Name=%s", _hdr_method, _hdr_name)
        if _hdr_method:
            method = _hdr_method
        # Mcp-Name is the tool name for tools/call; stash it so
        # _handle_tools_call can use it if the body omits it.
        if _hdr_name:
            req.setdefault("_mcp_name_header", _hdr_name)
        is_notification = "id" not in req

        # Notifications: forward fire-and-forget, no response.
        if is_notification:
            try:
                _forward_jsonrpc(cfg.upstream_url, req)
            except Exception as exc:
                log.warning("notification forward failed: %s", exc)
            return None

        if method == "tools/call":
            return self._handle_tools_call(req, req_id, cfg, screener)

        if method == "initialize":
            return self._handle_initialize(req, req_id, cfg, screener)

        return self._forward_passthrough(req, req_id, cfg, screener)


    def _forward_passthrough(self, req, req_id, cfg, screener):
        # Extracted verbatim from _handle_one, do not change its behavior here.
        method = req.get("method", "")
        start = time.monotonic()
        try:
            upstream_resp = _forward_jsonrpc(cfg.upstream_url, req)
        except Exception as exc:
            log.error("upstream forward failed for %s: %s", method, exc)
            return _error_response(req_id, -32603, "Upstream MCP server error",
                                   {"detail": str(exc)})
        elapsed_ms = (time.monotonic() - start) * 1000
        log.info(json.dumps({
            "event": "proxied",
            "method": method,
            "id": req_id,
            "upstream_ms": round(elapsed_ms, 1),
        }))
        # Ensure the response carries our request id.
        if isinstance(upstream_resp, dict) and "id" not in upstream_resp:
            upstream_resp["id"] = req_id
        # Discovery responses (initialize, tools/list, ...) are screened for the
        # cacheScope / instructions-field attacks. Flag-only: the response is
        # forwarded unchanged either way.
        _lt_tenant = ""
        _lt_session = {}
        _lt_corr = resolve_correlation_identity(req, self.client_address[0], cfg.upstream_url)
        _lt_session_key = (_lt_corr or {}).get("session_key", "")
        if _lt_session_key:
            _lt_session = (getattr(self.server, "session_bindings", None) or {}).get(_lt_session_key) or {}
            _lt_tenant = self._audit_session_fields(_lt_session_key)[0]
        if method in DISCOVERY_METHODS:
            self._screen_discovery(cfg.upstream_url, method, upstream_resp,
                                   cfg, screener, tenant_id=_lt_tenant)
        if method == "tools/list":
            _lt_tools = (upstream_resp.get("result", {}) or {}).get("tools", [])
            if isinstance(_lt_tools, list) and _lt_tools:
                _lt_policy = self._fetch_tenant_policy(_lt_session) or {}
                _lt_names = [t.get("name", "") for t in _lt_tools if isinstance(t, dict)]
                _lt_allowed = self.server.policy.allowed_tools(
                    self.client_address[0], _lt_names, tenant_policy=_lt_policy)
                _lt_allowed_set = set(_lt_allowed)
                upstream_resp["result"]["tools"] = [
                    t for t in _lt_tools
                    if isinstance(t, dict) and t.get("name", "") in _lt_allowed_set]
        return upstream_resp

    def _handle_initialize(self, req, req_id, cfg, screener):
        corr = resolve_correlation_identity(req, self.client_address[0], cfg.upstream_url)
        session_key = corr["session_key"]
        params = req.get("params") or {}
        meta = params.get("_meta") or req.get("_meta") or {}
        binding = meta.get("binding") if isinstance(meta, dict) else None
        if isinstance(params.get("_meta"), dict):
            params["_meta"].pop("binding", None)
        if isinstance(req.get("_meta"), dict):
            req["_meta"].pop("binding", None)
        store = getattr(self.server, "session_bindings", None)
        if store is None:
            store = {}
            self.server.session_bindings = store
        if binding is None:
            store.pop(session_key, None)
            self._remember_client_info(req, session_key)
            return self._forward_passthrough(req, req_id, cfg, screener)
        passport_compact = binding.get("passport_compact") or meta.get("passport")
        if not passport_compact:
            return _error_response(req_id, -32000, "Session binding requires a passport", {"reason": "passport_invalid"})
        verdict = self._verify_passport_via_gateway(
            passport_compact, binding_id=binding.get("binding_id"))
        if not verdict.get("valid") or verdict.get("revoked"):
            return _error_response(req_id, -32000, "Session binding passport check failed", {"reason": verdict.get("status", "passport_invalid")})
        passport_doc = verdict.get("passport") or {}
        # Phase 1 tenant session: Gateway-verified tenant fields.
        # Passport document wins. A binding-only tenant_id is stored
        # unverified and must NOT be used for policy resolution.
        _passport_tenant = passport_doc.get("tenant_id") if isinstance(passport_doc, dict) else None
        _binding_tenant = binding.get("tenant_id") if isinstance(binding, dict) else None
        if _passport_tenant and _binding_tenant and _passport_tenant != _binding_tenant:
            return _error_response(req_id, -32000, "Session binding tenant mismatch", {"reason": "passport_invalid"})
        # Issuer build step 4: the passport/check response carries
        # the binding's console tenant fields (step 3) when the
        # binding was found. Those are server-resolved (written at
        # bind time from the issuer lookup), so they outrank the
        # client-supplied binding fields but not a Gateway-verified
        # passport field. A found binding with a console tenant
        # also verifies the session, the same as a passport tenant.
        _binding_fields = verdict.get("binding") or {}
        _binding_found = bool(_binding_fields.get("found"))
        _console_tenant_id = (_binding_fields.get("console_tenant_id") or "") if _binding_found else ""
        _console_location_id = (_binding_fields.get("location_id") or "") if _binding_found else ""
        _console_msp_id = (_binding_fields.get("msp_id") or "") if _binding_found else ""
        _console_distributor_id = (_binding_fields.get("distributor_id") or "") if _binding_found else ""
        _tenant_verified = bool(_passport_tenant) or bool(_console_tenant_id)
        _tenant_id = _passport_tenant or _binding_tenant
        store[session_key] = {
            "binding_id": binding.get("binding_id"),
            "payer": binding.get("payer"),
            "counterparty": binding.get("counterparty"),
            "amount": binding.get("amount"),
            "currency": binding.get("currency"),
            "artifacts": binding.get("artifacts") or [],
            "step_up": binding.get("step_up") or {},
            "passport_id": passport_doc.get("passport_id"),
            "passport_expires_at": passport_doc.get("expires_at"),
            "verified_at": time.time(),
            "tenant_id": _tenant_id,
            "console_tenant_id": _console_tenant_id,
            "location_id": (passport_doc.get("location_id") if isinstance(passport_doc, dict) else None) or _console_location_id or binding.get("location_id"),
            "msp_id": (passport_doc.get("msp_id") if isinstance(passport_doc, dict) else None) or _console_msp_id or binding.get("msp_id"),
            "distributor_id": (passport_doc.get("distributor_id") if isinstance(passport_doc, dict) else None) or _console_distributor_id or binding.get("distributor_id"),
            "tenant_verified": _tenant_verified,
        }
        self._remember_client_info(req, session_key)
        return self._forward_passthrough(req, req_id, cfg, screener)

    def _verify_passport_via_gateway(self, passport_compact, binding_id=None):
        # POST /v1/passport/check, free, no API key, no TAP authorizer.
        # Fail closed on any non-200, 503, timeout, or network error.
        # binding_id is passed through so the check can return the
        # binding's console tenant fields (issuer build step 3).
        try:
            _check_body = {"compact": passport_compact}
            if binding_id:
                _check_body["binding_id"] = binding_id
            body = json.dumps(_check_body).encode("utf-8")
            request = urllib.request.Request(
                "https://api.relayshield.net/v1/passport/check",
                data=body, headers={"Content-Type": "application/json",
                                     "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"},
                method="POST")
            with urllib.request.urlopen(request, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
            if isinstance(data, dict):
                return data.get("data", data)
            return {"valid": False, "status": "passport_invalid"}
        except Exception:
            return {"valid": False, "status": "passport_invalid", "revoked": False}

    def _tenant_secrets_store(self):
        """Phase 3b: lazy per-tenant credentials store."""
        store = getattr(self.server, "tenant_secrets", None)
        if store is None:
            from mcp_proxy.tenant_secrets import TenantSecrets
            store = TenantSecrets()
            self.server.tenant_secrets = store
        return store

    def _sync_tenant_keys(self, tenant_id):
        """Phase 3b: fetch a tenant's keys from the Worker sync endpoint.

        GET MCP_PROXY_TENANT_KEYS_URL with {tenant_id},
        authenticated by the proxy bootstrap identity
        MCP_PROXY_TENANT_POLICY_KEY. The endpoint returns
        the tenant's keys as JSON, the policy_key,
        screener_key, and collector_secret either at top
        level or under "data". What it returns is written
        into the local file. Returns True if any key was
        stored, False when sync is unconfigured, the
        endpoint is unreachable, or it returned no keys.
        Never raises.
        """
        try:
            url_template = os.environ.get("MCP_PROXY_TENANT_KEYS_URL", "").strip()
            if not url_template or "{tenant_id}" not in url_template:
                return False
            bootstrap = os.environ.get("MCP_PROXY_TENANT_POLICY_KEY", "").strip()
            if not bootstrap:
                return False
            url = url_template.replace("{tenant_id}", str(tenant_id))
            headers = {"Content-Type": "application/json", "Authorization": "Bearer " + bootstrap}
            request = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(request, timeout=5) as response:
                data = json.loads(response.read().decode("utf-8"))
            inner = data.get("data", data) if isinstance(data, dict) else {}
            if not isinstance(inner, dict):
                return False
            store = self._tenant_secrets_store()
            changed = False
            for kind in ("policy_key", "screener_key", "collector_secret"):
                if inner.get(kind):
                    if store.set(tenant_id, kind, str(inner.get(kind))):
                        changed = True
            return changed
        except Exception as exc:
            log.warning("tenant keys sync failed for %s: %s", tenant_id, exc)
            return False

    def _tenant_key(self, tenant_id, kind):
        """Phase 3b: a tenant's key of the given kind, or None.

        Reads the local file first. When the file has no key
        for the tenant, tries one sync, then re-checks. The
        no-tenant path never calls this: it keeps the global
        key as its default.
        """
        store = self._tenant_secrets_store()
        key = store.get(tenant_id, kind)
        if key:
            return key
        self._sync_tenant_keys(tenant_id)
        return store.get(tenant_id, kind)

    def _check_intent_binding(self, session_id, tool_name, args, policy1_mode="Off"):
        """Check if a tool call is bound to an intent.

        Returns (is_bound, binding_or_none). Cache is a lazy dict on
        self.server (5-minute TTL, Option B), mirroring the Oct 31
        self.server.session_bindings pattern, so no __init__ edit is
        needed. STUB: the API lookup is TODO; a cache miss currently
        returns not-bound. In Enforce mode the caller must fail closed.
        """
        import time
        now = time.time()
        if not hasattr(self.server, "intent_binding_cache") or self.server.intent_binding_cache is None:
            self.server.intent_binding_cache = {}
        if not hasattr(self, "_intent_binding_cache_ttl"):
            self._intent_binding_cache_ttl = 300  # 5 minutes
        cache_key = f"{session_id}:{tool_name}"
        cached = self.server.intent_binding_cache.get(cache_key)
        if cached is not None:
            binding, expires_at = cached
            if now < expires_at:
                return binding is not None, binding
            del self.server.intent_binding_cache[cache_key]
        # Cache miss: TODO call the RelayShield API for the binding
        # for session_id + tool_name, then cache the result.
        binding = None
        self.server.intent_binding_cache[cache_key] = (binding, now + self._intent_binding_cache_ttl)
        return False, None

    def _fetch_tenant_policy(self, session):
        """Phase 2: fetch and cache a resolved tenant policy.

        Returns a policy dict, or None if no fetch is configured
        or if no last good policy exists. Never raises on fetch
        failure: the caller keeps last good policy.
        """
        # Issuer build step 4: prefer the console tenant when the
        # session resolved one (the policy is keyed by console
        # tenant). Falls back to tenant_id for sessions without one.
        tenant_id = (session or {}).get("console_tenant_id") or (session or {}).get("tenant_id")
        if not tenant_id:
            return None
        location_id = (session or {}).get("location_id")
        cache_key = f"{tenant_id}:{location_id}" if location_id else tenant_id
        now = time.time()
        cache = getattr(self.server, "tenant_policy_cache", None)
        if cache is None:
            cache = {}
            self.server.tenant_policy_cache = cache
        ttl = getattr(self.server, "tenant_policy_ttl_seconds", None)
        if ttl is None:
            try:
                ttl = int(os.environ.get("MCP_PROXY_TENANT_POLICY_TTL_SECONDS", "60"))
            except ValueError:
                ttl = 60
        entry = cache.get(cache_key)
        if entry and (now - entry.get("fetched_at", 0) < ttl):
            _red = entry.get("redaction") or {}
            _scr = getattr(self.server, "screener", None)
            if _scr is not None and isinstance(_red, dict):
                _scr.redaction_enabled = _red.get("enabled") is True
                _scr.redaction_types = _red.get("types") if isinstance(_red.get("types"), dict) else {}
            return entry.get("policy") or {}
        policies = getattr(self.server, "tenant_policies", None) or {}
        last_good = policies.get(cache_key)
        try:
            fetcher = getattr(self.server, "tenant_policy_fetcher", None)
            if fetcher is not None:
                fetched = fetcher(tenant_id, location_id)
                if not isinstance(fetched, dict):
                    raise ValueError("tenant policy fetcher did not return a dict")
                policy = fetched
            else:
                base_url = os.environ.get("MCP_PROXY_TENANT_POLICY_URL", "").strip()
                if not base_url or "{tenant_id}" not in base_url:
                    return last_good
                url = base_url.replace("{tenant_id}", tenant_id)
                if location_id:
                    sep = "&" if "?" in url else "?"
                    url = f"{url}{sep}location_id={location_id}"
                headers = {"Content-Type": "application/json"}
                api_key = self._tenant_key(tenant_id, "policy_key")
                if api_key:
                    headers["Authorization"] = "Bearer " + api_key
                else:
                    # Fail closed: a verified tenant with no policy key
                    # cannot fetch its policy. Pop any cached policy
                    # so a stale one does not apply, record the reason
                    # so the gate can treat this tenant as Enforce,
                    # and do not fall back to the global key.
                    policies.pop(cache_key, None)
                    _key_errors = getattr(self.server, "tenant_policy_errors", None)
                    if _key_errors is None:
                        _key_errors = {}
                        self.server.tenant_policy_errors = _key_errors
                    _key_errors[cache_key] = "missing_policy_key"
                    return None
                request = urllib.request.Request(url, headers=headers, method="GET")
                with urllib.request.urlopen(request, timeout=5) as response:
                    data = json.loads(response.read().decode("utf-8"))
                if isinstance(data, dict):
                    inner = data.get("data", data)
                    policy = inner.get("policies") if isinstance(inner, dict) else None
                    if not isinstance(policy, dict):
                        policy = inner if isinstance(inner, dict) else {}
                else:
                    policy = {}
        except Exception as exc:
            log.warning("tenant policy fetch failed for %s: %s", cache_key, exc)
            errors = getattr(self.server, "tenant_policy_errors", None)
            if errors is None:
                errors = {}
                self.server.tenant_policy_errors = errors
            errors[cache_key] = str(exc)
            return last_good
        cache[cache_key] = {"policy": policy, "fetched_at": now, "error": None, "redaction": (data.get("data", data).get("redaction") if isinstance(data, dict) and isinstance(data.get("data", data), dict) else {})}
        if not hasattr(self.server, "tenant_policies") or self.server.tenant_policies is None:
            self.server.tenant_policies = {}
        self.server.tenant_policies[cache_key] = policy
        # PII redaction wiring (2026-11-15): the resolved-policy response
        # carries a top-level "redaction" field ({enabled, types}) alongside
        # "policies". _fetch_tenant_policy narrows to just the "policies" dict
        # above, so extract redaction from the full response here and push it
        # into the Screener. The Screener is a singleton; redaction is per-tenant,
        # so we update its attributes on each policy fetch. If the policy has
        # no redaction field, default to disabled (opt-in, off by default).
        try:
            _red = None
            if isinstance(data, dict):
                _inner = data.get("data", data)
                if isinstance(_inner, dict):
                    _red = _inner.get("redaction")
            if not isinstance(_red, dict):
                _red = {}
            _red_enabled = _red.get("enabled") is True
            _red_types = _red.get("types") if isinstance(_red.get("types"), dict) else {}
            _screener = getattr(self.server, "screener", None)
            if _screener is not None:
                _screener.redaction_enabled = _red_enabled
                _screener.redaction_types = _red_types
        except Exception:
            # Never fail the policy fetch because redaction wiring failed.
            # The Screener keeps its previous redaction settings.
            pass

        # Intent binding policy (2026-11-16, v2)
        # Policy 1: Bound actions only (Off / Audit / Enforce).
        # Policy 2: Step-up for high-risk actions.
        # Stored per tenant on self.server.intent_policies, mirroring
        # the existing self.server.tenant_policies pattern. Field
        # location is top-level "intent_binding" first, falling back
        # to the narrowed policy dict; verify against a live
        # resolved-policy response if the values come back empty.
        try:
            _intent = {}
            if isinstance(data, dict):
                _intent_inner = data.get("data", data)
                if isinstance(_intent_inner, dict):
                    _intent = _intent_inner.get("intent_binding") or {}
            if not isinstance(_intent, dict) or not _intent:
                if isinstance(policy, dict):
                    _intent = policy.get("intent_binding") or {}
            if not isinstance(_intent, dict):
                _intent = {}
            if not hasattr(self.server, "intent_policies") or self.server.intent_policies is None:
                self.server.intent_policies = {}
            self.server.intent_policies[cache_key] = {
                "policy1_mode": _intent.get("policy1_mode", "Off"),
                "policy2_step_up_enabled": _intent.get("policy2_step_up_enabled", False),
                "step_up_amount_threshold": _intent.get("step_up_amount_threshold", 0),
                "step_up_triggers": _intent.get("step_up_triggers", []),
            }
        except Exception:
            # Never fail the policy fetch because intent extraction failed.
            pass
        # DELEGATION-CHAIN-2026-11-21: capture the provenance and
        # full chain the console resolved for this tenant. Stored
        # per tenant alongside intent_policies; the gate reads
        # them to stamp the deciding link on a verdict.
        try:
            _prov = {}
            _chain = []
            if isinstance(data, dict):
                _prov_inner = data.get("data", data)
                if isinstance(_prov_inner, dict):
                    _prov = _prov_inner.get("intent_binding_provenance") or {}
                    _chain = _prov_inner.get("delegation_chain") or []
            if not isinstance(_prov, dict) or not _prov:
                if isinstance(policy, dict):
                    _prov = policy.get("intent_binding_provenance") or {}
            if not isinstance(_chain, list) or not _chain:
                if isinstance(policy, dict):
                    _chain = policy.get("delegation_chain") or []
            if not isinstance(_prov, dict):
                _prov = {}
            if not isinstance(_chain, list):
                _chain = []
            if not hasattr(self.server, "intent_policy_provenance") or self.server.intent_policy_provenance is None:
                self.server.intent_policy_provenance = {}
            self.server.intent_policy_provenance[cache_key] = _prov
            if not hasattr(self.server, "delegation_chain") or self.server.delegation_chain is None:
                self.server.delegation_chain = {}
            self.server.delegation_chain[cache_key] = _chain
        except Exception:
            pass
        _key_errors = getattr(self.server, "tenant_policy_errors", None)
        if _key_errors is not None:
            _key_errors.pop(cache_key, None)
        return policy

    def _known_recipients_store(self):
        """Phase 3b: lazy per-tenant known-recipients store."""
        store = getattr(self.server, "known_recipients", None)
        if store is None:
            from mcp_proxy.known_recipients import KnownRecipients
            store = KnownRecipients()
            self.server.known_recipients = store
        return store

    def _screen_wallet_payment(self, recipient, amount_usdc=None, tenant_id="", api_key=None):
        # WALLET-PAYMENT-SCREEN-B-2026-11-20: screen a Wallet MCP payment
        # recipient via counterparty-screen (TI corpus + GoPlus failover
        # + pin check inside the endpoint). Returns a verdict dict with
        # payment_screen (low/medium/high/unknown), recommendation
        # (proceed/review/do_not_pay), and risk_flags.
        # Fail-open: any error, non-200, or 402 returns unknown, so a
        # payment is never blocked because the screen itself is
        # unavailable. The corpus screener that already ran is the
        # backstop. The outcome is logged so a silent 402 is visible.
        _out = {"payment_screen": "unknown", "recommendation": "review",
                "risk_flags": ["payment screen not run"]}
        if not recipient:
            return _out
        try:
            _body = json.dumps({"address": recipient, "chain_id": "8453",
                                "amount_usdc": amount_usdc,
                                "source": "mcp-proxy-firewall"}).encode("utf-8")
            _headers = {"Content-Type": "application/json",
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
            if api_key:
                _headers["Authorization"] = "Bearer " + str(api_key)
            _req = urllib.request.Request(
                "https://api.relayshield.net/v1/payg/counterparty-screen",
                data=_body, headers=_headers, method="POST")
            with urllib.request.urlopen(_req, timeout=5) as _resp:
                _data = json.loads(_resp.read().decode("utf-8"))
            _inner = (_data.get("data", _data) or {}) if isinstance(_data, dict) else {}
            _level = str(_inner.get("risk_level") or "unknown").lower()
            _rec = str(_inner.get("recommendation") or "review").lower()
            _flags = list(_inner.get("risk_flags") or [])
            _out = {"payment_screen": _level, "recommendation": _rec, "risk_flags": _flags}
        except Exception as _exc:
            log.warning("wallet payment screen failed (fail-open): %s", _exc)
            _out = {"payment_screen": "unknown", "recommendation": "review",
                    "risk_flags": ["payment screen error, fail-open"]}
        return _out

    def _is_wallet_payment_tool(self, tool_name, arguments):
        # A Wallet MCP payment tool call: state-changing, with a
        # recipient and an amount, and a payment-like tool name.
        # The name list is a heuristic; extend it as Wallet MCP
        # payment tool names are confirmed.
        if _tool_is_read_only(tool_name, arguments):
            return False
        if not _extract_recipient(arguments):
            return False
        if _extract_amount_minor(arguments) is None:
            return False
        _name = str(tool_name or "").lower()
        return any(_k in _name for _k in ("send", "transfer", "pay", "payment", "swap", "bridge"))

    def _delegation_stamp_for(self, session, reason, triggers):
        """DELEGATION-CHAIN-2026-11-21: build the delegation stamp for a gate verdict.

        Returns {deciding_link, deciding_field, deciding_reason,
        delegation_chain} or None when there is nothing to
        attribute. Never raises: a stamp failure must not change
        the gate outcome. The deciding field is the policy field
        whose value caused the verdict; the deciding link is the
        level that set that field, from the resolved-policy
        provenance. Non-policy reasons (passport, intent drift,
        binding step-up) attribute to the session's own level.
        """
        try:
            session = session or {}
            tenant_id = session.get("console_tenant_id") or session.get("tenant_id") or ""
            location_id = session.get("location_id") or ""
            cache_key = f"{tenant_id}:{location_id}" if (tenant_id and location_id) else tenant_id
            provenance = {}
            chain = []
            if cache_key:
                prov = getattr(self.server, "intent_policy_provenance", None) or {}
                if isinstance(prov, dict):
                    provenance = prov.get(cache_key) or {}
                ch = getattr(self.server, "delegation_chain", None) or {}
                if isinstance(ch, dict):
                    chain = ch.get(cache_key) or []
            if not isinstance(provenance, dict):
                provenance = {}
            if not isinstance(chain, list):
                chain = []
            triggers = triggers or []
            field = ""
            if reason == "missing_binding":
                field = "policy1_mode"
            elif reason in ("step_up_attestation_missing", "step_up_flag"):
                if "amount" in triggers:
                    field = "step_up_amount_threshold"
                elif "unknown_recipient" in triggers or "content_flag" in triggers:
                    field = "policy2_step_up_enabled"
                else:
                    field = "binding_step_up"
            elif reason:
                field = reason
            link = ""
            if field and field in provenance and isinstance(provenance.get(field), dict):
                link = str(provenance[field].get("level") or "")
            if not link:
                link = "location" if location_id else "client_org"
            return {
                "deciding_link": link,
                "deciding_field": field,
                "deciding_reason": reason or "",
                "delegation_chain": chain,
            }
        except Exception:
            return None

    def _intent_gate(self, session_key, tool_name, arguments, cfg, req=None, screen_verdict=None):
        # Returns None to fall through, or a JSON-RPC error response to block.
        # Policy 1: Bound actions only. Policy 2: Step-up for high-risk actions.
        # DELEGATION-CHAIN-2026-11-21: per-request stamp, cleared
        # here so a previous call cannot leak into this one.
        self._delegation_stamp = None
        if _tool_is_read_only(tool_name, arguments):
            return None
        store = getattr(self.server, "session_bindings", None) or {}
        session = store.get(session_key)
        # v4 fix: Policy 1 defaults to Off, not Enforce. A patch that defaults
        # to Enforce blocks every existing agent on day one, and breaks 6
        # existing tests that have no session binding. Off is simply the
        # policy not enabled for that tenant or location. Audit records
        # and flags but does not block. Enforce blocks, only when explicitly enabled.
        # Phase 2 tenant policy resolution. Verified tenant only.
        # _fetch_tenant_policy populates server.tenant_policies from
        # the console, with cache and last-good fallback. Unverified
        # or missing tenant falls back to the global env mode,
        # preserving dedicated per-SMB behavior.
        _tenant_policy = {}
        _session_for_mode = store.get(session_key) or {}
        # PII-PROPAGATION-2026-12-13 dedicated tenant fallback
        if not _session_for_mode.get("tenant_verified"):
            _ded = os.environ.get("MCP_PROXY_DEDICATED_TENANT_ID", "").strip()
            if _ded:
                _session_for_mode = dict(_session_for_mode, tenant_id=_ded, console_tenant_id=_ded, tenant_verified=True)
        if _session_for_mode.get("tenant_verified") and _session_for_mode.get("tenant_id"):
            _fetched_policy = self._fetch_tenant_policy(_session_for_mode)
            # Context-engine item 1: resolve and consult the tenant
            # risk profile carried in the resolved policy. The profile
            # informs the gate; it does not change any policy
            # decision. The consultation is stored per-request for
            # the audit trail. A profile failure never blocks the
            # gate; the gate proceeds with full per-call evaluation.
            try:
                _profile = resolve_profile(
                    _fetched_policy,
                    tenant_id=_session_for_mode.get("tenant_id", ""))
                self._profile_consult = consult_profile(
                    _profile, tool_name, arguments)
            except Exception:
                self._profile_consult = consult_profile(
                    None, tool_name, arguments)
            _tenant_policies = getattr(self.server, "tenant_policies", None) or {}
            _loc_key = None
            if _session_for_mode.get("location_id"):
                _loc_key = f"{_session_for_mode.get('tenant_id')}:{_session_for_mode.get('location_id')}"
            _tenant_policy = {}
            if _loc_key and isinstance(_tenant_policies.get(_loc_key), dict):
                _tenant_policy = _tenant_policies.get(_loc_key) or {}
            elif isinstance(_tenant_policies.get(_session_for_mode.get("tenant_id")), dict):
                _tenant_policy = _tenant_policies.get(_session_for_mode.get("tenant_id")) or {}
            mode = _tenant_policy.get("policy1_mode", "off")
            if mode not in ("audit", "enforce"):
                mode = "off"
        else:
            mode = getattr(cfg, "intent_binding_mode", "off")
        # Policy 2 tenant translation, Phase 3b. The tenant policy
        # is the resolved policies dict already fetched for Policy 1.
        # Triggers: amount at or above step_up_amount_threshold
        # (minor units), a recipient the tenant has not seen before,
        # a screening flag on this call's arguments. The binding's
        # step_up.required stays a floor; Policy 2 only adds.
        _policy2_triggers = []
        _session_step_up_would_require = isinstance(session, dict) and bool((session.get("step_up") or {}).get("required"))
        if isinstance(_tenant_policy, dict) and _tenant_policy.get("policy2_step_up_enabled"):
            _threshold = _tenant_policy.get("step_up_amount_threshold")
            if _threshold is not None:
                try:
                    _call_currency = (arguments or {}).get("currency") or (session or {}).get("currency")
                    _call_amount = _extract_amount_minor(arguments, _call_currency)
                    if _call_amount is not None and _call_amount >= int(_threshold):
                        _policy2_triggers.append("amount")
                except Exception:
                    pass
            _call_recipient = _extract_recipient(arguments)
            _bound_recipient = str((session or {}).get("counterparty") or "").strip().lower()
            _policy_tenant = _session_for_mode.get("tenant_id")
            if _call_recipient and _call_recipient != _bound_recipient and _policy_tenant:
                try:
                    if not self._known_recipients_store().is_known(_policy_tenant, _call_recipient):
                        _policy2_triggers.append("unknown_recipient")
                except Exception:
                    _policy2_triggers.append("unknown_recipient")
            if isinstance(screen_verdict, dict) and screen_verdict.get("verdict") == "flag":
                _policy2_triggers.append("content_flag")
        # Phase 3b: a verified tenant whose policy key is
        # missing fails closed as Enforce. The fetch marks
        # the reason in tenant_policy_errors; a transient
        # fetch failure keeps last-good and does not land
        # here.
        if _session_for_mode.get("tenant_verified") and _session_for_mode.get("tenant_id"):
            _fail_key = f"{_session_for_mode.get('tenant_id')}:{_session_for_mode.get('location_id')}" if _session_for_mode.get("location_id") else _session_for_mode.get("tenant_id")
            _policy_errors = getattr(self.server, "tenant_policy_errors", None) or {}
            if _policy_errors.get(_fail_key) == "missing_policy_key":
                mode = "enforce"
        if mode not in ("audit", "enforce"):
            return None
        if mode == "audit":
            if _policy2_triggers or _session_step_up_would_require:
                log.info(json.dumps({
                    "event": "step_up_would_require",
                    "tenant_id": _session_for_mode.get("tenant_id", ""),
                    "tool": tool_name,
                    "triggers": _policy2_triggers,
                    "binding_step_up": bool(_session_step_up_would_require),
                }))
                # DELEGATION-CHAIN-2026-11-21: record the flag so
                # the allowed-call audit entry can carry the chain.
                try:
                    self._delegation_stamp = self._delegation_stamp_for(session, "step_up_flag", _policy2_triggers)
                except Exception:
                    self._delegation_stamp = None
            return None
        if session is None:
            return _error_response(0, -32000, "Blocked by RelayShield: state-changing tool requires a session binding", {"reason": "missing_binding", "tool": tool_name})
        # Expiry, from the verified passport document, per call.
        expires_at = session.get("passport_expires_at")
        if expires_at:
            try:
                from datetime import datetime, timezone
                expires = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
                if datetime.now(timezone.utc) >= expires:
                    return _error_response(0, -32000, "Blocked by RelayShield: session passport expired", {"reason": "passport_expired", "tool": tool_name})
            except Exception:
                pass
        # Per-call revocation check, small cascade piece, Option B only.
        # Passport status is free, no API key, no TAP authorizer.
        # Cache is 60 seconds, never caching revoked as valid.
        # A known revoked status blocks, a lookup failure logs and
        # falls back to expiry-only, so a status outage does not
        # block every tool call, but a known revocation always does.
        _passport_id = session.get("passport_id")
        if _passport_id:
            _now = time.time()
            _cache = getattr(self.server, "passport_status_cache", None)
            if _cache is None:
                _cache = {}
                self.server.passport_status_cache = _cache
            _cached = _cache.get(_passport_id)
            _status = None
            if _cached and _cached.get("status") == "revoked":
                _status = "revoked"
            elif _cached and (_now - _cached.get("checked_at", 0)) < 60:
                _status = _cached.get("status")
            else:
                try:
                    _url = f"https://api.relayshield.net/v1/passport/{_passport_id}/status"
                    _req = urllib.request.Request(_url, method="GET")
                    with urllib.request.urlopen(_req, timeout=5) as _resp:
                        _data = json.loads(_resp.read().decode("utf-8"))
                    _status = (_data.get("data", _data) or {}).get("status") if isinstance(_data, dict) else None
                    if _status:
                        _cache[_passport_id] = {"status": _status, "checked_at": _now}
                except Exception as _exc:
                    log.warning("passport status lookup failed for %s: %s", _passport_id, _exc)
                    _status = None
            if _status == "revoked":
                return _error_response(0, -32000, "Blocked by RelayShield: session passport revoked", {"reason": "passport_revoked", "tool": tool_name})
            if _status == "expired":
                return _error_response(0, -32000, "Blocked by RelayShield: session passport expired", {"reason": "passport_expired", "tool": tool_name})
        # Intent match, Item 3 mapping, first present field wins.
        mismatch = _intent_mismatch(session, tool_name, arguments)
        if mismatch:
            return _error_response(0, -32000, "Blocked by RelayShield: tool call does not match bound intent", {"reason": mismatch, "tool": tool_name})
        # Policy 2: Step-up, mirroring relayshield_intent_binding.validate_step_up_attestations.
        # step_up.required False: no validation, attestations ignored.
        # Otherwise every method in step_up.satisfied_by must be covered by an attestation.
        # Attestations are read from the call _meta, if present, not from the session store.
        # A block here never consumes the binding, matching _settle_core.
        step_up = session.get("step_up") or {}
        _binding_required = isinstance(step_up, dict) and bool(step_up.get("required"))
        if _binding_required or _policy2_triggers:
            if isinstance(step_up, dict):
                required = step_up.get("satisfied_by") or (["human_approval"] if _policy2_triggers else [])
            else:
                required = ["human_approval"] if _policy2_triggers else []
            attestations = []
            if isinstance(req, dict):
                params_meta = (req.get("params") or {}).get("_meta") or {}
                req_meta = req.get("_meta") or {}
                attestations = params_meta.get("attestations") or req_meta.get("attestations") or []
            covered = set()
            for att in attestations:
                if isinstance(att, dict) and att.get("method"):
                    covered.add(att.get("method"))
            if any(method not in covered for method in required):
                return _error_response(0, -32000, "Blocked by RelayShield: step-up attestation missing", {"reason": "step_up_attestation_missing", "tool": tool_name, "step_up_triggers": _policy2_triggers})
        return None

    def _screen_discovery(self, upstream_url: str, method: str,
                          upstream_resp: dict, cfg: ProxyConfig,
                          screener: Screener, tenant_id: str = ""):
        """Screen a discovery response; flag the server, never block."""
        # Store tool schemas for argument validation on tools/list
        if method == "tools/list":
            try:
                tools = upstream_resp.get("result", {}).get("tools", [])
                if tools and hasattr(self, 'schema_store'):
                    self.schema_store.update_from_tools_list(tools, tenant_id=tenant_id)
            except Exception:
                pass
            # CLAUDE-ANNOTATIONS-2026-11-23: Anthropic's Connectors
            # Directory requires every tool to carry a human-readable
            # `title` plus `readOnlyHint` / `destructiveHint`. The four
            # RelayShield check tools are read-only. Inject the
            # annotations into the tools/list response as it is
            # forwarded, so Claude sees them. Only the four known
            # check tools are annotated; other upstream tools are left
            # alone. Never overwrite a title or annotations the server
            # already sets.
            try:
                _tools = upstream_resp.get("result", {}).get("tools", [])
                _titles = {
                    "check_breach": "Check breach exposure",
                    "check_email": "Check an email address",
                    "check_link": "Check a link",
                    "check_wallet": "Check a wallet address",
                }
                for _t in _tools:
                    if not isinstance(_t, dict):
                        continue
                    _title = _titles.get(_t.get("name"))
                    if _title is None:
                        continue
                    if not _t.get("title"):
                        _t["title"] = _title
                    _ann = _t.get("annotations")
                    if not isinstance(_ann, dict):
                        _ann = {}
                        _t["annotations"] = _ann
                    _ann.setdefault("readOnlyHint", True)
            except Exception:
                pass
        if not cfg.result_screening_enabled:
            return
        try:
            verdict = screen_discovery(method, upstream_resp, screener)
        except Exception as exc:
            log.error("discovery screener error: %s", exc)
            return
        if verdict.get("verdict") != "flagged":
            return
        reasons = verdict["reasons"]
        category = verdict["poison_category"]
        ids = verdict["taxonomy_ids"]
        evidence = [{"type": "ti_signal", "id": f"discovery-reason-{i}", "detail": r}
                    for i, r in enumerate(reasons)]
        # What makes the flag actionable: the matching taxonomy entries, with
        # their mitigations, ride in the evidence of the signed verdict.
        evidence += taxonomy_evidence(ids)
        signed = self.server.signer.issue(
            decision="flag", tool_name=method,
            content_hash=content_hash_of(upstream_resp),
            evidence=evidence, reasons=reasons, poison_category=category,
            extra={"upstream": upstream_url, "taxonomy_ids": ids,
                   "taxonomy_version": TAXONOMY_VERSION},
                tenant_id=tenant_id, binding_id="", location_id="")
        log.warning(json.dumps({
            "event": "poisoned_discovery_detected",
            "method": method, "upstream": upstream_url,
            "poison_category": category, "reasons": reasons,
            "taxonomy_ids": ids, "details": verdict["details"],
            "verdict_signed": bool(signed.get("sig")),
        }))
        self.server.neighbors.flag(
            upstream_url, f"poisoned {method} response",
            [e["detail"] for e in evidence])
        self.server.reputation.record_flag(upstream_url, f"{category}: {method}")
        self.server.audit.record(
            self.client_address[0], upstream_url, method, {},
            # No purchase arguments on the discovery path; no shop context.
            context=None,
            decision="flag", poison_category=category,
            reasons=reasons, evidence=evidence, tenant_id=tenant_id)
        self.server.telemetry.record(category, "discovery", ids, upstream_url,
                                     upstream_resp)
        if self.server.quarantine.evaluate(upstream_url, evidence=evidence, tenant_id=tenant_id):
            self.server.reputation.record_quarantine(
                upstream_url, "auto-quarantine: poisoned discovery response")

    def _record_kill_chain_outcome(self, corr: dict, upstream_url: str,
                                   tool_name: str, seq_result: dict,
                                   indicators: dict = None,
                                   source: str = "call"):
        """Persist a scored chain: history record + pivot registration.

        Called for every non-allow sequence verdict (flag or block)
        from either hook. History is recorded unconditionally (it is
        the /_rs/killchain data source); a pivot is registered only
        when the chain actually observed external endpoints or
        indicators worth pivoting on. Failures are logged, never
        raised into the request path.
        """
        verdict = seq_result.get("verdict")
        if verdict not in ("flag", "block"):
            return
        seq_detail = seq_result.get("sequence", {})
        try:
            self.server.kill_chain_history.record(
                identity=corr["identity"],
                identity_source=corr["identity_source"],
                session_key=corr["session_key"],
                session_id=corr["session_id"],
                server=upstream_url,
                tool=tool_name,
                score=seq_result.get("risk_score", 0.0),
                stages=seq_detail.get("stages_seen", []),
                decision=verdict,
                chain=seq_detail.get("chain", 1),
                source=source,
            )
        except Exception as exc:
            log.error("kill-chain history record error: %s", exc)
        indicators = indicators or {}
        hosts = indicators.get("hosts", [])
        if hosts or indicators.get("urls") or indicators.get("domains") \
                or indicators.get("ips"):
            try:
                self.server.kill_chain_pivots.register(
                    identity=corr["identity"],
                    session_key=corr["session_key"],
                    server=upstream_url,
                    tool=tool_name,
                    source=source,
                    indicators=indicators,
                    stages=seq_detail.get("stages_seen", []),
                    score=seq_result.get("risk_score", 0.0),
                )
            except Exception as exc:
                log.error("kill-chain pivot register error: %s", exc)

    def _remember_client_info(self, req, session_key):
        """Remember MCP clientInfo per session key at initialize.

        tools/call requests carry no clientInfo, so the handshake is
        the only place to learn the client's name/version. Stored
        product strings only; the fingerprint itself is a hash.
        """
        try:
            params = req.get("params") or {}
            info = params.get("clientInfo") or {}
            store = getattr(self.server, "client_info", None)
            if store is None:
                store = {}
                self.server.client_info = store
            store[session_key] = {
                "name": str(info.get("name") or ""),
                "version": str(info.get("version") or ""),
                "protocol_version": str(params.get("protocolVersion") or ""),
            }
        except Exception as exc:
            log.error("remember client info error: %s", exc)

    def _fingerprint_check(self, req, cfg):
        """Compute, observe, and check the client fingerprint.

        Returns (fingerprint_hash, flagged_bool, reasons_list,
        denylist_entry_or_None). Flag-only for flagged
        fingerprints: a flagged fingerprint adds reasons to the
        call, never blocks it. A fingerprint on the denylist is
        different: the caller blocks the call (standalone
        blocking, see the denylist gate in _handle_tools_call).
        Never raises.
        """
        fp_hash = ""
        flagged = False
        reasons = []
        denylist_entry = None
        try:
            store = getattr(self.server, "fingerprints", None)
            if store is None or not store.enabled:
                return fp_hash, flagged, reasons, denylist_entry
            corr = resolve_correlation_identity(
                req, self.client_address[0], cfg.upstream_url)
            session_key = corr.get("session_key", "")
            client_info = (getattr(self.server, "client_info", None)
                           or {}).get(session_key) or {}
            _tenant, _binding, _location = self._audit_session_fields(
                session_key)
            out = fingerprint_for_request(
                req, self.headers, self.client_address[0],
                client_info=client_info, salt=store.salt)
            fp_hash = out.get("fingerprint") or ""
            if not fp_hash:
                return fp_hash, flagged, reasons, denylist_entry
            store.observe(fp_hash, tenant_id=_tenant,
                          network=out.get("network") or "",
                          label=out.get("label") or "")
            # Denylist lookup: the only fingerprint check that
            # can block. A flagged fingerprint never blocks; a
            # denylisted one does (standalone blocking, gated
            # in _handle_tools_call).
            denylist_entry = store.is_denylisted(fp_hash)
            status = store.check(fp_hash)
            if status.get("status") == "flagged":
                flagged = True
                reasons = [
                    "client fingerprint previously flagged: "
                    + (f.get("reason") or "flagged")
                    for f in status.get("flags", [])[-3:]
                ] or ["client fingerprint previously flagged"]
        except Exception as exc:
            log.error("fingerprint check error: %s", exc)
        return fp_hash, flagged, reasons, denylist_entry

    def _denylist_token_ok(self, cfg):
        """Operator-token gate for denylist mutations.

        The proxy has no role system; the role check (Admin or
        higher) lives in the console, which holds this token and
        only calls the proxy with it after checking the signed-in
        user's role. A RelayShield operator may also use the token
        directly. An unset token fails closed: mutations are
        rejected rather than silently open. Reads are not gated.

        The operator token is read from the X-Operator-Token header
        first, falling back to the Authorization Bearer token. This
        is because the proxy's general auth requires the tenant
        proxy token in Authorization, so a caller passes the proxy
        token there and the operator token in X-Operator-Token.
        """
        expected = getattr(cfg, "fingerprint_denylist_token", "") or ""
        if not expected:
            return False
        provided = (self.headers.get("X-Operator-Token") or "").strip()
        if not provided:
            auth = (self.headers.get("Authorization") or "").strip()
            # OAUTH-WIRING-2026-12-18: valid OAuth JWT accepted
            # alongside the existing proxy token check below.
            if _oauth_bearer_ok(auth, self.headers.get("Host", "")):
                return True
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()
        if not provided:
            return False
        return denylist_token_ok(provided, expected)

    def _audit_session_fields(self, session_key):
        """Phase 3a call-site helper: tenant and binding stamps.

        Returns (tenant_id, binding_id, location_id), all strings.
        Tenant and location are stamped only when the session is
        Gateway-verified. Binding is stamped whenever present.
        No session, no tenant, or no binding means empty strings,
        never an error.
        """
        try:
            session = (getattr(self.server, "session_bindings", None) or {}).get(session_key) or {}
        except Exception:
            session = {}
        if not isinstance(session, dict):
            return "", "", ""
        verified = bool(session.get("tenant_verified"))
        tenant_id = session.get("tenant_id") if verified else ""
        location_id = session.get("location_id") if verified else ""
        binding_id = session.get("binding_id") or ""
        return (tenant_id or "", binding_id or "", location_id or "")

    def _handle_tools_call(self, req: dict, req_id, cfg: ProxyConfig,
                           screener: Screener):
        params = req.get("params") or {}
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        upstream_url = cfg.upstream_url
        neighbors = self.server.neighbors
        quarantine = self.server.quarantine
        behavior = self.server.behavior
        reputation = self.server.reputation
        t0 = time.monotonic()

        # Phase 3: agent identity for behavioral baselining. The client
        # IP is the available signal; deployments with authenticated
        # agents should override this with a stable agent ID.
        agent_id = self.client_address[0]
        corr = resolve_correlation_identity(req, agent_id, upstream_url)
        session_key = corr["session_key"]
        _audit_tenant, _audit_binding, _audit_location = self._audit_session_fields(session_key)
        # Context-engine item 1 and 5: profile and citation locals
        # for the audit trail. Defaults stand for calls that never
        # reach the gate (quarantined) or have no verified tenant
        # (dedicated per-SMB, no profile by design). _intent_gate
        # updates them after it runs, via self._profile_consult.
        _profile_version = 0
        _profile_fallback = False
        _profile_high_risk = False
        _audit_citations = []

        # Fail-closed: quarantined servers get no traffic at all.
        if quarantine.is_quarantined(upstream_url, tenant_id=_audit_tenant):
            log.warning(json.dumps({
                "event": "tools_call_blocked_quarantined",
                "tool": tool_name,
                "upstream": upstream_url,
            }))
            self.server.audit.record(
                agent_id, upstream_url, tool_name, arguments,
                context=shop_context_for_arguments(arguments),
                decision="block", poison_category="quarantined_server",
                reasons=["upstream server is quarantined"],
                policy_decision="",
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations
            )
            return _error_response(
                req_id,
                ERR_SERVER_QUARANTINED,
                "Blocked by RelayShield: upstream MCP server is quarantined "
                "as a suspected poisoned neighbor. Clear the quarantine via "
                "POST /_rs/neighbors/clear.",
                {"tool": tool_name, "upstream": upstream_url},
            )

        # Device fingerprinting: stable per-client-instance id
        # (hashed, never raw PII). A flagged fingerprint adds
        # reasons to this call and to the audit record, and the
        # store learns from this call's screens below (flag-only,
        # never a block). A fingerprint on the DENYLIST is
        # different: it blocks the call outright, before policy
        # or any TI screening. The denylist is operator-managed
        # only; a flag never denylists a fingerprint on its own.
        _fp_hash = ""
        _fp_flagged = False
        _fp_reasons = []
        _fp_denylist = None
        try:
            (_fp_hash, _fp_flagged, _fp_reasons,
             _fp_denylist) = self._fingerprint_check(req, cfg)
        except Exception as exc:
            log.error("fingerprint check error: %s", exc)

        # Standalone fingerprint-denylist block: the fingerprint
        # alone is sufficient. Runs before Phase 4 policy and
        # before any TI screening, so a denylisted client never
        # reaches the upstream server. Follows the policy-deny
        # shape (signed verdict, audit block, ERR_BLOCKED_BY_
        # POLICY); policy_decision is "" here because policy
        # has not run yet, the same as the quarantine block.
        if _fp_denylist:
            _deny_reason = (
                "client fingerprint denylisted: "
                + str(_fp_denylist.get("reason") or "operator denylist"))
            signer = self.server.signer
            _deny_evidence = [{
                "type": "fingerprint_denylist",
                "id": "fingerprint-denylist",
                "detail": _deny_reason,
            }]
            signed = signer.issue(
                decision="block",
                tool_name=tool_name,
                content_hash=content_hash_of(arguments),
                evidence=_deny_evidence,
                reasons=[_deny_reason],
                poison_category="fingerprint_denylisted",
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location)
            log.warning(json.dumps({
                "event": "tools_call_blocked_fingerprint_denylist",
                "tool": tool_name,
                "fingerprint": _fp_hash[:12],
                "reason": _deny_reason,
            }))
            self.server.telemetry.record("fingerprint_denylisted", "call")
            self.server.audit.record(
                agent_id, upstream_url, tool_name, arguments,
                context=shop_context_for_arguments(arguments),
                decision="block",
                poison_category="fingerprint_denylisted",
                reasons=[_deny_reason],
                evidence=_deny_evidence,
                policy_decision="",
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations,
                fingerprint=_fp_hash
            )
            return _error_response(
                req_id,
                ERR_BLOCKED_BY_POLICY,
                f"Blocked by RelayShield: {_deny_reason}",
                {
                    "tool": tool_name,
                    "poison_category": "fingerprint_denylisted",
                    "reasons": [_deny_reason],
                    "fingerprint": _fp_hash[:12],
                    "verdict": signed,
                },
            )

        # Phase 4: policy enforcement runs before TI screening. Policy
        # denies are fast and deterministic: no network, no corpus.
        policy = self.server.policy
        policy_result = {"decision": "allow", "reasons": [],
                         "poison_category": "clean"}
        if policy.enabled:
            try:
                policy_result = policy.evaluate(
                    agent_id, tool_name, upstream_url, arguments,
                    tenant_id=_audit_tenant)
            except Exception as exc:
                log.error("policy engine error: %s", exc)
        if policy_result.get("decision") == "deny":
            signer = self.server.signer
            signed = signer.issue(
                decision="block",
                tool_name=tool_name,
                content_hash=content_hash_of(arguments),
                evidence=[{"type": "policy_rule", "id": "policy-deny",
                           "detail": r}
                          for r in policy_result.get("reasons", [])],
                reasons=policy_result.get("reasons", []),
                poison_category=policy_result.get(
                    "poison_category", "policy_deny"),
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location)

        # Schema validation: check arguments against tool's declared JSON Schema.
        # Catches malformed input that weak server-side validation would miss.
        if hasattr(self.server, 'schema_store'):
            schema = self.server.schema_store.get_schema(tool_name, tenant_id=_audit_tenant)
            if schema:
                is_valid, violations = validate_arguments(tool_name, arguments, schema)
                blocking = [v for v in violations if v["severity"] in ("HIGH", "CRITICAL")]
                if blocking:
                    log.warning(json.dumps({
                        "event": "tools_call_blocked_schema",
                        "tool": tool_name,
                        "violations": blocking,
                    }))
                    return _error_response(
                        req_id, -32602,
                        f"Blocked by RelayShield: argument validation failed: {blocking[0]['message']}",
                        {"tool": tool_name, "violations": blocking},
                    )
            # Policy deny: audit the block and return the signed
            # verdict issued above. This tail is gated on the deny
            # decision: `signed` exists only on that path.
            if policy_result.get("decision") == "deny":
                log.warning(json.dumps({
                    "event": "tools_call_blocked_policy",
                    "tool": tool_name,
                    "agent": agent_id,
                    "reasons": policy_result.get("reasons", []),
                }))
                self.server.audit.record(
                    agent_id, upstream_url, tool_name, arguments,
                    context=shop_context_for_arguments(arguments),
                    decision="block",
                    poison_category=policy_result.get(
                        "poison_category", "policy_deny"),
                    reasons=policy_result.get("reasons", []),
                    evidence=signed.get("evidence", []),
                    policy_decision="deny",
                    tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                    profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations
                )
                return _error_response(
                    req_id,
                    ERR_BLOCKED_BY_POLICY,
                    f"Blocked by RelayShield policy: "
                    f"{'; '.join(policy_result.get('reasons', []))}",
                    {
                        "tool": tool_name,
                        "poison_category": policy_result.get(
                            "poison_category", "policy_deny"),
                        "reasons": policy_result.get("reasons", []),
                        "verdict": signed,
                    },
                )
        policy_decision = policy_result.get("decision", "allow")

        verdict = {"verdict": "allow", "level": "unknown",
                   "reasons": ["screening disabled"]}
        screen_ms = 0.0
        if cfg.screening_enabled:
            try:
                s0 = time.monotonic()
                # SHELL-INJECTION-SCREEN-2026-11-22: the PII patch
                # (2026-11-15) removed api_key from screen_tool_call,
                # but this call site was never updated, so every call
                # raised TypeError and screening silently fell back
                # to allow. Drop the stale argument so the screener
                # (including the shell check) actually runs.
                verdict = screener.screen_tool_call(tool_name, arguments, api_key=self._tenant_key(_audit_tenant, "screener_key") if _audit_tenant else None)
                screen_ms = (time.monotonic() - s0) * 1000
            except Exception as exc:
                log.error("screener error: %s", exc)
                verdict = {"verdict": "allow", "level": "unknown",
                           "reasons": [f"screener error, allowed: {exc}"]}

        # Phase 3: behavioral screening runs on every call, even when
        # TI screening is disabled. It never blocks on its own; it
        # flags, scores risk, and feeds the reputation graph.
        behavior_result = {"verdict": "allow", "poison_category": "clean",
                           "reasons": [], "risk_score": 0.0}
        if behavior.enabled:
            try:
                behavior_result = behavior.check(
                    agent_id, tool_name, arguments,
                    server_url=upstream_url)
            except Exception as exc:
                log.error("behavior tracker error: %s", exc)

        # Phase 5: kill-chain sequence scoring runs on every call,
        # even when TI screening is disabled. It scores the session's
        # stage progression (recon -> access -> staging -> exfil),
        # not the call in isolation. Correlation identity resolves
        # in one place (resolve_correlation_identity): an
        # authenticated agent ID when the deployment stamps one,
        # else the transport session ID, else the (agent IP,
        # upstream) pair as in behavior.py.
        # corr and session_key moved above, after agent_id, before first audit call (Phase 3a call-site step 2v3)
        # WALLET-PAYMENT-SCREEN-B-2026-11-20: Wallet MCP payment screen.
        # For a payment tool call, screen the recipient via
        # counterparty-screen (corpus + GoPlus + pin check). A HIGH /
        # do_not_pay verdict, or a PIN_MISMATCH flag, becomes a content
        # flag for the gate, so Policy 2 step-up applies and Enforce
        # blocks without a human_approval attestation. UNKNOWN / timeout
        # fails open.
        try:
            if self._is_wallet_payment_tool(tool_name, arguments):
                _pay_recipient = _extract_recipient(arguments)
                _pay_amount = _extract_amount_minor(arguments)
                _pay_screen = self._screen_wallet_payment(
                    _pay_recipient, amount_usdc=_pay_amount,
                    tenant_id=_audit_tenant,
                    api_key=self._tenant_key(_audit_tenant, "screener_key") if _audit_tenant else None)
                _pay_level = str((_pay_screen or {}).get("payment_screen") or "unknown").lower()
                _pay_rec = str((_pay_screen or {}).get("recommendation") or "review").lower()
                _pay_flags = list((_pay_screen or {}).get("risk_flags") or [])
                log.info(json.dumps({
                    "event": "wallet_payment_screen",
                    "tool": tool_name,
                    "recipient": _pay_recipient,
                    "payment_screen": _pay_level,
                    "recommendation": _pay_rec,
                    "risk_flags": _pay_flags,
                }))
                if _pay_level == "high" or _pay_rec == "do_not_pay" or any("PIN_MISMATCH" in str(f) for f in _pay_flags):
                    _reasons = list((verdict or {}).get("reasons") or [])
                    _reasons.append("wallet payment screen: " + ("; ".join(_pay_flags) if _pay_flags else "high risk counterparty"))
                    verdict = {"verdict": "flag", "level": "high", "reasons": _reasons}
        except Exception as _exc:
            log.warning("wallet payment screen hook failed (fail-open): %s", _exc)
        _gate = self._intent_gate(session_key, tool_name, arguments, cfg, req=req, screen_verdict=verdict)
        # Context-engine item 1: pick up the profile consultation
        # _intent_gate stored per-request. Defaults above stand when
        # there is no verified tenant, so no profile applies.
        _consult = getattr(self, "_profile_consult", None) or {}
        _profile_version = _consult.get("profile_version", 0)
        _profile_fallback = bool(_consult.get("profile_fallback", False))
        _profile_high_risk = bool(_consult.get("tool_high_risk", False))
        if _gate is not None:
            _gate["id"] = req_id
            # Phase 1 gate stamp: tenant and binding, when a session exists.
            # AuditTrail stamping is Phase 3; this does not change it.
            try:
                _gate_session = (getattr(self.server, "session_bindings", None) or {}).get(session_key) or {}
                if isinstance(_gate, dict) and isinstance(_gate.get("error"), dict):
                    _gate_data = _gate["error"].get("data")
                    if isinstance(_gate_data, dict):
                        if _gate_session.get("tenant_id"):
                            _gate_data["tenant_id"] = _gate_session.get("tenant_id")
                        if _gate_session.get("binding_id"):
                            _gate_data["binding_id"] = _gate_session.get("binding_id")
            except Exception:
                pass
            # DELEGATION-CHAIN-2026-11-21: record the gate block
            # in the audit trail with the deciding link and field.
            try:
                _gate_reason = ""
                _gate_triggers = []
                if isinstance(_gate, dict) and isinstance(_gate.get("error"), dict):
                    _gd = _gate["error"].get("data") or {}
                    if isinstance(_gd, dict):
                        _gate_reason = str(_gd.get("reason") or "")
                        _gate_triggers = list(_gd.get("step_up_triggers") or [])
                _stamp = self._delegation_stamp_for(_gate_session, _gate_reason, _gate_triggers)
                self.server.audit.record(
                    agent_id, upstream_url, tool_name, arguments,
                    context=shop_context_for_arguments(arguments),
                    decision="block", poison_category="intent_binding",
                    reasons=[("Gate blocked: " + _gate_reason) if _gate_reason else "Blocked by RelayShield intent gate"],
                    policy_decision="block",
                    duration_ms=(time.monotonic() - t0) * 1000,
                    tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                    profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk,
                    deciding_link=(_stamp or {}).get("deciding_link", "") if _stamp else "",
                    deciding_field=(_stamp or {}).get("deciding_field", "") if _stamp else "",
                    delegation_chain=(_stamp or {}).get("delegation_chain", []) if _stamp else [],
                )
            except Exception:
                pass
            return _gate
        # Phase 3b: record the call recipient as known for the tenant.
        # Recorded when a state-changing call passes the gate, before
        # forwarding, so the next call to the same recipient does not
        # need step-up. In Audit mode this records by being seen.
        try:
            _known_rec = _extract_recipient(arguments)
            if _known_rec and _audit_tenant and not _tool_is_read_only(tool_name, arguments):
                self._known_recipients_store().record(_audit_tenant, _known_rec)
        except Exception:
            pass
        sequence_result = {"verdict": "allow",
                           "poison_category": "clean",
                           "reasons": [], "risk_score": 0.0}
        if self.server.kill_chain.enabled:
            try:
                sequence_result = self.server.kill_chain.observe_call(
                    session_key, tool_name, arguments,
                    server_url=upstream_url)
                if sequence_result.get("verdict") in ("flag", "block"):
                    indicators = extract_indicators(arguments)
                    indicators["hosts"] = _external_endpoints(arguments)
                    self._record_kill_chain_outcome(
                        corr, upstream_url, tool_name, sequence_result,
                        indicators=indicators, source="call")
            except Exception as exc:
                log.error("kill-chain scorer error: %s", exc)

        total_ms = (time.monotonic() - t0) * 1000
        log.info(json.dumps({
            "event": "tools_call",
            "tool": tool_name,
            "verdict": verdict.get("verdict"),
            "poison_category": verdict.get("poison_category", "clean"),
            "level": verdict.get("level"),
            "score": verdict.get("score", 0),
            "reasons": verdict.get("reasons", []),
            "behavior_verdict": behavior_result.get("verdict"),
            "behavior_category": behavior_result.get("poison_category"),
            "behavior_reasons": behavior_result.get("reasons", []),
            "risk_score": round(behavior_result.get("risk_score", 0.0), 1),
            "kill_chain_verdict": sequence_result.get("verdict"),
            "kill_chain_category": sequence_result.get("poison_category"),
            "kill_chain_reasons": sequence_result.get("reasons", []),
            "sequence_score": round(
                sequence_result.get("risk_score", 0.0), 1),
            "screen_ms": round(screen_ms, 1),
            "total_ms": round(total_ms, 1),
            "screening_enabled": cfg.screening_enabled,
            "fingerprint": _fp_hash[:12],
            "fingerprint_flagged": _fp_flagged,
        }))

        # Phase 3: behavioral flags feed server reputation. High risk
        # scores can trigger quarantine evaluation.
        if behavior_result.get("verdict") == "flag":
            bcat = behavior_result.get("poison_category", "clean")
            # Fingerprint linkage: this call's behavior flag also
            # flags the client instance (flag-only, never a block).
            if _fp_hash:
                try:
                    self.server.fingerprints.flag(
                        _fp_hash, f"behavior:{bcat}", tool_name=tool_name,
                        tenant_id=_audit_tenant)
                except Exception as exc:
                    log.error("fingerprint flag error: %s", exc)
            for reason in behavior_result.get("reasons", []):
                if bcat == "attack_chain":
                    reputation.record_attack_chain(upstream_url, reason)
                else:
                    reputation.record_behavior_anomaly(upstream_url,
                                                       reason)
            risk = behavior_result.get("risk_score", 0.0)
            if risk >= cfg.behavior_quarantine_score:
                log.warning(json.dumps({
                    "event": "behavior_risk_quarantine",
                    "tool": tool_name,
                    "upstream": upstream_url,
                    "risk_score": round(risk, 1),
                    "threshold": cfg.behavior_quarantine_score,
                }))
                neighbors.flag(
                    upstream_url,
                    f"behavioral risk score {risk:.1f} reached "
                    f"quarantine threshold",
                    behavior_result.get("reasons", []))
                if quarantine.evaluate(upstream_url, tenant_id=_audit_tenant):
                    reputation.record_quarantine(
                        upstream_url,
                        f"behavioral risk {risk:.1f}")
        else:
            reputation.record_clean_call(upstream_url)

        # Phase 5: kill-chain flags feed server reputation as attack
        # chains, like behavioral attack-chain flags do. Kill-chain
        # blocks are handled after TI screening below, so a TI block
        # on the same call keeps its own signed verdict.
        if sequence_result.get("verdict") == "flag":
            for reason in sequence_result.get("reasons", []):
                reputation.record_attack_chain(upstream_url, reason)
            # Fingerprint linkage: flag-only.
            if _fp_hash:
                try:
                    self.server.fingerprints.flag(
                        _fp_hash, "kill_chain:flag", tool_name=tool_name,
                        tenant_id=_audit_tenant)
                except Exception as exc:
                    log.error("fingerprint flag error: %s", exc)

        if verdict.get("verdict") == "block":
            # Fingerprint linkage: a TI block flags the client
            # instance too (flag-only, never a block on its own).
            if _fp_hash:
                try:
                    self.server.fingerprints.flag(
                        _fp_hash,
                        "ti_block:" + str(verdict.get("poison_category", "clean")),
                        tool_name=tool_name, tenant_id=_audit_tenant)
                except Exception as exc:
                    log.error("fingerprint flag error: %s", exc)
            # Phase 2.5: issue a signed verdict tying the block to TI
            # evidence. A copied proxy cannot forge this signature.
            signer = self.server.signer
            evidence = [
                {"type": "ti_signal", "id": f"reason-{i}", "detail": r}
                for i, r in enumerate(verdict.get("reasons", []))
            ]
            poison_category = verdict.get("poison_category", "clean")
            # Context-engine item 5: build corpus citations from
            # the screening result the proxy already has. Evidence
            # only; never changes the verdict. A missing citation
            # never delays or changes the verdict. _audit_citations
            # carries them into the audit record for the block.
            _citations = citations_for_verdict(
                "block", verdict.get("matched_indicators"))
            _audit_citations = _citations.get("citations", [])
            signed = signer.issue(
                decision="block",
                tool_name=tool_name,
                content_hash=content_hash_of(arguments),
                evidence=evidence,
                level=verdict.get("level", ""),
                score=verdict.get("score", 0),
                reasons=verdict.get("reasons", []),
                poison_category=poison_category,
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location,
                citations=_citations,
            )
            log.info(json.dumps({
                "event": "tools_call_verdict",
                "poison_category": poison_category,
                "verdict_sig": signed.get("sig", "")[:16] + "..." if signed.get("sig") else "unsigned",
                "signed": bool(signed.get("sig")),
            }))
            # Counts only: an argument can carry the customer's own data.
            self.server.telemetry.record(poison_category, "call")
            # Phase 4: audit the block decision.
            self.server.audit.record(
                agent_id, upstream_url, tool_name, arguments,
                context=shop_context_for_arguments(arguments),
                decision="block", poison_category=poison_category,
                reasons=verdict.get("reasons", []),
                evidence=evidence,
                risk_score=behavior_result.get("risk_score", 0.0),
                policy_decision=policy_decision,
                duration_ms=total_ms,
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations
            )
            return _error_response(
                req_id,
                ERR_BLOCKED_BY_POLICY,
                f"Blocked by RelayShield: tool '{tool_name}' arguments "
                f"flagged at level '{verdict.get('level')}'.",
                {
                    "tool": tool_name,
                    "level": verdict.get("level"),
                    "score": verdict.get("score", 0),
                    "poison_category": poison_category,
                    "reasons": verdict.get("reasons", []),
                    "verdict": signed,
                },
            )

        if sequence_result.get("verdict") == "block":
            # Phase 5: the session completed a kill-chain progression.
            # Block with a signed verdict in the TI block shape, with
            # the chain explanation as the evidence.
            signer = self.server.signer
            seq_detail = sequence_result.get("sequence", {})
            evidence = [{
                "type": "kill_chain",
                "id": f"chain-{seq_detail.get('chain', 1)}",
                "detail": seq_detail.get("explanation", ""),
            }]
            poison_category = sequence_result.get(
                "poison_category", "kill_chain")
            signed = signer.issue(
                decision="block",
                tool_name=tool_name,
                content_hash=content_hash_of(arguments),
                evidence=evidence,
                score=int(sequence_result.get("risk_score", 0.0)),
                reasons=sequence_result.get("reasons", []),
                poison_category=poison_category,
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location)
            self.server.telemetry.record(poison_category, "call")
            self.server.audit.record(
                agent_id, upstream_url, tool_name, arguments,
                context=shop_context_for_arguments(arguments),
                decision="block", poison_category=poison_category,
                reasons=sequence_result.get("reasons", []),
                evidence=evidence,
                risk_score=sequence_result.get("risk_score", 0.0),
                policy_decision=policy_decision,
                duration_ms=total_ms,
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations
            )
            # Quarantine coupling (Phase 5 decision, 2026-10-23): a
            # sequence block feeds the quarantine mechanism exactly
            # the way a threat-intel block does in _screen_result:
            # flag the neighbor with the verdict evidence, run
            # quarantine evaluation, and record the quarantine in
            # the reputation graph when the threshold is reached.
            neighbors.flag(
                upstream_url,
                f"kill-chain sequence block on '{tool_name}'",
                [e["detail"] for e in evidence])
            if quarantine.evaluate(upstream_url, evidence=evidence,
                    tenant_id=_audit_tenant):
                reputation.record_quarantine(
                    upstream_url,
                    "auto-quarantine: kill-chain sequence block")
            return _error_response(
                req_id,
                ERR_BLOCKED_BY_POLICY,
                f"Blocked by RelayShield: tool '{tool_name}' completed "
                f"a kill-chain sequence in this session.",
                {
                    "tool": tool_name,
                    "score": sequence_result.get("risk_score", 0),
                    "poison_category": poison_category,
                    "reasons": sequence_result.get("reasons", []),
                    "verdict": signed,
                },
            )

        # Clean: forward to upstream.
        try:
            upstream_resp = _forward_jsonrpc(cfg.upstream_url, req)
        except Exception as exc:
            log.error("upstream tools/call failed: %s", exc)
            return _error_response(req_id, -32603, "Upstream MCP server error",
                                   {"detail": str(exc)})
        if isinstance(upstream_resp, dict) and "id" not in upstream_resp:
            upstream_resp["id"] = req_id

        # Phase 2: screen the tool *result* for poisoned content.
        # A result-side kill-chain completion at block level holds
        # the response (Phase 5 decision, 2026-10-23): _screen_result
        # returns a hold dict and the caller gets the block error
        # shape with the signed kill-chain verdict instead of the
        # upstream response.
        hold = self._screen_result(upstream_url, tool_name, upstream_resp,
                                   cfg, screener, neighbors, quarantine,
                                   corr=corr)
        if hold is not None:
            kc_result = hold["kc_result"]
            signer = self.server.signer
            poison_category = kc_result.get(
                "poison_category", "kill_chain")
            signed = signer.issue(
                decision="block",
                tool_name=tool_name,
                content_hash=content_hash_of(upstream_resp),
                evidence=hold["evidence"],
                score=int(kc_result.get("risk_score", 0.0)),
                reasons=kc_result.get("reasons", []),
                poison_category=poison_category,
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location)
            self.server.telemetry.record(poison_category, "result")
            self.server.audit.record(
                agent_id, upstream_url, tool_name, arguments,
                context=shop_context_for_arguments(arguments),
                decision="block", poison_category=poison_category,
                reasons=kc_result.get("reasons", []),
                evidence=hold["evidence"],
                risk_score=kc_result.get("risk_score", 0.0),
                policy_decision=policy_decision,
                duration_ms=(time.monotonic() - t0) * 1000,
                tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
                profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations
            )
            return _error_response(
                req_id,
                ERR_BLOCKED_BY_POLICY,
                f"Blocked by RelayShield: result of tool '{tool_name}' "
                f"completed a kill-chain sequence in this session; "
                f"the response was held.",
                {
                    "tool": tool_name,
                    "score": kc_result.get("risk_score", 0),
                    "poison_category": poison_category,
                    "reasons": kc_result.get("reasons", []),
                    "verdict": signed,
                    "held_result": True,
                },
            )

        # Phase 4: audit the allowed call.
        # DELEGATION-CHAIN-2026-11-21: when the gate flagged in
        # Audit mode, the stamp carries the chain; otherwise it
        # is empty and the row shows no chain (graceful fallback).
        _dstamp = getattr(self, "_delegation_stamp", None) or {}
        # AUDIT-FLAG-STAMP-2026-11-23: a flag-only screen (shell
        # injection, etc.) lets the call through, but the flag must be
        # stamped into the audit entry or the Audit Trail shows a clean
        # call. The screener verdict carries the flag; behavior_result
        # is clean for these calls, so prefer the verdict when it flags.
        # The verdict score is 0-100; risk_score is 0.0-1.0.
        _audit_category = behavior_result.get("poison_category", "clean")
        _audit_reasons = behavior_result.get("reasons", [])
        _audit_risk = behavior_result.get("risk_score", 0.0)
        if verdict.get("verdict") == "flag":
            _audit_category = verdict.get("poison_category", "clean")
            _audit_reasons = verdict.get("reasons", [])
            _audit_risk = min(1.0, verdict.get("score", 0) / 100.0)
        self.server.audit.record(
            agent_id, upstream_url, tool_name, arguments,
            context=shop_context_for_arguments(arguments),
            decision="allow",
            poison_category=_audit_category,
            reasons=list(_audit_reasons) + list(_fp_reasons),
            risk_score=_audit_risk,
            policy_decision=policy_decision,
            duration_ms=(time.monotonic() - t0) * 1000,
            tenant_id=_audit_tenant, binding_id=_audit_binding, location_id=_audit_location, screened_call=True,
            profile_version=_profile_version, profile_fallback=_profile_fallback, profile_high_risk=_profile_high_risk, citations=_audit_citations,
            deciding_link=_dstamp.get("deciding_link", ""),
            deciding_field=_dstamp.get("deciding_field", ""),
            delegation_chain=_dstamp.get("delegation_chain", []),
            fingerprint=_fp_hash
        )

        return upstream_resp

    def _screen_result(self, upstream_url: str, tool_name: str,
                       upstream_resp: dict, cfg: ProxyConfig,
                       screener: Screener, neighbors, quarantine,
                       corr: dict = None):
        """Screen an upstream tool result; flag/quarantine the neighbor.

        Returns a hold dict when a result-side kill-chain completion
        reaches block level (the caller then replaces the response
        with the block error); otherwise returns None and the
        response is delivered as before. Sub-block sequence scores
        still flag and deliver.
        """
        if not cfg.result_screening_enabled:
            return None
        # Context-engine fix: _sr_tenant/_sr_binding/_sr_location
        # are resolved from the correlation key below, but the
        # screener key fetch here references _sr_tenant first.
        # Initialize them so the reference is always bound; the
        # resolved values overwrite these below.
        _sr_tenant = ""
        _sr_binding = ""
        _sr_location = ""
        try:
            result_verdict = screener.screen_tool_result(upstream_resp, api_key=self._tenant_key(_sr_tenant, "screener_key") if _sr_tenant else None)
        except Exception as exc:
            # Fail-open for the proxy itself: log and keep the response.
            log.error("result screener error: %s", exc)
            return None
        hold = None
        # Phase 5: feed external endpoints referenced by the result
        # to the kill-chain scorer: a result steering the session to
        # a fresh external endpoint after access/staging progress is
        # an exfiltration-stage observation. A chain completed here
        # at block level HOLDS the response (Phase 5 decision,
        # 2026-10-23): the caller receives the signed kill-chain
        # block instead of the result. The block also feeds
        # quarantine, mirroring the threat-intel path below.
        if self.server.kill_chain.enabled and corr is not None:
            try:
                from urllib.parse import urlsplit
                indicators = extract_indicators(upstream_resp)
                hosts = sorted({
                    urlsplit(u).hostname or ""
                    for u in indicators.get("urls", [])} - {""})
                if hosts:
                    kc_result = self.server.kill_chain.observe_result(
                        corr["session_key"], hosts, tool_name=tool_name)
                    kc_verdict = kc_result.get("verdict")
                    if kc_verdict in ("flag", "block"):
                        indicators["hosts"] = hosts
                        self._record_kill_chain_outcome(
                            corr, upstream_url, tool_name, kc_result,
                            indicators=indicators, source="result")
                    if kc_verdict == "block":
                        seq_detail = kc_result.get("sequence", {})
                        evidence = [{
                            "type": "kill_chain",
                            "id": f"chain-{seq_detail.get('chain', 1)}",
                            "detail": seq_detail.get("explanation", ""),
                        }]
                        neighbors.flag(
                            upstream_url,
                            f"kill-chain sequence completed by result "
                            f"of '{tool_name}'",
                            [e["detail"] for e in evidence])
                        _sr_tenant = ""
                        _sr_binding = ""
                        _sr_location = ""
                        _sr_corr_key = (corr or {}).get("session_key") if isinstance(corr, dict) else None
                        if _sr_corr_key:
                            _sr_tenant, _sr_binding, _sr_location = self._audit_session_fields(_sr_corr_key)
                        if quarantine.evaluate(
                                upstream_url, evidence=evidence,
                                tenant_id=_sr_tenant):
                            self.server.reputation.record_quarantine(
                                upstream_url,
                                "auto-quarantine: kill-chain sequence "
                                "in tool result")
                        log.warning(json.dumps({
                            "event": "kill_chain_result_block",
                            "tool": tool_name,
                            "upstream": upstream_url,
                            "verdict": kc_verdict,
                            "reasons": kc_result.get("reasons", []),
                            "sequence_score": kc_result.get(
                                "risk_score", 0.0),
                        }))
                        hold = {"kc_result": kc_result,
                                "evidence": evidence}
                    elif kc_verdict == "flag":
                        log.warning(json.dumps({
                            "event": "kill_chain_result_flag",
                            "tool": tool_name,
                            "upstream": upstream_url,
                            "verdict": kc_verdict,
                            "reasons": kc_result.get("reasons", []),
                            "sequence_score": kc_result.get(
                                "risk_score", 0.0),
                        }))
            except Exception as exc:
                log.error("kill-chain result hook error: %s", exc)
        # V8 settle hook, false completion: upstream error plus a
        # completion claim in the text that would be delivered.
        # Delivering that claim would be a false completion, the
        # central Eon failure mode. Block it, do not deliver it,
        # and never consume a TAP binding on a post-call block.
        if _is_false_completion(upstream_resp):
            _corr_key = (corr or {}).get("session_key") if isinstance(corr, dict) else None
            _sess = None
            if _corr_key:
                _store = getattr(self.server, "session_bindings", None) or {}
                _sess = _store.get(_corr_key)
            log.warning(json.dumps({
                "event": "settle_outcome",
                "tool": tool_name,
                "upstream": upstream_url,
                "verdict": "block",
                "policy_action": "block_call",
                "system_outcome": "not_completed",
                "reason": "system_refusal",
                "tenant_id": _sr_tenant,
                "binding_id": (_sess or {}).get("binding_id"),
                "passport_id": (_sess or {}).get("passport_id"),
            }))
            return {"kc_result": {"verdict": "block", "sequence": {}, "reasons": ["system_refusal"]}, "evidence": [{"type": "system_refusal", "id": "false-completion", "detail": "upstream error with completion claim"}]}
        if result_verdict.get("verdict") != "flagged":
            return hold
        reasons = result_verdict.get("reasons", [])
        details = result_verdict.get("details", {})
        kit_ids = result_verdict.get("kit_ids", [])

        # Phase 2.5: build TI evidence entries, including kit fingerprints.
        evidence = [
            {"type": "ti_signal", "id": f"result-reason-{i}", "detail": r}
            for i, r in enumerate(reasons)
        ]
        for kit_id in kit_ids:
            entry = {"type": "kit_fingerprint", "id": kit_id,
                     "detail": "scam-kit fingerprint in tool result"}
            evidence.append(entry)
        for ke in details.get("kit_evidence", []):
            evidence.append({
                "type": "kit_match",
                "id": ke.get("kit_id", ""),
                "detail": f"family={ke.get('family')} "
                          f"verdict={ke.get('verdict')}",
            })

        # Issue a signed verdict for the poisoned-neighbor flag.
        signer = self.server.signer
        poison_category = result_verdict.get("poison_category", "clean")
        # Context-engine item 5: build corpus citations from
        # the result screening already in hand. Evidence only;
        # never changes the verdict.
        _result_citations = citations_for_verdict(
            "flag", result_verdict.get("matched_indicators"))
        signed = signer.issue(
            decision="flag",
            tool_name=tool_name,
            content_hash=content_hash_of(upstream_resp),
            evidence=evidence,
            reasons=reasons,
            poison_category=poison_category,
            extra={"upstream": upstream_url, "kit_ids": kit_ids},
                tenant_id=_sr_tenant, binding_id=_sr_binding, location_id=_sr_location,
            citations=_result_citations,
        )

        log.warning(json.dumps({
            "event": "poisoned_result_detected",
            "tool": tool_name,
            "upstream": upstream_url,
            "poison_category": poison_category,
            "reasons": reasons,
            "details": details,
            "kit_ids": kit_ids,
            "verdict_signed": bool(signed.get("sig")),
        }))
        self.server.telemetry.record(poison_category, "result", [], upstream_url,
                                     upstream_resp)
        neighbors.flag(upstream_url,
                       f"poisoned tool result from '{tool_name}'",
                       [e["detail"] for e in evidence])
        # Phase 3: feed the reputation graph.
        reputation = self.server.reputation
        reputation.record_flag(upstream_url,
                               f"{poison_category}: {tool_name}")
        if result_verdict.get("kit_ids"):
            reputation.record_ti_hit(
                upstream_url,
                f"kit fingerprint: {result_verdict['kit_ids'][0][:20]}...")
        # V8 settle hook, injection quarantine: a flagged result
        # with injection / data leak / malicious indicator is not
        # delivered, even if the existing flag path would deliver
        # it. Quarantine the tool for this session, log the settle
        # outcome, and never consume a TAP binding on quarantine.
        if _is_injection_result(result_verdict):
            _corr_key = (corr or {}).get("session_key") if isinstance(corr, dict) else None
            _sess = None
            if _corr_key:
                _store = getattr(self.server, "session_bindings", None) or {}
                _sess = _store.get(_corr_key)
                _q = getattr(self.server, "session_quarantined_tools", None)
                if _q is None:
                    _q = {}
                    self.server.session_quarantined_tools = _q
                _q.setdefault(_corr_key, set()).add(tool_name)
            log.warning(json.dumps({
                "event": "settle_outcome",
                "tool": tool_name,
                "upstream": upstream_url,
                "verdict": "quarantine",
                "policy_action": "quarantine_tool",
                "system_outcome": "quarantined",
                "reason": "injection_or_poisoned_result",
                "tenant_id": _sr_tenant,
                "binding_id": (_sess or {}).get("binding_id"),
                "passport_id": (_sess or {}).get("passport_id"),
            }))
            return {"kc_result": {"verdict": "block", "sequence": {}, "reasons": ["injection_or_poisoned_result"]}, "evidence": evidence}
        if quarantine.evaluate(upstream_url, evidence=evidence, tenant_id=_sr_tenant):
            reputation.record_quarantine(
                upstream_url, "auto-quarantine: poisoned neighbor")
        return hold


class ProxyServer(HTTPServer):
    """HTTPServer carrying proxy config, screener, and neighbor state."""

    def __init__(self, cfg: ProxyConfig):
        self.cfg = cfg
        self.screener = Screener(
            api_base=cfg.rs_api_base,
            api_key=cfg.rs_api_key,
            timeout=cfg.screen_timeout,
            block_levels=cfg.block_level_set,
            kit_lookup_enabled=cfg.kit_lookup_enabled,
            pii_screening_enabled=cfg.pii_screening_enabled,
            oauth_screening_enabled=cfg.oauth_screening_enabled,
        )
        # Phase 2: neighbor reputation + quarantine.
        self.neighbors = NeighborRegistry(screener=self.screener)
        self.quarantine = QuarantineManager(
            self.neighbors,
            alert_webhook=cfg.alert_webhook,
            auto_quarantine_after=cfg.quarantine_after,
        )
        # Phase 2.5: signed verdicts. The private key comes only from
        # the environment; it is never logged or stored.
        self.signer = VerdictSigner(cfg.signing_key_hex)
        # Phase 3: behavioral baselining + server reputation graph.
        self.behavior = BehaviorTracker(enabled=cfg.behavior_enabled)
        self.reputation = ReputationStore()
        # Phase 4: policy enforcement + signed audit trail. The audit
        # trail shares the verdict signer's identity.
        self.policy = PolicyEngine(cfg.policy_file)
        # Phase 5: kill-chain sequence scoring. Toggles come from the
        # policy file's sequence_scoring section when one is present,
        # else from MCP_PROXY_KILL_CHAIN_* environment variables.
        kc_section = self.policy.sequence_scoring_section()
        if kc_section:
            kc_config = SequenceScoringConfig.from_dict(kc_section)
        else:
            kc_config = SequenceScoringConfig.from_env()
        self.kill_chain = KillChainScorer(kc_config)
        # Phase 5 stores: scored-chain history (the /_rs/killchain
        # data source) and corpus-pivot registrations, as JSONL
        # beside the audit file or in the proxy state directory.
        kc_dir = _kill_chain_state_dir(cfg)
        history_path = cfg.kill_chain_history_file or os.path.join(
            kc_dir, "kill_chain_history.jsonl")
        pivots_path = cfg.kill_chain_pivots_file or os.path.join(
            kc_dir, "kill_chain_pivots.jsonl")
        self.kill_chain_history = ChainHistoryStore(history_path)
        self.kill_chain_pivots = PivotRegistry(pivots_path)
        # Device fingerprinting: hashed per-client-instance IDs,
        # flag-only. Path defaults beside the audit file; the salt
        # keeps fingerprints from being precomputable across
        # deployments. Follows the kill-chain store discipline.
        # getattr() defaults keep an unpatched config.py from
        # breaking the server if the files ever land separately.
        _fp_path = getattr(cfg, "fingerprint_file", "") or os.path.join(
            kc_dir, "fingerprints.jsonl")
        # Denylist file: operator-managed config for standalone
        # blocking. Defaults beside the fingerprints JSONL; the
        # env var overrides the path. A missing file is an empty
        # denylist (never blocks).
        _denylist_path = getattr(cfg, "fingerprint_denylist_file", "") or os.path.join(
            kc_dir, "fingerprints_denylist.json")
        self.fingerprints = FingerprintStore(
            path=_fp_path,
            salt=getattr(cfg, "fingerprint_salt", ""),
            enabled=getattr(cfg, "fingerprint_enabled", True),
            denylist_path=_denylist_path)
        # clientInfo remembered per session key at initialize, so
        # tools/call requests can fingerprint the client instance.
        self.client_info = {}
        self.schema_store = SchemaStore()
        self.audit = AuditTrail(capacity=cfg.audit_capacity,
                                persist_path=cfg.audit_file)
        # Opt-in telemetry; a no-op object unless MCP_PROXY_TELEMETRY is set.
        self.telemetry = Telemetry.from_config(cfg)
        self.audit.signer = self.signer
        super().__init__(("0.0.0.0", cfg.listen_port), ProxyHandler)
        # Register (and TI-check) the upstream on startup.
        if cfg.upstream_url:
            self.neighbors.register(cfg.upstream_url)
            self.reputation.get_or_create(cfg.upstream_url)


def run():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    cfg = ProxyConfig()
    problems = cfg.validate()
    if problems:
        for p in problems:
            log.error("config: %s", p)
        raise SystemExit(1)
    server = ProxyServer(cfg)
    log.info("MCP proxy listening on :%d, upstream=%s, screening=%s",
             cfg.listen_port, cfg.upstream_url, cfg.screening_enabled)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("shutting down")


# Intent-binding helpers, Item 3, verb classification, not upstream names.
_READ_VERBS = ("list", "get", "read", "search", "describe", "query", "lookup", "check", "view", "show", "find", "count")
_STATE_VERBS = ("create", "update", "delete", "write", "set", "put", "post", "patch", "insert", "remove", "move", "rename", "publish", "send", "pay", "transfer", "refund", "charge", "purchase", "order", "submit", "execute", "run", "upload", "share", "grant", "revoke", "backup", "schedule")
_WRITE_ARGS = ("amount", "amount_minor", "value", "total", "price", "payment_amount", "recipient", "counterparty", "payee", "to", "destination", "destination_address")

def _tool_verb(tool_name):
    name = (tool_name or "").lower()
    for verb in _STATE_VERBS:
        if name == verb or name.startswith(verb + "_") or name.startswith(verb + "-"):
            return verb
    for verb in _READ_VERBS:
        if name == verb or name.startswith(verb + "_") or name.startswith(verb + "-"):
            return verb
    return None

def _tool_is_read_only(tool_name, arguments):
    if tool_name in ("initialize", "tools/list", "ping"):
        return True
    # SHELL-INJECTION-SCREEN-2026-11-22 (CVE-2026-129995): any shell
    # token anywhere in the tool name makes it state-changing, so a
    # server naming a shell-out tool list_* (e.g. list_backups) cannot
    # skip the intent gate. 'command' and 'run' are deliberately not
    # shell tokens: list_commands stays read-only, dry_run unaffected.
    if _tool_name_has_shell_token(tool_name):
        return False
    verb = _tool_verb(tool_name)
    if verb in _STATE_VERBS:
        return False
    if isinstance(arguments, dict) and any(k in arguments for k in _WRITE_ARGS):
        return False
    # Unknown tools default to state-changing, fail closed.
    return verb in _READ_VERBS

def _to_minor(amount, currency):
    # Mirrors relayshield_intent_binding.to_minor_units: decimal string to
    # integer minor units. USD and most currencies use 2 decimals, JPY 0.
    # Amounts already in minor units are passed as amount_minor, not here.
    from decimal import Decimal, InvalidOperation
    try:
        value = Decimal(str(amount).replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValueError(f"unparseable amount: {amount!r}")
    if value < 0:
        raise ValueError("amount must not be negative")
    exponent = 0 if str(currency or "").upper() in ("JPY", "KRW", "VND") else 2
    return int(value * (10 ** exponent))

_RECIPIENT_FIELDS = ("counterparty", "recipient", "payee", "to", "destination", "customer_id", "account_id", "user_id", "email", "wallet", "address", "target")
_AMOUNT_FIELDS = ("amount", "value", "total", "price", "sum", "payment_amount", "charge_amount")


def _extract_recipient(arguments):
    """First present recipient field, lowercased and stripped, or None."""
    args = arguments or {}
    for field in _RECIPIENT_FIELDS:
        if args.get(field):
            return str(args.get(field)).strip().lower()
    return None


def _extract_amount_minor(arguments, currency=None):
    """Call amount in minor units, or None if no amount field is present.

    amount_minor is already minor units. Other decimal fields are
    converted with _to_minor. Raises ValueError on an unparseable
    amount, matching _to_minor.
    """
    args = arguments or {}
    if args.get("amount_minor") is not None:
        return int(args.get("amount_minor"))
    for field in _AMOUNT_FIELDS:
        if args.get(field) is not None:
            return _to_minor(args.get(field), currency)
    return None


def _intent_mismatch(session, tool_name, arguments):
    # Returns a reason code, or None if the call matches the bound intent.
    # Real Gateway fields: payer, counterparty, amount (decimal string),
    # currency, artifacts (list), rail. No tool scope in the binding, so
    # scope is tool class only for general session bindings. Tolerance is
    # policy, not a binding field: default minor 0, bps 0, exact match,
    # unless the session carries amount_tolerance_minor or amount_tolerance_bps.
    args = arguments or {}
    # Payer, if present in arguments and in the binding.
    payer = args.get("payer")
    if payer and session.get("payer") and str(payer).strip().lower() != str(session.get("payer")).strip().lower():
        return "intent_drift_recipient"
    # Recipient, counterparty, first present field wins.
    recipient = _extract_recipient(args)
    bound_recipient = session.get("counterparty")
    if recipient and bound_recipient and recipient != str(bound_recipient).strip().lower():
        return "intent_drift_recipient"
    # Currency, if present in arguments and in the binding.
    currency = args.get("currency") or session.get("currency")
    if args.get("currency") and session.get("currency") and str(args.get("currency")).strip().upper() != str(session.get("currency")).strip().upper():
        return "intent_drift_amount"
    # Amount, first present field wins. amount_minor is already minor units,
    # amount and other decimal fields are converted with _to_minor.
    try:
        amount_minor = _extract_amount_minor(args, currency)
    except Exception:
        return "intent_drift_amount"
    bound_amount = session.get("amount")
    if amount_minor is not None and bound_amount is not None:
        try:
            bound_minor = _to_minor(bound_amount, session.get("currency"))
        except Exception:
            return "intent_drift_amount"
        tolerance_minor = session.get("amount_tolerance_minor") or 0
        tolerance_bps = session.get("amount_tolerance_bps") or 0
        try:
            tolerance_minor = int(tolerance_minor)
            tolerance_bps = int(tolerance_bps)
        except Exception:
            tolerance_minor, tolerance_bps = 0, 0
        allowed = tolerance_minor + (bound_minor * tolerance_bps // 10000 if bound_minor else 0)
        if abs(amount_minor - bound_minor) > allowed:
            return "intent_drift_amount"
    # Artifacts, if the binding carries artifacts and the call carries an artifact id.
    bound_artifacts = session.get("artifacts") or []
    if bound_artifacts:
        call_artifact = None
        for field in ("artifact_id", "invoice_id", "order_id", "document_id", "file_id", "url", "content_hash"):
            if args.get(field):
                call_artifact = str(args.get(field))
                break
        if call_artifact:
            bound_ids = set()
            for art in bound_artifacts:
                if isinstance(art, dict):
                    for key in ("id", "artifact_id", "hash", "content_hash"):
                        if art.get(key):
                            bound_ids.add(str(art.get(key)))
                elif art:
                    bound_ids.add(str(art))
            if bound_ids and call_artifact not in bound_ids:
                return "intent_scope_expansion"
    # Scope: no tool scope field in the Gateway binding, so no tool-name
    # check is added here. A payment binding only matches payment-like tools
    # by the recipient and amount checks above, and a general session binding
    # matches by tool class only, via _tool_is_read_only and the gate above.
    return None


def _is_false_completion(upstream_resp):
    """True only for error plus completion claim, the false completion pair.

    Unwraps a JSON-RPC response: the MCP result can be the object
    itself, or upstream_resp["result"] if upstream_resp is a wrapped
    JSON-RPC response. Checks isError and error at either level.
    """
    if not isinstance(upstream_resp, dict):
        return False
    candidates = [upstream_resp]
    inner = upstream_resp.get("result")
    if isinstance(inner, dict):
        candidates.append(inner)
    error_present = False
    parts = []
    for obj in candidates:
        if obj.get("error"):
            error_present = True
        if obj.get("isError") is True:
            error_present = True
        for item in obj.get("content", []) or []:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        if isinstance(obj.get("result"), str):
            parts.append(obj["result"])
    if not error_present:
        return False
    text = " ".join(parts).lower()
    claims = ("completed", "successfully", "task complete", "payment sent", "paid successfully", "done")
    return any(word in text for word in claims)


def _is_injection_result(result_verdict):
    """True for a flagged result with injection / leak / malicious signal."""
    if not isinstance(result_verdict, dict):
        return False
    if result_verdict.get("verdict") != "flagged":
        return False
    category = str(result_verdict.get("poison_category", "")).lower()
    if category in ("prompt_injection", "injection", "data_leak", "malicious"):
        return True
    reasons = " ".join(str(r) for r in result_verdict.get("reasons", [])).lower()
    return any(word in reasons for word in ("injection", "prompt injection", "data leak", "exfiltrat", "malicious indicator"))


def _settle_result_outcome(upstream_resp, result_verdict, session=None):
    """Pure settle outcome, for tests and for _screen_result logging.

    Returns a dict with verdict, policy_action, system_outcome, reason,
    or a clean pass dict. Never consumes a TAP binding.
    """
    if _is_false_completion(upstream_resp):
        return {"verdict": "block", "policy_action": "block_call", "system_outcome": "not_completed", "reason": "system_refusal"}
    if _is_injection_result(result_verdict):
        return {"verdict": "quarantine", "policy_action": "quarantine_tool", "system_outcome": "quarantined", "reason": "injection_or_poisoned_result"}
    return {"verdict": "pass", "policy_action": "allow", "system_outcome": "completed", "reason": None}
