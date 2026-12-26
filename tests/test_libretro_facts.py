import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import libretro_facts

def test_collect(tmp_path):
    (tmp_path / "metadat" / "maxusers").mkdir(parents=True); (tmp_path / "metadat" / "esrb").mkdir(parents=True)
    (tmp_path / "metadat" / "maxusers" / "x.dat").write_text(
        'game (\n comment "A (USA)"\n users 2\n rom ( crc 0000000A )\n)\ngame (\n comment "A (Japan)"\n users 4\n rom ( crc 0000000B )\n)\n'
        'game (\n comment "B"\n users 99\n rom ( crc 0000000C )\n)\n')
    (tmp_path / "metadat" / "esrb" / "x.dat").write_text(
        'game (\n comment "A"\n esrb_rating "T"\n rom ( serial "SLUS-1" )\n)\ngame (\n comment "Z"\n esrb_rating "nonsense"\n rom ( serial "SLUS-2" )\n)\n')
    players, esrb = libretro_facts.collect(str(tmp_path), {"0000000A": "Q1", "0000000B": "Q1", "0000000C": "Q2"},
                                           {"SLUS-1": "Q1", "SLUS-2": "Q3"})
    assert players == {"Q1": 4} and esrb == {"Q1": "T"}     # 99 players and unknown ratings are ignored
