#!/usr/bin/env python3
"""Step 2. Inventory the Analogue Pocket card: platforms (with AP category) and games. Writes cache/inventory.json + cache/games-by-platform.md."""
import os, json, re, collections
AP = os.environ.get('AP_CARD', '/Volumes/AP')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache'); os.makedirs(OUT, exist_ok=True)
NON_GAME_EXT = re.compile(r'\.(png|sgb|gbp|pal|json|txt|sav|bak|cfg|md5|ini|lo|raw|img|wad|pak|lmp)$', re.I)
BIOS = re.compile(r'(bios|boot|kick|syscard|^exec|^grom|^o2|^cf|coleco\.bin|lynxboot|7800bios|play bios|run_cartridge|sgb_snes|AmigaVision|MegaAGS|uni-bios|^\d{3}\.BIN$|^SP128)', re.I)
BUILT_IN = {'pdp1', 'tyrian', 'flappybird', 'memtest', 'pong', 'spacerace'}
SKIP_DIRS = {'Palettes', 'Borders'}
plats = {}
for f in sorted(os.listdir(f'{AP}/Platforms')):
    if not f.endswith('.json') or f.startswith('._'): continue
    p = json.load(open(f'{AP}/Platforms/{f}'))['platform']
    plats[f[:-5]] = p
rows = []
for pid, p in plats.items():
    adir = f'{AP}/Assets/{pid}'
    games = set()
    if os.path.isdir(adir):
        # arcade-style instance json files: Assets/<pid>/<core>/**/*.json (skip loader entries like "NeoGeo Pocket.json")
        for core in os.listdir(adir):
            cdir = os.path.join(adir, core)
            if core == 'common' or not os.path.isdir(cdir): continue
            top = [j for j in os.listdir(cdir) if j.endswith('.json') and not j.startswith(('._', '0 - '))]
            walk = [(cdir, [], top)] if top else os.walk(cdir)   # top-level = one entry per game; else look in romset folders
            for d, ds, fs in walk:
                for j in fs:
                    if j.endswith('.json') and not j.startswith(('._', '0 - ')) and j[:-5] != p['name'] and j[:-5].lower() != p['name'].lower().replace(' ', ''):
                        games.add(j[:-5])
        # rom files in common/
        cm = os.path.join(adir, 'common')
        if os.path.isdir(cm):
            for d, ds, fs in os.walk(cm):
                ds[:] = [x for x in ds if x not in SKIP_DIRS]
                for fn in fs:
                    if fn.startswith('.') or NON_GAME_EXT.search(fn) or BIOS.search(fn): continue
                    if pid == 'ng' or pid.startswith('jt') and pid != 'jtngp': continue  # arcade rom sets, games come from json
                    games.add(os.path.splitext(fn)[0])
    if not games and ('Arcade' in p.get('category', '') or pid in BUILT_IN):
        games = {p['name']}  # single-game arcade core
    rows.append(dict(id=pid, name=p['name'], category=p.get('category', 'Other'),
                     manufacturer=p.get('manufacturer', ''), year=p.get('year'), games=sorted(games, key=str.lower)))
json.dump(rows, open(f'{OUT}/inventory.json', 'w'), ensure_ascii=False, indent=1)
bycat = collections.defaultdict(list)
for r in rows: bycat[r['category']].append(r)
with open(f'{OUT}/games-by-platform.md', 'w') as o:
    o.write(f'# Analogue Pocket library\n\n{sum(len(r["games"]) for r in rows)} games on {len(rows)} platforms\n\n')
    for cat in sorted(bycat, key=lambda c: -sum(len(r['games']) for r in bycat[c])):
        o.write(f'## {cat}\n\n')
        for r in sorted(bycat[cat], key=lambda r: -len(r['games'])):
            o.write(f'### {r["name"]} ({len(r["games"])})\n\n' + '\n'.join(f'- {g}' for g in r['games']) + '\n\n')
for cat in sorted(bycat, key=lambda c: -sum(len(r['games']) for r in bycat[c])):
    print(f'{cat}: {sum(len(r["games"]) for r in bycat[cat])} games, {len(bycat[cat])} platforms')
    for r in sorted(bycat[cat], key=lambda r: -len(r['games'])):
        print(f'    {len(r["games"]):5}  {r["name"]}')
