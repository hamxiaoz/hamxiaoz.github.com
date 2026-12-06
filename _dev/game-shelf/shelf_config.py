"""Which libretro game lists and picture collections each card folder uses. Shared by fetch_lists.py and build_shelf.py."""

# card folder (Assets/<id>) -> libretro system name(s): game list = libretro-database metadat/no-intro/<name>.dat,
# pictures = libretro-thumbnails/<name with spaces as _>. Several names = try each in order.
SYSTEMS = {'gb': 'Nintendo - Game Boy', 'gbc': 'Nintendo - Game Boy Color', 'gba': 'Nintendo - Game Boy Advance',
           'nes': 'Nintendo - Nintendo Entertainment System', 'snes': 'Nintendo - Super Nintendo Entertainment System',
           'genesis': 'Sega - Mega Drive - Genesis', 'sms': 'Sega - Master System - Mark III',
           'gg': 'Sega - Game Gear', 'pce': 'NEC - PC Engine - TurboGrafx 16',
           '2600': 'Atari - 2600', 'poke_mini': 'Nintendo - Pokemon Mini', 'vectrex': 'GCE - Vectrex',
           # one card folder, two libretro systems: try each in order
           'wonderswan': ['Bandai - WonderSwan Color', 'Bandai - WonderSwan'],
           'jtngp': ['SNK - Neo Geo Pocket Color', 'SNK - Neo Geo Pocket'],
           'msx': ['Microsoft - MSX', 'Microsoft - MSX2']}
NAME_ONLY = {'gameandwatch': ('Handheld_Electronic_Game',)}   # no game list exists: match picture names directly

# arcade (AP categories "Arcade" / "Arcade Multi", plus Neo Geo "ng"): MAME titles or short codes
ARCADE_REPOS = ('MAME', 'FBNeo_-_Arcade_Games')

# extra game lists that are not under metadat/no-intro
EXTRA_DATS = {'MAME': 'metadat/mame/MAME.dat'}

# genres: libretro-database metadat/genre/<system>.dat for consoles; MAME's catver.ini (AntoPISA/MAME_SupportFiles,
# by the progettosnaps.net author) for arcade
CATVER_URL = 'https://raw.githubusercontent.com/AntoPISA/MAME_SupportFiles/main/catver.ini/catver.ini'
