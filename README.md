# ♛ Royal Deck AI

> **Clash Royale deck intelligence engine** — enter your player tag, get decks built around your actual card levels, filtered against real battle data from top and near-level players.

---

## What It Does

Royal Deck AI connects to the Clash Royale API, crawls battle logs from top-ranked and level-matched players, stores them in PostgreSQL, and uses that data to recommend decks tailored to *your* collection — not just the meta.

Three recommendation modes:

| Route | Description |
|-------|-------------|
| `/` **For You** | Decks built from archetypes your cards fit best, scored by win rate + your card levels |
| `/near` **Near Level** | Exact decks played by players at your average card level |
| `/meta` **Meta** | Exact decks run by the top 200 Path of Legend players |

Plus `/stats` — a full profile view with battle history, deck performance, collection breakdown, evo/hero slots, and Path of Legend season results.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Flask App (app.py)                │
│  /  →  deck.search()     /near & /meta → exact_decks│
│  /stats → profile_view() + tracked()                │
└────────────┬────────────────────────┬───────────────┘
             │                        │
     ┌───────▼──────┐        ┌────────▼────────┐
     │   deck.py    │        │    stats.py     │
     │ Archetype    │        │ Battle log sync │
     │ scoring &    │        │ Profile view    │
     │ deck builder │        │ Collection data │
     └───────┬──────┘        └────────┬────────┘
             │                        │
     ┌───────▼────────────────────────▼────────┐
     │              db.py / PostgreSQL          │
     │  battles · players · crawl_jobs          │
     │  my_battles                              │
     └───────────────────┬─────────────────────┘
                         │
                 ┌───────▼───────┐
                 │   crawl.py    │
                 │ top 200 crawl │
                 │ near-level BFS│
                 │ job queue     │
                 └───────────────┘
```

---

## Project Structure

```
Royal-Deck-AI/
├── app.py          # Flask routes, request context, response rendering
├── deck.py         # Core deck engine: archetype scoring, deck builder, exact deck queries
├── crawl.py        # Battle log crawler: top players + BFS near-level crawl + job queue
├── db.py           # PostgreSQL connection pool, player upsert, crawl job enqueue
├── helper.py       # Clash Royale API client (rate-limited), card level utilities
├── naming.py       # 80+ deck naming rules (IceBow, LavaLoon, LogBait…) + taglines
├── stats.py        # Battle log sync, profile view builder, collection analysis
├── slots.py        # CLI report: evo/hero slot usage across top-player battles
│
├── schema.sql      # PostgreSQL schema (battles, players, crawl_jobs, my_battles)
│
├── templates/
│   ├── index.html  # Main SPA shell — Arena Command HUD with AJAX routing
│   ├── stats.html  # Stats & profile page
│   └── guide.html  # Archetype guide reader
│
├── guides/         # 10 in-depth Markdown strategy guides
│   ├── bait.md · beatdown.md · bridge-spam.md · control.md · cycle.md
│   ├── siege.md · graveyard.md · hog.md · miner-control.md · royal-giant.md
│
├── Archetypes/     # Plain-text archetype descriptions (reference data)
│   └── Bait · BeatDown · BridgeSpam · Control · Cycle · Siege
│
├── requirements.txt
├── pyproject.toml
└── .env            # CR_TOKEN, DATABASE_URL, MY_TAG
```

---

## How the Deck Engine Works

### 1. Battle Collection (`crawl.py`)
- **Top crawl** — fetches the top 200 Path of Legend players and saves their last 25 battles, tagged `src='top'`
- **Near-level crawl** — BFS from a seed player tag, following opponent tags up to 100 players, tagged `src='crawl'`
- **Job queue** — when a player loads the app, their level band is checked; if fewer than 2,000 battles exist for that band, a crawl job is enqueued and drained by a background worker

### 2. Archetype Scoring (`deck.py`)
For each win condition archetype (Hog Rider, Golem, X-Bow, etc.):
- Aggregates card frequency, evo/hero slot usage, and win rate from the battle database
- Scores each card you own: `freq × 0.6 + (your_level / 16) × 0.4 + evo_bonus`
- Fills an 8-card deck ensuring at least one spell and one air counter
- Final deck score: `win_rate × 0.7 + avg_level_fraction × 0.3`

### 3. Deck Naming (`naming.py`)
Over 80 named rules match specific card combinations in priority order — `IceBow`, `LavaLoon`, `P.E.K.K.A Bridge Spam`, `LogBait`, `Hog EQ`, etc. — before falling back to elixir-cost style classification (Cycle / Control / Beatdown).

### 4. Frontend (`templates/index.html`)
A single-page experience with zero full-page reloads:
- **ArenaRouter** — AJAX fetches new routes, swaps `#arena-main` and `#filter-form` in place
- **ArenaStore** — reactive central state for vault (saved decks), filter persistence, scroll restoration
- **ArenaFilters** — live card picker with include/exclude constraints, win condition selector, elixir cap, min games, sort order
- **ArenaUI** — 3D card tilt physics on hover, toast notifications, mobile drawer, copy-to-clipboard

---

## Setup

### Prerequisites
- Python 3.13+
- PostgreSQL database
- Clash Royale API token from [developer.clashroyale.com](https://developer.clashroyale.com)

### Install

```bash
# Using uv (recommended)
uv sync

# Or pip
pip install -r requirements.txt
```

### Configure `.env`

```env
CR_TOKEN=your_clash_royale_api_token
DATABASE_URL=postgresql://user:password@host:5432/dbname
MY_TAG=#YOURTAG
```

### Initialize Database

```bash
psql $DATABASE_URL -f schema.sql
```

### Seed Battle Data

```bash
# Crawl top 200 players
uv run python crawl.py top

# Run near-level crawl worker (background)
uv run python crawl.py worker

# Or drain the job queue once
uv run python crawl.py drain
```

### Run

```bash
# Development
uv run python app.py

# Production
gunicorn app:app
```

---

## CLI Tools

| Command | Description |
|---------|-------------|
| `uv run python crawl.py top` | Crawl top 200 PoL players |
| `uv run python crawl.py worker` | Continuous near-level crawl worker |
| `uv run python crawl.py drain` | Drain queued crawl jobs (10 min max) |
| `uv run python crawl.py near #TAG` | Crawl from a specific seed tag |
| `uv run python deck.py` | Print top 10 deck recommendations for `MY_TAG` |
| `uv run python slots.py` | Report evo/hero slot usage across top battles |
| `uv run python helper.py` | Print full card profile for `MY_TAG` |

---

## Database Schema

| Table | Purpose |
|-------|---------|
| `battles` | All crawled battles — deck (JSONB), names (GIN-indexed array), win, avg_lvl, src |
| `players` | Seen player tags with average card level |
| `crawl_jobs` | Queue of near-level crawl jobs (queued → running → done/failed) |
| `my_battles` | Personal battle log for the `/stats` page |

---

## Strategy Guides

Ten in-depth guides live in `/guides/` and are served at `/guide/<slug>`:

- **Bait** — spell baiting, rotation counting, LogBait mastery
- **Beatdown** — tank push timing, double elixir strategy, counter-push
- **Bridge Spam** — relentless pressure, split-lane aggression
- **Control** — reactive defense, counter-push windows
- **Cycle** — elixir management, card counting, chip damage
- **Siege** — X-Bow and Mortar placement, defending counter-pushes
- **Graveyard** — spell support, tank pairing, Freeze timing
- **Hog Rider** — building targeting, EQ combos, cycle variants
- **Miner Control** — chip damage, defensive value, Poison synergy
- **Royal Giant** — range advantage, Fisherman pull, cycle variants

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Web framework | Flask 3.x |
| Database | PostgreSQL via psycopg3 + psycopg_pool |
| API | Clash Royale v1 via RoyaleAPI proxy |
| Markdown | Python-Markdown (guide rendering) |
| Frontend | Vanilla JS (no framework), CSS custom properties |
| Fonts | Cinzel · Inter · Rajdhani (Google Fonts) |
| Package manager | uv |
| Production server | Gunicorn |

---

## Key Design Decisions

- **Level-band matching** — decks are filtered to players within ±1.5 levels of your average, so recommendations are actually playable at your progression stage
- **Loose fallback** — if your include/exclude filters return no results, the engine falls back to archetype-level stats (ignoring exact card constraints) and warns you
- **Evo/hero awareness** — the deck builder checks which evolution and hero slots you've unlocked and surfaces that in the UI with ✓/✗ indicators
- **No framework JS** — the entire frontend is ~600 lines of vanilla JS split into four objects: `ArenaStore`, `ArenaRouter`, `ArenaFilters`, `ArenaUI`
- **Cookie persistence** — your player tag is stored in a 30-day cookie so you never have to re-enter it

---

## Future Improvements

Things that would meaningfully extend the project — not polish for its own sake.

**Deck Engine**
- [ ] Multi-win-condition scoring — some of the strongest current meta decks run two win conditions (e.g. Miner + Balloon); the archetype system currently picks only the first match in `WIN_ORDER`
- [ ] Opponent deck awareness — factor in what decks are common at your level band and surface decks with favorable matchup spreads, not just raw win rate
- [ ] Time-decay weighting — battles from the last 3 days should count more than battles from 2 weeks ago; the scoring currently treats all battles equally within the `days=14` window
- [ ] Card upgrade cost awareness — surface how many cards you're close to maxing and weight those higher in recommendations

**Data Collection**
- [ ] Scheduled top crawl — currently manual (`crawl.py top`); a cron job or APScheduler task would keep meta data fresh automatically
- [ ] Challenge battle types — challenge data from top players would add signal for non-ladder archetypes
- [ ] Deduplication of near-level crawl — the BFS can revisit the same player across multiple job seeds; a global `seen` set in the DB would prevent redundant API calls

**Stats Page**
- [ ] Win rate trend chart — a sparkline of win rate over the last 30 days would make the stats page much more useful at a glance
- [ ] Deck matchup matrix — show which decks you win and lose against most, not just aggregate win rate per deck
- [ ] Export battle history — let users download their tracked battles as CSV

**Frontend**
- [ ] Deck share links — encode a deck as a URL so you can send it to a friend without them needing to load the app
- [ ] Keyboard navigation for the card picker — currently mouse/touch only; `Tab` + `Space` support would be a clean addition

**Infrastructure**
- [ ] Docker Compose setup — a `docker-compose.yml` with Flask + PostgreSQL would make local setup a single command
- [ ] Retry backoff on 429 — `helper.py` sleeps 100ms between requests but doesn't retry on rate limit responses; exponential backoff would make large crawls more resilient

---

## A Note

This started as a personal tool — tired of copy-pasting deck lists from YouTube videos built for maxed-out accounts. The idea was simple: find what actually wins at *my* level, with *my* cards.

It grew from there. The BFS crawl, the archetype scoring weights, the 80+ naming rules, the vanilla JS SPA — none of it was planned upfront. Each piece got added when the previous one exposed a gap.

If you want to extend this, the cleanest entry points are `deck.py` (scoring logic) and `crawl.py` (data collection). Everything else is plumbing around those two.

---

## License

MIT License — Copyright (c) 2026

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.

> This project is not affiliated with or endorsed by Supercell. Clash Royale is a trademark of Supercell Oy. Use of the Clash Royale API is subject to [Supercell's Fan Content Policy](https://supercell.com/en/fan-content-policy/).

---

## Contact

Built and maintained by **Indiser**.

- GitHub issues are the best place for bugs or feature requests
- If something breaks, the most useful thing to include is your player tag, the route you were on, and the error from the Flask console
