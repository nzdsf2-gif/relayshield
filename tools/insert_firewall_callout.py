#!/usr/bin/env python3
"""Add the RelayShield Firewall callout and Glama badge to a relayshield-mcp checkout's README, a LICENSE, and a .gitignore entry.

    python3 tools/insert_firewall_callout.py ~/dev/relayshield-mcp-clean

WHY. relayshield-mcp is the repo directories (Glama, mcpservers.org, the registries) show for the MCP server, and its README
named the firewall product but never LINKED the firewall repo. This inserts the link right under the title, once. It works on
whatever README is in the checkout rather than overwriting it with a saved copy: on 2026-12-03 a saved copy copied over a
diverged local clone produced a 135-line diff for a 4-line change.

SAFE TO RE-RUN. If the callout is already there nothing changes. It refuses to touch a README that does not contain the one
`mcp-name:` line it anchors on (that line is the registry identity and is never edited). It writes LICENSE only if there is none.
It does not run git; the shell block that calls it does the staging, so a wildcard add can never happen here.
"""
import sys
from pathlib import Path

ANCHOR = "`mcp-name: io.github.nzdsf2-gif/relayshield-mcp`\n"
CALLOUT_ID = "Looking for the RelayShield Firewall?"
CALLOUT = (
    "\n> **Looking for the RelayShield Firewall?** It screens MCP servers, links and wallets before your agent connects. "
    "Free one-command check (`npx relayshield-screen <url>`), a GitHub Action, and a hosted proxy that enforces policy at the "
    "tool call: **[github.com/relayshield/relayshield-firewall](https://github.com/relayshield/relayshield-firewall)**\n"
    "\n[![relayshield/relayshield-mcp MCP server](https://glama.ai/mcp/servers/relayshield/relayshield-mcp/badges/score.svg)]"
    "(https://glama.ai/mcp/servers/relayshield/relayshield-mcp)\n"
)
MIT = """MIT License

Copyright (c) 2026 RelayShield LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def add_callout(text):
    """-> (new_text, changed). Raises ValueError unless the anchor appears exactly once."""
    if CALLOUT_ID in text:
        return text, False
    if text.count(ANCHOR) != 1:
        raise ValueError("the mcp-name anchor line was not found exactly once; README left untouched")
    return text.replace(ANCHOR, ANCHOR + CALLOUT, 1), True


def ensure_gitignore(text):
    lines = text.splitlines()
    if ".DS_Store" in [l.strip() for l in lines]:
        return text, False
    return text.rstrip("\n") + ("\n" if text else "") + ".DS_Store\n", True


def run(repo, out=print):
    repo = Path(repo)
    readme = repo / "README.md"
    if not readme.is_file():
        out(f"no README.md in {repo}")
        return 2
    try:
        new, changed = add_callout(readme.read_text(encoding="utf-8"))
    except ValueError as e:
        out(str(e))
        return 1
    if changed:
        readme.write_text(new, encoding="utf-8")
    out("README.md: " + ("callout and badge added" if changed else "already has the callout, unchanged"))
    lic = repo / "LICENSE"
    if lic.exists():
        out("LICENSE: already present, unchanged")
    else:
        lic.write_text(MIT, encoding="utf-8")
        out("LICENSE: written (MIT, RelayShield LLC)")
    gi = repo / ".gitignore"
    new_gi, gi_changed = ensure_gitignore(gi.read_text(encoding="utf-8") if gi.exists() else "")
    if gi_changed:
        gi.write_text(new_gi, encoding="utf-8")
    out(".gitignore: " + (".DS_Store added" if gi_changed else ".DS_Store already ignored"))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: insert_firewall_callout.py <path to a relayshield-mcp checkout>")
        sys.exit(2)
    sys.exit(run(sys.argv[1]))
