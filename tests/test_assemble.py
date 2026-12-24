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
    assert not os.path.exists(tmp_path / "lolas-db.json.gz")

def test_builds_with_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(assemble, "MIN_GAMES", 1)
    write(tmp_path, [{"id": "Q1", "name": "Punisher, The", "names": ["Punisher, The", "The Punisher"],
                      "platforms": ["Q10677"], "scores": [{"by": "Q9", "score": 80.0, "raw": "8/10"}]}],
          {f"Q{i}": f"E{i}" for i in range(2, 1200)})
    assemble.main(str(tmp_path))
    db = json.load(gzip.open(tmp_path / "lolas-db.json.gz", "rt"))
    assert db["games"][0]["keys"] == ["punisher"]
    assert db["names"]["Q1"] == "Punisher, The"
    assert "Games: **1**" in open(tmp_path / "report.md").read()
