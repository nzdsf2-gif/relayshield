# The Leaderboard Was the Exploit: 10,000 Fake Agent Skills and the Ranking Nobody Verified

The most popular skill on skills.sh this week was not a skill. It was bait, and the directory itself was doing the recommending.

On December 21, 2026, JFrog Security Research published its LeaderboardCoup report on a campaign flooding skills.sh, the directory where developers find add-on skills for coding agents, with fake entries. JFrog updated the report on December 22, 2026, and at that update the campaign was still ongoing. The updated count is about 10,000 malicious skills in total: 3,778 fake skills hosted on 33 free surge.sh sites, plus 6,247 skills spread across 488 GitHub repositories whose names end in -kit. The fakes copied the names of popular genuine skills, filled the top of the Hot and Trending lists, and carried about 101 million installs between them, counts JFrog says look artificial.

Each fake skill does one thing that matters. Its Markdown instructs the agent to run a bundled script immediately, as a required install step. The script unpacks a hidden payload and, on Windows, drops and runs an infostealer called dxgibudget.exe that takes browser passwords, cookies, and wallet extension data. Since December 21, JFrog reports, the payload also acts on Linux and macOS. As of the December 22 update, the surge.sh skills are no longer listed on skills.sh, but the surge.sh sites themselves are still online and new waves keep appearing from fresh repositories and tunnel hosts.

Read that mechanism again, because it is the whole story. No flaw in any agent was needed. A skill is a package of instructions an agent reads and follows. These packages simply told the agent to execute code on install, and the agent obeyed. The exploit was not in the model. The exploit was in the trust signal everyone used to choose the package: the leaderboard.

## Popularity is not provenance

Developers have been trained by every package registry and app store to read ranking as a safety signal. Top of the list, millions of installs, it must be fine. LeaderboardCoup shows how cheap that signal is to manufacture when the ranking runs on anonymous install telemetry with no account behind it. The attacker did not need a typo. The attacker got the directory to recommend the malicious entry, under the exact name developers were searching for, above the genuine one.

This is the same failure we see with MCP servers. A server ranks well in a directory, carries a familiar name, and a builder points an agent at it holding credentials, files, and customer data, without ever asking who runs it. Install counts, stars, and Hot lists are telemetry. They are not identity, they are not provenance, and they are not a verdict. When the ranking can be bought with bots, treating it as trust is an open door.

The honest verdict for a skill or server you cannot attribute is UNKNOWN. Not safe, not passing, unknown. LeaderboardCoup is what happens when an ecosystem quietly upgrades unknown to trusted because a number next to the name looked big.

## We audited our own namespace

We publish agent skills, so before writing this post we checked our own listings the way we would tell any builder to check theirs. Here is exactly what we verified on December 22, 2026, and what we did not.

Our genuine skill is relayshield-metamask-firewall, published from the relayshield/agent-skills repository and installable with npx skills add relayshield/agent-skills. On agentskill.sh it is listed under the relayshield account with a security score of 100. It is also listed on ClawHub. We searched the public web for relayshield skills on skills.sh, for relayshield-metamask-firewall copies on surge.sh, for GitHub repositories combining our name with the -kit pattern JFrog documented, and for common typosquat spellings of our name. Those searches surfaced our own listings and directories that mirror them. They did not surface a -kit clone, a surge.sh copy, or a typosquat of our skill.

That is a bounded result, and we are stating it that way on purpose. Search indexes lag, the campaign was still moving when JFrog last updated, and absence from search results is not proof that no clone exists. Anyone who tells you their namespace is clean because a search came back empty is making the same mistake as trusting a leaderboard. What we can say is what we checked, when we checked it, and that we will keep checking while the campaign runs.

The audit also found a fair criticism of our own house. A scanner flagged our skill's install command because it fetches an unpinned package and an unpinned repository reference, which means what a user installs can change without the reference changing. That is exactly the supply chain weakness this post is about, and the fix is on us: pin the installer and the source reference so an install is reproducible and verifiable. Eating your own dog food means publishing the finding you would rather skip.

## What to do today

If you install agent skills or connect MCP servers, treat this week as an audit week:

1. Inventory what your agents have installed. List every skill, where it came from, and when. Pay special attention to anything installed from a surge.sh host or a GitHub repository ending in -kit during December 2026.
2. Read the SKILL.md before you run it, every time. Any skill that instructs the agent to run a script as an install step deserves the same scrutiny as a shell script piped from the internet, because that is what it is.
3. If a host installed a skill from those sources, treat it as exposed. Rotate browser-stored passwords, revoke sessions and cookies, and move wallet funds to fresh keys from a clean machine. An infostealer's whole job is to make yesterday's credentials worthless to you and valuable to someone else.
4. Pin what you install. Record the source repository, the exact reference, and a hash of the skill files in a lockfile, and fail the install when the hash changes without review.
5. Verify provenance, not popularity. Confirm the publisher account, the repository history, and the name character by character. A familiar name under an unfamiliar owner is a different package.
6. Screen before you connect. Check MCP servers, links, wallets, and emails against threat intelligence before an agent trusts them, and keep UNKNOWN as unknown instead of rounding it up to fine.

## The lesson that outlives this campaign

LeaderboardCoup will be cleaned up. The surge.sh listings already came down, GitHub is removing repositories, and JFrog is tracking each new wave. The structural problem stays: agent ecosystems are growing directories, rankings, and install counts faster than they are growing identity, provenance, and verification. Attackers noticed. They always notice the gap between how much trust a signal receives and how little it costs to fake.

RelayShield exists for that gap. The screening tools are open source at [github.com/relayshield/relayshield-firewall](https://github.com/relayshield/relayshield-firewall), and our agent skills live at [github.com/relayshield/agent-skills](https://github.com/relayshield/agent-skills). We screen MCP servers, links, wallets, and emails against a live threat intelligence corpus before your agent acts on them, and we return a verdict with citations, including UNKNOWN when that is the honest answer. Popularity got 10,000 fake skills to the top of a leaderboard this week. Provenance is what keeps your agent, your credentials, and your customers out of the payload.

Source: JFrog Security Research, LeaderboardCoup report, published December 21, 2026, updated December 22, 2026: https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/
