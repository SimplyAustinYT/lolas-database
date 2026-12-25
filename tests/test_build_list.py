import os, sys, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "players"))
import build_list as B

def fake(wd_ok=True, store_ok=True):
    def f(url, data=None, timeout=0):
        if "sparql" in url:
            if not wd_ok: raise OSError("busy")
            return {"results": {"bindings": [{"s": {"value": str(i)}} for i in range(10, 1210)]}}
        if not store_ok: raise OSError("down")
        return {"new_releases": {"items": [{"id": 5000001, "type": 0}, {"id": 5000002, "type": 1}]},
                "top_sellers": {"items": [{"id": 20, "type": 0}]}, "coming_soon": {"items": [{"id": 5000003, "type": 0}]}}
    return f

def test_store_games_added_and_kept(tmp_path):
    out = tmp_path / "steam_apps.txt"
    B.main(str(out), fake(), dt.date(2026, 12, 25))
    ids = B.read_ids(out)
    assert {5000001, 5000003, 10, 1209} <= ids and 5000002 not in ids     # packages left out
    B.main(str(out), fake(store_ok=False), dt.date(2026, 12, 26))         # store down next day
    assert {5000001, 5000003} <= B.read_ids(out)                           # still tracked
    assert (tmp_path / "steam_store_new.updated").read_text().startswith("2026-12-25")

def test_wikidata_down_keeps_old_list(tmp_path):
    out = tmp_path / "steam_apps.txt"
    out.write_text("1\n2\n")
    B.main(str(out), fake(wd_ok=False))
    assert B.read_ids(out) == {1, 2, 5000001, 5000003, 20}
