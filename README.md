# LOLAS database

Builds one shared game-data file for the LOLAS LaunchBox / Big Box theme, from
public sources only. It holds no data about any user, their PC or their
collection. Matching a user's own games to this file happens on their own PC
and is never uploaded.

## What's here

| Folder | What it does |
|---|---|
| `.github/workflows/`, `players/*.sh`, `market/*.sh` | The jobs: when each one runs and how it saves. |
| `site/static/` | The website's pages. |
| `catalog/` | Emulators, frontends and which machines play which games (data). |
| `matching/names.py` | The name rules a front end uses to match a game to the database (see [MATCHING.md](MATCHING.md)). |
| `tools/read_db.py` | Reads the database file into one dict (see [FORMAT.md](FORMAT.md)). |
| `tools/export_library.py` | For the LOLAS helper on a user's own PC: reads the IDs it can match on. Its output is never committed here. |
| `history-api/` | The gatekeeper that hands out one game's player history at a time. |

The engine that collects, matches and ranks (scrapers, store matching, the database builder, the site builder and
their tests) is not published. It lives in a private repository, and each job loads it at the start
(`players/engine.sh`). The database file it builds, its format and the website stay free to use.

## Player history

The **Player history** job runs hourly. Its samples are kept in a separate **private**
repository (the `data` branch of `lolas-history`), reached with the `HISTORY_TOKEN` secret;
Layout:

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

Code in this repository: [GNU GPL v3](LICENSE). The private engine is not part of it (all rights reserved). Notices, warranty disclaimer and trademarks: [NOTICE.md](NOTICE.md).
Data sources and their own licences: [CREDITS.md](CREDITS.md).
Using the data: the weekly database file is free to download in full; the recorded history is viewable one game at a time and not offered in bulk - see [NOTICE.md](NOTICE.md#using-the-data).
Contributing (and the licence of contributions): [CONTRIBUTING.md](CONTRIBUTING.md).

## Sources and terms

- Wikidata - CC0, free to reuse.
- Steam Web API - public calls, 100,000 a day, data may be passed to users for personal use.
- RetroArch netplay lobby - public list; only room counts per game CRC are stored.

LOLAS is not affiliated with or endorsed by any of these. See [NOTICE.md](NOTICE.md).
