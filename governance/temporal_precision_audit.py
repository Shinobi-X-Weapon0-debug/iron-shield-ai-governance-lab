"""Audit VCDB date precision without imputing, removing or editing observations."""

import hashlib
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data/raw/vcdb/vcdb.csv"
NORMALIZED_FILE = ROOT / "data/processed/vcdb_normalized.csv"
OUTPUT_DIR = ROOT / "governance"
SUMMARY = "iron_shield_temporal_precision_audit.csv"
EXCEPTIONS = "iron_shield_temporal_record_exceptions.csv"
PARTS = ["timeline.incident." + part for part in ("year", "month", "day")]
CLASSES = ("DAY_PRECISION", "MONTH_PRECISION", "YEAR_PRECISION",
           "INCONSISTENT_COMPONENTS", "INVALID_CALENDAR_DATE", "UNKNOWN_PRECISION")
EXCEPTION_FIELDS = [
    "source_row_number", "source_record_id", "source_incident_id",
    "raw_year", "raw_month", "raw_day", "normalized_year", "normalized_month",
    "normalized_day", "incident_date", "classification", "reason", "source_sha256",
]


def component(value):
    token = value.strip()
    if token in ("", "NA"):
        return None
    try:
        number = Decimal(token)
    except InvalidOperation as exc:
        raise ValueError(f"Unrecognized date component {token!r}") from exc
    if not number.is_finite() or number != number.to_integral_value():
        raise ValueError(f"Non-integral date component {token!r}")
    return int(number)


def classify(year, month, day):
    """Return a mutually exclusive precision, reason and expected ISO date."""
    if year is None:
        if month is None and day is None:
            return "UNKNOWN_PRECISION", "All date components missing", ""
        return "INCONSISTENT_COMPONENTS", "Missing year with month or day present", ""
    if not 1 <= year <= 9999:
        return "INVALID_CALENDAR_DATE", "Year outside calendar range", ""
    if month is None:
        if day is not None:
            return "INCONSISTENT_COMPONENTS", "Day present without month", ""
        return "YEAR_PRECISION", "", ""
    if not 1 <= month <= 12:
        return "INVALID_CALENDAR_DATE", "Month outside 1 to 12", ""
    if day is None:
        return "MONTH_PRECISION", "", ""
    try:
        exact = date(year, month, day)
    except (ValueError, OverflowError):
        return "INVALID_CALENDAR_DATE", "Day invalid for this year and month", ""
    return "DAY_PRECISION", "", exact.isoformat()


def read_fields(path, columns):
    frame = pd.read_csv(path, usecols=columns, dtype="string", keep_default_na=False)
    return frame[columns]


def audit(raw_file, normalized_file, output_dir):
    with raw_file.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    raw = read_fields(raw_file, ["incident_id", *PARTS])
    normalized = read_fields(normalized_file, [
        "incident_id", *PARTS, "source_row_number", "source_record_id", "incident_date"
    ])
    if raw.empty or len(raw) != len(normalized):
        raise ValueError("Empty input or unequal record counts")

    counts = Counter()
    anomalies = []
    missing = Counter()
    rows = zip(raw.itertuples(index=False, name=None),
               normalized.itertuples(index=False, name=None), strict=True)
    for number, (source, target) in enumerate(rows, start=2):
        incident, *original = source
        target_id, *converted, row, record, saved = target
        expected_record = f"VCDB-{digest[:12]}-{number - 1:06d}"
        if row != str(number) or record != expected_record or target_id != incident:
            raise ValueError(f"Identifier or row mismatch at source row {number}")
        try:
            parts = tuple(map(component, original))
            if parts != tuple(map(component, converted)):
                raise ValueError("Raw and normalized components differ")
        except ValueError as exc:
            raise ValueError(f"Source row {number} - {exc}") from exc
        category, reason, expected = classify(*parts)
        if saved != expected:
            raise ValueError(f"Unexpected incident_date at source row {number}: "
                             f"expected {expected!r}, found {saved!r}")
        counts[category] += 1
        for name, value in zip(("year", "month", "day"), parts):
            missing[name] += int(value is None)
        missing["complete_date"] += int(not saved)
        if reason:
            anomalies.append([row, record, incident, *original, *converted,
                              saved, category, reason, digest])

    n = len(raw)
    if sum(counts.values()) != n or counts["DAY_PRECISION"] + missing["complete_date"] != n:
        raise ValueError("Precision totals do not reconcile")
    metrics = [
        ("source_sha256", digest, "OBSERVED"),
        ("raw_record_count", n, "OBSERVED"),
        ("normalized_record_count", len(normalized), "OBSERVED"),
        *((key, counts[key], "OBSERVED") for key in CLASSES),
        *((f"missing_{key}", value, "OBSERVED") for key, value in missing.items()),
        ("exception_record_count", len(anomalies), "OBSERVED"),
        ("record_count_reconciliation", "PASS", "PASS"),
        ("row_and_identifier_alignment", "PASS", "PASS"),
        ("component_preservation", "PASS", "PASS"),
        ("derived_date_consistency", "PASS", "PASS"),
        ("precision_reconciliation", "PASS", "PASS"),
        ("exception_review", "PENDING" if anomalies else "NONE", "OBSERVED"),
    ]
    report = pd.DataFrame(metrics, columns=["metric", "value", "validation_status"])
    report["evidence_references"] = f"{raw_file.name} | {normalized_file.name}"
    exceptions = pd.DataFrame(anomalies, columns=EXCEPTION_FIELDS)
    # Finish validation and render both files before replacing existing evidence.
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as folder:
        stage = Path(folder)
        report.to_csv(stage / SUMMARY, index=False)
        exceptions.to_csv(stage / EXCEPTIONS, index=False)
        for name in (EXCEPTIONS, SUMMARY):
            (stage / name).replace(output_dir / name)
    return report, exceptions


if __name__ == "__main__":
    summary, exceptions = audit(RAW_FILE, NORMALIZED_FILE, OUTPUT_DIR)
    print(summary.drop(columns="evidence_references").to_string(index=False))
    print("Exception source rows", exceptions["source_row_number"].tolist()[:20])
    print("Outputs", OUTPUT_DIR / SUMMARY, OUTPUT_DIR / EXCEPTIONS, sep="\n")
