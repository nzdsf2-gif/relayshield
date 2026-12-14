"""Delegated-verification production receipt wiring.

Pure logic plus injected stores/signers/screens. No boto3 import here:
relayshield_api.py glue supplies DynamoDB tables, a low-level transact
callable, KMS sign/verify callables, passport status, counterparty and
firewall screens, and the tenant-scoped intent binder.

Approval model (resolves the intent-schema blocker without a new mint
endpoint or price): a delegation approval rides the existing intent-bind
rails. The caller adds params["delegation_approval"] at bind time; after
the signed binding is registered, the approval (merchant, ceiling,
item_class, version, tool binding) is KMS-signed and stored as a sidecar
on the binding item. Intent-binding metadata is NOT inside the signed
binding record, so the sidecar carries its own signature and is verified
before every receipt. Approval expiry is the binding expiry; approval_id
is the binding_id; consumption is the binding's atomic consumed flag.

Receipt storage is hash-only: evidence/bound/request hashes, decision,
reasons, sequence, signature. No merchant, amount, tool endpoint, raw
nonce, PAN, or device signal is persisted. Idempotent replay therefore
returns the stored summary, not the full receipt; clients keep receipts.
"""
import hashlib, json, re, time
from decimal import Decimal, InvalidOperation

from relayshield_receipt_core import build_receipt, approval_bound_hash, tool_binding

RECEIPTS_TABLE_ENV = "RELAYSHIELD_DELEGATION_RECEIPTS_TABLE"
KMS_KEY_ENV = "RELAYSHIELD_DELEGATION_RECEIPT_KMS_KEY_ID"
DEFAULT_RECEIPTS_TABLE = "relayshield_delegation_receipts"
RETENTION_MONTHS = 13
IDEMPOTENCY_TTL_SECONDS = 7 * 86400


def _canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _hash(obj):
    return hashlib.sha256(_canon(obj)).hexdigest()


def retention_until(issued_at, months=RETENTION_MONTHS):
    """Epoch seconds 13 calendar months after issued_at (UTC, day clamped)."""
    import calendar, datetime
    dt = datetime.datetime.fromtimestamp(int(issued_at), datetime.timezone.utc)
    total = (dt.year * 12 + dt.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return int(dt.replace(year=year, month=month, day=day).timestamp())


def validate_delegation_approval(raw, *, amount_minor=None):
    """Validate bind-time delegation_approval. Returns (clean, error)."""
    if raw is None:
        return None, None
    if not isinstance(raw, dict):
        return None, "delegation_approval must be an object"
    clean = {}
    for k in ("merchant", "item_class"):
        if raw.get(k) is not None:
            v = str(raw[k]).strip()
            if not v or len(v) > 200:
                return None, "delegation_approval.%s invalid" % k
            clean[k] = v
    if raw.get("ceiling_cents") is not None:
        try:
            ceiling = int(raw["ceiling_cents"])
        except (TypeError, ValueError):
            return None, "delegation_approval.ceiling_cents must be an integer"
        if ceiling <= 0:
            return None, "delegation_approval.ceiling_cents must be positive"
        if amount_minor is not None and ceiling < int(amount_minor):
            return None, ("delegation_approval.ceiling_cents is below the "
                          "bound amount; approval could never verify")
        clean["ceiling_cents"] = ceiling
    version = raw.get("version", 1)
    if not isinstance(version, int) or version < 1:
        return None, "delegation_approval.version must be a positive integer"
    clean["version"] = version
    tool = tool_binding(raw)
    if any(tool.values()):
        missing = [k for k, v in tool.items() if not v]
        if missing:
            return None, ("delegation_approval tool binding is all-or-none; "
                          "missing " + ",".join(missing))
        if not re.fullmatch(r"[0-9a-f]{64}", tool["tool_manifest_hash"]):
            return None, "delegation_approval.tool_manifest_hash must be sha256 hex"
        if len(tool["tool_nonce"]) < 16:
            return None, "delegation_approval.tool_nonce must be at least 16 characters"
        clean.update(tool)
    if raw.get("passport_id"):
        clean["passport_id"] = str(raw["passport_id"]).strip()
    return clean, None


def approval_document(*, binding_record, tenant_id, approval, passport_id=""):
    """Canonical approval signed at mint and re-verified at receipt time."""
    amount_minor = int(binding_record.get("amount_minor") or 0)
    tolerance = int(binding_record.get("amount_tolerance_minor") or 0)
    doc = {
        "v": 1,
        "approval_id": binding_record.get("binding_id"),
        "intent_id": binding_record.get("binding_id"),
        "tenant_hash": hashlib.sha256(str(tenant_id).encode()).hexdigest(),
        "passport_id": approval.get("passport_id") or passport_id or "",
        "merchant": approval.get("merchant") or binding_record.get("counterparty"),
        "counterparty": binding_record.get("counterparty"),
        "payer_canonical": binding_record.get("payer_canonical"),
        "ceiling_cents": int(approval.get("ceiling_cents")
                             or (amount_minor + tolerance)),
        "currency": (binding_record.get("currency") or "USD").upper(),
        "item_class": approval.get("item_class") or ",".join(
            sorted(set((binding_record.get("artifact_kinds") or {}).values()))),
        "version": int(approval.get("version") or 1),
        "approval_expires_at": int(binding_record.get("expires_at") or 0),
        "status": "active",
    }
    doc.update(tool_binding(approval))
    doc["bound_hash"] = approval_bound_hash(doc)
    return doc


def mint_approval_sidecar(*, bindings_table, binding_record, tenant_id,
                          approval, passport_id, sign):
    """Sign and conditionally store the approval on the binding item.

    sign(bytes) -> base64 signature string. Raises on store failure; the
    caller reports the binding_id, and receipts fail closed (review,
    approval_not_minted) until an approval exists.
    """
    doc = approval_document(binding_record=binding_record, tenant_id=tenant_id,
                            approval=approval, passport_id=passport_id)
    message = _canon(doc)
    if len(message) > 4096:
        raise ValueError("approval document exceeds KMS RAW signing limit")
    stored = dict(doc)
    stored["signature"] = sign(message)
    stored["signature_alg"] = "ECDSA_SHA_384"
    bindings_table.update_item(
        Key={"binding_id": doc["approval_id"]},
        UpdateExpression=("SET delegation_approval = :a, "
                          "delegation_approval_hash = :h"),
        ConditionExpression=("tenant_id = :t AND "
                             "attribute_not_exists(delegation_approval)"),
        ExpressionAttributeValues={
            ":a": json.dumps(stored, sort_keys=True),
            ":h": _hash(doc), ":t": tenant_id})
    return {"approval_id": doc["approval_id"], "bound_hash": doc["bound_hash"],
            "merchant": doc["merchant"], "ceiling_cents": doc["ceiling_cents"],
            "currency": doc["currency"], "item_class": doc["item_class"],
            "version": doc["version"],
            "approval_expires_at": doc["approval_expires_at"],
            "tool_binding": {k: doc.get(k) for k in
                             ("tool_id", "tool_version", "tool_manifest_hash",
                              "tool_endpoint")}}


def _load_approval(item, tenant_id, verify):
    """Return (doc_or_None, reason_or_None). verify(bytes, sig_b64)->bool."""
    raw = (item or {}).get("delegation_approval")
    if not raw:
        return None, "approval_not_minted"
    try:
        doc = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except Exception:
        return None, "approval_malformed"
    sig = doc.pop("signature", "")
    doc.pop("signature_alg", None)
    if doc.get("tenant_hash") != hashlib.sha256(
            str(tenant_id).encode()).hexdigest():
        return None, "approval_tenant_mismatch"
    if doc.get("bound_hash") != approval_bound_hash(doc):
        return None, "approval_bound_hash_mismatch"
    try:
        if not sig or not verify(_canon(doc), sig):
            return None, "approval_signature_invalid"
    except Exception:
        return None, "approval_signature_invalid"
    return doc, None


def _amount_cents(params):
    if params.get("amount_cents") is not None:
        try:
            v = int(params["amount_cents"])
        except (TypeError, ValueError):
            return None
        return v if v > 0 else None
    if params.get("amount") is not None:
        try:
            return int((Decimal(str(params["amount"])) * 100).to_integral_value())
        except (InvalidOperation, ValueError):
            return None
    return None


def _typed(value):
    if isinstance(value, bool):
        return {"BOOL": value}
    if isinstance(value, int):
        return {"N": str(value)}
    if isinstance(value, list):
        return {"L": [_typed(v) for v in value]}
    return {"S": str(value)}


def _put(table, item, condition="attribute_not_exists(receipt_id)"):
    return {"Put": {"TableName": table,
                    "Item": {k: _typed(v) for k, v in item.items()
                             if v is not None},
                    "ConditionExpression": condition}}


class ReceiptError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def issue_receipt(params, *, tenant_id, deps, now=None):
    """Issue one receipt. Returns (status, data_dict).

    deps keys: bindings_table, receipts_table (resource Table objects),
    receipts_table_name, bindings_table_name, transact(items)->None
    (raises with .response CancellationReasons on condition failure),
    get_binding(binding_id)->Binding|None, verify_approval(bytes,sig),
    sign_receipt(evidence_hash)->signature value,
    passport_status(passport_id)->str, screen_counterparty(value)->
    (flags list, unavailable bool), screen_tool(endpoint, tool_id)->
    (flagged bool, unavailable bool), canonicalize(value)->str.
    """
    params = params or {}
    now = int(time.time()) if now is None else int(now)
    binding_id = str(params.get("binding_id") or params.get("approval_id")
                     or "").strip()
    merchant = str(params.get("merchant") or "").strip()
    amount_cents = _amount_cents(params)
    idem_key = str(params.get("idempotency_key") or "").strip()
    if not binding_id:
        raise ReceiptError("binding_id (approval_id) is required")
    if not merchant:
        raise ReceiptError("merchant is required")
    if amount_cents is None:
        raise ReceiptError("amount_cents (positive integer) or amount is required")
    if not idem_key or len(idem_key) > 200:
        raise ReceiptError("idempotency_key is required (max 200 chars); "
                           "retries with the same key replay, never double-consume")
    outcome = (params.get("out") or {}).get("status") if isinstance(
        params.get("out"), dict) else params.get("outcome_status")
    if outcome in ("success", "reversed"):
        raise ReceiptError("pre-settlement receipt cannot assert outcome "
                           "success/reversed; outcome is pending until settlement")
    request_hash = _hash({k: params.get(k) for k in (
        "binding_id", "approval_id", "merchant", "amount_cents", "amount",
        "currency", "payer", "counterparty", "tool_id", "tool_version",
        "tool_manifest_hash", "tool_endpoint", "tool_nonce", "stream_id",
        "model", "passport_id")})
    tenant_hash = hashlib.sha256(str(tenant_id).encode()).hexdigest()
    idem_id = "idem#" + hashlib.sha256(
        (tenant_hash + "|" + idem_key).encode()).hexdigest()
    receipts = deps["receipts_table"]
    prior = receipts.get_item(Key={"receipt_id": idem_id},
                              ConsistentRead=True).get("Item")
    if prior:
        if prior.get("request_hash") != request_hash:
            raise ReceiptError("idempotency_key already used for a different "
                               "request", 409)
        return 200, {"idempotent_replay": True,
                     "receipt_id": prior.get("receipt_id_ref"),
                     "decision": prior.get("decision"),
                     "evidence_hash": prior.get("evidence_hash"),
                     "seq": {"stream": prior.get("stream_id"),
                             "n": int(prior.get("seq_n") or 0)},
                     "note": "Hash-only retention: full receipt is held by "
                             "the client, not stored server-side."}

    item = deps["bindings_table"].get_item(
        Key={"binding_id": binding_id}, ConsistentRead=True).get("Item")
    if not item or item.get("tenant_id") != tenant_id:
        raise ReceiptError("binding not found for this tenant", 404)
    binding = deps["get_binding"](binding_id)
    if binding is None:
        raise ReceiptError("binding not found for this tenant", 404)
    try:
        sig_ok = binding.signature_valid()
    except Exception:
        sig_ok = False
    if not sig_ok:
        raise ReceiptError("intent binding signature does not verify; "
                           "no receipt issued", 422)
    record = binding.record or {}
    approval, approval_reason = _load_approval(
        item, tenant_id, deps["verify_approval"])
    if approval is None:
        # Fail closed with a signed review receipt, mapped from the binding.
        approval = approval_document(binding_record=record, tenant_id=tenant_id,
                                     approval={},
                                     passport_id=item.get("passport_id") or "")
    intent = dict(approval)
    intent["status"] = "active"
    intent["approval_consumed_at"] = int(item.get("consumed_at") or 0) \
        if item.get("consumed") else 0

    extra, overrides = [], {}
    if approval_reason:
        extra.append(approval_reason)
        overrides["approval"] = "not_minted" if approval_reason == \
            "approval_not_minted" else "invalid"
    currency = str(params.get("currency") or approval["currency"]).upper()
    if currency != approval["currency"]:
        extra.append("currency_mismatch")
    payer = str(params.get("payer") or "")
    if payer and deps["canonicalize"](payer) != record.get("payer_canonical"):
        extra.append("payer_mismatch")
    counterparty = str(params.get("counterparty")
                       or record.get("counterparty") or "")
    if counterparty and deps["canonicalize"](counterparty) != \
            record.get("counterparty_canonical"):
        extra.append("counterparty_mismatch")

    passport_id = approval.get("passport_id") or item.get("passport_id") or ""
    presented_passport = str(params.get("passport_id") or "")
    if passport_id and presented_passport and presented_passport != passport_id:
        extra.append("passport_mismatch")
        passport_status = "unavailable"
    elif passport_id:
        try:
            passport_status = deps["passport_status"](passport_id)
        except Exception:
            passport_status = "unavailable"
    else:
        passport_status = "not_presented"

    try:
        cp_flags, cp_unavailable = deps["screen_counterparty"](
            record.get("counterparty") or counterparty)
    except Exception:
        cp_flags, cp_unavailable = [], True
    if cp_unavailable:
        extra.append("counterparty_screen_unavailable")
        overrides["counterparty"] = "unavailable"

    tool_presented = any(params.get(k) for k in (
        "tool_id", "tool_version", "tool_manifest_hash", "tool_endpoint"))
    tool_quarantined = False
    if tool_presented:
        try:
            tool_quarantined, fw_unavailable = deps["screen_tool"](
                str(params.get("tool_endpoint") or ""),
                str(params.get("tool_id") or ""))
        except Exception:
            fw_unavailable = True
        if fw_unavailable and not tool_quarantined:
            extra.append("firewall_screen_unavailable")
            overrides["firewall"] = "unavailable"

    stream_raw = str(params.get("stream_id") or "default")
    stream_id = hashlib.sha256(
        (tenant_hash + "|" + stream_raw).encode()).hexdigest()[:32]
    head_id = "stream#" + stream_id
    model = params.get("model") or {}

    for _attempt in range(4):
        head = receipts.get_item(Key={"receipt_id": head_id},
                                 ConsistentRead=True).get("Item") or {}
        prev_n = int(head.get("seq_n") or 0)
        prev_hash = head.get("evidence_hash") if prev_n else None
        receipt = build_receipt(
            intent=intent, merchant=merchant, amount_cents=amount_cents,
            passport_status=passport_status,
            counterparty_flags=list(cp_flags or []),
            tool_server=params.get("tool_id"),
            tool_quarantined=tool_quarantined,
            approval_id=binding_id, now=now,
            psp_provider=params.get("psp_provider"),
            payment_credential_ref=params.get("payment_credential_ref"),
            signer=deps["sign_receipt"],
            tool_id=params.get("tool_id"),
            tool_version=params.get("tool_version"),
            tool_manifest_hash=params.get("tool_manifest_hash"),
            tool_endpoint=params.get("tool_endpoint"),
            tool_nonce=params.get("tool_nonce"),
            agent_id=params.get("agent_id") or payer or None,
            agent_instance=params.get("agent_instance"),
            stream_id=stream_id, sequence_n=prev_n + 1,
            prev_receipt_hash=prev_hash,
            model_id=model.get("id") or params.get("model_id"),
            model_version=model.get("ver") or params.get("model_version"),
            model_manifest_hash=model.get("root")
            or params.get("model_manifest_hash"),
            extra_reasons=extra, check_overrides=overrides)
        # Evidence is signed before the atomic consume; consumption is
        # proven by the transact condition and the stored hash-only row,
        # not by mutating the signed receipt after signing.
        stored = {
            "receipt_id": receipt["receipt_id"],
            "approval_id": binding_id,
            "tenant_hash": tenant_hash,
            "stream_id": stream_id,
            "seq_n": prev_n + 1,
            "prev_hash": prev_hash,
            "evidence_hash": receipt["evidence_hash"],
            "bound_hash": approval["bound_hash"],
            "decision": receipt["decision"],
            "reasons": receipt["reasons"],
            "signature": json.dumps(receipt["signature"], sort_keys=True)
            if not isinstance(receipt["signature"], str)
            else receipt["signature"],
            "request_hash": request_hash,
            "issued_at": now,
            "retention_until": retention_until(now),
        }
        idem_item = {
            "receipt_id": idem_id, "receipt_id_ref": receipt["receipt_id"],
            "approval_id": binding_id, "tenant_hash": tenant_hash,
            "stream_id": stream_id, "seq_n": prev_n + 1,
            "evidence_hash": receipt["evidence_hash"],
            "decision": receipt["decision"], "request_hash": request_hash,
            "issued_at": now,
            "retention_until": now + IDEMPOTENCY_TTL_SECONDS,
        }
        head_item = {"receipt_id": head_id, "stream_id": stream_id,
                     "seq_n": prev_n + 1,
                     "evidence_hash": receipt["evidence_hash"],
                     "updated_at": now}
        items = []
        if receipt["decision"] == "verified":
            items.append({"Update": {
                "TableName": deps["bindings_table_name"],
                "Key": {"binding_id": {"S": binding_id}},
                "UpdateExpression": "SET #c = :true, consumed_at = :now",
                "ConditionExpression": (
                    "tenant_id = :t AND attribute_exists(binding_id) AND "
                    "(attribute_not_exists(#c) OR #c = :false)"),
                "ExpressionAttributeNames": {"#c": "consumed"},
                "ExpressionAttributeValues": {
                    ":true": {"BOOL": True}, ":false": {"BOOL": False},
                    ":now": {"N": str(now)}, ":t": {"S": tenant_id}}}})
        head_put = _put(deps["receipts_table_name"], head_item,
                        "attribute_not_exists(receipt_id)" if prev_n == 0
                        else "seq_n = :prev")
        if prev_n:
            head_put["Put"]["ExpressionAttributeValues"] = {
                ":prev": {"N": str(prev_n)}}
        items += [head_put,
                  _put(deps["receipts_table_name"], stored),
                  _put(deps["receipts_table_name"], idem_item)]
        try:
            deps["transact"](items)
        except Exception as exc:
            code = ""
            try:
                code = exc.response.get("Error", {}).get("Code", "")
            except Exception:
                pass
            if code != "TransactionCanceledException":
                raise
            # Lost a race: idempotent replay, already-consumed, or seq.
            prior = receipts.get_item(Key={"receipt_id": idem_id},
                                      ConsistentRead=True).get("Item")
            if prior and prior.get("request_hash") == request_hash:
                return 200, {"idempotent_replay": True,
                             "receipt_id": prior.get("receipt_id_ref"),
                             "decision": prior.get("decision"),
                             "evidence_hash": prior.get("evidence_hash")}
            fresh = deps["bindings_table"].get_item(
                Key={"binding_id": binding_id},
                ConsistentRead=True).get("Item") or {}
            if fresh.get("consumed") and not intent["approval_consumed_at"]:
                intent["approval_consumed_at"] = int(
                    fresh.get("consumed_at") or now)
                continue  # rebuilds as flagged already_consumed, no consume
            continue  # sequence race: re-read head and rebuild
        return 201, {"receipt": receipt,
                     "retention": "hash-only server record, 13 months",
                     "claim": "SCITT-aligned fields only, not SCITT compliant; "
                              "classical P-384 signature, no PQ claim"}
    raise ReceiptError("receipt issuance lost repeated atomic races; retry "
                       "with the same idempotency_key", 409)
