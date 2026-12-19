# IRON SHIELD

**AI-Powered Cyber Resilience and Data Protection Governance Laboratory**

[Governance guide](GOVERNANCE_GUIDE.md) · [Readiness assessment](governance/iron_shield_governance_readiness.md) · [Evidence inventory](governance/iron_shield_governance_readiness_sources.csv)

IRON SHIELD examines which analyses 11,730 historical incident records from the VERIS Community Database (VCDB) can support. It gives reviewers a way to trace a proposed use of the data back to source records, test how sensitive a finding is to reporting patterns, and identify decisions that require human review.

> **Review status at `5ef6b72`**
> Independent review is pending. Feature activation is disabled. Model training remains `NOT_APPROVED`, and model leakage has not been tested.

## How much can one reporting cluster change a trend?

The dataset contains **615 US education records for 2023**. Of those, 612 share the same short MOVEit summary. Excluding the matching cluster in a sensitivity analysis leaves **3 records**. The source records remain intact, and campaign attribution is still under review.

That difference matters when interpreting a spike in reported incidents. A reviewer can inspect the [four sensitivity scenarios](governance/iron_shield_campaign_sensitivity_assessment.csv) before drawing conclusions about changes in sector risk.

## What the audits found

| Review question | Evidence | Implication |
|---|---|---|
| Does a repeated ID mean a duplicate? | 241 rows share 36 repeated incident IDs. Only two pairs match across all 2,683 raw fields. | [Inspect the identity audit](governance/iron_shield_incident_identity_audit.csv) before removing records. |
| How much time detail is reliable? | 5,211 records have valid full dates. A diagnostic preview recovers usable years for 6,514 additional records without inventing dates. | [Choose the time unit](governance/iron_shield_feature_transformation_lineage.csv) that the source supports. |
| Can related records cross a validation split? | Across 100 random splits, an average of 31.14% of test records shared a measured dependency with training records. | [Compare partition strategies](governance/iron_shield_partition_strategy_comparison.csv) for overlap and population coverage. |

Grouping all measured dependencies reduced observed overlap to zero across 100 trials. In 81 of those trials, the test set omitted both the dominant campaign and the largest victim group. Reviewers still need to decide which populations a validation set must cover.

## What the evidence permits

The [objective assessment](governance/iron_shield_model_target_assessment.csv) defines five proposed uses. Each has a separate decision.

| Objective | Current scope | Outstanding question |
|---|---|---|
| OBJ-01 · Historical patterns | Conditional exploration | All 12 core evidence checks are complete. Will reviewers approve the proposed feature representation? |
| OBJ-02 · Unusual profiles | Conditional exploration | All 12 core checks await formal review. How often might sparse reporting trigger an alert? |
| OBJ-03 · Incident status | Not approved | Which information would be available at prediction time? |
| OBJ-04 · Future breach probability | Not approved | Where are the observations of organisations without reported breaches and the defined exposure period? |
| OBJ-05 · Historical trends | Conditional description | How do date precision and reporting coverage affect counts over time? |

The [10 open findings](governance/iron_shield_exception_disposition_proposals.csv) include proposed actions and closure criteria. All 1,659 entries in the [feature selection register](governance/iron_shield_feature_selection_decision_register.csv) await review. Passing technical checks leaves those decisions with the designated reviewers.

## How the evidence fits together

1. **Source and ingestion** — `data/` and `ingestion/` hold the data workflow. Source record IDs and row numbers connect normalized observations to the raw snapshot.
2. **Feature preparation** — `intelligence/` contains the preprocessing implementation. The audit compares existing coverage with a diagnostic preview while keeping proposed transformations disabled.
3. **Governance review** — `governance/` contains audit scripts, evidence tables and decision registers. The [consolidated audit](governance/governance_readiness_audit.py) checks the dataset and pipeline hashes, then replays the exception and suitability audits on temporary copies.
4. **Regression tests** — `tests/` checks reproducibility, input changes, evidence consistency and preservation of existing reports.

## Reproduce the assessment

You can read the linked reports without running Python. To reproduce them, use a checkout with the matching raw and normalized CSVs and the 24 governance workpapers listed in the evidence inventory.

The verified Codespaces run used Python 3.14.2. The consolidated audit requires Python 3.11 or later. The [dependency list](requirements.txt) is unpinned, so package versions can vary between installations.

From the repository root in a Bash shell, create an isolated environment if needed.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Check the input files, run the assessment and test the project.

```bash
ls -lh data/raw/vcdb/vcdb.csv data/processed/vcdb_normalized.csv &&
python -W error governance/governance_readiness_audit.py &&
python -m pytest -q -W error &&
git diff --exit-code HEAD -- governance intelligence data
```

At commit `5ef6b72`, the audit verified **27 inputs**, both generated reports reproduced without changes, and **258 tests passed**. Earlier diagnostics enter the consolidated assessment as saved evidence. See the [governance guide](GOVERNANCE_GUIDE.md) for verification scope, troubleshooting and reviewer handoff.
