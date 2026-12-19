"""Retrospective split diagnostics only. No models, assignments or victim IDs exported.

Group edges use exact, case-sensitive keys after trimming and rejecting missing
markers. Campaign means the exact whitespace-normalized template, not attribution.
Combined exposure is the union of direct test matches on four keys. Exact duplicate
groups are checked separately. TV is 100 times total variation between train and
test distributions. Year cutoffs describe incident time, not feature availability.
Greedy whole-component allocation skips groups too large for remaining capacity.
"""
import csv
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

if __package__:
    from . import incident_identity_audit as identity
else:
    import incident_identity_audit as identity

SUMMARY = "iron_shield_partition_exposure_audit.csv"
COMPONENTS = "iron_shield_partition_components.csv"
COMPARISON = "iron_shield_partition_strategy_comparison.csv"
RUNS = "iron_shield_partition_seed_results.csv"
STABILITY = "iron_shield_partition_stability.csv"
TEXT = "MOVEit vulnerability exploited. Data stolen."
YEAR = "timeline.incident.year"
INDUSTRY = "victim.industry.name"
FIELDS = identity.FIELDS + (YEAR, "summary", INDUSTRY)
KEYS = ("incident", "master", "victim", "campaign")
ALL = "ALL_DEPENDENCIES"
SENS = "SENSITIVITY_NO_DOMINANT_VICTIM_LINK"
PLANS = {
    "INCIDENT": ("incident",), "MASTER": ("master",), "VICTIM": ("victim",),
    "CAMPAIGN": ("campaign",), "INCIDENT_MASTER": KEYS[:2],
    "IDENTIFIERS_COMBINED": KEYS[:3], ALL: KEYS,
    SENS: ("incident", "master", "reduced_victim", "campaign"),
}


def clean(value):
    value = value.strip()
    return "" if value.casefold() in {"", "unknown", "na", "n/a", "null"} else value


def codes(values):
    # Zero is reserved for unavailable identities and never makes an edge.
    index = {"": 0}
    return np.array([index.setdefault(v, len(index)) for v in values], dtype=int)


def load(raw, norm, checksum):
    data = defaultdict(list)
    with raw.open(encoding="utf-8-sig", newline="") as a, norm.open(
            encoding="utf-8-sig", newline="") as b:
        r, s = csv.reader(a, strict=True), csv.reader(b, strict=True)
        names, pos = identity.header(r, FIELDS)
        dest, loc = identity.header(s, identity.LINKS + (YEAR, INDUSTRY, "jurisdiction"))
        for (i, row), (_, target) in zip(identity.rows(r, names), identity.rows(s, dest), strict=True):
            inc, master, victim, year, summary, industry = (row[j] for j in pos)
            number, record, original, derived_year, label, jurisdiction = (target[j] for j in loc)
            if (number, record, original, label) != (str(i), identity.record_id(checksum, i), inc, industry):
                raise ValueError(f"Source alignment mismatch at {i}")
            if not 1 <= int(year) <= 9999 or int(year) != int(derived_year):
                raise ValueError(f"Invalid or inconsistent incident year at {i}")
            for key, value in zip(KEYS[:3], (inc, master, victim)):
                data[key].append(clean(value))
            data["campaign"].append(int(" ".join(summary.split()) == TEXT))
            data["year"].append(int(year))
            data["industry"].append(industry.strip())
            data["jurisdiction"].append(jurisdiction)
    if len(data["year"]) < 2:
        raise ValueError("Insufficient records")
    # Equal full rows necessarily have equal cleaned incident keys, even if blank.
    freq = Counter(data["incident"])
    exact = defaultdict(list)
    with raw.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader) != names:
            raise ValueError("Source changed")
        for i, row in identity.rows(reader, names):
            if freq[data["incident"][i-2]] > 1:
                exact[tuple(row)].append(i-2)
    duplicates = [g for g in exact.values() if len(g) > 1]
    x = {k: codes(v) if k not in ("campaign", "year") else np.array(v) for k, v in data.items()}
    eligible = x["victim"][x["victim"] != 0]
    # First occurrence resolves ties. No dominant key if all IDs are missing.
    top = Counter(eligible).most_common(1)
    x["dominant"] = x["victim"] == (top[0][0] if top else -1)
    x["reduced_victim"] = np.where(x["dominant"], 0, x["victim"])
    return x, duplicates


def components(fields):
    n = len(fields[0])
    parent = list(range(n))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for field in fields:
        first = {}
        for i, value in enumerate(field):
            if value:
                parent[root(i)] = root(first.setdefault(value, i))
    groups = defaultdict(list)
    for i in range(n):
        groups[root(i)].append(i)
    return list(groups.values())


def split(n, seed, groups=None):
    rng = np.random.default_rng(seed)
    mask = np.zeros(n, dtype=bool)
    cut = int(0.8*n)
    if groups is None:
        mask[rng.permutation(n)[cut:]] = True
    else:
        remaining = n-cut
        for i in rng.permutation(len(groups)):
            group = groups[i]
            if len(group) <= remaining:
                mask[group] = True
                remaining -= len(group)
            if remaining == 0:
                break
    if not mask.any() or mask.all():
        raise ValueError("No feasible nonempty split under the requested allocation")
    return mask


def tv(values, test):
    total = np.bincount(values)
    held = np.bincount(values[test], minlength=len(total))
    return round(float(50 * np.abs(held/held.sum() - (total-held)/(~test).sum()).sum()), 6)


def exposure(values, test):
    held = values[test]
    seen = np.bincount(values[~test], minlength=int(values.max())+1) > 0
    seen[0] = False
    return seen[held]


def evaluate(name, seed, x, duplicates, test):
    size = int(test.sum())
    if not 0 < size < len(test):
        raise ValueError(f"Empty partition for {name}")
    row = dict(strategy=name, seed=seed, train=len(test)-size, test=size,
               test_pct=round(100*size/len(test), 6))
    combined = np.zeros(size, dtype=bool)
    for key in KEYS:
        hits = exposure(x[key], test)
        combined |= hits
        eligible = int(np.count_nonzero(x[key][test]))
        row[key] = int(hits.sum())
        if key != "campaign":
            row[key+"_eligible_test"] = eligible
            row[key+"_pct"] = round(100*row[key]/eligible, 6) if eligible else ""
    for key in PLANS.get(name, ()):
        if exposure(x[key], test).any():
            raise ValueError(f"Grouping violation for {name} on {key}")
    crossing = sum(bool(test[g].any() and not test[g].all()) for g in duplicates)
    row.update(combined=int(combined.sum()), exposure_pct=round(100*int(combined.sum())/size, 6),
               duplicate_groups_crossing=crossing, dominant_victim_test=int(x["dominant"][test].sum()),
               campaign_test=int(x["campaign"][test].sum()))
    for field in ("year", "industry", "jurisdiction"):
        row[field+"_tv_pct"] = tv(x[field], test)
    return row


def calculate(x, duplicates):
    n = len(x["year"])
    details, runs, stability = [], [], []
    for name in ("RANDOM", *PLANS):
        groups = None
        if name in PLANS:
            groups = components([x[k] for k in PLANS[name]])
            sizes = sorted(map(len, groups), reverse=True)
            singles = sizes.count(1)
            if sum(sizes) != n:
                raise ValueError("Component reconciliation failed")
            details.append(dict(strategy=name, components=len(groups), singletons=singles,
                                multi_groups=len(groups)-singles, multi_records=n-singles,
                                largest=sizes[0], top_five="|".join(map(str, sizes[:5]))))
        trials = [evaluate(name, seed, x, duplicates, split(n, seed, groups)) for seed in range(100)]
        runs.extend(trials)
        rates = np.array([r["exposure_pct"] for r in trials])
        stability.append(dict(
            strategy=name, trials=len(trials), min_pct=rates.min(), mean_pct=round(float(rates.mean()), 6),
            median_pct=round(float(np.median(rates)), 6), max_pct=rates.max(),
            sample_sd_pct=round(float(rates.std(ddof=1)), 6),
            duplicate_crossing_runs=sum(r["duplicate_groups_crossing"] > 0 for r in trials),
            campaign_absent_test_runs=sum(r["campaign_test"] == 0 for r in trials),
            dominant_absent_test_runs=sum(r["dominant_victim_test"] == 0 for r in trials),
            min_test=min(r["test"] for r in trials), max_test=max(r["test"] for r in trials)))
    comparison = [r for r in runs if r["seed"] == 42]
    for cutoff in range(2022, 2026):
        test = x["year"] >= cutoff
        if test.any() and not test.all():
            comparison.append(evaluate(f"TEMPORAL_{cutoff}", "", x, duplicates, test))
    if any(r["test"] + r["train"] != n or r["combined"] > r["test"] for r in runs+comparison):
        raise ValueError("Partition reconciliation failed")
    return {COMPONENTS: details, COMPARISON: comparison, RUNS: runs, STABILITY: stability}


def audit(raw=identity.RAW, normalized=identity.NORMALIZED, out=identity.OUT):
    raw, normalized, out = map(Path, (raw, normalized, out))
    checksum, norm_hash = identity.digest(raw), identity.digest(normalized)
    limit = csv.field_size_limit()
    try:
        csv.field_size_limit(max(limit, 64*1024*1024))
        x, duplicates = load(raw, normalized, checksum)
    finally:
        csv.field_size_limit(limit)
    tables = calculate(x, duplicates)
    if checksum != identity.digest(raw) or norm_hash != identity.digest(normalized):
        raise ValueError("Inputs changed during audit")
    metrics = dict(source_sha256=checksum, normalized_sha256=norm_hash,
                   numpy_version=np.__version__, records=len(x["year"]),
                   unavailable_victims=int((x["victim"] == 0).sum()),
                   dominant_victim_records=int(x["dominant"].sum()),
                   campaign_records=int(x["campaign"].sum()), exact_duplicate_groups=len(duplicates),
                   simulated_splits=len(tables[RUNS])+len(tables[COMPARISON])-len(tables[STABILITY]),
                   temporal_cutoffs_evaluated=len(tables[COMPARISON])-len(tables[STABILITY]),
                   grouping_review="PENDING", model_leakage="NOT_TESTED", model_training="NOT_PERFORMED")
    tables[SUMMARY] = [dict(metric=k, value=v, validation_status="OBSERVED") for k, v in metrics.items()]
    for check in ("source_alignment", "input_stability", "partition_reconciliation", "group_separation"):
        tables[SUMMARY].append(dict(metric=check, value="PASS", validation_status="PASS"))
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        for name, records in tables.items():
            if (out/name).resolve() in {raw.resolve(), normalized.resolve()}:
                raise ValueError("Output overlaps input")
            with (Path(folder)/name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, [*records[0], "raw_snapshot", "normalized_snapshot"],
                                        lineterminator="\n")
                writer.writeheader()
                for record in records:
                    writer.writerow(dict(record, raw_snapshot=checksum, normalized_snapshot=norm_hash))
        for name in tables:
            (Path(folder)/name).replace(out/name)
    return tables


if __name__ == "__main__":
    result = audit()
    for report in (SUMMARY, COMPONENTS, COMPARISON, STABILITY):
        print(report)
        print(*result[report][0], sep=" | ")
        for record in result[report]:
            print(*record.values(), sep=" | ")
