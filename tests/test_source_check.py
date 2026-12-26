import gzip, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import source_check

def db(path, n_recomp, n=200):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"launchbox": {}}) + "\n")
        for i in range(n):
            g = {"id": f"Q{i}", "name": "x"}
            if i < n_recomp: g["recomp"] = [{"name": "p"}]
            f.write(json.dumps(g) + "\n")

def test_drop_flagged(tmp_path, monkeypatch):
    out = tmp_path / "gh"; monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    db(tmp_path / "old.gz", 100); db(tmp_path / "new.gz", 10)
    source_check.main(str(tmp_path / "new.gz"), str(tmp_path / "old.gz"), str(tmp_path / "r.md"))
    assert "dropped=1" in out.read_text() and "recompilations: 100 -> 10" in (tmp_path / "r.md").read_text()

def test_steady_not_flagged(tmp_path, monkeypatch):
    out = tmp_path / "gh"; monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    db(tmp_path / "old.gz", 100); db(tmp_path / "new.gz", 95)
    source_check.main(str(tmp_path / "new.gz"), str(tmp_path / "old.gz"), str(tmp_path / "r.md"))
    assert not out.exists()
