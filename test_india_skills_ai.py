"""Offline tests for india_skills_ai. No network access is needed.

Run: python -m unittest test_india_skills_ai
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import unittest
import zipfile
from unittest import mock

import india_skills_ai as app

HEADING = ["ISCO_08", "mean_score_2025", "SD_2025", "potential25"]


def workbook(rows: list[list[str]], sheet: str = "sheet1") -> bytes:
    """Build a minimal .xlsx file that uses inline strings."""
    body = ""
    for number, row in enumerate(rows, start=1):
        cells = "".join(
            f'<c r="{"ABCD"[i]}{number}" t="inlineStr">'
            f"<is><t>{value}</t></is></c>"
            for i, value in enumerate(row) if value
        )
        body += f"<row>{cells}</row>"
    xml = (f'<worksheet xmlns="{app.XLSX_NS[1:-1]}">'
           f"<sheetData>{body}</sheetData></worksheet>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(f"xl/worksheets/{sheet}.xml", xml)
    return buffer.getvalue()


class OccupationTableTests(unittest.TestCase):
    """The hand-written mapping table is well formed."""

    def test_six_occupations_with_valid_codes(self) -> None:
        self.assertEqual(len(app.OCCUPATIONS), 6)
        for job in app.OCCUPATIONS:
            with self.subTest(job.name):
                self.assertRegex(job.esco_code, r"^\d{4}(\.\d+)+$")
                self.assertRegex(job.isco, r"^\d{4}$")
                self.assertRegex(job.onet_code, r"^\d{2}-\d{4}\.\d{2}$")
                self.assertTrue(0 <= job.confidence <= 1)


class FetchTests(unittest.TestCase):
    """Download failures explain themselves."""

    def test_curl_message_is_reported(self) -> None:
        failure = subprocess.CalledProcessError(
            22, "curl", stderr=b"curl: (22) error: 404")
        with mock.patch.object(app.subprocess, "run", side_effect=failure):
            with self.assertRaisesRegex(app.SourceError, "404"):
                app.fetch("https://example.invalid/x")

    def test_missing_curl(self) -> None:
        with mock.patch.object(app.subprocess, "run",
                               side_effect=FileNotFoundError):
            with self.assertRaisesRegex(app.SourceError, "curl"):
                app.fetch("https://example.invalid/x")


class TitleTests(unittest.TestCase):
    """ESCO and O*NET replies are checked before use."""

    def test_esco_title(self) -> None:
        reply = json.dumps({"code": "2512.4", "title": "software developer"})
        self.assertEqual(app.parse_esco_title(reply.encode(), "2512.4"),
                         "software developer")

    def test_esco_wrong_code(self) -> None:
        reply = json.dumps({"code": "2512.3", "title": "software architect"})
        with self.assertRaisesRegex(app.SourceError, "2512.3"):
            app.parse_esco_title(reply.encode(), "2512.4")

    def test_esco_not_json(self) -> None:
        with self.assertRaises(app.SourceError):
            app.parse_esco_title(b"<html>", "2512.4")

    def test_onet_title_unescapes_entities(self) -> None:
        page = b"<title>11-1111.00 - A &amp; B</title>"
        self.assertEqual(app.parse_onet_title(page, "11-1111.00"), "A & B")

    def test_onet_page_without_title(self) -> None:
        with self.assertRaisesRegex(app.SourceError, "no title"):
            app.parse_onet_title(b"<html>blocked</html>", "15-1252.00")

    def test_onet_wrong_code(self) -> None:
        with self.assertRaises(app.SourceError):
            app.parse_onet_title(b"<title>Error</title>", "15-1252.00")


class IloTests(unittest.TestCase):
    """The workbook parser."""

    def test_reads_scores_and_skips_blank_codes(self) -> None:
        payload = workbook([HEADING, ["2512", "0.5", "0.1", "G3"],
                            ["", "0.9", "0.1", "G4"]])
        self.assertEqual(app.parse_ilo_xlsx(payload),
                         {"2512": app.IloScore(0.5, 0.1, "G3")})

    def test_sheet_need_not_be_named_sheet1(self) -> None:
        payload = workbook([HEADING, ["4132", "0.7", "0.0", "G4"]], "sheet7")
        self.assertIn("4132", app.parse_ilo_xlsx(payload))

    def test_missing_columns(self) -> None:
        with self.assertRaisesRegex(app.SourceError, "columns"):
            app.parse_ilo_xlsx(workbook([["other"], ["1"]]))

    def test_missing_score(self) -> None:
        with self.assertRaises(app.SourceError):
            app.parse_ilo_xlsx(workbook([HEADING, ["2512"]]))

    def test_not_a_zip(self) -> None:
        with self.assertRaises(app.SourceError):
            app.parse_ilo_xlsx(b"<html>")


class EloundouTests(unittest.TestCase):
    """The CSV parser."""

    def test_reads_both_beta_scores(self) -> None:
        payload = (b"O*NET-SOC Code,human_rating_beta,dv_rating_beta\n"
                   b"15-1252.00,0.4,0.8\n")
        self.assertEqual(app.parse_eloundou_csv(payload),
                         {"15-1252.00": app.BetaScore(0.4, 0.8)})

    def test_missing_column(self) -> None:
        with self.assertRaises(app.SourceError):
            app.parse_eloundou_csv(b"O*NET-SOC Code\n15-1252.00\n")


class StatisticsTests(unittest.TestCase):
    """Ranking and correlation."""

    def test_tied_values_share_a_rank(self) -> None:
        self.assertEqual(app.ranks([5, 5, 1]), [2.5, 2.5, 1.0])

    def test_perfect_and_reversed(self) -> None:
        self.assertAlmostEqual(app.spearman([1, 2, 3], [4, 5, 6]), 1.0)
        self.assertAlmostEqual(app.spearman([1, 2, 3], [6, 5, 4]), -1.0)

    def test_constant_input_is_undefined(self) -> None:
        self.assertIsNone(app.spearman([1, 1, 1], [1, 2, 3]))

    def test_unequal_lengths(self) -> None:
        with self.assertRaises(ValueError):
            app.spearman([1, 2], [1])


class MainTests(unittest.TestCase):
    """The entry point turns source errors into an exit code."""

    def test_source_error_gives_exit_code_1(self) -> None:
        errors = io.StringIO()
        with mock.patch.object(app, "fetch",
                               side_effect=app.SourceError("offline")):
            with contextlib.redirect_stderr(errors):
                self.assertEqual(app.main(), 1)
        self.assertEqual(errors.getvalue(), "error: offline\n")


if __name__ == "__main__":
    unittest.main()
