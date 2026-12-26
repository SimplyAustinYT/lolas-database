import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import igdb

def test_scores_and_paging(tmp_path):
    pages = [[{"id": i, "slug": f"g{i}", "aggregated_rating": 80.44, "aggregated_rating_count": 5} for i in range(1, 501)],
             [{"id": 501, "slug": "few", "aggregated_rating": 90, "aggregated_rating_count": 2}]]
    asked = []
    def poster(url, body, hdr):
        asked.append(body); return pages[len(asked) - 1]
    rows = igdb.fetch_all("id", "tok", sleep=lambda s: None, poster=poster)
    assert len(rows) == 501 and "id > 500" in asked[1]
    s = igdb.scores_from(rows)
    assert "few" not in s and s["g1"] == {"by": "IGDB", "score": 80.4, "raw": "80/100 from 5 critics", "reviews": 5, "src": "igdb"}
    with open(tmp_path / "games.jsonl", "w") as fh:
        fh.write(json.dumps({"id": "Q1", "name": "A", "ids": {"igdb": ["g7"]}}) + "\n")
        fh.write(json.dumps({"id": "Q2", "name": "B", "ids": {"igdb": ["few"]}}) + "\n")
    assert igdb.join(str(tmp_path), s) == {"Q1": [s["g7"]]}

def test_no_keys_skips(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("IGDB_CLIENT_ID", raising=False); monkeypatch.delenv("IGDB_CLIENT_SECRET", raising=False)
    igdb.main(str(tmp_path))
    assert "skipped" in capsys.readouterr().out and not (tmp_path / "igdb_scores.json").exists()


def test_art_ids_only():
    import igdb as I
    row = {"slug": "x", "cover": {"id": 1, "image_id": "co1abc"}, "artworks": [{"image_id": "ar9"}], "screenshots": []}
    assert I.art_from(row) == {"cover": "co1abc", "artwork": "ar9"}
    calls = []
    def poster(url, body, hdr):
        calls.append(body)
        return [{"slug": "a", "cover": {"image_id": "c1"}}, {"slug": "zz", "cover": {"image_id": "c9"}}]
    out = I.fetch_art("id", "tok", {"a": "Q1", "b": "Q2"}, sleep=lambda s: None, poster=poster, batch=500)
    assert out == {"Q1": {"cover": "c1"}} and '"a","b"' in calls[0]

def test_facts_from_rows():
    import igdb as I
    assert I.facts_from({"first_release_date": 896486400, "platforms": [{"name": "Nintendo 64"}, {"id": 3}]}) == \
        {"year": 1998, "platforms": ["Nintendo 64"]}
    facts = {}
    I.fetch_art("id", "tok", {"a": "Q1"}, sleep=lambda s: None, facts=facts,
                poster=lambda u, b, h: [{"slug": "a", "first_release_date": 896486400}])
    assert facts == {"Q1": {"year": 1998}}

def test_time_to_beat_in_minutes_with_count():
    import igdb
    assert igdb.ttb_from({"hastily": 36000, "normally": 54000, "completely": 180000, "count": 12}) == \
        {"beat": 600, "complete": 900, "master": 3000, "count": 12}
    assert igdb.ttb_from({"hastily": 5}) == {}

def test_fetch_ttb_maps_igdb_ids_to_our_games():
    import igdb
    rows = [{"game_id": 7, "hastily": 3600, "count": 3}, {"game_id": 9, "normally": 7200}]
    got = igdb.fetch_ttb("c", "t", {7: "Q1"}, sleep=lambda s: None, poster=lambda u, b, h: rows)
    assert got == {"Q1": {"beat": 60, "count": 3}}
