# Credits and data sources

LOLAS database is built from the work of many people and projects. Each source
keeps its own licence and terms; this file lists them. If you reuse data produced
by this project, keep these credits with it.

## Data

| Source | What we use | Licence / terms | Credit |
|---|---|---|---|
| [Wikidata](https://www.wikidata.org/) | Game items, names, platforms, release dates, series, awards, review scores, IDs on other sites, the list of Steam app IDs | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) - no conditions | Wikidata contributors, Wikimedia Foundation |
| [Steam Web API](https://steamcommunity.com/dev) (Valve) | Current player counts | [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms) - 100,000 calls a day; data passed to users for their personal use | Data provided by Steam. Not affiliated with or endorsed by Valve. |
| [RetroArch netplay lobby](https://lobby.libretro.com/) (libretro) | Number of open netplay rooms per game CRC | Public list | libretro / RetroArch |
| [libretro-database](https://github.com/libretro/libretro-database) | Game names, serials and CRCs from No-Intro, Redump, MAME and GameTDB DATs | [MIT](https://github.com/libretro/libretro-database/blob/master/LICENSE) - keep the copyright notice | libretro team and the No-Intro, Redump, MAME and GameTDB projects |
| [LaunchBox Games Database](https://gamesdb.launchbox-app.com/) | Used only while matching, to link LaunchBox database IDs to LOLAS IDs. No LaunchBox names, text or images are stored or published. | No published licence | LaunchBox / Unbroken Software and its database contributors |
| Emulator compatibility lists - RPCS3, PCSX2, Xenia, shadPS4 and Vita3K (Dolphin planned) - [RPCS3](https://rpcs3.net/compatibility), [PCSX2](https://github.com/PCSX2/pcsx2), [Dolphin](https://dolphin-emu.org/compat/), [Xenia](https://github.com/xenia-project/game-compatibility), [shadPS4](https://github.com/shadps4-compatibility/shadps4-game-compatibility), [Vita3K](https://github.com/Vita3K/compatibility) | Compatibility rating per game | PCSX2's GameIndex.yaml is part of PCSX2 (GPL-3.0). RPCS3's list is its public export; only one status word per game ID is kept. Xenia, shadPS4 and Vita3K: the status label on each tracker issue (title and label only; nothing about who wrote it). | Each project's developers and testers |

Any new source is added here, with its licence checked, before its data is used.

## Naming styles supported

`matching/names.py` understands the naming conventions of LaunchBox, No-Intro,
Redump, EmuMovies / HyperList, GoodTools and MAME. It contains no data from any of
them - only rules for reading names.

## Thanks

To every contributor to Wikidata, No-Intro, Redump, MAME, libretro, LaunchBox,
EmuMovies and the emulator projects above, whose open work makes this possible.
