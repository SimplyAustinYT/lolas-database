import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import launchbox as lb

XML = """<?xml version="1.0" encoding="utf-8"?><LaunchBox>
<Platform><Name>Sony Playstation</Name></Platform>
<Game><Name>Castlevania: Symphony of the Night</Name><DatabaseID>100</DatabaseID><Platform>Sony Playstation</Platform>
 <ReleaseYear>1997</ReleaseYear><WikipediaURL>https://en.wikipedia.org/wiki/Castlevania:_Symphony_of_the_Night</WikipediaURL></Game>
<Game><Name>Punisher, The</Name><DatabaseID>101</DatabaseID><Platform>Sony Playstation</Platform><ReleaseYear>1996</ReleaseYear></Game>
<Game><Name>Akumajou Dracula X Gekka</Name><DatabaseID>102</DatabaseID><Platform>Sony Playstation</Platform><ReleaseYear>1997</ReleaseYear></Game>
<GameAlternateName><AlternateName>Twin Game</AlternateName><DatabaseID>102</DatabaseID></GameAlternateName>
<Game><Name>Twin Game</Name><DatabaseID>103</DatabaseID><Platform>Sony Playstation</Platform></Game>
<Game><Name>Wrong Platform</Name><DatabaseID>104</DatabaseID><Platform>Sega Saturn</Platform></Game>
</LaunchBox>"""

GAMES = [
    {"id": "Q1", "name": "Castlevania: Symphony of the Night", "wiki": "Castlevania: Symphony of the Night", "platforms": ["Q10677"]},
    {"id": "Q2", "name": "The Punisher", "names": ["The Punisher"], "platforms": ["Q10677"], "released": {"Q10677": 1996}},
    {"id": "Q3", "name": "Punisher", "names": ["The Punisher"], "platforms": ["Q10677"], "released": {"Q10677": 2005}},
    {"id": "Q4", "name": "Twin Game", "platforms": ["Q10677"]}, {"id": "Q5", "name": "Twin Game", "platforms": ["Q10677"]},
    {"id": "Q6", "name": "Wrong Platform", "platforms": ["Q10677"]},
]

def test_match(tmp_path):
    (tmp_path / "Metadata.xml").write_text(XML, encoding="utf-8")
    with open(tmp_path / "games.jsonl", "w") as fh:
        for g in GAMES: fh.write(json.dumps(g) + "\n")
    json.dump({"launchbox": {"Sony Playstation": ["Q10677"], "Sega Saturn": ["Q200912"]}}, open(tmp_path / "platforms.json", "w"))
    lb.match(str(tmp_path / "Metadata.xml"), str(tmp_path))
    links = json.load(open(tmp_path / "lbdb.json"))
    assert links["100"] == ["Q1", "wiki"]
    assert links["101"] == ["Q2", "name"]       # year picks the 1996 game, not the 2005 one
    assert "102" not in links                   # alternate name is ambiguous (two Twin Games)
    assert "103" not in links                   # two games, no year -> no guess
    assert "104" not in links                   # platform does not match
    text = (tmp_path / "lbdb.json").read_text()
    assert "Castlevania" not in text and "Punisher" not in text   # no LaunchBox text stored

def test_platform_list(tmp_path):
    (tmp_path / "Metadata.xml").write_text(XML, encoding="utf-8")
    lb.platforms(str(tmp_path / "Metadata.xml"), str(tmp_path / "p.txt"))
    assert (tmp_path / "p.txt").read_text().strip() == "Sony Playstation"
