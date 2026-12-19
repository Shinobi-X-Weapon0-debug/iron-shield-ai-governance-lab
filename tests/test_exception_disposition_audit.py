"""Synthetic PR #6 baseline for proposal-only control tests."""
import csv
import hashlib

import pytest

from governance import exception_disposition_audit as a


def save(folder, name, data):
    with (folder/a.filename(name)).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def record(i):
    return dict(source_row_number=i, source_record_id=f"VCDB-{a.RAW[:12]}-{i-1:06d}",
                review_status="PENDING", source_sha256=a.RAW)


def group_rows(sizes):
    result = []
    start = 100
    for k, size in enumerate(sizes):
        members = (8, 9) if k == 0 else (11106, 11107) if k == 1 else range(start, start+size)
        for i in members:
            result.append(dict(record(i), group_id=k+1, group_size=size,
                               classification="IDENTICAL_SOURCE_RECORDS" if k < 2 else "DISTINCT_SOURCE_RECORDS"))
        start += size
    return result


@pytest.fixture
def evidence(tmp_path):
    data = {}
    data["geographic_record_exceptions"] = [
        dict(record(i), record_classification="EXCLUDED_ONLY" if i > 2 else "MIXED_INCLUDED_AND_EXCLUDED")
        for i in range(2, 1919)]
    data["temporal_record_exceptions"] = [
        dict(record(i), classification="INCONSISTENT_COMPONENTS" if i < 10000 else "INVALID_CALENDAR_DATE")
        for i in (4520, 4594, 6518, 10583, 11216)]
    data["industry_classification_exceptions"] = [dict(review_status="OPEN_PENDING_TAXONOMY_REVIEW",
        taxonomy_validation_status="PENDING", source_verification_status="CONFIRMED_IN_ORIGINAL_VCDB")]
    data["industry_taxonomy_exceptions"] = [
        dict(record(i), trimmed_label="Accomodation", proposed_canonical_label="Accommodation")
        for i in range(2, 193)]
    labels = ["DOMINANT_NARRATIVE_CLUSTER"]*747 + ["CONTEXTUAL_REFERENCE"]*3 + [
        "CHRONOLOGY_REVIEW_REQUIRED", "ADDITIONAL_CAMPAIGN_CANDIDATE"]
    data["campaign_candidate_register"] = [dict(record(i), screening_class=v) for i, v in enumerate(labels, 2)]
    data["repeated_incident_register"] = group_rows([2, 2]+[7]*33+[6])
    data["composite_dependency_register"] = group_rows([2, 2]+[3]*12+[5])
    data["exact_duplicate_register"] = group_rows([2, 2])
    data["cross_incident_master_register"] = [
        dict(record(i), group_id=1, group_size=2, classification="DISTINCT_SOURCE_RECORDS")
        for i in (1267, 10292)]
    metrics = dict(source_sha256=a.RAW, normalized_sha256=a.NORM, simulated_splits=904,
                   records=11730, grouping_review="PENDING", model_leakage="NOT_TESTED",
                   model_training="NOT_PERFORMED", numpy_version="test", unavailable_victims=410,
                   dominant_victim_records=873, campaign_records=747, exact_duplicate_groups=2,
                   temporal_cutoffs_evaluated=4)
    data["partition_exposure_audit"] = [dict(metric=k, value=v, validation_status="OBSERVED")
                                        for k, v in metrics.items()] + [
        dict(metric=k, value="PASS", validation_status="PASS") for k in
        ("source_alignment", "input_stability", "partition_reconciliation", "group_separation")]
    for key, size in [("feature_review_evidence_register", 4), ("feature_selection_decision_register", 1659)]:
        data[key] = [dict(model_training_approval="NOT_APPROVED", approval_authority="", approval_date="",
                          reviewer_decision="PENDING", review_status="PENDING_REVIEW") for _ in range(size)]
    strategies = ["ALL_DEPENDENCIES"] + [str(i) for i in range(8)]
    data["partition_seed_results"] = [
        dict(raw_snapshot=a.RAW, normalized_snapshot=a.NORM, strategy=s, seed=i, combined=0,
             duplicate_groups_crossing=0, test=2346, campaign_test=747 if i >= 90 else 0,
             dominant_victim_test=873 if i < 9 else 0) for s in strategies for i in range(100)]
    data["partition_stability"] = [
        dict(raw_snapshot=a.RAW, normalized_snapshot=a.NORM, strategy=s,
             campaign_absent_test_runs=90, dominant_absent_test_runs=91) for s in strategies]
    for name, rows in data.items():
        save(tmp_path, name, rows)
    return tmp_path


def test_scope_and_reproduction(evidence):
    before = {p: p.read_bytes() for p in evidence.iterdir()}
    result = a.audit(evidence)
    proposals = result[a.REGISTER]
    assert len({r["finding_id"] for r in proposals}) == len(proposals) == 10
    assert all(r["formal_decision"] == "NOT_RECORDED" and r["proposal_status"] == "PENDING_REVIEW"
               and r["review_owner"] == "UNASSIGNED" for r in proposals)
    assert len(result[a.INDEX]) == len(before) == 14
    for r in result[a.INDEX]:
        assert hashlib.sha256(before[evidence/r["evidence_file"]]).hexdigest() == r["evidence_sha256"]
    assert a.audit(evidence) == result
    assert all(p.read_bytes() == content for p, content in before.items())


@pytest.mark.parametrize("name,field,value", [
    ("feature_selection_decision_register", "reviewer_decision", "APPROVED"),
    ("feature_review_evidence_register", "model_training_approval", "APPROVED"),
    ("feature_review_evidence_register", "approval_authority", "reviewer"),
    ("partition_exposure_audit", "value", "other"),
    ("partition_stability", "normalized_snapshot", "other"),
    ("partition_seed_results", "seed", "1"),
    ("partition_seed_results", "campaign_test", "747"),
    ("partition_seed_results", "combined", "1"),
    ("temporal_record_exceptions", "classification", "other"),
    ("geographic_record_exceptions", "source_row_number", "3"),
    ("industry_classification_exceptions", "taxonomy_validation_status", "APPROVED"),
    ("industry_taxonomy_exceptions", "trimmed_label", "Accommodation"),
    ("campaign_candidate_register", "review_status", "CLOSED"),
    ("campaign_candidate_register", "source_sha256", "bad"),
    ("repeated_incident_register", "group_size", "99"),
    ("composite_dependency_register", "group_id", "2"),
    ("exact_duplicate_register", "classification", "DISTINCT_SOURCE_RECORDS"),
    ("cross_incident_master_register", "source_record_id", "wrong"),
])
def test_rejects_drift(evidence, name, field, value):
    rows, _ = a.read(evidence/a.filename(name))
    rows[0][field] = value
    save(evidence, name, rows)
    with pytest.raises(ValueError):
        a.audit(evidence)
    assert not (evidence/a.REGISTER).exists()
    assert not (evidence/a.INDEX).exists()


@pytest.mark.parametrize("name", [a.INDEX, a.REGISTER])
def test_preserves_existing_work(evidence, name):
    (evidence/name).write_text("review notes")
    with pytest.raises(ValueError, match="differs"):
        a.audit(evidence)
    assert (evidence/name).read_text() == "review notes"
    assert len(list(evidence.iterdir())) == 15


@pytest.mark.parametrize("bad", ["", "a,a\n1,2\n", "a,b\n1\n", "a,b\n1,2,3\n"])
def test_invalid_csv(tmp_path, bad):
    path = tmp_path/"bad.csv"
    path.write_text(bad)
    with pytest.raises(ValueError):
        a.read(path)
