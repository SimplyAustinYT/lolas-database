# Credits and data sources

LOLAS database is built from the work of many people and projects. Each source
keeps its own licence and terms; this file lists them. If you reuse data produced
by this project, keep these credits with it.

## Data

| Source | What we use | Licence / terms | Credit |
|---|---|---|---|
| [Wikidata](https://www.wikidata.org/) | Game items, names, platforms, dates, series, awards, review scores and IDs on other sites | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) - no conditions | Wikidata contributors, Wikimedia Foundation |
| [Steam Web API](https://steamcommunity.com/dev) (Valve) | Current player counts | [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms) - 100,000 calls a day; data passed to users for their personal use | Data provided by Steam. Not affiliated with or endorsed by Valve. |
| [English Wikipedia](https://en.wikipedia.org/) | The Metacritic and GameRankings numbers in game articles' review boxes (numbers only; no article text) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Wikipedia contributors. Scores as reported by Metacritic and GameRankings. |
| [Steam store](https://store.steampowered.com/) (Valve) | Store details (name, year, developers, publishers, genres, systems), review summaries, Metacritic scores, prices and the store's public lists | Public store data; the numbers only | Data provided by Steam. Metacritic scores belong to Metacritic. Not affiliated with or endorsed by Valve or Metacritic. |
| [IGDB](https://www.igdb.com/) (Twitch) | Critic score averages, picture IDs (pictures are shown from IGDB, never copied), play times and game details | Free use under the [Twitch Developer Services Agreement](https://www.twitch.tv/p/legal/developer-agreement/) | Data provided by IGDB.com |
| [RetroArch netplay lobby](https://lobby.libretro.com/) (libretro) | Number of open netplay rooms per game CRC | Public list | libretro / RetroArch |
| [SteamSpy](https://steamspy.com/) | Owner and play time estimates | Public API | SteamSpy |
| [ProtonDB](https://www.protondb.com/) | How well games run on Linux and Steam Deck | Public summaries | ProtonDB and its reporters |
| [TeknoParrot](https://teknoparrot.com/en/Compatibility) | Which arcade hardware each game ran on | Public compatibility list | TeknoGods |
| [CheapShark](https://www.cheapshark.com/) | Deals and prices | Public API: credit with a link | CheapShark |
| [GG.deals](https://gg.deals/) | Prices | Public API with a key: credit with a link | GG.deals |
| [YouTube](https://www.youtube.com/) | Trailers, played in YouTube's own player | [YouTube Terms of Service](https://www.youtube.com/t/terms) | Videos belong to their owners |
| [libretro-database](https://github.com/libretro/libretro-database) | Game names, serials and CRCs from No-Intro, Redump, MAME and GameTDB DATs | [MIT](https://github.com/libretro/libretro-database/blob/master/LICENSE) - keep the copyright notice | libretro team and the No-Intro, Redump, MAME and GameTDB projects |
| [libretro-thumbnails](https://github.com/libretro-thumbnails/libretro-thumbnails) (libretro) | Box art for games with no other picture (shown from libretro's server, never copied) | Public collection made for frontends | libretro and the thumbnail contributors |
| [App Store](https://apps.apple.com/) (Apple) | App icons for App Store games (shown from Apple, never copied) | [Apple's search and lookup terms](https://performance-partners.apple.com/search-api) | Apple |
| [LaunchBox Games Database](https://gamesdb.launchbox-app.com/) | LaunchBox game ID links, and console hardware facts (which LaunchBox takes from Wikipedia). No LaunchBox names, text or images are stored or published. | No published licence; facts only | LaunchBox / Unbroken Software, its database contributors and Wikipedia contributors |
| [Return YouTube Dislike](https://returnyoutubedislike.com) | Trailer like and dislike counts | Public API: credit with a link, 100 calls a minute and 10,000 a day | Return YouTube Dislike contributors |
| [Decomp Buddy](https://decompbuddy.com) (Tanooki Studios) | Recompilations and PC ports, their pages, and takedown notices | Public catalog files; app is GPL-3.0. Names, links and release facts only, no files | Tanooki Studios |
| Emulator compatibility lists - RPCS3, PCSX2, Xenia, shadPS4, Vita3K, Azahar and xemu (Dolphin planned) - [RPCS3](https://rpcs3.net/compatibility), [PCSX2](https://github.com/PCSX2/pcsx2), [Dolphin](https://dolphin-emu.org/compat/), [Xenia](https://github.com/xenia-project/game-compatibility), [shadPS4](https://github.com/shadps4-compatibility/shadps4-game-compatibility), [Vita3K](https://github.com/Vita3K/compatibility), [Azahar](https://github.com/azahar-emu/compatibility-list), [xemu](https://xemu.app/) | Compatibility rating per game | PCSX2's GameIndex.yaml is part of PCSX2 (GPL-3.0). RPCS3's list is its public export; only one status word per game ID is kept. Xenia, shadPS4 and Vita3K: the status label on each tracker issue (title and label only; nothing about who wrote it). Azahar's compatibility_list.json and xemu's published compat.json: one rating word per title. | Each project's developers and testers |

Any new source is added here, with its licence checked, before its data is used.

## Naming styles supported

`matching/names.py` understands the naming conventions of LaunchBox, No-Intro,
Redump, EmuMovies / HyperList, GoodTools and MAME. It contains no data from any of
them - only rules for reading names.

## Thanks

To every contributor to Wikidata, No-Intro, Redump, MAME, libretro, LaunchBox,
EmuMovies and the emulator projects above, whose open work makes this possible.

- **RetroAchievements** (https://retroachievements.org/): which games have an achievement set, with its ID, achievement count and points. Achievement metadata may be reused by community tools under RetroAchievements' terms; no achievement logic is used.
- **IGDB time to beat**: players' submitted completion times (Powered by IGDB).

- **awesome-decomp-games** (https://github.com/SubmitGame/awesome-decomp-games, CC0 1.0): the list of recompilations,
  decompilation ports and engine remakes behind the `recomp` field. Only project names, links and release facts are used.

- **MAME** (https://github.com/mamedev/mame, GPL-2.0+): set names, parent sets, titles and years read from its driver
  source code, for the `mame` set-name links and the console-cartridge cabinet rule.

- **TOSEC** (via libretro-database, MIT): checksums and names for home computers and other systems (ZX Spectrum,
  Amiga, Amstrad CPC, Atari ST and 8-bit, Apple II and more); with libretro's extra serial lists and homebrew lists.
