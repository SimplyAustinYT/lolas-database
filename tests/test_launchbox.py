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

def run(tmp_path, xml_games, games, ents=None):
    xml = '<?xml version="1.0" encoding="utf-8"?><LaunchBox>' + xml_games + "</LaunchBox>"
    (tmp_path / "Metadata.xml").write_text(xml, encoding="utf-8")
    with open(tmp_path / "games.jsonl", "w") as fh:
        for g in games: fh.write(json.dumps(g) + "\n")
    json.dump(ents or {}, open(tmp_path / "entities.json", "w"))
    json.dump({"launchbox": {"Windows": ["Q1406"], "Sony Playstation": ["Q10677"]}}, open(tmp_path / "platforms.json", "w"))
    lb.match(str(tmp_path / "Metadata.xml"), str(tmp_path))
    return json.load(open(tmp_path / "lbdb.json")), (tmp_path / "lbdb_report.md").read_text()

def g(lbid, name, plat="Windows", year=None, dev=None):
    return (f"<Game><Name>{name}</Name><DatabaseID>{lbid}</DatabaseID><Platform>{plat}</Platform>"
            + (f"<ReleaseYear>{year}</ReleaseYear>" if year else "") + (f"<Developer>{dev}</Developer>" if dev else "") + "</Game>")

def test_developer_breaks_a_tie(tmp_path):
    games = [{"id": "Q10", "name": "Escape", "platforms": ["Q1406"], "released": {"Q1406": 2020}, "dev": ["Q90"]},
             {"id": "Q11", "name": "Escape", "platforms": ["Q1406"], "released": {"Q1406": 2020}, "dev": ["Q91"]}]
    links, _ = run(tmp_path, g(1, "Escape", year=2020, dev="Blue Fox Games Ltd."), games,
                   {"Q90": "Red Owl Studios", "Q91": "Blue Fox"})
    assert links["1"][0] == "Q11"

def test_same_developer_name_noise_does_not_pick(tmp_path):
    games = [{"id": "Q10", "name": "Escape", "platforms": ["Q1406"], "dev": ["Q90"]},
             {"id": "Q11", "name": "Escape", "platforms": ["Q1406"], "dev": ["Q91"]}]
    links, rep = run(tmp_path, g(1, "Escape", dev="Games Studio Inc"), games, {"Q90": "Owl Games", "Q91": "Fox Games"})
    assert "1" not in links and "several games, could not pick: 1" in rep

def test_roman_numbers_tier(tmp_path):
    games = [{"id": "Q7", "name": "Final Fantasy VII", "platforms": ["Q10677"], "released": {"Q10677": 1997}}]
    links, _ = run(tmp_path, g(1, "Final Fantasy 7", "Sony Playstation", 1997), games)
    assert links["1"][0] == "Q7"

def test_subtitle_needs_exact_year(tmp_path):
    games = [{"id": "Q8", "name": "Metal Gear Solid: Special Missions", "platforms": ["Q10677"], "released": {"Q10677": 1999}}]
    links, _ = run(tmp_path, g(1, "Metal Gear Solid", "Sony Playstation", 1998) + g(2, "Special Missions? no", "Sony Playstation"), games)
    assert "1" not in links      # "main:" key with a different year: no guess

def test_game_with_no_platform_only_if_name_is_unique(tmp_path):
    games = [{"id": "Q20", "name": "Zork Quest Deluxe", "released": {"": 1999}},
             {"id": "Q21", "name": "Ghost", "released": {"": 2001}},
             {"id": "Q22", "name": "Ghost", "platforms": ["Q10677"]}]
    links, _ = run(tmp_path, g(1, "Zork Quest Deluxe", year=1999) + g(2, "Ghost", year=2001), games)
    assert links["1"][0] == "Q20"
    assert "2" not in links

def test_report_gives_reasons(tmp_path):
    games = [{"id": "Q30", "name": "Doom", "platforms": ["Q10677"], "released": {"Q10677": 1995}}]
    _, rep = run(tmp_path, g(1, "Doom", year=1993) + g(2, "Nothing Like It") + g(3, "Doom", "Amstrad GX4000"), games)
    assert "name found, other platform: 1" in rep and "no name found: 1" in rep and "platform not mapped: 1" in rep

def test_port_wikidata_does_not_list(tmp_path):
    games = [{"id": "Q40", "name": "Hollow Knight", "platforms": ["Q1406"], "released": {"Q1406": 2017, "": 2017}},
             {"id": "Q41", "name": "Ghost", "platforms": ["Q1406"], "released": {"Q1406": 2018}}]
    links, rep = run(tmp_path, g(1, "Hollow Knight", "Sony Playstation", 2017) + g(2, "Hollow Knight", "Sony Playstation", 2019)
                     + g(3, "Ghost", "Sony Playstation", 2018), games)
    assert links["1"] == ["Q40", "port"]
    assert "2" not in links and "3" not in links      # wrong year; too short a name

def test_port_year_later_than_first_release(tmp_path):
    games = [{"id": "Q50", "name": "Doom", "platforms": ["Q10677", "Q1406"], "released": {"": 1993}},
             {"id": "Q51", "name": "Rayman", "platforms": ["Q10677"], "released": {"Q10677": 1995}}]
    links, _ = run(tmp_path, g(1, "Doom", "Sony Playstation", 1995) + g(2, "Doom", "Windows", 1990)
                   + g(3, "Rayman", "Sony Playstation", 1999), games)
    assert links["1"][0] == "Q50"
    assert "2" not in links            # before the first release: not this game
    assert "3" not in links            # the platform's own year says 1995


def test_rerelease_links_original():
    import launchbox as L
    from matcher import Index
    from names import keys
    games = [{"id": "Q1", "name": "Rolling Thunder", "platforms": ["QARC"], "released": {"QARC": 1986},
              "keys": keys("Rolling Thunder")},
             {"id": "Q2", "name": "Galaga", "platforms": ["QARC"], "released": {"QARC": 1981}, "keys": keys("Galaga")},
             {"id": "Q3", "name": "Galaga", "platforms": ["QNES"], "released": {"QNES": 1985}, "keys": keys("Galaga")}]
    idx = Index(games, {"Arcade": ["QARC"]})
    assert L.rerelease(idx, "Arcade Archives ROLLING THUNDER", 2022) == "Q1"
    assert L.rerelease(idx, "Arcade Archives: Galaga", 2023) is None        # two games called Galaga
    assert L.rerelease(idx, "Rolling Thunder", 2022) is None                # no re-release prefix
    assert L.rerelease(idx, "ACA NEOGEO Rolling Thunder", 1980) is None     # earlier than the original

def test_igdb_platforms_count_for_links(tmp_path):
    # Wikidata lists only Windows; IGDB says it was on PlayStation too, so the PlayStation entry links by name
    games = [{"id": "Q60", "name": "Oddworld: Abe's Oddysee", "platforms": ["Q1406"], "released": {"": 1997}}]
    json.dump({"Q60": {"platforms": ["PC (Microsoft Windows)", "PlayStation"]}}, open(tmp_path / "igdb_facts.json", "w"))
    links, _ = run(tmp_path, g(1, "Oddworld: Abe's Oddysee", "Sony Playstation", 1997), games)
    assert links["1"] == ["Q60", "name"]
