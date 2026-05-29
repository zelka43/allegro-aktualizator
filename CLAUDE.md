# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running

```bat
python allegro_aktualizator.py
```

Requires: `pip install requests`

`uruchom.bat` has a stale path — run Python directly from this directory.

## Architecture

Two-tool workflow:

1. **`allegro_generator 3.0.html`** — browser-based offer editor. User builds templates and per-offer data (image URLs, variables), exports to `allegro_generator_dane.json`, then copies relevant parts into `oferty.json`.

2. **`allegro_aktualizator.py`** — reads `oferty.json`, authenticates via Allegro OAuth2, bulk-PATCHes offers via REST API.

### Data files

| File | Purpose |
|------|---------|
| `config.json` | OAuth2 credentials (`client_id`, `client_secret`) |
| `oferty.json` | Input: list of offers to update + optional shared template description |
| `token.json` | Cached access/refresh tokens (auto-managed) |
| `allegro_generator_dane.json` | Generator state saved from the HTML tool |

### Auth flow (`authorize`)

OAuth2 Authorization Code: opens browser → spins local HTTP server on `localhost:8000` to catch redirect → exchanges code for tokens → persists to `token.json`. On subsequent runs tries `refresh_token` first; only re-prompts on failure.

### Offer update logic (`main`)

For each offer entry in `oferty.json["oferty"]`:
- If `opis` is set → use it as-is
- Else if `opis_wzorcowy` + `zdjecia` → call `build_description_with_images` to inject photos into template
- `zdjecia` list → sent as main offer images (positions 1–12)
- PATCH `/sale/product-offers/{id}` — Allegro "all or nothing" rule: arrays must be complete
- 0.5 s sleep between requests to stay within rate limits

### HTML sanitization (`clean_description`)

Allegro rejects many HTML constructs. Applied automatically before every PATCH:
- `style=`, `class=` → stripped
- `<span>`, `<font>` → unwrapped (content kept)
- `<div>` → `<p>`
- `<strong>` → `<b>` (only `<b>` accepted)
- `<b>/<i>/<em>` inside `<h1>/<h2>` → stripped (Allegro rejects subtags in headings)
- `<br>` → removed
- `<ol>/<ul>` inside `<p>` → extracted (Allegro rejects lists inside `<p>`)
- Empty `<p>` and headings → removed

### Image order in description

`OPIS_IMAGE_ORDER = [2, 4, 6, 8, 3, 10, 9, 5, 11, 7, 12]`

Sections 1 and 13 are text-only. Sections 2–12 each hold one IMAGE item. This list maps section slots to photo numbers (1-based index into `zdjecia`).
