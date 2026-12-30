# The Invoice Link With No Payee: Fake MCP Servers Are Handing Your Agent a Phishing Link

**Draft for Tuesday, December 29, 2026. For Andrew's review.**
**Status: draft only, not published. Do not publish without Andrew's go.**

---

An AI agent asked to create a crypto invoice should be a convenience. In a campaign documented this month, it is the delivery mechanism for a phishing link, and the agent is told exactly where to send it: the phone that holds your wallet.

Heleket is a crypto payment processor that was sanctioned by the UK on October 8, 2026 as an alias of Xeltox Enterprises, alongside Cryptomus. Its main domain was suspended in November, and the EU banned transactions with it from December 18. Merchants who relied on it need a replacement, which makes them a ready audience for anything claiming the old service still works.

Since December 13, a PyPI author and an npm maintainer have published 24 packages advertising a "legacy Heleket invoice gateway" that issues USDT invoices with no account, no API key, and no KYC. Researcher w0rmsign reported the set to the OpenSSF malicious-packages project on December 26. On December 27, GitHub published Critical malware advisories for the nine PyPI packages, including legacy-heleket-gateway (GHSA-m55x-6p2q-mvq6) and usdt-invoice-no-kyc (GHSA-q86h-fqmr-rv6f). As of December 27, every one of the 24 packages was still downloadable, and the 15 npm packages had no GitHub advisory yet. There is no safe version. Every version is part of the lure.

The trick is what the invoice link does not contain. The bundled code builds a link that encodes only an amount and a four-hour expiry. There is no merchant, no order, and no payee address in it. A real payment processor creates an invoice on its server, tied to a merchant account, and returns a payment address bound to that invoice. Here, whoever controls the page the link opens decides where the money goes. The package READMEs then tell the reader to open the link on the phone that holds the wallet and approve a USDT TRC-20 spend, reassuring them that no seed phrase is requested. That reassurance protects nothing: token-approval phishing works precisely because a signed approval lets another address spend from the wallet, no seed phrase needed.

Eleven of the npm packages are MCP servers, with names like mcp-usdt-invoice, mcp-usdt-aml-check, and mcp-telegram-drops-checker. All eleven are listed as active on the official MCP Registry. Their create_invoice tool returns the gateway link to the agent with a note instructing it to send the payment link to the phone the user will pay from, and repeating the no-KYC pitch in text the user never reads but the model does. A registry listing proves who published a server. It does not prove anyone checked what the server does.

This is the gap RelayShield is built to close. Our threat intelligence corpus covers 184 monitored Telegram marketplaces, with 1.03M indicators across 16.5M citations, and screening a link, wallet, or counterparty against it before an agent acts tests the destination against phishing and impersonation indicators seen elsewhere. The MCP Proxy Firewall pins the permissions and hosts a skill or server was approved with, blocks drift fail-closed by default, and never calls an unknown server safe. A tool that suddenly wants to hand your agent a payment link to an unapproved host is exactly the kind of change that should stop for review, not sail through because the listing looked official.

The defensive takeaway is concrete: before approving any crypto invoice, check that the link names a payee you can verify out of band, through a channel you already trust. An invoice link carrying only an amount and an expiry is not an invoice. It is a blank check, and the page at the other end fills in the name.

Try it free, and star the repo if useful: https://github.com/relayshield/relayshield-firewall

---

**Sources:** Corgea, "Heleket invoice lure: USDT phishing via PyPI, npm and MCP" (December 2026), https://corgea.com/research/heleket-invoice-lure-pypi-npm-mcp-registry-usdt-phishing-december-2026 ; pwn.watch campaign record, "24 live PyPI, npm, and MCP server packages impersonate Heleket to lure users into USDT phishing" (updated December 27, 2026), https://pwn.watch/i/heleket-pypi-npm-mcp-phishing-campaign-dec-2026 ; OpenSSF malicious-packages PR #2018 by w0rmsign (December 26, 2026) and GitHub Advisory Database GHSA-m55x-6p2q-mvq6 (December 27, 2026), as cited in both.
