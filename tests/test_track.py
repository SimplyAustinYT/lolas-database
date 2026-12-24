# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
import csv, datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "players"))
import track

def test_parse_steam_ok():
    assert track.parse_steam({"response": {"player_count": 42, "result": 1}}) == 42

def test_parse_steam_failure_is_none_not_zero():
    assert track.parse_steam({"response": {"result": 42}}) is None
    assert track.parse_steam({}) is None
    assert track.parse_steam(None) is None
    assert track.parse_steam({"response": {"result": 1, "player_count": -1}}) is None

def test_zero_players_is_kept():
    assert track.parse_steam({"response": {"player_count": 0, "result": 1}}) == 0

def test_lobby_counts_by_crc_and_drops_free_text():
    doc = [{"fields": {"game_name": "anything rude", "game_crc": "a1b2c3d4", "ip": "1.2.3.4", "username": "x"}},
           {"fields": {"game_name": "Sonic", "game_crc": "A1B2C3D4"}},
           {"fields": {"game_name": "=HYPERLINK(1)", "game_crc": "00000000"}},
           {"fields": {"game_name": "no crc"}}, {"fields": {"game_crc": "zzzz"}}, "junk"]
    assert track.parse_lobby(doc) == {"A1B2C3D4": 2}

def test_sample_skips_failures():
    def fetch(url):
        if "appid=1" in url and not "appid=10" in url: return {"response": {"result": 1, "player_count": 5}}
        if "appid=2" in url: raise OSError("down")
        if "lobby" in url: return []
        return {"response": {"result": 42}}
    orig = track.time.sleep; track.time.sleep = lambda s: None
    try: rows = track.sample([1, 2, 3], fetch=fetch, workers=2)
    finally: track.time.sleep = orig
    assert rows == [("steam", "1", 5)]

def test_rollup_and_prune(tmp_path):
    root = str(tmp_path)
    d1 = dt.datetime(2026, 12, 24, 10, tzinfo=dt.timezone.utc)
    track.append_raw(root, d1, [("steam", "570", 100)])
    track.append_raw(root, d1 + dt.timedelta(hours=2), [("steam", "570", 300)])
    track.rollup(root, d1.date())
    rows = list(csv.DictReader(open(f"{root}/daily/steam/2026-12.csv")))
    assert rows == [{"day": "2026-12-24", "key": "570", "min": "100", "avg": "200", "max": "300", "samples": "2"}]
    dec = open(f"{root}/daily/steam/2026-12.csv").read()
    # 40 days later: raw pruned, December file untouched, new month started
    later = d1 + dt.timedelta(days=40)
    track.append_raw(root, later, [("steam", "570", 50)])
    track.rollup(root, later.date())
    assert not os.path.exists(f"{root}/raw/2026-12-24")
    assert open(f"{root}/daily/steam/2026-12.csv").read() == dec
    assert [r["day"] for r in csv.DictReader(open(f"{root}/daily/steam/2027-02.csv"))] == ["2027-02-02"]

def test_each_run_writes_its_own_file(tmp_path):
    root = str(tmp_path)
    t = dt.datetime(2026, 12, 24, 10, 17, tzinfo=dt.timezone.utc)
    track.append_raw(root, t, [("steam", "1", 1)])
    track.append_raw(root, t + dt.timedelta(hours=1), [("steam", "1", 2)])
    assert sorted(os.listdir(f"{root}/raw/2026-12-24")) == ["1017.csv", "1117.csv"]

def test_pick_busy_first_then_rotation():
    apps = list(range(1, 11))
    state = {"last": {"3": 500, "7": 150, "5": 2}}
    first = track.pick(apps, state, budget=4)
    assert first[:2] == [3, 7] and len(first) == 4
    second = track.pick(apps, state, budget=4)
    assert second[:2] == [3, 7]
    assert set(first[2:]).isdisjoint(second[2:])      # rotation moves on

def test_pick_covers_everything_over_time():
    apps = list(range(100)); state = {}; seen = set()
    for _ in range(10): seen.update(track.pick(apps, state, budget=10))
    assert seen == set(apps)

def test_pick_respects_budget_when_all_busy():
    apps = list(range(50)); state = {"last": {str(a): 1000 for a in apps}}
    assert len(track.pick(apps, state, budget=20)) == 20
