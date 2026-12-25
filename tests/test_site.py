import gzip, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "site"))
import build_site as S

def write_db(path, games):
    header = {"format": 1, "built": "2026-12-24T21:15Z", "names": {"Q1406": "Microsoft Windows", "Q193559": "Valve",
              "Q185029": "first-person shooter", "Q208850": "single-player video game"}, "launchbox": {"1": "Q10"}, "games": len(games)}
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        fh.write(json.dumps(header) + "\n")
        for g in games: fh.write(json.dumps(g) + "\n")

def test_score_card_order_and_styles():
    g = {"id": "Q1", "name": "X", "ids": {"metacritic": ["x"], "opencritic": ["9"]},
         "scores": [{"by": S.OPENCRITIC, "score": 88, "method": S.OC_REC}, {"by": S.OPENCRITIC, "score": 80, "method": S.OC_TOP},
                    {"by": S.METACRITIC, "score": 75.4}]}
    c = S.score_card(g)
    assert c["source"] == "metacritic" and c["text"] == "75" and c["colour"] == "#66CC33"
    g["scores"] = g["scores"][:2]
    c = S.score_card(g)
    assert c["source"] == "opencritic" and c["tier"] == "Strong" and c["recommend"] == 88 and c["url"].endswith("/9/x")
    g["scores"] = [{"by": S.GAMERANKINGS, "score": 81.6}]
    assert S.score_card(g)["text"] == "82%"
    g["scores"] = [{"by": S.IGDB, "score": 68, "reviews": 1}]
    c = S.score_card(g)
    assert c["text"] == "6.8" and c["colour"] == "#FFB84D" and c["detail"] == "1 critic rating"
    assert S.score_card({"id": "Q2", "name": "Y"}) is None

def test_build_site(tmp_path):
    games = [
        {"id": "Q10", "name": "Counter-Strike 2", "names": ["CS2", "Counter-Strike 2"], "platforms": ["Q1406"], "released": {"": 2023},
         "dev": ["Q193559"], "genres": ["Q185029"], "modes": ["Q208850"], "ids": {"steam": ["730"], "igdb": ["counter-strike-2"]},
         "scores": [{"by": S.METACRITIC, "score": 82, "src": "wikipedia"}], "art": {"igdb": {"cover": "co1", "artwork": "ar1"}}},
        {"id": "Q2011", "name": "The Legend of Zelda", "platforms": ["Q1406"], "follows": ["Q10"]},
    ]
    db = tmp_path / "db.jsonl.gz"; write_db(db, games)
    data = tmp_path / "data"; (data / "raw" / "2026-12-25").mkdir(parents=True); (data / "daily" / "steam").mkdir(parents=True)
    (data / "raw" / "2026-12-25" / "1005.csv").write_text("source,key,count\nsteam,730,830943\nsteam,999,5\nnetplay,x,3\n")
    (data / "raw" / "2026-12-25" / "1105.csv").write_text("source,key,count\nsteam,730,750369\n")
    (data / "daily" / "steam" / "2026-11.csv").write_text("day,key,min,avg,max,samples\n" +
        "".join(f"2026-11-{d:02d},730,1,5,9,24\n" for d in range(1, 31)))
    (data / "daily" / "steam" / "2026-12.csv").write_text("day,key,min,avg,max,samples\n2026-12-24,730,1,700000,1235807,13\n")
    (data / "steam_store.csv").write_text("appid,checked,mc,review_desc,positive,negative,total\n730,2026-12-24,,Very Positive,85,15,100\n")
    out = tmp_path / "out"
    home = S.build(str(db), str(data), str(out))
    assert (out / "index.html").exists() and (out / "robots.txt").read_text().startswith("User-agent: *\nDisallow: /")
    assert "noindex" in (out / "index.html").read_text()
    assert home["games"] == 2 and home["mostPlayed"] == [["Q10", "Counter-Strike 2", "730", 750369]]
    g = json.loads((out / "data" / "games" / "10.json").read_text())["Q10"]
    assert g["players"]["hourly"] == [["2026-12-25T10:05Z", 830943], ["2026-12-25T11:05Z", 750369]]
    assert len(g["players"]["daily"]) == 30 and g["players"]["daily"][-1] == ["2026-12-24", 700000, 1235807]
    assert g["players"]["daily"][0][0] == "2026-11-02"      # only the last 30 days go on the public site
    assert g["reviews"] == {"desc": "Very Positive", "percent": 85, "total": 100}
    assert g["genres"] == ["First-person shooter"] and g["modes"] == ["Single-player"] and g["dev"] == ["Valve"]
    assert g["igdb"] == {"cover": "co1", "artwork": "ar1"} and g["card"]["text"] == "82"
    assert ["Steam", "https://store.steampowered.com/app/730/"] in g["links"]
    z = json.loads((out / "data" / "games" / "11.json").read_text())["Q2011"]
    assert z["follows"] == [["Q10", "Counter-Strike 2"]]
    # search: every word's first two letters, aliases kept for matching
    co = json.loads((out / "data" / "search" / "co.json").read_text())
    assert co[0][0] == "Q10" and co[0][7] == "ar1" and "cs2" in co[0][8]
    assert any(e[0] == "Q2011" for e in json.loads((out / "data" / "search" / "ze.json").read_text()))
    assert not (out / "data" / "search" / "th.json").exists()   # "the" is not indexed
    plats = json.loads((out / "data" / "platforms.json").read_text())
    assert plats == [{"name": "Microsoft Windows", "slug": "microsoft-windows", "games": 2}]
    win = json.loads((out / "data" / "platform" / "microsoft-windows.json").read_text())
    assert win["list"][0][0] == "Q10"

def test_build_without_player_data(tmp_path):
    db = tmp_path / "db.jsonl.gz"; write_db(db, [{"id": "Q5", "name": "Solo"}])
    home = S.build(str(db), str(tmp_path / "missing"), str(tmp_path / "out"))
    assert home["mostPlayed"] == [] and home["playersAt"] is None

def test_history_api_setting(tmp_path, monkeypatch):
    db = tmp_path / "db.jsonl.gz"; write_db(db, [{"id": "Q5", "name": "Solo"}])
    monkeypatch.setenv("HISTORY_API", "https://lolas-history.example.workers.dev/")
    home = S.build(str(db), str(tmp_path / "missing"), str(tmp_path / "out"))
    assert home["historyApi"] == "https://lolas-history.example.workers.dev"
    assert "connect-src 'self' https://lolas-history.example.workers.dev" in (tmp_path / "out" / "index.html").read_text()
    monkeypatch.setenv("HISTORY_API", "javascript:alert(1)")
    assert "historyApi" not in S.build(str(db), str(tmp_path / "missing"), str(tmp_path / "out2"))

def test_genres_trending_and_related(tmp_path):
    games = [{"id": f"Q{i}", "name": f"Game {i}", "genres": ["Q1"], "platforms": ["Q1406"], "dev": ["Q193559"],
              "series": [{"id": "Q900"}], "released": {"Q1406": 2000 + i, "Q10677": 2001 + i}} for i in range(1, 61)]
    db = tmp_path / "db.jsonl.gz"; write_db(db, games)
    import gzip as gz
    out = tmp_path / "out"
    S.build(str(db), str(tmp_path / "missing"), str(out))
    gl = json.loads((out / "data" / "genres.json").read_text())
    assert gl[0]["games"] == 60 and (out / "data" / "genre" / (gl[0]["slug"] + ".json")).exists()
    g = json.loads((out / "data" / "games" / "1.json").read_text())["Q1"]
    assert g["releases"] == [["Microsoft Windows", 2001], ["Q10677", 2002]]
    assert len(g["related"]["series"][1]) == 12 and g["related"]["series"][1][0][0] == "Q2"
    assert S.genre("Adventure video game") == "Adventure" and S.genre("Visual novel") == "Visual novel"
