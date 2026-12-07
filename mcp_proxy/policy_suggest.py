#!/usr/bin/env python3
"""Draft a policy.yaml from what the proxy's audit log shows was actually used.

    python3 -m mcp_proxy.policy_suggest /var/lib/relayshield/audit.jsonl
    python3 -m mcp_proxy.policy_suggest audit.json --out policy.draft.yaml --min-calls 3

WHAT IT DOES. Reads the audit log (the JSONL file the proxy persists, or the JSON from
GET /_rs/audit/export), works out which agents called which tools on which servers, and
writes a DRAFT policy in the format mcp_proxy/policy.py loads. It then replays every
recorded call through the real policy engine and prints what the draft would have denied
or flagged for approval, so a rule that would have broken real traffic is visible BEFORE it is
loaded. It makes no network call, reads no live policy and writes only the draft file.

WHAT IT CANNOT DO, and says so in the draft. The audit log stores a HASH of each call's
arguments, never the arguments, so the draft is built from tool names, servers, decisions
and categories only. It cannot replay arguments and cannot tell a tool used safely from a
tool used dangerously within the window. The audit log records the client address as the
agent identity, so unless the log carries real agent ids the draft is ONE shared rule.

RULES IT WRITES.
  agents  allow_tools   the tools seen allowed in the window (exclusive: anything new is
                        denied until added; --no-allowlist omits this)
  tools   require_approval   tools whose names suggest shell or code execution, destructive
                        delete, file write or arbitrary fetch, that were seen in use. The
                        proxy FLAGS these for operator review; it does not block them
  servers trust low / strictness strict   servers that produced threat blocks or flags
It never writes `trust: high`: trust is a decision for the operator, not an inference.

Load it by pointing MCP_PROXY_POLICY_FILE at the reviewed file and restarting, or by
POST /_rs/policy/reload. A file that fails to parse leaves the previous policy in force.
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp_proxy.policy import PolicyEngine  # noqa: E402
from mcp_proxy.tool_scanner import dangerous_capabilities  # noqa: E402

# Categories that point at the SERVER (what it advertised or returned). Categories raised by what
# the agent sent (path traversal, PII or secrets in arguments) say nothing about the server's trust.
SERVER_THREAT_CATEGORIES = frozenset({
    "prompt_injection", "malicious_url", "kit_match", "unknown_synthetic",
    "quarantined_server", "attack_chain", "credential_exfiltration",
})

_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def load_entries(path):
    """Audit entries from a JSONL file, a JSON list, or {"entries": [...]}. '-' is stdin."""
    if path == "-":
        text = sys.stdin.read()
    else:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    text = text.strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                data = data["entries"] if isinstance(data.get("entries"), list) else [data]
            if isinstance(data, list):
                return [e for e in data if isinstance(e, dict)]
        except json.JSONDecodeError:
            pass
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def glob_escape(value):
    """Make a literal string safe as an fnmatch pattern key."""
    return re.sub(r"([*?\[])", r"[\1]", str(value))


def _is_call(e):
    tool = str(e.get("tool") or "")
    return bool(tool) and not tool.startswith("tools/") and bool(e.get("agent")) and bool(e.get("server"))


def analyse(entries, min_calls=1):
    calls = [e for e in entries if _is_call(e)]
    agents, servers = {}, {}
    for e in calls:
        a, s, t = str(e["agent"]), str(e["server"]), str(e["tool"])
        decision = e.get("decision", "")
        cat = e.get("poison_category", "")
        threat = cat in SERVER_THREAT_CATEGORIES
        rec = agents.setdefault(a, {}).setdefault(t, {"calls": 0, "allowed": 0, "threat": 0})
        rec["calls"] += 1
        if decision == "allow":
            rec["allowed"] += 1
        if threat and decision in ("block", "flag"):
            rec["threat"] += 1
        sv = servers.setdefault(s, {"calls": 0, "threat": 0})
        sv["calls"] += 1
        if threat and decision in ("block", "flag"):
            sv["threat"] += 1
    ts = [e.get("ts") for e in calls if isinstance(e.get("ts"), (int, float))]
    return {"calls": calls, "agents": agents, "servers": servers,
            "first_ts": min(ts) if ts else None, "last_ts": max(ts) if ts else None,
            "min_calls": min_calls}


def build_policy(an, per_agent=None, allowlist=True):
    """Return (policy dict, notes list, rare list)."""
    notes, rare = [], []
    agent_ids = sorted(an["agents"])
    all_ips = bool(agent_ids) and all(_IPV4.match(a) or a.startswith("::") or ":" in a for a in agent_ids)
    if per_agent is None:
        per_agent = not all_ips
    if all_ips and per_agent:
        notes.append("Agent identities in this log are client IP addresses. Per-agent rules keyed by "
                     "address break when an address changes; consider a stable agent id.")
    if all_ips and not per_agent:
        notes.append("Agent identities are client IP addresses, so one shared rule (\"*\") was written "
                     "instead of one rule per address.")

    groups = {}
    if per_agent:
        for a in agent_ids:
            groups[glob_escape(a)] = an["agents"][a]
    else:
        merged = {}
        for a in agent_ids:
            for tool, rec in an["agents"][a].items():
                m = merged.setdefault(tool, {"calls": 0, "allowed": 0, "threat": 0})
                for k in m:
                    m[k] += rec[k]
        groups["*"] = merged

    policy = {"agents": {}, "tools": {}, "servers": {}}
    approval = {}
    for key, tools in groups.items():
        allow = []
        for tool, rec in sorted(tools.items()):
            usable = rec["allowed"] >= an["min_calls"] and rec["allowed"] > 0
            if not usable:
                notes.append("Tool %r was never allowed in the window (%d calls, %d threat blocks); "
                             "left out of allow_tools." % (tool, rec["calls"], rec["threat"]))
                continue
            allow.append(glob_escape(tool))
            if rec["calls"] < 3:
                rare.append(tool)
            caps = dangerous_capabilities(tool)
            if caps:
                approval[tool] = caps
        if allowlist and allow:
            policy["agents"][key] = {"allow_tools": allow}
    for tool, caps in sorted(approval.items()):
        policy["tools"][glob_escape(tool)] = {"require_approval": True, "_why": "; ".join(caps)}
    for url, sv in sorted(an["servers"].items()):
        if sv["threat"] > 0:
            policy["servers"][glob_escape(url)] = {"trust": "low", "strictness": "strict",
                                                   "_why": "%d threat block or flag in %d calls" % (sv["threat"], sv["calls"])}
    return policy, notes, sorted(set(rare))


def _c(text):
    """Comment-safe text: no control characters, so a hostile tool name cannot leave the comment."""
    return re.sub(r"[\x00-\x1f\x7f]", "?", str(text))


def _q(v):
    return json.dumps(v, ensure_ascii=True)


def render_yaml(policy, an, notes, rare, source):
    first = (datetime.datetime.fromtimestamp(an["first_ts"], datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
             if an["first_ts"] else "unknown")
    last = (datetime.datetime.fromtimestamp(an["last_ts"], datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            if an["last_ts"] else "unknown")
    L = [
        "# DRAFT policy generated by mcp_proxy.policy_suggest. REVIEW BEFORE LOADING.",
        "# Source: %s" % _c(source),
        "# Window: %d recorded tool calls, %s to %s." % (len(an["calls"]), first, last),
        "#",
        "# Built from tool names, servers, decisions and categories only. The audit log stores a",
        "# hash of each call's arguments, so this draft cannot know HOW a tool was used.",
        "# allow_tools is exclusive: a tool not listed is denied. Add tools you want by hand.",
        "# Load: set MCP_PROXY_POLICY_FILE to the reviewed file, restart, or POST /_rs/policy/reload.",
    ]
    for n in notes:
        L.append("# NOTE: " + _c(n))
    if rare:
        L.append("# RARE (fewer than 3 calls, review each): " + _c(", ".join(rare)))
    L.append("")
    for section in ("agents", "tools", "servers"):
        body = policy.get(section) or {}
        if not body:
            L.append("%s: {}" % section)
            L.append("")
            continue
        L.append("%s:" % section)
        for key, rules in body.items():
            why = rules.get("_why")
            if why:
                L.append("  # " + _c(why))
            L.append("  %s:" % _q(key))
            for rk, rv in rules.items():
                if rk == "_why":
                    continue
                if isinstance(rv, list):
                    L.append("    %s: [%s]" % (rk, ", ".join(_q(x) for x in rv)))
                elif isinstance(rv, bool):
                    L.append("    %s: %s" % (rk, "true" if rv else "false"))
                else:
                    L.append("    %s: %s" % (rk, rv))
        L.append("")
    return "\n".join(L).rstrip() + "\n"


def preview(yaml_text, an):
    """Replay every recorded call through the real engine. Returns a summary dict."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "draft.yaml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(yaml_text)
        try:
            import yaml
            parsed = yaml.safe_load(yaml_text)
            loaded = isinstance(parsed, dict) and all(k in parsed for k in ("agents", "tools", "servers"))
        except Exception:
            loaded = False
        engine = PolicyEngine(policy_path=path)
        denied, held, allowed = {}, {}, 0
        for e in an["calls"]:
            if e.get("decision") != "allow":
                continue  # only calls that really went through can show a false block
            r = engine.evaluate(str(e["agent"]), str(e["tool"]), str(e["server"]))
            key = (str(e["agent"]), str(e["tool"]))
            if r["decision"] == "deny":
                denied[key] = denied.get(key, 0) + 1
            elif r["decision"] == "approval_required":
                held[key] = held.get(key, 0) + 1
            else:
                allowed += 1
    return {"loaded": loaded, "allowed": allowed, "denied": denied, "held": held}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Draft a policy.yaml from the proxy audit log.")
    ap.add_argument("audit", help="audit JSONL file, audit export JSON, or - for stdin")
    ap.add_argument("--out", default="policy.draft.yaml", help="where to write the draft (default policy.draft.yaml)")
    ap.add_argument("--min-calls", type=int, default=1, help="allowed calls a tool needs to be listed (default 1)")
    ap.add_argument("--per-agent", action="store_true", help="one rule per agent even when ids are IP addresses")
    ap.add_argument("--no-allowlist", action="store_true", help="omit the exclusive allow_tools lists")
    args = ap.parse_args(argv)

    entries = load_entries(args.audit)
    an = analyse(entries, args.min_calls)
    if not an["calls"]:
        print("No tool calls found in %s: nothing to draft." % args.audit, file=sys.stderr)
        return 2
    policy, notes, rare = build_policy(an, per_agent=True if args.per_agent else None,
                                       allowlist=not args.no_allowlist)
    text = render_yaml(policy, an, notes, rare, os.path.basename(args.audit) if args.audit != "-" else "stdin")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    pv = preview(text, an)

    allowed_total = pv["allowed"] + sum(pv["denied"].values()) + sum(pv["held"].values())
    print("Wrote %s" % args.out)
    print("Read %d tool calls (%d agents, %d servers)." % (len(an["calls"]), len(an["agents"]), len(an["servers"])))
    print("Rules: %d agent, %d tool, %d server." % (len(policy["agents"]), len(policy["tools"]), len(policy["servers"])))
    if not pv["loaded"]:
        print("WARNING: the draft did not load in the policy engine. Do not use it.", file=sys.stderr)
        return 1
    print("Preview against the %d calls that were allowed in the window:" % allowed_total)
    print("  still allowed: %d" % pv["allowed"])
    print("  would be DENIED: %d" % sum(pv["denied"].values()))
    for (a, t), n in sorted(pv["denied"].items()):
        print("    %s  %s  x%d" % (a, t, n))
    print("  would be FLAGGED for approval: %d" % sum(pv["held"].values()))
    for (a, t), n in sorted(pv["held"].items()):
        print("    %s  %s  x%d" % (a, t, n))
    for n in notes:
        print("Note: " + n)
    print("Limits: built from tool names, servers and decisions; arguments are hashed in the log and "
          "cannot be replayed. Review the file, then load it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
