"""relayshield_intel_discovery: a keyword search hit is a lead, not a decision.

New hits are written active=False, category=pending_review (the classifier's
queue), never active=True. A channel the classifier already rejected or queued is
left untouched. The ci.import-probe guard returns before the lock is taken.
Telethon and boto3 are faked, so this proves the logic, not the Telegram calls."""
import asyncio
import sys
import types
import unittest
from unittest import mock

boto = types.ModuleType("boto3")
boto.resource = lambda *a, **k: mock.MagicMock()
boto.client = lambda *a, **k: mock.MagicMock()
cond = types.ModuleType("boto3.dynamodb.conditions"); cond.Attr = lambda n: mock.MagicMock()
ddb = types.ModuleType("boto3.dynamodb"); ddb.conditions = cond; boto.dynamodb = ddb
bexc = types.ModuleType("botocore.exceptions"); bexc.ClientError = type("ClientError", (Exception,), {})


class _Client:
    chats = []

    def __init__(self, *a, **k): pass
    async def connect(self): pass
    async def disconnect(self): pass
    async def __call__(self, req): return types.SimpleNamespace(chats=_Client.chats)
    async def get_entity(self, u): return types.SimpleNamespace(username=u)


tele = types.ModuleType("telethon"); tele.TelegramClient = _Client
tfun = types.ModuleType("telethon.tl.functions.contacts"); tfun.SearchRequest = lambda **k: None
tsess = types.ModuleType("telethon.sessions"); tsess.StringSession = lambda s: s
sys.modules.update({
    "boto3": boto, "boto3.dynamodb": ddb, "boto3.dynamodb.conditions": cond,
    "botocore": types.ModuleType("botocore"), "botocore.exceptions": bexc,
    "telethon": tele, "telethon.tl": types.ModuleType("telethon.tl"),
    "telethon.tl.functions": types.ModuleType("telethon.tl.functions"),
    "telethon.tl.functions.contacts": tfun, "telethon.sessions": tsess,
})
import relayshield_intel_discovery as d  # noqa: E402


class FakeTable:
    def __init__(self, existing=None):
        self.rows = dict(existing or {})
        self.puts = []

    def get_item(self, Key): return {"Item": self.rows[Key["username"]]} if Key["username"] in self.rows else {}
    def put_item(self, Item): self.puts.append(Item); self.rows[Item["username"]] = Item
    def update_item(self, **k): pass
    def scan(self, **k): return {"Items": []}


def _run(existing=None, keywords=(("inferno drainer", "crypto"),), chats=("newchan",)):
    _Client.chats = [types.SimpleNamespace(username=c, title=c) for c in chats]
    t = FakeTable(existing)
    d._dynamodb = mock.MagicMock(); d._dynamodb.Table.return_value = t
    async def nosleep(*a, **k): return None
    async def zero(*a, **k): return 0
    async def nocrawl(*a, **k): return [], []
    with mock.patch.object(d, "SEARCH_KEYWORDS", list(keywords)), \
         mock.patch.object(d.asyncio, "sleep", nosleep), \
         mock.patch.object(d, "_get_member_count", zero), \
         mock.patch.object(d, "_crawl_cross_promotion", nocrawl):
        res = asyncio.run(d._discover({"api_id": "1", "api_hash": "h", "session_string": "s"}))
    return res, t


class Pending(unittest.TestCase):
    def test_new_keyword_hit_is_queued_not_activated(self):
        res, t = _run()
        row = t.rows["newchan"]
        self.assertFalse(row["active"])
        self.assertEqual(row["category"], "pending_review")
        self.assertEqual(row["keyword_category"], "crypto")
        self.assertEqual(row["keyword_match"], "inferno drainer")
        self.assertEqual(res["newly_added"][0]["category"], "pending_review")

    def test_rejected_channel_is_not_reactivated(self):
        _, t = _run({"newchan": {"username": "newchan", "active": False, "category": "rejected_by_classifier"}})
        self.assertEqual(t.puts, [])

    def test_already_queued_channel_is_not_rewritten(self):
        _, t = _run({"newchan": {"username": "newchan", "active": False, "category": "pending_review"}})
        self.assertEqual(t.puts, [])

    def test_previously_accepted_inactive_channel_keeps_category_and_is_reactivated(self):
        _, t = _run({"newchan": {"username": "newchan", "active": False, "category": "infostealer", "first_seen": "x"}})
        self.assertTrue(t.rows["newchan"]["active"])
        self.assertEqual(t.rows["newchan"]["category"], "infostealer")

    def test_lock_is_shared_with_the_monitor_and_outlives_both_timeouts(self):
        # Live carried this since 2026-08-24; main did not, and a deploy from main
        # would have reverted it and re-opened Telegram's two-IP session revocation.
        self.assertEqual(d.LOCK_ID, "singleton")
        self.assertGreaterEqual(d.LOCK_TTL_SECONDS, 620)

    def test_import_probe_returns_before_taking_the_lock(self):
        with mock.patch.object(d, "_acquire_lock") as lock:
            r = d.lambda_handler({"source": "ci.import-probe"}, None)
        self.assertEqual(r, {"statusCode": 200, "probe": "ok"})
        lock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
