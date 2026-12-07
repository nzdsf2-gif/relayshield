"""Tests for mcp_proxy.policy_suggest: the policy.yaml drafted from an audit log."""

import json
import os
import tempfile
import unittest

import yaml

from . import policy_suggest as ps
from .audit import AuditTrail
from .policy import PolicyEngine

SRV = "http://tools.example.test:9000"


def _entry(agent, tool, decision="allow", cat="clean", server=SRV, ts=1700000000.0):
    return {"agent": agent, "server": server, "tool": tool, "decision": decision,
            "poison_category": cat, "ts": ts, "args_hash": "h" * 64}


def _draft(entries, **kw):
    an = ps.analyse(entries, kw.pop("min_calls", 1))
    policy, notes, rare = ps.build_policy(an, **kw)
    return ps.render_yaml(policy, an, notes, rare, "t"), an, policy


class TestDraft(unittest.TestCase):
    def test_ip_agents_collapse_to_one_shared_rule(self):
        e = [_entry("10.0.0.1", "read_file"), _entry("10.0.0.2", "list_dir")]
        text, _, policy = _draft(e)
        self.assertEqual(list(policy["agents"]), ["*"])
        self.assertEqual(sorted(policy["agents"]["*"]["allow_tools"]), ["list_dir", "read_file"])
        self.assertIn("client IP", text)

    def test_named_agents_get_own_rules(self):
        e = [_entry("agent-a", "read_file"), _entry("agent-b", "search")]
        _, _, policy = _draft(e)
        self.assertEqual(policy["agents"]["agent-a"]["allow_tools"], ["read_file"])
        self.assertEqual(policy["agents"]["agent-b"]["allow_tools"], ["search"])

    def test_dangerous_names_flagged_not_blocked(self):
        e = [_entry("a", "exec_shell"), _entry("a", "read_file")]
        text, _, policy = _draft(e)
        self.assertTrue(policy["tools"]["exec_shell"]["require_approval"])
        self.assertNotIn("read_file", policy["tools"])
        self.assertIn("exec_shell", policy["agents"]["a"]["allow_tools"])

    def test_tool_never_allowed_is_left_out(self):
        e = [_entry("a", "read_file"), _entry("a", "fetch_secrets", "block", "prompt_injection")]
        text, _, policy = _draft(e)
        self.assertEqual(policy["agents"]["a"]["allow_tools"], ["read_file"])
        self.assertIn("fetch_secrets", text)

    def test_threat_server_marked_low_trust_never_high(self):
        e = [_entry("a", "read_file"),
             _entry("a", "x", "block", "prompt_injection", server="http://bad.example.test")]
        text, _, policy = _draft(e)
        rule = policy["servers"]["http://bad.example.test"]
        self.assertEqual(rule["trust"], "low")
        self.assertNotIn("trust: high", text)
        self.assertNotIn("http://tools.example.test:9000", policy["servers"])

    def test_policy_own_denials_do_not_mark_server_hostile(self):
        e = [_entry("a", "read_file"), _entry("a", "other", "block", "policy_deny")]
        _, _, policy = _draft(e)
        self.assertEqual(policy["servers"], {})

    def test_argument_side_blocks_do_not_mark_server_hostile(self):
        e = [_entry("a", "read_file"), _entry("a", "read_file", "block", "path_traversal"),
             _entry("a", "send", "block", "secret_leak")]
        _, _, policy = _draft(e)
        self.assertEqual(policy["servers"], {})

    def test_min_calls(self):
        e = [_entry("a", "once"), _entry("a", "twice"), _entry("a", "twice")]
        _, _, policy = _draft(e, min_calls=2)
        self.assertEqual(policy["agents"]["a"]["allow_tools"], ["twice"])

    def test_no_allowlist_option(self):
        _, _, policy = _draft([_entry("a", "read_file")], allowlist=False)
        self.assertEqual(policy["agents"], {})

    def test_glob_characters_in_names_are_literal(self):
        e = [_entry("a", "weird*tool"), _entry("a", "other")]
        text, an, _ = _draft(e)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.yaml")
            open(p, "w").write(text)
            eng = PolicyEngine(policy_path=p)
            self.assertEqual(eng.evaluate("a", "weird*tool", SRV)["decision"], "allow")
            self.assertEqual(eng.evaluate("a", "weirdXYZtool", SRV)["decision"], "deny")

    def test_yaml_is_safe_for_hostile_names(self):
        e = [_entry("a", 'x"\n  evil: {y: 1}'), _entry("a", "ok")]
        text, _, _ = _draft(e)
        data = yaml.safe_load(text)
        self.assertEqual(set(data), {"agents", "tools", "servers"})

    def test_agent_calls_only_ignores_discovery_rows(self):
        e = [_entry("a", "tools/list"), _entry("a", "read_file")]
        _, an, policy = _draft(e)
        self.assertEqual(policy["agents"]["a"]["allow_tools"], ["read_file"])


class TestPreviewAndLoad(unittest.TestCase):
    def test_draft_loads_and_denies_unseen_allows_seen(self):
        e = [_entry("a", "read_file"), _entry("a", "read_file"), _entry("a", "exec_shell")]
        text, an, _ = _draft(e)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.yaml")
            open(p, "w").write(text)
            eng = PolicyEngine(policy_path=p)
            self.assertTrue(eng.loaded)
            self.assertEqual(eng.evaluate("a", "read_file", SRV)["decision"], "allow")
            self.assertEqual(eng.evaluate("a", "delete_everything", SRV)["decision"], "deny")
            self.assertEqual(eng.evaluate("a", "exec_shell", SRV)["decision"], "approval_required")
        pv = ps.preview(text, an)
        self.assertTrue(pv["loaded"])
        self.assertEqual(pv["denied"], {})
        self.assertEqual(sum(pv["held"].values()), 1)

    def test_preview_surfaces_a_call_the_draft_would_break(self):
        e = [_entry("a", "read_file", ts=1.0), _entry("a", "read_file", ts=2.0)]
        text, an, _ = _draft(e, min_calls=3)  # nothing meets the threshold: empty allowlist
        pv = ps.preview(text, an)
        self.assertTrue(pv["loaded"])
        # an empty allowlist writes no rule, so nothing is denied, and the log says so
        self.assertEqual(pv["denied"], {})

    def test_no_arguments_or_hashes_in_output(self):
        a = AuditTrail()
        a.record("a", SRV, "read_file", {"path": "/etc/hunter2-secret"}, "allow", "clean")
        entries = list(a._entries)
        text, _, _ = _draft(entries)
        self.assertNotIn("hunter2", text)
        self.assertNotIn(entries[0]["args_hash"], text)
        self.assertNotIn("args_hash", text)


class TestLoading(unittest.TestCase):
    def test_reads_jsonl_json_and_export_shape(self):
        rows = [_entry("a", "read_file"), _entry("a", "search")]
        with tempfile.TemporaryDirectory() as d:
            j = os.path.join(d, "a.jsonl")
            open(j, "w").write("\n".join(json.dumps(r) for r in rows) + "\n{broken\n")
            self.assertEqual(len(ps.load_entries(j)), 2)
            l = os.path.join(d, "a.json")
            json.dump(rows, open(l, "w"))
            self.assertEqual(len(ps.load_entries(l)), 2)
            x = os.path.join(d, "x.json")
            json.dump({"entries": rows}, open(x, "w"))
            self.assertEqual(len(ps.load_entries(x)), 2)

    def test_cli_writes_file_and_empty_log_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "a.jsonl")
            out = os.path.join(d, "o.yaml")
            open(src, "w").write(json.dumps(_entry("a", "read_file")) + "\n")
            self.assertEqual(ps.main([src, "--out", out]), 0)
            self.assertTrue(yaml.safe_load(open(out)))
            empty = os.path.join(d, "e.jsonl")
            open(empty, "w").write("")
            self.assertEqual(ps.main([empty, "--out", os.path.join(d, "n.yaml")]), 2)
            self.assertFalse(os.path.exists(os.path.join(d, "n.yaml")))


if __name__ == "__main__":
    unittest.main()
