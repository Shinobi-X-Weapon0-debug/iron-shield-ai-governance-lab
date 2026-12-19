"""The diagnostic must preserve the existing complete-date contract."""
import csv
import hashlib

import pytest

from governance import feature_preprocessing_audit as a


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def sample(tmp_path):
    raw, source = tmp_path/"raw.csv", tmp_path/"norm.csv"
    fields = ["incident_id", a.LABEL, *a.temporal.PARTS]
    rows = [
        ["same", "Finance ", "2024", "2", "29"],
        ["same", "Accomodation ", "2023", "6", ""],
        ["three", "Unknown", "2022", "", ""],
        ["four", "Public ", "2018", "2", "29"],
        ["five", "Finance ", "2017", "", "15"],
        ["six", "Other  Services ", "", "", ""],
    ]
    write(raw, [fields, *rows])
    prefix = hashlib.sha256(raw.read_bytes()).hexdigest()[:12]
    links = [*fields, "source_record_id", "source_row_number", "jurisdiction", a.CODE,
             "incident_date", "summary", "duplicate_incident_id", "incident_status"]
    values = [[*row, f"VCDB-{prefix}-{i-1:06d}", i, "Unassigned", "0012",
               "2024-02-29" if i == 2 else "", "private text", i <= 3, "Confirmed"]
              for i, row in enumerate(rows, 2)]
    write(source, [links, *values])
    return raw, source, tmp_path/"evidence"


@pytest.mark.parametrize("parts,expected", [
    ((2024, 2, 29), ("2024", "2", "1", "3")),
    ((2024, 12, 31), ("2024", "12", "4", "1")),
    ((2023, 6, None), ("2023", "6", "2", "")),
    ((2023, 7, None), ("2023", "7", "3", "")),
    ((2023, None, None), ("2023", "", "", "")),
    ((None, None, None), ("",)*4),
    ((None, 2, 2), ("",)*4),
    ((2018, 2, 29), ("",)*4),
    ((2023, 13, None), ("",)*4),
    ((2017, None, 15), ("",)*4),
])
def test_precision(parts, expected):
    assert a.preview(*parts)[2] == expected


def test_integrated_pipeline(tmp_path):
    raw, source, out = sample(tmp_path)
    inputs = raw.read_bytes(), source.read_bytes()
    tables = a.audit(raw, source, out)
    values = {r[0]: r[1] for r in tables[a.SUMMARY][1]}
    assert values["records"] == 6
    assert values["industry_code_value_changes"] == 0
    assert values["spelling_retained"] == values["unknown_industry"] == 1
    assert values["trimmed_records"] == 5
    assert values["feature_activation"] == "DISABLED"
    fields = tables[a.LINEAGE][1]
    assert [r[3:6] for r in fields] == [(6, 6, 0)]*2 + [(1, 3, 2), (1, 2, 1), (1, 2, 1), (1, 1, 0)]
    assert all(r[6] == "DIAGNOSTIC_ONLY" for r in fields)
    before = {p.name:p.read_bytes() for p in out.iterdir()}
    assert set(before) == {a.LINEAGE, a.SUMMARY}
    assert b"private text" not in b"".join(before.values())
    assert b"VCDB-" not in b"".join(before.values())
    a.audit(raw, source, out)
    assert before == {p.name:p.read_bytes() for p in out.iterdir()}
    assert inputs == (raw.read_bytes(), source.read_bytes())


@pytest.mark.parametrize("field", ["incident_id", "source_record_id", "summary", "incident_status",
                                    "security_incident.Confirmed", "victim.industry", "reference"])
def test_reject_candidate(tmp_path, field):
    raw, source, _ = sample(tmp_path)
    folder = tmp_path/"sandbox"
    folder.mkdir()
    manifest = a.run_copy(source, folder)
    manifest["candidate_model_fields"].append(field)
    with pytest.raises(ValueError, match="Candidate"):
        a.check_manifest(manifest, a.digest(source))


@pytest.mark.parametrize("field,value", [
    ("source_record_id", "bad"), ("source_row_number", "10"), ("incident_id", "bad"),
    ("timeline.incident.year", "2020"), ("timeline.incident.day", "1.5"),
    ("incident_date", "2024-02-28"), (a.LABEL, "Finance"),
])
def test_reports_survive_bad_inputs(tmp_path, field, value):
    raw, source, out = sample(tmp_path)
    a.audit(raw, source, out)
    before = {p.name:p.read_bytes() for p in out.iterdir()}
    with source.open(newline="") as f:
        rows = list(csv.reader(f))
    rows[1][rows[0].index(field)] = value
    write(source, rows)
    with pytest.raises(ValueError):
        a.audit(raw, source, out)
    assert before == {p.name:p.read_bytes() for p in out.iterdir()}


def test_literal_na_code_reported(tmp_path):
    raw, source, out = sample(tmp_path)
    source.write_text(source.read_text().replace(",0012,", ",NA,"))
    result = a.audit(raw, source, out)
    assert ("industry_code_preservation", "REVIEW_REQUIRED", "REVIEW_REQUIRED") in result[a.SUMMARY][1]
