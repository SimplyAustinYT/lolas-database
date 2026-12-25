# LOLAS database

Builds one shared game-data file for the LOLAS LaunchBox / Big Box theme, from
public sources only. It holds no data about any user, their PC or their
collection. Matching a user's own games to this file happens on their own PC
and is never uploaded.

## What's here

| Folder | What it does |
|---|---|
| `coverage/` | Test of how much Wikidata holds about video games in general (Actions tab, **Wikidata coverage test**). |
| `players/build_list.py` | Builds the list of Steam games to track from Wikidata's Steam IDs. |
| `players/track.py` | Records Steam current-player counts and RetroArch netplay room counts. |
| `tools/export_library.py` | For the LOLAS helper on a user's own PC: reads the IDs it can match on. Its output is never committed here. |
| `tests/` | Offline tests. Run `python -m pytest -q tests`. |

## Player history

The **Player history** job runs hourly. Its samples are kept in a separate **private**
repository (the `data` branch of `lolas-history`), reached with the `HISTORY_TOKEN` secret;
the code here is open, and anyone can run it to collect their own history. Layout:

- `data/raw/YYYY-MM-DD/HHMM.csv` - one file per run, kept 35 days
- `data/daily/<source>/YYYY-MM.csv` - daily low / average / peak, kept for good
- **Releases** `history-YYYY-MM` (in the private repo) - every hourly sample for that month in one
  compressed file, kept for good (made in the first days of the next month).
  Raw files are only removed after their month's archive is safely published.

Netplay rooms are counted by the game's CRC only. Room hosts can type any name, so
names, user names and addresses are never stored.

Steam allows 100,000 calls a day, so each run spends 3,500: games with 100+
players last time are checked every hour, the rest in rotation. A failed lookup
is skipped, never saved as 0 players. History starts from the first run.

## What runs when

| Job | When | What |
|---|---|---|
| Player history keeper (`keeper.yml`) | always running; restarts itself every ~5 hours | each hour: a player sample (`players/hour.sh`), the health check, and starts the weekly build or monthly archive if they're overdue (`players/due.sh`) |
| Player history (`players.yml`) | GitHub's hourly timer (has not been firing for this repo), or by hand | the same hourly sample; skipped if the hour already has one |
| Build database (`build.yml`) | Mondays, or when the keeper finds the last build over 7 days old | the whole database, published to the `db-latest` release |
| Archive (`archive.yml`) | days 1-7 of each month, or started by the keeper | packs last month's hourly samples into a `history-YYYY-MM` release |
| Health check (`health.yml`) | every 2 hours by GitHub's timer, and after every keeper hour | fails (and GitHub emails the owner) if samples stop |
| Check IGDB keys (`igdb-check.yml`) | by hand | logs in to IGDB once with the project's secrets |

To stop the keeper: Actions > Player history keeper > "..." > Disable workflow.

## Licence and credits

Code: [GNU GPL v3](LICENSE). Notices, warranty disclaimer and trademarks: [NOTICE.md](NOTICE.md).
Data sources and their own licences: [CREDITS.md](CREDITS.md).
Contributing (and the licence of contributions): [CONTRIBUTING.md](CONTRIBUTING.md).

## Sources and terms

- Wikidata - CC0, free to reuse.
- Steam Web API - public calls, 100,000 a day, data may be passed to users for personal use.
- RetroArch netplay lobby - public list; only room counts per game CRC are stored.

LOLAS is not affiliated with or endorsed by any of these. See [NOTICE.md](NOTICE.md).
