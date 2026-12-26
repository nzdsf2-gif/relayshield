# Stripe DV v1

Same Stripe rail. Merchant keeps Stripe exactly as today: same PaymentIntent,
same cards, same payout. RelayShield never touches money.

Flow: agent proposes checkout, merchant backend calls existing production
POST /v1/delegation/receipt binding agent, tool name/version, manifest hash,
amount, currency, counterparty, buyer-accepted quantity and unit. Receipt id
goes in PaymentIntent metadata before confirmation. No receipt, no confirm.
Webhook (signature verified by Stripe SDK constructEvent in merchant backend,
raw body, endpoint secret never in code or chat) gates fulfillment:
fulfilled quantity above accepted quantity BLOCK, partial REVIEW, amount or
currency mismatch BLOCK, missing receipt BLOCK. Seller fulfilled status is
not proof of buyer acceptance. Dispute export bundles receipt, buyer-approved
terms, screening verdicts, fulfillment decision.

Files: stripe_dv.js (pure core, no secret), test_stripe_dv.js.
Run: node test_stripe_dv.js, expect STRIPE_DV_TESTS_OK.

Deploy order: sandbox first (test-mode PaymentIntent with metadata, webhook
forwarding, over-fulfillment BLOCK recorded), then Stripe App front door
(Dashboard receipt status, OAuth install, least permissions payment read
first, privacy https://relayshield.net/privacy, listing review per round,
no Stripe endorsed claim, no Connect platform needed), then production
merchant integration. Do not deploy a Worker holding a Stripe secret until
app permissions and review path are verified in sandbox.
