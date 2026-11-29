import csv
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import jira_entry as je

SCRIPT = Path(__file__).resolve().parent / "jira_entry.py"


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.csv = self.tmp / "issues.csv"
        self.fields = [dict(f) for f in je.DEFAULT_FIELDS]

    def test_multi_values_use_repeated_columns_and_round_trip(self):
        entries = [
            {"Summary": "One", "Issue Type": "Bug", "Description": "line 1\nline 2, with comma",
             "Priority": "High", "Labels": ["a", "b", "c"]},
            {"Summary": "Two", "Issue Type": "Task", "Description": "", "Priority": "Low",
             "Labels": ["x"]},
        ]
        je.save_entries(self.csv, entries, self.fields)
        rows = read_rows(self.csv)
        self.assertEqual(rows[0], ["Summary", "Issue Type", "Description", "Priority",
                                   "Labels", "Labels", "Labels"])
        self.assertEqual(rows[2][-3:], ["x", "", ""])
        self.assertEqual(je.load_entries(self.csv, self.fields), entries)

    def test_removed_field_is_kept_in_store_but_not_exported(self):
        je.save_entries(self.csv, [{"Summary": "One", "Labels": ["keep-me"]}], self.fields)
        fewer = [f for f in self.fields if f["name"] != "Labels"]
        entries = je.load_entries(self.csv, fewer)
        entries.append({"Summary": "Two"})
        je.save_entries(self.csv, entries, fewer)
        self.assertIn("keep-me", self.csv.read_text(encoding="utf-8"))

        out = self.tmp / "export.csv"
        with redirect_stdout(io.StringIO()):
            je.cmd_export(self.csv, fewer, out, clear=False)
        rows = read_rows(out)
        self.assertNotIn("Labels", rows[0])
        self.assertEqual([r[0] for r in rows[1:]], ["One", "Two"])

    def test_export_clear_empties_working_file(self):
        je.save_entries(self.csv, [{"Summary": "One"}], self.fields)
        with redirect_stdout(io.StringIO()):
            je.cmd_export(self.csv, self.fields, self.tmp / "out.csv", clear=True)
        self.assertEqual(je.load_entries(self.csv, self.fields), [])
        self.assertEqual(len(read_rows(self.tmp / "out.csv")), 2)


class ConvertTest(unittest.TestCase):
    choice = {"name": "Priority", "type": "choice", "choices": ["High", "Low"]}

    def test_choice_by_number_or_name(self):
        self.assertEqual(je.convert(self.choice, "2"), ("Low", None))
        self.assertEqual(je.convert(self.choice, "high"), ("High", None))
        self.assertIsNotNone(je.convert(self.choice, "9")[1])

    def test_multi_splits_and_dedupes(self):
        self.assertEqual(je.convert({"type": "multi"}, " a, b ,a,, ")[0], ["a", "b"])

    def test_date_and_number_validation(self):
        self.assertEqual(je.convert({"type": "date"}, "2026-12-31"), ("2026-12-31", None))
        self.assertIsNotNone(je.convert({"type": "date"}, "31/12/2026")[1])
        self.assertEqual(je.convert({"type": "number"}, "0.5"), ("0.5", None))
        self.assertIsNotNone(je.convert({"type": "number"}, "five")[1])


class CommandLineTest(unittest.TestCase):
    def test_add_saves_entry(self):
        tmp = Path(tempfile.mkdtemp())
        answers = "\n".join([
            "",            # Summary is required: blank is rejected...
            "Fix login",   # ...so it asks again
            "bug",         # Issue Type
            "Steps:",      # Description, line 1
            "1. log in",   # Description, line 2
            ".",           # end of description
            "",            # Priority: keep default (Medium)
            "auth, api",   # Labels
            "y",           # save
            "n",           # don't add another
        ]) + "\n"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--file", str(tmp / "i.csv"),
             "--fields", str(tmp / "f.json"), "add"],
            input=answers, capture_output=True, text=True, check=True)
        self.assertIn("Summary is required", result.stdout)
        rows = read_rows(tmp / "i.csv")
        self.assertEqual(rows[1], ["Fix login", "Bug", "Steps:\n1. log in", "Medium", "auth", "api"])
        self.assertTrue((tmp / "f.json").exists())


if __name__ == "__main__":
    unittest.main()
