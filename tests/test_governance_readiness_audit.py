"""Synthetic checks for readiness evidence, publication and refusal on drift."""
import csv
import hashlib
import pytest
from governance import governance_readiness_audit as a


@pytest.fixture
def trials():
    rows = []
    for strategy in ("RANDOM", "ALL_DEPENDENCIES"):
        for i in range(100):
            grouped = strategy != "RANDOM"
            count = 0 if grouped else 730 + int(i < 63)
            rows.append(dict(strategy=strategy, seed=i, combined=count, test=2346,
                exposure_pct=round(100*count/2346, 6), duplicate_groups_crossing=int(not grouped and i < 57),
                campaign_test=int(i >= 90), dominant_victim_test=int(i < 9)))
    return rows, [dict(strategy="RANDOM", mean_pct=31.143649, duplicate_crossing_runs=57)]


def test_exposure(trials):
    mean, crossings, absent = a.exposure(*trials)
    assert (round(mean, 2), crossings, absent) == (31.14, 57, 81)


@pytest.mark.parametrize("row,key,value", [
    (0,"seed",1), (0,"combined",0), (1,"test",0), (0,"exposure_pct","nan"),
    (103,"duplicate_groups_crossing",1), (199,"combined",1),
    (140,"campaign_test",1), (140,"dominant_victim_test",1), (1,"duplicate_groups_crossing",0)])
def test_drift(trials, row, key, value):
    trials[0][row][key] = value
    with pytest.raises(ValueError):
        a.exposure(*trials)


def test_existing_preserved(tmp_path):
    (tmp_path/a.MANIFEST).write_bytes(b"prior")
    with pytest.raises(ValueError):
        a.publish(tmp_path, {a.REPORT:b"new", a.MANIFEST:b"different"})
    assert not (tmp_path/a.REPORT).exists()
    assert (tmp_path/a.MANIFEST).read_bytes() == b"prior"


def test_link_refused(tmp_path):
    (tmp_path/a.REPORT).symlink_to(tmp_path/"missing")
    with pytest.raises(ValueError):
        a.publish(tmp_path, {a.REPORT:b"report"})


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    folder = tmp_path/"governance"
    folder.mkdir()
    for key in a.KEYS:
        (folder/a.prior.filename(key)).write_text(key)
    for name in a.DATA:
        path = tmp_path/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    monkeypatch.setattr(a, "EXPECTED", tuple(a.digest(tmp_path/n) for n in a.DATA))
    def simulate(copy):
        assert copy != folder and len(list(copy.iterdir())) == 24
        (copy/a.prior.filename(a.KEYS[0])).write_text("temporary")
        return [], [], (31.143649, 57, 81)
    monkeypatch.setattr(a, "replay", simulate)
    return tmp_path


def test_inventory_and_repeat(snapshot):
    folder = snapshot/"governance"
    assert a.audit(snapshot) == 27
    before = {p:p.read_bytes() for p in folder.iterdir()}
    assert a.audit(snapshot) == 27
    assert before == {p:p.read_bytes() for p in folder.iterdir()}
    with (folder/a.MANIFEST).open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len({r["repository_path"] for r in rows}) == 27
    for r in rows:
        assert hashlib.sha256((snapshot/r["repository_path"]).read_bytes()).hexdigest() == r["sha256"]
    text = (folder/a.REPORT).read_text()
    assert all(word in text for word in ("NOT_APPROVED", "31.14%", "81 trials", "untested"))


@pytest.mark.parametrize("name", a.DATA)
def test_snapshot_change(snapshot, name):
    (snapshot/name).write_text("changed")
    with pytest.raises(ValueError):
        a.audit(snapshot)
    assert not (snapshot/"governance"/a.REPORT).exists()


def test_missing_workpaper(snapshot):
    (snapshot/"governance"/a.prior.filename(a.KEYS[-1])).unlink()
    with pytest.raises(FileNotFoundError):
        a.audit(snapshot)


def test_change_during_check(snapshot, monkeypatch):
    def mutate(copy):
        (snapshot/a.DATA[1]).write_text("changed")
        return [], [], (31.143649, 57, 81)
    monkeypatch.setattr(a, "replay", mutate)
    with pytest.raises(ValueError, match="during audit"):
        a.audit(snapshot)
    assert not (snapshot/"governance"/a.MANIFEST).exists()
