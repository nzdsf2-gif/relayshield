"""Tests for shop_context_for_arguments (re-derived Step 4 helper).

ETSY-STEP4-REDERIVED-2026-12-02: copied into mcp_proxy/ by the
re-derived Step 4 patcher; run with python3 -m unittest
test_etsy_step4_rederived -v from inside mcp_proxy/.

Covers the one-call shop-context resolution the proxy passes as
context= at each audit.record call site. No network, no DynamoDB:
the token record is injected via token_record_fn and the Etsy client
is monkeypatched with a fake. Zero em dashes in this file.
"""

import unittest

try:
    from . import etsy_shop_context as esc
except ImportError:
    import etsy_shop_context as esc


class _FakeClient:
    """Stand-in for EtsyShopContextClient. Records its inputs and
    returns a canned context (or raises, when told to)."""

    last = None

    def __init__(self, access_token, keystring):
        self.access_token = access_token
        self.keystring = keystring
        _FakeClient.last = self
        self.raise_on_fetch = False

    def fetch_shop_context(self, shop_id, listing_id=None, receipt_id=None,
                           shop_name=None):
        if self.raise_on_fetch:
            raise RuntimeError("etsy down")
        return {
            "shop_id": shop_id,
            "shop_name": shop_name,
            "listing_id": listing_id,
            "listing_title": "Fake Listing Title",
            "receipt_id": receipt_id,
        }


class ShopContextForArgumentsTest(unittest.TestCase):
    def setUp(self):
        self._real_client = esc.EtsyShopContextClient
        esc.EtsyShopContextClient = _FakeClient
        _FakeClient.last = None

    def tearDown(self):
        esc.EtsyShopContextClient = self._real_client

    def test_no_shop_ref_returns_none(self):
        self.assertIsNone(
            esc.shop_context_for_arguments({"tool": "x", "amount": 5}))
        self.assertIsNone(esc.shop_context_for_arguments({}))
        self.assertIsNone(esc.shop_context_for_arguments(None))

    def test_nested_shop_ref_is_found(self):
        record = {"access_token": "tok-1", "shop_name": "Shop",
                  "tenant_id": "tnt-1"}
        ctx = esc.shop_context_for_arguments(
            {"purchase": {"shop_id": "123", "listing_id": "456",
                          "receipt_id": "789"}},
            token_record_fn=lambda shop_id: record)
        self.assertEqual(ctx["shop_id"], "123")
        self.assertEqual(ctx["listing_id"], "456")
        self.assertEqual(ctx["receipt_id"], "789")
        self.assertEqual(ctx["listing_title"], "Fake Listing Title")
        self.assertEqual(ctx["shop_name"], "Shop")

    def test_missing_token_record_returns_none(self):
        self.assertIsNone(
            esc.shop_context_for_arguments({"shop_id": "123"},
                                           token_record_fn=lambda s: None))

    def test_token_record_without_access_token_returns_none(self):
        record = {"shop_name": "Shop", "tenant_id": "tnt-1"}
        self.assertIsNone(
            esc.shop_context_for_arguments({"shop_id": "123"},
                                           token_record_fn=lambda s: record))

    def test_token_record_fn_error_returns_none(self):
        def _boom(shop_id):
            raise RuntimeError("dynamodb down")
        self.assertIsNone(
            esc.shop_context_for_arguments({"shop_id": "123"},
                                           token_record_fn=_boom))

    def test_etsy_fetch_error_returns_none(self):
        record = {"access_token": "tok-1", "shop_name": "Shop"}
        real_fetch = _FakeClient.fetch_shop_context

        def _failing(self, shop_id, listing_id=None, receipt_id=None,
                     shop_name=None):
            raise RuntimeError("etsy down")
        _FakeClient.fetch_shop_context = _failing
        try:
            self.assertIsNone(
                esc.shop_context_for_arguments(
                    {"shop_id": "123"},
                    token_record_fn=lambda s: record))
        finally:
            _FakeClient.fetch_shop_context = real_fetch

    def test_keystring_defaults_to_env(self):
        import os
        os.environ["ETSY_CLIENT_ID"] = "key-abc"
        record = {"access_token": "tok-1", "shop_name": "Shop"}
        try:
            esc.shop_context_for_arguments(
                {"shop_id": "123"}, token_record_fn=lambda s: record)
            self.assertEqual(_FakeClient.last.keystring, "key-abc")
        finally:
            del os.environ["ETSY_CLIENT_ID"]

    def test_explicit_keystring_overrides_env(self):
        record = {"access_token": "tok-1", "shop_name": "Shop"}
        esc.shop_context_for_arguments(
            {"shop_id": "123"}, keystring="key-xyz",
            token_record_fn=lambda s: record)
        self.assertEqual(_FakeClient.last.keystring, "key-xyz")


if __name__ == "__main__":
    unittest.main()
