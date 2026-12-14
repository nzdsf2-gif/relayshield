# RelayShield Guardrail on AWS Marketplace Agentic Commerce: Screen the Counterparty Before Your Agent Pays

An AI agent that can pay is an AI agent that can be defrauded at machine speed. Give an agent a wallet, a payment credential, or a marketplace account, and the old question changes. It is no longer only whether the model can be tricked into saying the wrong thing. It is whether the agent can be tricked into paying the wrong counterparty.

That risk is not theoretical. Agents discover services, read listings, follow links, and act on instructions embedded in content they did not write. A counterparty can present a clean storefront and a dirty history: a wallet tied to scam infrastructure, a domain that appeared yesterday, an address that has already collected from victims. A human buyer might pause. An agent executing a workflow will not pause unless something in the workflow makes it check first.

That check is what a guardrail is for. Before payment, screen the counterparty. Before settlement, verify the payment was for the quote that was actually issued. A payment rail without a screening step is just a faster way to lose money.

## Now public on AWS Marketplace

RelayShield Guardrail is now public on AWS Marketplace Agentic Commerce. Any AWS customer can find and purchase the product. The listing is an API-based AI agent or tool in the AWS Marketplace Commercial catalog, product ID prod-eb36r5ivub75y, with Guardrail as the tool type and Agentic Commerce as the access model.

The product screens a counterparty before an agent pays. The current endpoint is counterparty-screen, priced at $0.10 per request. An agent or buyer workflow calls the quote endpoint first, receives a signed x402 quote for that price, pays through AWS Marketplace, then retries with the payment signature to get the screening result.

## How the payment flow works

Agentic Commerce uses signed x402 quotes. Our endpoint issues the quote, AWS Marketplace meters the Agentic Commerce dimension, and the buyer pays exactly the quoted amount. The quote is signed with our quote-signing key, and the public key is published through a JWKS endpoint so the signature can be verified.

Payment verification is deployed on our side. That matters because a signed quote alone is not enough. The returning payment has to be checked against the quote that was issued: right product, right price, right terms, not replayed. If verification fails, the request does not get a screening result. If it passes, the counterparty screen runs and returns its findings.

We are being precise about what is proven. The quote endpoint, JWKS, and payment verification are deployed and tested, and the listing is public.

## What the screen does, and does not do

Counterparty screening checks the party on the other side of a transaction against threat-intelligence indicators before money moves. It is a flagging step, not a guarantee. A result with no flags found means no matching indicators were found in the corpus at screening time. It does not mean a counterparty is safe, verified, or trustworthy. A novel scam with no history will not match anything, and no screening product can change that.

That honesty is the point. Agents need a checkpoint that can say stop, or proceed with eyes open, based on evidence. They do not need another system that stamps approval on everything it has never seen before.

## Why AWS Marketplace

AWS Marketplace Agentic Commerce gives agent builders a procurement and payment path inside an account they already trust. For a guardrail product, that matters. The screening call is small, priced per request, and sits directly in the payment path. A builder does not need a separate contract to add a counterparty check before an agent pays $0.10 for a screen that can prevent a much larger loss.

This also fits how agent payments are developing on AWS. Amazon Bedrock AgentCore payments lets agents pay for x402 products on AWS Marketplace in USD on the AWS bill, with spending limits, approved sellers, and auditable transactions. A guardrail belongs in that flow before the payment session is spent, not after a dispute starts.

## What happens next

If you are building agents that pay counterparties, screen before you settle. The cheapest point to stop a fraudulent payment is before it is made.

RelayShield Guardrail, product ID prod-eb36r5ivub75y, is available now on AWS Marketplace Agentic Commerce at $0.10 per counterparty-screen request.

Questions: support@relayshield.net
