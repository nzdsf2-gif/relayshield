import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import hosted_diagnose_view as V  # noqa: E402


class View(unittest.TestCase):
    RAW = {"tenant_id": "t", "registry": {"tenant_id": "t", "status": "active", "subdomain": "t.example", "proxy_token": "SECRET-TOKEN",
                                          "license_key": "SECRET-LICENSE", "setup_token": "SECRET-SETUP", "instance_id": "i-1"},
           "instance": {"state": "running"}, "console_output_tail": "x" * 5000, "ssm": {"available": True, "status": "Success", "output": "active"}}

    def test_registry_secrets_never_appear_in_the_view(self):
        out = str(V.view(self.RAW))
        for secret in ("SECRET-TOKEN", "SECRET-LICENSE", "SECRET-SETUP"):
            self.assertNotIn(secret, out)

    def test_allowed_registry_fields_and_sections_are_kept(self):
        v = V.view(self.RAW)
        self.assertEqual(v["registry"], {"tenant_id": "t", "status": "active", "subdomain": "t.example", "instance_id": "i-1"})
        self.assertEqual(v["instance"], {"state": "running"})
        self.assertEqual(v["ssm"]["status"], "Success")

    def test_console_tail_is_capped(self):
        self.assertEqual(len(V.view(self.RAW)["console_output_tail"]), V.TAIL)

    def test_a_lambda_error_is_shown_not_crashed_on(self):
        self.assertEqual(V.view({"errorMessage": "boom", "errorType": "KeyError"}), {"lambda_error": "boom", "type": "KeyError"})

    def test_empty_result_does_not_crash(self):
        self.assertEqual(V.view({})["registry"], {})


if __name__ == "__main__":
    unittest.main()
