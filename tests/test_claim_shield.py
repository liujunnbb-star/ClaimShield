"""Tests for the ClaimShield defensive-writing auditor."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "claim-shield" / "scripts" / "claim_shield.py"
spec = importlib.util.spec_from_file_location("claim_shield", SCRIPT)
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)

LIMITS = "\n\n局限性：本文仅在合成数据上验证。"


def audit_text(text, claims=None):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        draft = root / "draft.md"
        draft.write_text(text, encoding="utf-8")
        claims_file = None
        parsed = None
        if claims is not None:
            claims_file = root / "claims.json"
            claims_file.write_text(json.dumps({"claims": claims}, ensure_ascii=False), encoding="utf-8")
            parsed = cs.load_claims(claims_file)
        return cs.audit(draft, parsed, claims_file.name if claims_file else None)


def issues(report, severity=None, code=None):
    return [
        item for item in report["issues"]
        if (severity is None or item["severity"] == severity)
        and (code is None or item["code"] == code)
    ]


class ClaimShieldTests(unittest.TestCase):
    def test_absolute_words_chinese_and_english(self):
        report = audit_text(
            "本文首次提出完全方案。This is the best and only method, not a bestseller." + LIMITS
        )
        found = issues(report, "WARN", "ABSOLUTE_CLAIM")
        self.assertEqual(sorted(item["match"] for item in found), ["best", "only", "完全", "首次"])

    def test_causal_words(self):
        report = audit_text("结果证明 X 导致 Y。It proves the cause and leads to gains." + LIMITS)
        found = issues(report, "WARN", "CAUSAL_CLAIM")
        self.assertEqual(len(found), 5)

    def test_significance_with_and_without_stat(self):
        report = audit_text("结果显著。" + LIMITS)
        self.assertEqual(len(issues(report, "WARN", "SIGNIFICANCE_NO_STAT")), 1)

        report = audit_text("结果显著 (p < 0.05)。" + LIMITS)
        self.assertEqual(issues(report, "WARN", "SIGNIFICANCE_NO_STAT"), [])

        report = audit_text("The method is significantly better, 95% CI [0.1, 0.2]." + LIMITS)
        self.assertEqual(issues(report, "WARN", "SIGNIFICANCE_NO_STAT"), [])

    def test_vague_quantifiers(self):
        report = audit_text("大量实验、许多样本、很多数据，a lot of many various cases." + LIMITS)
        found = issues(report, "WARN", "VAGUE_QUANTIFIER")
        self.assertEqual(len(found), 6)

    def test_missing_limitations(self):
        report = audit_text("本文提出方法A。实验在合成数据上验证。")
        self.assertIn("MISSING_LIMITATIONS", [i["code"] for i in issues(report, "WARN")])

        for text in ("本文提出方法A。\n\n## 局限性\n仅合成数据。", "Limitations: synthetic data only.", "Future work: ..."):
            report = audit_text(text)
            self.assertEqual(issues(report, "WARN", "MISSING_LIMITATIONS"), [], text)

    def test_claims_ledger_valid_and_missing_evidence(self):
        report = audit_text(
            "本文提出方法A。",
            [
                {"id": "C1", "text": "本文提出方法A", "evidence": ["表1"]},
                {"id": "C2", "text": "本文提出方法A。", "evidence": []},
            ],
        )
        errors = issues(report, "ERROR", "CLAIM_NO_EVIDENCE")
        self.assertEqual([item["match"] for item in errors], ["C2"])
        self.assertEqual(report["summary"]["claims"], 2)
        self.assertEqual(report["summary"]["claims_found"], 2)

    def test_claim_not_found_empty_and_string_evidence(self):
        report = audit_text(
            "本文提出方法A。",
            [
                {"id": "C1", "text": "不存在的主张", "evidence": "Table 2"},
                {"id": "C2", "text": "", "evidence": ["x"]},
            ],
        )
        self.assertEqual(len(issues(report, "WARN", "CLAIM_NOT_FOUND")), 1)
        self.assertEqual(len(issues(report, "ERROR", "CLAIM_EMPTY")), 1)

    def test_punctuation_normalization(self):
        report = audit_text("本文提出方法A，并在合成数据上验证。", [{"id": "C1", "text": "本文提出方法A。", "evidence": ["表1"]}])
        self.assertEqual(issues(report, "WARN", "CLAIM_NOT_FOUND"), [])

    def test_suggestions_and_line_numbers(self):
        report = audit_text("第一行。\n本文首次提出方法。" + LIMITS)
        found = issues(report, "WARN", "ABSOLUTE_CLAIM")[0]
        self.assertEqual(found["line"], 2)
        self.assertIn("据我们所知", found["suggestion"])

    def test_html_escaping(self):
        report = audit_text("本文首次提出 <script>alert(1)</script> 方法。" + LIMITS)
        html = cs.render_html(report)
        self.assertIn("&lt;script&gt;alert(1)", html)
        self.assertNotIn("<script>alert(1)</script>", html)

    def test_clean_text(self):
        report = audit_text("本文提出方法A。实验在合成数据上验证。\n\n局限性：仅合成数据。")
        self.assertEqual(report["issues"], [])

    def test_json_report_shape(self):
        report = audit_text("本文提出方法A。\n\n局限性：仅合成数据。", [{"id": "C1", "text": "本文提出方法A。", "evidence": ["表1"]}])
        self.assertEqual(set(report), {"summary", "issues", "claims"})
        self.assertEqual(
            set(report["summary"]),
            {"errors", "warnings", "infos", "lines", "chars", "claims", "claims_found"},
        )
        self.assertEqual(report["claims"][0]["evidence"], ["表1"])

    def test_cli_exit_codes_and_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            draft = root / "draft.md"
            draft.write_text("本文提出方法A。\n\n局限性：仅合成数据。", encoding="utf-8")
            out = root / "out"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(draft), "--out", str(out)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("CLAIM SHIELD", (out / "report.html").read_text(encoding="utf-8"))
            report = json.loads((out / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["warnings"], 0)

            draft.write_text("本文首次提出方法A。\n\n局限性：仅合成数据。", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(draft), "--out", str(root / "out2")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

            claims = root / "claims.json"
            claims.write_text(json.dumps({"claims": [{"id": "C1", "text": "本文首次提出方法A。", "evidence": []}]}), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(draft), "--claims", str(claims), "--out", str(root / "out3")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_scan_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            draft = root / "draft.md"
            draft.write_text("本文首次提出方法。\n\n局限性：仅合成数据。", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "scan", str(draft)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("Issues:", proc.stdout)
            self.assertIn("ABSOLUTE_CLAIM", proc.stdout)

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(root / "missing.md")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Input error", proc.stderr)

            bad = root / "bad.json"
            bad.write_text("not json", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(draft), "--claims", str(bad), "--out", str(root / "out")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
