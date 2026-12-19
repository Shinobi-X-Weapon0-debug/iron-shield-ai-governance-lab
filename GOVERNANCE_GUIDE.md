# IRON SHIELD AI Governance Laboratory

## What can these incident records support?

IRON SHIELD examines whether historical incident reports can support a proposed analysis. It traces data quality findings to individual review decisions and tests whether related records could appear on both sides of a validation split.

The assessment at commit `5ef6b72` covers 11,730 records from the VERIS Community Database (VCDB). **Independent review is pending. Feature activation is disabled and model training is not approved.** The project has no validated model performance results.

Start with the [readiness assessment](governance/iron_shield_governance_readiness.md) for open decisions and the [input inventory](governance/iron_shield_governance_readiness_sources.csv) for the exact files assessed.

## A case study in validation design

Suppose an analyst wants to flag unusual incident profiles. A random split can put reports about the same victim or campaign into both training and test data. In 100 simulated random splits, an average of **31.14% of test records** shared at least one measured dependency with a training record. Exact duplicates crossed the split in 57 runs.

Keeping connected records together reduced measured overlap to zero in all 100 grouped trials. The tradeoff was coverage. In 81 trials the test set contained neither the largest victim group nor the dominant campaign cluster. A reviewer should decide which populations a test must cover before selecting the split. Model leakage remains untested.

Inspect the [strategy comparison](governance/iron_shield_partition_strategy_comparison.csv), [results by seed](governance/iron_shield_partition_seed_results.csv) and [stability summary](governance/iron_shield_partition_stability.csv). The 904 simulations comprise nine strategies across 100 seeds plus four temporal cutoffs.

## Read the findings in context

| Observation | Why it matters | Evidence |
|---|---|---|
| 1,916 records were classified as Unassigned. One additional record combined included and excluded geographies. | Treating all 1,917 exceptions as missing geography would misstate the population. | [Geographic exceptions](governance/iron_shield_geographic_record_exceptions.csv) |
| 5,211 records have complete valid dates. The preview supports year analysis for 11,725 and month analysis for 8,670. | Partial dates can support coarser counts. They cannot establish a weekday. Five exceptions remain unresolved. | [Transformation lineage](governance/iron_shield_feature_transformation_lineage.csv) |
| Boundary trimming affected 11,498 records and preserved 21 industry categories. | A spelling change affecting 191 records still requires a taxonomy decision. | [Taxonomy exceptions](governance/iron_shield_industry_taxonomy_exceptions.csv) |
| 747 records share the same MOVEit narrative. Excluding that cluster for comparison reduces the 2023 US education count from 615 to 3. | One reporting cluster can dominate a sector trend. Campaign attribution remains under review. | [Sensitivity scenarios](governance/iron_shield_campaign_sensitivity_assessment.csv) |
| 36 repeated incident identifiers cover 241 rows. Only two pairs match across all 2,683 raw fields. | Deduplicating by incident identifier would discard distinct observations. | [Identity audit](governance/iron_shield_incident_identity_audit.csv) |

The ten [exception proposals](governance/iron_shield_exception_disposition_proposals.csv) count records, groups, pairs and simulations. Their populations can overlap. Do not sum them into an affected-record total.

## Decisions by analytical objective

| Objective | Current scope | What remains |
|---|---|---|
| OBJ-01 · Historical pattern discovery | Conditional exploration | All 12 core evidence checks are complete. Approval remains pending. Review the stability of clusters across encodings and reporting patterns. |
| OBJ-02 · Unusual profile detection | Conditional exploration | All 12 core checks await formal review. Assess analyst workload and avoid interpreting rarity as malicious activity. |
| OBJ-03 · Incident status classification | Not approved | Establish when a prediction would be made and whether labels and minority classes support evaluation. |
| OBJ-04 · Future breach probability | Not approved | Define a population at risk, a time horizon and observations with and without breaches. Incident reports alone cannot supply the denominator. |
| OBJ-05 · Historical trend analysis | Conditional description | Disclose date precision, exclusions and reporting changes. Describe recorded incidents without forecasting. |

The [target assessment](governance/iron_shield_model_target_assessment.csv) sets the scope for each objective. The [24 review actions](governance/iron_shield_feature_suitability_reassessment.csv) cover jurisdiction and industry for OBJ-01 and OBJ-02. The [selection register](governance/iron_shield_feature_selection_decision_register.csv) contains 553 entries each for OBJ-01, OBJ-02 and OBJ-05. All 1,659 decisions remain pending.

## Reproduce the consolidated assessment

Use a checkout with the project dependencies installed and the exact inputs listed in the inventory. The verified Codespaces run used Python 3.14.2. The audit uses Python 3.11 or later for `hashlib.file_digest`. The broader test suite uses pytest, pandas and NumPy. A checkout without the matching local datasets can still be used to read the reports.

Run from the repository root with a clean working tree. First confirm the two data files are available.

```bash
ls -lh data/raw/vcdb/vcdb.csv data/processed/vcdb_normalized.csv
git status --short --branch
```

Run the focused checks, replay the assessment and run the full suite.

```bash
python -m pytest tests/test_governance_readiness_audit.py -q -W error &&
python -W error governance/governance_readiness_audit.py &&
python -m pytest -q -W error &&
git diff --exit-code HEAD -- governance intelligence data &&
git status --short
```

At the verified baseline, 18 focused tests and 258 total tests passed. The 18 are included in the total. The audit verified 27 inputs and reproduced both outputs without changes.

The [audit script](governance/governance_readiness_audit.py) checks the two dataset snapshots and the preprocessing implementation against expected SHA-256 values. It copies 24 governance CSVs into temporary storage and replays the exception and feature suitability audits. It consumes earlier diagnostics as saved evidence. It does not rerun every upstream analysis, fit a model or grant approval.

### If verification stops

- **Missing input** — Check the path in the inventory and restore the matching snapshot from the project's authorized data source.
- **Checksum mismatch** — Compare the local file with the recorded version. Investigate changes to the source, preprocessing implementation or line endings before updating evidence.
- **Different report** — Preserve the existing output and inspect the difference. A new snapshot or changed decision requires reassessment.
- **Passing tests with pending decisions** — This is the expected state. The tests verify the recorded controls. A reviewer must separately record any decision in the applicable register.

## Review handoff

1. Assign an owner for each open finding and review the linked evidence and closure criteria.
2. Document formal outcomes in the [feature review register](governance/iron_shield_feature_review_evidence_register.csv) and reconcile them with the selection register.
3. Define acceptable dependency separation and coverage for the intended objective. Document how any proposed experiment would assess leakage.
4. Reassess readiness after decisions change. Keep the original baseline available for comparison.
