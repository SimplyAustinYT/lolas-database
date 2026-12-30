# Credits and data sources

LOLAS database is built from the work of many people and projects. Each source
keeps its own licence and terms; this file lists them. If you reuse data produced
by this project, keep these credits with it.

## Data

| Source | What we use | Licence / terms | Credit |
|---|---|---|---|
| [Wikidata](https://www.wikidata.org/) | Game items, names, platforms, release dates, series, awards, review scores, IDs on other sites, the list of Steam app IDs | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) - no conditions | Wikidata contributors, Wikimedia Foundation |
| [Steam Web API](https://steamcommunity.com/dev) (Valve) | Current player counts | [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms) - 100,000 calls a day; data passed to users for their personal use | Data provided by Steam. Not affiliated with or endorsed by Valve. |
| [English Wikipedia](https://en.wikipedia.org/) | The Metacritic and GameRankings numbers in game articles' review boxes (numbers only; no article text) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Wikipedia contributors. Scores as reported by Metacritic and GameRankings. |
| [Steam store](https://store.steampowered.com/) (Valve) | The Metacritic score shown on each game's store page, Steam's user review summary (share of positive reviews, review count), and the app IDs on its store lists (new releases, top sellers, coming soon, specials) so new games are tracked from day one, and the plain facts (name, release year, developers, publishers, genres, systems; no descriptions or pictures): for games with no Wikidata item, and to fill those facts where Wikidata gives none | Public store data; the numbers only | Data provided by Steam. Metacritic scores belong to Metacritic. Not affiliated with or endorsed by Valve or Metacritic. |
| [IGDB](https://www.igdb.com/) (Twitch) | Each game's critic score average and how many critic reviews it is based on (3 or more only), the IDs of its cover, one artwork and one screenshot on IGDB's image server (pictures are shown from IGDB, never copied), and its release year, platforms, developers, publishers and genres where Wikidata and the Steam store give none | Free use under the [Twitch Developer Services Agreement](https://www.twitch.tv/p/legal/developer-agreement/) | Data provided by IGDB.com |
| [RetroArch netplay lobby](https://lobby.libretro.com/) (libretro) | Number of open netplay rooms per game CRC | Public list | libretro / RetroArch |
| [libretro-database](https://github.com/libretro/libretro-database) | Game names, serials and CRCs from No-Intro, Redump, MAME and GameTDB DATs | [MIT](https://github.com/libretro/libretro-database/blob/master/LICENSE) - keep the copyright notice | libretro team and the No-Intro, Redump, MAME and GameTDB projects |
| [LaunchBox Games Database](https://gamesdb.launchbox-app.com/) | Used only while matching, to link LaunchBox database IDs to LOLAS IDs. No LaunchBox names, text or images are stored or published. | No published licence | LaunchBox / Unbroken Software and its database contributors |
| [Return YouTube Dislike](https://returnyoutubedislike.com) | Trailer like and dislike counts (dislikes partly estimated by the project), used only inside the hype meter for unreleased games | Public API: credit with a link, 100 calls a minute and 10,000 a day | Return YouTube Dislike contributors |
| [Decomp Buddy](https://decompbuddy.com) (Tanooki Studios) | More recompilations and PC ports, each project's Decomp Buddy page, and which projects were taken down by a legal notice (from GitHub's public notices) | Public catalog files; app is GPL-3.0. Names, links and release facts only, no files | Tanooki Studios |
| [LaunchBox Games Database](https://gamesdb.launchbox-app.com/) | Hardware facts on platform pages (processor, memory, graphics, sound, display, media, controllers), which LaunchBox takes from Wikipedia | Facts only, credited to Wikipedia and LaunchBox | LaunchBox and Wikipedia contributors |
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
