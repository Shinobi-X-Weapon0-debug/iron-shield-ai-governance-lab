"""Synthetic tests for source alignment, mapping and review-only spelling proposals."""

import hashlib

import pandas as pd
import pytest

from governance import industry_label_integrity_audit as audit


def make_files(tmp_path, labels):
    raw, normalized = tmp_path / "raw.csv", tmp_path / "normalized.csv"
    # Shared incident IDs are allowed. Source record IDs remain unique.
    df = pd.DataFrame({"incident_id": ["shared"] * len(labels), audit.LABEL: labels})
    df.to_csv(raw, index=False)
    prefix = hashlib.sha256(raw.read_bytes()).hexdigest()[:12]
    df["source_record_id"] = [f"VCDB-{prefix}-{i+1:06d}" for i in range(len(labels))]
    df["source_row_number"] = range(2, len(labels) + 2)
    df.to_csv(normalized, index=False)
    return raw, normalized, tmp_path / "reports"


def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def test_mapping_and_review(tmp_path):
    labels = ["Finance ", "Finance ", "Unknown", "Accomodation ", "Other Services "]
    raw, normalized, out = make_files(tmp_path, labels)
    before = [p.read_bytes() for p in (raw, normalized)]
    audit.audit(raw, normalized, out)
    assert before == [p.read_bytes() for p in (raw, normalized)]
    report = read(out / audit.SUMMARY).set_index("metric")
    assert report.index.is_unique
    assert report.at["unknown_after_trimming", "value"] == "1"
    assert report.at["records_changed_by_trimming", "value"] == "4"
    assert report.at["taxonomy_review", "value"] == "PENDING"
    assert report.at["taxonomy_review", "validation_status"] == "OBSERVED"
    assert report.at["category_collisions", "validation_status"] == "PASS"
    assert report.at["source_sha256", "value"] == hashlib.sha256(raw.read_bytes()).hexdigest()
    mapping = read(out / audit.MAPPING).set_index("original_label")
    assert mapping.at["Finance ", "record_count"] == "2"
    assert mapping.at["Finance ", "original_label_escaped"] == "'Finance '"
    assert mapping.at["Other Services ", "trimmed_label"] == "Other Services"
    assert mapping.at["Accomodation ", "trimmed_label"] == "Accomodation"
    assert mapping.at["Unknown", "proposal_status"] == "NO_PROPOSAL"
    pending = read(out / audit.EXCEPTIONS)
    assert pending.source_row_number.tolist() == ["5"]
    assert pending.source_record_id.tolist() == [read(normalized).iloc[3].source_record_id]
    assert pending.original_label.tolist() == ["Accomodation "]
    assert pending.proposed_canonical_label.tolist() == ["Accommodation"]
    assert pending.review_status.tolist() == ["PENDING"]


@pytest.mark.parametrize("label,expected", [
    ("NA", "NA"), (" Other  Services ", "Other  Services"),
    ("Finance\t", "Finance"), ("\u00a0Real Estate ", "Real Estate"),
    ("Healthcare", "Healthcare"), ("Unknown", "Unknown"),
])
def test_only_boundary_whitespace_is_removed(tmp_path, label, expected):
    files = make_files(tmp_path, [label])
    audit.audit(*files)
    mapping = read(files[2] / audit.MAPPING)
    assert mapping.trimmed_label.tolist() == [expected]
    assert int(mapping.at[0, "characters_removed_per_record"]) == len(label) - len(expected)
    assert read(files[2] / audit.EXCEPTIONS).empty


@pytest.mark.parametrize("labels,reason", [
    ([], "Empty input"), ([""], "Blank industry"),
    (["   "], "Blank industry"), (["Finance", "Finance "], "Category collision"),
    ([" Health", "Health "], "Category collision"),
])
def test_unsafe_mappings_stop_before_publication(tmp_path, labels, reason):
    files = make_files(tmp_path, labels)
    with pytest.raises(ValueError, match=reason):
        audit.audit(*files)
    assert not files[2].exists()


@pytest.mark.parametrize("field,value,reason", [
    ("source_record_id", "wrong", "Identifier"),
    ("source_row_number", "3", "Identifier"),
    ("incident_id", "different", "Identifier"),
    (audit.LABEL, "Finance", "Industry label mismatch"),
    (None, "", "unequal record counts"),
])
def test_rejects_changes_before_replacing_reports(tmp_path, field, value, reason):
    raw, normalized, out = make_files(tmp_path, ["Finance ", "Retail "])
    audit.audit(raw, normalized, out)
    previous = {p: p.read_bytes() for p in out.glob("*.csv")}
    df = read(normalized)
    if field is None:
        df = df.iloc[:-1]
    else:
        df.at[0, field] = value
    df.to_csv(normalized, index=False)
    with pytest.raises(ValueError, match=reason):
        audit.audit(raw, normalized, out)
    assert previous == {p: p.read_bytes() for p in out.glob("*.csv")}


def test_proposal_does_not_merge_existing_spelling(tmp_path):
    files = make_files(tmp_path, ["Accomodation ", "Accommodation ", "Accomodation "])
    _, mapping, pending = audit.audit(*files)
    assert set(mapping.trimmed_label) == {"Accomodation", "Accommodation"}
    assert pending.source_row_number.tolist() == ["2", "4"]
