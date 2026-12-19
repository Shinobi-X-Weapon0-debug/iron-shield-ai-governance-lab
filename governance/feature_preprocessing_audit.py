"""Run the existing pipeline in temporary storage and audit a diagnostic alternative.

No feature activation. The lineage table is an aggregate comparison, not an
approved feature list. No individual feature vectors leave temporary storage.
"""
from collections import Counter
from contextlib import redirect_stdout
import csv
from datetime import date
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

if __package__:
    from . import temporal_precision_audit as temporal
else:
    import temporal_precision_audit as temporal

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "intelligence/feature_preprocessing.py"
OUT = ROOT / "governance"
SUMMARY = "iron_shield_feature_preprocessing_audit.csv"
LINEAGE = "iron_shield_feature_transformation_lineage.csv"
LABEL = "victim.industry.name"
CODE = "victim.industry"
TRACE = ("source_record_id", "source_row_number", "incident_id")
CALENDAR = ("incident_year", "incident_month", "incident_quarter", "incident_day_of_week")
CANDIDATES = ("jurisdiction", LABEL, *CALENDAR)
ANALYTICAL = (*TRACE, "jurisdiction", LABEL, CODE, "incident_date", *CALENDAR)
BLOCKED = {"summary", "incident_status", "security_incident.*", "reference", "source_id",
           "schema_name", "schema_version", "incident_date", "duplicate_incident_id",
           "duplicate_incident_id_count", "has_incident_id", "has_reference", "has_summary", *TRACE}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def preview(year, month, day):
    """Only valid contiguous components may contribute. Quarantine anomalies."""
    kind, _, iso = temporal.classify(year, month, day)
    if kind not in ("DAY_PRECISION", "MONTH_PRECISION", "YEAR_PRECISION"):
        return kind, "", ("", "", "", "")
    values = (str(year), str(month) if month else "",
              str((month-1)//3+1) if month else "",
              str(date.fromisoformat(iso).weekday()) if iso else "")
    return kind, iso, values


def check_manifest(m, checksum):
    require(m["source_sha256"] == checksum, "Pipeline source mismatch")
    require(sorted(m["candidate_model_fields"]) == sorted(CANDIDATES), "Candidate list changed")
    require(sorted(m["traceability_only_fields"]) == sorted(TRACE), "Traceability list changed")
    require(BLOCKED.issubset(m["excluded_from_default_model_inputs"]), "Missing exclusion")
    require(set(m["conditional_alternative_features"]) == {CODE}, "Industry alternative changed")
    require(m["narrative_corpus"]["default_model_input_approved"] is False, "Narrative approval")
    require(m["data_quality"]["records_removed"] == m["data_quality"]["missing_values_imputed"] == 0,
            "Removal or imputation reported")


def run_copy(source, folder):
    # Isolate module globals from callers, including the production file paths.
    spec = importlib.util.spec_from_file_location("_audit_preprocessing", PIPELINE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.PROJECT_ROOT = module.OUTPUT_DIR = folder
    module.INPUT_FILE = folder / "normalized.csv"
    module.ANALYTICAL_FILE = folder / "analytical.csv"
    module.NARRATIVE_FILE = folder / "narrative.csv"
    module.MANIFEST_FILE = folder / "manifest.json"
    shutil.copyfile(source, module.INPUT_FILE)
    with redirect_stdout(io.StringIO()):
        module.main()
    return json.loads(module.MANIFEST_FILE.read_text(encoding="utf-8"))


def inspect_rows(raw, source, folder, raw_hash, manifest):
    counts, base, alt = Counter(), Counter(), Counter()
    labels = {}
    code_changes = 0
    with source.open(encoding="utf-8-sig", newline="") as a, (folder/"analytical.csv").open(
            encoding="utf-8", newline="") as b:
        src, dst = csv.DictReader(a, strict=True), csv.DictReader(b, strict=True)
        names = src.fieldnames or []
        require(len(names) == len(set(names)) and set(temporal.PARTS).issubset(names), "Input schema")
        require(tuple(dst.fieldnames or []) == ANALYTICAL and
                tuple(manifest["analytical_dataset"]["fields"]) == ANALYTICAL, "Analytical schema")
        original = temporal.read_fields(raw, ["incident_id", LABEL, *temporal.PARTS])
        by_row = original.itertuples(index=False, name=None)
        for i, (r, actual, raw_values) in enumerate(zip(src, dst, by_row, strict=True), 2):
            require(None not in r and None not in r.values(), f"Malformed source row {i}")
            require(r["source_row_number"] == str(i) and
                    r["source_record_id"] == f"VCDB-{raw_hash[:12]}-{i-1:06d}" and
                    all(actual[k] == r[k] for k in TRACE), f"Traceability mismatch at {i}")
            parts = tuple(temporal.component(r[k]) for k in temporal.PARTS)
            require(raw_values[:2] == (r["incident_id"], r[LABEL]) and
                    tuple(map(temporal.component, raw_values[2:])) == parts, f"Raw mismatch at {i}")
            kind, iso, fields = preview(*parts)
            require(r["incident_date"] == actual["incident_date"] == iso, f"Date mismatch at {i}")
            counts[kind] += 1
            for key, value in zip(CALENDAR, fields, strict=True):
                require(actual[key] == (value if iso else ""), f"{key} mismatch at {i}")
                base[key] += bool(actual[key])
                alt[key] += bool(value)
            label = r[LABEL]
            trimmed = label.strip()
            require(trimmed and actual[LABEL] == label, f"Industry mismatch at {i}")
            require(labels.setdefault(trimmed, label) == label, "Industry trimming collision")
            counts["trimmed_records"] += label != trimmed
            counts["unknown_industry"] += trimmed == "Unknown"
            counts["spelling_retained"] += trimmed == "Accomodation"
            require(actual["jurisdiction"] == r["jurisdiction"], f"Jurisdiction mismatch at {i}")
            counts["unassigned"] += r["jurisdiction"] == "Unassigned"
            code_changes += actual[CODE] != r[CODE]
            for key in ("jurisdiction", LABEL):
                base[key] += bool(actual[key].strip())
                alt[key] += bool(r[key].strip())
            counts["records"] += 1
    n = counts["records"]
    require(n > 0 and n == manifest["source_records"] == manifest["analytical_dataset"]["records"]
            == manifest["analytical_dataset"]["unique_source_record_ids"], "Population mismatch")
    require(sum(counts[k] for k in temporal.CLASSES) == n, "Precision total")
    require(alt[CALENDAR[0]] == counts["DAY_PRECISION"] + counts["MONTH_PRECISION"] +
            counts["YEAR_PRECISION"] and alt[CALENDAR[1]] == alt[CALENDAR[2]] ==
            counts["DAY_PRECISION"] + counts["MONTH_PRECISION"] and
            alt[CALENDAR[3]] == counts["DAY_PRECISION"], "Coverage mismatch")
    counts["industry_categories"] = len(labels)
    counts["industry_code_value_changes"] = code_changes
    return counts, base, alt


def audit(raw=temporal.RAW_FILE, source=temporal.NORMALIZED_FILE, out=OUT):
    raw, source, out = map(Path, (raw, source, out))
    raw_hash, norm_hash, pipeline_hash = map(digest, (raw, source, PIPELINE))
    limit = csv.field_size_limit()
    try:
        csv.field_size_limit(max(limit, 64*1024*1024))
        with TemporaryDirectory() as scratch:
            folder = Path(scratch)
            manifest = run_copy(source, folder)
            check_manifest(manifest, norm_hash)
            counts, base, alt = inspect_rows(raw, source, folder, raw_hash, manifest)
            with (folder/"narrative.csv").open(encoding="utf-8", newline="") as f:
                reader = csv.reader(f)
                require(next(reader) == ["source_record_id", "summary", "summary_length"]
                        and sum(1 for _ in reader) == manifest["narrative_corpus"]["records"],
                        "Narrative schema or count")
    finally:
        csv.field_size_limit(limit)
    require([digest(p) for p in (raw, source, PIPELINE)] == [raw_hash, norm_hash, pipeline_hash],
            "Input changed during audit")
    metrics = dict(source_sha256=raw_hash, normalized_sha256=norm_hash,
                   pipeline_sha256=pipeline_hash, pipeline_version=manifest["pipeline_version"],
                   **counts)
    for kind in temporal.CLASSES:
        metrics.setdefault(kind, 0)
    metrics.update(feature_activation="DISABLED", review="PENDING", learned_transforms="NOT_EVALUATED",
                   model_training="NOT_PERFORMED")
    summary = [(k, v, "OBSERVED") for k, v in metrics.items()]
    summary += [(k, "PASS", "PASS") for k in (
        "source_alignment", "manifest_exclusions", "analytical_schema", "narrative_separation",
        "baseline_temporal_values", "precision_coverage", "industry_mapping", "input_stability")]
    code_status = "REVIEW_REQUIRED" if counts["industry_code_value_changes"] else "PASS"
    summary.append(("industry_code_preservation", code_status, code_status))
    rules = {
        "jurisdiction": ("jurisdiction", "Preserve Unassigned and do not infer missing values"),
        LABEL: (LABEL, "Trim boundary whitespace only and preserve spelling and Unknown"),
        "incident_year": (temporal.PARTS[0], "Valid year, month or day precision"),
        "incident_month": (temporal.PARTS[1], "Valid month or day precision"),
        "incident_quarter": (temporal.PARTS[1], "Calendar quarter from a valid month or day"),
        "incident_day_of_week": ("incident_date", "Complete valid dates only, Monday is zero"),
    }
    lineage = [(key, *rules[key], base[key], alt[key], alt[key]-base[key], "DIAGNOSTIC_ONLY", norm_hash)
               for key in CANDIDATES]
    reports = {SUMMARY: (("metric", "value", "validation_status"), summary),
               LINEAGE: (("field", "source", "proposed_rule", "baseline_available", "preview_available",
                          "additional_available", "use_status", "normalized_sha256"), lineage)}
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        for name, (header, rows) in reports.items():
            require((out/name).resolve() not in (raw.resolve(), source.resolve(), PIPELINE.resolve()),
                    "Report overlaps input")
            with (Path(tmp)/name).open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(header)
                writer.writerows(rows)
        for name in reports:
            (Path(tmp)/name).replace(out/name)
    return reports


if __name__ == "__main__":
    result = audit()
    for name, (header, rows) in result.items():
        print(name)
        print(*header, sep=" | ")
        for row in rows:
            print(*row, sep=" | ")
    if ("industry_code_preservation", "REVIEW_REQUIRED", "REVIEW_REQUIRED") in result[SUMMARY][1]:
        raise SystemExit("Review industry code changes before proceeding.")
