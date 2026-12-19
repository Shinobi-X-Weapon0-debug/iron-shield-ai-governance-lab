"""Consolidate the PR 9 snapshot without changing decisions or running models."""
import csv
import hashlib
import io
import os
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

if __package__:
    from . import feature_suitability_audit as suitability
else:
    import feature_suitability_audit as suitability

prior = suitability.prior
check = prior.require
ROOT = Path(__file__).resolve().parents[1]
REPORT = "iron_shield_governance_readiness.md"
MANIFEST = "iron_shield_governance_readiness_sources.csv"
DATA = ("data/raw/vcdb/vcdb.csv", "data/processed/vcdb_normalized.csv",
        "intelligence/feature_preprocessing.py")
EXPECTED = (prior.RAW, prior.NORM, "8c2cef1b8f2753402fafd2d6e8de2264e1b80854c71602a8919b9a46cee5d2db")
KEYS = sorted({f[1] for f in prior.FINDINGS} | set(prior.SUPPORT) | set(suitability.INPUTS) |
              {"feature_suitability_reassessment", "objective_readiness_summary",
               "feature_suitability_sources"})


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def exposure(runs, stability):
    stats = suitability.keyed(stability, "strategy")
    random = [r for r in runs if r["strategy"] == "RANDOM"]
    grouped = [r for r in runs if r["strategy"] == "ALL_DEPENDENCIES"]
    for cohort in (random, grouped):
        check(len(cohort) == 100 and {int(r["seed"]) for r in cohort} == set(range(100)),
              "Seed coverage")
        for r in cohort:
            n = int(r["combined"])
            check(int(r["test"]) == 2346 and 0 <= n <= 2346 and
                  abs(float(r["exposure_pct"]) - 100*n/2346) < 0.000001, "Exposure rate")
    rate = mean(100*int(r["combined"])/2346 for r in random)
    crossings = sum(int(r["duplicate_groups_crossing"]) > 0 for r in random)
    absent = sum(int(r["campaign_test"]) == int(r["dominant_victim_test"]) == 0 for r in grouped)
    check(all(int(r["combined"]) == int(r["duplicate_groups_crossing"]) == 0 for r in grouped),
          "Grouped overlap")
    baseline = stats["RANDOM",]
    check(abs(rate-float(baseline["mean_pct"])) < 0.000002 and
          crossings == int(baseline["duplicate_crossing_runs"]) and
          (round(rate, 2), crossings, absent) == (31.14, 57, 81), "Partition evidence")
    return rate, crossings, absent


def replay(folder):
    # Run both generators against isolated copies. Existing workpapers must
    # already exist and both generators reject differing output bytes.
    decisions = prior.audit(folder)[prior.REGISTER]
    detail, objectives, _ = suitability.audit(folder)
    check(len(detail) == 24 and len(objectives) == 5 and len(decisions) == 10, "Review scope")
    metrics = suitability.keyed(prior.read(folder/prior.filename(suitability.PRE))[0], "metric")
    check(metrics["pipeline_sha256",]["value"] == EXPECTED[2], "Pipeline evidence")
    for key, count in zip(("DAY_PRECISION", "MONTH_PRECISION", "YEAR_PRECISION",
                           "INCONSISTENT_COMPONENTS", "INVALID_CALENDAR_DATE"), (5211, 3459, 3055, 3, 2)):
        check(int(metrics[key,]["value"]) == count, key)
    runs, stability = [prior.read(folder/prior.filename("partition_"+k))[0]
                       for k in ("seed_results", "stability")]
    return decisions, objectives, exposure(runs, stability)


def render(decisions, objectives, stats):
    rate, crossings, absent = stats
    lines = [
        "# IRON SHIELD governance readiness assessment", "",
        "**Independent review pending. Feature activation is disabled. Model training is NOT_APPROVED.**", "",
        "This assessment covers 11,730 historical VCDB records. The evidence supports review of "
        "the proposed controls. No reviewer or approval authority has signed off on the feature decisions.", "",
        "## Decisions by objective", "",
        "| Objective | Existing scope | Pending selections | Completed core checks | Recommended next step |",
        "|---|---|---:|---:|---|"]
    for r in objectives:
        total = r["core_dimensions"]
        progress = f"{r['completed_dimensions']}/{total}" if total else "Outside core review"
        lines.append(f"| {r['objective_id']} · {r['objective_name']} | {r['objective_scope']} | "
                     f"{r['pending_selections']} | {progress} | {r['proposed_next_action']} |")
    lines.extend(["", "All 1,659 selection decisions remain pending. The core review covers jurisdiction "
                  "and industry for OBJ-01 and OBJ-02. OBJ-01 awaits approval. OBJ-02 has collected "
                  "evidence awaiting formal review. Neither objective has training approval.", "",
                  "## Evidence that affects the decision", "",
                  f"- Random splits averaged {rate:.2f}% measured test exposure across 100 seeds. "
                  f"Exact duplicates crossed partitions in {crossings} runs.",
                  f"- Grouping all measured dependencies eliminated observed overlap in 100 trials. "
                  f"Both the dominant campaign and dominant victim group were absent from the test set "
                  f"in {absent} trials. Model leakage remains untested.",
                  "- The diagnostic preview increases year coverage from 5,211 to 11,725 and month "
                  "coverage to 8,670. Only 5,211 records support day-level analysis. Five temporal "
                  "exceptions remain unresolved.",
                  "- Review geographic coverage and sector concentration before interpreting unusual "
                  "profiles. A rare profile alone cannot establish malicious activity.", "",
                  "## Open findings", "",
                  "Owners remain unassigned. Counts use different units and may overlap. Review each "
                  "proposal independently before recording a formal decision.", "",
                  "| Finding | Evidence | Proposed reviewer | Proposed action | Closure evidence |",
                  "|---|---|---|---|---|"])
    for r in decisions:
        unit = r["count_unit"]
        if str(r["evidence_count"]) == "1":
            unit = {"groups": "group", "exception entries": "exception entry"}.get(unit, unit)
        lines.append(f"| [{r['finding_id']}]({r['evidence_file']}) | {r['evidence_count']} {unit} "
                     f"| {r['proposed_review_role']} | {r['proposed_disposition']} | {r['closure_criteria']} |")
    lines.extend(["", "## Verification scope", "",
                  f"The [source inventory]({MANIFEST}) records SHA-256 values for the inputs. "
                  "The audit checks both dataset snapshots and the preprocessing implementation, "
                  "then replays the exception and suitability audits on temporary copies. "
                  "Earlier diagnostics are consumed as recorded evidence. No model was fitted.", "",
                  "Reproduce from the repository root with `python -W error governance/governance_readiness_audit.py`.", ""])
    return "\n".join(lines).encode("utf-8")


def publish(folder, outputs):
    with TemporaryDirectory(dir=folder) as tmp:
        for name, content in outputs.items():
            path = folder/name
            check(not path.is_symlink() and (not path.exists() or path.read_bytes() == content),
                  name+" differs. Review before replacement.")
            (Path(tmp)/name).write_bytes(content)
        for name in outputs:
            if not (folder/name).exists():
                os.link(Path(tmp)/name, folder/name)


def audit(root=ROOT):
    root = Path(root)
    folder = root/"governance"
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(("repository_path", "sha256"))
    hashes = {}
    for name, expected in zip(DATA, EXPECTED):
        hashes[name] = digest(root/name)
        check(hashes[name] == expected, name+" snapshot mismatch")
    with TemporaryDirectory() as tmp:
        copy = Path(tmp)
        for key in KEYS:
            name = prior.filename(key)
            data = (folder/name).read_bytes()
            hashes["governance/"+name] = hashlib.sha256(data).hexdigest()
            (copy/name).write_bytes(data)
        report = render(*replay(copy))
    for name, value in hashes.items():
        check(digest(root/name) == value, name+" changed during audit")
        writer.writerow((name, value))
    publish(folder, {REPORT: report, MANIFEST: buf.getvalue().encode()})
    return len(hashes)


if __name__ == "__main__":
    print(audit(), "inputs verified. 5 objectives, 10 open findings, 1659 pending selections.")
    print("Feature activation DISABLED. Model leakage NOT_TESTED. Training NOT_APPROVED.")
