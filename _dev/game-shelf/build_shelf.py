#!/usr/bin/env python3
"""Build data.js for the Game Shelf page.

For each game on the card: match it to a libretro (No-Intro) standard name by file CRC,
falling back to a cleaned-up name match; then check which pictures really exist in
libretro-thumbnails (following symlinks, falling back to another region's picture).

Step 3. Usage: python3 _dev/game-shelf/build_shelf.py   (needs the card mounted; see README.md)
Writes static/game/ap/data.js.
"""
import os, re, sys, json, zlib, collections, urllib.request, urllib.parse

AP = os.environ.get('AP_CARD', '/Volumes/AP')
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
DATS, TREES = os.path.join(CACHE, 'dats'), os.path.join(CACHE, 'trees')
OUT = os.path.join(HERE, '..', '..', 'static', 'game', 'ap', 'data.js')
CRC_CACHE = os.path.join(CACHE, 'crc-cache.json')
LINK_CACHE = os.path.join(CACHE, 'link-cache.json')
from shelf_config import SYSTEMS, NAME_ONLY, ARCADE_REPOS
KINDS = ('Named_Boxarts', 'Named_Titles', 'Named_Snaps')
REGION_PREF = ['(USA)', '(USA, Europe)', '(World)', '(Europe)', '(Japan, USA)', '(Japan)']

def norm(s):
    s = re.sub(r'^0 ', '', s)
    s = re.sub(r'[\[(][^\])]*[\])]', ' ', s).lower().replace('&', 'and')
    s = re.sub(r'^the |, the\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)

def rank(n):
    bad = 5 if re.search(r'\((Beta|Proto|Demo|Sample|Rev|Alt|Pirate|Hack)', n) else 0
    for i, r in enumerate(REGION_PREF):
        if r in n: return i + bad
    return 20 + bad

safe = lambda s: re.sub(r'[&*/:`<>?\\|"]', '_', s)

def load_dat(path):
    by_crc, by_norm, by_serial, game = {}, collections.defaultdict(list), collections.defaultdict(list), None
    for line in open(path, encoding='utf-8', errors='replace'):
        if line.startswith('\tname "'):
            game = line[7:].rstrip().rstrip('"'); by_norm[norm(game)].append(game)
        if line.startswith('\tserial "') and game:
            by_serial[line.split('"')[1]].append(game)
        for c in re.findall(r'crc ([0-9A-F]{8})', line):
            if game: by_crc.setdefault(c, game)
    return by_crc, {k: sorted(v, key=rank) for k, v in by_norm.items()}, {k: sorted(set(v), key=rank) for k, v in by_serial.items()}

def gba_code(path):
    """4-letter game code in the GBA cartridge header (trimmed dumps keep it)."""
    with open(path, 'rb') as f:
        f.seek(0xAC); c = f.read(4)
    return c.decode('ascii') if re.fullmatch(rb'[A-Z0-9]{4}', c) else None

def load_tree(repo):
    t = json.load(open(os.path.join(TREES, repo + '.json')))['tree']
    files = {k: {} for k in KINDS}
    for x in t:
        if x['type'] != 'blob': continue
        k, _, f = x['path'].partition('/')
        if k in files and f.endswith('.png'): files[k][f[:-4]] = x['mode'] == '120000'   # True = symlink
    return files

crc_cache = json.load(open(CRC_CACHE)) if os.path.exists(CRC_CACHE) else {}
link_cache = json.load(open(LINK_CACHE)) if os.path.exists(LINK_CACHE) else {}

def crcs(path):
    st = os.stat(path); key = f'{path}|{st.st_size}|{int(st.st_mtime)}'
    if key not in crc_cache:
        b = open(path, 'rb').read()
        out = {f'{zlib.crc32(b) & 0xffffffff:08X}'}
        for skip in (16, 512):
            if len(b) > skip: out.add(f'{zlib.crc32(b[skip:]) & 0xffffffff:08X}')
        crc_cache[key] = sorted(out)
    return crc_cache[key]

def resolve_link(repo, kind, name):
    key = f'{repo}/{kind}/{name}'
    if key not in link_cache:
        url = f'https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/{kind}/' + urllib.parse.quote(name + '.png')
        try:
            target = urllib.request.urlopen(url, timeout=20).read(400).decode('utf-8', 'replace').strip()
            link_cache[key] = os.path.basename(target)[:-4] if target.endswith('.png') else None
        except Exception:
            link_cache[key] = None
    return link_cache[key]

def picture(repo, tree, kind, std, alts):
    """Real file name (without .png) for this kind, or None."""
    for cand in [std] + [a for a in alts if a != std]:
        f = safe(cand)
        if f not in tree[kind]: continue
        if not tree[kind][f]: return f
        tgt = resolve_link(repo, kind, f)
        if tgt and tree[kind].get(tgt) is False: return tgt
    return None

CHEAT = re.compile(r"(\[.*$|\(.*$|_.*$|\b(invincible|unlimited|infinite|enhanced|modified|edition|version|hack|lives?|cheat)\b.*$)", re.I)
def base_title(n):
    return CHEAT.sub('', re.sub(r'^0 ', '', n)).strip(' -_')

# --- arcade: card names are MAME titles or MAME short codes; pictures from libretro's MAME / FBNeo collections ---
afull = lambda s: re.sub(r'[^a-z0-9]', '', s.lower().replace('&', 'and'))
atitle = lambda s: afull(re.sub(r'\([^)]*\)', '', re.sub(r'^(.*), (The|A)\b', r'\2 \1', s)))
# --- genres: libretro genre lists for consoles (by standard name); MAME catver.ini for arcade (by short code) ---
GENRE_DIR = os.path.join(CACHE, 'genre')
_genre_lists = {}
def console_genres(sysname):
    if sysname not in _genre_lists:
        by_name, by_norm = {}, {}
        path = os.path.join(GENRE_DIR, sysname + '.dat')
        if os.path.exists(path):
            for m in re.finditer(r'comment "([^"]*)"\s*genre "([^"]*)"', open(path, encoding='utf-8', errors='replace').read()):
                gname = GENRE_FIX.get(m.group(2), m.group(2))
                if not gname: continue
                by_name[m.group(1)] = gname; by_norm.setdefault(norm(m.group(1)), gname)
        _genre_lists[sysname] = (by_name, by_norm)
    return _genre_lists[sysname]
GENRE_FIX = {"Beat 'em up": "Beat'em Up", 'N/A': None}

def arcade_genre_name(cat):
    """MAME catver.ini category ("Fighter / 2.5D") -> the console lists' genre names, so one filter fits both."""
    cat = cat.replace('* Mature *', '').strip()
    main, _, sub = (x.strip() for x in cat.partition('/'))
    if main == 'Fighter': return "Beat'em Up" if sub.startswith('2.5D') else 'Fighting'
    if main == 'Platform':
        if sub.startswith('Fighter'): return "Beat'em Up"
        if sub.startswith('Shooter'): return 'Shooter'
        return 'Platform'
    if main == 'Climbing': return 'Platform'
    if main == 'Shooter':
        if sub.startswith('Flying'): return "Shoot'em Up"
        if sub.startswith(('Gun', 'Gallery')): return 'Lightgun Shooter'
        return 'Shooter'
    if main == 'Driving': return 'Racing'
    if main == 'Sports': return 'Hunting and Fishing' if sub.startswith('Fishing') else 'Sports'
    if main == 'Tabletop': return 'Card' if sub.startswith('Cards') else 'Board'
    return {'Maze': 'Maze', 'Ball & Paddle': 'Breakout', 'Puzzle': 'Puzzle', 'Quiz': 'Quiz', 'Board Game': 'Board',
            'Card Games': 'Card', 'Music Game': 'Music / Dancing', 'MultiGame': 'Compilation', 'Multiplay': 'Compilation',
            'Casino': 'Gambling', 'Slot Machine': 'Gambling', 'Medal Game': 'Gambling', 'Redemption Game': 'Gambling',
            'Whac-A-Mole': 'Action'}.get(main)

CATVER = {}
_cv = os.path.join(GENRE_DIR, 'catver.ini')
if os.path.exists(_cv):
    sec = None
    for line in open(_cv, encoding='utf-8', errors='replace'):
        line = line.strip()
        if line.startswith('['): sec = line; continue
        if sec == '[Category]' and '=' in line:
            k, v = line.split('=', 1); gname = arcade_genre_name(v)
            if gname: CATVER[k.strip().lower()] = gname

SETNAMES = {}
for m in re.finditer(r'game \(\s*name "([^"]*)".*?rom \( name (\S+)\.zip', open(os.path.join(DATS, 'MAME.dat'), encoding='utf-8', errors='replace').read(), re.S):
    SETNAMES.setdefault(m.group(2).lower(), m.group(1))
DESC2SET, TITLE2SETS = {}, collections.defaultdict(list)
for _code, _desc in SETNAMES.items():
    DESC2SET.setdefault(re.sub(r'[^a-z0-9]', '', _desc.lower().replace('&', 'and')), _code)
    TITLE2SETS[re.sub(r'[^a-z0-9]', '', re.sub(r'\([^)]*\)', '', _desc).lower().replace('&', 'and'))].append(_code)
ARC = {}
for r in ARCADE_REPOS + tuple(x for v in NAME_ONLY.values() for x in v):
    tree = load_tree(r)
    full_i, title_i = {}, collections.defaultdict(list)
    for n in set().union(*[tree[k] for k in KINDS]):
        full_i.setdefault(afull(n), n); title_i[atitle(n)].append(n)
        if ' _ ' in n:   # "Aero Fighters 2 _ Sonic Wings 2 (...)": MAME's "A / B" double titles; also match on "A" alone
            title_i[atitle(n.split(' _ ')[0])].append(n)
    ARC[r] = (tree, full_i, title_i)

def arcade_game(g, repos=ARCADE_REPOS):
    row = _arcade_game(g, repos)
    codes = [g.lower()] + [DESC2SET.get(afull(x)) for x in (row[1] or '', g) if x]
    if row[1] and ':' in row[1]: codes.append(DESC2SET.get(afull(row[1].split(':')[0])))
    for x in (row[1] or '', g):   # regional versions share their main version's genre: match on the title alone
        codes += TITLE2SETS.get(atitle(x), []) + TITLE2SETS.get(atitle(x.replace(':', ' _ ').split(' _ ')[0]), [])
    return row + [next((CATVER[c] for c in codes if c and c in CATVER), None)]

def _arcade_game(g, repos=ARCADE_REPOS):
    want = SETNAMES.get(g.lower(), g)
    for r in repos:
        tree, full_i, title_i = ARC[r]
        n = full_i.get(afull(want))
        sib = sorted(title_i.get(atitle(want), []), key=len)
        n = n or (sib[0] if sib else None)
        if not n: continue
        pics = []
        for k in KINDS:
            f = picture(r, tree, k, n, sib)
            pics.append(0 if not f else (f if r == repos[0] else f'{r}|{f}'))
        if any(pics):   # show MAME's real title, not the picture file name (which swaps : * / etc. for _)
            shown = want if afull(want) == afull(n) else re.sub(r'_ ', ': ', n)
            return [g, shown] + pics
    return [g, SETNAMES.get(g.lower()), 0, 0, 0]

inv = json.load(open(os.path.join(CACHE, 'inventory.json')))
plats = []
for p in inv:
    if not p['games']: continue
    sysnames = SYSTEMS.get(p['id'])
    sysnames = [sysnames] if isinstance(sysnames, str) else sysnames
    games = []
    if sysnames:
        repo = sysnames[0].replace(' ', '_')
        LIBS = [(sn.replace(' ', '_'),) + load_dat(os.path.join(DATS, sn + '.dat')) + (load_tree(sn.replace(' ', '_')),) for sn in sysnames]
        files = {}
        for d, _, fs in os.walk(f"{AP}/Assets/{p['id']}/common"):
            for f in fs:
                if not f.startswith('.'): files.setdefault(os.path.splitext(f)[0], os.path.join(d, f))
        stats = collections.Counter()
        def match(g, by_crc, by_norm, by_serial):
            if g in files:
                std = next((by_crc[c] for c in crcs(files[g]) if c in by_crc), None)
                if std: return std, 'crc'
                if p['id'] == 'gba':
                    code = gba_code(files[g])
                    if code and by_serial.get(code): return by_serial[code][0], 'code'
            if by_norm.get(norm(g)): return by_norm[norm(g)][0], 'name'
            b = norm(base_title(g))
            if len(b) >= 4 and by_norm.get(b): return by_norm[b][0], 'base'   # cheat/hack version: base game's pictures
            return None, ''
        for g in p['games']:
            std, how, pics, r = None, '', [None, None, None], repo
            for stage in ('crc', 'code', 'name', 'base'):      # best kind of match first, across all of this folder's systems
                for (r_, by_crc, by_norm, by_serial, tree) in LIBS:
                    s_, h_ = match(g, by_crc, by_norm, by_serial)
                    if s_ and h_ == stage:
                        std, how, r = s_, h_, r_
                        alts = by_norm.get(norm(std), [])
                        pics = [picture(r, tree, k, std, alts) for k in KINDS]
                        break
                if std: break
            safe_std = safe(std) if std else None
            enc = lambda x: 0 if not x else (1 if x == safe_std and r == repo else (x if r == repo else f'{r}|{x}'))
            genre = None
            if std:
                for sn in sysnames:
                    by_name, by_norm_g = console_genres(sn)
                    genre = by_name.get(std) or by_norm_g.get(norm(std))
                    if genre: break
            games.append([g, std] + [enc(x) for x in pics] + [genre])
            stats['genre'] += bool(genre)
            stats[how or 'none'] += 1
            stats['has picture'] += any(pics)
        print(f"{p['id']:8} {len(games):5} games  crc {stats['crc']:4}  code {stats['code']:4}  name {stats['name']:4}  base {stats['base']:3}  none {stats['none']:4}  with picture {stats['has picture']:4}  genre {stats['genre']:4}")
        json.dump(crc_cache, open(CRC_CACHE, 'w'))
        json.dump(link_cache, open(LINK_CACHE, 'w'))
    elif p['id'] in NAME_ONLY:
        repo = NAME_ONLY[p['id']][0]
        games = [arcade_game(g, NAME_ONLY[p['id']]) for g in p['games']]
        print(f"{p['id']:8} {len(games):5} games  with picture {sum(1 for x in games if any(x[2:5])):4}")
        json.dump(link_cache, open(LINK_CACHE, 'w'))
    elif p['category'] in ('Arcade', 'Arcade Multi') or p['id'] == 'ng':
        repo = ARCADE_REPOS[0]
        games = [arcade_game(g) for g in p['games']]
        print(f"{p['id']:8} {len(games):5} games  with picture {sum(1 for x in games if any(x[2:5])):4}  genre {sum(1 for x in games if x[5]):4}")
        json.dump(link_cache, open(LINK_CACHE, 'w'))
    else:
        repo = None
        games = [[g, None, 0, 0, 0, None] for g in p['games']]
    plats.append(dict(id=p['id'], name=p['name'], cat=p['category'], maker=p['manufacturer'], year=p['year'],
                      repo=repo, games=games))

GENRES = sorted({g[5] for p in plats for g in p['games'] if g[5]})
for p in plats:
    for g in p['games']: g[5] = GENRES.index(g[5]) if g[5] else -1
print('genres:', len(GENRES), GENRES)
print('games with a genre:', sum(1 for p in plats for g in p['games'] if g[5] >= 0), 'of', sum(len(p['games']) for p in plats))
open(OUT, 'w').write('window.SHELF = ' + json.dumps(dict(genres=GENRES, platforms=plats), ensure_ascii=False, separators=(',', ':')) + ';\n')
print('wrote', os.path.normpath(OUT), os.path.getsize(OUT), 'bytes')
