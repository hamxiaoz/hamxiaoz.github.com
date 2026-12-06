# Game Shelf data (zurassic.com/game/ap/)

The page itself is `static/game/ap/index.html`, a standalone app that Hugo serves as-is. It reads one data file,
`static/game/ap/data.js`, which these scripts build from the Analogue Pocket SD card. The data file holds names only:
each game's name on the card, its standard (No-Intro / MAME) name, and the file names of its pictures.
Pictures are never stored here: the page loads them straight from
[libretro-thumbnails](https://github.com/libretro-thumbnails) on GitHub. Star ratings live in the phone's browser
(localStorage), with Export / Import in the ⋯ menu.

## Rebuild after changing games on the card

With the card mounted at `/Volumes/AP` (or set `AP_CARD=/path`), from the repo root:

```bash
python3 _dev/game-shelf/fetch_lists.py    # 1. libretro game + picture lists -> cache/ (only when you want fresh lists; needs `gh`)
python3 _dev/game-shelf/inventory.py      # 2. games on the card -> cache/inventory.json
python3 _dev/game-shelf/build_shelf.py    # 3. match + write static/game/ap/data.js
```

Then check it with `hugo server` at http://localhost:1313/game/ap/ and push.

The first build reads every game file to fingerprint it (several minutes for ~10k games); fingerprints are cached in
`cache/crc-cache.json`, so later builds take seconds. `cache/` is not committed.

## How games are matched to pictures

1. File fingerprint (CRC) against the libretro No-Intro game list (with and without NES/SNES headers).
2. GBA: the 4-letter game code in the cartridge header. The card's GBA files are trimmed, so their CRCs never match.
3. Name match, then the same with cheat/hack words stripped ("… Unlimited Lives" borrows the base game's pictures).
4. Arcade and Neo Geo: card names are MAME titles or MAME short codes (`dkong`); codes become titles via MAME.dat,
   then pictures come from the MAME or FBNeo collections.
5. A picture is only linked if it really exists in the collection's file list. Links (symlinks) in the collections are
   followed to the real file; if a game's own region has no picture, another region's is used.

## Genres

Consoles and handhelds: libretro's genre lists (`metadat/genre/<system>.dat`), looked up by the matched standard name.
Arcade and Neo Geo: MAME's `catver.ini` (from AntoPISA/MAME_SupportFiles, by the progettosnaps.net author), with
categories mapped onto the console genre names so one filter covers both, e.g. "Fighter / 2.5D" → Beat'em Up,
"Shooter / Flying Vertical" → Shoot'em Up, "Shooter / Gun" → Lightgun Shooter (`arcade_genre_name()` in
`build_shelf.py`). Regional arcade versions use their main version's genre. Games with no genre show as "Unknown".

Which game lists and collections each card folder uses: `shelf_config.py`.

## Ratings keys

A rating is stored under `<card folder>/<name on the card>` (e.g. `genesis/Streets of Rage 2`). Renaming a game on
the card orphans its rating.
