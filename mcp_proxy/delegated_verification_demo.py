"""Local Phase 1 delegated verification demo. No network, no production data."""
import hashlib, hmac, json, re, time, uuid
from dataclasses import dataclass, field

DEMO_KEY = b"local-demo-only-not-production"
# Demo-only stand-ins for corpus / repeat-offender lookups. Production reads the
# TI corpus and hashed device signals; raw device data is never stored.
FLAGGED_COUNTERPARTIES = {"DemoMartt.example": "lookalike_merchant_indicator"}
FLAGGED_TOOL_SERVERS = {"mcp://demo-flagged-server.example": "known_indicator_match"}
REPEAT_DEVICE_HASHES = {}  # populated in run_demo / tests with hashed signals only

def device_fingerprint_evidence(device_signal=None):
    """Hash-only device evidence for repeat buyer-fraud offender detection.
    Returns match state for the order-hold evidence pack. No raw fingerprint,
    no IP, no user agent is retained in the receipt."""
    if not device_signal:
        return {"device_check": "not_selected", "repeat_offender_match": False,
                "prior_flagged_orders": 0, "device_hash_prefix": None}
    digest = hashlib.sha256(device_signal.encode()).hexdigest()
    prior = REPEAT_DEVICE_HASHES.get(digest, 0)
    return {"device_check": "checked", "repeat_offender_match": prior > 0,
            "prior_flagged_orders": prior, "device_hash_prefix": digest[:12],
            "storage": "sha256 hash only, no raw device data"}

def _hash(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()

@dataclass
class Passport:
    passport_id: str
    subject: str
    issuer: str = "RelayShield native passport"
    status: str = "active"
    trust_tier: str = "native"
    def revoke(self):
        self.status = "revoked"

@dataclass
class Intent:
    intent_id: str
    passport_id: str
    merchant: str
    ceiling_cents: int
    currency: str = "USD"
    item_class: str = "household replenishment"
    status: str = "active"
    # AgentCore pattern 1: approval is version-bound, one-time, expiring.
    version: int = 1
    approval_id: str = ""
    approval_expires_at: int = 0
    approval_consumed_at: int = 0
    def approval_binding(self):
        return {"intent_id": self.intent_id, "passport_id": self.passport_id,
                "merchant": self.merchant, "ceiling_cents": self.ceiling_cents,
                "currency": self.currency, "item_class": self.item_class,
                "version": self.version, "expires_at": self.approval_expires_at}

@dataclass
class Demo:
    passport: Passport = field(default_factory=lambda: Passport("rsp_demo_001", "buyer-demo"))
    intents: dict = field(default_factory=dict)
    receipts: list = field(default_factory=list)

    def delegate(self, merchant="DemoMart", ceiling_cents=4000, ttl_seconds=900, now=None):
        now = int(time.time()) if now is None else int(now)
        intent = Intent("intent_" + uuid.uuid4().hex[:8], self.passport.passport_id, merchant, ceiling_cents,
                        approval_id="appr_" + uuid.uuid4().hex[:12],
                        approval_expires_at=now + int(ttl_seconds))
        self.intents[intent.intent_id] = intent
        return intent

    def amend_intent(self, intent_id, merchant=None, ceiling_cents=None, ttl_seconds=900, now=None):
        """Any scope change mints a new version + approval_id. The old
        approval_id no longer matches and cannot be replayed."""
        now = int(time.time()) if now is None else int(now)
        intent = self.intents[intent_id]
        if merchant is not None: intent.merchant = merchant
        if ceiling_cents is not None: intent.ceiling_cents = ceiling_cents
        intent.version += 1
        intent.approval_id = "appr_" + uuid.uuid4().hex[:12]
        intent.approval_expires_at = now + int(ttl_seconds)
        intent.approval_consumed_at = 0
        return intent

    def revoke_passport(self):
        """Native passport revocation cascades to every derived intent."""
        self.passport.revoke()
        cascaded = []
        for intent in self.intents.values():
            if intent.passport_id == self.passport.passport_id and intent.status == "active":
                intent.status = "revoked"
                cascaded.append(intent.intent_id)
        return cascaded

    def verify(self, intent_id, merchant, amount_cents, adapters=None, counterparty=None, tool_server=None, passport=None, device_signal=None, approval_id=None, now=None, consume_approval=False, psp_provider=None, payment_credential_ref=None):
        now = int(time.time()) if now is None else int(now)
        adapters = adapters or {"passport": True, "intent": True, "counterparty": True,
                                "TAP": False, "PAP": False, "AP2": False, "x401": False, "firewall": True}
        intent = self.intents.get(intent_id)
        reasons, checks = [], {}
        active_passport = passport or self.passport
        if active_passport.status != "active":
            checks["passport"] = "revoked"; reasons.append("passport_revoked")
        else:
            checks["passport"] = "checked"
        if intent is None:
            checks["intent"] = "unknown"; reasons.append("intent_not_found")
        elif intent.status != "active":
            checks["intent"] = "revoked"; reasons.append("intent_revoked_by_passport_cascade")
        elif merchant != intent.merchant:
            checks["intent"] = "mismatch"; reasons.append("merchant_mismatch")
        elif amount_cents > intent.ceiling_cents:
            checks["intent"] = "mismatch"; reasons.append("ceiling_exceeded")
        else:
            checks["intent"] = "checked"
        cp = counterparty or merchant
        if cp in FLAGGED_COUNTERPARTIES:
            checks["counterparty"] = "flags_found"; reasons.append(FLAGGED_COUNTERPARTIES[cp])
        else:
            checks["counterparty"] = "checked_no_flags_found"
        if tool_server and tool_server in FLAGGED_TOOL_SERVERS:
            checks["firewall"] = "quarantined"; reasons.append("tool_server_quarantined")
        else:
            checks["firewall"] = "checked"
        device = device_fingerprint_evidence(device_signal)
        if device["repeat_offender_match"]:
            reasons.append("repeat_device_fingerprint_match")
        # AgentCore pattern 1 enforcement: version-bound, one-time, expiry.
        approval_status = "checked"
        if intent is not None:
            if approval_id is not None and approval_id != intent.approval_id:
                approval_status = "version_mismatch"; reasons.append("approval_version_mismatch")
            elif now > intent.approval_expires_at:
                approval_status = "expired"; reasons.append("approval_expired")
            elif intent.approval_consumed_at:
                approval_status = "already_consumed"; reasons.append("approval_already_consumed")
        checks["approval"] = approval_status
        # AgentCore pattern 2: PSP credential isolation. Agent/receipt carry
        # only a PSP reference hash, never a reusable card credential.
        raw_pan = bool(payment_credential_ref and re.fullmatch(r"[0-9 -]{13,23}", str(payment_credential_ref).strip()))
        if raw_pan:
            checks["payment_credential_isolation"] = "raw_credential_presented"; reasons.append("raw_payment_credential_presented_to_agent")
        elif payment_credential_ref:
            checks["payment_credential_isolation"] = "psp_reference_only"
        else:
            checks["payment_credential_isolation"] = "not_selected"
        for name in ("TAP", "PAP", "AP2", "x401"):
            checks[name] = "checked" if adapters.get(name) else "not_selected"
        if any(r in reasons for r in ("passport_revoked","intent_revoked_by_passport_cascade","tool_server_quarantined","repeat_device_fingerprint_match","approval_version_mismatch","approval_expired","approval_already_consumed","raw_payment_credential_presented_to_agent")):
            decision = "flagged"
        elif reasons:
            decision = "review"
        else:
            decision = "verified"
        if consume_approval and decision == "verified" and intent is not None:
            intent.approval_consumed_at = now
        receipt = {
            "receipt_id": "rcpt_" + uuid.uuid4().hex[:12],
            "decision": decision,
            "issued_at": int(time.time()),
            "expires_at": int(time.time()) + 300,
            "scope": {"merchant": merchant, "amount_cents": amount_cents,
                      "ceiling_cents": intent.ceiling_cents if intent else None,
                      "currency": "USD", "item_class": intent.item_class if intent else None},
            "passport_issuer": active_passport.issuer,
            "passport_trust_tier": active_passport.trust_tier,
            "passport_status": active_passport.status,
            "intent_status": intent.status if intent else "unknown",
            "checks": checks,
            "reasons": reasons,
            "adapter_selections": adapters,
            "device_evidence": device,
            "tool_server": tool_server,
            "approval": {"approval_id": intent.approval_id if intent else None,
                         "version": intent.version if intent else None,
                         "bound_hash": _hash(intent.approval_binding()) if intent else None,
                         "expires_at": intent.approval_expires_at if intent else None,
                         "one_time": True,
                         "consumed_at": intent.approval_consumed_at if intent else None,
                         "status": approval_status},
            "payment_credential_isolation": {
                "psp_provider": psp_provider,
                "credential_ref_hash_prefix": (hashlib.sha256(str(payment_credential_ref).encode()).hexdigest()[:12]
                                               if payment_credential_ref and not raw_pan else None),
                "agent_sees_credential": False,
                "credential_stored_by": "payment provider, not the agent",
                "note": "Agent carries bounded authorization evidence, not a reusable card credential."},
            "identity_caveat": "Approval verifies delegated authority and its bounds, not who the person is. It does not authenticate the buyer.",
            "claim_limit": "Verified scope only. Not identity proof, not payment authorization, not a safety guarantee.",
        }
        receipt["evidence_hash"] = _hash(receipt)
        receipt["signature_demo_hmac"] = hmac.new(DEMO_KEY, receipt["evidence_hash"].encode(), hashlib.sha256).hexdigest()
        self.receipts.append(receipt)
        return receipt

    def settle_check(self, intent_id, merchant, amount_cents, approval_id=None, now=None, psp_provider=None, payment_credential_ref=None):
        receipt = self.verify(intent_id, merchant, amount_cents, approval_id=approval_id, now=now,
                              consume_approval=True, psp_provider=psp_provider,
                              payment_credential_ref=payment_credential_ref)
        return {"allowed_to_proceed": receipt["decision"] == "verified", "receipt": receipt}

def external_passport():
    """Scene 6: third-party credential, explicit lower trust tier, same receipt."""
    return Passport("ext_demo_001", "buyer-demo", issuer="Third-party passport issuer (demo)", trust_tier="external")

def seller_view(receipts):
    """Scene 8: hold release/retention with evidence, qualitative benefits,
    labeled $100 average-order break-even sample. No invented ROI."""
    rows = []
    for r in receipts:
        rows.append({"receipt_id": r["receipt_id"], "decision": r["decision"],
                     "hold": "released" if r["decision"] == "verified" else "retained",
                     "reasons": r["reasons"], "evidence_hash": r["evidence_hash"],
                     "device_evidence": r.get("device_evidence")})
    return {"orders": rows,
            "qualitative_benefits": ["increased completed orders",
              "reduced support and manual review", "shorter order hold times",
              "reduced abandonment on clean delegated orders",
              "potential chargeback mitigation, no prevention guarantee"],
            "sample_break_even": {"average_order_cents": 10000, "illustrative_gross_margin_pct": 30,
              "tier_monthly_cents": 10900, "incremental_orders_to_cover_tier": 4,
              "label": "Sample arithmetic only. Merchant baselines replace every input."},
            "tier": "Delegated Verification with MCP Proxy Firewall plus Agent Verifiers, $109 per month. Separate $49 plus $79 equals $128."}

def seller_roi(monthly_orders=1000, avg_order_cents=6000, review_minutes_saved=400,
               labor_cents_per_minute=50, chargeback_loss_avoided_cents=9000,
               incremental_orders=25, gross_margin_pct=30, tier_cents=10900):
    """Illustrative seller ROI for the $109 tier. Inputs are merchant supplied in real use."""
    labor = review_minutes_saved * labor_cents_per_minute
    incremental_gross_profit = int(incremental_orders * avg_order_cents * gross_margin_pct / 100)
    total_value = labor + chargeback_loss_avoided_cents + incremental_gross_profit
    return {
        "tier": "Delegated Verification plus MCP Proxy Firewall plus Agent Verifiers",
        "tier_monthly_cents": tier_cents,
        "separate_pricing_note": "Firewall $49 plus Verifiers Bundle $79 equals $128. Bundle $109 saves $19.",
        "review_labor_saved_cents": labor,
        "chargeback_mitigation_value_cents": chargeback_loss_avoided_cents,
        "incremental_gross_profit_cents": incremental_gross_profit,
        "total_illustrative_value_cents": total_value,
        "net_illustrative_value_cents": total_value - tier_cents,
        "wording": "Potential to mitigate unwanted chargebacks. No prevention guarantee. Show baseline, cohort, sample size, and time window before any causal claim.",
    }

def run_demo():
    demo = Demo()
    intent = demo.delegate()
    print("1. Buyer delegates mundane replenishment, ceiling $40 at DemoMart.")
    over = demo.verify(intent.intent_id, "DemoMart", 6500)
    print("2. Agent tries $65 premium substitute:", over["decision"], over["reasons"])
    look = demo.verify(intent.intent_id, "DemoMartt.example", 3850, counterparty="DemoMartt.example")
    print("3. Lookalike merchant:", look["decision"], look["reasons"], look["checks"]["counterparty"])
    tool = demo.verify(intent.intent_id, "DemoMart", 3850, tool_server="mcp://demo-flagged-server.example")
    print("4. Flagged MCP tool server:", tool["decision"], tool["reasons"], tool["checks"]["firewall"])
    ext = demo.verify(intent.intent_id, "DemoMart", 3850, passport=external_passport())
    print("6. External passport:", ext["decision"], ext["passport_issuer"], ext["passport_trust_tier"])
    ok = demo.verify(intent.intent_id, "DemoMart", 3850)
    print("3. Agent retries $38.50 within ceiling:", ok["decision"], ok["receipt_id"])
    cascaded = demo.revoke_passport()
    print("4. Native RS passport revoked. Cascaded intents:", cascaded)
    settle = demo.settle_check(intent.intent_id, "DemoMart", 3850)
    print("5. Settle check after revocation:", settle["allowed_to_proceed"], settle["receipt"]["decision"], settle["receipt"]["reasons"])
    print("8. Seller view:", json.dumps(seller_view([ok, look, tool]), indent=2))
    return demo

if __name__ == "__main__":
    run_demo()
