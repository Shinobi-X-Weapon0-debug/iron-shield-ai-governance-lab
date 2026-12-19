"""Synthetic snapshot with distinct collection, review and approval states."""
import csv
import hashlib
import pytest
from governance import feature_suitability_audit as a


@pytest.fixture
def tables():
    t = {name: [] for name in a.INPUTS}
    for o, status in zip(a.OBJECTIVES, a.LIMITS):
        t[a.TARGET].append(dict(objective_id=o, approval_status=status, objective_name=o,
                                approval_conditions="Independent review"))
        if o in ("OBJ-03", "OBJ-04"):
            continue
        for field in [a.GEO, a.IND] + [str(i) for i in range(551)]:
            core = (o, field) in a.CORE
            key = dict(objective_id=o, objective_name=o, field_name=field,
                       model_training_approval="NOT_APPROVED")
            spec = dict(key, feature_class="dimension", source_suitability_decision="conditional",
                        objective_feature_decision="CONDITIONAL_CORE_CANDIDATE" if core else "other")
            t[a.SPEC].append(spec)
            approval = dict(approval_authority="", approval_date="", reviewer_name="", review_date="",
                            proposed_disposition="ELIGIBLE_FOR_TECHNICAL_ASSESSMENT" if core else "other")
            t[a.SELECT].append(dict(spec, **approval, reviewer_decision="PENDING",
                                    review_status="PENDING_REVIEW"))
            if not core:
                continue
            done = o == "OBJ-01"
            review = dict(key, **approval, review_outcome="COMPLETED_PENDING_APPROVAL" if done else "PENDING")
            for d in a.QUESTIONS:
                review[d+"_status"] = "COMPLETED" if done else "PENDING"
                review[d+"_findings"] = review[d+"_evidence_reference"] = "source" if done else ""
                t[a.WORK].append(dict(key, evidence_dimension=d, evidence_findings="held",
                    evidence_references="file", evidence_collection_status="COLLECTED_PENDING_REVIEW",
                    review_outcome="PENDING"))
            t[a.REVIEW].append(review)
    for fid, _, count, unit, *_ in a.prior.FINDINGS:
        t[a.PROPOSALS].append(dict(finding_id=fid, evidence_count=str(count), count_unit=unit,
            formal_decision="NOT_RECORDED", proposal_status="PENDING_REVIEW", model_training_approval="NOT_APPROVED"))
    metrics = dict(source_sha256=a.prior.RAW, normalized_sha256=a.prior.NORM, records=11730,
        unassigned=1916, industry_categories=21, trimmed_records=11498, unknown_industry=232,
        spelling_retained=191, feature_activation="DISABLED", model_training="NOT_PERFORMED",
        review="PENDING", learned_transforms="NOT_EVALUATED")
    metrics.update({str(i): i for i in range(9)})
    t[a.PRE] = [dict(metric=m, value=str(v), validation_status="OBSERVED") for m, v in metrics.items()]
    for m in ("source_alignment manifest_exclusions analytical_schema narrative_separation "
              "baseline_temporal_values precision_coverage industry_mapping input_stability "
              "industry_code_preservation").split():
        t[a.PRE].append(dict(metric=m, value="PASS", validation_status="PASS"))
    for field, (b, p) in a.COVERAGE.items():
        t[a.LINE].append(dict(field=field, use_status="DIAGNOSTIC_ONLY", normalized_sha256=a.prior.NORM,
            proposed_rule="preview", baseline_available=str(b), preview_available=str(p),
            additional_available=str(p-b)))
    return t


def publish(folder, tables):
    for name in a.INPUTS:
        if name == a.INDEX:
            for n in (a.SELECT, a.REVIEW):
                data = (folder/a.filename(n)).read_bytes()
                tables[name].append(dict(evidence_file=a.filename(n), evidence_sha256=hashlib.sha256(data).hexdigest()))
            tables[name].extend(dict(evidence_file=str(i), evidence_sha256="unused") for i in range(12))
        rows = tables[name]
        with (folder/a.filename(name)).open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def test_reports(tmp_path, tables):
    publish(tmp_path, tables)
    detail, summary, sources = a.audit(tmp_path)
    assert (len(detail), len(summary), len(sources)) == (24, 5, 9)
    assert [r["pending_selections"] for r in summary] == [553, 553, 0, 0, 553]
    assert [r["completed_dimensions"] for r in summary] == [12, 0, 0, 0, 0]
    assert [r["pending_dimensions"] for r in summary] == [0, 12, 0, 0, 0]
    assert all(r["model_training_approval"] == "NOT_APPROVED" for r in detail + summary)
    assert len({r["review_action"] for r in detail}) == 24
    assert {x for r in detail for x in r["related_findings"].split("|")} == {x[0] for x in a.prior.FINDINGS}
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    a.audit(tmp_path)
    assert len(before) == 12 and before == {p: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize("name,field", [
    (a.REVIEW,"approval_date"), (a.SELECT,"approval_authority"), (a.REVIEW,"review_outcome"),
    (a.REVIEW,"representation_status"), (a.WORK,"review_outcome"), (a.WORK,"evidence_dimension"),
    (a.SPEC,"objective_feature_decision"), (a.SELECT,"review_status"), (a.SELECT,"reviewer_decision"),
    (a.SELECT,"model_training_approval"), (a.TARGET,"approval_status"), (a.LINE,"use_status"),
    (a.LINE,"normalized_sha256"), (a.PRE,"value"), (a.PRE,"validation_status"),
    (a.PROPOSALS,"formal_decision"), (a.PROPOSALS,"evidence_count"), (a.WORK,"objective_name"),
])
def test_changed_state(tables, name, field):
    tables[name][0][field] = "unexpected"
    with pytest.raises(ValueError):
        a.assess(tables)


@pytest.mark.parametrize("name", [a.SPEC, a.SELECT, a.WORK, a.REVIEW, a.LINE, a.TARGET])
def test_duplicate(tables, name):
    tables[name][-1] = tables[name][0]
    with pytest.raises(ValueError):
        a.assess(tables)


def test_changed_register(tmp_path, tables):
    publish(tmp_path, tables)
    with (tmp_path/a.filename(a.SELECT)).open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="digest"):
        a.audit(tmp_path)
    assert len(list(tmp_path.iterdir())) == 9


def test_preserve_reports(tmp_path, tables):
    publish(tmp_path, tables)
    old = tmp_path/a.filename("feature_suitability_sources")
    old.write_bytes(b"prior")
    with pytest.raises(ValueError, match="differs"):
        a.audit(tmp_path)
    assert old.read_bytes() == b"prior" and len(list(tmp_path.iterdir())) == 10
