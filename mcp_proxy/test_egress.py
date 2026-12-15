import json
import pytest
from egress import EgressBlocked, forward_jsonrpc_guarded, parse_allowlist

OK = (200, {}, json.dumps({"jsonrpc": "2.0", "id": 1, "result": {}}).encode())

def connector_ok(calls):
    def conn(parts, host, port, pinned, body, headers, timeout):
        calls.append((host, port, pinned))
        return OK
    return conn

def resolver_map(mapping):
    return lambda host, port: list(mapping[host])

PUBLIC = {"mcp.example.com": ["93.184.216.34"]}

@pytest.mark.parametrize("url", [
    "http://127.0.0.1/mcp", "http://127.1/mcp", "http://2130706433/mcp",
    "http://0177.0.0.1/mcp", "http://0x7f.0.0.1/mcp", "http://[::1]/mcp",
    "http://[::ffff:127.0.0.1]/mcp", "http://10.0.0.5/mcp",
    "http://172.16.0.1/mcp", "http://192.168.1.1/mcp",
    "http://100.64.0.1/mcp", "http://169.254.10.10/mcp",
    "http://[fe80::1]/mcp", "http://[fd00::1]/mcp", "http://0.0.0.0/mcp",
    "http://localhost/mcp", "http://foo.localhost/mcp",
    "http://db.internal/mcp", "http://printer.local/mcp",
    "gopher://mcp.example.com/mcp", "file:///etc/passwd",
    "https://user:pass@mcp.example.com/mcp",
])
def test_blocked_destinations(url):
    with pytest.raises(EgressBlocked):
        forward_jsonrpc_guarded(url, {}, allowlist=set(),
                                resolver=resolver_map(PUBLIC),
                                connector=connector_ok([]))

@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/",
    "http://169.254.170.2/v2/credentials/",
    "http://[fd00:ec2::254]/",
    "http://metadata.google.internal/computeMetadata/v1/",
])
def test_metadata_never_allowlistable(url):
    allow = parse_allowlist("169.254.169.254,169.254.170.2,"
                            "metadata.google.internal,[fd00:ec2::254]")
    with pytest.raises(EgressBlocked) as exc:
        forward_jsonrpc_guarded(url, {}, allowlist=allow,
                                resolver=resolver_map(PUBLIC),
                                connector=connector_ok([]))
    assert exc.value.reason == "egress_metadata_blocked"

def test_public_upstream_pinned():
    calls = []
    out = forward_jsonrpc_guarded("https://mcp.example.com/mcp", {"id": 1},
                                  allowlist=set(),
                                  resolver=resolver_map(PUBLIC),
                                  connector=connector_ok(calls))
    assert out["result"] == {}
    assert calls == [("mcp.example.com", 443, "93.184.216.34")]

def test_hostname_resolving_private_blocked():
    with pytest.raises(EgressBlocked) as exc:
        forward_jsonrpc_guarded(
            "https://mcp.example.com/mcp", {}, allowlist=set(),
            resolver=resolver_map({"mcp.example.com": ["10.1.2.3"]}),
            connector=connector_ok([]))
    assert exc.value.reason == "egress_private_ip_blocked"

def test_mixed_answers_blocked():
    # One public + one private answer: block, never pick the public one.
    with pytest.raises(EgressBlocked):
        forward_jsonrpc_guarded(
            "https://mcp.example.com/mcp", {}, allowlist=set(),
            resolver=resolver_map(
                {"mcp.example.com": ["93.184.216.34", "127.0.0.1"]}),
            connector=connector_ok([]))

def test_dns_rebinding_second_resolution_blocked():
    answers = iter([["93.184.216.34"], ["169.254.169.254"]])
    with pytest.raises(EgressBlocked) as exc:
        forward_jsonrpc_guarded("https://mcp.example.com/mcp", {},
                                allowlist=set(),
                                resolver=lambda h, p: next(answers),
                                connector=connector_ok([]))
    assert exc.value.reason in ("egress_metadata_blocked",
                                "egress_dns_rebinding_blocked")

def test_dns_failure_fails_closed():
    def boom(host, port):
        raise OSError("nxdomain")
    with pytest.raises(EgressBlocked) as exc:
        forward_jsonrpc_guarded("https://mcp.example.com/mcp", {},
                                allowlist=set(), resolver=boom,
                                connector=connector_ok([]))
    assert exc.value.reason == "egress_dns_failed"

def test_allowlisted_localhost_upstream():
    calls = []
    out = forward_jsonrpc_guarded(
        "http://localhost:3000/mcp", {}, allowlist=parse_allowlist("localhost:3000"),
        resolver=resolver_map({"localhost": ["127.0.0.1"]}),
        connector=connector_ok(calls))
    assert out["result"] == {}
    assert calls[0][2] == "127.0.0.1"

def test_allowlist_port_mismatch_still_blocked():
    with pytest.raises(EgressBlocked):
        forward_jsonrpc_guarded(
            "http://localhost:9999/mcp", {},
            allowlist=parse_allowlist("localhost:3000"),
            resolver=resolver_map({"localhost": ["127.0.0.1"]}),
            connector=connector_ok([]))

def test_redirect_to_metadata_blocked():
    def conn(parts, host, port, pinned, body, headers, timeout):
        return 307, {"location": "http://169.254.169.254/latest/"}, b""
    with pytest.raises(EgressBlocked) as exc:
        forward_jsonrpc_guarded("https://mcp.example.com/mcp", {},
                                allowlist=set(),
                                resolver=resolver_map(PUBLIC), connector=conn)
    assert exc.value.reason == "egress_metadata_blocked"

def test_redirect_307_public_followed_and_repinned():
    calls = []
    def conn(parts, host, port, pinned, body, headers, timeout):
        calls.append((host, pinned))
        if len(calls) == 1:
            return 307, {"location": "https://mcp2.example.com/mcp"}, b""
        return OK
    out = forward_jsonrpc_guarded(
        "https://mcp.example.com/mcp", {}, allowlist=set(),
        resolver=resolver_map({"mcp.example.com": ["93.184.216.34"],
                               "mcp2.example.com": ["93.184.216.35"]}),
        connector=conn)
    assert out["result"] == {}
    assert calls == [("mcp.example.com", "93.184.216.34"),
                     ("mcp2.example.com", "93.184.216.35")]

def test_redirect_302_blocked():
    def conn(parts, host, port, pinned, body, headers, timeout):
        return 302, {"location": "https://mcp.example.com/other"}, b""
    with pytest.raises(EgressBlocked) as exc:
        forward_jsonrpc_guarded("https://mcp.example.com/mcp", {},
                                allowlist=set(),
                                resolver=resolver_map(PUBLIC), connector=conn)
    assert exc.value.reason == "egress_redirect_blocked"

def test_parse_allowlist_forms():
    assert parse_allowlist("localhost:3000, example.com , [::1]:8080") == {
        ("localhost", 3000), ("example.com", None), ("::1", 8080)}
