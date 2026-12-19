"""Review-only assessment for the PR 8 evidence snapshot. No feature activation."""
import csv
import hashlib
import io
from pathlib import Path

if __package__:
    from . import exception_disposition_audit as prior
else:
    import exception_disposition_audit as prior

require = prior.require
filename = prior.filename
SPEC = "objective_feature_specification"
SELECT = "feature_selection_decision_register"
REVIEW = "feature_review_evidence_register"
WORK = "feature_candidate_evidence_workpaper"
TARGET = "model_target_assessment"
PRE = "feature_preprocessing_audit"
LINE = "feature_transformation_lineage"
PROPOSALS = "exception_disposition_proposals"
INDEX = "exception_evidence_index"
INPUTS = (SPEC, SELECT, REVIEW, WORK, TARGET, PRE, LINE, PROPOSALS, INDEX)
GEO, IND = "jurisdiction", "victim.industry.name"
OBJECTIVES = ("OBJ-01", "OBJ-02", "OBJ-03", "OBJ-04", "OBJ-05")
CORE = {(o, f) for o in OBJECTIVES[:2] for f in (GEO, IND)}
LIMITS = ("CONDITIONAL_EXPLORATORY_ONLY",)*2 + ("NOT_APPROVED",)*2 + (
    "CONDITIONAL_DESCRIPTIVE_ONLY",)
NEXT = (
    "Compare cluster stability across encodings and campaign sensitivity scenarios.",
    "Review rare profiles with an analyst and estimate review burden before interpreting scores.",
    "Establish prediction time and label validity. Assess minority class feasibility.",
    "Define an exposed population, follow-up horizon and non-event observations.",
    "Report recorded counts by date precision and jurisdiction. Disclose exclusions and avoid forecasting.",
)
COVERAGE = {GEO: (11730, 11730), IND: (11730, 11730),
            "incident_year": (5211, 11725), "incident_month": (5211, 8670),
            "incident_quarter": (5211, 8670), "incident_day_of_week": (5211, 5211)}
# Questions are proposed review work, never recorded reviewer conclusions.
QUESTIONS = {
    "business_relevance": (
        "Would geographic grouping reveal source coverage rather than incident patterns?",
        "Would sector grouping primarily reflect a common reporting campaign?",
        "Could a rare jurisdiction trigger review solely because of sparse reporting?",
        "Could a rare sector trigger review without an unusual incident?"),
    "data_quality": (
        "Compare grouping with the 1916 Unassigned records retained and separately profiled.",
        "Check grouping after boundary trimming while retaining all 21 categories.",
        "Quantify review burden for Unassigned records without imputing geography.",
        "Check whether Unknown or retained spelling variants would drive alerts."),
    "representation": (
        "Compare geographic category weights and cluster stability.",
        "Compare categorical distances while retaining Unknown explicitly.",
        "Assess alert sensitivity to weighting of sparse geographic categories.",
        "Assess alert sensitivity to rare sectors and encoding choices."),
    "bias_and_representativeness": (
        "Compare geographic profiles with and without the dominant narrative cluster.",
        "Check sector concentration under campaign sensitivity scenarios.",
        "Compare review rates across jurisdictions and reporting periods.",
        "Compare sector review rates with the dominant campaign separately profiled."),
    "feature_dependencies": (
        "Check for double weighting from country flags and jurisdiction.",
        "Check for double weighting from industry codes and sector labels.",
        "Review related incidents and country indicators for repeated alert signals.",
        "Review linked victims and sector codes for repeated alert signals."),
    "leakage_and_temporal_validity": (
        "Test geographic stability across time and dependency groups.",
        "Compare sector coverage across time and dependency groups.",
        "Check retrospective availability and geographic coverage in held-out groups.",
        "Check reporting dates and sector coverage in held-out groups."),
}


def keyed(rows, *fields):
    result = {}
    for row in rows:
        key = tuple(row[f] for f in fields)
        require(all(x.strip() for x in key) and key not in result, f"Invalid key {key}")
        result[key] = row
    return result


def assess(t):
    pair = ("objective_id", "field_name")
    spec, selection, review = [keyed(t[n], *pair) for n in (SPEC, SELECT, REVIEW)]
    work = keyed(t[WORK], *pair, "evidence_dimension")
    targets = keyed(t[TARGET], "objective_id")
    require(set(targets) == {(o,) for o in OBJECTIVES}, "Objective coverage")
    for i, o in enumerate(OBJECTIVES):
        require(targets[o,]["approval_status"] == LIMITS[i], o+" scope")
    fields = {f for o, f in spec if o == "OBJ-01"}
    require(len(fields) == 553 and spec.keys() == selection.keys() and
            set(spec) == {(o, f) for o in ("OBJ-01", "OBJ-02", "OBJ-05") for f in fields},
            "Specification and selection coverage")
    require(set(review) == CORE == {k for k, r in spec.items()
            if r["objective_feature_decision"] == "CONDITIONAL_CORE_CANDIDATE"} ==
            {k for k, r in selection.items()
             if r["proposed_disposition"] == "ELIGIBLE_FOR_TECHNICAL_ASSESSMENT"}, "Core scope")
    require(set(work) == {(*k, d) for k in CORE for d in QUESTIONS}, "Evidence dimensions")
    for name in (SPEC, SELECT, REVIEW, WORK, PROPOSALS):
        for r in t[name]:
            require(r["model_training_approval"] == "NOT_APPROVED", name+" training")
            if name != PROPOSALS:
                require(r["objective_name"] == targets[r["objective_id"],]["objective_name"],
                        name+" objective name")
            if name in (SELECT, REVIEW):
                require(not any(r[x].strip() for x in ("approval_date", "approval_authority",
                        "reviewer_name", "review_date")), name+" signoff")
    for k, r in selection.items():
        require(r["review_status"] == "PENDING_REVIEW" and r["reviewer_decision"] == "PENDING"
                and all(r[f] == spec[k][f] for f in ("objective_feature_decision",
                        "source_suitability_decision", "feature_class")), f"Selection {k}")
    proposals = keyed(t[PROPOSALS], "finding_id")
    require(set(proposals) == {(x[0],) for x in prior.FINDINGS}, "Finding coverage")
    for fid, _, count, unit, *_ in prior.FINDINGS:
        r = proposals[fid,]
        require(r["proposal_status"] == "PENDING_REVIEW" and r["formal_decision"] == "NOT_RECORDED"
                and r["evidence_count"] == str(count) and r["count_unit"] == unit, fid)
    audit = keyed(t[PRE], "metric")
    for metric, value in dict(source_sha256=prior.RAW, normalized_sha256=prior.NORM,
            records=11730, unassigned=1916, industry_categories=21, trimmed_records=11498,
            unknown_industry=232, spelling_retained=191, feature_activation="DISABLED",
            model_training="NOT_PERFORMED", review="PENDING", learned_transforms="NOT_EVALUATED").items():
        require(audit[metric,]["value"] == str(value), metric)
    controls = set("source_alignment manifest_exclusions analytical_schema narrative_separation "
                   "baseline_temporal_values precision_coverage industry_mapping input_stability "
                   "industry_code_preservation".split())
    require(len(audit) == 30 and all(r["validation_status"] == ("PASS" if m in controls else
            "OBSERVED") and (m not in controls or r["value"] == "PASS") for (m,), r in audit.items())
            and all((m,) in audit for m in controls), "Preprocessing controls")
    lineage = keyed(t[LINE], "field")
    require(len(lineage) == 6, "Lineage count")
    for field, (base, preview) in COVERAGE.items():
        r = lineage[field,]
        require(r["use_status"] == "DIAGNOSTIC_ONLY" and r["normalized_sha256"] == prior.NORM
                and [int(r[x]) for x in ("baseline_available", "preview_available",
                     "additional_available")] == [base, preview, preview-base], field)
    detail = []
    for o, f in sorted(CORE):
        r = review[o, f]
        completed = o == "OBJ-01"
        require(r["review_outcome"] == ("COMPLETED_PENDING_APPROVAL" if completed else "PENDING")
                and r["proposed_disposition"] == selection[o, f]["proposed_disposition"], o+" review")
        for dim, prompts in QUESTIONS.items():
            w = work[o, f, dim]
            require(w["evidence_collection_status"] == "COLLECTED_PENDING_REVIEW"
                    and w["review_outcome"] == "PENDING" and w["evidence_findings"].strip()
                    and w["evidence_references"].strip(), dim+" evidence")
            status = r[dim+"_status"]
            require(status == ("COMPLETED" if completed else "PENDING") and
                    all(bool(r[dim+s].strip()) == completed for s in ("_findings", "_evidence_reference")),
                    dim+" formal evidence")
            links = "GEO-01" if f == GEO else "IND-01|IND-02"
            links += {"feature_dependencies": "|ID-01|ID-02|ID-03|ID-04",
                      "bias_and_representativeness": "|CAM-01|VAL-01",
                      "leakage_and_temporal_validity": "|TIME-01|VAL-01",
                      "business_relevance": "|CAM-01"}.get(dim, "")
            detail.append(dict(objective_id=o, field_name=f, evidence_dimension=dim,
                collection_status=w["evidence_collection_status"], dimension_status=status,
                formal_review_outcome=r["review_outcome"], related_findings=links,
                evidence_counts=" | ".join(x+" "+proposals[x,]["evidence_count"]+" "+
                    proposals[x,]["count_unit"] for x in links.split("|")),
                observed_quality=("1916 Unassigned" if f == GEO else
                    "11498 trimmed, 232 Unknown, 191 source spellings retained"),
                diagnostic_rule=lineage[f,]["proposed_rule"],
                review_action=prompts[2*(o == "OBJ-02") + (f == IND)],
                use_status="REVIEW_ONLY", model_training_approval="NOT_APPROVED"))
    summary = []
    for i, o in enumerate(OBJECTIVES):
        rows = [r for r in detail if r["objective_id"] == o]
        target = targets[o,]
        summary.append(dict(objective_id=o, objective_name=target["objective_name"],
            objective_scope=LIMITS[i], pending_selections=sum(k[0] == o for k in selection),
            core_dimensions=len(rows), completed_dimensions=sum(r["dimension_status"] == "COMPLETED"
            for r in rows), pending_dimensions=sum(r["dimension_status"] == "PENDING" for r in rows),
            approval_conditions=target["approval_conditions"], proposed_next_action=NEXT[i],
            feature_activation="DISABLED", model_training_approval="NOT_APPROVED"))
    return detail, summary


def audit(folder=prior.OUT):
    folder = Path(folder)
    tables, hashes = {}, {}
    for name in INPUTS:
        tables[name], hashes[name] = prior.read(folder/filename(name))
    index = keyed(tables[INDEX], "evidence_file")
    require(len(index) == 14, "Evidence index size")
    for name in (REVIEW, SELECT):
        require(index[filename(name),]["evidence_sha256"] == hashes[name], name+" digest")
    detail, summary = assess(tables)
    manifest = [dict(evidence_file=filename(n), rows=len(tables[n]), sha256=hashes[n]) for n in INPUTS]
    outputs = {}
    for name, rows in zip(("feature_suitability_reassessment", "objective_readiness_summary",
                           "feature_suitability_sources"), (detail, summary, manifest)):
        buf = io.StringIO(newline="")
        writer = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        path = folder/filename(name)
        data = buf.getvalue().encode()
        require(not path.is_symlink() and (not path.exists() or path.read_bytes() == data),
                path.name+" differs. Review before replacement.")
        outputs[path] = data
    for n in INPUTS:
        require(hashlib.sha256((folder/filename(n)).read_bytes()).hexdigest() == hashes[n], n+" changed")
    for path, data in outputs.items():
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
    return detail, summary, manifest


if __name__ == "__main__":
    details, objectives, sources = audit()
    for row in objectives:
        print(row["objective_id"], row["objective_scope"], row["completed_dimensions"],
              "completed of", row["core_dimensions"], "core dimensions")
    print(len(details), "review actions,", len(sources), "sources. Training NOT_APPROVED")
