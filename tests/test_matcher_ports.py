import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from matcher import Index

def idx(released):
    g = {"id": "Q1", "name": "Easy Red Two", "keys": ["easy red two"], "platforms": ["Q1406"], "released": released}
    return Index([g], {"Nintendo Switch": ["Qswitch"], "Commodore 64": ["Qc64"]}), g

def test_modern_port_accepted():
    i, g = idx({"": 2020})
    assert i.other_platform({"Q1": (g, "easy red two")}, 2022, "", "Nintendo Switch") == "Q1"

def test_old_game_or_old_platform_or_late_port_refused():
    i, g = idx({"": 2005})
    assert i.other_platform({"Q1": (g, "easy red two")}, 2007, "", "Nintendo Switch") is None
    i, g = idx({"": 2020})
    assert i.other_platform({"Q1": (g, "easy red two")}, 2021, "", "Commodore 64") is None
    assert i.other_platform({"Q1": (g, "easy red two")}, 2025, "", "Nintendo Switch") is None
    assert i.other_platform({"Q1": (g, "easy red two")}, 2019, "", "Nintendo Switch") is None
