"""Guards: the agent never reads the answers, never imports tools/, and writes safe CSV files."""
import ast
import csv
import unittest
from pathlib import Path

from ai_spend_anomaly.safe_csv import safe_cell

from tests.helpers import ROOT, sample_run

PACKAGE = ROOT / "ai_spend_anomaly"


class TestNoPeeking(unittest.TestCase):
    def test_the_package_never_names_an_answer_key_or_truth_file(self):
        for path in PACKAGE.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for word in ("answer_key", "truth_incidents", "truth_decoys"):
                self.assertNotIn(word, text.replace("answer_key_*.csv", "").replace("truth_*.csv", ""),
                                 f"{path.name} mentions {word}")

    def test_the_package_never_imports_tools(self):
        for path in PACKAGE.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                for n in names:
                    self.assertFalse(n.startswith(("tools", "reference_calc", "score_run", "make_sample_data")),
                                     f"{path.name} imports {n}")

    def test_the_package_makes_no_network_calls(self):
        for path in PACKAGE.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for word in ("urllib", "http.client", "socket", "requests", "subprocess"):
                self.assertNotIn(f"import {word}", text, f"{path.name} imports {word}")


class TestSafeCsv(unittest.TestCase):
    def test_formula_text_is_escaped_and_numbers_are_not(self):
        self.assertEqual(safe_cell('=HYPERLINK("http://x")'), '\'=HYPERLINK("http://x")')
        self.assertEqual(safe_cell("@SUM(A1)"), "'@SUM(A1)")
        self.assertEqual(safe_cell("-1069.65"), "-1069.65")
        self.assertEqual(safe_cell("plain text"), "plain text")

    def test_no_cell_in_any_output_starts_like_a_formula(self):
        for path in Path(sample_run()["out"]).glob("*.csv"):
            with open(path, newline="", encoding="utf-8") as f:
                for row in csv.reader(f):
                    for cell in row:
                        if cell[:1] in ("=", "+", "@") or (cell[:1] == "-" and not _number(cell)):
                            self.fail(f"{path.name}: {cell!r}")


def _number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    unittest.main()
