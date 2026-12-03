#!/usr/bin/env python3
"""List the tools an MCP server really exposes over Streamable HTTP, using only the standard library.

    python3 tools/mcp_list_tools.py https://relayshieldadmin-relayshield-free-mcp.hf.space/mcp
    python3 tools/mcp_list_tools.py URL --grep "Safe Browsing"

WHY. An agent's own summary of a server's tools is not evidence of what the server sends. This asks the server directly
(initialize, then tools/list) and prints each tool name and its description, so a description can be checked against the
source. It makes read-only requests and calls no tool. Exit 0 listed, 1 server error, 2 bad arguments.
"""
import json
import sys
import urllib.request

HEAD = {"content-type": "application/json", "accept": "application/json, text/event-stream"}


def _decode(raw):
    """A Streamable HTTP reply is either plain JSON or a Server-Sent Events stream; return the last JSON message."""
    text = raw.decode("utf-8", "replace").strip()
    if text.startswith("{"):
        return json.loads(text)
    last = None
    for line in text.splitlines():
        if line.startswith("data:"):
            last = json.loads(line[5:].strip())
    if last is None:
        raise ValueError("no JSON message in the reply")
    return last


def _post(url, body, session=None, timeout=30):
    headers = dict(HEAD)
    if session:
        headers["mcp-session-id"] = session
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.headers.get("mcp-session-id"), r.read()


def list_tools(url):
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "rs-list-tools", "version": "1"}}}
    session, raw = _post(url, init)
    _decode(raw)
    _post(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    _, raw = _post(url, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session)
    msg = _decode(raw)
    if "error" in msg:
        raise ValueError(f"server error: {msg['error']}")
    return msg["result"]["tools"]


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    grep = None
    if "--grep" in argv:
        i = argv.index("--grep")
        grep = argv[i + 1] if i + 1 < len(argv) else None
        args = [a for a in args if a != grep]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[0])
        return 2
    try:
        tools = list_tools(args[0])
    except Exception as e:  # network, HTTP or protocol failure: say so, do not guess
        print(f"could not list tools: {e}")
        return 1
    print(f"{len(tools)} tools at {args[0]}")
    for t in tools:
        desc = (t.get("description") or "").replace("\n", " ")
        hit = f"   <-- contains {grep!r}" if grep and grep.lower() in desc.lower() else ""
        print(f"- {t['name']}{hit}\n    {desc}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
