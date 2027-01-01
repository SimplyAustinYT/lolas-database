# Database file format (`lolas-db.jsonl.gz`, format 1)

Download: the `db-latest` release. One file, the whole database, rebuilt every Monday.
It is gzip-compressed JSON Lines: **line 1** is everything that is not a game, then **one game per
line**, so a reader can take it a game at a time (the LOLAS helper does, to keep memory low).
In Python: `tools/read_db.py` `read_db(path)` gives it back as one dict.

Line 1:

```jsonc
{
  "format": 1,
  "built": "2026-12-28T04:50Z",
  "sources": { "wikidata": {"licence": "CC0-1.0", "url": "..."}, ... },   // what this build used
  "credits": "See CREDITS.md ...",
  "names":    { "Q10677": "PlayStation", "Q150248": "Metacritic", ... },   // platforms, companies, genres, outlets (games carry their own name)
  "platforms": { "Sony Playstation": ["Q10677"], ... },                    // LaunchBox platform -> Wikidata IDs
  "launchbox": { "12345": "Q1", ... },                                      // LaunchBox Games DB ID -> game
  "serials":   { "SLUS-00067": "Q1", ... },                                 // disc/cart serial -> game
  "crcs":      { "1A2B3C4D": "Q1", ... },                                   // No-Intro/Redump file CRC32 -> game
  "dumpPlatforms": [ "Nintendo Game Boy Advance", ... ],                     // platform names for the two below
  "crcPlatform":    { "1A2B3C4D": 0, ... },                                   // CRC32 -> which platform's dump list it is from
  "serialPlatform": { "SLUS-00067": 3, ... },                                 // serial -> the same, by position in dumpPlatforms
  "compatPlatforms": { "rpcs3": ["Sony Playstation 3"], ... },              // which platform each emulator's rating is for
  "games": 181813                                                           // how many game lines follow
}
```

Then each line is one game (below).

A section is missing when that source was unavailable for the week; readers must cope.

## A game

| Field | Meaning |
|---|---|
| `id` | LOLAS ID. Usually the Wikidata item ID (`Q...`). Games Wikidata doesn't have yet: `steam:<app>` (on Steam only), `rom:<number>` (from the No-Intro, Redump or TOSEC lists) and `arc:<number>` (a MAME arcade set no other source lists). All are stable. |
| `from` | on `rom:` and `arc:` games: the list the game came from (`no-intro`, `redump`, `tosec`, `mame`). Their `dev`, `pub` and `genres` are plain text; `ids.dump` holds their dump names. |
| `name` | English name (or Wikidata's multilingual default) |
| `names` | every name and alias, all languages |
| `keys` | normalised name keys (see `matching/names.py`), for matching |
| `dumpNames` | No-Intro / Redump names linked to this game |
| `wiki` | English Wikipedia article title |
| `wikis` | how many Wikimedia sites (mostly language Wikipedias) have a page on the game (a fair, every-platform sign of how well known it is) |
| `platforms` | Wikidata platform IDs |
| `released` | `{platform ID: year}`; key `""` = year with no platform given |
| `dev`, `pub`, `genres`, `composers`, `directors`, `engine`, `modes` | lists of IDs (names in `names`) |
| `series` | `[{"id": "Q..", "n": "3"}]` - `n` = position in the series when known |
| `follows`, `followedBy`, `basedOn` | game IDs |
| `scores` | `[{"by": outlet ID, "score": 0-100, "raw": "9/10", "platform"?, "method"?, "reviews"?}]` - at most one per outlet + platform + method |
| `awards`, `nominations` | `[{"id": award ID, "year"?}]` |
| `ids` | other sites (lists of strings), from Wikidata unless noted: stores `steam`, `gog`, `epic`, `humble`, `origin`, `battlenet` (Battle.net shop product name), `ubisoft` (Ubisoft Store product id), `metaquest` (Meta Quest Store id), `itch` (itch.io address), `gamejolt`, `luna` (Amazon Luna), `msstore`, `eshop`, `psstore_na`, `psstore_concept`, `appstore`, `googleplay`; databases `igdb`, `moby` (old slug), `mobygames` (numeric), `giantbomb`, `gamefaqs`, `gamespot`, `rawg`, `thegamesdb`, `vglist`, `ign`, `openretro`, `gamebase64`, `sps`, `klov`, `sega_retro`, `gaminghistory`; tools and frontends `steamgriddb`, `lutris`, `pcgw`, `retroachievements`, `speedrun`, `gametdb`, `moddb`, `hltb`; codes `nintendo_gameid` (GALE01), `switch_titleid`, `esrb_game`; scores `metacritic`, `opencritic`; `mame` (MAME set names, see below) |
| `compat` | `{"rpcs3": "Playable", "pcsx2": "Perfect"}` |
| `filled` | which fields were filled from another source because Wikidata had none: `{"dev": "steam", "pub": "igdb", "genres": "steam", "released": "igdb", "platforms": "steam"}`. Wikidata always comes first and is never changed; Steam store facts are used before IGDB's. A filled developer or publisher is a company ID where exactly one company in the database has that name, otherwise the name as plain text (as Steam-only games have). Filled genres are always Wikidata genre IDs. `"igdb": "match"` means the game's IGDB ID was not from Wikidata but matched by exact name and release year (only for games not on Steam). `"platforms": "store"` means a game with no platform got one from a store that sells for one system (Steam, GOG or Epic: Windows; App Store: iOS; Google Play: Android). `"platforms_dropped": [...]` lists platforms taken off a padded list of 15 or more that IGDB doesn't agree with and Wikidata gives no release date for. |
| `art` | `{"igdb": {"cover": "co1wyy", "artwork": "ar5l8", "screenshot": "sc8ab1"}}`: picture IDs on IGDB's image server, shown as `https://images.igdb.com/igdb/image/upload/t_cover_big/<id>.jpg` (sizes: t_cover_big, t_screenshot_big, t_1080p). Steam games need no IDs: their pictures come from the Steam app ID. For games with no other picture: `"libretro": "<system>/Named_Boxarts/<file>.png"` (or `Named_Snaps`, an in-game screenshot), shown as `https://thumbnails.libretro.com/<path>`; `"apple": "<host>/image/thumb/.../512x512bb.jpg"`, an App Store icon, shown as `https://<path>`. |

## Platforms (`platform_list` in line 1; `plat`, `sys`, `stores` on each game)

One list of platforms, the same for every frontend. Games keep their Wikidata `platforms` as before; these fields are added.

- `platform_list.platforms`: `{id: entry}`, one entry per machine. `id` is short and stable (`nes`, `snes`, `megadrive`,
  `arcade`, `windows`...). `name` is the LaunchBox platform name (for systems LaunchBox lacks: the same "Maker System"
  style). Also: `launchbox` (its LaunchBox name, or a list for a family), `type` (Console, Computer, Handheld, Arcade,
  Mobile, Pinball, PC / OS), `maker`, `short` (NES, PS1), `systems` (the LaunchBox platforms a family holds, e.g. Arcade
  holds Sega Naomi, Sega Model 3...), `variants` (models and regional names inside it, e.g. Family Computer inside NES),
  `stores` (Steam, GOG, WiiWare... as tags, never platforms), `aka` (every other name it goes by), and its IDs elsewhere:
  `wikidata`, `igdb`, `igdb_slug`, `mobygames`, `mobygames_slug`, `gamefaqs`, `screenscraper`, `tgdb`, `libretro`,
  `handles.es` (EmulationStation / RetroPie / Batocera folder names), `handles.playnite`.
- `platform_list.lookup`: `{name key: id}`. Any name a frontend, scraper or person uses for a platform ("famicom", "sfc",
  "mega drive", "tg16", "cps2", "steam") -> our id. Keys are lower case, punctuation removed (see `matching/names.py`).
  A name two platforms could both claim is left out rather than guessed.
- Each game: `plat` = our platform ids, `sys` = system or variant names where known ("CP System II", "Family Computer"),
  `sysp` = the same per platform (`{"megadrive": ["Sega Mega Play (arcade cabinet)"]}`), `stores` = stores where
  Wikidata lists one as the platform, `later` = platforms the game reached 10 or more years after it first came out
  (re-releases: Virtual Console, Switch Online, Arcade Archives, PC collections), `cabinet` = arcade cabinets that ran
  this console game's cartridge for time (PlayChoice-10, Nintendo Super System, Super Famicom Box, Sega Mega-Tech,
  Sega Mega Play) when that is its only arcade release: such a game is not counted as Arcade. A game with a real
  arcade version (MAME lists one outside those cabinets, or Wikidata names an arcade board) stays Arcade. Nintendo's
  VS. System versions were real arcade versions and stay Arcade. The Wikidata `platforms` list is never changed, so
  matching still finds the game from any of them.
- `platform_list.platforms[id].since`: the year the platform came out.
- Arcade boards are platforms too (`sega-model3`, `sega-naomi`, `cps2`, `taito-typex2`...): `type` Arcade, `parent`
  `"arcade"`, `maker`, `since`, and `wikipedia` (its English Wikipedia article). A board's games are also on `arcade`, so
  Arcade holds every arcade game. Board names are one spelling per board, whatever source named it.
- `fmtowns` is the FM Towns computer (it keeps the games and the names frontends use); `fmtowns-marty` is its console,
  the Marty, which plays most FM Towns games.
- Each game, `ttb`: how long it takes in minutes, from IGDB players' submitted times: `beat` (main story), `complete`
  (main story and extras), `master` (100%), `count` (how many times were submitted). Times in the wrong order are left
  out; `unsure: 1` means the players' average looks polluted (such as online hours counted as the story): show a pointer
  to HowLongToBeat rather than the numbers.
- Each game, `market`: today's prices and player-measured performance (only the newest readings; the history stays
  private). `prices`: `{"US": [...], "GB": [...]}`, each row `[store, edition, price now, price before the sale or
  null, sale end date or null, store link, badges, lowest]`, badges such as `"gamepass"` or `"psplus"`; `lowest`
  (once there's a week of readings) is `{"lowest": price, "on": day, "since": first day of readings}`, the lowest
  price read at that store; a store row is left out until its price has been read. `fps`: `[[device, average fps, play samples, % of play in each 5 fps band]]`
  (Valve). `devices`: `[[device, "verified" | "playable" | "unsupported"]]` (Valve). `proton`: `[tier, reports]`
  (ProtonDB). `steamspy`: owner estimate and playtimes. `checked`: the day of the newest reading. Prices change:
  show them with the date and a link to the store.
- Each game, `ra`: its RetroAchievements set: `id` (the set's page is https://retroachievements.org/game/<id>), `ach`
  (achievements), `pts` (points), `icon` (picture path on https://media.retroachievements.org). Matched by system and
  title; only set metadata, which RetroAchievements lets community tools reuse.

Built each week from LaunchBox, Wikidata, IGDB, Playnite, Skyscraper, ES-DE, Batocera and RetroPie names and IDs
Choices a person made (which platforms are one machine, stores as tags) are kept with the builder; anything new that
needs a choice is listed in `platforms_decisions.md` on the release.

## Matching a user's game (on their PC)

See [MATCHING.md](MATCHING.md). In short, stop at the first hit:
LaunchBox ID (`launchbox`) -> Steam/GOG ID (`ids`) -> Wikipedia title (`wiki`) -> serial (`serials`)
-> CRC (`crcs`) -> name key + platform (+ year) -> nothing.
Never show data from a weak match over a strong one, and show nothing when two games tie.

## Choosing a score to show

1. Prefer an outlet the theme lists (e.g. Metacritic `Q150248`, OpenCritic `Q21039459`, GameRankings `Q40160`; files before January 2027 used `Q3100484`), in that order.
2. Prefer a score for the game's own platform (in a frontend, the platform it is played on; for the game as a whole, the platform it first came out on), then one with no platform. A Wikipedia review table's platform-less score is often a later port's, so it never beats the original release's.
3. Within an outlet, prefer the method the theme expects (OpenCritic's "top critic average" over "% recommended").
4. Link to the outlet's page with `ids.metacritic` etc. where present.

## Player history (separate, kept private)

The hourly player history is not part of the public download; the project keeps it in a private
repository. Running `players/hour.sh` yourself builds the same layout:

`data/daily/steam/YYYY-MM.csv`: `day,key,min,avg,max,samples` - `key` = Steam app ID.
`data/daily/netplay/YYYY-MM.csv`: same, `key` = game CRC (join with `crcs`).
Full hourly samples per month: releases `history-YYYY-MM`.


## Game codes in the serial map

Besides No-Intro, Redump and TOSEC serials, the header's `serials` also holds codes Wikidata records that emulators and
frontends name games by: Nintendo GameCube/Wii game ids (`GALE01`, as Dolphin shows them), Switch title ids
(`0100000000010000`) and the PS4/PS5/Vita product code inside a PlayStation Store id (`CUSA-00552`). A code that two
games share is left out.

## Age ratings and controls (Wikidata)

`rating_esrb`, `rating_pegi`, `rating_usk`, `rating_cero`: Wikidata items for the game's age rating (their names are
in the header's `names`, e.g. "PEGI 16"). `input`: input devices it is played with (gamepad, keyboard, light gun...).
`esrb` below fills in for console games Wikidata has no rating for.

## `players` and `esrb`

From libretro-database's player-count and rating lists, joined through the checksums and serials linked to the game:
`"players": 4` is the most players any of its releases supports; `"esrb": "T"` is the ESRB rating most of its releases
carry. Console games only (these lists are per cartridge or disc).

## MAME set names

The header's `mame` maps every MAME set name (main sets and clones) to a game id, so a frontend can find an arcade
game from its ROM file name: `"sf2": "Q1133204"` (sf2.zip, Street Fighter II). Arcade and Neo Geo games also carry
their main sets in `ids.mame`, e.g. `["sf2"]`. Built from MAME's own source (GPL-2.0+): a main set is matched to the one
arcade game with its title (released within a year of it), and clones follow their main set.

## `recomp` (recompilations and native PC ports)

Up to five projects for console games that have a recompilation, decompilation-based port or engine remake, from the
awesome-decomp-games list (CC0). Released projects first, then by GitHub stars:

    "recomp": [{"name": "Ship of Harkinian", "repo": "HarbourMasters/Shipwright", "url": "https://github.com/HarbourMasters/Shipwright",
                "type": "decompilation", "release": "9.3.3", "release_url": "https://github.com/.../releases/tag/9.3.3",
                "release_date": "2026-12-19", "stars": 6283}]

`release` missing means still in development. Only https links are kept. Left out: tools, emulators, ports to other
consoles, handhelds, VR or phones, servers, debug files, ROM hacks, projects flagged as AI-made, very little-known ones, abandoned ones with no release, and
decompilations that don't ship builds. The LOLAS site shows this as the Recomp plugin's banner.

## Site-only files (not part of the database download)

- `data/crc/<2 hex>.json` and `data/serial/<1 char>.json`: the ROM lookup. Each maps a CRC32 or a disc serial to `[game id, name, [platforms]]`. Everything in them is already in the public database file; they are split small so a lookup only fetches one piece. Your file never leaves your browser: its checksum is worked out on your own device.
- `data/platform_ids.json`: the platform list on its own (our id -> name, short name, also-known-as names, and its ids in
  Wikidata, IGDB, MobyGames, GameFAQs, ScreenScraper, TheGamesDB and libretro, plus Playnite and EmulationStation names),
  with `lookup` turning any platform spelling into our id. Same data as the database header's `platform_list`.
- `data/mame/<first character>.json`: arcade games by MAME set name, `{"sf2": [game id, name, [platforms]]}`.
- `data/tools.json`: emulators, frontends and tools from `catalog/tools.json`, with each system checked against the platform list. Facts only: name, official links, licence, systems, operating systems.
