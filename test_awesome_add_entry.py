import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import awesome_add_entry as t

DOC = "intro\n\n### 🔒 <a name=\"security\"></a>Security\n\n- [a/b](https://github.com/a/b) first\n- [c/d](https://github.com/c/d) second\n\n### 🕵️ <a name=\"x\"></a>Next\n"


class Entry(unittest.TestCase):
    def test_adds_exactly_one_line_as_the_first_entry(self):
        new, changed = t.add_entry(DOC)
        self.assertTrue(changed)
        a, b = DOC.split("\n"), new.split("\n")
        self.assertEqual(len(b), len(a) + 1)
        self.assertEqual(b[4], t.ENTRY)
        self.assertEqual([l for l in b if l != t.ENTRY], a)

    def test_second_run_is_a_no_op(self):
        once, _ = t.add_entry(DOC)
        twice, changed = t.add_entry(once)
        self.assertFalse(changed); self.assertEqual(once, twice)

    def test_refuses_when_the_layout_is_not_as_expected(self):
        with self.assertRaises(ValueError):
            t.add_entry("no heading here\n")
        with self.assertRaises(ValueError):
            t.add_entry(DOC + DOC)   # two headings
        with self.assertRaises(ValueError):
            t.add_entry("### 🔒 <a name=\"security\"></a>Security\n\nSome prose, not an entry\n")

    def test_missing_readme_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(t.run(d, out=lambda *_: None), 2)


if __name__ == "__main__":
    unittest.main()
