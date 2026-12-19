"""Reconcile VCDB industry labels. No input edits, imputation or taxonomy changes."""

import hashlib
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data/raw/vcdb/vcdb.csv"
NORMALIZED_FILE = ROOT / "data/processed/vcdb_normalized.csv"
OUTPUT_DIR = ROOT / "governance"
SUMMARY = "iron_shield_industry_label_integrity_audit.csv"
MAPPING = "iron_shield_industry_label_mapping.csv"
EXCEPTIONS = "iron_shield_industry_taxonomy_exceptions.csv"
LABEL = "victim.industry.name"
# Explicit review list only. This is not an authoritative industry dictionary.
PROPOSALS = {"Accomodation": "Accommodation"}
EXCEPTION_COLUMNS = [
    "source_row_number", "source_record_id", "source_incident_id",
    "original_label", "trimmed_label", "proposed_canonical_label",
    "reason", "review_status", "source_sha256",
]


def read_columns(path, columns):
    # Preserve literal 'NA', empty strings and whitespace for exact comparison.
    return pd.read_csv(path, usecols=columns, dtype="string", keep_default_na=False)[columns]


def audit(raw_file, normalized_file, output_dir):
    """Check the full snapshot before publishing any CSV. Fail closed on collisions."""
    with raw_file.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    raw = read_columns(raw_file, ["incident_id", LABEL])
    normalized = read_columns(normalized_file, [
        "source_row_number", "source_record_id", "incident_id", LABEL
    ])
    if raw.empty or len(raw) != len(normalized):
        raise ValueError("Empty input or unequal record counts")

    counts = Counter()
    origins = {}
    pending = []
    paired = zip(raw.itertuples(index=False, name=None),
                 normalized.itertuples(index=False, name=None), strict=True)
    for number, (source, target) in enumerate(paired, start=2):
        incident, original = source
        row, record, normalized_id, label = target
        expected = f"VCDB-{digest[:12]}-{number - 1:06d}"
        if row != str(number) or record != expected or incident != normalized_id:
            raise ValueError(f"Identifier or row mismatch at source row {number}")
        if original != label:
            raise ValueError(f"Industry label mismatch at source row {number}")

        trimmed = label.strip()
        if not trimmed:
            raise ValueError(f"Blank industry label at source row {number}")
        first = origins.setdefault(trimmed, (label, number))
        if first[0] != label:
            raise ValueError(
                f"Category collision at rows {first[1]} and {number}: "
                f"{first[0]!r} and {label!r} both trim to {trimmed!r}"
            )
        counts[label] += 1
        if trimmed in PROPOSALS:
            pending.append([
                row, record, incident, label, trimmed, PROPOSALS[trimmed],
                "Spelling review only. No substitution applied.", "PENDING", digest
            ])

    entries = []
    leading = trailing = affected = removed = 0
    for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        trimmed = label.strip()
        left = len(label) - len(label.lstrip())
        right = len(label) - len(label.rstrip())
        leading += count if left else 0
        trailing += count if right else 0
        affected += count if left or right else 0
        removed += (left + right) * count
        entries.append({
            "original_label": label,
            "original_label_escaped": ascii(label),
            "trimmed_label": trimmed,
            "leading_characters": left,
            "trailing_characters": right,
            "characters_removed_per_record": left + right,
            "record_count": count,
            "proposed_canonical_label": PROPOSALS.get(trimmed, ""),
            "proposal_status": "PENDING" if trimmed in PROPOSALS else "NO_PROPOSAL",
            "source_sha256": digest,
        })
    if sum(item["record_count"] for item in entries) != len(raw):
        raise ValueError("Mapping count reconciliation failed")
    if len(origins) != len(counts):
        raise ValueError("Distinct category count changed")
    if sum(count for label, count in counts.items() if label.strip() in PROPOSALS) != len(pending):
        raise ValueError("Taxonomy exception count mismatch")

    observed = {
        "source_sha256": digest,
        "raw_record_count": len(raw),
        "normalized_record_count": len(normalized),
        "original_distinct_labels": len(counts),
        "trimmed_distinct_labels": len(origins),
        "leading_whitespace_records": leading,
        "trailing_whitespace_records": trailing,
        "records_changed_by_trimming": affected,
        "whitespace_characters_removed_in_mapping": removed,
        "unknown_after_trimming": sum(n for k, n in counts.items() if k.strip() == "Unknown"),
        "taxonomy_exception_records": len(pending),
        "taxonomy_review": "PENDING" if pending else "NO_PROPOSAL",
    }
    controls = {
        "row_and_identifier_alignment": "PASS",
        "exact_label_mismatches": 0,
        "blank_trimmed_labels": 0,
        "category_collisions": 0,
        "mapping_reconciliation": "PASS",
        "exception_reconciliation": "PASS",
    }
    report = pd.DataFrame(
        [(key, value, status)
         for metrics, status in ((observed, "OBSERVED"), (controls, "PASS"))
         for key, value in metrics.items()],
        columns=["metric", "value", "validation_status"],
    )
    report["evidence_references"] = f"{raw_file.name} | {normalized_file.name}"
    mapping = pd.DataFrame(entries)
    exceptions = pd.DataFrame(pending, columns=EXCEPTION_COLUMNS)
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = [(MAPPING, mapping), (EXCEPTIONS, exceptions), (SUMMARY, report)]
    with TemporaryDirectory(dir=output_dir) as folder:
        stage = Path(folder)
        for name, frame in outputs:
            frame.to_csv(stage / name, index=False)
        for name, _ in outputs:
            (stage / name).replace(output_dir / name)
    return report, mapping, exceptions


if __name__ == "__main__":
    summary, _, _ = audit(RAW_FILE, NORMALIZED_FILE, OUTPUT_DIR)
    print(summary.drop(columns="evidence_references").to_string(index=False))
    print("Outputs", OUTPUT_DIR / SUMMARY, OUTPUT_DIR / MAPPING,
          OUTPUT_DIR / EXCEPTIONS, sep="\n")
