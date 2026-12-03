#!/usr/bin/env python3
"""Insert the relayshield-mcp entry as the FIRST line of the Security section of a punkpeye/awesome-mcp-servers checkout.

    python3 tools/awesome_add_entry.py ~/dev/awesome-mcp-servers

WHY. The README is a multi-megabyte single file; finding the Security list in GitHub's web editor is the slow part, and a
hand edit can easily touch the wrong line. This finds the heading by its anchor, checks the line after it is an entry, and adds
exactly one line. It refuses if the heading is not found exactly once, if the section does not start the way it did when this was
written (2026-12-03), or if RelayShield is already listed. The list is not alphabetical in practice: recent entries sit at the top.
It does not run git; the shell block that calls it stages and commits.
"""
import re
import sys
from pathlib import Path

HEADING = re.compile(r'^### \S+ <a name="security"></a>Security\s*$')
ENTRY = (
    "- [relayshield/relayshield-mcp](https://github.com/relayshield/relayshield-mcp) "
    "[![relayshield/relayshield-mcp MCP server](https://glama.ai/mcp/servers/relayshield/relayshield-mcp/badges/score.svg)]"
    "(https://glama.ai/mcp/servers/relayshield/relayshield-mcp) 🐍 ☁️ - Threat-intelligence tools for agents: breach, "
    "SIM swap, URL and domain lookalike checks, with a free keyless tier."
)


def add_entry(text):
    """-> (new_text, changed). ValueError when the layout is not what this expects."""
    lines = text.split("\n")
    hits = [i for i, l in enumerate(lines) if HEADING.match(l)]
    if len(hits) != 1:
        raise ValueError(f"expected exactly one Security heading, found {len(hits)}; nothing changed")
    if any("relayshield/relayshield-mcp" in l for l in lines):
        return text, False
    h = hits[0]
    first = h + 1
    while first < len(lines) and lines[first].strip() == "":
        first += 1
    if first >= len(lines) or not lines[first].startswith("- ["):
        raise ValueError("the line after the Security heading is not a list entry; layout changed, nothing changed")
    lines.insert(first, ENTRY)
    return "\n".join(lines), True


def run(repo, out=print):
    p = Path(repo) / "README.md"
    if not p.is_file():
        out(f"no README.md in {repo}")
        return 2
    try:
        new, changed = add_entry(p.read_text(encoding="utf-8"))
    except ValueError as e:
        out(str(e))
        return 1
    if changed:
        p.write_text(new, encoding="utf-8")
    out("README.md: entry added at the top of Security" if changed else "README.md: relayshield-mcp is already listed, unchanged")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: awesome_add_entry.py <path to an awesome-mcp-servers checkout>")
        sys.exit(2)
    sys.exit(run(sys.argv[1]))
