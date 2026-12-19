"""Isolated regression tests for date precision and evidence integrity."""

import hashlib

import pandas as pd
import pytest

from governance import temporal_precision_audit as audit


@pytest.mark.parametrize("parts,expected", [
    ((2024, 2, 29), "DAY_PRECISION"),
    ((2000, 2, 29), "DAY_PRECISION"),
    ((1900, 2, 29), "INVALID_CALENDAR_DATE"),
    ((2023, 6, None), "MONTH_PRECISION"),
    ((2023, None, None), "YEAR_PRECISION"),
    ((None, None, None), "UNKNOWN_PRECISION"),
    ((None, 5, 1), "INCONSISTENT_COMPONENTS"),
    ((2023, None, 15), "INCONSISTENT_COMPONENTS"),
    ((2023, 13, None), "INVALID_CALENDAR_DATE"),
    ((2023, 4, 31), "INVALID_CALENDAR_DATE"),
    ((2023, 0, 1), "INVALID_CALENDAR_DATE"),
    ((2023, 5, 0), "INVALID_CALENDAR_DATE"),
])
def test_classification(parts, expected):
    category, reason, value = audit.classify(*parts)
    assert category == expected
    assert bool(value) == (category == "DAY_PRECISION")
    assert bool(reason) == (category in audit.CLASSES[3:])


@pytest.fixture
def files(tmp_path):
    raw = tmp_path / "vcdb.csv"
    normalized = tmp_path / "vcdb_normalized.csv"
    out = tmp_path / "reports"
    dates = [
        ("2024", "2", "29"), ("2023", "6", "NA"), ("2018", "NA", "NA"),
        ("2017", "NA", "15"), ("2017", "NA", "23"), ("2016", "NA", "6"),
        ("2022", "2", "29"), ("2018", "2", "29"),
    ]
    frame = pd.DataFrame(dates, columns=audit.PARTS)
    frame["incident_id"] = ["shared", "shared"] + [f"I{i}" for i in range(6)]
    frame.to_csv(raw, index=False)
    fp = hashlib.sha256(raw.read_bytes()).hexdigest()[:12]
    for col in audit.PARTS[1:]:
        frame[col] = frame[col].map(lambda v: "" if v == "NA" else v + ".0")
    frame["source_row_number"] = range(2, 10)
    frame["source_record_id"] = [f"VCDB-{fp}-{i:06d}" for i in range(1, 9)]
    frame["incident_date"] = ["2024-02-29"] + [""] * 7
    frame.to_csv(normalized, index=False)
    return raw, normalized, out


def test_preserves_partial_dates_and_reports_five_source_anomalies(files):
    raw, normalized, out = files
    before = [p.read_bytes() for p in (raw, normalized)]
    audit.audit(*files)
    assert before == [p.read_bytes() for p in (raw, normalized)]
    metrics = pd.read_csv(out / audit.SUMMARY, dtype=str).set_index("metric")
    assert metrics.index.is_unique
    assert metrics.loc[list(audit.CLASSES), "value"].tolist() == list("111320")
    assert metrics.at["missing_complete_date", "value"] == "7"
    assert metrics.at["exception_record_count", "value"] == "5"
    assert metrics.at["exception_review", "value"] == "PENDING"
    assert metrics.at["source_sha256", "value"] == hashlib.sha256(raw.read_bytes()).hexdigest()
    assert metrics.at["component_preservation", "validation_status"] == "PASS"
    exceptions = pd.read_csv(out / audit.EXCEPTIONS, keep_default_na=False, dtype=str)
    assert exceptions.source_row_number.tolist() == list("56789")
    assert exceptions.raw_month.tolist() == ["NA"] * 3 + ["2", "2"]
    assert exceptions.normalized_month.tolist() == [""] * 3 + ["2.0", "2.0"]
    assert exceptions.incident_date.eq("").all()


@pytest.mark.parametrize("column,value,reason", [
    ("incident_id", "other", "Identifier"),
    ("source_record_id", "bad", "Identifier"),
    ("source_row_number", "7", "Identifier"),
    ("timeline.incident.month", "7", "components differ"),
    ("timeline.incident.day", "1.5", "Non-integral"),
    ("timeline.incident.year", "bad", "Unrecognized"),
    ("incident_date", "2023-06-01", "incident_date"),
    (None, "", "unequal record counts"),
])
def test_rejects_changes_without_overwriting_evidence(files, column, value, reason):
    _, normalized, out = files
    audit.audit(*files)
    previous = {p: p.read_bytes() for p in out.glob("*.csv")}
    frame = pd.read_csv(normalized, dtype=str, keep_default_na=False)
    if column:
        frame.at[1, column] = value
    else:
        frame = frame.iloc[:-1]
    frame.to_csv(normalized, index=False)
    with pytest.raises(ValueError, match=reason):
        audit.audit(*files)
    assert previous == {p: p.read_bytes() for p in out.glob("*.csv")}
