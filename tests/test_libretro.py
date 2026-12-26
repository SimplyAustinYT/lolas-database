import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import libretro

DAT = '''clrmamepro (
\tname "Sony - PlayStation"
\tversion "20260101"
)

game (
\tname "Castlevania - Symphony of the Night (USA)"
\tdescription "Castlevania - Symphony of the Night (USA)"
\tserial "SLUS-00067"
\trom ( name "Castlevania - Symphony of the Night (USA) (Track 1).bin" size 1234 crc 1A2B3C4D md5 00 sha1 00 )
)

game (
\tname "Twin (USA)"
\trom ( name "Twin (USA).bin" size 1 crc DEADBEEF )
)
'''

def test_parse_dat():
    games = libretro.parse_dat(DAT)
    assert len(games) == 2
    assert games[0]["name"] == ["Castlevania - Symphony of the Night (USA)"]
    assert games[0]["serial"] == ["SLUS-00067"]
    assert games[0]["rom"][0]["crc"] == ["1A2B3C4D"]

def test_system_names():
    assert libretro.system_name("x/Sony - PlayStation 2.dat") == "PlayStation 2"
    assert libretro.system_name("x/Sega - Mega Drive - Genesis.dat") == "Mega Drive - Genesis"
    import platforms
    al = platforms.load_aliases()
    assert libretro.lb_platform_for("PlayStation", al) == "Sony Playstation"
    assert libretro.lb_platform_for("Mega Drive - Genesis", al) == "Sega Genesis"

def test_main(tmp_path):
    os.makedirs(tmp_path / "repo/metadat/redump")
    (tmp_path / "repo/metadat/redump/Sony - PlayStation.dat").write_text(DAT)
    out = tmp_path / "out"; os.makedirs(out)
    with open(out / "games.jsonl", "w") as fh:
        for g in [{"id": "Q1", "name": "Castlevania: Symphony of the Night", "platforms": ["Q10677"]},
                  {"id": "Q4", "name": "Twin", "platforms": ["Q10677"]}, {"id": "Q5", "name": "Twin", "platforms": ["Q10677"]}]:
            fh.write(json.dumps(g) + "\n")
    json.dump({"launchbox": {"Sony Playstation": ["Q10677"]}}, open(out / "platforms.json", "w"))
    libretro.main(str(tmp_path / "repo"), str(out))
    d = json.load(open(out / "dumps.json"))
    assert d["serials"] == {"SLUS-00067": "Q1"} and d["crcs"] == {"1A2B3C4D": "Q1"}
    assert "DEADBEEF" not in d["crcs"]          # ambiguous name -> not linked

def test_tosec_year():
    import libretro
    assert libretro.TOSEC_YEAR.search("Elite (1985)(Firebird)[a]").group(1) == "1985"
    assert libretro.TOSEC_YEAR.search("Elite (19xx)(Firebird)") is None
    assert "tosec" in libretro.FOLDERS and "serial" in libretro.FOLDERS


def test_platform_names_keep_the_maker():
    import libretro
    al = {"Atari 2600": ["Atari VCS"], "Commodore 64": ["C64"], "NEC PC Engine": ["PC Engine"], "NEC TurboGrafx-16": ["PC Engine"],
          "Nintendo Famicom Disk System": ["Famicom Disk System"]}
    valid = {"Atari 2600", "Commodore 64", "NEC TurboGrafx-16", "Nintendo Famicom Disk System"}
    f = lambda n: libretro.lb_platform_for("", al, libretro.name_candidates("x/" + n), valid)
    assert f("Atari - 2600.dat") == "Atari 2600"
    assert f("Commodore - 64.dat") == "Commodore 64"
    assert f("NEC - PC Engine - TurboGrafx 16.dat") == "NEC TurboGrafx-16"     # only a platform with games
    assert f("Nintendo - Family Computer Disk System.dat") == "Nintendo Famicom Disk System"
