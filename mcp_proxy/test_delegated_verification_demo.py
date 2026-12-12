from mcp_proxy.delegated_verification_demo import Demo, seller_roi

def test_ceiling_mismatch_review():
    d = Demo(); i = d.delegate()
    r = d.verify(i.intent_id, "DemoMart", 6500)
    assert r["decision"] == "review" and "ceiling_exceeded" in r["reasons"]

def test_within_ceiling_verified():
    d = Demo(); i = d.delegate()
    r = d.verify(i.intent_id, "DemoMart", 3850)
    assert r["decision"] == "verified" and r["evidence_hash"] and r["signature_demo_hmac"]

def test_passport_revocation_cascades_intent():
    d = Demo(); i = d.delegate()
    cascaded = d.revoke_passport()
    assert cascaded == [i.intent_id]
    assert d.intents[i.intent_id].status == "revoked"

def test_settle_fails_after_revocation():
    d = Demo(); i = d.delegate(); d.revoke_passport()
    s = d.settle_check(i.intent_id, "DemoMart", 1000)
    assert s["allowed_to_proceed"] is False
    assert s["receipt"]["decision"] == "flagged"

def test_unknown_intent_not_verified():
    d = Demo()
    assert d.verify("missing", "DemoMart", 100)["decision"] != "verified"

def test_adapters_not_selected_stated():
    d = Demo(); i = d.delegate()
    r = d.verify(i.intent_id, "DemoMart", 100)
    assert r["checks"]["TAP"] == "not_selected"

def test_seller_roi_109_tier():
    roi = seller_roi()
    assert roi["tier_monthly_cents"] == 10900
    assert roi["net_illustrative_value_cents"] == roi["total_illustrative_value_cents"] - 10900
    assert "No prevention guarantee" in roi["wording"]

from mcp_proxy.delegated_verification_demo import external_passport, seller_view, REPEAT_DEVICE_HASHES
import hashlib
def test_scene3_lookalike():
    d=Demo(); i=d.delegate(); r=d.verify(i.intent_id,"DemoMartt.example",3850,counterparty="DemoMartt.example")
    assert r["decision"]=="review" and "merchant_mismatch" in r["reasons"] and r["checks"]["counterparty"]=="flags_found"
def test_scene4_quarantine():
    d=Demo(); i=d.delegate(); r=d.verify(i.intent_id,"DemoMart",3850,tool_server="mcp://demo-flagged-server.example")
    assert r["decision"]=="flagged" and r["checks"]["firewall"]=="quarantined"
def test_scene6_external_tier():
    d=Demo(); i=d.delegate(); r=d.verify(i.intent_id,"DemoMart",3850,passport=external_passport())
    assert r["decision"]=="verified" and r["passport_trust_tier"]=="external"
def test_scene8_seller_view_breakeven():
    d=Demo(); i=d.delegate(); ok=d.verify(i.intent_id,"DemoMart",3850)
    v=seller_view([ok]); assert v["orders"][0]["hold"]=="released"
    assert v["sample_break_even"]["incremental_orders_to_cover_tier"]==4
def test_device_repeat_offender_hash_only():
    sig="demo-device-signal"; REPEAT_DEVICE_HASHES[hashlib.sha256(sig.encode()).hexdigest()]=2
    d=Demo(); i=d.delegate(); r=d.verify(i.intent_id,"DemoMart",3850,device_signal=sig)
    assert r["decision"]=="flagged" and r["device_evidence"]["prior_flagged_orders"]==2
    assert sig not in str(r)

def test_approval_version_bound_old_id_rejected():
    d=Demo(); i=d.delegate(now=1000); old=i.approval_id
    d.amend_intent(i.intent_id, ceiling_cents=5000, now=1100)
    r=d.verify(i.intent_id,"DemoMart",3850,approval_id=old,now=1200)
    assert r["decision"]=="flagged" and "approval_version_mismatch" in r["reasons"]
    assert r["approval"]["version"]==2 and r["approval"]["bound_hash"]
def test_approval_expires():
    d=Demo(); i=d.delegate(ttl_seconds=900,now=1000)
    r=d.verify(i.intent_id,"DemoMart",3850,approval_id=i.approval_id,now=1901)
    assert "approval_expired" in r["reasons"] and r["decision"]=="flagged"
def test_approval_one_time_settle_consumes():
    d=Demo(); i=d.delegate(now=1000)
    s1=d.settle_check(i.intent_id,"DemoMart",3850,approval_id=i.approval_id,now=1100)
    assert s1["allowed_to_proceed"] is True and s1["receipt"]["approval"]["consumed_at"]==1100
    s2=d.settle_check(i.intent_id,"DemoMart",3850,approval_id=i.approval_id,now=1200)
    assert s2["allowed_to_proceed"] is False and "approval_already_consumed" in s2["receipt"]["reasons"]
def test_psp_credential_isolation_ref_hash_only():
    d=Demo(); i=d.delegate(now=1000)
    r=d.verify(i.intent_id,"DemoMart",3850,now=1100,psp_provider="Stripe",payment_credential_ref="pm_demo_ref_123")
    assert r["decision"]=="verified"
    iso=r["payment_credential_isolation"]
    assert iso["agent_sees_credential"] is False and iso["credential_ref_hash_prefix"]
    assert "pm_demo_ref_123" not in str(r)
def test_raw_card_credential_flagged_not_stored():
    d=Demo(); i=d.delegate(now=1000)
    r=d.verify(i.intent_id,"DemoMart",3850,now=1100,payment_credential_ref="4242 4242 4242 4242")
    assert r["decision"]=="flagged" and "raw_payment_credential_presented_to_agent" in r["reasons"]
    assert "4242" not in str(r)
def test_identity_caveat_explicit():
    d=Demo(); i=d.delegate(now=1000); r=d.verify(i.intent_id,"DemoMart",3850,now=1100)
    assert "not who the person is" in r["identity_caveat"]
    assert "does not authenticate the buyer" in r["identity_caveat"]
