# How games are matched

Two halves:

- **Build side** (GitHub job): collects public data on every game it can find and gives each
  game one LOLAS ID, plus every name and ID it is known by.
- **User side** (LOLAS helper, on the user's own PC): finds each of the user's games in that
  file. Nothing about the user's games is ever sent anywhere.

## Build side: one record per game

Each record holds:

| Field | From |
|---|---|
| LOLAS ID | Wikidata item ID where there is one (stable, public) |
| Names | Wikidata label and aliases in every language, Wikipedia redirects, No-Intro / Redump / MAME names |
| Platforms + year per platform | Wikidata (P400, P577 with platform qualifier) |
| Dump names, serials, CRCs | libretro-database (MIT): No-Intro, Redump, MAME, GameTDB |
| IDs on other sites | Wikidata: Steam, GOG, PCGamingWiki, HowLongToBeat, MobyGames, IGDB, Gaming-History, KLOV, Metacritic |
| LaunchBox Games Database ID | worked out at build time (below) - only the ID number is stored |

### Linking the sources together, strongest first

1. **Shared IDs.** Wikipedia link, Steam ID, GOG ID, serial, CRC - exact, no guessing.
2. **LaunchBox's public database** (`Metadata.zip`, updated daily). Each LaunchBox entry is
   matched once, here, with the full matcher below. Its Wikipedia link gives an exact match
   for many entries. LaunchBox's names and text are used only while matching and are
   never stored or published - only the pair "LaunchBox ID -> LOLAS ID" is kept. On the
   user's PC, the helper can also read the LaunchBox metadata file the user already has.
3. **Name keys** from `matching/names.py`, which treat these as the same game:
   - LaunchBox: `Castlevania: Symphony of the Night`
   - No-Intro / Redump: `Castlevania - Symphony of the Night (USA) (En,Fr)`
   - EmuMovies / HyperList: `Castlevania - Symphony of the Night (USA)`
   - Moved articles (`Punisher, The`), accents, `&`/`and`, `II`/`2`, `Megaman`/`Mega Man`
   while keeping real differences apart (`Street Fighter II` is not `III`, `Mega Man X` is not `10`).
4. **Fuzzy score** only when keys fail: the platform must match, the year must be within 1, the
   numbers in the title must agree, and there must be one clear winner. Otherwise no match.

Every link records how it was made (`id`, `lbdb`, `key`, `fuzzy`) so weaker links can be
reviewed and never override stronger ones.

## User side: finding the user's games

The helper tries these in order and stops at the first hit:

1. **LaunchBox Games Database ID** (most LaunchBox games have one) -> instant.
2. **Steam / GOG / Epic ID** in the launch path or storefront fields.
3. **Wikipedia link** in the game's metadata.
4. **MAME / FBNeo set name** from the ROM file name (`sf2ce.zip`).
5. **Serial** in the path (PS3 `BLUS30443`, Switch title ID, Xbox 360 title ID).
6. **ROM file name** through the name keys (works with No-Intro, Redump, EmuMovies and
   GoodTools naming).
7. **LaunchBox title and alternate names** through the name keys.
8. **Fuzzy** with the same rules as the build side.

If nothing qualifies, the game shows no extra data. A wrong match is worse than none.

The user can also correct a match in LOLAS; the correction is kept locally and wins
over everything above.

## Platforms

`matching/platforms.json` (next step) maps each LaunchBox platform name to its Wikidata
item, its libretro / No-Intro / Redump system names, and the names EmuMovies and
HyperSpin use - so `Sega Genesis` and `Sega Mega Drive` meet in one place.
