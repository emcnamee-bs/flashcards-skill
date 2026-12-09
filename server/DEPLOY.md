# Deploying the flashcards tile to the wall server

The tile is drawn by the wall's **slot-writer** (the small Python service on mini-mac that owns the Grafana wall dashboards). It needs two things from this repo:

| File | What it does |
|---|---|
| `slot-writer.patch` | Adds a `flashcards` tile kind to `app.py` (validation, the tile HTML, a `/wall/flashcards.js` route) and copies the script into the image (`Dockerfile`). |
| `flashcards.js` | The in-page script: dropdown, shuffle button, Word/Def switch, click zones, flip animation. Served by the slot-writer, loaded once per Grafana page. |

The patch is against the slot-writer **as deployed on 2026-10-23** (md5 of that `app.py`: `c18e18ae50f82439f62bffb0f32d05d6`, Dockerfile `66042f631c3a09390858238794b6f52c`). It is additive: nothing else in `app.py` changes, and the other tiles are unaffected.

## Deploy

```bash
# on a machine with ssh access to mini-mac (user emac); work from a copy of the CURRENT deployed files
ssh emac@mini-mac 'cd ~/monitoring/slot-writer && md5sum app.py Dockerfile'   # must match the md5s above, else rebase the patch by hand
ssh emac@mini-mac 'cd ~/monitoring/slot-writer && ts=$(date +%Y%m%d-%H%M%S) && cp app.py app.py.bak-pre-flashcards-$ts && cp Dockerfile Dockerfile.bak-pre-flashcards-$ts'
scp server/flashcards.js emac@mini-mac:monitoring/slot-writer/
scp server/slot-writer.patch emac@mini-mac:/tmp/
ssh emac@mini-mac 'cd ~/monitoring/slot-writer && patch -p1 < /tmp/slot-writer.patch'
ssh emac@mini-mac 'cd ~/monitoring && docker compose up -d --build slot-writer'
curl -s http://mini-mac:8088/wall/flashcards.js | head -3      # should print the script header
```

Rollback: copy the two `.bak-pre-flashcards-<ts>` files back and rebuild; remove the tile with `wall.ps1 release -Slot 6`.

## Tile spec

`POST /snapshot` (the `flashcards.ps1 publish` command builds this from `~/.flashcards/sets`):

```json
{ "project": "flashcards", "name": "Flashcards", "slot": 6, "status": "idle",
  "flashcards": { "title": "Flashcards",
    "sets": [ { "id": "canaries", "name": "Canaries",
                "cards": [ { "front": "word or phrase (max 60)", "back": "concise definition (max 240)" } ] } ] } }
```

Limits: 1-30 sets, 1-300 cards per set, whole tile under 120 KB of JSON. Over-long text is **refused** (400 naming the field), never silently cut. `flashcards` cannot be combined with `grid` or `showcase`. `?dry=1` validates and reports the layout without drawing.

## How the tile behaves

- The tile HTML is one `div.wl-fc` carrying the sets as JSON; `flashcards.js` builds the UI from it. A changed set list takes the normal frame-reload path (no live-morph markers), so the page reloads and picks it up.
- State (current card, flipped, shuffled order) lives in the page (a reload restores the original order); the selected set and Word/Def switch are remembered in the browser's `localStorage` (key `wlfc:flashcards`); the card position is never persisted.
- The wall's auto-refresh (`wall-refresh.ps1`) only touches registered projects; `flashcards` is not registered, so nothing overwrites it. Do not register it.

## Tests

```bash
export SLOT_WRITER_DIR=<dir holding the patched app.py and flashcards.js>
python tests/test_server.py            # validation + rendering (14)
python tests/run_browser_tests.py      # headless Chrome/Edge: click zones, wrap-around, toggle, sets, layout at 3 panel sizes (127)
python tests/fit_check.py --sets ~/.flashcards/sets   # every card side of worst cases + every real set fits its box, clear of arrows/labels, at 3 sizes
python tests/screenshot.py             # PNGs of the tile for a visual check
powershell -NoProfile -ExecutionPolicy Bypass -File tests/test-flashcards-ps1.ps1   # the CLI script (15)
```
