"""Synthetic regression cases for the six snapshot-bound identity workpapers."""

import csv
import hashlib

import pytest

from governance import incident_identity_audit as a


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)


def fixture(tmp_path, rows, extra=("summary",)):
    raw, norm = tmp_path / "raw.csv", tmp_path / "normalized.csv"
    write(raw, [a.FIELDS + extra, *rows])
    prefix = hashlib.sha256(raw.read_bytes()).hexdigest()[:12]
    links = [[i+2, f"VCDB-{prefix}-{i+1:06d}", row[0]] for i, row in enumerate(rows)]
    write(norm, [a.LINKS, *links])
    return raw, norm, tmp_path / "reports"


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


A = ("inc", "master", "private-victim", "quoted,\ntext")
B = (*A[:3], "new text")
C = ("another", "master", "different", "other")
D = ("inc", "second", "private-victim", A[3])


def test_reports_are_reproducible_and_traceable(tmp_path):
    raw, norm, out = fixture(tmp_path, [A, A, B, C, D])
    before = [p.read_bytes() for p in (raw, norm)]
    a.audit(raw, norm, out)
    original = {p.name: p.read_bytes() for p in out.iterdir()}
    assert set(original) == {a.SUMMARY, a.KEYS, a.COMPOSITE, a.EXACT, a.CROSS, a.INCIDENT}
    assert b"private-victim" not in b"".join(original.values())
    a.audit(raw, norm, out)
    assert original == {p.name: p.read_bytes() for p in out.iterdir()}
    assert before == [p.read_bytes() for p in (raw, norm)]
    metrics = {r["metric"]: r["value"] for r in read(out / a.SUMMARY)}
    assert metrics["distinct_complete_records"] == "4"
    assert metrics["incidents_with_multiple_masters"] == "1"
    assert metrics["partition_leakage"] == "NOT_TESTED"
    assert metrics["duplicate_disposition"] == "PENDING"
    assert metrics["source_alignment"] == "PASS"
    links = read(norm)
    for name, numbers in [(a.EXACT, [2, 3]), (a.INCIDENT, [2, 3, 4, 6]),
                          (a.COMPOSITE, [2, 3, 4]), (a.CROSS, [2, 3, 4, 5])]:
        data = read(out / name)
        assert [int(r["source_row_number"]) for r in data] == numbers
        for r, i in zip(data, numbers, strict=True):
            assert r["source_record_id"] == links[i-2]["source_record_id"]
            assert r["source_sha256"] == hashlib.sha256(before[0]).hexdigest()
            assert r["review_status"] == "PENDING"


@pytest.mark.parametrize("rows,category,differences", [
    ([A, A], "IDENTICAL_SOURCE_RECORDS", ""),
    ([A, A, B], "PARTIAL_DUPLICATION", "summary"),
    ([A, B], "DISTINCT_SOURCE_RECORDS", "summary"),
    ([A, D], "DISTINCT_SOURCE_RECORDS", "plus.master_id"),
    ([A, (*A[:3], A[3]+" ")], "DISTINCT_SOURCE_RECORDS", "summary"),
    ([A, (" inc ", *A[1:])], "DISTINCT_SOURCE_RECORDS", "incident_id"),
])
def test_classification(tmp_path, rows, category, differences):
    raw, norm, out = fixture(tmp_path, rows)
    a.audit(raw, norm, out)
    group = read(out / a.INCIDENT)
    assert len(group) == len(rows)
    assert {r["classification"] for r in group} == {category}
    assert {r["differing_fields"] for r in group} == {differences}


@pytest.mark.parametrize("marker", ["", "  ", "NA", " N/A ", "NULL"])
def test_incomplete_keys_still_allow_exact_comparison(tmp_path, marker):
    row = (marker, "master", marker, "text")
    raw, norm, out = fixture(tmp_path, [row, row])
    a.audit(raw, norm, out)
    keys = read(out / a.KEYS)
    assert len(keys) == 7
    assert [int(k["complete_records"]) for k in keys] == [0, 2, 0, 0, 0, 0, 0]
    assert keys[-1]["maximum_multiplicity"] == "0"
    assert len(read(out / a.EXACT)) == 2
    for name in (a.INCIDENT, a.COMPOSITE, a.CROSS):
        assert read(out / name) == []


def test_all_seven_combinations(tmp_path):
    raw, norm, out = fixture(tmp_path, [A, A, B, C, D])
    a.audit(raw, norm, out)
    keys = read(out / a.KEYS)
    assert [int(k["distinct_combinations"]) for k in keys] == [2, 2, 2, 3, 2, 3, 3]
    assert [int(k["repeated_groups"]) for k in keys] == [1]*7
    assert [int(k["records_in_repeated_groups"]) for k in keys] == [4, 4, 4, 3, 4, 3, 3]
    assert [int(k["excess_records"]) for k in keys] == [3, 3, 3, 2, 3, 2, 2]


def test_two_pairs_and_last_column_difference(tmp_path):
    extra = tuple(f"f{i}" for i in range(2680))
    row = A[:3] + ("",)*2680
    second = (*row[:-1], "changed")
    raw, norm, out = fixture(tmp_path, [row, row, second, second], extra)
    a.audit(raw, norm, out)
    assert [r["group_id"] for r in read(out / a.EXACT)] == ["1", "1", "2", "2"]
    assert read(out / a.COMPOSITE)[0]["differing_fields"] == "f2679"


@pytest.mark.parametrize("problem", ["incident_id", "source_record_id", "source_row_number",
                                     "short", "extra", "shape", "header", "raw_change"])
def test_input_failure_preserves_all_reports(tmp_path, problem):
    raw, norm, out = fixture(tmp_path, [A, B])
    a.audit(raw, norm, out)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    with norm.open(newline="") as f:
        rows = list(csv.reader(f))
    if problem in a.LINKS:
        rows[1][a.LINKS.index(problem)] = "bad"
    elif problem == "short":
        rows.pop()
    elif problem == "extra":
        rows.append(rows[-1])
    elif problem == "shape":
        rows[-1].pop()
    elif problem == "header":
        rows[0][0] = "incident_id"
    else:
        write(raw, [a.FIELDS + ("summary",), A, A])
    write(norm, rows)
    with pytest.raises(ValueError):
        a.audit(raw, norm, out)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}


def test_empty(tmp_path):
    with pytest.raises(ValueError, match="Empty"):
        a.audit(*fixture(tmp_path, []))


def test_no_repeated_keys(tmp_path):
    raw, norm, out = fixture(tmp_path, [A, ("INC", "MASTER", "unique", A[3])])
    a.audit(raw, norm, out)
    assert all(read(out / name) == [] for name in (a.INCIDENT, a.EXACT, a.CROSS, a.COMPOSITE))
