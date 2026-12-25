import gzip, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import assemble

def write(tmp, games, ents):
    with open(tmp / "games.jsonl", "w") as fh:
        for g in games: fh.write(json.dumps(g) + "\n")
    json.dump(ents, open(tmp / "entities.json", "w"))

def test_refuses_small_build(tmp_path):
    write(tmp_path, [{"id": "Q1", "name": "A", "names": ["A"]}], {"Q2": "X"})
    try:
        assemble.main(str(tmp_path)); assert False, "should have stopped"
    except SystemExit:
        pass
    assert not os.path.exists(tmp_path / "lolas-db.jsonl.gz")

def test_builds_with_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(assemble, "MIN_GAMES", 1)
    write(tmp_path, [{"id": "Q1", "name": "Punisher, The", "names": ["Punisher, The", "The Punisher"],
                      "platforms": ["Q10677"], "scores": [{"by": "Q9", "score": 80.0, "raw": "8/10"}]}],
          {f"Q{i}": f"E{i}" for i in range(2, 1200)})
    assemble.main(str(tmp_path))
    db = assemble.read_db(str(tmp_path / "lolas-db.jsonl.gz"))
    assert db["games"][0]["keys"] == ["punisher"]
    assert "Q1" not in db["names"]                          # games carry their own names
    assert "Games: **1**" in open(tmp_path / "report.md").read()

def test_optional_stages_joined(tmp_path, monkeypatch):
    monkeypatch.setattr(assemble, "MIN_GAMES", 1)
    write(tmp_path, [{"id": "Q1", "name": "Game", "names": ["Game"], "platforms": ["Q10677"]}],
          {f"Q{i}": f"E{i}" for i in range(2, 1200)})
    json.dump({"100": ["Q1", "wiki"], "101": ["Q999", "name"]}, open(tmp_path / "lbdb.json", "w"))
    json.dump({"serials": {"SLUS-1": "Q1"}, "crcs": {"AAAAAAAA": "Q1"}, "names": {"Q1": ["Game (USA)"]}}, open(tmp_path / "dumps.json", "w"))
    json.dump({"Q1": {"pcsx2": "Perfect"}}, open(tmp_path / "compat.json", "w"))
    json.dump({"launchbox": {"Sony Playstation": ["Q10677"]}}, open(tmp_path / "platforms.json", "w"))
    (tmp_path / "broken.json").write_text("{")
    assemble.main(str(tmp_path))
    db = assemble.read_db(str(tmp_path / "lolas-db.jsonl.gz"))
    assert db["launchbox"] == {"100": "Q1"}                # link to a missing game dropped
    assert db["serials"] == {"SLUS-1": "Q1"} and db["games"][0]["compat"] == {"pcsx2": "Perfect"}
    assert db["games"][0]["dumpNames"] == ["Game (USA)"] and "libretro-database" in db["sources"]

def test_one_game_per_line(tmp_path, monkeypatch):
    import gzip, json as _j
    test_builds_with_keys(tmp_path, monkeypatch)
    lines = gzip.open(tmp_path / "lolas-db.jsonl.gz", "rt", encoding="utf-8").read().splitlines()
    head = _j.loads(lines[0])
    assert head["format"] == 1 and head["games"] == len(lines) - 1 and "compatPlatforms" in head
    assert all("id" in _j.loads(l) for l in lines[1:])

def test_extra_scores_merge(tmp_path, monkeypatch):
    monkeypatch.setattr(assemble, "MIN_GAMES", 1)
    write(tmp_path, [{"id": "Q1", "name": "Game", "names": ["Game"], "platforms": ["Q10680"],
                      "scores": [{"by": "Q150248", "score": 85.0, "raw": "85/100", "platform": "Q10680"}]}],
          {f"Q{i}": f"E{i}" for i in range(2, 1200)})
    json.dump({"Q1": [{"by": "Q150248", "score": 84, "raw": "84/100", "platform": "Q10680", "src": "wikipedia"},
                      {"by": "Q3100484", "score": 86.5, "raw": "86.5%", "platform": "Q10680", "src": "wikipedia"}]},
              open(tmp_path / "wikipedia_scores.json", "w"))
    json.dump({"Q1": [{"by": "Q337535", "score": 91, "raw": "91% of 2,000", "method": "users", "src": "steam"}]},
              open(tmp_path / "steam_store.json", "w"))
    assemble.main(str(tmp_path))
    sc = assemble.read_db(str(tmp_path / "lolas-db.jsonl.gz"))["games"][0]["scores"]
    assert [(s["by"], s["score"]) for s in sc] == [("Q150248", 85.0), ("Q3100484", 86.5), ("Q337535", 91)]

def test_steam_only_games_added(tmp_path, monkeypatch):
    monkeypatch.setattr(assemble, "MIN_GAMES", 1)
    write(tmp_path, [{"id": "Q1", "name": "Game", "names": ["Game"], "ids": {"steam": ["10"]}}],
          {f"Q{i}": f"E{i}" for i in range(2, 1200)})
    json.dump([{"id": "steam:10", "name": "Game", "names": ["Game"], "ids": {"steam": ["10"]}},
               {"id": "steam:40", "name": "New Game", "names": ["New Game"], "ids": {"steam": ["40"]}, "released": {"": 2026}}],
              open(tmp_path / "steam_only.json", "w"))
    assemble.main(str(tmp_path))
    db = assemble.read_db(str(tmp_path / "lolas-db.jsonl.gz"))
    assert [g["id"] for g in db["games"]] == ["Q1", "steam:40"]   # a Wikidata game keeps its Steam ID
    assert db["games"][1]["keys"][0] == "new game" and "steam-only" in db["sources"]

def test_igdb_facts_only_fill_gaps(tmp_path, monkeypatch):
    monkeypatch.setattr(assemble, "MIN_GAMES", 1)
    write(tmp_path, [{"id": "Q1", "name": "A", "names": ["A"]},
                     {"id": "Q2", "name": "B", "names": ["B"], "platforms": ["Q10677"], "released": {"": 1999}}],
          {f"Q{i}": f"E{i}" for i in range(3, 1200)})
    json.dump({"Q1": {"year": 1998, "platforms": ["Nintendo 64", "Some Odd System", "Nintendo 64"]},
               "Q2": {"year": 2005, "platforms": ["PC (Microsoft Windows)"]}}, open(tmp_path / "igdb_facts.json", "w"))
    assemble.main(str(tmp_path))
    g = {x["id"]: x for x in assemble.read_db(str(tmp_path / "lolas-db.jsonl.gz"))["games"]}
    assert g["Q1"]["released"] == {"": 1998} and g["Q1"]["platforms"] == ["Q184839"]
    assert g["Q2"]["released"] == {"": 1999} and g["Q2"]["platforms"] == ["Q10677", "Q1406"]   # Wikidata kept, IGDB platform added
