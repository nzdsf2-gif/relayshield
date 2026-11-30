
# Revoking an Agent's Passport Should Revoke Everything It Authorized

November 30, 2026

When you hand an agent a credential, you are handing it the ability to act as you. It can call tools, check counterparties, and move money, all under your name. That is the point of delegation. It is also the risk. The question that matters is not how the agent gets its authority. It is what happens when you take that authority back.

If you revoke an agent's credential and the things it derived from that credential keep working, the revocation is theater. The agent keeps spending, keeps calling, keeps settling, because nothing downstream noticed. A revocation that only kills the root credential and leaves its children alive is not an off switch. It is a suggestion.

## The problem: derived authority outlives the credential

Delegation works by derivation. A root credential authorizes an agent. The agent then mints narrower authorizations for specific work: one intent, one amount, one recipient, one counterparty. Each of those derived authorizations is checked on its own, because checking each one is cheaper than re-checking the root every time. That is a reasonable design until the root is revoked. At that point, every derived authorization that was never individually revoked is still standing, still valid on its own terms, and still usable. The agent, or anyone holding one of those derived authorizations, can keep acting.

This is the gap cascade revocation closes. Revoke the root, and everything derived from it must fail. Not eventually. Not after a cleanup job runs. As a property of the check itself, so that a settle attempted under a revoked parent is refused at the moment it is attempted.

There is a second, quieter part of the problem. A revocation that is instant is a claim most systems cannot keep, because status checks are cached. An honest revocation story says how long it takes to propagate, and bounds it with a real number. Ours is bounded by the passport-status cache: 60 seconds. That is the window. It is not zero, and we do not claim it is.

## How cascade revocation works in RelayShield

The chain in RelayShield is short and explicit: a passport, an intent binding minted from it, and a settle-check.

A Passport is the root credential. It is a signed credential the agent presents, verified by signature, with no shared secret. An intent binding is minted from a passport for a specific intent: a tool, a scope, an amount, a recipient, a counterparty. When a binding is minted, it records the passport it came from. That parent link is the whole mechanism.

When a bound action settles, the settle check reads the binding's parent passport and asks for that passport's status. If the parent is revoked, the settle fails with a revoked-parent error, and no money moves. If the parent is expired, the settle fails on expiry. The binding record itself is never individually revoked. There is no fan-out that marks every child at revoke time, and no table scan to find them. Enforcement is lazy: the parent's status is checked live, at the moment it matters, which is the settle.

That design keeps the revoke operation itself simple. Revoking a passport marks the passport revoked and records when. The cascade is a consequence of the check, not a separate cleanup step that can be missed, delayed, or partially applied.

## The live test

We verified this live on November 26, 2026, against the production API, with a real passport and real bindings.

A fresh passport was minted: `rsp_4544bb7d0bc04a159825b8f8f7856340`, issued 2026-11-26T15:50:13Z. Two intent bindings were minted from it. The first, `bind_ac7d733395bc393b5d88e660e82adea7`, was settle-checked while the parent was live, and the check returned no parent error. (The settle decision itself was "block" with ARTIFACT_MISSING, because the test binds a placeholder artifact name and the settle check correctly refuses to settle for an artifact that does not exist. That is the settle check doing its job on the artifact, not a verdict on the parent, and we do not present it as an allow.)

The second binding, `bind_de1f0ea0132dd8ad5537b3cd9160a453`, was minted from the same passport. Then the passport was revoked at 2026-11-26T17:46:59Z. A settle-check on the second binding after revocation returned HTTP 403 with the error: "The parent passport for this binding was revoked." No money moved. A status read on the passport confirmed it reads revoked.

All six steps passed. The claim this supports is narrow, and we state it narrowly: revoking a passport invalidates the intent bindings minted from it, and settles under those bindings fail. Propagation is bounded by the 60-second passport-status cache. It is not instant, and we do not claim it is.

## Timely context: the industry is standardizing this shape

This work aligns with the OpenID Foundation's Agent Auth Working Group, which launched in November 2026 to write the standard for how an agent proves who it is and who it acts for, and how it obtains authorization across trust domains, requiring proof of possession on every request with no pre-registration or shared secrets. RelayShield's Passport and cascade revocation implement that same shape today: a signed credential the agent presents, verified by signature, and a revocation that propagates to every binding minted from it.

The October 30, 2026 IETF draft on delegation describes a similar shape: a credential that authorizes an agent, narrower authorizations derived from it, and revocation that reaches the derived work. RelayShield's Passport, binding, and cascade follow that same shape.

We are not claiming the standard. It is being written now, and RelayShield claims no compliance with it or with any IETF draft. The point is the direction. The industry is converging on proof of possession, no pre-registration, no shared secrets, and credentials whose revocation actually reaches the work derived from them. RelayShield built that shape because agents acting on your behalf need an off switch that works, and the working group is now writing the standard for the same shape.

## What is next

The Passport, the binding, and the cascade are the credential layer. The authorization server is the layer that issues and verifies those credentials across trust domains, and it should speak the standard the group is writing, not a RelayShield-only dialect.

If you give an agent the authority to act for you, make sure you can take it back, and make sure taking it back actually takes it back. That is what cascade revocation is. It is live, it is verified, and the claim is exactly as narrow as the test that proved it.

## Try it

The endpoints behind this are live on a pay-as-you-go basis: POST /v1/passport/issue is $0.50, POST /v1/payg/intent-bind is $0.10, and POST /v1/payg/intent-settle-check is $0.10. You can find them and start using them at api.relayshield.net/developers.
