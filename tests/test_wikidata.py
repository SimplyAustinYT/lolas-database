import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import wikidata as wd

def item(q): return {"snaktype": "value", "datavalue": {"type": "wikibase-entityid", "value": {"entity-type": "item", "id": q}}}
def s(v): return {"snaktype": "value", "datavalue": {"type": "string", "value": v}}
def t(y, prec=11): return {"snaktype": "value", "datavalue": {"type": "time", "value": {"time": f"+{y}-03-20T00:00:00Z", "precision": prec}}}
def claim(main, quals=None, rank="normal"): return {"mainsnak": main, "qualifiers": quals or {}, "rank": rank}

ENT = {
    "id": "Q1", "labels": {"en": {"value": "Castlevania: Symphony of the Night"}, "ja": {"value": "悪魔城ドラキュラX 月下の夜想曲"}},
    "aliases": {"en": [{"value": "SotN"}]},
    "sitelinks": {"enwiki": {"title": "Castlevania: Symphony of the Night"}},
    "claims": {
        "P400": [claim(item("Q10677")), claim(item("Q200912"))],
        "P577": [claim(t(1997), {"P400": [item("Q10677")]}), claim(t(1998), {"P400": [item("Q200912")]}), claim(t(1820))],
        "P178": [claim(item("Q45700"))],
        "P179": [claim(item("Q116436"), {"P1545": [s("13")]})],
        "P444": [claim(s("93/100"), {"P447": [item("Q150248")], "P400": [item("Q10677")]}),
                 claim(s("9/10"), {"P447": [item("Q98")]}),
                 claim(s("A-"), {"P447": [item("Q99")]}),
                 claim(s("150/100"), {"P447": [item("Q97")]}),
                 claim(s("88/100"))],
        "P166": [claim(item("Q500"), {"P585": [t(1997, 9)]})],
        "P1733": [claim(s("2221460"))],
        "P136": [claim(item("Q1"), rank="deprecated")],
    }}

def test_parse_full_record():
    r = wd.parse_game(ENT)
    assert r["name"] == "Castlevania: Symphony of the Night"
    assert "SotN" in r["names"] and "悪魔城ドラキュラX 月下の夜想曲" in r["names"]
    assert r["wiki"] == "Castlevania: Symphony of the Night"
    assert r["platforms"] == ["Q10677", "Q200912"]
    assert r["released"] == {"Q10677": 1997, "Q200912": 1998}      # 1820 rejected
    assert r["series"] == [{"id": "Q116436", "n": "13"}]
    assert r["ids"] == {"steam": ["2221460"]}
    assert r["awards"] == [{"id": "Q500", "year": 1997}]
    assert "genres" not in r                                       # deprecated claim ignored

def test_scores_validated():
    r = wd.parse_game(ENT)
    assert r["scores"] == [{"by": "Q150248", "score": 93.0, "raw": "93/100", "platform": "Q10677"},
                           {"by": "Q98", "score": 90.0, "raw": "9/10"}]   # letter grade, >100, no outlet dropped

def test_score_formats():
    assert wd.score_to_100("8.5/10") == 85.0
    assert wd.score_to_100("4/5") == 80.0
    assert wd.score_to_100("36/40") == 90.0       # Famitsu
    assert wd.score_to_100("93%") == 93.0
    assert wd.score_to_100("7,5/10") == 75.0
    assert wd.score_to_100("11/10") is None and wd.score_to_100("3/7") is None and wd.score_to_100("") is None

def test_missing_or_unnamed_skipped():
    assert wd.parse_game({"id": "Q2", "missing": ""}) is None
    assert wd.parse_game({"id": "Q3", "labels": {}, "claims": {}}) is None

def test_referenced_collects_everything():
    refs = wd.referenced(wd.parse_game(ENT))
    assert {"Q10677", "Q200912", "Q45700", "Q116436", "Q150248", "Q98", "Q500"} <= refs

def test_mul_label_used_when_no_english():
    e = {"id": "Q19610114", "labels": {"mul": {"value": "Nintendo Switch"}, "ko": {"value": "닌텐도 스위치"}}, "claims": {}}
    assert wd.parse_game(e)["name"] == "Nintendo Switch"
    assert wd.pick_label({"ko": {"value": "x"}}) == "x" and wd.pick_label({}) is None

def test_scores_one_per_outlet_platform_method_and_junk_dropped():
    e = {"id": "Q9", "labels": {"en": {"value": "G"}}, "claims": {"P444": [
        claim(s("80/100"), {"P447": [item("Q21039459")], "P459": [item("Q_avg")]}),
        claim(s("90%"), {"P447": [item("Q21039459")], "P459": [item("Q_pct")]}),
        claim(s("70/100"), {"P447": [item("Q21039459")], "P459": [item("Q_avg")]}, rank="preferred"),
        claim(s("0/100"), {"P447": [item("Q150248")]}),
        claim(s("0,042%"), {"P447": [item("Q2")]})]}}
    sc = wd.parse_game(e)["scores"]
    assert sorted((x["score"], x.get("method")) for x in sc) == [(70.0, "Q_avg"), (90.0, "Q_pct")]

def test_maxlag_waits_and_retries(monkeypatch):
    answers = [{"error": {"code": "maxlag", "lag": 12}}, {"error": {"code": "maxlag", "lag": 3}}, {"entities": {"Q1": {}}}]
    monkeypatch.setattr(wd, "http", lambda url: answers.pop(0))
    waits = []
    assert wd.entities(["Q1"], sleep=waits.append) == {"Q1": {}}
    assert len(waits) == 2 and waits[0] >= 12

def test_other_errors_still_raise(monkeypatch):
    monkeypatch.setattr(wd, "http", lambda url: {"error": {"code": "no-such-entity"}})
    import pytest
    with pytest.raises(RuntimeError):
        wd.entities(["Q1"], sleep=lambda s: None)

def test_full_dates_only_at_day_precision():
    r = wd.parse_game(ENT)
    assert r["dates"] == {"Q10677": "1997-03-20", "Q200912": "1998-03-20"}
    ent = {"id": "Q2", "labels": {"en": {"value": "X"}}, "claims": {"P577": [claim(t(2001, 9))]}}
    assert "dates" not in wd.parse_game(ent)          # year-only: no date
