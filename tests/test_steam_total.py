import datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "players"))
import steam_total as st

def test_parse_valves_numbers_and_rejects_nonsense():
    assert st.parse({"users_online": "33,011,398", "users_ingame": "9,453,874"}) == (33011398, 9453874)
    assert st.parse({"users_online": "12", "users_ingame": "5"}) is None
    assert st.parse({"users_online": "1,000,000", "users_ingame": "2,000,000"}) is None
    assert st.parse({}) is None

def test_main_appends_one_line(tmp_path):
    now = dt.datetime(2026, 12, 26, 10, 5, tzinfo=dt.timezone.utc)
    doc = {"users_online": "33,011,398", "users_ingame": "9,453,874"}
    assert st.main(str(tmp_path), fetch=lambda: doc, now=now) == 0
    assert st.main(str(tmp_path), fetch=lambda: None, now=now) == 1
    assert open(tmp_path / "steam_total.csv").read().splitlines() == ["utc,online,ingame", "2026-12-26T10:05Z,33011398,9453874"]
