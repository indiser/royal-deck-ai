import json
import time
from collections import Counter, defaultdict

from db import pool
from helper import enc, get, is_evo, is_hero, real_level
from naming import deck_info

_sync = {}  # tag -> last sync time

HEADLINE = [
    ("King tower level", "kingTowerLevel"), ("Collection level", "collectionLevel"),
    ("Current streak (API)", "currentWinLoseStreak"),
    ("Trophies", "trophies"), ("Best trophies", "bestTrophies"),
    ("Old trophy road best", "legacyTrophyRoadHighScore"),
    ("Wins", "wins"), ("Losses", "losses"), ("Battles", "battleCount"),
    ("Three-crown wins", "threeCrownWins"), ("Star points", "starPoints"),
    ("Challenge max wins", "challengeMaxWins"), ("Challenge cards won", "challengeCardsWon"),
    ("Tournament battles", "tournamentBattleCount"), ("Tournament cards won", "tournamentCardsWon"),
    ("Donations (week)", "donations"), ("Donations received", "donationsReceived"),
    ("Total donations", "totalDonations"), ("War day wins", "warDayWins"),
    ("Clan cards collected", "clanCardsCollected"),
]
SKIP = {"cards", "supportCards", "currentDeck", "badges", "achievements", "clan", "arena",
        "name", "tag", "currentPathOfLegendSeasonResult", "lastPathOfLegendSeasonResult",
        "bestPathOfLegendSeasonResult", "expLevel", "expPoints", "totalExpPoints",
        "currentDeckSupportCards", "currentFavouriteCard"} | {k for _, k in HEADLINE}
RARITIES = ("common", "rare", "epic", "legendary", "champion")


def fmt(v):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def strip(v):
    if isinstance(v, dict):
        v = {k: strip(x) for k, x in v.items() if k != "iconUrls"}
    return v


# ---------- battle log ----------
def sync_battles(tag, every=300):
    if time.time() - _sync.get(tag, 0) < every:
        return 0
    log = get(f"/players/{enc(tag)}/battlelog")
    _sync[tag] = time.time()
    new = 0
    with pool.connection() as c:
        for b in log:
            me = (b.get("team") or [{}])[0]
            opp = (b.get("opponent") or [{}])[0]
            if not me.get("cards"):
                continue
            mc, oc = me.get("crowns", 0), opp.get("crowns", 0)
            res = "W" if mc > oc else "L" if mc < oc else "D"
            mode = (b.get("gameMode") or {}).get("name") or b.get("type", "?")
            cur = c.execute(
                """INSERT INTO my_battles VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (id) DO NOTHING""",
                (f"{tag}-{b['battleTime']}", tag, b["battleTime"], mode,
                 json.dumps(sorted([x["name"], x.get("evolutionLevel", 0)] for x in me["cards"])),
                 res, mc, oc, me.get("trophyChange"),
                 json.dumps(sorted([x["name"], x.get("evolutionLevel", 0)] for x in opp.get("cards", [])))))
            new += cur.rowcount
    return new


def group(items):
    g = defaultdict(lambda: [0, 0, 0])
    for k, res in items:
        g[k][0] += 1
        g[k][1] += res == "W"
        g[k][2] += res == "L"
    return g


def rows_from(g, limit=15):
    out = [{"k": k, "n": n, "w": w, "l": l, "wr": w / n} for k, (n, w, l) in g.items()]
    return sorted(out, key=lambda r: -r["n"])[:limit]


def tracked(tag, cat=None):
    with pool.connection() as c:
        rows = c.execute(
            "SELECT ts, mode, deck, result, crowns, opp_crowns, trophy, opp_deck "
            "FROM my_battles WHERE tag=%s ORDER BY ts", (tag,)).fetchall()
    if not rows:
        return None
    n = len(rows)
    w = sum(r[3] == "W" for r in rows)
    l = sum(r[3] == "L" for r in rows)
    d = n - w - l

    best_w = best_l = cur = 0
    last = None
    for r in rows:
        cur = cur + 1 if r[3] == last else 1
        last = r[3]
        if last == "W":
            best_w = max(best_w, cur)
        if last == "L":
            best_l = max(best_l, cur)

    mine = defaultdict(list)
    for r in rows:
        mine[r[2]].append(r[3])
    decks = []
    for dj, res in mine.items():
        names = [x for x, _ in json.loads(dj)]
        info = deck_info(names, cat)
        decks.append({"name": info["name"], "cards": ", ".join(names), "n": len(res),
                      "w": res.count("W"), "l": res.count("L"), "wr": res.count("W") / len(res)})
    decks.sort(key=lambda x: -x["n"])

    vs = group((deck_info([x for x, _ in json.loads(r[7])], cat)["name"] if r[7] != "[]" else "unknown", r[3])
               for r in rows)
    trophies = [r[6] for r in rows if r[6] is not None]
    return {
        "n": n, "w": w, "l": l, "d": d, "wr": w / n,
        "three_w": sum(r[3] == "W" and r[4] == 3 for r in rows),
        "three_l": sum(r[3] == "L" and r[5] == 3 for r in rows),
        "crowns_for": sum(r[4] for r in rows) / n,
        "crowns_against": sum(r[5] for r in rows) / n,
        "trophy_net": sum(trophies) if trophies else None,
        "form": [r[3] for r in rows[-20:]][::-1],
        "streak": f"{cur}{last}", "best_w": best_w, "best_l": best_l,
        "first": rows[0][0][:8], "last": rows[-1][0][:8],
        "modes": rows_from(group((r[1], r[3]) for r in rows)),
        "decks": decks[:15],
        "vs": rows_from(vs),
    }


# ---------- profile ----------
def collection(p, cat):
    cards = p.get("cards", [])
    rows = []
    for c in cards:
        icons = c.get("iconUrls", {})
        rows.append({
            "name": c["name"], "img": icons.get("medium"), "rarity": c.get("rarity", "?"),
            "lvl": real_level(c), "to_max": c["maxLevel"] - c["level"],
            "copies": c.get("count", 0), "cost": c.get("elixirCost", "?"),
            "evo": is_evo(c), "can_evo": "evolutionMedium" in icons,
            "hero": is_hero(c), "can_hero": "heroMedium" in icons,
        })
    rows.sort(key=lambda r: (-r["lvl"], r["name"]))
    lv = Counter(r["lvl"] for r in rows)
    top = max(lv.values()) if lv else 1
    levels = [{"lvl": i, "n": lv.get(i, 0), "pct": lv.get(i, 0) / top * 100} for i in range(1, 17)]

    rarity = []
    for ra in RARITIES:
        g = [r for r in rows if r["rarity"] == ra]
        total = sum(1 for c in cat.values() if c.get("rarity") == ra)
        if g or total:
            rarity.append({"name": ra, "own": len(g), "total": total or "?",
                           "avg": sum(r["lvl"] for r in g) / len(g) if g else 0,
                           "maxed": sum(r["lvl"] >= 16 for r in g),
                           "copies": sum(r["copies"] for r in g)})
    own = {r["name"] for r in rows}
    missing = sorted(((n, c.get("rarity", "?"), c.get("iconUrls", {}).get("medium"))
                      for n, c in cat.items() if n not in own), key=lambda x: x[0])
    n = len(rows) or 1
    tiles = [
        ("Cards owned", f"{len(rows)} / {len(cat) or '?'}"),
        ("Average level", f"{sum(r['lvl'] for r in rows) / n:.2f}"),
        ("Max level cards", sum(r["lvl"] >= 16 for r in rows)),
        ("Level 13+", sum(r["lvl"] >= 13 for r in rows)),
        ("Level 11+", sum(r["lvl"] >= 11 for r in rows)),
        ("Spare copies held", fmt(sum(r["copies"] for r in rows))),
        ("Evos unlocked", f"{sum(r['evo'] for r in rows)} / {sum(r['can_evo'] for r in rows)}"),
        ("Heroes unlocked", f"{sum(r['hero'] for r in rows)} / {sum(r['can_hero'] for r in rows)}"),
    ]
    return {"rows": rows, "levels": levels, "rarity": rarity, "missing": missing, "tiles": tiles,
            "evos": [r["name"] for r in rows if r["evo"]],
            "heroes": [r["name"] for r in rows if r["hero"]]}


def current_deck(p, cat):
    cards = p.get("currentDeck", [])
    if not cards:
        return None
    names = [c["name"] for c in cards]
    costs = [c.get("elixirCost") or cat.get(c["name"], {}).get("elixirCost") for c in cards]
    costs = [x for x in costs if x]
    lv = [real_level(c) for c in cards if "level" in c and "maxLevel" in c]
    info = deck_info(names, cat)
    return {"name": info["name"], "guide": info["guide"],
            "elixir": sum(costs) / len(costs) if costs else 0,
            "lvl": sum(lv) / len(lv) if lv else 0,
            "cards": [{"name": c["name"], "img": c.get("iconUrls", {}).get("medium"),
                       "lvl": real_level(c) if "level" in c and "maxLevel" in c else "?"} for c in cards]}


def profile_view(p, cat):
    tiles = [(lab, fmt(p[k])) for lab, k in HEADLINE if k in p]
    fav = p.get("currentFavouriteCard")
    if isinstance(fav, dict):
        tiles.append(("Favourite card", fav.get("name", "?")))
    w, l = p.get("wins"), p.get("losses")
    if w is not None and l:
        tiles.append(("Win rate", f"{w / (w + l):.1%}"))
        tiles.append(("Win / loss ratio", f"{w / l:.2f}"))
    if w and p.get("threeCrownWins") is not None:
        tiles.append(("Three-crown share of wins", f"{p['threeCrownWins'] / w:.1%}"))

    pol = []
    for k, lab in (("currentPathOfLegendSeasonResult", "Current season"),
                   ("lastPathOfLegendSeasonResult", "Last season"),
                   ("bestPathOfLegendSeasonResult", "Best season")):
        v = p.get(k)
        if isinstance(v, dict):
            pol.append((lab, ", ".join(f"{a} {fmt(b)}" for a, b in v.items())))

    clan = p.get("clan") or {}
    extra = []
    for k, v in p.items():
        if k in SKIP:
            continue
        v = strip(v)
        if isinstance(v, (dict, list)):
            v = json.dumps(v)[:300]
        extra.append((k, fmt(v)))

    return {
        "head": {"name": p.get("name", "?"), "tag": p.get("tag", ""),
                 "clan": clan.get("name", "no clan"), "role": p.get("role", ""),
                 "arena": (p.get("arena") or {}).get("name", "?")},
        "tiles": tiles, "pol": pol, "coll": collection(p, cat), "deck": current_deck(p, cat),
        "support": [(c["name"], real_level(c))
                    for c in (p.get("currentDeckSupportCards") or p.get("supportCards", []))],
        "ach": [{"name": a.get("name"), "stars": a.get("stars"), "value": a.get("value"),
                 "target": a.get("target"), "info": a.get("info", "")} for a in p.get("achievements", [])],
        "badges": sorted(({"name": b.get("name"), "level": b.get("level"), "max": b.get("maxLevel"),
                           "progress": b.get("progress"), "target": b.get("target")}
                          for b in p.get("badges", [])), key=lambda b: str(b["name"])),
        "extra": extra,
    }