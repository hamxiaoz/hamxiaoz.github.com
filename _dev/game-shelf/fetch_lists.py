#!/usr/bin/env python3
"""Step 1. Download libretro game lists (DATs), genre lists and picture-file lists into cache/.

Game lists come from github.com/libretro/libretro-database; picture lists are the file trees of
github.com/libretro-thumbnails/<system>. Uses the `gh` CLI for the GitHub API (unauthenticated calls
run out after 60 an hour). Rerun when you want newer lists; otherwise build_shelf.py reuses the cache.
"""
import os, sys, json, subprocess, urllib.request, urllib.parse, urllib.error

from shelf_config import SYSTEMS, NAME_ONLY, ARCADE_REPOS, EXTRA_DATS, CATVER_URL

HERE = os.path.dirname(os.path.abspath(__file__))
DATS, TREES, GENRE = (os.path.join(HERE, 'cache', x) for x in ('dats', 'trees', 'genre'))
for d in (DATS, TREES, GENRE): os.makedirs(d, exist_ok=True)
DB = 'https://raw.githubusercontent.com/libretro/libretro-database/master/'
KINDS = ('Named_Boxarts', 'Named_Titles', 'Named_Snaps')

names = []
for v in SYSTEMS.values():
    names += [v] if isinstance(v, str) else v

def download(url, dest):
    with urllib.request.urlopen(url, timeout=60) as r, open(dest, 'wb') as o:
        o.write(r.read())

for n in names:
    download(DB + 'metadat/no-intro/' + urllib.parse.quote(n) + '.dat', os.path.join(DATS, n + '.dat'))
    print('game list', n)
for n, path in EXTRA_DATS.items():
    download(DB + urllib.parse.quote(path), os.path.join(DATS, n + '.dat'))
    print('game list', n)

for n in names:   # genre lists (not every system has one)
    try:
        download(DB + 'metadat/genre/' + urllib.parse.quote(n) + '.dat', os.path.join(GENRE, n + '.dat')); print('genres   ', n)
    except urllib.error.HTTPError:
        print('genres    none for', n)
download(CATVER_URL, os.path.join(GENRE, 'catver.ini')); print('genres    arcade (catver.ini)')

def gh(path):
    out = subprocess.run(['gh', 'api', path], capture_output=True, text=True)
    if out.returncode: sys.exit(f'gh api {path} failed: {out.stderr.strip()}')
    return json.loads(out.stdout)

repos = [n.replace(' ', '_') for n in names] + list(ARCADE_REPOS) + [r for v in NAME_ONLY.values() for r in v]
for repo in repos:
    # one call per picture folder: big collections (MAME, C64) get truncated in a single recursive listing
    top = gh(f'repos/libretro-thumbnails/{repo}/git/trees/master')['tree']
    tree = []
    for x in top:
        if x['path'] in KINDS:
            sub = gh(f"repos/libretro-thumbnails/{repo}/git/trees/{x['sha']}")
            if sub.get('truncated'): print('  warning: picture list truncated for', repo, x['path'])
            tree += [{'path': x['path'] + '/' + y['path'], 'mode': y['mode'], 'type': y['type']} for y in sub['tree']]
    json.dump({'tree': tree}, open(os.path.join(TREES, repo + '.json'), 'w'))
    print('pictures ', repo, len(tree))
