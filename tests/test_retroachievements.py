import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import retroachievements as ra

LOOKUP = {"nes": "nes", "famicom": "nes", "nes famicom": "nes", "mega drive": "megadrive", "genesis": "megadrive"}

def test_titles_and_systems():
    assert ra.clean_title("Legend of Zelda, The: A Link to the Past") == "The Legend of Zelda: A Link to the Past"
    assert ra.clean_title("~Hack~ Super Mario Bros.") == "Super Mario Bros."
    assert ra.console_platforms("NES/Famicom", LOOKUP) == ["nes"]
    assert ra.console_platforms("Mega Drive/Genesis", LOOKUP) == ["megadrive"]

def test_match_only_unique_titles_and_skips_hacks_and_subsets():
    games = [{"id": "Q1", "name": "Super Mario Bros.", "plat": ["nes"]},
             {"id": "Q2", "name": "Sonic the Hedgehog", "plat": ["megadrive"]},
             {"id": "Q3", "name": "Tetris", "plat": ["nes"]}, {"id": "Q4", "name": "Tetris", "plat": ["nes"]}]
    sets = [{"id": 1, "title": "Super Mario Bros.", "console": "NES/Famicom", "ach": 20, "pts": 200, "icon": ""},
            {"id": 2, "title": "~Hack~ Super Mario Bros.", "console": "NES/Famicom", "ach": 5, "pts": 50, "icon": ""},
            {"id": 3, "title": "Sonic the Hedgehog [Subset - Bonus]", "console": "Mega Drive/Genesis", "ach": 9, "pts": 9, "icon": ""},
            {"id": 4, "title": "Sonic the Hedgehog", "console": "Mega Drive/Genesis", "ach": 30, "pts": 400, "icon": ""},
            {"id": 5, "title": "Tetris", "console": "NES/Famicom", "ach": 10, "pts": 100, "icon": ""},
            {"id": 6, "title": "Pong", "console": "Magnavox Odyssey 2", "ach": 3, "pts": 30, "icon": ""}]
    got, unmatched, unknown = ra.match(sets, games, LOOKUP)
    assert {q: s["id"] for q, s in got.items()} == {"Q1": 1, "Q2": 4}
    assert unmatched == 1 and unknown == {"Magnavox Odyssey 2": 1}

def test_no_key_does_nothing(tmp_path, capsys):
    ra.main(str(tmp_path / "none.gz"), api_key="")
    assert "skipped" in capsys.readouterr().out
