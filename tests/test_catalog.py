"""catalog/tools.json: every system is one of our locked platform ids, every link is https, ids are unique."""
import json, os
ROOT = os.path.join(os.path.dirname(__file__), "..")

def load(p): return json.load(open(os.path.join(ROOT, p), encoding="utf-8"))

def platform_ids():
    ids = load("tools/platforms/ids.json")
    vals = ids.values() if isinstance(ids, dict) else ids
    out = set(ids.keys()) if isinstance(ids, dict) else set()
    out |= {v for v in vals if isinstance(v, str)}
    out |= {f["id"] for f in load("tools/platforms/decisions.json")["families"]}   # merged families (arcade, neogeo…)
    return out

def test_catalog():
    cat, known = load("catalog/tools.json"), platform_ids()
    seen = set()
    for kind in ("emulators", "frontends"):
        for e in cat[kind]:
            assert e["id"] not in seen, e["id"]; seen.add(e["id"])
            assert e["name"] and e.get("about")
            for k in ("url", "source"):
                if k in e: assert e[k].startswith("https://"), (e["id"], k)
            for s in e.get("systems", []):
                assert s in known, (e["id"], s)


def test_best_picks():
    cat = load("catalog/tools.json")
    plays = {e["id"]: set(e.get("systems", [])) for e in cat["emulators"]}
    for sp, eid in cat.get("best", {}).items():
        if sp == "_about": continue
        assert eid in plays and sp in plays[eid], (sp, eid)
