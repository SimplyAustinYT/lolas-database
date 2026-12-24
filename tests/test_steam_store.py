import datetime as dt, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "players"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import steam_store as ss, steam_scores

def test_parse():
    assert ss.parse_details({"620": {"success": True, "data": {"metacritic": {"score": 95, "url": "x"}}}}, 620) == 95
    assert ss.parse_details({"620": {"success": True, "data": []}}, 620) is None
    assert ss.parse_details({"620": {"success": False}}, 620) is None
    doc = {"response": {"query_summary": {"num_reviews": 1, "review_score": 9, "review_score_desc": "Overwhelmingly Positive",
                                          "total_positive": 980, "total_negative": 20, "total_reviews": 1000}}}
    assert ss.parse_reviews(doc) == ("Overwhelmingly Positive", 980, 20, 1000)
    assert ss.parse_reviews({"response": {}}) is None

def test_due_order():
    today = dt.date(2026, 12, 24)
    known = {1: {"checked": "2026-12-20"}, 2: {"checked": "2026-10-01"}}
    assert ss.due([1, 2, 3, 4, 5], known, {5: 900, 4: 200}, today, 10) == [5, 4, 3, 2]

def test_run_writes_and_stops_when_slowed(tmp_path):
    (tmp_path / "apps.txt").write_text("10\n20\n30\n")
    calls = []
    def fetch(url):
        calls.append(url)
        if "appdetails" in url and "30" in url: raise ss.RateLimited(429)
        if "appdetails" in url: return {url.split("appids=")[1].split("&")[0]: {"success": True, "data": {"metacritic": {"score": 80}}}}
        return {"response": {"query_summary": {"review_score_desc": "Mixed", "total_positive": 6, "total_negative": 4, "total_reviews": 10}}}
    ss.main(str(tmp_path / "apps.txt"), str(tmp_path), fetch=fetch, sleep=lambda s: None)
    rows = ss.load(str(tmp_path / "steam_store.csv"))
    assert set(rows) == {10, 20} and rows[10]["mc"] == "80" and rows[20]["total"] == "10"

def test_scores_for_build(tmp_path):
    with open(tmp_path / "games.jsonl", "w") as fh:
        for g in [{"id": "Q1", "name": "A", "ids": {"steam": ["10"]}}, {"id": "Q2", "name": "B", "ids": {"steam": ["20"]}},
                  {"id": "Q3", "name": "C", "ids": {"steam": ["20"]}}]:
            fh.write(json.dumps(g) + "\n")
    (tmp_path / "s.csv").write_text("appid,checked,mc,review_desc,positive,negative,total\n10,2026-12-24,80,Mixed,6,4,10\n20,2026-12-24,90,,,,\n")
    steam_scores.main(str(tmp_path / "s.csv"), str(tmp_path))
    d = json.load(open(tmp_path / "steam_store.json"))
    assert list(d) == ["Q1"]                                 # Steam 20 is shared by two games: skipped
    assert [(s["by"], s["score"]) for s in d["Q1"]] == [("Q150248", 80), ("Q337535", 60)]
