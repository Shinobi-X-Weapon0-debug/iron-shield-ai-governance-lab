"""PR #7 proposal-only review queue for the validated PR #6 snapshot.

Counts are evidence units, never additive. Proposals are authored in this module.
No decision is inferred from a PASS, a proposed review role or a completed check.
Changed inputs require reassessment. Existing differing reports are never replaced.
"""
import csv
import hashlib
import io
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

OUT = Path(__file__).resolve().parent
REGISTER = "iron_shield_exception_disposition_proposals.csv"
INDEX = "iron_shield_exception_evidence_index.csv"
RAW = "1ea4ae3d34e2ce900965ef2f5f9aaae29a99667fb4b89c7b00b39e01d85e1f3a"
NORM = "0d9ef4f481ba5cd3d364698078ae6eaa0b8d98b8beb94e3dd9aec42e05fb451e"

# Stable finding ID, primary evidence, count, count unit, proposed review role,
# risk, proposed action, residual risk and evidence needed for closure.
FINDINGS = [
    ("GEO-01", "geographic_record_exceptions", 1917, "records", "Geographic data steward",
     "Country coverage can distort jurisdiction comparisons.",
     "Retain flags and assess excluded-only and mixed records separately.",
     "Mapped jurisdictions may still reflect reporting bias.",
     "Document mapping rationale and compare jurisdiction coverage under both treatments."),
    ("TIME-01", "temporal_record_exceptions", 5, "records", "Data quality reviewer",
     "Three incomplete component sets and two invalid dates prevent day-level use.",
     "Retain source components and prohibit inferred calendar dates.",
     "Date filters may change the observed population.",
     "Record a decision on each exception and verify date handling by precision."),
    ("IND-01", "industry_classification_exceptions", 1, "exception entries", "Taxonomy reviewer",
     "An existing classification exception awaits taxonomy validation.",
     "Check the original exception against the classification hierarchy and IND-02.",
     "Its relationship to the spelling proposal is unresolved.",
     "Document the taxonomy decision and any overlap with IND-02."),
    ("IND-02", "industry_taxonomy_exceptions", 191, "records", "Taxonomy reviewer",
     "Spelling variation can fragment category counts.",
     "Retain Accomodation and review Accommodation as a proposed display label.",
     "A correction could conflate categories in later snapshots.",
     "Document the mapping decision and verify category counts and collision tests."),
    ("CAM-01", "campaign_candidate_register", 752, "candidate records", "Incident analyst",
     "Common narratives can concentrate observations.",
     "Review attribution separately from keyword matching and retain all candidates.",
     "Shared reporting can persist across different narratives.",
     "Document candidate decisions and repeat campaign sensitivity comparisons."),
    ("ID-01", "repeated_incident_register", 36, "groups", "Source data steward",
     "Incident IDs can link distinct source rows.",
     "Preserve source row identity and review repeated identifiers before grouping.",
     "Event independence remains uncertain.",
     "Record group decisions and reconcile retained rows against source evidence."),
    ("ID-02", "composite_dependency_register", 15, "groups", "Source data steward",
     "Complete three-field keys still repeat.",
     "Review differing attributes and distinguish exact pairs from other matches.",
     "Incomplete keys can hide dependencies.",
     "Document all group decisions and the handling of incomplete keys."),
    ("ID-03", "exact_duplicate_register", 2, "pairs", "Data quality reviewer",
     "Identical rows can receive excess weight or cross partitions.",
     "Retain both pairs pending review and keep paired rows together in split diagnostics.",
     "Retained copies can affect counts.",
     "Record each pair decision and compare retained and deduplicated counts."),
    ("ID-04", "cross_incident_master_register", 1, "groups", "Source data steward",
     "One master key links different incident IDs.",
     "Inspect the source relationship and preserve separate records.",
     "A shared master key may join unrelated events.",
     "Document the relationship and its impact on grouping."),
    ("VAL-01", "partition_exposure_audit", 904, "simulations", "Independent validation reviewer",
     "Dependency separation can exclude large groups from testing.",
     "Compare allocation methods and agree coverage criteria before selecting a split.",
     "Zero measured overlap does not establish model independence.",
     "Document coverage thresholds, distribution checks and a separate leakage review."),
]
SUPPORT = {"partition_seed_results": 900, "partition_stability": 9,
           "feature_review_evidence_register": 4, "feature_selection_decision_register": 1659}
GROUPS = {"ID-01": (241, 4), "ID-02": (45, 4), "ID-03": (4, 4), "ID-04": (2, 0)}


def filename(key):
    return f"iron_shield_{key}.csv"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    data = path.read_bytes()
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    fields = reader.fieldnames
    require(fields and all(fields) and len(set(fields)) == len(fields), f"Header error in {path.name}")
    rows = list(reader)
    require(rows and all(None not in r and None not in r.values() for r in rows),
            f"Empty or malformed evidence in {path.name}")
    return rows, hashlib.sha256(data).hexdigest()


def verify_finding(fid, count, rows):
    expected_rows = 17 if fid == "VAL-01" else GROUPS.get(fid, (count,))[0]
    require(len(rows) == expected_rows, fid+" row count")
    if fid == "IND-01":
        r = rows[0]
        require(r["review_status"] == "OPEN_PENDING_TAXONOMY_REVIEW" and
                r["taxonomy_validation_status"] == "PENDING" and
                r["source_verification_status"] == "CONFIRMED_IN_ORIGINAL_VCDB", fid+" status")
        return
    if fid == "VAL-01":
        metrics = {r["metric"]: r["value"] for r in rows}
        require(len(metrics) == len(rows) == 17 and metrics["simulated_splits"] == str(count)
                and metrics["records"] == "11730" and metrics["source_sha256"] == RAW
                and metrics["normalized_sha256"] == NORM and metrics["grouping_review"] == "PENDING"
                and metrics["model_leakage"] == "NOT_TESTED" and metrics["model_training"] == "NOT_PERFORMED",
                fid+" metrics")
        controls = {"source_alignment", "input_stability", "partition_reconciliation", "group_separation"}
        for r in rows:
            expected = "PASS" if r["metric"] in controls else "OBSERVED"
            require(r["validation_status"] == expected, fid+" status")
        require(all(metrics[k] == "PASS" for k in controls), fid+" control")
        return
    seen = set()
    for r in rows:
        number = int(r["source_row_number"])
        require(2 <= number <= 11731 and number not in seen and
                r["source_record_id"] == f"VCDB-{RAW[:12]}-{number-1:06d}", fid+" source identity")
        seen.add(number)
        if fid != "GEO-01":
            require(r["source_sha256"] == RAW, fid+" snapshot")
        if fid not in ("GEO-01", "TIME-01"):
            require(r["review_status"] == "PENDING", fid+" review state")
    if fid == "GEO-01":
        require(Counter(r["record_classification"] for r in rows) ==
                {"EXCLUDED_ONLY": 1916, "MIXED_INCLUDED_AND_EXCLUDED": 1}, fid)
    elif fid == "TIME-01":
        require({int(r["source_row_number"]): r["classification"] for r in rows} ==
                {i: "INCONSISTENT_COMPONENTS" if i < 10000 else "INVALID_CALENDAR_DATE"
                 for i in (4520, 4594, 6518, 10583, 11216)}, fid)
    elif fid == "IND-02":
        require(all(r["trimmed_label"] == "Accomodation" and
                    r["proposed_canonical_label"] == "Accommodation" for r in rows), fid)
    elif fid == "CAM-01":
        require(Counter(r["screening_class"] for r in rows) == {
            "DOMINANT_NARRATIVE_CLUSTER": 747, "ADDITIONAL_CAMPAIGN_CANDIDATE": 1,
            "CONTEXTUAL_REFERENCE": 3, "CHRONOLOGY_REVIEW_REQUIRED": 1}, fid)
    elif fid in GROUPS:
        groups = defaultdict(list)
        for r in rows:
            groups[r["group_id"]].append(r)
        require(len(groups) == count and all(k.strip() for k in groups), fid+" groups")
        exact = set()
        for group in groups.values():
            same = group[0]["classification"] == "IDENTICAL_SOURCE_RECORDS"
            require(len(group) >= 2 and all(int(r["group_size"]) == len(group) and
                    r["classification"] == ("IDENTICAL_SOURCE_RECORDS" if same else "DISTINCT_SOURCE_RECORDS")
                    for r in group), fid+" grouping")
            if same:
                exact.add(tuple(sorted(int(r["source_row_number"]) for r in group)))
        require(exact == ({(8, 9), (11106, 11107)} if GROUPS[fid][1] else set()), fid+" exact pairs")
        if fid == "ID-04":
            require(seen == {1267, 10292}, fid+" linkage")


def verify_support(tables):
    for name, count in SUPPORT.items():
        rows = tables[name]
        require(len(rows) == count, name+" count")
        if name.startswith("partition"):
            require(all(r["raw_snapshot"] == RAW and r["normalized_snapshot"] == NORM for r in rows), name)
        else:
            require(all(r["model_training_approval"] == "NOT_APPROVED" and
                        not r["approval_authority"].strip() and not r["approval_date"].strip()
                        for r in rows), name+" approval state changed")
    require(all(r["reviewer_decision"] == "PENDING" and r["review_status"] == "PENDING_REVIEW"
                for r in tables["feature_selection_decision_register"]), "Selection decision changed")
    trials = tables["partition_seed_results"]
    stability = {r["strategy"]: r for r in tables["partition_stability"]}
    require(len(stability) == 9 and {(r["strategy"], int(r["seed"])) for r in trials} ==
            {(s, i) for s in stability for i in range(100)}, "Seed coverage")
    cohort = [r for r in trials if r["strategy"] == "ALL_DEPENDENCIES"]
    require(len(cohort) == 100 and all(int(r["combined"]) == int(r["duplicate_groups_crossing"]) == 0
            and int(r["test"]) == 2346 for r in cohort), "Combined grouping")
    misses = [(int(r["campaign_test"]) == 0, int(r["dominant_victim_test"]) == 0) for r in cohort]
    result = sum(c for c, v in misses), sum(v for c, v in misses), sum(c and v for c, v in misses)
    s = stability["ALL_DEPENDENCIES"]
    require(result == (90, 91, 81) and int(s["campaign_absent_test_runs"]) == 90 and
            int(s["dominant_absent_test_runs"]) == 91, "Coverage evidence")


def audit(folder=OUT):
    folder = Path(folder)
    tables, manifest, proposals = {}, [], []
    keys = {f[1]: f[0] for f in FINDINGS}
    require(len(keys) == len(set(keys.values())) == len(FINDINGS), "Duplicate finding")
    for key in [*keys, *SUPPORT]:
        path = folder / filename(key)
        rows, digest = read(path)
        tables[key] = rows
        scope = keys.get(key, "VAL-01" if key.startswith("partition") else "ALL")
        manifest.append(dict(scope=scope, evidence_file=path.name, evidence_rows=len(rows),
                             evidence_sha256=digest, usage="PRIMARY" if key in keys else "SUPPORT"))
    verify_support(tables)
    for fid, key, count, unit, role, risk, action, residual, closure in FINDINGS:
        verify_finding(fid, count, tables[key])
        proposals.append(dict(finding_id=fid, evidence_file=filename(key), evidence_count=count,
                              count_unit=unit, proposed_review_role=role, risk_rationale=risk,
                              proposed_disposition=action, residual_risk=residual, closure_criteria=closure,
                              proposal_status="PENDING_REVIEW", review_owner="UNASSIGNED",
                              formal_decision="NOT_RECORDED", model_training_approval="NOT_APPROVED"))
    with TemporaryDirectory(dir=folder) as tmp:
        outputs = {REGISTER: proposals, INDEX: manifest}
        for name, rows in outputs.items():
            target = Path(tmp)/name
            with target.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            old = folder/name
            require(not old.is_symlink() and (not old.exists() or old.read_bytes() == target.read_bytes()),
                    f"Existing {name} differs. Review before regeneration.")
        for item in manifest:
            require(hashlib.sha256((folder/item["evidence_file"]).read_bytes()).hexdigest()
                    == item["evidence_sha256"], "Evidence changed during review")
        for name in outputs:
            if not (folder/name).exists():
                (Path(tmp)/name).replace(folder/name)
    return outputs


if __name__ == "__main__":
    result = audit()
    for row in result[REGISTER]:
        print(row["finding_id"], row["evidence_count"], row["count_unit"], row["proposal_status"])
    for name, rows in result.items():
        print(name, len(rows), "rows")
