"""India occupations -> ESCO / O*NET-SOC, with two AI-exposure measures.

Needs Python 3.9+ and curl. No third-party packages.
Run:    python india_skills_ai.py
Tests:  python -m unittest test_india_skills_ai

The mappings and confidences in OCCUPATIONS are judgements. Titles and
scores are read from the sources. ESCO is pinned to a release and the two
score files to a commit. O*NET OnLine is a live website and cannot be pinned.

Sources
  ESCO v1.2.1   https://ec.europa.eu/esco/api
  O*NET OnLine  https://www.onetonline.org
  ILO           Gmyrek et al. 2025, Working Paper 140 (scores by ISCO-08)
                https://github.com/pgmyrek/2025_GenAI_scores_ISCO08
  Eloundou et al. 2023, "GPTs are GPTs" (scores by O*NET-SOC)
                https://github.com/openai/GPTs-are-GPTs
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from typing import NamedTuple

ESCO_API = "https://ec.europa.eu/esco/api"
# Without this the API served an older release with different codes.
ESCO_VERSION = "v1.2.1"
ESCO_URI = "http://data.europa.eu/esco/occupation/"
ONET_URL = "https://www.onetonline.org/link/summary/"
ILO_URL = (
    "https://raw.githubusercontent.com/pgmyrek/2025_GenAI_scores_ISCO08/"
    "ce5fc25c2a0db2757c5bfa797c4cfc8b408431ea/"
    "Final_Scores_ISCO08_Gmyrek_et_al_2025.xlsx"
)
ELOUNDOU_URL = (
    "https://raw.githubusercontent.com/openai/GPTs-are-GPTs/"
    "0471612fef3cc22b74fb884d27bff9dbd3770582/data/occ_level.csv"
)
XLSX_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ILO_COLUMNS = {"ISCO_08", "mean_score_2025", "SD_2025", "potential25"}


class SourceError(RuntimeError):
    """A source could not be read, or did not contain what was expected."""


class Occupation(NamedTuple):
    """One Indian occupation and the codes chosen for it."""

    name: str
    esco_code: str
    esco_id: str  # last part of the ESCO concept URI
    isco: str  # ISCO-08 group of the job as described
    onet_code: str
    confidence: float  # judgement from 0 to 1, not a measured probability


class IloScore(NamedTuple):
    """ILO 2025 exposure of one ISCO-08 group."""

    mean: float
    sd: float
    category: str


class BetaScore(NamedTuple):
    """Eloundou et al. beta exposure of one O*NET-SOC occupation."""

    human: float
    gpt4: float


OCCUPATIONS = (
    Occupation("Software developer", "2512.4",
               "f2b15a0e-e65a-438a-affb-29b9d50b77d1",
               "2512", "15-1252.00", 0.90),
    Occupation("Primary school teacher", "2341.1",
               "03d79393-7b30-4159-945b-01963eddd302",
               "2341", "25-2021.00", 0.95),
    Occupation("Auto-rickshaw driver", "8322.7",
               "6f7c1e84-8162-4c20-a575-b57ff624eef5",
               "8321", "53-3054.00", 0.45),
    Occupation("Tailor (darzi)", "7531.5",
               "978ae3a2-0831-415a-8396-b84dde656fc5",
               "7531", "51-6052.00", 0.85),
    Occupation("Data entry operator", "4132.1",
               "6353b3e8-e8f2-4ecb-b230-186927139892",
               "4132", "43-9021.00", 0.95),
    Occupation("Agricultural labourer", "9213.1",
               "c9191f7f-28b5-4df8-991d-804c53009b83",
               "9211", "45-2092.00", 0.60),
)


def fetch(url: str) -> bytes:
    """Download a URL with curl, retrying transient failures.

    curl is used because it reads the operating system's certificate store.
    """
    command = ["curl", "-sSfL", "--retry", "3", "--retry-delay", "2",
               "-m", "120", url]
    try:
        result = subprocess.run(command, capture_output=True, check=True)
    except FileNotFoundError as error:
        raise SourceError("curl is not installed or not on PATH") from error
    except subprocess.CalledProcessError as error:
        reason = error.stderr.decode("utf-8", "replace").strip()
        raise SourceError(f"download failed for {url}: {reason}") from error
    return result.stdout


def parse_esco_title(payload: bytes, code: str) -> str:
    """Return the title in an ESCO reply, if the reply has the given code."""
    try:
        data = json.loads(payload)
        found, title = data["code"], data["title"]
    except (ValueError, KeyError, TypeError) as error:
        raise SourceError(f"unexpected ESCO reply for {code}") from error
    if found != code:
        raise SourceError(f"ESCO gives code {found}, expected {code}")
    return title


def esco_title(occupation: Occupation) -> str:
    """Read the ESCO title of an occupation and confirm its code."""
    query = urllib.parse.urlencode({
        "uri": ESCO_URI + occupation.esco_id,
        "language": "en",
        "selectedVersion": ESCO_VERSION,
    })
    payload = fetch(f"{ESCO_API}/resource/occupation?{query}")
    return parse_esco_title(payload, occupation.esco_code)


def parse_onet_title(page: bytes, code: str) -> str:
    """Return the occupation title from an O*NET summary page."""
    text = page.decode("utf-8", "replace")
    match = re.search(r"<title>(.*?)</title>", text, re.S)
    if match is None:
        raise SourceError(f"O*NET page for {code} has no title")
    found, separator, title = html.unescape(match[1]).strip().partition(" - ")
    if found != code or not separator:
        raise SourceError(f"O*NET code {code} not confirmed: {match[1]!r}")
    return title


def onet_title(code: str) -> str:
    """Read the title of an O*NET-SOC code from O*NET OnLine."""
    return parse_onet_title(fetch(ONET_URL + code), code)


def _cell_text(cell: ET.Element, shared: list[str]) -> str | None:
    """Return the value of one spreadsheet cell as text."""
    if cell.get("t") == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(XLSX_NS + "t"))
    value = cell.find(XLSX_NS + "v")
    if value is None or value.text is None:
        return None
    if cell.get("t") == "s":
        return shared[int(value.text)]
    return value.text


def _sheet_rows(xml: bytes, shared: list[str]) -> list[dict]:
    """Return a worksheet as a list of {column letters: text} rows."""
    rows = []
    for row in ET.fromstring(xml).iter(XLSX_NS + "row"):
        cells = {}
        for cell in row.findall(XLSX_NS + "c"):
            column = re.match("[A-Z]+", cell.get("r", ""))
            if column is None:
                raise SourceError("spreadsheet cell without a reference")
            cells[column[0]] = _cell_text(cell, shared)
        rows.append(cells)
    return rows


def parse_ilo_xlsx(payload: bytes) -> dict[str, IloScore]:
    """Return ILO scores by ISCO-08 code from the published workbook.

    The first worksheet with the needed column headings is used. Rows
    without an ISCO code are skipped.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as book:
            shared = []
            if "xl/sharedStrings.xml" in book.namelist():
                root = ET.fromstring(book.read("xl/sharedStrings.xml"))
                shared = [
                    "".join(t.text or "" for t in item.iter(XLSX_NS + "t"))
                    for item in root.iter(XLSX_NS + "si")
                ]
            sheets = sorted(
                name for name in book.namelist()
                if name.startswith("xl/worksheets/") and name.endswith(".xml")
            )
            for name in sheets:
                rows = _sheet_rows(book.read(name), shared)
                if rows and ILO_COLUMNS <= set(rows[0].values()):
                    return _ilo_from_rows(rows)
    except (zipfile.BadZipFile, ET.ParseError, ValueError,
            IndexError, TypeError) as error:
        message = f"could not read the ILO workbook: {error}"
        raise SourceError(message) from error
    raise SourceError("ILO workbook has no sheet with the expected columns")


def _ilo_from_rows(rows: list[dict]) -> dict[str, IloScore]:
    """Turn worksheet rows (heading row first) into scores by ISCO code."""
    heading = rows[0]
    scores = {}
    for row in rows[1:]:
        record = {heading[col]: val for col, val in row.items()
                  if col in heading}
        code = record.get("ISCO_08")
        if not code:
            continue
        scores[code.split(".")[0]] = IloScore(
            float(record.get("mean_score_2025")),
            float(record.get("SD_2025")),
            record.get("potential25") or "",
        )
    return scores


def parse_eloundou_csv(payload: bytes) -> dict[str, BetaScore]:
    """Return beta scores by O*NET-SOC code from occ_level.csv."""
    try:
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8")))
        return {
            row["O*NET-SOC Code"]: BetaScore(
                float(row["human_rating_beta"]),
                float(row["dv_rating_beta"]),
            )
            for row in reader
        }
    except (KeyError, ValueError, TypeError) as error:
        raise SourceError(f"could not read occ_level.csv: {error}") from error


def ranks(values: list[float]) -> list[float]:
    """Rank values from 1, giving tied values their average rank."""
    order = sorted(values)
    return [order.index(v) + (order.count(v) + 1) / 2 for v in values]


def spearman(first: list[float], second: list[float]) -> float | None:
    """Spearman rank correlation, or None if it is undefined."""
    if len(first) != len(second):
        raise ValueError("lists must have the same length")
    if len(set(first)) < 2 or len(set(second)) < 2:
        return None
    a, b = ranks(first), ranks(second)
    mean_a, mean_b = sum(a) / len(a), sum(b) / len(b)
    top = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    spread_a = sum((x - mean_a) ** 2 for x in a)
    spread_b = sum((y - mean_b) ** 2 for y in b)
    return top / (spread_a * spread_b) ** 0.5


def _format_correlation(value: float | None) -> str:
    """Format a correlation for printing."""
    return "n/a" if value is None else f"{value:.2f}"


def report() -> None:
    """Fetch every source and print the mapping table."""
    ilo = parse_ilo_xlsx(fetch(ILO_URL))
    betas = parse_eloundou_csv(fetch(ELOUNDOU_URL))
    ilo_means, human, gpt4 = [], [], []
    for job in OCCUPATIONS:
        if job.isco not in ilo:
            raise SourceError(f"no ILO score for ISCO-08 {job.isco}")
        if job.onet_code not in betas:
            raise SourceError(f"no Eloundou score for {job.onet_code}")
        score, beta = ilo[job.isco], betas[job.onet_code]
        ilo_means.append(score.mean)
        human.append(beta.human)
        gpt4.append(beta.gpt4)
        print(f"\n{job.name}  (confidence {job.confidence})")
        print(f"  ESCO  {job.esco_code}  {esco_title(job)}"
              f"   | job's ISCO-08 group: {job.isco}")
        print(f"  O*NET {job.onet_code}  {onet_title(job.onet_code)}")
        print(f"  ILO 2025: mean {score.mean:.2f}, SD {score.sd:.2f},"
              f" {score.category}")
        print(f"  Eloundou beta: human {beta.human:.2f},"
              f" GPT-4 {beta.gpt4:.2f}")
    print("\nRank agreement across the six occupations"
          " (Spearman, n=6, indicative only)")
    print("  ILO vs Eloundou human:"
          f" {_format_correlation(spearman(ilo_means, human))}")
    print("  ILO vs Eloundou GPT-4:"
          f" {_format_correlation(spearman(ilo_means, gpt4))}")


def main() -> int:
    """Run the report and return a process exit code."""
    try:
        report()
    except SourceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
