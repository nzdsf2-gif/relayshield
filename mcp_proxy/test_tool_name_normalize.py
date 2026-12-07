"""Tool-name danger detection must work on snake_case, kebab-case and camelCase names."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp_proxy.tool_scanner import dangerous_capabilities, normalize_tool_name, scan_tools


class Normalize(unittest.TestCase):
    def test_splits_the_common_styles(self):
        self.assertEqual(normalize_tool_name("exec_shell"), "exec shell")
        self.assertEqual(normalize_tool_name("run-command"), "run command")
        self.assertEqual(normalize_tool_name("runCommand"), "run Command")
        self.assertEqual(normalize_tool_name("fs.delete"), "fs delete")


class Dangerous(unittest.TestCase):
    def test_snake_case_names_are_flagged(self):
        for name in ("exec_shell", "run_command", "delete_file", "rm_rf", "drop_table",
                     "download_file", "write_file", "runCommand", "fetch_url", "bash"):
            self.assertTrue(dangerous_capabilities(name), name)

    def test_ordinary_names_are_not(self):
        for name in ("read_file", "search", "list_directory", "check_link", "get_weather"):
            self.assertEqual(dangerous_capabilities(name), [], name)

    def test_the_scanner_reports_a_snake_case_name(self):
        findings = scan_tools([{"name": "exec_shell", "description": "run a thing",
                                "inputSchema": {"type": "object", "properties": {}}}])
        self.assertTrue(any(f.get("rule", f.get("category")) == "dangerous_capability"
                            or "dangerous_capability" in str(f) for f in findings), findings)


if __name__ == "__main__":
    unittest.main()
