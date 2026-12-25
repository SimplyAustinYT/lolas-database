import collections, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "platforms"))
import draft

def plat(name, lb=None, **kw):
    return {"name": name, "launchbox": lb or name, "games": 0, **kw}

def test_family_merges_members_and_lookup_finds_them():
    out = {"msx": plat("Microsoft MSX", wikidata=["Q1"]), "msx2": plat("Microsoft MSX2", wikidata=["Q1", "Q2"]),
           "windows": plat("Windows", wikidata=["Q1406"]), "steam": plat("Steam", lb="Steam")}
    dec = {"families": [{"id": "msx", "name": "Microsoft MSX", "members": ["Microsoft MSX", "Microsoft MSX2"]}],
           "stores": {"Steam": "windows"}, "extra_names": {"msx1": "msx"}}
    rep = collections.defaultdict(list)
    out, look = draft.apply_decisions(out, dec, rep, {"Q1": 10, "Q2": 5, "Q1406": 100})
    assert set(out) == {"msx", "windows"}
    assert out["msx"]["games"] == 15                      # each Wikidata item counted once
    assert [s["name"] for s in out["msx"]["systems"]] == ["Microsoft MSX", "Microsoft MSX2"]
    assert out["windows"]["stores"] == ["Steam"]
    assert look["microsoft msx2"] == "msx" and look["msx"] == "msx" and look["msx1"] == "msx" and look["steam"] == "windows"

def test_own_name_beats_another_platforms_alias():
    out = {"vectrex": plat("GCE Vectrex"), "intv": plat("Mattel Intellivision", aka=["GCE Vectrex"])}
    _, look = draft.apply_decisions(out, {}, collections.defaultdict(list))
    assert look["gce vectrex"] == "vectrex"

def test_keys_drop_a_leading_maker():
    assert "game boy" in draft.keys_of("Nintendo Game Boy")
    assert draft.split_names(["PSX, PSOne, PS"]) == ["PSX", "PSOne", "PS"]

def test_attach_tags_games_with_platform_system_and_store():
    import attach
    plats = {"arcade": {"name": "Arcade", "wikidata": ["Q192851", "Q2981666"],
                        "variants": [{"name": "CP System II", "wikidata": "Q2981666"}]},
             "wii": {"name": "Nintendo Wii", "wikidata": ["Q8079"]}}
    idx = attach.q_index(plats)
    assert attach.tag({"platforms": ["Q2981666"]}, idx) == (["arcade"], ["CP System II"])
    assert attach.tag({"platforms": ["Q2014637"]}, idx, {"Q2014637": ["wii", "WiiWare"]}) == (["wii"], [], ["WiiWare"])

def test_console_game_in_a_cabinet_leaves_arcade_but_arcade_originals_stay():
    import attach
    plats = {"arcade": {"name": "Arcade", "wikidata": ["Q192851", "Q11703697"]},
             "megadrive": {"name": "Sega Genesis", "wikidata": ["Q10676"], "since": 1989}}
    idx = attach.q_index(plats)
    cab = attach.Cabinets({"cabinets": {"Sega Mega Play": {"console": "megadrive", "titles": ["Sonic The Hedgehog"]},
                                        "Sega Mega-Tech": {"console": "megadrive mastersystem", "titles": ["Golden Axe"]}},
                           "arcade_titles": ["Golden Axe"]})
    sonic = {"name": "Sonic the Hedgehog", "platforms": ["Q10676", "Q192851"], "released": {"Q10676": 1991}}
    plat, sysn, shop, sysp, moved, later = attach.tag_all(sonic, idx, {}, cab, plats)
    assert plat == ["megadrive"] and moved == ["Sega Mega Play"] and sysp == {"megadrive": ["Sega Mega Play (arcade cabinet)"]}
    axe = {"name": "Golden Axe", "platforms": ["Q192851", "Q10676"], "released": {"": 1989}}
    assert "arcade" in attach.tag_all(axe, idx, {}, cab, plats)[0]          # MAME has the arcade original
    board = {"name": "Sonic the Hedgehog", "platforms": ["Q11703697", "Q10676"]}
    assert "arcade" in attach.tag_all(board, idx, {}, cab, plats)[0]        # a real arcade board in Wikidata

def test_later_release_by_own_date_or_platform_launch():
    import attach
    plats = {"nes": {"name": "NES", "wikidata": ["Q1"], "since": 1983}, "switch": {"name": "Switch", "wikidata": ["Q2"], "since": 2017},
             "windows": {"name": "Windows", "wikidata": ["Q3"], "since": 1985}}
    idx = attach.q_index(plats)
    g = {"platforms": ["Q1", "Q2", "Q3"], "released": {"Q1": 1985}}
    assert attach.later_releases(g, ["nes", "switch", "windows"], idx, plats) == ["switch"]
