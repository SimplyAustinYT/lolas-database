import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import platforms

def test_resolve_with_aliases():
    wd = {"Q10680": ("PlayStation 2", 3000), "Q10676": ("Mega Drive", 1000),
          "Q1": ("PlayStation 2 Slim", 2), "Q192851": ("arcade video game machine", 2000)}
    al = platforms.load_aliases()
    m, un = platforms.resolve(["Sony Playstation 2", "Sega Genesis", "Arcade", "Made Up Box"], wd, al)
    assert m["Sony Playstation 2"] == ["Q10680"]
    assert m["Sega Genesis"] == ["Q10676"]
    assert m["Arcade"] == ["Q192851"]
    assert un == ["Made Up Box"]

def test_aliases_file_is_valid():
    al = platforms.load_aliases()
    assert len(al) > 80 and all(isinstance(v, list) and v for v in al.values())

def test_maker_dropped_from_name():
    from platforms import resolve, short_names
    assert short_names("Fairchild Channel F")[0] == "Channel F"
    assert short_names("Apple II") == []           # "II" alone is too short to trust
    m, un = resolve(["Fairchild Channel F", "Casio Loopy"], {"Q1": ("Channel F", 40), "Q2": ("Loopy", 2)}, {})
    assert m["Fairchild Channel F"] == ["Q1"] and "Casio Loopy" in un   # 2 games: too few without an alias

def test_wikidata_labels_with_slash_and_series():
    from platforms import resolve
    m, un = resolve(["Sega Genesis", "NEC PC-9801"], {"Q1": ("Sega Genesis/Mega Drive", 900), "Q2": ("NEC PC-9800 series", 200)},
                    {"NEC PC-9801": ["PC-9800"]})
    assert m == {"Sega Genesis": ["Q1"], "NEC PC-9801": ["Q2"]}

def test_arcade_boards_join_arcade():
    from platforms import add_arcade
    m = add_arcade({"Arcade": ["Q192851"], "Sony Playstation": ["Q10677"]}, {"Q1", "Q2", "Q3"}, {"Q1": 50, "Q2": 3, "Q192851": 2000})
    assert m["Arcade"] == ["Q192851", "Q1", "Q2"]           # Q3 has no games
    assert m["Sony Playstation"] == ["Q10677"]


def test_board_named_platform_gets_board_and_arcade():
    P = platforms
    mapping = {"Arcade": ["Q192851", "Q1369174"]}
    boards = {"Q1188468": "Sega Model 2", "Q1369174": "Sega NAOMI", "Q99": ""}
    out = P.add_board_platforms(mapping, ["Sega Model 2", "Casio Loopy"], boards, {})
    assert out["Sega Model 2"] == ["Q1188468", "Q192851", "Q1369174"]
    assert "Casio Loopy" not in out


def test_full_label_beats_shortened_label():
    wd = {"Q172742": ("Nintendo Entertainment System", 50), "Q183259": ("Super Nintendo Entertainment System", 90)}
    out, _ = platforms.resolve(["Nintendo Entertainment System"], wd, {})
    assert out["Nintendo Entertainment System"] == ["Q172742"]

def test_short_name_another_platform_owns_does_not_place():
    from platforms import resolve
    m, un = resolve(["Atari Lynx", "Camputers Lynx"], {"Q753657": ("Atari Lynx", 72)}, {"Atari Lynx": ["Lynx"]})
    assert m == {"Atari Lynx": ["Q753657"]} and un == ["Camputers Lynx"]

def test_alias_that_shortens_to_another_platform_does_not_place():
    from platforms import resolve
    m, un = resolve(["Atari Lynx", "Camputers Lynx"], {"Q753657": ("Atari Lynx", 72)},
                    {"Atari Lynx": ["Lynx"], "Camputers Lynx": ["Lynx (computer)"]})
    assert m == {"Atari Lynx": ["Q753657"]} and un == ["Camputers Lynx"]

def test_arcade_board_without_a_wikidata_item_gets_the_arcade_set():
    from platforms import add_board_platforms
    m = add_board_platforms({"Arcade": ["Q192851"]}, ["Sega Model 2", "MUGEN"], {}, {})
    assert m == {"Arcade": ["Q192851"], "Sega Model 2": ["Q192851"]}
