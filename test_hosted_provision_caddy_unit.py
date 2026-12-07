#!/usr/bin/env python3
"""The Caddy unit written by the hosted provisioner must not use --environ.

`caddy run --environ` prints the whole process environment at start-up. The unit
loads the tenant's proxy token through EnvironmentFile, so the flag would put a
secret in the journal. The vultr/ install script omits it for the same reason.

No network, no boto3: reads the user-data template as text.
"""
import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent / "relayshield_hosted_provision.py").read_text()


class CaddyUnit(unittest.TestCase):
    def test_unit_has_an_exec_start_for_caddy(self):
        self.assertRegex(SRC, r"(?m)^ExecStart=/usr/local/bin/caddy run --config /etc/caddy/Caddyfile$")

    def test_no_caddy_command_in_the_template_uses_environ(self):
        offenders = [l for l in SRC.splitlines()
                     if re.match(r"\s*(ExecStart|ExecReload)=.*caddy", l) and "--environ" in l]
        self.assertEqual(offenders, [])

    def test_the_token_still_arrives_through_an_environment_file(self):
        self.assertIn("EnvironmentFile=/etc/caddy/caddy.env", SRC)


if __name__ == "__main__":
    unittest.main()
