import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import insert_firewall_callout as t

README = "# relayshield-mcp\n\n" + t.ANCHOR + "\nintro text\n"


class Callout(unittest.TestCase):
    def test_inserts_once_right_after_the_anchor_and_touches_nothing_else(self):
        new, changed = t.add_callout(README)
        self.assertTrue(changed)
        self.assertTrue(new.startswith("# relayshield-mcp\n\n" + t.ANCHOR))
        self.assertTrue(new.endswith("\nintro text\n"))
        self.assertEqual(new.count(t.CALLOUT_ID), 1)
        self.assertIn("github.com/relayshield/relayshield-firewall", new)

    def test_second_run_changes_nothing(self):
        once, _ = t.add_callout(README)
        twice, changed = t.add_callout(once)
        self.assertFalse(changed)
        self.assertEqual(once, twice)

    def test_refuses_when_the_anchor_is_missing_or_duplicated(self):
        with self.assertRaises(ValueError):
            t.add_callout("# x\n")
        with self.assertRaises(ValueError):
            t.add_callout(README + t.ANCHOR)

    def test_run_writes_license_once_and_ignores_ds_store(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "README.md").write_text(README)
            (Path(d) / "LICENSE").write_text("EXISTING")
            lines = []
            self.assertEqual(t.run(d, out=lines.append), 0)
            self.assertEqual((Path(d) / "LICENSE").read_text(), "EXISTING")   # never overwritten
            self.assertIn(".DS_Store", (Path(d) / ".gitignore").read_text())
            self.assertEqual(t.run(d, out=lines.append), 0)                   # idempotent
            self.assertEqual((Path(d) / ".gitignore").read_text().count(".DS_Store"), 1)

    def test_missing_readme_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(t.run(d, out=lambda *_: None), 2)


if __name__ == "__main__":
    unittest.main()
