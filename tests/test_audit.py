import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import audit

def test_audit_flags_problems():
    games = [{"id": f"Q{i}", "name": f"G{i}", "names": [f"G{i}"], "keys": [f"g{i}"], "platforms": ["P1"],
              "released": {"P1": 2000}, "scores": [{"by": "O1", "score": 80.0, "raw": "8/10"}]} for i in range(40)]
    games.append({"id": "Q900", "name": "Twin", "names": ["Twin"], "keys": ["twin"], "platforms": ["P1"],
                  "released": {"P1": 1975}, "follows": ["Q900"],
                  "scores": [{"by": "O1", "score": 2.0, "raw": "1/50"}, {"by": "O1", "score": 2.0, "raw": "1/50"}]})
    games.append({"id": "Q901", "name": "Twin", "names": ["Twin"], "keys": ["twin"], "platforms": ["P1"]})
    text = audit.audit({"games": games, "names": {"P1": "Console", "O1": "Mag"}})
    assert "Twin (Q900): Mag 1/50" in text                 # far-off score
    assert "Mag x2" in text                                # duplicate
    assert "Console 1975" in text                          # early year
    assert "'twin' on Console: 2 games" in text            # name clash
    assert "Sequel links pointing at themselves (1)" in text
