# Telegram warned iPhone users they are being hacked. The attack starts with a link.

On November 27, Telegram CEO Pavel Durov posted that iPhone users are being hacked "on a massive scale" and that just opening a website could be enough to break into a vulnerable device. Telegram is sending security alerts to iPhone users on older versions of iOS, telling them to install the latest iOS update offered in their phone's Settings.

That warning deserves attention, and it also deserves precision. Here is what it says, what it does not say, and what actually protects you.

## What Telegram said, and what it did not say

Durov's post is short and stark: if your iOS is even slightly outdated, all your data is at risk, and opening a website can be enough to get hacked. Telegram is pushing the alert to users on older iOS versions.

What Durov did not say matters just as much. He did not say how many iPhones had been hacked, which iOS versions triggered the notice, or whether Telegram tied the warning to a specific campaign. Receiving the alert does not mean Telegram found evidence that your iPhone was hacked. It means your iOS version is old enough that Telegram thinks you should update.

So the warning is not a report of a specific attack with a name and a count. It is a general alarm about a real class of attacks, and the class is worth understanding, because it changes what being careful means.

## How a website can hack a phone with no download and no second tap

A browser-based attack does not always need a fake login page or a file download. If a page contains malicious code and the iPhone has the flaws that code targets, the attack can start while the page loads.

Researchers have documented the kits that do this. Coruna, an iPhone exploit kit, targets iOS 13.0–17.2.1. Google's Threat Intelligence Group documented a separate kit, DarkSword, that used six flaws and targeted iOS 18.4–18.7 in the campaigns researchers studied. These ranges describe known attacks, not the list of devices that received Telegram's warning, and they are a reminder that the vulnerable population is not only people on very old phones.

The kits chain flaws together: one to run code in the browser, others to break past the limits that keep websites away from other apps, and then to reach sensitive data on the phone. The user does not have to install anything. Opening the page is the whole attack.

And the page does not have to be somewhere you would knowingly visit. The MoldyRoost campaign, investigated by researchers at Confiant, used online ads to reach people who would not knowingly visit a malicious site. Confiant linked more than 480 advertising domains to the operation and reported targeting across more than 47 countries. The landing page could check the phone's iOS version and load tools suited to it. Once the page opened, a vulnerable iPhone could be compromised without another tap or an app installation. Those figures describe the campaign's reach, not how many iPhones were infected, and Telegram did not name MoldyRoost in its warning. The point is the delivery mechanism: a malicious ad can put the attack page in front of someone who never went looking for it.

## What the attackers are after

Once a vulnerable phone is compromised, the attackers look for data such as saved passwords, messages, and cryptocurrency wallet recovery phrases. The recovery phrase is the one that should make crypto holders pay attention: a stolen recovery phrase can let someone take control of a wallet without knowing its app password. The wallet app's password does not protect a phrase that was already copied off the phone.

That is why this warning lands differently for people who hold crypto on their phones. The phone is not just a messaging device. It is the device that holds the keys.

## What to do: update, then check the link before you open it

The first step is the one Telegram's alert tells you to take. Open Settings directly on your iPhone, go to General, then Software Update, and install the latest update offered for your model. Apple recorded iOS 27.2.1 as the November 9 update for compatible iPhones, and iOS 18.7.12 that day for the iPhone XS, XS Max, and XR. Install the latest update offered for your model rather than searching for a version named in a post, and turn on Automatic Updates so future fixes install overnight while the phone is charging and connected to Wi-Fi.

Do not follow a download link from a chat message, an ad, or a website to get the update. Open Settings yourself. That is Apple's advice, and it is also the habit that matters beyond this one warning: the update you are offered inside Settings is the real one, and a link that promises one is not.

The second step is the habit the attack model demands. If the compromise starts when the page loads, then the decision that matters is the one you make before the page loads. That means checking a link before you open it, not after. A link that arrives in a Telegram chat, a group, an ad, or a message from someone you do not know is exactly the kind of link worth screening first. The same goes for a link that promises an update, a refund, a delivery, or a prize. The urgency in the message is often the attack.

## The RelayShield check: screen the link in Telegram before you tap it

RelayShield monitors 147 Telegram marketplaces, with 930K+ unique indicators and 12.5M citations in its threat-intelligence corpus. The Telegram bot, @relayshield_bot, screens links, wallets, and emails against that corpus before you act on them.

Paste a link into the bot before you open it, and it will tell you whether the link carries flags. If it comes back with no flags found, that is what it says: no flags found, not a guarantee. Screening is a check, not a promise. If it comes back flagged, do not open it.

The same check applies to the wallet side of this warning. If a message asks you to send crypto to an address, screen the wallet first with the bot, or with Crypto Shield Mobile, before you pay. A recovery phrase that was already stolen cannot be un-stolen, but a payment to a flagged address can still be stopped before it is sent.

The free checks are the front door. The hosted Firewall is the full product: the console, the audit trail, and policy enforcement at the tool call. If you run agents that connect to MCP servers, the same screening applies before the agent connects. The launch post explains it: https://blog.relayshield.net/2026-12-02-relayshield-firewall-launch

## The takeaway

Telegram's warning is real, and it is general: update your iOS, and treat every link as a decision you make before the page loads, not after. The attack this warning is about does not need you to download anything or tap a second time. It needs you to open the page. So the check has to happen first.

Update in Settings. Screen the link before you tap it. And if a message is pushing you to act fast, that is the moment to slow down.

Links:

- Telegram bot: https://t.me/relayshield_bot
- Crypto Shield Mobile: https://cryptoshieldmobile.relayshield.net/
- RelayShield Firewall launch post: https://blog.relayshield.net/2026-12-02-relayshield-firewall-launch
- Repo: https://github.com/relayshield/relayshield-firewall
- Blog: https://blog.relayshield.net
