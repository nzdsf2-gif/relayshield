# The Phishing Started Before the Breach Was Disclosed

**Draft for Tuesday, December 8, 2026. For Andrew's review.**
**Status: draft only, not published. Do not publish without Andrew's go.**

---

The most dangerous security alert is the one that arrives before anyone has warned you to expect it.

That is what happened to some 1Password users in November. KnowBe4 Threat Labs says it first saw highly convincing 1Password impersonation emails on November 15. 1Password began investigating its security incident on November 19 and disclosed it publicly on November 25. Of the impersonation emails KnowBe4 analyzed, 98% arrived before that disclosure, and 78% landed between November 19 and 25.

The breach itself needs to be stated precisely. 1Password says an attacker accessed an employee's corporate GitHub account, copied source code, reached its CI/CD system, and pushed malicious code to backend services. Those services downloaded administrative account records for a subset of customers, including names, sign-in email addresses, account and user identifiers, and account creation and last sign-in times. 1Password says vault contents, the keys that protect them, account passwords, Secret Keys, and recovery keys were not accessed. No affected-customer count has been disclosed.

That distinction matters, but it does not make the stolen records harmless. A name and sign-in email cannot open a vault. They can tell an attacker exactly who uses the service. KnowBe4 reports that 96% of the organizations targeted by the phishing used 1Password, compared with 30% of all organizations it protects. At organizations where only 1 to 5% of staff used 1Password, every person targeted was a user. KnowBe4 suspects the recipient list came from the stolen data, either from the breach actors or from someone they passed it to. That link is suspected, not confirmed.

The lures were built to turn that targeting into the missing secrets. Messages claimed a passkey had been added, a new sign-in had occurred, a recovery email had changed, or a vault export had been requested. The November 15 sample claimed a passkey was added from Safari and urged the recipient to stop the change. The template was cloned from genuine 1Password mail, with logos loaded from 1Password's servers and the company's real Toronto head office address in the footer. The link led to a credential harvesting page asking for the account password and Secret Key.

The delivery was designed to pass routine checks. Most messages came from compromised accounts and mail servers at legitimate organizations, including universities, government agencies, and schools. KnowBe4 says 96% passed SPF and 67% passed DMARC. The links used domain shadowing: subdomains such as "my.", "support.", and "account." placed on legitimate websites, most likely through takeover of the site owners' DNS accounts. A sender that authenticates and a parent domain with a clean history can still deliver a fake alert.

This is where a second check helps, and where its limits matter. Before acting on a security alert, forward the message screenshot or link to RelayShield's Telegram or WhatsApp bot for a check against known scam infrastructure in the threat intelligence corpus, including look-alike domains and phishing templates seen across monitored channels. A match is a clear warning. No match is not proof that a shadowed subdomain on a legitimate site is safe, especially in a campaign built to borrow trusted senders and domains. Rescanning a link later can also matter, because infrastructure that is dormant or unknown today may be identified as a campaign develops.

The takeaway: never enter your 1Password password or Secret Key through a link in an email. If an alert says a passkey, sign-in, or recovery setting changed, close the message, open the 1Password app directly or type the address yourself, and check there. 1Password says it will never email you asking for your account password or Secret Key. The absence of a public breach warning is no reason to trust an unexpected alert.

---

**Sources:** KnowBe4 Threat Labs, "Targeted by Design: 1Password Users Hit by Impersonation Phishing Right Before the Breach Went Public" (December 4, 2026), https://blog.knowbe4.com/1password-impersonation-phishing-breach-disclosure ; TechCrunch, "1Password said hackers broke into its internal systems, but customer passwords are safe" (November 25, 2026), https://techcrunch.com/2026/11/25/1password-said-hackers-broke-into-its-internal-systems-but-customer-passwords-are-safe/
