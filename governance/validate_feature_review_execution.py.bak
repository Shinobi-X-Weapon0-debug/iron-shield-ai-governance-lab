from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
REGISTER_FILE = (
    ROOT / "governance"
    / "iron_shield_feature_review_evidence_register.csv"
)

DIMENSIONS = [
    "business_relevance",
    "data_quality",
    "representation",
    "bias_and_representativeness",
    "feature_dependencies",
    "leakage_and_temporal_validity",
]

TARGET = ("OBJ-01", "jurisdiction")
EXPECTED_PAIRS = {
    ("OBJ-01", "jurisdiction"),
    ("OBJ-01", "victim.industry.name"),
    ("OBJ-02", "jurisdiction"),
    ("OBJ-02", "victim.industry.name"),
}

checks = []


def check(name, condition, detail):
    checks.append({
        "check": name,
        "result": "PASS" if condition else "FAIL",
        "detail": detail,
    })


if not REGISTER_FILE.exists():
    raise FileNotFoundError(REGISTER_FILE)

df = pd.read_csv(REGISTER_FILE, low_memory=False)

actual_pairs = set(zip(df["objective_id"], df["field_name"]))

check(
    "Four expected objective-feature records retained",
    len(df) == 4 and actual_pairs == EXPECTED_PAIRS,
    f"Records={len(df)}, pairs={sorted(actual_pairs)}",
)

target = df[
    (df["objective_id"] == TARGET[0])
    & (df["field_name"] == TARGET[1])
]

check(
    "Exactly one OBJ-01 jurisdiction record",
    len(target) == 1,
    f"Matching records={len(target)}",
)

if len(target) == 1:
    row = target.iloc[0]

    for dimension in DIMENSIONS:
        status = row[f"{dimension}_status"]
        findings = row[f"{dimension}_findings"]
        evidence = row[f"{dimension}_evidence_reference"]

        check(
            f"{dimension}: completed",
            status == "COMPLETED",
            f"Status={status}",
        )

        check(
            f"{dimension}: findings populated",
            pd.notna(findings) and bool(str(findings).strip()),
            "Finding is present" if pd.notna(findings) else "Finding missing",
        )

        check(
            f"{dimension}: evidence references populated",
            pd.notna(evidence) and bool(str(evidence).strip()),
            "Evidence references are present"
            if pd.notna(evidence)
            else "Evidence references missing",
        )

    check(
        "Overall review pending approval",
        row["review_outcome"] == "COMPLETED_PENDING_APPROVAL",
        f"Outcome={row['review_outcome']}",
    )

    check(
        "Model training remains not approved",
        row["model_training_approval"] == "NOT_APPROVED",
        f"Approval={row['model_training_approval']}",
    )

    check(
        "Approval authority and date remain unassigned",
        all(
            pd.isna(row[column]) or not str(row[column]).strip()
            for column in ["approval_authority", "approval_date"]
        ),
        "No approval authority or date has been fabricated",
    )

other = df[
    ~(
        (df["objective_id"] == TARGET[0])
        & (df["field_name"] == TARGET[1])
    )
]

check(
    "Other three records remain pending",
    len(other) == 3 and other["review_outcome"].eq("PENDING").all(),
    f"Records={len(other)}, outcomes={other['review_outcome'].value_counts().to_dict()}",
)

for dimension in DIMENSIONS:
    statuses = other[f"{dimension}_status"].eq("PENDING").all()

    findings_blank = (
        other[f"{dimension}_findings"]
        .astype("string")
        .fillna("")
        .str.strip()
        .eq("")
        .all()
    )

    evidence_blank = (
        other[f"{dimension}_evidence_reference"]
        .astype("string")
        .fillna("")
        .str.strip()
        .eq("")
        .all()
    )

    check(
        f"Other records: {dimension} remains untouched",
        statuses and findings_blank and evidence_blank,
        "All three records remain pending with blank findings and evidence",
    )

check(
    "No model training approval granted anywhere",
    df["model_training_approval"].eq("NOT_APPROVED").all(),
    f"Approvals={df['model_training_approval'].value_counts().to_dict()}",
)

results = pd.DataFrame(checks)

print("\nIRON SHIELD | FEATURE REVIEW EXECUTION VALIDATION")
print("=" * 100)
print(results.to_string(index=False))

passed = int(results["result"].eq("PASS").sum())
failed = int(results["result"].eq("FAIL").sum())

print("\nVALIDATION SUMMARY")
print("-" * 100)
print(f"Checks passed: {passed}")
print(f"Checks failed: {failed}")
print(f"Total checks: {len(results)}")

if failed:
    raise SystemExit("FEATURE REVIEW EXECUTION VALIDATION FAILED")

print("\nFEATURE REVIEW EXECUTION VALIDATION PASSED")
