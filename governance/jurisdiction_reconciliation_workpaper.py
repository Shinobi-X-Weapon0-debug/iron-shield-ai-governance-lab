from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
GOVERNANCE = ROOT / "governance"

COVERAGE_FILE = GOVERNANCE / "iron_shield_geographic_coverage_audit.csv"
EXCEPTIONS_FILE = GOVERNANCE / "iron_shield_geographic_record_exceptions.csv"
REGISTER_FILE = GOVERNANCE / "iron_shield_excluded_country_code_register.csv"
NORMALIZED_FILE = ROOT / "data" / "processed" / "vcdb_normalized.csv"
OUTPUT_FILE = GOVERNANCE / "iron_shield_jurisdiction_reconciliation_workpaper.csv"


def read_coverage_metrics(path):
    frame = pd.read_csv(
        path,
        dtype="string",
        keep_default_na=False,
    )
    return dict(zip(frame["metric"], frame["value"]))


def require_columns(frame, columns, filename):
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(
            f"{filename} is missing required columns: {missing}"
        )


def main():
    for path in [
        COVERAGE_FILE,
        EXCEPTIONS_FILE,
        REGISTER_FILE,
        NORMALIZED_FILE,
    ]:
        if not path.exists():
            raise FileNotFoundError(path)

    coverage = read_coverage_metrics(COVERAGE_FILE)

    exceptions = pd.read_csv(
        EXCEPTIONS_FILE,
        dtype="string",
        keep_default_na=False,
    )

    register = pd.read_csv(
        REGISTER_FILE,
        dtype="string",
        keep_default_na=False,
    )

    normalized = pd.read_csv(
        NORMALIZED_FILE,
        dtype="string",
        keep_default_na=False,
    )

    require_columns(
        exceptions,
        [
            "source_row_number",
            "source_incident_id",
            "source_record_id",
            "record_classification",
            "included_country_codes",
            "excluded_country_codes",
            "normalized_jurisdiction",
        ],
        EXCEPTIONS_FILE.name,
    )

    require_columns(
        normalized,
        [
            "source_row_number",
            "source_record_id",
            "incident_id",
            "jurisdiction",
        ],
        NORMALIZED_FILE.name,
    )

    require_columns(
        register,
        [
            "country_code",
            "has_observed_records",
        ],
        REGISTER_FILE.name,
    )

    # Independent record-level reconciliation

    if len(normalized) != int(coverage["normalized_record_count"]):
        raise ValueError(
            "Normalized record count differs from coverage evidence."
        )

    for label, frame in [
        ("Normalized dataset", normalized),
        ("Exception register", exceptions),
    ]:
        for field in ["source_row_number", "source_record_id"]:
            if frame[field].str.strip().eq("").any():
                raise ValueError(f"{label}: blank {field}.")

            if frame[field].duplicated().any():
                raise ValueError(f"{label}: duplicate {field}.")

    expected_rows = pd.Series(
        range(2, len(normalized) + 2),
        dtype="string",
        index=normalized.index,
    )

    if not normalized["source_row_number"].equals(expected_rows):
        raise ValueError(
            "Normalized source row numbering is inconsistent."
        )

    reference = normalized[
        [
            "source_row_number",
            "source_record_id",
            "incident_id",
            "jurisdiction",
        ]
    ].rename(
        columns={
            "source_record_id": "expected_record_id",
            "incident_id": "expected_incident_id",
            "jurisdiction": "expected_jurisdiction",
        }
    )

    reconciled = exceptions.merge(
        reference,
        on="source_row_number",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    if not reconciled["_merge"].eq("both").all():
        raise ValueError(
            "Exception rows are missing from normalized data."
        )

    comparisons = [
        ("source_record_id", "expected_record_id"),
        ("source_incident_id", "expected_incident_id"),
        ("normalized_jurisdiction", "expected_jurisdiction"),
    ]

    for actual, expected in comparisons:
        mismatch = reconciled[actual].ne(reconciled[expected])

        if mismatch.any():
            rows = reconciled.loc[
                mismatch, "source_row_number"
            ].head(10).tolist()

            raise ValueError(
                f"{actual} reconciliation failed for "
                f"{int(mismatch.sum())} records. "
                f"Example source rows: {rows}"
            )

    reconciled_record_count = len(reconciled)

    indicators = (
        exceptions["excluded_country_codes"]
        .str.split("|", regex=False)
        .explode()
        .str.strip()
    )

    indicators = indicators[indicators.ne("")]
    indicator_counts = indicators.value_counts()

    exception_indicators = set(indicators)

    observed_register = set(
        register.loc[
            register["has_observed_records"].str.lower().eq("true"),
            "country_code",
        ]
    )

    if exception_indicators != observed_register:
        raise ValueError(
            "Excluded indicator reconciliation failed. "
            f"Only in exceptions: {sorted(exception_indicators - observed_register)}. "
            f"Only in register: {sorted(observed_register - exception_indicators)}."
        )

    blank_register_codes = int(register["country_code"].eq("").sum())

    if blank_register_codes:
        raise ValueError(
            f"Excluded country register contains {blank_register_codes} blank codes."
        )

    classification_counts = (
        exceptions["record_classification"].value_counts()
    )

    excluded_only_count = int(
        classification_counts.get("EXCLUDED_ONLY", 0)
    )

    mixed_count = int(
        classification_counts.get("MIXED_INCLUDED_AND_EXCLUDED", 0)
    )

    exception_record_count = len(exceptions)

    expected_excluded_only = int(
        coverage["excluded_only_record_count"]
    )

    expected_mixed = int(
        coverage["mixed_country_record_count"]
    )

    expected_exception_records = int(
        coverage["records_with_any_excluded_flag"]
    )

    if excluded_only_count != expected_excluded_only:
        raise ValueError("Excluded-only record count does not reconcile.")

    if mixed_count != expected_mixed:
        raise ValueError("Mixed-country record count does not reconcile.")

    if exception_record_count != expected_exception_records:
        raise ValueError("Total exception record count does not reconcile.")

    raw_count = int(coverage["raw_record_count"])
    normalized_count = int(coverage["normalized_record_count"])

    if raw_count != normalized_count:
        raise ValueError("Raw and normalized record counts do not reconcile.")

    if len(observed_register) != int(
        coverage["excluded_codes_with_observed_records"]
    ):
        raise ValueError("Observed excluded indicator count does not reconcile.")

    total_occurrences = int(indicator_counts.sum())

    unknown_count = int(indicator_counts.get("Unknown", 0))

    top_five = indicator_counts.head(5)
    top_five_count = int(top_five.sum())
    top_five_percentage = round(
        top_five_count / total_occurrences * 100,
        2,
    )

    top_five_summary = "; ".join(
        f"{code}={count}"
        for code, count in top_five.items()
    )

    indicator_counts_per_record = (
        exceptions["excluded_country_codes"]
        .str.split("|", regex=False)
        .apply(
            lambda values: len([
                value.strip()
                for value in values
                if value.strip()
            ])
        )
    )

    multi_indicator_records = exceptions.loc[
        indicator_counts_per_record.gt(1)
    ]

    mixed_records = exceptions.loc[
        exceptions["record_classification"].eq(
            "MIXED_INCLUDED_AND_EXCLUDED"
        )
    ]

    metrics = [
        (
            "raw_record_count",
            raw_count,
            "Number of source records in the raw dataset.",
        ),
        (
            "normalized_record_count",
            normalized_count,
            "Number of records represented in the normalized dataset.",
        ),
        (
            "record_count_reconciliation",
            "PASS",
            "Raw and normalized record counts reconcile.",
        ),
        (
            "excluded_only_record_count",
            excluded_only_count,
            "Records containing excluded indicators without an included indicator.",
        ),
        (
            "mixed_country_record_count",
            mixed_count,
            "Records containing both included and excluded indicators.",
        ),
        (
            "exception_record_count",
            exception_record_count,
            "Records with at least one excluded indicator.",
        ),
        (
            "excluded_indicator_occurrences",
            total_occurrences,
            "Total individual excluded indicator occurrences across exception records.",
        ),
        (
            "distinct_excluded_indicators",
            len(exception_indicators),
            "Distinct excluded indicator values observed in exception records.",
        ),
        (
            "unknown_indicator_occurrences",
            unknown_count,
            "Occurrences of the literal source indicator value Unknown.",
        ),
        (
            "top_five_excluded_indicators",
            top_five_summary,
            "Five most frequently observed excluded indicator values.",
        ),
        (
            "top_five_indicator_concentration_pct",
            top_five_percentage,
            "Percentage of all excluded indicator occurrences represented by the top five values.",
        ),
        (
            "observed_register_indicator_count",
            len(observed_register),
            "Distinct observed indicators in the excluded country register.",
        ),
        (
            "indicator_reconciliation",
            "PASS",
            "Observed indicators in the exception records match the register exactly.",
        ),
        (
            "blank_register_codes",
            blank_register_codes,
            "Blank indicator values in the excluded country register.",
        ),
        (
            "multi_indicator_exception_record_count",
            len(multi_indicator_records),
            "Exception records containing more than one excluded indicator.",
        ),
        (
            "mixed_record_source_row",
            mixed_records.iloc[0]["source_row_number"] if not mixed_records.empty else "NONE",
            "Source row number of the mixed included and excluded record.",
        ),
        (
            "mixed_record_included_codes",
            mixed_records.iloc[0]["included_country_codes"] if not mixed_records.empty else "NONE",
            "Included indicators recorded on the mixed record.",
        ),
        (
            "mixed_record_excluded_codes",
            mixed_records.iloc[0]["excluded_country_codes"] if not mixed_records.empty else "NONE",
            "Excluded indicators recorded on the mixed record.",
        ),
        (
            "mixed_record_normalized_jurisdiction",
            mixed_records.iloc[0]["normalized_jurisdiction"] if not mixed_records.empty else "NONE",
            "Single normalized jurisdiction assigned to the mixed record.",
        ),
        (
            "reconciled_exception_record_count",
            reconciled_record_count,
            "Exception records matched to normalized source rows.",
        ),
        (
            "unmatched_exception_records",
            int(reconciled["_merge"].ne("both").sum()),
            "Exception records without a normalized source row.",
        ),
        (
            "source_record_id_mismatches",
            int(reconciled["source_record_id"].ne(
                reconciled["expected_record_id"]
            ).sum()),
            "Generated source record identifiers that do not match.",
        ),
        (
            "source_incident_id_mismatches",
            int(reconciled["source_incident_id"].ne(
                reconciled["expected_incident_id"]
            ).sum()),
            "Original incident identifiers that do not match.",
        ),
        (
            "normalized_jurisdiction_mismatches",
            int(reconciled["normalized_jurisdiction"].ne(
                reconciled["expected_jurisdiction"]
            ).sum()),
            "Jurisdiction assignments that do not match.",
        ),
        (
            "record_level_reconciliation",
            "PASS",
            "All exception rows, identifiers and jurisdictions reconcile.",
        ),
        (
            "overall_reconciliation_status",
            "PASS",
            "All programmed record and indicator reconciliation checks passed.",
        ),
    ]

    output = pd.DataFrame(
        metrics,
        columns=["metric", "value", "interpretation"],
    )

    output["evidence_references"] = (
        "iron_shield_geographic_coverage_audit.csv; "
        "iron_shield_geographic_record_exceptions.csv; "
        "iron_shield_excluded_country_code_register.csv; "
        "data/processed/vcdb_normalized.csv"
    )

    # Distinguish validation controls from observations.
    control_metrics = {
        "record_count_reconciliation",
        "indicator_reconciliation",
        "blank_register_codes",
        "unmatched_exception_records",
        "source_record_id_mismatches",
        "source_incident_id_mismatches",
        "normalized_jurisdiction_mismatches",
        "record_level_reconciliation",
        "overall_reconciliation_status",
    }

    if not control_metrics.issubset(set(output["metric"])):
        raise ValueError("Required validation metrics are missing.")

    if output["metric"].duplicated().any():
        raise ValueError("Duplicate workpaper metrics detected.")

    output["validation_status"] = "OBSERVED"

    output.loc[
        output["metric"].isin(control_metrics),
        "validation_status",
    ] = "PASS"

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT_FILE, index=False)

    print("JURISDICTION RECONCILIATION WORKPAPER")
    print("------------------------------------")
    print(f"Raw records: {raw_count}")
    print(f"Normalized records: {normalized_count}")
    print(f"Excluded-only records: {excluded_only_count}")
    print(f"Mixed records: {mixed_count}")
    print(f"Excluded indicator occurrences: {total_occurrences}")
    print(f"Distinct excluded indicators: {len(exception_indicators)}")
    print(f"Unknown indicator occurrences: {unknown_count}")
    print(f"Top five indicators: {top_five_summary}")
    print(f"Top five concentration: {top_five_percentage}%")
    print(f"Multi-indicator exception records: {len(multi_indicator_records)}")
    print("Indicator reconciliation: PASS")
    print("Overall reconciliation: PASS")
    print(f"Output: {OUTPUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()