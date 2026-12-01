"""relayshield_crypto_monitor stops cleanly when the Lambda is nearly out of time."""
import sys, types, unittest
from unittest import mock

fake = types.ModuleType("boto3")
fake.resource = lambda *a, **k: mock.MagicMock()
fake.client = lambda *a, **k: mock.MagicMock()
cond = types.SimpleNamespace(Attr=lambda n: mock.MagicMock())
fake.dynamodb = types.SimpleNamespace(conditions=cond)
bexc = types.ModuleType("botocore.exceptions"); bexc.ClientError = Exception
sys.modules.update({"boto3": fake, "botocore": types.ModuleType("botocore"), "botocore.exceptions": bexc})
import relayshield_crypto_monitor as m  # noqa: E402


def _items(n):
    return [{"push_token": "t", "wallet_addresses": [{"address": f"w{i}", "chain": "solana"}]} for i in range(n)]


class Ctx:
    def __init__(self, ms): self.ms = ms
    def get_remaining_time_in_millis(self): return self.ms


class TimeBudget(unittest.TestCase):
    def _run(self, ctx, n=3):
        tbl = mock.MagicMock(); tbl.scan.return_value = {"Items": _items(n)}
        m.dynamodb = mock.MagicMock(); m.dynamodb.Table.return_value = tbl
        with mock.patch.object(m, "_scan_solana_tokens") as s, mock.patch.object(m, "_scan_infostealer"):
            r = m.lambda_handler({}, ctx)
        return r, s.call_count

    def test_plenty_of_time_scans_everything(self):
        r, calls = self._run(Ctx(300_000))
        self.assertEqual((r["statusCode"], r["stopped_early"], calls), (200, False, 3))

    def test_low_time_stops_without_scanning_and_returns_200(self):
        r, calls = self._run(Ctx(5_000))
        self.assertEqual((r["statusCode"], r["stopped_early"], calls), (200, True, 0))

    def test_import_probe_returns_without_touching_dynamodb_or_scanning(self):
        m.dynamodb = mock.MagicMock()
        with mock.patch.object(m, "_scan_solana_tokens") as s:
            r = m.lambda_handler({"source": "ci.import-probe"}, Ctx(300_000))
        self.assertEqual(r, {"statusCode": 200, "probe": "ok"})
        m.dynamodb.Table.assert_not_called()
        s.assert_not_called()

    def test_no_context_never_stops_early(self):
        r, calls = self._run(None)
        self.assertEqual((r["stopped_early"], calls), (False, 3))


if __name__ == "__main__":
    unittest.main()
