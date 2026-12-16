# Delegated Verification Receipts Are Live

Disclosure: I run RelayShield.

An AI agent can arrive at checkout with a credential, a session, and a confident claim that the buyer approved the purchase. That is not proof. It does not prove the approval covered this merchant, this amount, this expiry window, or this tool path. It does not prove the approval has not already been used.

RelayShield Delegated Verification receipts are now live in production.

Before settlement, `POST /v1/delegation/receipt` checks the delegation scope, counterparty, expiry, replay status, and tool binding. Tool binding includes tool identity, version, manifest hash, endpoint, and a tool-specific nonce. The result is one signed receipt with a verdict of verified, review, or flagged.

Verified means the presented delegation matched the bound scope and tool path. Review means something did not match and the action should step up for fresh approval, re-authentication, narrower scope, or human review. Flagged means the approval was already consumed or another hard failure was found. A mismatch never becomes a silent allow.

Live verification covers the cases that matter: unpaid requests return 402, first receipt verified, replay returns the same sequence idempotently, approval reuse is flagged, and tool-binding mismatch returns review. Receipts carry sequence and hash-chain fields so a merchant or platform can retain evidence for dispute review without retaining raw approval payloads.

This is not identity proof. It is not payment authorization. It does not guarantee chargeback prevention. No flags found is never stated as safe. The claim is narrower and stronger: bounded buyer authority, counterparty, replay, and tool path were checked before settlement, and the signed receipt proves what was checked.

Delegated Verification receipts are included in the MCP Proxy Firewall plus Agent Verifiers bundle at $109 per month. Standalone receipts are $0.10 each.

Background: https://blog.relayshield.net/2026-12-11-verifiable-delegation-before-checkout

Developers: https://api.relayshield.net/developers

Free CLI and GitHub Action: https://github.com/relayshield/relayshield-firewall
