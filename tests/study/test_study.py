"""仅用临时目录与合成数据检查记录工具。"""
import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

SCRIPT = Path(__file__).with_name("study.py")
spec = importlib.util.spec_from_file_location("study", SCRIPT)
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


class StudyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "trial"
        study.initialise(self.folder, readers=12, seed=42)
        self.path = self.folder / "reader.csv"
        with self.path.open(encoding="utf-8-sig", newline="") as f:
            self.rows = list(csv.DictReader(f))

    def report(self):
        with self.path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, study.HEADER)
            writer.writeheader()
            writer.writerows(self.rows)
        return study.summary(self.folder)

    def test_cli_grade3(self):
        target = self.folder / "grade3"
        cli = [sys.executable, "-B", str(SCRIPT)]
        subprocess.run(cli + ["init", str(target), "--readers", "12", "--seed", "42",
                              "--group", "grade3"], check=True)
        out = subprocess.check_output(cli + ["report", str(target)])
        self.assertEqual(json.loads(out)["group"], "grade3")
        self.assertEqual(json.loads(out)["status"], "NOT_RUN")

    def test_balance_and_blind_form(self):
        for n in range(1, 20):
            key = study.design(n, 42)
            counts = Counter(key.values())
            self.assertEqual(key, study.design(n, 42))
            self.assertLessEqual(abs(counts["A"] - counts["B"]), 1)
            self.assertEqual(len(key), n)
        self.assertEqual({p.name for p in self.folder.iterdir()}, {"allocation.json", "reader.csv"})
        self.assertEqual([r["reader"] for r in self.rows], list(study.design(12, 42)))
        for row in self.rows:
            self.assertEqual({k for k, v in row.items() if v}, {"reader", "status"})
        with self.assertRaises(FileExistsError):
            study.initialise(self.folder, 6, 42)
        with self.assertRaises(ValueError):
            study.design(0, 42)

    def test_unobserved_is_not_zero(self):
        self.rows[0].update(status="MISSING")
        result = self.report()
        self.assertEqual(result["status"], "NOT_RUN")
        self.assertEqual(result["group"], "general")
        self.assertNotIn("R0001", json.dumps(result))
        for group in result["groups"].values():
            self.assertEqual(sum(group["rows"].values()), 6)
            self.assertIsNone(group["metrics"]["misunderstanding"]["serious"])
            self.assertIsNone(group["metrics"]["core"]["mean"])
            self.assertEqual(group["metrics"]["core"]["n"], 0)

    def test_independent_denominators(self):
        key = study.design(12, 42)
        rows = [row for row in self.rows if key[row["reader"]] == "B"]
        rows[0].update(status="OBSERVED", core=0, numbers="NA", payment=1, gift=0,
                       voice=4, natural=3, quality=5, transfer=0, misunderstanding=1)
        rows[1].update(status="OBSERVED", core=1, scope=1, action=1, misunderstanding=0)
        rows[2].update(status="MISSING")
        self.rows.reverse()
        result = self.report()
        self.assertEqual(result["status"], "DESCRIPTIVE_ONLY")
        self.assertEqual(result["groups"]["A"]["rows"]["OBSERVED"], 0)
        self.assertEqual(result["groups"]["B"]["rows"]["MISSING"], 1)
        m = result["groups"]["B"]["metrics"]
        self.assertEqual(m["numbers"], dict(n=0, mean=None, missing=1, na=1, partial=0, full=0))
        self.assertEqual(m["core"], dict(n=2, mean=.5, missing=0, na=0, partial=0, full=1))
        self.assertEqual(m["misunderstanding"]["minor"], 1)
        self.assertEqual(m["misunderstanding"]["serious"], 0)
        for field, score in dict(payment=1, gift=0, transfer=0, natural=3, quality=5,
                                 voice=4, scope=1, action=1).items():
            self.assertEqual(m[field]["mean"], score)

    def test_partial_and_prompt_are_separate(self):
        arm = study.design(12, 42)["R0001"]
        self.rows[0].update(status="OBSERVED", core="P", after_prompt=1,
                            uncertainty=0, misunderstanding=0)
        metrics = self.report()["groups"][arm]["metrics"]
        self.assertEqual(metrics["core"]["partial"], 1)
        self.assertEqual(metrics["core"]["mean"], 0)
        self.assertEqual(metrics["after_prompt"]["full"], 1)
        self.assertEqual(metrics["uncertainty"]["n"], 1)
        self.assertIsNone(metrics["transfer"]["mean"])
        self.rows[0].update(quality="P")
        with self.assertRaises(ValueError):
            self.report()

    def test_pause(self):
        self.rows[0].update(status="OBSERVED", quality=5, misunderstanding=2)
        self.assertEqual(self.report()["status"], "PAUSE")
        self.rows[0].update(status="BLOCKED", quality="", misunderstanding="")
        self.assertEqual(self.report()["status"], "PAUSE")

    def test_invalid_entries(self):
        for change in (dict(core=0), dict(status="MISSING", quality=2),
                       dict(status="OBSERVED", core=1), dict(status="OBSERVED", misunderstanding="NA"),
                       dict(status="OBSERVED", misunderstanding=0, core=2),
                       dict(status="OBSERVED", misunderstanding=0, voice=0),
                       dict(status="OBSERVED", misunderstanding=3)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                study.parse({**self.rows[0], **{k: str(v) for k, v in change.items()}})

    def test_missing_duplicate_or_modified_key(self):
        row = self.rows.pop()
        with self.assertRaises(ValueError):
            self.report()
        self.rows.append(self.rows[0])
        with self.assertRaises(ValueError):
            self.report()
        self.rows[-1] = row
        path = self.folder / "allocation.json"
        plan = json.loads(path.read_text(encoding="utf-8"))
        plan["assignments"]["R0001"] = "X"
        path.write_text(json.dumps(plan), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.report()


if __name__ == "__main__":
    unittest.main()
