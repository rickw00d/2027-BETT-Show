"""The synthetic workload is deterministic and never uses a pupil photo."""
import unittest
from collections import Counter

from app import maths
from hybrid_benchmark import judge, make_sheets
from simulate_worksheets import samples


class SimulatedWorksheets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(samples(20271237))

    def test_balanced_lighting_and_known_errors(self):
        self.assertEqual(len(self.rows), 30)
        self.assertEqual(Counter(r["level"] for r in self.rows), {0:10, 1:10, 2:10})
        self.assertEqual(Counter(r["level"] for r in self.rows if r["after"]), {0:7,1:7,2:6})
        for i in range(0, 30, 3):
            self.assertEqual({r["level"] for r in self.rows[i:i+3]}, {0,1,2})
        for old, row in zip(make_sheets(), self.rows):
            self.assertIn(row["scratches"], (1,2,3))
            self.assertTrue(0 < row["exposure"] < 1)
            lines = row["lines"].split(" | ")
            wrong = row["wrong_line"] or None
            self.assertEqual(maths.check(lines[0],lines[1:]).error, wrong)
            self.assertEqual(judge({"lines":lines,"wrong":wrong},lines), ("exact",True))
            changes = [(a,b) for a,b in zip(old["lines"],row["lines"]) if a != b]
            self.assertEqual(len(old["lines"]),len(row["lines"]))
            self.assertEqual(len(changes), int(bool(wrong)))
            self.assertTrue(all(a.isdigit() and b.isdigit() for a,b in changes))

    def test_seed(self):
        self.assertEqual(self.rows,list(samples(20271237)))
        self.assertNotEqual(self.rows,list(samples(1234)))

    def test_supplementary_comparison_preserves_numeric_differences(self):
        from synthetic_report import equations_match
        truth = "2x + 4 = 8 | 2x = 12 | x = 6"
        self.assertTrue(equations_match(truth, "Solve the equation: 2x + 4 = 8 | " + truth))
        self.assertTrue(equations_match(truth, "Solve 2x + 4 = 8 for x. | 2x = 12 | x = 6 | x = 6"))
        self.assertFalse(equations_match(truth, "2x + 4 = 8 | 2x = 4 | x = 2"))
        self.assertFalse(equations_match(truth, ""))
