import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import compat

def test_azahar():
    doc = [{"title": "Pokémon X", "compatibility": 1, "releases": [{"id": "0004000000055d00"}]},
           {"title": "Untested", "compatibility": 99, "releases": [{"id": "1"}]}]
    assert compat.azahar_statuses(doc) == {"0004000000055D00": ("Pokémon X", "Great")}

def test_xemu():
    doc = [{"name": "Halo: Combat Evolved", "url": "/titles/4d530004#Halo", "status": "Perfect"},
           {"name": "Nobody", "url": "/titles/00000000#x", "status": "Unknown"}]
    assert compat.xemu_statuses(doc) == {"4D530004": ("Halo: Combat Evolved", "Perfect")}
    assert compat.RANK["Great"] > compat.RANK["Okay"] > compat.RANK["Bad"]
