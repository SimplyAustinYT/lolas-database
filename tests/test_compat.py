import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import compat

def test_rpcs3_formats():
    assert compat.rpcs3_statuses({"results": {"BLUS30279": {"status": "Playable"}, "X": {"status": "Weird"}}}) == {"BLUS30279": "Playable"}
    assert compat.rpcs3_statuses({"results": [{"game_id": "BLES-00001", "status": "Ingame"}]}) == {"BLES00001": "Ingame"}
    assert compat.rpcs3_statuses("nonsense") == {}

def test_pcsx2():
    assert compat.pcsx2_statuses({"SLUS-20062": {"compat": 6}, "SLES-1": {"compat": 0}, "X": "y"}) == {"SLUS20062": "Perfect"}

def test_join_keeps_best_region(tmp_path):
    json.dump({"serials": {"SLUS-20062": "Q1", "SLES-50330": "Q1"}}, open(tmp_path / "dumps.json", "w"))
    (tmp_path / "pcsx2.yaml").write_text("SLUS-20062:\n  name: Game\n  compat: 4\nSLES-50330:\n  name: Game\n  compat: 6\n")
    compat.main(str(tmp_path), None, str(tmp_path / "pcsx2.yaml"))
    assert json.load(open(tmp_path / "compat.json")) == {"Q1": {"pcsx2": "Perfect"}}
