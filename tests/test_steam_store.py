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
    assert ss.due([1, 2, 3, 4, 5], known, {5: 900, 4: 200}, today, 10) == [5, 4, 3, 1, 2]   # 1 has no store facts yet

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

def test_store_facts():
    doc = {"730": {"success": True, "data": {"type": "game", "name": "Counter-Strike 2", "developers": ["Valve"], "publishers": ["Valve"],
           "genres": [{"id": "1", "description": "Action"}, {"id": "29", "description": "Free To Play"}],
           "platforms": {"windows": True, "mac": False, "linux": True}, "release_date": {"coming_soon": False, "date": "21 Aug, 2012"},
           "detailed_description": "long text that is never kept"}}}
    f = ss.parse_facts(doc, 730)
    assert f == {"name": "Counter-Strike 2", "type": "game", "year": "2012", "dev": "Valve", "pub": "Valve",
                 "genres": "Action | Free To Play", "os": "windows | linux", "header": "-"}
    assert ss.parse_facts({"5": {"success": False}}, 5) == {"type": "none"}
    assert ss.parse_facts({"6": {"success": True, "data": {"type": "game", "name": "A|B", "release_date": {"date": "Coming soon"}}}}, 6)["name"] == "A/B"

def test_due_fills_missing_facts_next():
    today = dt.date(2026, 12, 25)
    known = {1: {"checked": "2026-12-24", "type": "game"}, 2: {"checked": "2026-12-24"}, 3: {"checked": "2026-12-24", "type": ""}}
    assert ss.due([1, 2, 3, 4], known, {3: 500}, today, 10) == [4, 3, 1, 2]   # 1 has facts but no picture path yet

def test_steam_only_games(tmp_path):
    with open(tmp_path / "games.jsonl", "w") as fh:
        fh.write(json.dumps({"id": "Q1", "name": "A", "ids": {"steam": ["10"]}}) + "\n")
    (tmp_path / "s.csv").write_text(
        "appid,checked,mc,review_desc,positive,negative,total,name,type,year,dev,pub,genres,os\n"
        "10,2026-12-25,,,,,,A,game,2020,,,,windows\n"
        "40,2026-12-25,,Very Positive,90,10,100,New Game,game,2026,Indie Co,Indie Co,Action | Indie,windows | linux\n"
        "50,2026-12-25,,,,,,Some Soundtrack,music,2026,,,,windows\n"
        "60,2026-12-25,,,,,,,none,,,,,\n")
    steam_scores.main(str(tmp_path / "s.csv"), str(tmp_path))
    only = json.load(open(tmp_path / "steam_only.json"))
    assert [g["id"] for g in only] == ["steam:40"]           # 10 is on Wikidata; 50 is not a game; 60 has no page
    g = only[0]
    assert g["name"] == "New Game" and g["platforms"] == ["Q1406", "Q388"] and g["released"] == {"": 2026}
    assert g["dev"] == ["Indie Co"] and g["genres"] == ["Action", "Indie"] and g["scores"][0]["score"] == 90

def test_header_path_keeps_steams_hashed_folder():
    import steam_store as s
    assert s.header_path("https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/3764200/2f1b6e/header.jpg?t=17", 3764200) == "2f1b6e/header.jpg"
    assert s.header_path("https://cdn.akamai.steamstatic.com/steam/apps/570/header.jpg?t=1", 570) == "header.jpg"
    assert s.header_path("https://evil.example/steam/apps/570/header.jpg", 570) == "-"
    assert s.header_path(None, 570) == "-"

def test_games_without_a_header_yet_are_due():
    import datetime as dt, steam_store as s
    today = dt.date(2026, 12, 25)
    known = {1: {"checked": "2026-12-24", "type": "game"}, 2: {"checked": "2026-12-24", "type": "game", "header": "header.jpg"},
             3: {"checked": "2026-12-24", "type": "none"}}
    assert s.due([1, 2, 3], known, {}, today, 10) == [1]

def test_new_on_steam_games_are_checked_early():
    import datetime as dt, steam_store as s
    today = dt.date(2026, 12, 25)
    assert s.due([1, 2, 3], {}, {1: 500}, today, 10, first=[3]) == [1, 3, 2]

def _fetcher(limited):
    def fetch(url):
        app = url.split("appids=")[1].split("&")[0] if "appdetails" in url else None
        if app and limited.get(app, 0) > 0:
            limited[app] -= 1; raise ss.RateLimited(429)
        if app: return {app: {"success": True, "data": {"metacritic": {"score": 70}}}}
        return {"response": {"query_summary": {"review_score_desc": "Mixed", "total_positive": 1, "total_negative": 1, "total_reviews": 2}}}
    return fetch

def test_backoff_waits_and_carries_on(tmp_path, monkeypatch):
    (tmp_path / "apps.txt").write_text("10\n20\n30\n")
    monkeypatch.setenv("STORE_BACKOFF", "60")
    waits = []
    ss.main(str(tmp_path / "apps.txt"), str(tmp_path), fetch=_fetcher({"20": 2}), sleep=waits.append)
    assert set(ss.load(str(tmp_path / "steam_store.csv"))) == {10, 20, 30}      # nothing skipped
    assert waits.count(60) == 2 and max(w for w in waits if w != 60) > ss.GAP   # paused, then spaced out

def test_review_hiccup_does_not_stop(tmp_path):
    (tmp_path / "apps.txt").write_text("10\n20\n")
    def fetch(url):
        if "appdetails" in url:
            app = url.split("appids=")[1].split("&")[0]; return {app: {"success": True, "data": {}}}
        raise ss.RateLimited(429)
    ss.main(str(tmp_path / "apps.txt"), str(tmp_path), fetch=fetch, sleep=lambda s: None)
    assert set(ss.load(str(tmp_path / "steam_store.csv"))) == {10, 20}

def test_backoff_gives_up_after_eight_in_a_row(tmp_path, monkeypatch):
    (tmp_path / "apps.txt").write_text("10\n20\n")
    monkeypatch.setenv("STORE_BACKOFF", "60")
    ss.main(str(tmp_path / "apps.txt"), str(tmp_path), fetch=_fetcher({"10": 99}), sleep=lambda s: None)
    assert set(ss.load(str(tmp_path / "steam_store.csv"))) == set()

def test_time_limit_stops_and_saves(tmp_path, monkeypatch):
    (tmp_path / "apps.txt").write_text("10\n20\n30\n40\n")
    monkeypatch.setenv("STORE_SECONDS", "4")
    now = [0.0]
    ss.main(str(tmp_path / "apps.txt"), str(tmp_path), fetch=_fetcher({}),
            sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    # store pages at 0, 1.7 and 3.4 seconds; the fourth would start after the 4-second limit
    assert set(ss.load(str(tmp_path / "steam_store.csv"))) == {10, 20, 30}

def test_store_pages_paced(tmp_path):
    (tmp_path / "apps.txt").write_text("10\n20\n30\n")
    now, starts = [0.0], []
    def fetch(url):
        if "appdetails" in url: starts.append(now[0])
        now[0] += 0.3                               # each call takes a little time
        return _fetcher({})(url)
    ss.main(str(tmp_path / "apps.txt"), str(tmp_path), fetch=fetch,
            sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert all(abs(g - ss.GAP) < 1e-9 for g in gaps)  # exactly one store page per GAP, review time included
