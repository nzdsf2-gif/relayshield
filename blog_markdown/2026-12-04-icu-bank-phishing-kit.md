# 818 Fake Bank Sites, One Kit, and a Text About a Wire Transfer

**Draft for Friday, December 4, 2026. For Andrew's review.**
**Status: draft only, not published. Do not publish without Andrew's go.**

---

A text or email arrives saying your bank spotted unusual wire activity and asking you to confirm or deny a transfer. It looks like a fraud warning. It is the fraud.

Security firm KELA reported this week that a single phishing kit built 818 fake banking websites targeting customers of more than 170 US banks and credit unions. The campaign, which KELA calls "I See You" after the .icu domain ending most of the sites use, was reported by Help Net Security on December 1. Most of the impersonated institutions are regional or community banks and credit unions, the kind with smaller security teams and less capacity to hunt down copycat domains quickly.

The trap has two steps, and the first one is designed to feel like protection. The message warns of an "Unusual Wire Activity Detected" and asks you to confirm or deny a transfer. Anyone who clicks lands on a page that copies their own bank's login screen, logo and layout included. The fake form asks for the password twice. KELA says the double prompt exists to catch typing errors, so the stolen password is the working one. Anything typed there goes to the people running the site, not to the bank.

The scale is what makes this campaign different from a one-off fake page. KELA began tracking about 640 domains in early November and had counted 818 by November 25. On that date, 67 domains were still showing a live fake login page, 171 displayed the kit's "Page Expired" notice, 424 sat on servers that could not be reached, and 156 were dead. The domains were registered in waves through 2026, with the newest appearing in mid-November, timed for the weeks before the holiday shopping season, when an unexpected message about a payment does not look out of place.

Behind the different bank logos is the same commercial kit, rented out as phishing-as-a-service. One party builds and licenses it, others run campaigns with it. When a licence runs out, the page shows a "Page Expired" notice telling the reader to contact the developer to renew. The sites sit behind Cloudflare, which hides where they really run. KELA traced 21 origin servers behind the sites using historical DNS and network records, and noted that taking down one domain may not stop the server behind it from hosting the next one.

There is an irony in how the operator was caught. KELA linked one of the servers to a single operator using records collected by infostealer malware on his own computers, from infections in 2021, 2023, and January 2026. The logs tied him to setting up hosting, sending phishing messages, and collecting stolen credentials. KELA has shared his identity and the evidence with law enforcement and has not published his name. No victim count or loss figure has been published, and the operator's logs reportedly referenced target lists of about 3,750 email addresses, mostly belonging to US individuals and businesses.

This is the kind of infrastructure RelayShield's Telegram and WhatsApp bots are built to catch. The kit sends captured credentials to operator dashboards and Telegram bots, which is exactly the traffic RelayShield's Telegram monitoring watches. The corpus tracks look-alike banking domains and phishing templates as they appear across the monitored marketplaces. Forward a suspicious wire alert to the bot before you tap the link, and check_link flags it if the domain matches known scam infrastructure. A rescan is worth it for a link you have not seen before, because a domain that was dormant last week can be live today, and the same kit is often reused under a fresh address. KELA has also published a free Bank Phishing Check lookup, so banks and customers can search by bank name or official domain.

The takeaway: never act on a wire or fraud alert through a link in the message. If a text or email claims unusual activity on your account, close it, open your bank's own app, and check your recent transfers there. If there is a transfer you did not make, call the number printed on your card. A real fraud alert can wait the minute that check takes. A fake one cannot survive it.

---

**Sources:** Help Net Security, "Phishing operator targeting US banks exposed by malware on his own computers" (December 1, 2026), reporting KELA research; Cyber Insider, "'I See You' campaign used 818 domains to impersonate US banks"; GBHackers, "818 Fake Banking Websites Target Customers of Over 170 U.S. Banks in Phishing Campaign"; Cybersecurity News, "Hackers Build 818 Fake Bank Websites to Trick Customers Into Giving Up Their Passwords"; HARD Situation Room, "Fake wire alerts: 818 domains in a bank phishing kit" (December 2, 2026).
