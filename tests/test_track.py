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
    os.makedirs(f"{root}/archived"); open(f"{root}/archived/2026-12", "w").close()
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
    state = {"last": {**{str(a): 1 for a in range(1, 11)}, "3": 500, "7": 150, "5": 2}}
    first = track.pick(apps, state, budget=4)
    assert first[:2] == [3, 7] and len(first) == 4
    second = track.pick(apps, state, budget=4)
    assert second[:2] == [3, 7]
    assert set(first[2:]).isdisjoint(second[2:])      # rotation moves on

def test_pick_covers_everything_over_time():
    apps = list(range(100)); state = {}; seen = set()
    for _ in range(20):
        got = track.pick(apps, state, budget=10); seen.update(got)
        state.setdefault("last", {}).update({str(a): 1 for a in got})     # as record() does
    assert seen == set(apps)

def test_pick_respects_budget_when_all_busy():
    apps = list(range(50)); state = {"last": {str(a): 1000 for a in apps}}
    assert len(track.pick(apps, state, budget=20)) == 20

def test_raw_kept_until_month_archived(tmp_path):
    root = str(tmp_path)
    d1 = dt.datetime(2026, 12, 2, 10, tzinfo=dt.timezone.utc)
    track.append_raw(root, d1, [("steam", "570", 100)])
    later = (d1 + dt.timedelta(days=40)).date()
    track.rollup(root, later)
    assert os.path.exists(f"{root}/raw/2026-12-02")          # not archived -> kept
    os.makedirs(f"{root}/archived"); open(f"{root}/archived/2026-12", "w").close()
    track.rollup(root, later)
    assert not os.path.exists(f"{root}/raw/2026-12-02")      # archived -> pruned

def test_archive_packs_finished_months_only(tmp_path):
    import gzip, archive
    root = str(tmp_path)
    track.append_raw(root, dt.datetime(2026, 12, 31, 23, 17, tzinfo=dt.timezone.utc), [("steam", "570", 5), ("netplay", "A1B2C3D4", 1)])
    track.append_raw(root, dt.datetime(2027, 1, 1, 0, 17, tzinfo=dt.timezone.utc), [("steam", "570", 6)])
    assert archive.months_to_archive(root, dt.date(2027, 1, 2)) == ["2026-12"]
    path, n = archive.pack(root, "2026-12", str(tmp_path / "out"))
    rows = list(csv.reader(gzip.open(path, "rt")))
    assert n == 2 and rows[0] == ["utc", "source", "key", "count"]
    assert rows[1] == ["2026-12-31T23:17Z", "steam", "570", "5"]
    os.makedirs(f"{root}/archived", exist_ok=True); open(f"{root}/archived/2026-12", "w").close()
    assert archive.months_to_archive(root, dt.date(2027, 1, 2)) == []

def test_health_ok_and_stale(tmp_path):
    import health
    root = str(tmp_path)
    t = dt.datetime(2026, 12, 24, 10, 17, tzinfo=dt.timezone.utc)
    track.append_raw(root, t, [("steam", str(i), 5) for i in range(3000)])
    open(f"{root}/steam_apps.txt", "w").write("\n".join(map(str, range(120000))))
    problems, _ = health.check(root, t + dt.timedelta(minutes=30))
    assert problems == []
    problems, _ = health.check(root, t + dt.timedelta(hours=5))
    assert any("hours old" in p for p in problems)

def test_health_flags_thin_run(tmp_path):
    import health
    root = str(tmp_path)
    t = dt.datetime(2026, 12, 24, 10, 17, tzinfo=dt.timezone.utc)
    track.append_raw(root, t, [("steam", "1", 5)])
    problems, _ = health.check(root, t)
    assert any("Steam answers" in p for p in problems) and any("Steam list" in p for p in problems)


def test_dormant_games_get_a_quarter_of_the_rotation():
    apps = list(range(1, 101))
    state = {"last": {**{str(a): 0 for a in range(1, 81)}, **{str(a): 1 for a in range(81, 101)}},
             "zeros": {str(a): 3 for a in range(1, 81)}}
    got = track.pick(apps, state, budget=20)
    assert len(got) == 20
    assert sum(1 for a in got if a <= 80) == 5            # dormant: a quarter
    assert sum(1 for a in got if a > 80) == 15


def test_record_counts_zero_streaks():
    state = {"last": {"7": 0, "8": 5}}
    track.record(state, [("steam", "7", 0), ("steam", "8", 0), ("steam", "9", 3), ("netplay", "AB", 0)])
    assert state["zeros"] == {"7": 2, "8": 1}
    track.record(state, [("steam", "7", 4)])
    assert "7" not in state["zeros"] and state["last"]["7"] == 4


def test_everything_still_comes_round():
    apps = list(range(1, 51))
    state = {"last": {**{str(a): 0 for a in range(1, 41)}, **{str(a): 1 for a in range(41, 51)}},
             "zeros": {str(a): 5 for a in range(1, 41)}}
    seen = set()
    for _ in range(20): seen.update(track.pick(apps, state, budget=8))
    assert seen == set(apps)


def test_unanswered_apps_count_as_quiet():
    state = {"last": {}, "zeros": {"5": 1}}
    track.no_answer(state, [5, 6, 7], [("steam", "7", 3)])
    assert state["zeros"] == {"5": 2, "6": 1}


def test_never_sampled_popular_games_first():
    apps = list(range(1, 101))
    state = {"last": {str(a): 1 for a in range(1, 91)}}        # 91-100 never sampled
    got = track.pick(apps, state, budget=10, popular={"95": 800000, "92": 50})
    assert got[0] == 95 and 92 in got[:5]
    assert set(range(91, 96)) <= set(got) or len([a for a in got if a > 90]) == 5   # half the room at most

def test_no_count_answer_is_not_retried():
    import urllib.error
    calls, sleeps = [], []
    def fetch(url):
        calls.append(url)
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    assert track.steam_one(10, fetch, sleep=sleeps.append) == (10, None)
    assert len(calls) == 1 and sleeps == []
    calls.clear()
    def flaky(url):
        calls.append(url)
        if len(calls) < 2: raise urllib.error.HTTPError(url, 503, "busy", {}, None)
        return {"response": {"result": 1, "player_count": 7}}
    assert track.steam_one(11, flaky, sleep=sleeps.append) == (11, 7) and sleeps == [2]
