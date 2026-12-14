"""Roadmap 47 production receipt core. Pure logic, no network, no secrets.

Signing is injected: production passes a KMS-backed signer; tests pass a
local signer. This module never holds a signing key and never stores raw
payment credentials or raw device signals.
"""
import hashlib, json, re, time, uuid

IDENTITY_CAVEAT = ("Approval verifies delegated authority and its bounds, "
                   "not who the person is. It does not authenticate the buyer.")
CLAIM_LIMIT = ("Verified scope only. Not identity proof, not payment "
               "authorization, not a safety guarantee.")
FLAGGING_REASONS = {
    "passport_revoked", "intent_revoked_by_passport_cascade",
    "tool_server_quarantined", "repeat_device_fingerprint_match",
    "approval_version_mismatch", "approval_expired",
    "approval_already_consumed", "raw_payment_credential_presented_to_agent",
    "passport_expired",
}
ADAPTERS = ("TAP", "PAP", "AP2", "x401")
OUTCOME_STATUSES = ("success", "failure", "denied", "pending", "reversed")
# SCITT ACR alignment (draft-romo-scitt-agentic-commerce-receipts-00):
# claim names mirror seq/model/out; envelope remains RelayShield JSON,
# not CBOR/COSE, and signing remains classical unless caller injects PQ.
def _digest64(value, field):
    if value is None:
        return None
    value=str(value).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(field + " must be a sha256 hex digest")
    return value

def verify_receipt_chain(receipt, *, sequence_floor=0, previous_receipt=None):
    """Check per-stream sequence floor and hash-chain link. Returns reason or None."""
    seq=(receipt or {}).get("seq") or {}
    n=seq.get("n")
    if not isinstance(n,int) or n<1:
        return "malformed_sequence"
    if n<=int(sequence_floor or 0):
        return "stale_sequence"
    if n==1:
        return None if not seq.get("prev") else "chain_mismatch"
    if not seq.get("prev"):
        return "chain_mismatch"
    if previous_receipt is not None:
        prev_seq=(previous_receipt.get("seq") or {})
        if prev_seq.get("stream")!=seq.get("stream") or prev_seq.get("n")!=n-1:
            return "chain_mismatch"
        if seq.get("prev")!=previous_receipt.get("evidence_hash"):
            return "chain_mismatch"
    return None


def _hash(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

TOOL_BINDING_FIELDS = ("tool_id", "tool_version", "tool_manifest_hash",
                       "tool_endpoint", "tool_nonce")

def _norm_tool_value(field, value):
    if value is None:
        return None
    value = str(value).strip()
    if field == "tool_manifest_hash":
        value = value.lower()
    if field == "tool_endpoint":
        value = value.rstrip("/")
    return value or None

def tool_binding(source):
    """Normalized approved/presented tool binding, or None values."""
    source = source or {}
    return {k: _norm_tool_value(k, source.get(k))
            for k in TOOL_BINDING_FIELDS}

def approval_bound_hash(intent):
    bound = {k: intent.get(k) for k in (
        "intent_id", "passport_id", "merchant", "ceiling_cents", "currency",
        "item_class", "version", "approval_expires_at")}
    # Tool identity/version/manifest/endpoint/nonce are inside the bound
    # hash, so an approval minted for one tool build cannot be replayed
    # on a newer, different, or relocated tool.
    bound.update(tool_binding(intent))
    return _hash(bound)

def build_receipt(*, intent, merchant, amount_cents, passport_status="active",
                  passport_issuer="RelayShield native passport",
                  passport_trust_tier="native", counterparty_flags=None,
                  tool_server=None, tool_quarantined=False,
                  adapters_selected=None, device_signal=None,
                  prior_flagged_orders=0, approval_id=None, now=None,
                  psp_provider=None, payment_credential_ref=None, signer=None,
                  tool_id=None, tool_version=None, tool_manifest_hash=None,
                  tool_endpoint=None, tool_nonce=None,
                  issuer="https://relayshield.net", agent_id=None,
                  agent_instance=None, stream_id=None, sequence_n=None,
                  prev_receipt_hash=None, model_id=None, model_version=None,
                  model_manifest_hash=None, outcome_status=None,
                  outcome_result_digest=None,
                  counterparty_receipt_digests=None,
                  extra_reasons=None, check_overrides=None):
    """Build one signed receipt. intent is a dict or None.

    Decision: flagged on hard reasons, review on soft mismatch, else
    verified. Approval consumption is the caller's atomic store update;
    this function only reports consumed_at from the intent record.
    """
    now = int(time.time()) if now is None else int(now)
    reasons, checks = [], {}
    if passport_status == "active":
        checks["passport"] = "checked"
    elif passport_status in ("not_presented", "not_selected", None):
        checks["passport"] = "not_selected"
    elif passport_status in ("revoked", "expired"):
        checks["passport"] = passport_status
        reasons.append("passport_revoked" if passport_status == "revoked"
                       else "passport_expired")
    else:  # not_found / unavailable / unknown: review, never verified
        checks["passport"] = str(passport_status)
        reasons.append("passport_" + str(passport_status))
    if intent is None:
        checks["intent"] = "unknown"; reasons.append("intent_not_found")
    elif intent.get("status") != "active":
        checks["intent"] = "revoked"
        reasons.append("intent_revoked_by_passport_cascade")
    elif merchant != intent.get("merchant"):
        checks["intent"] = "mismatch"; reasons.append("merchant_mismatch")
    elif amount_cents > int(intent.get("ceiling_cents", 0)):
        checks["intent"] = "mismatch"; reasons.append("ceiling_exceeded")
    else:
        checks["intent"] = "checked"
    if counterparty_flags:
        checks["counterparty"] = "flags_found"; reasons.extend(counterparty_flags)
    else:
        checks["counterparty"] = "checked_no_flags_found"
    if tool_quarantined:
        checks["firewall"] = "quarantined"; reasons.append("tool_server_quarantined")
    else:
        checks["firewall"] = "checked" if tool_server else "not_selected"
    # AgentCore pattern 1: version-bound, one-time, expiring approval.
    approval_status = "checked"
    if intent is not None:
        if approval_id is not None and approval_id != intent.get("approval_id"):
            approval_status = "version_mismatch"
            reasons.append("approval_version_mismatch")
        elif now > int(intent.get("approval_expires_at", 0)):
            approval_status = "expired"; reasons.append("approval_expired")
        elif intent.get("approval_consumed_at"):
            approval_status = "already_consumed"
            reasons.append("approval_already_consumed")
    checks["approval"] = approval_status
    # Tool binding: fail closed. If the approval was bound to a tool, the
    # presented tool must match on every field. If a tool is presented but
    # the approval was never bound to one, that also fails closed. A
    # mismatch is review/step-up, never verified.
    approved_tool = tool_binding(intent)
    presented_tool = tool_binding({
        "tool_id": tool_id, "tool_version": tool_version,
        "tool_manifest_hash": tool_manifest_hash,
        "tool_endpoint": tool_endpoint, "tool_nonce": tool_nonce})
    binding_enforced = any(approved_tool.values()) or any(presented_tool.values())
    tool_binding_mismatch = binding_enforced and approved_tool != presented_tool
    if tool_binding_mismatch:
        checks["tool_binding"] = "mismatch"
        reasons.append("tool_binding_mismatch")
    elif binding_enforced:
        checks["tool_binding"] = "checked"
    else:
        checks["tool_binding"] = "not_selected"
    # AgentCore pattern 2: PSP credential isolation, hash prefix only.
    raw_pan = bool(payment_credential_ref and re.fullmatch(
        r"[0-9 -]{13,23}", str(payment_credential_ref).strip()))
    if raw_pan:
        checks["payment_credential_isolation"] = "raw_credential_presented"
        reasons.append("raw_payment_credential_presented_to_agent")
    elif payment_credential_ref:
        checks["payment_credential_isolation"] = "psp_reference_only"
    else:
        checks["payment_credential_isolation"] = "not_selected"
    selected = adapters_selected or {}
    for name in ADAPTERS:
        checks[name] = "checked" if selected.get(name) else "not_selected"
    if device_signal:
        digest = hashlib.sha256(str(device_signal).encode()).hexdigest()
        device = {"device_check": "checked",
                  "repeat_offender_match": prior_flagged_orders > 0,
                  "prior_flagged_orders": int(prior_flagged_orders),
                  "device_hash_prefix": digest[:12],
                  "storage": "sha256 hash only, no raw device data"}
        if prior_flagged_orders > 0:
            reasons.append("repeat_device_fingerprint_match")
    else:
        device = {"device_check": "not_selected", "repeat_offender_match": False,
                  "prior_flagged_orders": 0, "device_hash_prefix": None}
    for r in (extra_reasons or []):
        if r not in reasons:
            reasons.append(r)
    if check_overrides:
        checks.update(check_overrides)
    if any(r in FLAGGING_REASONS for r in reasons):
        decision = "flagged"
    elif reasons:
        decision = "review"
    else:
        decision = "verified"
    def _public_tool(binding):
        public = {k: binding[k] for k in TOOL_BINDING_FIELDS
                  if k != "tool_nonce"}
        public["tool_nonce_hash_prefix"] = (
            hashlib.sha256(binding["tool_nonce"].encode()).hexdigest()[:12]
            if binding["tool_nonce"] else None)
        return public
    # SCITT sequence/hash-chain validation, fail closed on malformed input.
    if sequence_n is not None:
        if not stream_id:
            raise ValueError("stream_id required with sequence_n")
        if not isinstance(sequence_n, int) or sequence_n < 1:
            raise ValueError("sequence_n must be a positive integer")
        prev_receipt_hash = _digest64(prev_receipt_hash, "prev_receipt_hash")
        if sequence_n == 1 and prev_receipt_hash:
            raise ValueError("first receipt in stream must not carry prev hash")
        if sequence_n > 1 and not prev_receipt_hash:
            raise ValueError("prev_receipt_hash required after first receipt")
    elif prev_receipt_hash:
        raise ValueError("sequence_n required with prev_receipt_hash")
    model_manifest_hash = _digest64(model_manifest_hash, "model_manifest_hash")
    outcome_result_digest = _digest64(outcome_result_digest, "outcome_result_digest")
    counterparty_digests = [_digest64(d, "counterparty_receipt_digest")
                            for d in (counterparty_receipt_digests or [])]
    if outcome_status is None:
        # Pre-settlement receipt: verified/review are not settlement success.
        outcome_status = "denied" if decision == "flagged" else "pending"
    if outcome_status not in OUTCOME_STATUSES:
        raise ValueError("outcome_status must be one of " + ",".join(OUTCOME_STATUSES))
    receipt = {
        "v": 1, "iss": issuer,
        "sub": {"id": agent_id, "inst": agent_instance},
        "seq": {"stream": stream_id, "n": sequence_n,
                "prev": prev_receipt_hash} if sequence_n is not None else None,
        "model": {"id": model_id, "ver": model_version,
                  "root": model_manifest_hash} if model_id else None,
        "out": {"status": outcome_status, "result": outcome_result_digest,
                "receipts": counterparty_digests},
        "receipt_id": "rcpt_" + uuid.uuid4().hex[:16],
        "decision": decision, "issued_at": now, "expires_at": now + 300,
        "step_up_required": bool(tool_binding_mismatch),
        "scope": {"merchant": merchant, "amount_cents": amount_cents,
                  "ceiling_cents": intent.get("ceiling_cents") if intent else None,
                  "currency": (intent or {}).get("currency", "USD"),
                  "item_class": (intent or {}).get("item_class")},
        "passport_issuer": passport_issuer,
        "passport_trust_tier": passport_trust_tier,
        "passport_status": passport_status,
        "intent_status": (intent or {}).get("status", "unknown"),
        "checks": checks, "reasons": reasons,
        "adapter_selections": {n: bool(selected.get(n)) for n in ADAPTERS},
        "device_evidence": device, "tool_server": tool_server,
        "approval": {
            "approval_id": (intent or {}).get("approval_id"),
            "version": (intent or {}).get("version"),
            "bound_hash": approval_bound_hash(intent) if intent else None,
            "expires_at": (intent or {}).get("approval_expires_at"),
            "one_time": True,
            "consumed_at": (intent or {}).get("approval_consumed_at"),
            "status": approval_status},
        "tool_binding": {
            "status": checks["tool_binding"],
            "approved": _public_tool(approved_tool),
            "presented": _public_tool(presented_tool),
            "mismatch_action": "review_step_up_never_verified"},
        "payment_credential_isolation": {
            "psp_provider": psp_provider,
            "credential_ref_hash_prefix": (
                hashlib.sha256(str(payment_credential_ref).encode()).hexdigest()[:12]
                if payment_credential_ref and not raw_pan else None),
            "agent_sees_credential": False,
            "credential_stored_by": "payment provider, not the agent"},
        "identity_caveat": IDENTITY_CAVEAT,
        "claim_limit": CLAIM_LIMIT,
    }
    receipt["evidence_hash"] = _hash(receipt)
    receipt["signature"] = signer(receipt["evidence_hash"]) if signer else None
    receipt["signature_alg"] = "KMS" if signer else "unsigned_dry_run"
    return receipt
