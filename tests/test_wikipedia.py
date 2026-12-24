import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import wikipedia as w

NAMES = {"Q10677": "PlayStation", "Q10680": "PlayStation 2", "Q48263": "Xbox 360", "Q1406": "Microsoft Windows",
         "Q132020": "Xbox", "Q184198": "Dreamcast"}

TEXT = """'''Game''' is a game.{{Infobox video game|title=Game}}
==Reception==
{{Video game reviews
| MC = PS2: 85/100<ref name="mc">{{cite web|url=x|title=y}}</ref><br />XBOX: 80/100<ref>z</ref>
| GR = PS2: 86.50%<ref>{{cite web|title=a|url=b}}</ref><br>Xbox: 81.20%
| IGN = 9/10
| rev1 = [[Edge (magazine)|Edge]] | rev1Score = 8/10
}}
More text {{Video game reviews|MC=50/100}}"""

def test_box_and_params():
    body = w.review_box(TEXT)
    assert body.startswith("Video game reviews") and "More text" not in body
    p = w.params(body)
    assert p["ign"] == "9/10" and "PS2" in p["mc"] and p["rev1"].startswith("[[Edge")

def test_scores_per_platform():
    s = w.parse_scores(TEXT, ["Q10680", "Q132020"], NAMES)
    got = {(x["by"], x.get("platform"), x["score"]) for x in s}
    assert got == {("Q150248", "Q10680", 85), ("Q150248", "Q132020", 80), ("Q3100484", "Q10680", 86.5), ("Q3100484", "Q132020", 81.2)}

def test_playstation_does_not_claim_ps2():
    assert w.platform_for("ps", ["Q10680", "Q10677"], NAMES) == "Q10677"
    assert w.platform_for("ps2", ["Q10677"], NAMES) is None     # not a platform the game is on
    assert w.platform_for("x360", ["Q132020", "Q48263"], NAMES) == "Q48263"
    assert w.platform_for("xbox", ["Q132020", "Q48263"], NAMES) == "Q132020"

def test_single_score_and_junk():
    s = w.parse_scores("{{VG Reviews|MC=92/100<ref>x</ref>|GR=0%|na=yes}}", ["Q184198"], NAMES)
    assert s == [{"by": "Q150248", "score": 92, "raw": "92/100", "src": "wikipedia"}]
    assert w.parse_scores("no box here", [], NAMES) == []
    assert w.parse_scores("{{Video game reviews|MC=N/A|GR=TBA}}", [], NAMES) == []

def test_per_field_platform_names():
    s = w.parse_scores("{{Video game multiple console reviews|MC_PS3=77/100|MC_X360=79/100}}", ["Q48263"], {"Q48263": "Xbox 360"})
    assert {(x.get("platform"), x["score"]) for x in s} == {(None, 77), ("Q48263", 79)}


def test_wikitexts_follows_continue():
    import wikipedia as W
    calls = []
    def fake(url):
        calls.append(url)
        if "rvcontinue" not in url:
            return {"continue": {"rvcontinue": "123|456", "continue": "||"},
                    "query": {"redirects": [{"from": "B", "to": "B (game)"}],
                              "pages": [{"title": "A", "revisions": [{"slots": {"main": {"content": "text A"}}}]},
                                        {"title": "B (game)"}]}}
        return {"query": {"pages": [{"title": "A"},
                                    {"title": "B (game)", "revisions": [{"slots": {"main": {"content": "text B"}}}]}]}}
    out = W.wikitexts(["A", "B"], fetch=fake)
    assert out == {"A": "text A", "B": "text B"} and len(calls) == 2
