import csv
import pytest
import streamlit_app as app


def test_preview(tmp_path):
    data = app.load(tmp_path)
    assert data["note"] == "Inventory absent"
    assert not data["series"] and not data["evidence"]
    assert sum(data["geo"].values()) == 11730
    page = app.render(data)
    assert "__SNAPSHOT__" not in page
    assert "31.14" in page and "Training not approved" in page


@pytest.mark.parametrize("name", ["../secret", "/etc/passwd", "governance/../a", "raw.csv"])
def test_path(tmp_path, name):
    with pytest.raises(ValueError):
        app.local_file(tmp_path.resolve(),name)


def test_symlink(tmp_path):
    (tmp_path/"governance").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        app.local_file(tmp_path.resolve(),"governance/iron_shield_test.csv")


def test_inventory(tmp_path, monkeypatch):
    pin = {}
    rows = []
    for name in list(app.PIN)+[f"governance/iron_shield_{i}.csv" for i in range(24)]:
        p = tmp_path/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(b"example")
        h = app.digest(p)
        if name in app.PIN:
            pin[name]=h
        rows.append([name,h])
    monkeypatch.setattr(app,"PIN",pin)
    manifest = tmp_path/"governance/iron_shield_governance_readiness_sources.csv"
    def save():
        with manifest.open("w",newline="") as f:
            csv.writer(f).writerows([["repository_path","sha256"]]+rows)
    save()
    assert [s for _,s in app.check_inventory(tmp_path)[0]] == ["Match"]*27
    p.write_bytes(b"change")
    assert app.check_inventory(tmp_path)[0][-1][1]=="Mismatch"
    p.unlink()
    assert app.check_inventory(tmp_path)[0][-1][1]=="Unavailable"
    rows[-1] = rows[-2]
    save()
    assert app.check_inventory(tmp_path)[1]=="Inventory rejected"


def test_normalized(tmp_path, monkeypatch):
    p=tmp_path/app.NORMAL
    p.parent.mkdir(parents=True)
    p.write_text("timeline.incident.year,victim.industry.name,reference\n"+
                 "".join(f"{2020+i%2},Sector {i%21} ,PRIVATE\n" for i in range(11730)))
    assert not app.load(tmp_path)["series"]
    monkeypatch.setitem(app.PIN,app.NORMAL,app.digest(p))
    data=app.load(tmp_path)
    assert len(data["series"])==42 and sum(x[2] for x in data["series"])==11730
    assert "PRIVATE" not in app.render(data)
    assert all(s==s.strip() for _,s,_ in data["series"])


def test_html_safety():
    assert "</script><script>attack" not in app.render({"name":"</script><script>attack"})


def test_local_stability(tmp_path):
    p = tmp_path/app.STABILITY
    p.parent.mkdir()
    evidence = [[app.STABILITY, 'Match']] + [[str(i), 'Match'] for i in range(26)]
    with p.open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['strategy', 'trials', *app.MEASURES])
        for j, name in reversed(list(enumerate(app.STRATEGIES))):
            w.writerow([name, 100, j, 0, 12, 4, 5, 6])
    assert app.stability(tmp_path, evidence)[3] == [3, 0, 12, 4, 5, 6]
    evidence[-1][1] = 'Mismatch'
    assert not app.stability(tmp_path, evidence)
    evidence[-1][1] = 'Match'
    p.write_text(p.read_text().replace(',100,', ',99,'))
    assert not app.stability(tmp_path, evidence)


def test_region_totals(tmp_path, monkeypatch):
    p = tmp_path/app.NORMAL
    p.parent.mkdir(parents=True)
    with p.open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['timeline.incident.year','victim.industry.name','jurisdiction'])
        for key, count in app.GEO.items():
            w.writerows([2020, str(i%21), key] for i in range(count))
    monkeypatch.setitem(app.PIN,app.NORMAL,app.digest(p))
    data = app.load(tmp_path)
    for key, count in app.GEO.items():
        years, sectors = data['regions'][key]
        assert years == [(2020,count)]
        assert sum(n for _, n in sectors) == count
    p.write_text('changed')
    assert not app.load(tmp_path)['regions']


def test_offline_boundaries(tmp_path):
    page = app.render(app.load(tmp_path))
    assert '__LAND__' not in page
    assert 'Natural Earth' in page and 'Michael Bostock' in page
    assert '<script src=' not in page


def test_release_means_and_ranges():
    assert len(app.FALLBACK) == len(app.STRATEGIES) == 9
    assert app.FALLBACK[app.STRATEGIES.index("MASTER")][:3] == [30.33, 27.66, 32.82]
    for mean, low, high, *runs in app.FALLBACK:
        assert 0 <= low <= mean <= high <= 100
        assert all(0 <= count <= 100 for count in runs)


def test_inventory_timestamp(tmp_path):
    assert app.load(tmp_path)["checked"] is None


def test_local_display_consistency():
    if not (app.ROOT / app.STABILITY).is_file():
        pytest.skip("Local partition stability evidence required")
    data = app.load()
    assert data["checked"] and data["checked"].endswith(" UTC")
    assert len(data["trials"]) == 9, "Review the evidence inventory and local stability schema"
    for strategy, actual, offline in zip(app.STRATEGIES, data["trials"], app.FALLBACK):
        assert [round(n, 2) for n in actual[:3]] == offline[:3], strategy


def test_missing_inventory_uses_release_snapshot(tmp_path):
    data = app.load(tmp_path)
    assert data["evidence"] == []
    assert data["note"] == "Inventory absent"
    assert data["trials"] == []
    assert data["fallback"] == app.FALLBACK
