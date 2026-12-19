"""Audit VCDB identity within a snapshot. No event attribution or row removal.

CSV record numbers start at 2, even for quoted multiline fields. Keys are
case-sensitive after boundary trimming and missing-marker handling. Full
record equality compares all parsed fields exactly, before those transformations.
Group numbers are local to a report and snapshot. Victim IDs stay in memory.
"""

from collections import Counter, defaultdict
import csv
from hashlib import file_digest
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/vcdb/vcdb.csv"
NORMALIZED = ROOT / "data/processed/vcdb_normalized.csv"
OUT = ROOT / "governance"
SUMMARY = "iron_shield_incident_identity_audit.csv"
KEYS = "iron_shield_identifier_uniqueness_assessment.csv"
INCIDENT = "iron_shield_repeated_incident_register.csv"
COMPOSITE = "iron_shield_composite_dependency_register.csv"
EXACT = "iron_shield_exact_duplicate_register.csv"
CROSS = "iron_shield_cross_incident_master_register.csv"
FIELDS = ("incident_id", "plus.master_id", "victim.victim_id")
LINKS = ("source_row_number", "source_record_id", "incident_id")
COLUMNS = ("group_id", "source_row_number", "source_record_id", "source_incident_id",
           "source_master_id", "group_size", "distinct_complete_records",
           "distinct_incidents", "distinct_masters", "distinct_populated_victims",
           "missing_victims", "differing_field_count", "differing_fields",
           "classification", "review_status", "source_sha256")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def clean(value):
    value = value.strip()
    return "" if value in {"NA", "N/A", "NULL"} else value


def header(reader, fields):
    names = next(reader, [])
    for field in fields:
        if names.count(field) != 1:
            raise ValueError(f"Missing or ambiguous column {field}")
    return names, [names.index(field) for field in fields]


def rows(reader, names):
    for number, row in enumerate(reader, 2):
        if len(row) != len(names):
            raise ValueError(f"Malformed CSV record {number}")
        yield number, row


def record_id(checksum, number):
    return f"VCDB-{checksum[:12]}-{number-1:06d}"


def read_keys(raw, normalized, checksum):
    ids = {}
    with raw.open(encoding="utf-8-sig", newline="") as a, normalized.open(
            encoding="utf-8-sig", newline="") as b:
        r, n = csv.reader(a, strict=True), csv.reader(b, strict=True)
        names, pos = header(r, FIELDS)
        target, loc = header(n, LINKS)
        for (number, row), (_, other) in zip(rows(r, names), rows(n, target), strict=True):
            expected = [str(number), record_id(checksum, number), row[pos[0]]]
            if [other[j] for j in loc] != expected:
                raise ValueError(f"Source alignment mismatch at record {number}")
            ids[number] = tuple(clean(row[j]) for j in pos)
    if not ids:
        raise ValueError("Empty source population")
    return names, ids


def assess(ids, checksum):
    result = []
    for size in (1, 2, 3):
        for positions in combinations(range(3), size):
            counts = Counter()
            for values in ids.values():
                key = tuple(values[i] for i in positions)
                if all(key):
                    counts[key] += 1
            repeated = [v for v in counts.values() if v > 1]
            complete = sum(counts.values())
            excess = complete - len(counts)
            if sum(repeated) - len(repeated) != excess:
                raise ValueError("Multiplicity reconciliation failed")
            result.append((" + ".join(FIELDS[i] for i in positions), complete,
                           len(ids)-complete, len(counts), len(repeated), sum(repeated),
                           excess, max(counts.values(), default=0), checksum))
    return result


def groups(ids, positions):
    index = defaultdict(list)
    for number, values in ids.items():
        key = tuple(values[i] for i in positions)
        if all(key):
            index[key].append(number)
    return [g for g in index.values() if len(g) > 1]


def detail(group_list, ids, full, names, checksum):
    output = []
    for group_id, members in enumerate(group_list, 1):
        distinct = len({full[i] for i in members})
        if distinct == 1:
            category = "IDENTICAL_SOURCE_RECORDS"
        elif distinct < len(members):
            category = "PARTIAL_DUPLICATION"
        else:
            category = "DISTINCT_SOURCE_RECORDS"
        changes = [name for name, values in zip(names, zip(*(full[i] for i in members)))
                   if len(set(values)) > 1]
        cardinality = [len({ids[i][j] for i in members if ids[i][j]}) for j in range(3)]
        missing = sum(not ids[i][2] for i in members)
        for i in members:
            output.append((group_id, i, record_id(checksum, i), ids[i][0], ids[i][1],
                           len(members), distinct, *cardinality, missing, len(changes),
                           "|".join(changes), category, "PENDING", checksum))
    return output


def calculate(raw, normalized):
    checksum, norm_hash = digest(raw), digest(normalized)
    names, ids = read_keys(raw, normalized, checksum)
    assessment = assess(ids, checksum)
    incident = groups(ids, (0,))
    composite = groups(ids, (0, 1, 2))
    masters = groups(ids, (1,))
    cross = [g for g in masters if len({ids[i][0] for i in g if ids[i][0]}) > 1]
    # Equal full records must have equal incident keys, including missing keys.
    # Retain wide rows only where needed, avoiding a full 2,683-column table.
    needed = {i for g in incident + cross for i in g}
    needed.update(i for i, key in ids.items() if not key[0])
    with raw.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader) != names:
            raise ValueError("Source header changed")
        full = {i: tuple(row) for i, row in rows(reader, names) if i in needed}
    if digest(raw) != checksum or digest(normalized) != norm_hash:
        raise ValueError("Input changed during audit")
    identical = defaultdict(list)
    for i, row in full.items():
        identical[row].append(i)
    exact = [g for g in identical.values() if len(g) > 1]
    reports = {KEYS: (("identifier_fields", "complete_records", "incomplete_records",
                        "distinct_combinations", "repeated_groups", "records_in_repeated_groups",
                        "excess_records", "maximum_multiplicity", "source_sha256"), assessment)}
    metrics = dict(source_sha256=checksum, normalized_sha256=norm_hash,
                   raw_record_count=len(ids), normalized_record_count=len(ids),
                   source_columns=len(names), unique_source_record_ids=len(ids))
    for filename, label, group_list in [
        (INCIDENT, "repeated_incident", incident), (COMPOSITE, "composite_dependency", composite),
        (EXACT, "exact_duplicate", exact), (CROSS, "cross_incident_master", cross)
    ]:
        data = detail(group_list, ids, full, names, checksum)
        numbers = [row[1] for row in data]
        if len(set(numbers)) != len(numbers) or len(numbers) != sum(map(len, group_list)):
            raise ValueError("Register membership mismatch")
        reports[filename] = COLUMNS, data
        metrics[label + "_groups"] = len(group_list)
        metrics[label + "_records"] = len(data)
    for filename, key in [(INCIDENT, assessment[0]), (COMPOSITE, assessment[-1])]:
        data = reports[filename][1]
        if (len({r[0] for r in data}), len(data)) != key[4:6]:
            raise ValueError("Identifier register mismatch")
    excess = sum(len(g)-1 for g in exact)
    if len(ids)-excess != len(ids)-len(full)+len(identical):
        raise ValueError("Duplicate reconciliation failed")
    metrics.update(
        distinct_complete_records=len(ids)-excess, excess_exact_duplicate_records=excess,
        incidents_with_multiple_masters=sum(
            len({ids[i][1] for i in g if ids[i][1]}) > 1 for g in incident),
        identical_populated_incident_and_master=sum(bool(i) and i == m for i, m, _ in ids.values()),
        missing_victim_id=assessment[2][2], dependency_review="PENDING",
        duplicate_disposition="PENDING", automatic_deduplication="DISABLED",
        partition_leakage="NOT_TESTED")
    checks = ("source_alignment", "input_stability", "multiplicity_reconciliation",
              "register_reconciliation", "exact_duplicate_reconciliation")
    reports[SUMMARY] = (("metric", "value", "validation_status"),
                        [(k, v, "OBSERVED") for k, v in metrics.items()] +
                        [(k, "PASS", "PASS") for k in checks])
    return reports


def audit(raw=RAW, normalized=NORMALIZED, out=OUT):
    raw, normalized, out = map(Path, (raw, normalized, out))
    limit = csv.field_size_limit()
    try:
        csv.field_size_limit(max(limit, 64 * 1024 * 1024))
        reports = calculate(raw, normalized)
    finally:
        csv.field_size_limit(limit)
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        for filename, (columns, data) in reports.items():
            if (out / filename).resolve() in {raw.resolve(), normalized.resolve()}:
                raise ValueError("Report path overlaps input")
            with (Path(folder) / filename).open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(columns)
                writer.writerows(data)
        for filename in reports:
            (Path(folder) / filename).replace(out / filename)
    return reports


if __name__ == "__main__":
    tables = audit()
    for metric, value, status in tables[SUMMARY][1]:
        print(f"{metric:42} {value}  [{status}]")
    for name, (_, data) in tables.items():
        print(f"{name}  ({len(data)} rows)")
