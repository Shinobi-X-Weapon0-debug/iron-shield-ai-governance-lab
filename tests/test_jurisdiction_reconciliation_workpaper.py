"""Regression tests for the IRON SHIELD jurisdiction workpaper."""

import pandas as pd
import pytest

from governance import jurisdiction_reconciliation_workpaper as audit


@pytest.fixture
def case(tmp_path, monkeypatch):
    """Keep every input and output, including any pre-existing report, isolated."""
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    monkeypatch.setattr(audit, "GOVERNANCE", tmp_path)
    for name in ("COVERAGE_FILE", "REGISTER_FILE", "EXCEPTIONS_FILE",
                 "NORMALIZED_FILE", "OUTPUT_FILE"):
        monkeypatch.setattr(audit, name, tmp_path / getattr(audit, name).name)

    coverage = {
        "raw_record_count": 3,
        "normalized_record_count": 3,
        "excluded_only_record_count": 1,
        "mixed_country_record_count": 1,
        "records_with_any_excluded_flag": 2,
        "excluded_codes_with_observed_records": 2,
    }
    # Two exceptions legitimately share an incident ID. Their source IDs differ.
    # Reverse their order to exercise key-based matching across a non-exception row.
    return {
        "coverage": pd.DataFrame(coverage.items(), columns=["metric", "value"]),
        "register": pd.DataFrame({
            "country_code": ["NO", "Unknown", "CA"],
            "has_observed_records": [True, True, False],
        }),
        "normalized": pd.DataFrame({
            "source_row_number": [2, 3, 4],
            "source_record_id": ["R1", "R2", "R3"],
            "incident_id": ["I1", "I2", "I1"],
            "jurisdiction": ["United States", "Singapore", "Unassigned"],
        }),
        "exceptions": pd.DataFrame({
            "source_row_number": [4, 2],
            "source_record_id": ["R3", "R1"],
            "source_incident_id": ["I1", "I1"],
            "record_classification": ["EXCLUDED_ONLY", "MIXED_INCLUDED_AND_EXCLUDED"],
            "included_country_codes": ["", "US"],
            "excluded_country_codes": ["Unknown", "NO"],
            "normalized_jurisdiction": ["Unassigned", "United States"],
        }),
    }


def write_inputs(case):
    for key, frame in case.items():
        frame.to_csv(getattr(audit, key.upper() + "_FILE"), index=False)


def expect_rejection(case, reason):
    write_inputs(case)
    previous = b"existing workpaper\n"
    audit.OUTPUT_FILE.write_bytes(previous)
    with pytest.raises(ValueError, match=reason):
        audit.main()
    assert audit.OUTPUT_FILE.read_bytes() == previous


def test_reconciles_by_source_row_and_reports_controls(case):
    write_inputs(case)
    audit.main()
    report = pd.read_csv(audit.OUTPUT_FILE, dtype=str, keep_default_na=False)
    rows = report.set_index("metric")
    assert rows.index.is_unique
    assert len(rows) == 26
    controls = {
        "record_count_reconciliation": "PASS",
        "indicator_reconciliation": "PASS",
        "blank_register_codes": "0",
        "unmatched_exception_records": "0",
        "source_record_id_mismatches": "0",
        "source_incident_id_mismatches": "0",
        "normalized_jurisdiction_mismatches": "0",
        "record_level_reconciliation": "PASS",
        "overall_reconciliation_status": "PASS",
    }
    assert rows.loc[rows.validation_status == "PASS", "value"].to_dict() == controls
    assert rows.drop(index=list(controls)).validation_status.eq("OBSERVED").all()
    assert rows.evidence_references.str.contains(
        "data/processed/vcdb_normalized.csv", regex=False
    ).all()
    for metric, value in {
        "reconciled_exception_record_count": "2",
        "unknown_indicator_occurrences": "1",
        "mixed_record_source_row": "2",
        "mixed_record_included_codes": "US",
        "mixed_record_excluded_codes": "NO",
        "mixed_record_normalized_jurisdiction": "United States",
    }.items():
        assert rows.at[metric, "value"] == value


@pytest.mark.parametrize("table,column", [
    ("normalized", "incident_id"),
    ("normalized", "source_record_id"),
    ("exceptions", "source_incident_id"),
    ("exceptions", "source_row_number"),
])
def test_missing_identifier(case, table, column):
    case[table] = case[table].drop(columns=column)
    expect_rejection(case, "missing required columns.*" + column)


@pytest.mark.parametrize("table,column,value,reason", [
    ("normalized", "source_record_id", "R2", "duplicate source_record_id"),
    ("exceptions", "source_record_id", "R1", "duplicate source_record_id"),
    ("exceptions", "source_record_id", "  ", "blank source_record_id"),
    ("normalized", "source_row_number", 3, "duplicate source_row_number"),
    ("exceptions", "source_row_number", 2, "duplicate source_row_number"),
    ("normalized", "source_row_number", 9, "row numbering is inconsistent"),
    ("exceptions", "source_row_number", 9, "missing from normalized data"),
    ("exceptions", "source_record_id", "R9", "source_record_id reconciliation failed"),
    ("exceptions", "source_incident_id", "I9", "source_incident_id reconciliation failed"),
    ("exceptions", "normalized_jurisdiction", "Singapore", "normalized_jurisdiction reconciliation failed"),
    ("register", "country_code", "GB", "Excluded indicator reconciliation failed"),
])
def test_inconsistent_evidence(case, table, column, value, reason):
    case[table].at[0, column] = value
    expect_rejection(case, reason)


@pytest.mark.parametrize("metric,reason", [
    ("normalized_record_count", "Normalized record count differs"),
    ("raw_record_count", "Raw and normalized record counts"),
    ("excluded_only_record_count", "Excluded-only record count"),
    ("mixed_country_record_count", "Mixed-country record count"),
    ("records_with_any_excluded_flag", "Total exception record count"),
    ("excluded_codes_with_observed_records", "Observed excluded indicator count"),
])
def test_incorrect_coverage_counts(case, metric, reason):
    coverage = case["coverage"]
    coverage.loc[coverage.metric == metric, "value"] = 99
    expect_rejection(case, reason)
