import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from matcher import Matcher
from names import keys

def G(q, name, plats=("Q10677",), year=None, **kw):
    ks = []
    for n in [name] + kw.get("names", []):
        for k in keys(n):
            if k not in ks: ks.append(k)
    g = {"id": q, "name": name, "names": kw.pop("names", []), "platforms": list(plats), "keys": ks, **kw}
    if year: g["released"] = {plats[0] if plats else "": year}
    return g

DB = {"platforms": {"Sony Playstation": ["Q10677"], "Windows": ["Q1406"]},
      "names": {"Q90": "Owl Games", "Q91": "Fox"},
      "launchbox": {"555": "Q1"}, "serials": {"SLUS-00067": "Q1"}, "crcs": {"DEADBEEF": "Q2"},
      "games": [G("Q1", "Castlevania: Symphony of the Night", year=1997, wiki="Castlevania: Symphony of the Night",
                  dumpNames=["Castlevania - Symphony of the Night (USA)"]),
                G("Q2", "Final Fantasy VII", year=1997),
                G("Q3", "Escape", ("Q1406",), 2020, dev=["Q90"], ids={"steam": ["111"]}),
                G("Q4", "Escape", ("Q1406",), 2020, dev=["Q91"], ids={"steam": ["222"]}),
                G("Q5", "Street Fighter Alpha 3", year=1998)]}
M = Matcher(DB)

def test_order_of_strong_ids():
    assert M.match({"launchbox_id": 555, "title": "Final Fantasy VII", "platform": "Sony Playstation"}) == ("Q1", "launchbox")
    assert M.match({"file": r"C:\roms\psx\SLUS-00067.chd"}) == ("Q1", "serial")
    assert M.match({"crc": "deadbeef"}) == ("Q2", "crc")
    assert M.match({"steam": "222", "title": "Escape", "platform": "Windows"}) == ("Q4", "steam")
    assert M.match({"file": "steam://rungameid/111"}) == ("Q3", "steam")

def test_rom_file_names():
    assert M.match({"file": "Castlevania - Symphony of the Night (USA).chd", "platform": "Sony Playstation"})[0] == "Q1"
    assert M.match({"file": "Final Fantasy VII (Europe) (Disc 1).chd", "platform": "Sony Playstation"})[0] == "Q2"
    assert M.match({"file": "Punisher, The (USA).zip", "platform": "Sony Playstation"})[0] is None

def test_clash_settled_by_developer_or_not_at_all():
    assert M.match({"title": "Escape", "platform": "Windows", "year": 2020, "developer": "Fox Software"})[0] == "Q4"
    q, why = M.match({"title": "Escape", "platform": "Windows", "year": 2020})
    assert q is None and why == "several games, could not pick"

def test_fuzzy_needs_numbers_to_agree():
    assert M.match({"title": "Street Fighter Alpha 3 Upper", "platform": "Sony Playstation", "year": 1998}) == ("Q5", "fuzzy")
    assert M.match({"title": "Street Fighter Alpha 2", "platform": "Sony Playstation"})[0] is None
    assert M.match({"title": "Streetfighter Alpha 3", "platform": "Sony Playstation"})[0] == "Q5"

def test_wrong_platform_is_no_match():
    assert M.match({"title": "Final Fantasy VII", "platform": "Windows"}) == (None, "name found, other platform")

def test_developer_settles_year_and_port_gaps():
    db = {"platforms": {"Windows": ["Q1406"], "Nintendo Switch": ["Q19610114"]}, "names": {"Q90": "Owl Games", "Q91": "Fox"},
          "games": [G("Q7", "Grim Fandango Remastered", ("Q1406",), 1998, dev=["Q90"]),
                    G("Q8", "Ancient Owl Quest", ("Q1406",), 2001, dev=["Q90"])]}
    m = Matcher(db)
    # a re-release year: no link on name and year alone, a link when the developer matches
    assert m.match({"title": "Grim Fandango Remastered", "platform": "Windows", "year": 2015})[0] is None
    assert m.match({"title": "Grim Fandango Remastered", "platform": "Windows", "year": 2015, "developer": "Owl Games"})[0] == "Q7"
    assert m.match({"title": "Grim Fandango Remastered", "platform": "Windows", "year": 2015, "developer": "Fox"})[0] is None
    # a port Wikidata does not list, with a different year: the developer settles it
    assert m.match({"title": "Ancient Owl Quest", "platform": "Nintendo Switch", "year": 2019})[0] is None
    assert m.match({"title": "Ancient Owl Quest", "platform": "Nintendo Switch", "year": 2019, "publisher": "Owl Games Ltd"})[0] in (None, "Q8")
    assert m.match({"title": "Ancient Owl Quest", "platform": "Nintendo Switch", "year": 2019, "developer": "Owl Games"})[0] == "Q8"
