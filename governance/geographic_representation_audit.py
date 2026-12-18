from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ingestion.vcdb_ingestion import (
    COUNTRY_CODES,
    JURISDICTION_GROUPS,
)

RAW_FILE = ROOT / "data" / "raw" / "vcdb" / "vcdb.csv"
NORMALIZED_FILE = ROOT / "data" / "processed" / "vcdb_normalized.csv"

SUMMARY_FILE = ROOT / "governance" / "iron_shield_geographic_coverage_audit.csv"
CODE_REGISTER_FILE = ROOT / "governance" / "iron_shield_excluded_country_code_register.csv"
EXCEPTION_FILE = ROOT / "governance" / "iron_shield_geographic_record_exceptions.csv"


def main():
    print("IRON SHIELD | GEOGRAPHIC REPRESENTATION AUDIT")
    print("=" * 90)

    if not RAW_FILE.exists():
        raise FileNotFoundError(f"Raw VCDB file not found: {RAW_FILE}")

    if not NORMALIZED_FILE.exists():
        raise FileNotFoundError(
            f"Normalized VCDB file not found: {NORMALIZED_FILE}"
        )

    raw = pd.read_csv(RAW_FILE, low_memory=False)
    normalized = pd.read_csv(NORMALIZED_FILE, low_memory=False)
    required_normalized_columns = [
        "source_row_number",
        "source_record_id",
        "incident_id",
        "jurisdiction",
    ]

    missing_normalized_columns = [
        column for column in required_normalized_columns
        if column not in normalized.columns
    ]

    if missing_normalized_columns:
        raise ValueError(
            "Normalized dataset is missing required columns: "
            f"{missing_normalized_columns}"
        )
    if len(raw) != len(normalized):
        raise ValueError(
            "Raw and normalized record counts differ. "
            "Record-level reconciliation cannot proceed safely."
        )
    expected_row_numbers = pd.Series(
        range(2, len(raw) + 2),
        index=normalized.index,
        dtype="int64",
    )

    actual_row_numbers = pd.to_numeric(
        normalized["source_row_number"],
        errors="coerce",
    )

    if not actual_row_numbers.equals(expected_row_numbers):
        raise ValueError(
            "Normalized source row numbers do not align with raw CSV rows."
        )

    if not raw["incident_id"].astype("string").equals(
        normalized["incident_id"].astype("string")
    ):
        raise ValueError(
            "Raw and normalized incident IDs do not align row by row."
        )
    all_country_fields = sorted(
        column
        for column in raw.columns
        if column.startswith("victim.country.")
    )
    if not all_country_fields:
            raise ValueError("No victim.country fields found in raw data.")
            
    included_fields = [
        f"victim.country.{code}"
        for code in COUNTRY_CODES
        if f"victim.country.{code}" in raw.columns
    ]

    excluded_fields = sorted(
        set(all_country_fields) - set(included_fields)
    )
    missing_normalized_country_fields = [
        column for column in all_country_fields
        if column not in normalized.columns
    ]

    if missing_normalized_country_fields:
        raise ValueError(
            "Normalized dataset is missing country indicator fields: "
            f"{missing_normalized_country_fields}"
        )

    for column in all_country_fields:
        raw_values = raw[column].astype("string").fillna("")
        normalized_values = normalized[column].astype("string").fillna("")

        if not raw_values.equals(normalized_values):
            raise ValueError(
                f"Country indicator values changed during normalization: {column}"
            )

    included_flags = raw[included_fields].eq(True)
    excluded_flags = raw[excluded_fields].eq(True)

    included_count = included_flags.sum(axis=1)
    excluded_count = excluded_flags.sum(axis=1)

    included_only = (included_count > 0) & (excluded_count == 0)
    excluded_only = (included_count == 0) & (excluded_count > 0)
    mixed = (included_count > 0) & (excluded_count > 0)
    neither = (included_count == 0) & (excluded_count == 0)

    classifications = {
        "INCLUDED_ONLY": included_only,
        "EXCLUDED_ONLY": excluded_only,
        "MIXED_INCLUDED_AND_EXCLUDED": mixed,
        "NO_COUNTRY_FLAGS": neither,
    }

    if sum(int(mask.sum()) for mask in classifications.values()) != len(raw):
        raise ValueError("Record classification does not reconcile.")

    # Build excluded country-code frequency register.
    code_rows = []

    for field in excluded_fields:
        code = field.replace("victim.country.", "")
        flags = raw[field].eq(True)

        code_rows.append(
            {
                "country_code": code,
                "source_field": field,
                "records_with_flag": int(flags.sum()),
                "included_in_ingestion": False,
                "has_observed_records": bool(flags.any()),
            }
        )

    code_register = pd.DataFrame(code_rows)

    if not code_register.empty:
        code_register = code_register.sort_values(
            ["records_with_flag", "country_code"],
            ascending=[False, True],
        )

    # Build record-level exceptions without modifying source records.
    exception_rows = []

    exception_mask = excluded_only | mixed

    for idx in raw.index[exception_mask]:
        included_codes = [
            field.replace("victim.country.", "")
            for field in included_fields
            if bool(included_flags.at[idx, field])
        ]

        excluded_codes = [
            field.replace("victim.country.", "")
            for field in excluded_fields
            if bool(excluded_flags.at[idx, field])
        ]

        if bool(mixed.at[idx]):
            classification = "MIXED_INCLUDED_AND_EXCLUDED"
        else:
            classification = "EXCLUDED_ONLY"

        source_record_id = (
            raw.at[idx, "incident_id"]
            if "incident_id" in raw.columns
            else pd.NA
        )

        normalized_jurisdiction = (
            normalized.at[idx, "jurisdiction"]
            if "jurisdiction" in normalized.columns
            else pd.NA
        )

        exception_rows.append(
            {
                "source_row_number": idx + 2,
                "source_incident_id": source_record_id,
                "source_record_id": normalized.at[idx, "source_record_id"],
                "record_classification": classification,
                "included_country_codes": "|".join(included_codes),
                "excluded_country_codes": "|".join(excluded_codes),
                "normalized_jurisdiction": normalized_jurisdiction,
            }
        )

    exceptions = pd.DataFrame(
        exception_rows,
        columns=[
            "source_row_number",
            "source_incident_id",
            "source_record_id",
            "record_classification",
            "included_country_codes",
            "excluded_country_codes",
            "normalized_jurisdiction",
        ],
    )

    # Summarize source-field and record-level coverage.
    observed_excluded_codes = int(
        code_register["has_observed_records"].sum()
    )

    summary_rows = [
        ("raw_record_count", len(raw)),
        ("normalized_record_count", len(normalized)),
        ("raw_country_indicator_field_count", len(all_country_fields)),
        ("configured_country_code_count", len(COUNTRY_CODES)),
        ("included_country_field_count", len(included_fields)),
        ("excluded_country_field_count", len(excluded_fields)),
        ("excluded_codes_with_observed_records", observed_excluded_codes),
        ("included_only_record_count", int(included_only.sum())),
        ("excluded_only_record_count", int(excluded_only.sum())),
        ("mixed_country_record_count", int(mixed.sum())),
        ("no_country_flag_record_count", int(neither.sum())),
        ("records_with_any_excluded_flag", int((excluded_count > 0).sum())),
        ("records_with_any_included_flag", int((included_count > 0).sum())),
        (
            "unassigned_records_with_excluded_only_flags",
            int(
                (
                    normalized["jurisdiction"].eq("Unassigned")
                    & excluded_only
                ).sum()
            ) if "jurisdiction" in normalized.columns else -1,
        ),
        (
            "unassigned_records_with_included_flags",
            int(
                (
                    normalized["jurisdiction"].eq("Unassigned")
                    & (included_count > 0)
                ).sum()
            ) if "jurisdiction" in normalized.columns else -1,
        ),
    ]

    summary = pd.DataFrame(
        summary_rows,
        columns=["metric", "value"],
    ).astype({"value": "object"})

    # Record the configured mapping as audit context.
    mapping_text = "; ".join(
        f"{group}={','.join(codes)}"
        for group, codes in JURISDICTION_GROUPS.items()
    )

    summary.loc[len(summary)] = [
        "configured_jurisdiction_groups",
        mapping_text,
    ]

    ROOT.joinpath("governance").mkdir(exist_ok=True)

    summary.to_csv(SUMMARY_FILE, index=False)
    code_register.to_csv(CODE_REGISTER_FILE, index=False)
    exceptions.to_csv(EXCEPTION_FILE, index=False)

    print("\nRECONCILIATION")
    print("-" * 90)

    for name, mask in classifications.items():
        print(f"{name:<38} {int(mask.sum()):>8,}")

    print(f"\nRaw country fields:                 {len(all_country_fields):,}")
    print(f"Included country fields:            {len(included_fields):,}")
    print(f"Excluded country fields:            {len(excluded_fields):,}")
    print(f"Excluded codes with observed data:  {observed_excluded_codes:,}")

    print("\nOUTPUT FILES")
    print("-" * 90)
    print(SUMMARY_FILE.relative_to(ROOT))
    print(CODE_REGISTER_FILE.relative_to(ROOT))
    print(EXCEPTION_FILE.relative_to(ROOT))

    print("\nGEOGRAPHIC REPRESENTATION AUDIT COMPLETE")


if __name__ == "__main__":
    main()
