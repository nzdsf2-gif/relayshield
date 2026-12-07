#!/usr/bin/env python3
"""The provisioner must answer the deploy workflow's import probe without acting.

Deploy Changed Lambdas invokes every function it ships with
{"source": "ci.import-probe"}. This handler launches and terminates real
instances, so the probe must return before any action is read. boto3 is faked,
as in the rest of the suite, so this proves the LOGIC of the guard and that the
module still imports; it does not touch AWS.

Also pins the three workflow lists that must agree for the function to deploy
(push paths, manual list, LAMBDA_MAP) and the drift check, because it sat in
only one of them until 2026-12-07.
"""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent

fake = types.ModuleType("boto3")
fake.client = lambda *a, **k: mock.MagicMock()
fake.resource = lambda *a, **k: mock.MagicMock()
sys.modules.setdefault("boto3", fake)
for name in ("botocore", "botocore.exceptions"):
    if name not in sys.modules:
        m = types.ModuleType(name)
        m.ClientError = type("ClientError", (Exception,), {})
        sys.modules[name] = m

sys.path.insert(0, str(ROOT))
import relayshield_hosted_provision as hp  # noqa: E402


class Probe(unittest.TestCase):
    def test_probe_returns_without_touching_aws_or_actions(self):
        with mock.patch.object(hp, "_terminate_tenant") as t, \
             mock.patch.object(hp, "_sweep_terminating") as sw:
            out = hp.lambda_handler({"source": "ci.import-probe"}, None)
        self.assertEqual(out, {"statusCode": 200, "probe": "ok"})
        t.assert_not_called()
        sw.assert_not_called()

    def test_probe_wins_even_with_an_action_present(self):
        with mock.patch.object(hp, "_terminate_tenant") as t:
            out = hp.lambda_handler({"source": "ci.import-probe", "action": "terminate",
                                     "tenant_id": "tnt_x"}, None)
        self.assertEqual(out["probe"], "ok")
        t.assert_not_called()

    def test_a_normal_bad_event_still_raises(self):
        with self.assertRaises(ValueError):
            hp.lambda_handler({"action": "provision"}, None)


class Wiring(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text()

    def test_deploy_workflow_lists_agree(self):
        wf = self.read(".github/workflows/deploy_lambdas.yml")
        self.assertIn("- 'relayshield_hosted_provision.py'", wf)
        self.assertRegex(wf, r'CHANGED="[^"]*relayshield_hosted_provision\.py[^"]*"')
        self.assertIn('["relayshield_hosted_provision.py"]="relayshield-hosted-provision"', wf)

    def test_drift_check_watches_it(self):
        wf = self.read(".github/workflows/lambda_drift_check.yml")
        self.assertIn('["relayshield_hosted_provision.py"]="relayshield-hosted-provision"', wf)


if __name__ == "__main__":
    unittest.main()
