"""Retrospective MOVEit screening. No source edits, deduplication or model fitting."""

from collections import Counter
from hashlib import file_digest, sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/vcdb/vcdb.csv"
NORMALIZED = ROOT / "data/processed/vcdb_normalized.csv"
OUT = ROOT / "governance"
SUMMARY = "iron_shield_campaign_concentration_audit.csv"
REGISTER = "iron_shield_campaign_candidate_register.csv"
SOURCES = "iron_shield_campaign_source_concentration.csv"
SCENARIOS = "iron_shield_campaign_sensitivity_assessment.csv"
SNAPSHOT = "1ea4ae3d34e2ce900965ef2f5f9aaae29a99667fb4b89c7b00b39e01d85e1f3a"
TEXT = "MOVEit vulnerability exploited. Data stolen."
TOP = "https://www.cybersecurity-insiders.com/list-of-victimized-companies-of-moveit-cyber-attack/"
CLUSTER = "DOMINANT_NARRATIVE_CLUSTER"
ADDITIONAL = "ADDITIONAL_CAMPAIGN_CANDIDATE"
CONTEXT = "CONTEXTUAL_REFERENCE"
CHRONOLOGY = "CHRONOLOGY_REVIEW_REQUIRED"
OTHER = "UNRESOLVED_MATCH"
OUTSIDE = "NO_KEYWORD_MATCH"
DEPENDENCIES = ("DOMINANT_ONLY", "DOMINANT_PLUS_OTHER", "OTHER_REFERENCES_ONLY", "NO_REFERENCE")
# Snapshot-specific provisional review notes. Require both row and generated record identity.
NOTES = {
    2074: ("VCDB-1ea4ae3d34e2-002073", CONTEXT, "Washington Post Oracle EBS event"),
    2690: ("VCDB-1ea4ae3d34e2-002689", CONTEXT, "France Travail historical mention"),
    6498: ("VCDB-1ea4ae3d34e2-006497", CHRONOLOGY, "Aflac Japan January 2023 attribution unresolved"),
    10307: ("VCDB-1ea4ae3d34e2-010306", CONTEXT, "Oracle EBS historical mention"),
    10507: ("VCDB-1ea4ae3d34e2-010506", ADDITIONAL, "Oregon DMV direct incident description"),
}
FIELDS = ["incident_id", "summary", "reference", "victim.industry.name"]
YEAR = "timeline.incident.year"
MONTH = "timeline.incident.month"
DAY = "timeline.incident.day"
EXTRA = ["source_row_number", "source_record_id", "jurisdiction", YEAR, MONTH, DAY]


def urls(value):
    """Exact tokens using the exploratory rule. Each URL counts once per record."""
    return set(re.findall(r"https?://[^\s;]+", value))


def dependency(values):
    if not values:
        return "NO_REFERENCE"
    if TOP not in values:
        return "OTHER_REFERENCES_ONLY"
    return "DOMINANT_ONLY" if len(values) == 1 else "DOMINANT_PLUS_OTHER"


def screen(row, key, summary, reference, digest):
    if "moveit" not in summary.lower() and "moveit" not in reference.lower():
        return OUTSIDE, ""
    if " ".join(summary.split()) == TEXT:
        return CLUSTER, "Exact template after whitespace normalization"
    if digest == SNAPSHOT and row in NOTES:
        expected, category, reason = NOTES[row]
        if key != expected:
            raise ValueError(f"Review identity mismatch at row {row}")
        return category, reason
    return OTHER, "Keyword hit requires review"


def fingerprint(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def inputs(raw, normalized):
    digest = fingerprint(raw)
    source = pd.read_csv(raw, usecols=FIELDS, dtype="string", keep_default_na=False)
    df = pd.read_csv(normalized, usecols=FIELDS + EXTRA, dtype="string", keep_default_na=False)
    if source.empty or len(source) != len(df):
        raise ValueError("Empty or unequal source populations")
    for field in FIELDS:
        # The CSV ingestion step can serialize a raw NA marker as an empty field.
        same = source[field].eq(df[field])
        if field in ("summary", "reference"):
            same |= source[field].eq("NA") & df[field].eq("")
        if not same.all():
            raise ValueError(f"Source mismatch in {field}")
    pd.to_numeric(df[YEAR], errors="raise")
    for number, (row, key) in enumerate(zip(df.source_row_number, df.source_record_id), 2):
        if row != str(number) or key != f"VCDB-{digest[:12]}-{number-1:06d}":
            raise ValueError(f"Source identity mismatch at row {number}")
    return df, digest


def calculate(df, digest):
    records, kinds, counts, sectors = [], [], Counter(), Counter()
    for item in df.to_dict("records"):
        row = int(item["source_row_number"])
        text, ref = item["summary"], item["reference"]
        kind, reason = screen(row, item["source_record_id"], text, ref, digest)
        kinds.append(kind)
        if kind == OUTSIDE:
            continue
        links = urls(ref)
        industry = item["victim.industry.name"].strip()
        dep = dependency(links)
        if kind == CLUSTER:
            counts.update(links)
            sectors[industry, dep] += 1
        records.append([
            row, item["source_record_id"], item["incident_id"], kind, reason,
            "PENDING", "moveit" in text.lower(), "moveit" in ref.lower(),
            industry, item["jurisdiction"], item[YEAR], item[MONTH], item[DAY],
            len(links), dep, digest,
        ])
    candidates = pd.DataFrame(records, columns=[
        "source_row_number", "source_record_id", "source_incident_id", "screening_class",
        "rationale", "review_status", "summary_match", "reference_match",
        "trimmed_industry", "jurisdiction", "year", "month", "day",
        "url_count", "source_dependency", "source_sha256",
    ])
    freq = Counter(kinds)
    n = freq[CLUSTER]
    if digest == SNAPSHOT:
        for row, (_, expected, _) in NOTES.items():
            if row > len(kinds) + 1 or kinds[row-2] != expected:
                raise ValueError(f"Review rule no longer reconciles at row {row}")
    if len(candidates) != len(df) - freq[OUTSIDE] or not candidates.source_record_id.is_unique:
        raise ValueError("Candidate reconciliation failed")
    cluster = candidates.loc[candidates.screening_class.eq(CLUSTER)]
    deps = Counter(cluster.source_dependency)
    if (sum(sectors.values()) != n or sum(counts.values()) != sum(cluster.url_count)
            or counts[TOP] != deps["DOMINANT_ONLY"] + deps["DOMINANT_PLUS_OTHER"]):
        raise ValueError("URL reconciliation failed")

    # Hash exact URLs for repeatable grouping without publishing query strings.
    source_rows = []
    for url, number in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])):
        source_rows.append(["URL", sha256(url.encode()).hexdigest(), url == TOP,
                            "", "", number, n, round(100 * number / n, 2)])
    for industry in sorted({name for name, _ in sectors}):
        denominator = sum(sectors[industry, dep] for dep in DEPENDENCIES)
        for dep in DEPENDENCIES:
            number = sectors[industry, dep]
            source_rows.append(["INDUSTRY", "", "", industry, dep, number,
                                denominator, round(100 * number / denominator, 2)])
    sources = pd.DataFrame(source_rows, columns=[
        "breakdown", "url_sha256", "is_designated_reference", "trimmed_industry",
        "source_dependency", "records", "denominator", "percent",
    ])
    sources["source_sha256"] = digest

    classes = pd.Series(kinds, index=df.index)
    groups = {
        "ORIGINAL": set(),
        "WITHOUT_DOMINANT_CLUSTER": {CLUSTER},
        "WITHOUT_PRIMARY_CANDIDATES": {CLUSTER, ADDITIONAL},
        "WITHOUT_KEYWORD_MATCHES": set(kinds) - {OUTSIDE},
    }
    scenarios = []
    for name, excluded in groups.items():
        retained = df.loc[~classes.isin(excluded)]
        if len(retained) + sum(freq[k] for k in excluded) != len(df):
            raise ValueError("Scenario reconciliation failed")
        year = pd.to_numeric(retained[YEAR], errors="coerce").eq(2023)
        us = year & retained.jurisdiction.eq("United States")
        sector = retained["victim.industry.name"].str.strip()
        scenarios.append([name, len(retained), len(df)-len(retained), int(year.sum()),
                          int(us.sum()), int((us & sector.eq("Educational")).sum()),
                          int((us & sector.eq("Finance")).sum()), digest])
    sensitivity = pd.DataFrame(scenarios, columns=[
        "scenario", "retained_records", "excluded_for_comparison", "records_2023",
        "us_2023", "us_educational_2023", "us_finance_2023", "source_sha256",
    ])
    metrics = {
        "source_sha256": digest, "total_records": len(df), "keyword_matches": len(candidates),
        **{k: freq[k] for k in (CLUSTER, ADDITIONAL, CONTEXT, CHRONOLOGY, OTHER)},
        "primary_candidates": n + freq[ADDITIONAL],
        "cluster_unique_incident_ids": cluster.source_incident_id.nunique(),
        "cluster_distinct_urls": len(counts), "cluster_url_associations": sum(counts.values()),
        "cluster_multiple_url_records": sum(v > 1 for v in cluster.url_count),
        "designated_reference": TOP, "cluster_designated_url_records": counts[TOP],
        **{k: deps[k] for k in DEPENDENCIES},
        "cluster_designated_only_pct": round(100 * deps["DOMINANT_ONLY"] / n, 2) if n else "",
        "cluster_designated_coverage_pct": round(100 * counts[TOP] / n, 2) if n else "",
        "campaign_review": "PENDING", "partition_leakage": "NOT_TESTED",
    }
    checks = ["candidate_reconciliation", "url_reconciliation",
              "scenario_reconciliation"]
    summary = pd.DataFrame(
        [(k, v, "OBSERVED") for k, v in metrics.items()] +
        [(k, "PASS", "PASS") for k in checks], columns=["metric", "value", "validation_status"]
    )
    return {SUMMARY: summary, REGISTER: candidates, SOURCES: sources, SCENARIOS: sensitivity}


def audit(raw, normalized, out):
    tables = calculate(*inputs(raw, normalized))
    tables[SUMMARY].loc[len(tables[SUMMARY])] = ["source_alignment", "PASS", "PASS"]
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        for name, frame in tables.items():
            frame.to_csv(Path(tmp) / name, index=False)
        for name in (REGISTER, SOURCES, SCENARIOS, SUMMARY):
            (Path(tmp) / name).replace(out / name)
    return tables


if __name__ == "__main__":
    reports = audit(RAW, NORMALIZED, OUT)
    print(reports[SUMMARY].to_string(index=False))
    print(reports[SCENARIOS].drop(columns="source_sha256").to_string(index=False))
