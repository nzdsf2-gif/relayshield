# Agents Can Shop. Checkout Is Where Trust Breaks.

Verifiable delegation before settlement is a new category at the intersection of checkout and settlement. It checks bounded buyer authority, the merchant, and the tool path before money moves, then gives sellers, marketplaces, and agent platforms one signed receipt as evidence. The problem it addresses is simple: checkout sees a credential and a session, not authorized scope, merchant, or tool path. That gap creates friction, holds, abandonment, and chargeback risk.

An agent can find a product, compare prices, and fill a cart. Then checkout asks a harder question: did a person actually authorize this purchase, from this merchant, up to this amount, through this tool path?

Most checkout flows cannot answer that. They see a payment credential and a session. Delegated verification before settlement answers it with evidence.

## What verifiable delegation means

The buyer delegates a bounded task: merchant, item class, ceiling, expiry. Before settlement, the seller checks the passport status, the intent scope, the counterparty, and the tool path. The result is one signed receipt showing every check performed, and every check not selected.

Friction appears only on mismatch. A $65 substitute against a $40 ceiling steps up for approval instead of silently purchasing. A lookalike merchant fails merchant binding. A flagged MCP tool server is quarantined by the Proxy Firewall before it can spend buyer authority. Within scope, the order verifies and the receipt records why.

## Revocation that cascades

Revoke the native passport and derived intent dies with it. The settle check then fails on authority, before money moves. That visible cascade is the part most checkout flows cannot show.

Third-party passport credentials fit the same receipt format, with trust tier explicit and never silently upgraded to native. Standards adapters such as TAP, PAP, AP2, and x401 are selectable inputs. The receipt is the product surface.

## Seller evidence, including device fingerprinting

The seller gets evidence, not a black box score: decision, reasons, hold released or retained, audit reference, and evidence hash. Device fingerprinting evidence detects repeat buyer fraud offenders across orders. The receipt stores a SHA-256 hash and prior flagged-order count only. No raw device data, no IP, no user agent in the receipt. A repeat-offender match retains the hold for review.

## Benefits

Qualitative benefits: increased completed orders, reduced support and manual review, shorter order hold times, reduced abandonment on clean delegated orders, and potential chargeback mitigation. Chargeback mitigation not guaranteed.

Conservative sample break-even arithmetic only: at a $100 average order and an illustrative 30 percent gross margin, each incremental order contributes $30, so about four incremental completed orders a month cover the $109 monthly tier. That break-even does not factor in the net benefits of the solution, including increased order flow, reduced support costs, shorter hold times, reduced abandonment, or potential chargeback mitigation. Merchant baselines replace every input.

Delegated Verification with MCP Proxy Firewall plus Agent Verifiers is $109 per month.

## Claim limits

Verified scope only. Not identity proof. Not payment authorization. Not a safety guarantee. No flags found is never stated as safe. Firewall screening covers known indicators, typosquat signals, and policy. It is not a sandbox and does not undo code already run.

Watch the demo: [Verifiable Delegation before Order Checkout](https://raw.githubusercontent.com/nzdsf2-gif/relayshield/main/assets/delegated-verification-demo-voiceover-final-intro-title-2026-12-10.mp4).

Book a pilot review: support.relayshield.net

Verifiable delegation before settlement. RelayShield.
