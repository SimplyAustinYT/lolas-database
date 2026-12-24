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
    import pytest; pytest.importorskip("yaml")
    json.dump({"serials": {"SLUS-20062": "Q1", "SLES-50330": "Q1"}}, open(tmp_path / "dumps.json", "w"))
    (tmp_path / "pcsx2.yaml").write_text("SLUS-20062:\n  name: Game\n  compat: 4\nSLES-50330:\n  name: Game\n  compat: 6\n")
    compat.main(str(tmp_path), None, str(tmp_path / "pcsx2.yaml"))
    assert json.load(open(tmp_path / "compat.json")) == {"Q1": {"pcsx2": "Perfect"}}

def test_trackers(tmp_path):
    import json as _j
    import compat as c
    p = tmp_path / "x.jsonl"
    p.write_text("\n".join(_j.dumps(x) for x in [
        {"title": "58410AF7 - Crazy Machines Elements", "labels": ["state-menus", "state-playable"]},
        {"title": "4D5707D8 - Fursan Aqsa Game Demo Xbox 360", "labels": ["state-playable"]},
        {"title": "no id here", "labels": ["state-playable"]},
        {"title": "454109BE - NHL 14", "labels": []}]), encoding="utf-8")
    assert c.tracker_statuses(str(p), "xenia") == [("58410AF7", "Crazy Machines Elements", "Playable")]
    v = tmp_path / "v.jsonl"
    v.write_text(_j.dumps({"title": "Hotline Miami [PCSG00601]", "labels": ["Playable", "audio missing"]}), encoding="utf-8")
    assert c.tracker_statuses(str(v), "vita3k") == [("PCSG00601", "Hotline Miami", "Playable")]
    s = tmp_path / "s.jsonl"
    s.write_text(_j.dumps({"title": "CUSA00001 - The Last of Us Remastered", "labels": ["status-ingame"]}), encoding="utf-8")
    assert c.tracker_statuses(str(s), "shadps4") == [("CUSA00001", "The Last of Us Remastered", "In-game")]

def test_titles_from_dict_and_list():
    import compat as c
    assert c.titles_of({"results": {"BLUS-30443": {"title": "Demon's Souls", "status": "Playable"}}}, "title") == {"BLUS30443": "Demon's Souls"}
    assert c.titles_of({"results": [{"game_id": "BLUS30443", "title": "Demon's Souls"}]}, "title") == {"BLUS30443": "Demon's Souls"}
