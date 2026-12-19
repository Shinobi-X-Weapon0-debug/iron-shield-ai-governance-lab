from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent

OUTPUT = (
    ROOT / "governance"
    / "iron_shield_feature_candidate_evidence_workpaper.csv"
)

PROFILE_REF = "governance/iron_shield_feature_candidate_profile.csv"
GEOGRAPHIC_COVERAGE_REF = "governance/iron_shield_geographic_coverage_audit.csv"
GEOGRAPHIC_EXCEPTIONS_REF = "governance/iron_shield_geographic_record_exceptions.csv"
EXCLUDED_COUNTRY_REGISTER_REF = "governance/iron_shield_excluded_country_code_register.csv"
JURISDICTION_RECONCILIATION_REF = (
    "governance/iron_shield_jurisdiction_reconciliation_workpaper.csv"
)
INDUSTRY_DEPENDENCY_REF = (
    "governance/iron_shield_industry_code_dependency_audit.csv"
)
INDUSTRY_EXCEPTIONS_REF = (
    "governance/iron_shield_industry_classification_exceptions.csv"
)
FEATURE_DEPENDENCY_REF = (
    "governance/iron_shield_feature_dependency_assessment.csv"
)
OBJECTIVES = {
    "OBJ-01": "Historical Incident Pattern Discovery",
    "OBJ-02": "Unusual Incident Profile Detection",
}

FEATURES = {
    "jurisdiction": {
        "business_relevance": (
            "Jurisdiction may provide geographic context for historical "
            "incident grouping and profile comparison. Its usefulness "
            "remains conditional on the analytical purpose and source "
            "reporting characteristics."
        ),
        "data_quality": (
            "11,730 raw and normalized records reconcile. The normalized "
            "jurisdiction field has six distinct values and zero nulls. "
            "However, 1,916 records (16.33%) are Unassigned because they "
            "have excluded-only country indicators. The geographic audit "
            "identified 252 source country-indicator fields, of which 31 "
            "are configured and 221 are excluded. Of the excluded "
            "indicators, 116 have observed records. Unassigned is therefore "
            "a coverage classification, not evidence of missing or invalid "
            "source records."
        ),

        "representation": (
            "The six normalized categories are United States 8,473 "
            "(72.23%), Unassigned 1,916 (16.33%), United Kingdom 632 "
            "(5.39%), European Union 464 (3.96%), Australia 209 (1.78%), "
            "and Singapore 36 (0.31%). The United States is heavily "
            "dominant, while Singapore has a very small sample. The "
            "normalized field uses a single jurisdiction label and does "
            "not preserve the full complexity of multi-country incidents."
        ),
        "bias_and_representativeness": (
            "The dataset's geographic distribution may reflect source "
            "coverage, incident reporting practices and collection "
            "criteria rather than the true global distribution of cyber "
            "incidents. United States records account for 72.23% of the "
            "dataset, while Singapore accounts for only 0.31% (36 "
            "records). The 16.33% Unassigned share further limits "
            "geographic interpretation. These imbalances may affect "
            "comparisons between jurisdictions. Without an independent "
            "representativeness benchmark, the field must not support "
            "country-level threat rankings, incident prevalence estimates "
            "or conclusions about relative cyber risk."
        ),
        "feature_dependencies": (
            "The normalized jurisdiction field is derived from 31 "
            "configured country indicators grouped into five jurisdiction "
            "categories. The raw source contains 252 country-indicator "
            "fields; 221 are excluded from the configured representation, "
            "and 116 of those excluded indicators have observed records. "
            "The audit identified one mixed record containing United "
            "States and Norway indicators. It is normalized as United "
            "States because Norway is outside the configured groups. "
            "No records matched multiple configured jurisdiction groups. "
            "The normalized field overlaps with its underlying geographic "
            "indicators and may proxy reporting coverage or legal context. "
            "Avoid using multiple geographic representations together "
            "by default. Coverage, proxy effects and fairness require "
            "further assessment before model use."
        ),
        "leakage_and_temporal_validity": (
            "Jurisdiction describes the geographic classification of a "
            "historical incident. The available evidence does not establish "
            "when the underlying country indicators became available "
            "relative to incident occurrence, disclosure or a hypothetical "
            "screening decision. The single-label normalization also "
            "simplifies multi-country context. Predictive-time availability "
            "and temporal validity remain unverified. Restrict interpretation "
            "to retrospective descriptive analysis until point-in-time "
            "evidence and an approved validation design are available."
        ),
    },
    "victim.industry.name": {
        "business_relevance": (
            "Broad victim industry may support sector-based historical "
            "incident grouping and comparison. It is a contextual "
            "dimension, not evidence that an industry caused an incident."
        ),
        "data_quality": (
            "11,730 records; 21 distinct categories; zero blank or null "
            "values in the normalized analytical field. The explicit "
            "Unknown category contains 232 records (1.98%)."
        ),
        "representation": (
            "Healthcare accounts for 2,852 records (24.31%) and Public "
            "for 2,548 (21.72%). The top three categories account for "
            "56.13%; the top five account for 74.37%. Agriculture has "
            "seven records and Management has fifteen, indicating a "
            "long tail of low-frequency categories."
        ),
        "bias_and_representativeness": (
            "The observed sector distribution reflects the composition "
            "and reporting coverage of the public incident dataset. "
            "It should not be interpreted as the relative cyber risk "
            "or breach incidence of each industry. Small categories "
            "may be unstable in clustering or anomaly analysis."
        ),
        "feature_dependencies": (
            "All 11,730 records have paired broad industry and detailed "
            "industry-code values. The 927 distinct detailed codes each "
            "map to exactly one broad category in this dataset. The "
            "dependency assessment identifies the detailed code as an "
            "alternative representation. Prefer the broad category and "
            "do not combine both by default. Assess category support and "
            "Unknown handling before any model-specific approval. The "
            "Unknown category contains six detailed codes; 224 of its "
            "232 records use code 000."
        ),
        "leakage_and_temporal_validity": (
            "The field describes the victim industry associated with a "
            "historical incident. The available evidence does not establish "
            "whether the industry value was recorded or available before "
            "the incident or at a hypothetical decision point. "
            "Predictive-time availability remains unverified."
        ),
    },
}
OBJ01_JURISDICTION_FINDINGS = {
    "business_relevance": (
        "Jurisdiction may provide geographic context for historical "
        "incident grouping and profile comparison. Its usefulness "
        "remains conditional on the analytical purpose and source "
        "reporting characteristics."
    ),
    "data_quality": (
        "11,730 records; six distinct values; zero blank or null "
        "values in the normalized analytical field. The explicit "
        "Unassigned category contains 1,916 records (16.33%)."
    ),
    "representation": (
        "United States accounts for 8,473 records (72.23%). "
        "Unassigned accounts for 1,916 (16.33%). United Kingdom "
        "accounts for 632 (5.39%), European Union 464 (3.96%), "
        "Australia 209 (1.78%), and Singapore 36 (0.31%). "
        "The largest category represents 72.23%; the top three "
        "categories represent 93.96% of all records."
    ),
    "bias_and_representativeness": (
        "The dataset is a collection of publicly reported incidents "
        "and is not a representative sample of global cyber incidents. "
        "The United States concentration and Unassigned records may "
        "reflect source coverage, reporting practices and dataset "
        "construction rather than underlying incident prevalence. "
        "The small Singapore sample may be underrepresented."
    ),
    "feature_dependencies": (
        "The feature dependency assessment identifies overlap between "
        "normalized jurisdiction and the 252 source country indicators. "
        "Geography may proxy reporting coverage or legal context. "
        "Select one geographic representation by default and assess "
        "coverage, proxy effects and fairness before any model use."
    ),
    "leakage_and_temporal_validity": (
        "The field describes historical incident jurisdiction. "
        "The available evidence does not establish when this value "
        "became available relative to an incident or a hypothetical "
        "decision point. Predictive-time availability remains "
        "unverified."
    ),
}
OBJ01_INDUSTRY_FINDINGS = {
    "business_relevance": (
        "Broad victim industry may support sector-based historical "
        "incident grouping and comparison. It is a contextual "
        "dimension, not evidence that an industry caused an incident."
    ),
    "data_quality": (
        "11,730 records; 21 distinct categories; zero blank or null "
        "values in the normalized analytical field. The explicit "
        "Unknown category contains 232 records (1.98%)."
    ),
    "representation": (
        "Healthcare accounts for 2,852 records (24.31%) and Public "
        "for 2,548 (21.72%). The top three categories account for "
        "56.13%; the top five account for 74.37%. Agriculture has "
        "seven records and Management has fifteen, indicating a "
        "long tail of low-frequency categories."
    ),
    "bias_and_representativeness": (
        "The observed sector distribution reflects the composition "
        "and reporting coverage of the public incident dataset. "
        "It should not be interpreted as the relative cyber risk "
        "or breach incidence of each industry. Small categories "
        "may be unstable in clustering or anomaly analysis."
    ),
    "feature_dependencies": (
        "All 11,730 records have paired broad industry and detailed "
        "industry-code values. The 927 distinct detailed codes each "
        "map to exactly one broad category in this dataset. The "
        "dependency assessment identifies the detailed code as an "
        "alternative representation. Prefer the broad category and "
        "do not combine both by default. Assess category support and "
        "Unknown handling before any model-specific approval. The "
        "Unknown category contains six detailed codes; 224 of its "
        "232 records use code 000."
    ),
    "leakage_and_temporal_validity": (
        "The field describes the victim industry associated with a "
        "historical incident. The available evidence does not establish "
        "whether the industry value was recorded or available before "
        "the incident or at a hypothetical decision point. "
        "Predictive-time availability remains unverified."
    ),
}
OBJ02_INDUSTRY_FINDINGS = {
    "business_relevance": (
        "Broad victim industry may support interpretable historical "
        "incident profile grouping and comparison. It provides "
        "organizational context but does not establish that an industry "
        "caused an incident or has greater underlying cyber risk."
    ),
    "data_quality": (
        "The normalized and analytical datasets each contain 11,730 "
        "records, with the broad industry field preserved row by row. "
        "There are 21 categories and no blank or null values; however, "
        "Unknown contains 232 records (1.98%). The detailed industry "
        "code field has 927 distinct values, no missing or blank codes, "
        "and one source-originated range-style value, 48-49, recorded "
        "under Transportation. That exception is confirmed in the "
        "original VCDB source but remains pending taxonomy validation. "
        "Preserve the original value without automatic recoding."
    ),
    "representation": (
        "Healthcare accounts for 2,852 records (24.31%) and Public "
        "for 2,548 (21.72%). The top five categories account for "
        "74.37% of records. Detailed codes have mixed lengths: "
        "84.17% are six characters, while 15.83% are shorter. "
        "Shorter codes may represent different taxonomy levels and "
        "must not be assumed invalid or automatically padded. "
        "Broad categories provide a more interpretable grouping level."
    ),
    "bias_and_representativeness": (
        "The observed industry distribution reflects the composition "
        "and reporting coverage of the public incident dataset, not "
        "industry population denominators or relative cyber risk. "
        "Healthcare and Public together account for 46.03% of records, "
        "while Agriculture has only seven records (0.06%). Small "
        "categories may produce unstable profile comparisons. "
        "Do not infer sector vulnerability, incident prevalence or "
        "causation from these counts."
    ),
    "feature_dependencies": (
        "The broad industry field and detailed industry code are both "
        "retained from the source and preserved row by row in the "
        "analytical dataset. The 927 distinct detailed codes each map "
        "to one broad category in the current audit, while individual "
        "broad categories aggregate multiple detailed codes. This "
        "demonstrates dataset-level mapping consistency, not external "
        "taxonomy validity. Prefer the broad category as the primary "
        "interpretable representation and do not combine both fields "
        "by default. The 48-49 exception remains pending taxonomy review."
    ),
    "leakage_and_temporal_validity": (
        "The industry fields describe the victim classification "
        "associated with a historical incident. The ingestion process "
        "does not apply industry-specific recoding, and both fields "
        "are preserved in the analytical dataset. However, the available "
        "evidence does not establish when the source classification "
        "became available relative to incident occurrence, disclosure "
        "or a hypothetical screening decision. Point-in-time availability "
        "and temporal validity remain unverified."
    ),
}
DIMENSIONS = [
    "business_relevance",
    "data_quality",
    "representation",
    "bias_and_representativeness",
    "feature_dependencies",
    "leakage_and_temporal_validity",
]


def require_file(path):
    if not path.exists():
        raise SystemExit(f"Missing evidence artifact: {path}")


def main():
    profile_path = ROOT / PROFILE_REF
    industry_dependency_path = ROOT / INDUSTRY_DEPENDENCY_REF
    industry_exceptions_path = ROOT / INDUSTRY_EXCEPTIONS_REF
    feature_dependency_path = ROOT / FEATURE_DEPENDENCY_REF
    geographic_coverage_path = ROOT / GEOGRAPHIC_COVERAGE_REF
    geographic_exceptions_path = ROOT / GEOGRAPHIC_EXCEPTIONS_REF
    excluded_country_register_path = ROOT / EXCLUDED_COUNTRY_REGISTER_REF

    jurisdiction_reconciliation_path = (
        ROOT / JURISDICTION_RECONCILIATION_REF
    )

    for path in [
        profile_path,
        industry_dependency_path,
        industry_exceptions_path,
        feature_dependency_path,
        geographic_coverage_path,
        geographic_exceptions_path,
        excluded_country_register_path,
        jurisdiction_reconciliation_path,
    ]:
        require_file(path)

    profile = pd.read_csv(profile_path)

    if len(profile) != 27:
        raise SystemExit(
            f"Unexpected profile row count: {len(profile)}"
        )

    industry_dependency = pd.read_csv(industry_dependency_path)
    code_rows = industry_dependency[
        industry_dependency["audit_level"].eq("CODE")
    ]

    if len(code_rows) != 927:
        raise SystemExit(
            f"Unexpected industry code count: {len(code_rows)}"
        )

    if not code_rows["mapping_status"].eq("ONE_CATEGORY").all():
        raise SystemExit(
            "Industry dependency audit contains unexpected mappings"
        )

    feature_dependency = pd.read_csv(
        feature_dependency_path,
        dtype="string",
    ).fillna("")

    required_fields = {
        "field_name",
        "dependency_group",
        "dependency_relationship",
        "leakage_risk",
        "model_input_decision",
        "assessment_rationale",
        "approval_conditions",
    }

    missing_columns = required_fields - set(feature_dependency.columns)

    if missing_columns:
        raise SystemExit(
            "Feature dependency assessment missing columns: "
            + ", ".join(sorted(missing_columns))
        )

    expected_dependency_decisions = {
        "jurisdiction": "CONDITIONAL",
        "victim.industry.name": "CANDIDATE_REQUIRES_APPROVAL",
    }

    for field_name, expected_decision in (
        expected_dependency_decisions.items()
    ):
        matches = feature_dependency[
            feature_dependency["field_name"].eq(field_name)
        ]

        if len(matches) != 1:
            raise SystemExit(
                f"Expected one dependency record for {field_name}; "
                f"found {len(matches)}"
            )

        actual_decision = matches.iloc[0]["model_input_decision"]

        if actual_decision != expected_decision:
            raise SystemExit(
                f"Unexpected model input decision for {field_name}: "
                f"{actual_decision}"
            )

    rows = []

    for objective_id, objective_name in OBJECTIVES.items():
        for field_name, findings in FEATURES.items():
            if objective_id == "OBJ-01" and field_name == "jurisdiction":
                findings = OBJ01_JURISDICTION_FINDINGS

            if objective_id == "OBJ-01" and field_name == "victim.industry.name":
                findings = OBJ01_INDUSTRY_FINDINGS

            if objective_id == "OBJ-02" and field_name == "victim.industry.name":
                findings = OBJ02_INDUSTRY_FINDINGS

            for dimension in DIMENSIONS:
                evidence_refs = [PROFILE_REF]
                if (
                    objective_id == "OBJ-02"
                    and field_name == "jurisdiction"
                ):
                    evidence_refs.extend([
                        GEOGRAPHIC_COVERAGE_REF,
                        GEOGRAPHIC_EXCEPTIONS_REF,
                        EXCLUDED_COUNTRY_REGISTER_REF,
                        JURISDICTION_RECONCILIATION_REF,
                    ])
                if (
                    field_name == "victim.industry.name"
                    and dimension == "feature_dependencies"
                ):
                    evidence_refs.append(INDUSTRY_DEPENDENCY_REF)
                if (
                    objective_id == "OBJ-02"
                    and field_name == "victim.industry.name"
                ):
                    evidence_refs.append(INDUSTRY_EXCEPTIONS_REF)
                if (
                    dimension == "feature_dependencies"
                    and field_name in expected_dependency_decisions
                ):
                    evidence_refs.append(FEATURE_DEPENDENCY_REF)

                evidence_note = (
                    "Observed finding recorded for further "
                    "independent review."
                )

                if (
                    objective_id == "OBJ-02"
                    and field_name == "jurisdiction"
                ):
                    evidence_note = (
                        "Geographic coverage audit and record-level "
                        "exceptions provide supporting evidence. "
                        "Findings remain pending independent review; "
                        "geographic representation, proxy effects "
                        "and temporal validity require further assessment."
                    )

                rows.append({
                    "objective_id": objective_id,
                    "objective_name": objective_name,
                    "field_name": field_name,
                    "evidence_dimension": dimension,
                    "evidence_findings": findings[dimension],
                    "evidence_references": " | ".join(evidence_refs),
                    "evidence_limitation": evidence_note,
                    "evidence_collection_status": (
                        "COLLECTED_PENDING_REVIEW"
                    ),
                    "review_outcome": "PENDING",
                    "model_training_approval": "NOT_APPROVED",
                })

    workpaper = pd.DataFrame(rows)

    if len(workpaper) != 24:
        raise SystemExit(
            f"Expected 24 evidence entries, got {len(workpaper)}"
        )

    if workpaper.duplicated(
        subset=[
            "objective_id",
            "field_name",
            "evidence_dimension",
        ]
    ).any():
        raise SystemExit("Duplicate evidence entries detected")

    if not workpaper["review_outcome"].eq("PENDING").all():
        raise SystemExit("Unexpected review outcome in generated workpaper")

    if not workpaper["model_training_approval"].eq("NOT_APPROVED").all():
        raise SystemExit("Unexpected model training approval")

    workpaper.to_csv(OUTPUT, index=False)

    print("\nIRON SHIELD | FEATURE CANDIDATE EVIDENCE WORKPAPER")
    print("=" * 75)
    print(f"Evidence entries: {len(workpaper)}")
    print(f"Objectives: {workpaper['objective_id'].nunique()}")
    print(f"Features: {workpaper['field_name'].nunique()}")
    print(f"Evidence dimensions: {len(DIMENSIONS)}")
    print("Dependency assessment: validated")
    print("Industry code dependency audit: validated")
    print(
        "Collection statuses:",
        workpaper["evidence_collection_status"].value_counts().to_dict()
    )
    print(
        "Review outcomes:",
        workpaper["review_outcome"].value_counts().to_dict()
    )
    print(
        "Training approvals:",
        workpaper["model_training_approval"].value_counts().to_dict()
    )
    print(f"\nCreated: {OUTPUT.relative_to(ROOT)}")
    print("\nFORMAL REVIEW REGISTER: NOT MODIFIED")
    print("EVIDENCE WORKPAPER CREATION COMPLETE")


if __name__ == "__main__":
    main()
