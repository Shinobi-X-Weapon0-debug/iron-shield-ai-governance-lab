# IRON SHIELD

**AI-Powered Cyber Resilience and Data Protection Governance Laboratory**

[Governance guide](GOVERNANCE_GUIDE.md) · [Readiness assessment](governance/iron_shield_governance_readiness.md) · [Evidence inventory](governance/iron_shield_governance_readiness_sources.csv)

IRON SHIELD examines which analyses 11,730 historical incident records from the VERIS Community Database (VCDB) can support. It gives reviewers a way to trace a proposed use of the data back to source records, test how sensitive a finding is to reporting patterns, and identify decisions that require human review.

> **Governance status**
> Independent review is pending. Feature activation is disabled. Model training remains `NOT_APPROVED`, and model leakage has not been tested.

## Licensing

Original software, tests and associated software documentation are available under the [MIT License](LICENSE). See [third-party notices](NOTICE.md) for the map and dependencies. [Data attribution and reuse](DATA_LICENSE.md) covers VCDB and its adaptations separately. The software licence grants no rights to third-party data or branding.

## Explore the dashboard

![Governance overview showing partition exposure and the share of reports with complete dates](docs/images/overview.png)

Start with **Campaigns** to see how one reporting cluster affects a sector trend. Then open **Validation** to check what a split excludes and **Open findings** to see which decisions still need a reviewer.

| Section | Views | What to look for |
|---|---|---|
| Workspace | Overview, Incident trends, Geography, Data quality | Compare reported counts by sector and region, then check date precision. A gap in reporting cannot establish zero incidents. |
| Analysis | Campaigns, Validation | Compare four MOVEit scenarios and nine partition strategies. Look at both overlap and coverage. |
| Assurance | AI governance, Open findings, Evidence | Expand a proposed use, find its review actions and check local files against the inventory. |

### Run locally or in GitHub Codespaces

From the repository root, use Python 3.11 or later and a Bash terminal. If your environment already has the dependencies, run only the final command.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt streamlit pytest
python -m streamlit run streamlit_app.py --server.port=8501
```

Open [localhost on port 8501](http://localhost:8501) on your own machine. In Codespaces, open **Ports**, find **8501** and select **Open in Browser**. Keep the port private. The app has no built-in login and small group counts can reach the browser. To stop Streamlit, focus the terminal and press **Control + C**.

### Understand the figures

- **Release snapshot** uses saved v1.0.0 results. Changing scenarios displays precomputed comparisons.
- **Release + local data** adds annual sector counts when the normalized CSV matches its expected checksum. Regional detail also requires the totals to reconcile.
- **Evidence** shows a UTC check time when inventory results are available. Search for `partition` to inspect the three validation files. Local stability values require all 27 matches and a valid stability table. Otherwise the dashboard uses the release summary.

The **258** tests shown in the dashboard belong to v1.0.0. The [dashboard merge](https://github.com/Shinobi-X-Weapon0-debug/iron-shield-ai-governance-lab/pull/12) passed **274** tests in Codespaces, including 16 dashboard tests. See the [v1.1.0 release notes](docs/v1.1.0.md) for the verification record.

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

![Validation comparison with all dependencies selected, showing zero measured overlap and the campaign absent in 90 of 100 test sets](docs/images/validation.png)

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
4. **Dashboard** — [streamlit_app.py](streamlit_app.py) reads the evidence and computes local aggregates in Python. The browser renders the charts, filters and CSV exports. Interactions leave source files and approval decisions unchanged.
5. **Regression tests** — `tests/` checks reproducibility, input changes, evidence consistency and preservation of existing reports.

## Reproduce the assessment

You can read the linked reports without running Python. To reproduce them, use a checkout with the matching raw and normalized CSVs and the 24 governance workpapers listed in the evidence inventory.

The verified Codespaces run used Python 3.14.2. The consolidated audit requires Python 3.11 or later. The [dependency list](requirements.txt) is unpinned, so package versions can vary between installations.

From the repository root in a Bash shell, create an isolated environment if needed.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt streamlit pytest
```

Check the input files, run the assessment and test the project.

```bash
ls -lh data/raw/vcdb/vcdb.csv data/processed/vcdb_normalized.csv &&
python -W error governance/governance_readiness_audit.py &&
python -m pytest -q -W error &&
git diff --exit-code HEAD -- governance intelligence data
```

At commit `5ef6b72`, the audit verified **27 inputs**, both generated reports reproduced without changes, and **258 tests passed**. Earlier diagnostics enter the consolidated assessment as saved evidence. See the [governance guide](GOVERNANCE_GUIDE.md) for verification scope, troubleshooting and reviewer handoff.
