"""Synthetic checks only. No VCDB data or network access required."""

from hashlib import sha256

import pandas as pd
import pytest

from governance import campaign_concentration_audit as audit


def fixture_files(tmp_path):
    raw, norm = tmp_path / "raw.csv", tmp_path / "normalized.csv"
    df = pd.DataFrame([
        ["a", audit.TEXT, audit.TOP, "Educational "],
        ["b", audit.TEXT.replace(" Data", "\t  Data"), audit.TOP + "; https://example.org", "Finance "],
        ["c", audit.TEXT, "NA", "Public "],
        ["d", "context", "https://example.org/MoVeIt", "Finance "],
        ["d", "Other", "NA", "Educational "],
    ], columns=audit.FIELDS)
    df.to_csv(raw, index=False)
    digest = sha256(raw.read_bytes()).hexdigest()
    df["reference"] = df.reference.replace("NA", "")
    df["source_record_id"] = [f"VCDB-{digest[:12]}-{i:06d}" for i in range(1, 6)]
    df["source_row_number"] = range(2, 7)
    df["jurisdiction"] = "United States"
    df[audit.YEAR], df[audit.MONTH], df[audit.DAY] = 2023, 6, ""
    df.to_csv(norm, index=False)
    return raw, norm, tmp_path / "reports"


def test_audit(tmp_path):
    raw, norm, out = fixture_files(tmp_path)
    before = [p.read_bytes() for p in (raw, norm)]
    reports = audit.audit(raw, norm, out)
    assert [p.read_bytes() for p in (raw, norm)] == before
    assert len(reports) == len(list(out.iterdir())) == 4
    values = reports[audit.SUMMARY].set_index("metric").value
    assert values["source_alignment"] == "PASS"
    assert values["keyword_matches"] == 4
    assert values["cluster_url_associations"] == 3
    assert values["cluster_designated_coverage_pct"] == 66.67
    assert values["partition_leakage"] == "NOT_TESTED"
    assert reports[audit.REGISTER].review_status.eq("PENDING").all()
    assert reports[audit.SCENARIOS].retained_records.tolist() == [5, 2, 2, 1]
    assert reports[audit.SCENARIOS].us_educational_2023.tolist() == [2, 1, 1, 1]
    assert sha256(audit.TOP.encode()).hexdigest() in (out / audit.SOURCES).read_text()
    assert audit.TOP not in (out / audit.SOURCES).read_text()
    first = {p.name: p.read_bytes() for p in out.iterdir()}
    audit.audit(raw, norm, out)
    assert first == {p.name: p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize("field", audit.FIELDS + ["source_record_id", "source_row_number", audit.YEAR, None])
def test_rejects_changes_before_publication(tmp_path, field):
    raw, norm, out = fixture_files(tmp_path)
    audit.audit(raw, norm, out)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    df = pd.read_csv(norm, dtype="string", keep_default_na=False)
    if field:
        df.loc[0, field] = "changed"
    else:
        df = df.iloc[1:]
    df.to_csv(norm, index=False)
    with pytest.raises(ValueError):
        audit.audit(raw, norm, out)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize("reference,expected", [
    ("none", "NO_REFERENCE"),
    ("https://example.org", "OTHER_REFERENCES_ONLY"),
    (audit.TOP + "; " + audit.TOP, "DOMINANT_ONLY"),
    (audit.TOP + " https://example.org", "DOMINANT_PLUS_OTHER"),
])
def test_dependencies(reference, expected):
    assert audit.dependency(audit.urls(reference)) == expected


@pytest.mark.parametrize("row", [2074, 2690, 6498, 10307, 10507])
def test_notes_are_bound_to_snapshot_and_key(row):
    key, category, _ = audit.NOTES[row]
    assert audit.screen(row, key, "MOVEit", "", audit.SNAPSHOT)[0] == category
    assert audit.screen(row, key, "MOVEit", "", "other")[0] == audit.OTHER
    with pytest.raises(ValueError):
        audit.screen(row, "wrong", "MOVEit", "", audit.SNAPSHOT)


def test_no_matches(tmp_path):
    raw, norm, _ = fixture_files(tmp_path)
    df, digest = audit.inputs(raw, norm)
    df["summary"], df["reference"] = "", ""
    tables = audit.calculate(df, digest)
    assert tables[audit.REGISTER].empty and tables[audit.SOURCES].empty
    assert tables[audit.SCENARIOS].retained_records.eq(5).all()


def test_synthetic_population():
    df = pd.DataFrame(index=range(11730), columns=audit.FIELDS + audit.EXTRA).fillna("")
    df["source_row_number"] = range(2, 11732)
    df["source_record_id"] = [f"VCDB-1ea4ae3d34e2-{i:06d}" for i in range(1, 11731)]
    df["incident_id"] = df.source_record_id
    df[audit.YEAR] = "2023"
    df.loc[:746, "summary"] = audit.TEXT
    df.loc[:624, "reference"] = audit.TOP
    df.loc[625:640, "reference"] = audit.TOP + "; https://example.org"
    df.loc[641:746, "reference"] = "https://example.org"
    for row in audit.NOTES:
        df.loc[row-2, "summary"] = "MOVEit mention"
    tables = audit.calculate(df, audit.SNAPSHOT)
    values = tables[audit.SUMMARY].set_index("metric").value
    assert [values[k] for k in audit.DEPENDENCIES] == [625, 16, 106, 0]
    assert values["cluster_designated_only_pct"] == 83.67
    assert values["cluster_designated_coverage_pct"] == 85.81
    assert tables[audit.SCENARIOS].retained_records.tolist() == [11730, 10983, 10982, 10978]
