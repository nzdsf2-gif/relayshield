import random, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from classifier_review import summarise  # noqa: E402

ROWS = (
    [{"username": f"r{i}", "category": "rejected_by_classifier", "keyword_match": "fullz", "classifier_reason": "noise"} for i in range(6)]
    + [{"username": "ok", "category": "infostealer", "active": True, "keyword_match": "omega cloud", "classifier_reason": "stealer logs"}]
    + [{"username": "old", "category": "infostealer", "active": True}]  # hand-seeded, no classifier reason: not counted
)


class T(unittest.TestCase):
    def test_counts_and_sample(self):
        s = summarise(ROWS, 3, random.Random(1))
        self.assertEqual((s["rejected"], s["approved"]), (6, 1))
        self.assertEqual(s["rejected_by_keyword"]["fullz"], 6)
        self.assertEqual(s["approved_by_keyword"]["omega cloud"], 1)
        self.assertEqual(len(s["sample"]), 3)

    def test_sample_larger_than_population(self):
        self.assertEqual(len(summarise(ROWS, 99)["sample"]), 6)


if __name__ == "__main__":
    unittest.main()
