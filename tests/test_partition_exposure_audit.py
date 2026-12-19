"""Synthetic split diagnostics, no project data required."""
import csv
import hashlib

import numpy as np
import pytest

from governance import partition_exposure_audit as a


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def files(tmp_path):
    raw, norm = tmp_path/"raw.csv", tmp_path/"norm.csv"
    rows = [[f"i{i}", f"m{i}", f"private{i}", str(2020+i%6), "text", "Public "] for i in range(40)]
    rows[0][4] = a.TEXT
    rows[1] = rows[0].copy()
    rows[2][4] = a.TEXT.replace(" Data", "\n  Data")
    rows[3][2] = "Unknown"
    rows[4][2] = "NA"
    rows[5][2] = rows[2][2]
    rows[6][1] = rows[5][1]
    write(raw, [a.FIELDS, *rows])
    prefix = hashlib.sha256(raw.read_bytes()).hexdigest()[:12]
    links = [[i+2, f"VCDB-{prefix}-{i+1:06d}", r[0], r[3], r[5], "US"] for i, r in enumerate(rows)]
    write(norm, [a.identity.LINKS + (a.YEAR, a.INDUSTRY, "jurisdiction"), *links])
    return raw, norm, tmp_path/"reports"


@pytest.mark.parametrize("value", ["", " ", "NA", " n/a", "NULL", " UnKnown "])
def test_missing(value):
    assert a.clean(value) == ""


def test_case_and_spacing():
    assert a.clean(" A  b ") == "A  b"
    assert a.codes(["", "A", "a", "A"]).tolist() == [0, 1, 2, 1]


def test_transitive_and_namespace():
    assert a.components([[1, 1, 0, 0], [0, 2, 2, 1]]) == [[0, 1, 2], [3]]


def test_split_seed42():
    mask = a.split(11730, 42)
    assert mask.sum() == 2346
    assert not mask[6] and mask[7]
    assert not mask[11104] and not mask[11105]


def test_unavailable_not_shared():
    mask = np.array([False, False, True, True])
    assert a.exposure(np.array([0, 2, 0, 2]), mask).tolist() == [False, True]


def test_infeasible():
    with pytest.raises(ValueError, match="feasible"):
        a.split(10, 42, [list(range(10))])


def test_tv():
    mask = np.array([False, False, True, True])
    assert a.tv(np.array([0, 1, 0, 1]), mask) == 0
    assert a.tv(np.array([0, 0, 1, 1]), mask) == 100


def test_overlap_union_and_duplicates(tmp_path):
    raw, norm, _ = files(tmp_path)
    x, dup = a.load(raw, norm, a.identity.digest(raw))
    assert dup == [[0, 1]]
    assert x["campaign"].sum() == 3
    mask = np.arange(40) == 0
    r = a.evaluate("RANDOM", 42, x, dup, mask)
    assert [r[k] for k in a.KEYS] == [1, 1, 1, 1]
    assert r["combined"] == r["duplicate_groups_crossing"] == 1
    with pytest.raises(ValueError, match="Grouping"):
        a.evaluate(a.ALL, 42, x, dup, mask)
    mask = np.arange(40) == 3
    assert a.evaluate("RANDOM", 42, x, dup, mask)["victim_pct"] == ""


def test_reports(tmp_path):
    raw, norm, out = files(tmp_path)
    original = raw.read_bytes(), norm.read_bytes()
    tables = a.audit(raw, norm, out)
    assert len(tables) == 5
    assert len(tables[a.COMPARISON]) == 13
    assert len(tables[a.RUNS]) == 900
    assert len(tables[a.STABILITY]) == 9
    assert len(tables[a.COMPONENTS]) == 8
    assert all(r["test"] + r["train"] == 40 for r in tables[a.COMPARISON])
    assert [r["test"] for r in tables[a.COMPARISON][-4:]] == [26, 19, 12, 6]
    grouped = [r for r in tables[a.RUNS] if r["strategy"] == a.ALL]
    assert len(grouped) == 100
    assert all(r["combined"] == r["duplicate_groups_crossing"] == 0 for r in grouped)
    assert all(r["campaign_test"] in (0, 3) for r in grouped)
    before = {p.name:p.read_bytes() for p in out.iterdir()}
    assert b"private" not in b"".join(before.values())
    assert len(before) == 5
    a.audit(raw, norm, out)
    assert before == {p.name:p.read_bytes() for p in out.iterdir()}
    assert original == (raw.read_bytes(), norm.read_bytes())


@pytest.mark.parametrize("problem", ["row", "source_id", "incident", "year", "industry",
                                     "short", "extra", "header", "width", "raw_edit"])
def test_validation_before_publication(tmp_path, problem):
    raw, norm, out = files(tmp_path)
    out.mkdir()
    for name in (a.SUMMARY, a.COMPONENTS, a.RUNS, a.COMPARISON, a.STABILITY):
        (out/name).write_text("previous")
    with norm.open(newline="") as stream:
        rows = list(csv.reader(stream))
    if problem == "short":
        rows.pop()
    elif problem == "extra":
        rows.append(rows[-1])
    elif problem == "header":
        rows[0][0] = "wrong"
    elif problem == "width":
        rows[1].pop()
    elif problem == "raw_edit":
        raw.write_bytes(raw.read_bytes().replace(b"private", b"changed"))
    else:
        pos = ["row", "source_id", "incident", "year", "industry"].index(problem)
        rows[1][pos] = "2010" if problem == "year" else "changed"
    write(norm, rows)
    with pytest.raises(ValueError):
        a.audit(raw, norm, out)
    assert len(list(out.iterdir())) == 5
    assert all(p.read_text() == "previous" for p in out.iterdir())
