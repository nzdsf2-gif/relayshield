# The Invoice That Takes Over Your WhatsApp: Inside the WA Sync Account-Theft Operation

A supplier invoice arrives in a business WhatsApp chat. It has a plausible name, the kind of file accounts staff open every day. In the operation Acronis Threat Research Unit documented on December 17, that file was not an invoice at all, and opening it handed the attackers the business's WhatsApp account, its browser sessions, and a trusted channel to its own customers.

Acronis describes a large WhatsApp account-theft operation aimed at small and medium businesses in Asia-Pacific, mainly Southeast Asia, still active when the report was published. The lure poses as a supplier invoice summary, an account adjustment, a financial report, a bank statement, or a rental agreement. Acronis saw it in three forms: a Windows program with a document name, a ZIP archive holding a script named like a PDF, and a disk image inside a ZIP. There is no WhatsApp vulnerability and no software exploit. The file asks Windows for administrator rights, and if the victim clicks No, the prompt repeats until they agree. Public reporting cited by Acronis describes up to 100 repeats.

Approving that prompt installs a genuine ManageEngine Endpoint Central agent, a legitimate remote-management product, configured to report to a server the attacker runs. That detail matters. The agent is signed and trusted, so it does not look like malware to the person who installed it or to security tools that trust signed admin software. Through it, an operator works by hand and runs one of two session stealers. WA Extractor copies the logged-in WhatsApp Web session from the browser and deletes itself. WA Sync goes further: it also takes every browser cookie and the saved-password database, so email, banking, and cloud accounts signed in on that computer are exposed as well.

A copied session needs no password, one-time code, or QR scan. The operator loads it and is simply logged in as the business. Acronis found about 50 rogue server addresses, with infrastructure dating from May 2026 and new servers added in batches through October. The hijacked account then sends the next fake invoice to customers and suppliers who trust messages from that number. Each victim becomes the delivery channel for the next one, which is why the sender looking familiar proves nothing.

This is the pattern RelayShield's Telegram and WhatsApp monitoring is built to watch for: business-document lures, hijacked accounts re-sending them to trusted contacts, and infrastructure that rotates as accounts and servers are burned. Our threat intelligence corpus covers 184 monitored Telegram marketplaces, with 1.03M unique indicators across 16.5M sightings. Checking a suspicious invoice link, file name, or screenshot against that corpus tests it against phishing and impersonation indicators seen elsewhere, rather than trusting that it came from a known contact. Rescanning matters here too, because fresh builds and new server addresses mean an item with no match today can match indicators added as the same operation resurfaces. A clean result is not proof a file is safe. It only means no match was found yet.

The defensive takeaway is concrete: a real invoice never needs administrator rights to open. If a document from WhatsApp asks for them, and especially if the prompt comes back after you click No, stop, delete the file, and verify the invoice with the sender through a number you already had. If you already approved the prompt, take the computer off the network and get the rogue agent removed before you log out of WhatsApp, because Acronis warns the operator simply returns through that agent and collects a fresh session.

Free CLI and GitHub Action: github.com/relayshield/relayshield-firewall

---

**Sources:** Acronis Threat Research Unit, Oleg Ishanov, "WA Extractor and WA Sync: Inside a large-scale WhatsApp account-theft operation in Asia Pacific" (December 17, 2026), https://www.acronis.com/en/tru/posts/wa-extractor-and-wa-sync-inside-a-large-scale-whatsapp-account-theft-operation/ ; The Hacker News, "New WA Sync Malware Steals WhatsApp Web Sessions, Browser Cookies, and Saved Passwords" (December 23, 2026), https://thehackernews.com/2026/12/new-wa-sync-malware-steals-whatsapp-web.html

Get the Telegram and WhatsApp monitoring bots at https://relayshield.net and screen links before anyone taps.

Try it free, and star the repo if useful: https://github.com/relayshield/relayshield-firewall
