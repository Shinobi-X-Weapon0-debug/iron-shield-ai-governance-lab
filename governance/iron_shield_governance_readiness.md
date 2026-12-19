# IRON SHIELD governance readiness assessment

**Independent review pending. Feature activation is disabled. Model training is NOT_APPROVED.**

This assessment covers 11,730 historical VCDB records. The evidence supports review of the proposed controls. No reviewer or approval authority has signed off on the feature decisions.

## Decisions by objective

| Objective | Existing scope | Pending selections | Completed core checks | Recommended next step |
|---|---|---:|---:|---|
| OBJ-01 · Historical Incident Pattern Discovery | CONDITIONAL_EXPLORATORY_ONLY | 553 | 12/12 | Compare cluster stability across encodings and campaign sensitivity scenarios. |
| OBJ-02 · Unusual Incident Profile Detection | CONDITIONAL_EXPLORATORY_ONLY | 553 | 0/12 | Review rare profiles with an analyst and estimate review burden before interpreting scores. |
| OBJ-03 · Source-Reported Incident Status Classification | NOT_APPROVED | 0 | Outside core review | Establish prediction time and label validity. Assess minority class feasibility. |
| OBJ-04 · Future Cyber Breach Probability Prediction | NOT_APPROVED | 0 | Outside core review | Define an exposed population, follow-up horizon and non-event observations. |
| OBJ-05 · Historical Incident Trend Analysis | CONDITIONAL_DESCRIPTIVE_ONLY | 553 | Outside core review | Report recorded counts by date precision and jurisdiction. Disclose exclusions and avoid forecasting. |

All 1,659 selection decisions remain pending. The core review covers jurisdiction and industry for OBJ-01 and OBJ-02. OBJ-01 awaits approval. OBJ-02 has collected evidence awaiting formal review. Neither objective has training approval.

## Evidence that affects the decision

- Random splits averaged 31.14% measured test exposure across 100 seeds. Exact duplicates crossed partitions in 57 runs.
- Grouping all measured dependencies eliminated observed overlap in 100 trials. Both the dominant campaign and dominant victim group were absent from the test set in 81 trials. Model leakage remains untested.
- The diagnostic preview increases year coverage from 5,211 to 11,725 and month coverage to 8,670. Only 5,211 records support day-level analysis. Five temporal exceptions remain unresolved.
- Review geographic coverage and sector concentration before interpreting unusual profiles. A rare profile alone cannot establish malicious activity.

## Open findings

Owners remain unassigned. Counts use different units and may overlap. Review each proposal independently before recording a formal decision.

| Finding | Evidence | Proposed reviewer | Proposed action | Closure evidence |
|---|---|---|---|---|
| [GEO-01](iron_shield_geographic_record_exceptions.csv) | 1917 records | Geographic data steward | Retain flags and assess excluded-only and mixed records separately. | Document mapping rationale and compare jurisdiction coverage under both treatments. |
| [TIME-01](iron_shield_temporal_record_exceptions.csv) | 5 records | Data quality reviewer | Retain source components and prohibit inferred calendar dates. | Record a decision on each exception and verify date handling by precision. |
| [IND-01](iron_shield_industry_classification_exceptions.csv) | 1 exception entry | Taxonomy reviewer | Check the original exception against the classification hierarchy and IND-02. | Document the taxonomy decision and any overlap with IND-02. |
| [IND-02](iron_shield_industry_taxonomy_exceptions.csv) | 191 records | Taxonomy reviewer | Retain Accomodation and review Accommodation as a proposed display label. | Document the mapping decision and verify category counts and collision tests. |
| [CAM-01](iron_shield_campaign_candidate_register.csv) | 752 candidate records | Incident analyst | Review attribution separately from keyword matching and retain all candidates. | Document candidate decisions and repeat campaign sensitivity comparisons. |
| [ID-01](iron_shield_repeated_incident_register.csv) | 36 groups | Source data steward | Preserve source row identity and review repeated identifiers before grouping. | Record group decisions and reconcile retained rows against source evidence. |
| [ID-02](iron_shield_composite_dependency_register.csv) | 15 groups | Source data steward | Review differing attributes and distinguish exact pairs from other matches. | Document all group decisions and the handling of incomplete keys. |
| [ID-03](iron_shield_exact_duplicate_register.csv) | 2 pairs | Data quality reviewer | Retain both pairs pending review and keep paired rows together in split diagnostics. | Record each pair decision and compare retained and deduplicated counts. |
| [ID-04](iron_shield_cross_incident_master_register.csv) | 1 group | Source data steward | Inspect the source relationship and preserve separate records. | Document the relationship and its impact on grouping. |
| [VAL-01](iron_shield_partition_exposure_audit.csv) | 904 simulations | Independent validation reviewer | Compare allocation methods and agree coverage criteria before selecting a split. | Document coverage thresholds, distribution checks and a separate leakage review. |

## Verification scope

The [source inventory](iron_shield_governance_readiness_sources.csv) records SHA-256 values for the inputs. The audit checks both dataset snapshots and the preprocessing implementation, then replays the exception and suitability audits on temporary copies. Earlier diagnostics are consumed as recorded evidence. No model was fitted.

Reproduce from the repository root with `python -W error governance/governance_readiness_audit.py`.
