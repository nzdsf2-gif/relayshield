"""relayshield_msp_digest: the IOC scan is parallel and time-boxed, and a partial
result is labelled instead of the Lambda timing out (it did on 2026-11-30).

boto3 is faked here, as in the rest of the suite, so these prove the LOGIC. The
request shape sent to DynamoDB is checked separately against the real service
model with botocore's Stubber (see LOG_CURRENT, 2026-12-01)."""
import sys
import types
import unittest
from unittest import mock

fake = types.ModuleType("boto3")
fake.resource = lambda *a, **k: mock.MagicMock()
fake.client = lambda *a, **k: mock.MagicMock()
cond = types.ModuleType("boto3.dynamodb.conditions")
cond.Attr = lambda n: mock.MagicMock()
fake_ddb = types.ModuleType("boto3.dynamodb")
fake_ddb.conditions = cond
fake.dynamodb = fake_ddb
bexc = types.ModuleType("botocore.exceptions")
bexc.ClientError = type("ClientError", (Exception,), {})
sys.modules.update({
    "boto3": fake, "boto3.dynamodb": fake_ddb, "boto3.dynamodb.conditions": cond,
    "botocore": types.ModuleType("botocore"), "botocore.exceptions": bexc,
})
import relayshield_msp_digest as m  # noqa: E402


class Ctx:
    def __init__(self, ms):
        self.ms = ms

    def get_remaining_time_in_millis(self):
        return self.ms


def _client(pages_by_segment=None, fail_segments=()):
    """A fake low-level client. Each segment returns two pages of two items."""
    seen = []

    def scan(**kw):
        seen.append(kw)
        seg = kw["Segment"]
        if seg in fail_segments:
            raise RuntimeError("ProvisionedThroughputExceededException")
        first = "ExclusiveStartKey" not in kw
        items = [{"malware": "Emotet,  RAT", "channel": "feed_a"},
                 {"malware": "", "channel": "feed_b"}]
        resp = {"Items": items}
        if first:
            resp["LastEvaluatedKey"] = {"ioc_value": f"k{seg}"}
        return resp

    c = mock.MagicMock()
    c.scan.side_effect = scan
    c.seen = seen
    return c


def _stats(ctx, client):
    m._dynamodb = mock.MagicMock()
    m._dynamodb.meta.client = client
    m._dynamodb.Table.return_value.item_count = 1000
    return m._aggregate_ioc_stats(ctx)


class ScanBudget(unittest.TestCase):
    def test_full_scan_covers_every_segment_and_is_complete(self):
        c = _client()
        s = _stats(Ctx(300_000), c)
        self.assertTrue(s["scan_complete"])
        self.assertEqual(s["segments_complete"], m.SCAN_SEGMENTS)
        # 8 segments x 2 pages x 2 items
        self.assertEqual(s["total_new_iocs"], m.SCAN_SEGMENTS * 4)
        self.assertEqual(sorted({kw["Segment"] for kw in c.seen}), list(range(m.SCAN_SEGMENTS)))
        self.assertTrue(all(kw["TotalSegments"] == m.SCAN_SEGMENTS for kw in c.seen))
        # compound tag split, lowercased, noise family ("rat") dropped
        self.assertEqual(dict(s["top_malware"]), {"emotet": m.SCAN_SEGMENTS * 2})
        self.assertEqual(s["total_corpus"], 1000)

    def test_exhausted_budget_scans_nothing_and_says_partial(self):
        c = _client()
        s = _stats(Ctx(0), c)
        self.assertFalse(s["scan_complete"])
        self.assertEqual(s["segments_complete"], 0)
        self.assertEqual(c.scan.call_count, 0)
        self.assertEqual(s["total_new_iocs"], 0)

    def test_one_failing_segment_keeps_the_rest_and_is_flagged(self):
        c = _client(fail_segments={3})
        s = _stats(Ctx(300_000), c)
        self.assertFalse(s["scan_complete"])
        self.assertEqual(s["segments_complete"], m.SCAN_SEGMENTS - 1)
        self.assertEqual(s["total_new_iocs"], (m.SCAN_SEGMENTS - 1) * 4)

    def test_no_context_uses_default_budget_and_completes(self):
        s = _stats(None, _client())
        self.assertTrue(s["scan_complete"])

    def test_budget_never_takes_the_whole_invocation(self):
        self.assertEqual(m._scan_budget_s(Ctx(300_000)), 240.0)   # all but the reserve
        self.assertEqual(m._scan_budget_s(Ctx(60_000)), 30.0)     # half when short
        self.assertEqual(m._scan_budget_s(Ctx(0)), 0.0)


class Rendering(unittest.TestCase):
    base = {"total_new_iocs": 1234, "total_corpus": 99, "top_malware": [("emotet", 5)],
            "top_sources": [], "scan_complete": True}
    ransom = {"new_victims": 0, "victims": [], "active_groups": []}

    def test_complete_scan_has_no_plus_and_no_note(self):
        html = m._build_html(self.base, self.ransom, "Week of X")
        text = m._build_text(self.base, self.ransom, "Week of X")
        self.assertNotIn("did not finish", html)
        self.assertNotIn("did not finish", text)
        self.assertIn("New this week: 1,234\n", text)

    def test_partial_scan_is_labelled_in_both_bodies(self):
        s = dict(self.base, scan_complete=False)
        html = m._build_html(s, self.ransom, "Week of X")
        text = m._build_text(s, self.ransom, "Week of X")
        self.assertIn("1,234+", html)
        self.assertIn("did not finish", html)
        self.assertIn("New this week: 1,234+", text)
        self.assertIn("lower bound", text)


class Handler(unittest.TestCase):
    def _run(self, ctx, subs):
        stats = dict(Rendering.base)
        with mock.patch.object(m, "_aggregate_ioc_stats", return_value=stats), \
             mock.patch.object(m, "_aggregate_ransomware_stats", return_value=Rendering.ransom), \
             mock.patch.object(m, "_get_ti_subscribers", return_value=subs), \
             mock.patch.object(m, "_claim_send_marker", return_value=True) as claim, \
             mock.patch.object(m, "_send_digest_email", return_value=True) as send, \
             mock.patch.object(m, "_mark_send_sent"), \
             mock.patch.object(m, "_send_telegram") as tg:
            r = m.lambda_handler({}, ctx)
        return r, claim, send, tg

    def test_import_probe_returns_before_any_work(self):
        with mock.patch.object(m, "_aggregate_ioc_stats") as agg:
            r = m.lambda_handler({"source": "ci.import-probe"}, Ctx(300_000))
        self.assertEqual(r, {"statusCode": 200, "probe": "ok"})
        agg.assert_not_called()

    def test_sends_to_all_when_time_allows(self):
        r, claim, send, _ = self._run(Ctx(300_000), [{"email": "a@x.io"}, {"email": "b@x.io"}])
        self.assertEqual((r["statusCode"], r["sent"], r["stopped_early"], r["scan_complete"]),
                         (200, 2, False, True))
        self.assertEqual(send.call_count, 2)

    def test_low_time_stops_before_claiming_so_a_rerun_can_finish(self):
        r, claim, send, tg = self._run(Ctx(5_000), [{"email": "a@x.io"}, {"email": "b@x.io"}])
        self.assertEqual((r["statusCode"], r["sent"], r["stopped_early"]), (200, 0, True))
        claim.assert_not_called()      # nothing claimed, so nothing is lost for the re-invoke
        send.assert_not_called()
        self.assertIn("Send stopped early", tg.call_args[0][1])

    def test_partial_scan_is_visible_to_the_admin(self):
        stats = dict(Rendering.base, scan_complete=False, segments_complete=5)
        with mock.patch.object(m, "_aggregate_ioc_stats", return_value=stats), \
             mock.patch.object(m, "_aggregate_ransomware_stats", return_value=Rendering.ransom), \
             mock.patch.object(m, "_get_ti_subscribers", return_value=[]), \
             mock.patch.object(m, "_send_telegram") as tg:
            r = m.lambda_handler({}, Ctx(300_000))
        self.assertFalse(r["scan_complete"])
        self.assertIn("IOC scan PARTIAL: 5/8", tg.call_args[0][1])
        self.assertNotIn("\\_", tg.call_args[0][1])   # legacy Markdown has no escape syntax


if __name__ == "__main__":
    unittest.main()
