import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import assemble

def test_store_codes():
    games = [{"id": "Q1", "ids": {"nintendo_gameid": ["gale01"], "psstore_na": ["UP9000-CUSA00552_00-THELASTOFUS00000"]}},
             {"id": "Q2", "ids": {"switch_titleid": ["0100000000010000"], "nintendo_gameid": ["BAD"]}},
             {"id": "Q3", "ids": {"psstore_na": ["UP9000-CUSA00552_00-OTHER"]}}]     # same code, other game: dropped
    assert assemble.store_codes(games) == {"GALE01": "Q1", "0100000000010000": "Q2"}

def test_playstation_code_inside_store_id():
    assert assemble.store_codes([{"id": "Q9", "ids": {"psstore_na": ["UP9000-CUSA00552_00-THELASTOFUS00000"]}}]) == {"CUSA-00552": "Q9"}
