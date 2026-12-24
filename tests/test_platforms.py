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
