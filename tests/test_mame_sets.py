import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import mame_sets

def test_scan(tmp_path):
    (tmp_path / "capcom.cpp").write_text(
        'GAME( 1991, sf2,   0,   cps1, sf2, cps_state, empty_init, ROT0, "Capcom", "Street Fighter II: The World Warrior (World 910522)", MACHINE_SUPPORTS_SAVE )\n'
        'GAME( 1991, sf2ua, sf2, cps1, sf2, cps_state, empty_init, ROT0, "Capcom", "Street Fighter II: The World Warrior (USA 910206)", MACHINE_SUPPORTS_SAVE )\n'
        'GAME( 1990, neogeo, 0, mvs, neogeo, ng, init, ROT0, "SNK", "Neo-Geo", MACHINE_IS_BIOS_ROOT )\n'
        'GAME( 1996, mslug, neogeo, mvs, neogeo, ng, init, ROT0, "Nazca", "Metal Slug - Super Vehicle-001", MACHINE_SUPPORTS_SAVE )\n')
    s = mame_sets.scan(str(tmp_path))
    assert s["sf2ua"][0] == "sf2" and "neogeo" not in s and s["mslug"][0] == ""   # BIOS "parent" dropped

def test_match():
    sets = {"sf2": ["", "Street Fighter II: The World Warrior (World)", 1991], "sf2ua": ["sf2", "x", 1991],
            "mslug": ["", "Metal Slug - Super Vehicle-001", 1996], "galaga": ["", "Galaga (rev. B)", 1981],
            "dday": ["", "D-Day (Olympia)", 1982], "tmnt": ["", "Teenage Mutant Ninja Turtles (World)", 1989]}
    games = [{"id": "Q1", "name": "Street Fighter II: The World Warrior", "plat": ["arcade"], "released": {"": 1991}},
             {"id": "Q2", "name": "Metal Slug", "plat": ["neogeo"], "released": {"": 1996}},
             {"id": "Q3", "name": "Galaga", "plat": ["nes"], "released": {"": 1981}},          # arcade not on Wikidata, exact year
             {"id": "Q4", "name": "D-Day", "plat": ["arcade"], "released": {"": 1984}},       # different game, year too far
             {"id": "Q5", "name": "Teenage Mutant Ninja Turtles", "plat": ["arcade"], "released": {"": 1989}},
             {"id": "Q6", "name": "Teenage Mutant Ninja Turtles", "plat": ["arcade"], "released": {"": 2017}}]
    main, allsets, _ = mame_sets.match(sets, games)
    assert main == {"sf2": "Q1", "mslug": "Q2", "galaga": "Q3", "tmnt": "Q5"}
    assert allsets["sf2ua"] == "Q1"
