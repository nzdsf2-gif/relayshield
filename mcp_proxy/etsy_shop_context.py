"""Etsy Step 4: shop context fetch for the RelayShield purchase-check hook.

When the hook screens a purchase, it attaches the shop context to the
screened call: the shop id, the listing id and title, and the receipt
reference, so the Audit Trail entry shows what was bought, from which
shop, and which listing it was.

Etsy API endpoints (verified against the Etsy Open API v3 reference,
2026-11-29; see INTEGRATION.md for sources):
  - GET /v3/application/listings/{listing_id} (getListing): one listing
    by id. Returns listing_id, title, shop_id. Public for an active
    listing (API key alone is enough); a token with listings_r is
    needed for a non-public listing. Scope: listings_r.
  - GET /v3/application/shops/{shop_id}/receipts/{receipt_id}
    (getShopReceipt): one receipt by id. Returns receipt_id, the
    transactions (line items) with listing_id per item, and totals.
    Scope: transactions_r.
  - GET /v3/application/shops/{shop_id}/receipts (getShopReceipts):
    list a shop's receipts, filterable by was_paid and date range.
    Used only as a fallback when no receipt id is known.
  Every request carries BOTH headers: Authorization: Bearer
  <access_token> AND x-api-key: <keystring> (the app keystring alone
  for the x-api-key header; the Etsy OAuth module uses
  client_id + ":" + client_secret, and both forms are accepted for
  these endpoints). Omitting either header returns 401.

The app holds exactly four read-only scopes: shops_r, listings_r,
transactions_r, email_r. buyer_email is NOT requested (it needs a
separate Etsy approval), so this module NEVER reads buyer name, buyer
email, or buyer address from a receipt. The context dict carries only
shop id, shop name, listing id, listing title, and receipt id. A
buyer reference is hashed (SHA-256) if one is ever needed; it is not
stored here.

Fail behaviour: every fetch is best effort. Any failure (no listing
id, no receipt id, HTTP error, timeout, bad JSON, missing token) means
the shop context is unavailable, and the caller gets a shop-only
context (shop id and shop name) or None. The hook still screens the
purchase. This module never raises for an Etsy API failure and never
blocks a purchase.

Zero em dashes in this file.
"""

import hashlib
import json
import logging
import os
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

ETSY_API_BASE = "https://api.etsy.com/v3/application"

_DEFAULT_TIMEOUT_SECONDS = 10

# Keys the purchase tool-call arguments may carry for the shop, the
# listing, and the receipt. The Step 6 hook extracts the mandate, the
# payee, and the amount; this extends the same walk to the Etsy refs.
_SHOP_KEYS = ("shop_id", "shopid", "shop")
_LISTING_KEYS = ("listing_id", "listingid", "listing")
_RECEIPT_KEYS = ("receipt_id", "receiptid", "receipt", "order_id", "orderid")


def hash_buyer_id(buyer_id):
    """SHA-256 hex of a buyer identifier. Use for any buyer reference
    that must be recorded; never store a raw buyer id, name, or email.
    Returns "" for a missing id."""
    if buyer_id is None:
        return ""
    return hashlib.sha256(str(buyer_id).encode("utf-8")).hexdigest()


def extract_purchase_refs(arguments):
    """Pull the Etsy shop, listing, and receipt ids out of a purchase
    tool-call's arguments, wherever they are nested. Returns a dict
    with shop_id, listing_id, and receipt_id (each a string or None).
    Never raises; returns all-None on bad input."""
    found = {"shop_id": None, "listing_id": None, "receipt_id": None}
    if not isinstance(arguments, dict):
        return found

    def _walk(node, depth=0):
        if depth > 6 or not isinstance(node, dict):
            return
        for key, value in node.items():
            if not isinstance(key, str):
                continue
            low = key.lower()
            if found["shop_id"] is None and low in _SHOP_KEYS:
                if isinstance(value, (str, int)):
                    found["shop_id"] = str(value)
            elif found["listing_id"] is None and low in _LISTING_KEYS:
                if isinstance(value, (str, int)):
                    found["listing_id"] = str(value)
            elif found["receipt_id"] is None and low in _RECEIPT_KEYS:
                if isinstance(value, (str, int)):
                    found["receipt_id"] = str(value)
            if isinstance(value, dict):
                _walk(value, depth + 1)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        _walk(item, depth + 1)

    _walk(arguments)
    return found


def _get_json(url, access_token, keystring, timeout, http_get=None):
    """GET a URL from the Etsy API. Returns the parsed JSON dict, or
    None on any failure (HTTP error, timeout, bad JSON). Never raises."""
    headers = {
        "Authorization": "Bearer " + access_token,
        "x-api-key": keystring,
        "Accept": "application/json",
    }
    if http_get is not None:
        try:
            return http_get(url, headers, timeout)
        except Exception as exc:
            log.info("Etsy API fetch failed for %s: %s", url, type(exc).__name__)
            return None
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        log.info("Etsy API fetch failed for %s: HTTP %s", url, exc.code)
        return None
    except Exception as exc:
        log.info("Etsy API fetch failed for %s: %s", url, type(exc).__name__)
        return None


class EtsyShopContextClient:
    """Reads listing and receipt context from the Etsy Open API v3 for
    one shop, using the shop's stored OAuth access token.

    access_token: the shop's Etsy OAuth access token (from
        relayshield_etsy_tokens, via getValidAccessToken or the stored
        record). The caller refreshes it; this client never refreshes.
    keystring: the app keystring for the x-api-key header
        (client_id + ":" + client_secret, the same form the Etsy OAuth
        module uses).
    http_get: optional injectable (url, headers, timeout) -> dict, for
        tests. When None, urllib is used.
    """

    def __init__(self, access_token, keystring, base_url=None,
                 timeout=_DEFAULT_TIMEOUT_SECONDS, http_get=None):
        self.access_token = access_token or ""
        self.keystring = keystring or ""
        self.base_url = (base_url or ETSY_API_BASE).rstrip("/")
        self.timeout = timeout
        self._http_get = http_get

    def _get(self, path):
        if not self.access_token or not self.keystring:
            return None
        return _get_json(self.base_url + path, self.access_token,
                         self.keystring, self.timeout,
                         http_get=self._http_get)

    def get_listing(self, listing_id):
        """Fetch one listing. Returns {listing_id, title, shop_id} or
        None when the listing cannot be read. Never raises."""
        if not listing_id:
            return None
        data = self._get("/listings/%s" % str(listing_id))
        if not isinstance(data, dict):
            return None
        if not data.get("listing_id"):
            return None
        return {
            "listing_id": str(data["listing_id"]),
            "title": data.get("title") or None,
            "shop_id": str(data["shop_id"]) if data.get("shop_id") else None,
        }

    def get_receipt(self, shop_id, receipt_id):
        """Fetch one receipt. Returns {receipt_id, listing_ids} where
        listing_ids are the listing ids on the receipt's transactions,
        or None when the receipt cannot be read. Never raises. Buyer
        fields in the response are ignored; only the receipt id and
        the transaction listing ids are kept."""
        if not shop_id or not receipt_id:
            return None
        data = self._get("/shops/%s/receipts/%s"
                         % (str(shop_id), str(receipt_id)))
        if not isinstance(data, dict):
            return None
        if not data.get("receipt_id"):
            return None
        listing_ids = []
        transactions = data.get("transactions")
        if isinstance(transactions, list):
            for txn in transactions:
                if isinstance(txn, dict) and txn.get("listing_id"):
                    listing_ids.append(str(txn["listing_id"]))
        return {
            "receipt_id": str(data["receipt_id"]),
            "listing_ids": listing_ids,
        }

    def fetch_shop_context(self, shop_id, listing_id=None, receipt_id=None,
                           shop_name=None):
        """Build the shop context dict for a screened purchase.

        Returns {shop_id, shop_name, listing_id, listing_title,
        receipt_id}. listing_title comes from the Etsy listing fetch;
        receipt_id is echoed when one was supplied and the receipt
        read succeeds. When the Etsy fetch fails, the listing and
        receipt fields are None but the shop id and name are still
        returned. Returns None only when shop_id is missing. Never
        raises.
        """
        if not shop_id:
            return None
        context = {
            "shop_id": str(shop_id),
            "shop_name": shop_name or None,
            "listing_id": str(listing_id) if listing_id else None,
            "listing_title": None,
            "receipt_id": str(receipt_id) if receipt_id else None,
        }
        if listing_id:
            listing = self.get_listing(listing_id)
            if listing is not None:
                context["listing_id"] = listing["listing_id"]
                context["listing_title"] = listing["title"]
                if listing.get("shop_id"):
                    context["shop_id"] = listing["shop_id"]
            else:
                # Listing unreadable: keep the supplied id, no title.
                # The purchase is still screened; context is partial.
                log.info("Etsy listing %s unreadable; shop context partial",
                         listing_id)
        if receipt_id:
            receipt = self.get_receipt(shop_id, receipt_id)
            if receipt is not None:
                context["receipt_id"] = receipt["receipt_id"]
                # Prefer the receipt's first listing when the purchase
                # did not name one.
                if not context["listing_id"] and receipt["listing_ids"]:
                    context["listing_id"] = receipt["listing_ids"][0]
                    listing = self.get_listing(context["listing_id"])
                    if listing is not None:
                        context["listing_title"] = listing["title"]
            else:
                log.info("Etsy receipt %s unreadable; shop context partial",
                         receipt_id)
        return context


def format_shop_context_line(context):
    """One human-readable line for the Audit Trail reasons, from a
    shop context dict. Omits missing parts. Returns "" when there is
    no context."""
    if not isinstance(context, dict):
        return ""
    parts = []
    shop = context.get("shop_id")
    if shop:
        name = context.get("shop_name")
        parts.append("Etsy shop %s%s" % (shop, (" (%s)" % name) if name else ""))
    listing = context.get("listing_id")
    if listing:
        title = context.get("listing_title")
        parts.append("listing %s%s" % (listing, (" '%s'" % title) if title else ""))
    receipt = context.get("receipt_id")
    if receipt:
        parts.append("receipt %s" % receipt)
    return ", ".join(parts)


# ETSY-STEP4-REDERIVED-2026-12-02: one-call shop-context resolution
# for the re-derived Step 4 (no Step 6 hook). The proxy passes
# context=shop_context_for_arguments(arguments) at each audit.record
# call site in _handle_tools_call. Best effort; never raises, never
# blocks a call. Returns the shop context dict {shop_id, shop_name,
# listing_id, listing_title, receipt_id} or None.
def shop_context_for_arguments(arguments, keystring=None,
                               token_record_fn=None):
    """Resolve the Etsy shop context for a tool-call's arguments.

    Extracts the shop/listing/receipt refs from the arguments, reads
    the shop's token record (access token and shop name), and fetches
    the listing title and receipt from the Etsy API. Returns None
    when there is no shop ref, no token record, or no access token.
    token_record_fn defaults to get_etsy_token_record (lazy import,
    so this module stays importable without the token store); pass an
    explicit function to override (tests do). keystring defaults to
    ETSY_CLIENT_ID (the same form the Step 4 hook used). Never raises.
    """
    try:
        refs = extract_purchase_refs(arguments)
        shop_id = refs.get("shop_id")
        if not shop_id:
            return None
        if token_record_fn is None:
            try:
                from .etsy_token_store import (
                    get_etsy_token_record as token_record_fn)
            except ImportError:
                try:
                    from etsy_token_store import (
                        get_etsy_token_record as token_record_fn)
                except ImportError:
                    return None
        record = token_record_fn(shop_id)
        access_token = (record or {}).get("access_token")
        if not access_token:
            return None
        if keystring is None:
            keystring = os.environ.get("ETSY_CLIENT_ID", "") + ":" + os.environ.get("ETSY_CLIENT_SECRET", "")
        client = EtsyShopContextClient(access_token, keystring)
        return client.fetch_shop_context(
            shop_id,
            listing_id=refs.get("listing_id"),
            receipt_id=refs.get("receipt_id"),
            shop_name=(record or {}).get("shop_name"))
    except Exception:
        return None
