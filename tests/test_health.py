import os, sys, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "players"))
import health as H

def sample(root, day, hhmm, rows):
    os.makedirs(f"{root}/raw/{day}", exist_ok=True)
    with open(f"{root}/raw/{day}/{hhmm}.csv", "w") as fh:
        fh.write("source,key,count\n" + "".join(f"steam,{k},{v}\n" for k, v in rows))

def setup(tmp, last_rows, store_day="2026-12-25"):
    root = str(tmp)
    open(f"{root}/steam_apps.txt", "w").write("".join(f"{i}\n" for i in range(1, 120001)))
    open(f"{root}/steam_store_new.txt", "w").write("5\n6\n")
    open(f"{root}/steam_store_new.updated", "w").write(f"{store_day} 2\n")
    open(f"{root}/steam_store.csv", "w").write("appid,checked,mc,review_desc,positive,negative,total\n10,2026-12-25,,,,,\n")
    sample(root, "2026-12-25", "0905", [(i, 500) for i in range(1, 2601)])
    sample(root, "2026-12-25", "1005", last_rows)
    return root

NOW = dt.datetime(2026, 12, 25, 10, 30, tzinfo=dt.timezone.utc)

def test_healthy_behaviour(tmp_path):
    root = setup(tmp_path, [(i, 500) for i in range(1, 2601)])
    problems, notes = H.check(root, NOW)
    assert not [p for p in problems if "missed hours" not in p], problems

def test_busy_games_dropped_and_store_list_stale(tmp_path):
    root = setup(tmp_path, [(i, 5) for i in range(3000, 5600)], store_day="2026-12-20")
    problems, _ = H.check(root, NOW)
    assert any("busy games" in p for p in problems)
    assert any("store lists" in p for p in problems)

def test_store_games_not_tracked(tmp_path):
    root = setup(tmp_path, [(i, 500) for i in range(1, 2601)])
    open(f"{root}/steam_store_new.txt", "a").write("999999\n")
    problems, _ = H.check(root, NOW)
    assert any("not being tracked" in p for p in problems)
