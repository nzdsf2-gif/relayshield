import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import dns_absent as D  # noqa: E402


class Absent(unittest.TestCase):
    def test_a_name_that_does_not_exist_is_absent_and_exits_zero(self):
        with mock.patch("socket.getaddrinfo", side_effect=socket.gaierror(socket.EAI_NONAME, "not found")):
            self.assertTrue(D.absent("x.invalid"))
            self.assertEqual(D.main(["p", "x.invalid"]), 0)

    def test_a_name_that_resolves_is_not_absent_and_exits_one(self):
        with mock.patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("203.0.113.9", 0))]):
            self.assertFalse(D.absent("x.example"))
            self.assertEqual(D.main(["p", "x.example"]), 1)

    def test_a_temporary_failure_is_NOT_treated_as_absent(self):
        with mock.patch("socket.getaddrinfo", side_effect=socket.gaierror(socket.EAI_AGAIN, "try again")):
            self.assertFalse(D.absent("x.example"))

    def test_a_network_error_is_not_treated_as_absent(self):
        with mock.patch("socket.getaddrinfo", side_effect=OSError("network unreachable")):
            self.assertFalse(D.absent("x.example"))

    def test_wrong_usage_exits_one(self):
        self.assertEqual(D.main(["p"]), 1)


if __name__ == "__main__":
    unittest.main()
