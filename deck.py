from collections import Counter, defaultdict

from db import pool
from helper import MY_TAG, enc, get, real_level

WIN_CONS = {
    "Hog Rider", "Giant", "Royal Giant", "Goblin Giant", "Electro Giant", "Battle Ram",
    "Ram Rider", "P.E.K.K.A", "Mega Knight", "Balloon", "Golem", "Lava Hound",
    "Elixir Golem", "Goblin Barrel", "Graveyard", "Royal Hogs", "Three Musketeers",
    "Wall Breakers", "Miner", "Goblin Drill", "X-Bow", "Mortar"
}


WIN_ORDER = ["X-Bow", "Mortar", "Lava Hound", "Golem", "Electro Giant", "Goblin Giant",
             "Graveyard", "Balloon", "P.E.K.K.A", "Sparky", "Ram Rider", "Royal Giant",
             "Giant", "Hog Rider", "Royal Hogs", "Goblin Drill", "Miner", "Battle Ram",
             "Goblin Barrel", "Elixir Golem", "Skeleton Barrel"]

def archetype(names):
    return next((w for w in WIN_ORDER if w in names), None)

SPELLS = {"Zap", "Arrows", "Fireball", "Poison", "Lightning", "Rocket", "The Log",
          "Giant Snowball", "Barbarian Barrel", "Earthquake", "Vines", "Freeze",
          "Tornado", "Void", "Goblin Curse", "Royal Delivery", "Rage", "Clone"}
AIR = {"Archers", "Musketeer", "Mega Minion", "Minions", "Minion Horde", "Baby Dragon",
       "Inferno Dragon", "Electro Wizard", "Wizard", "Dart Goblin", "Spear Goblins",
       "Flying Machine", "Hunter", "Archer Queen", "Bats", "Firecracker", "Zappies",
       "Phoenix", "Electro Dragon", "Tesla", "Inferno Tower", "Princess"}


def _where(src, lvl, days, include, exclude):
    w = ["battled_at > now() - make_interval(days => %s)"]
    a = [days]
    if src:
        w.append("src = %s")
        a.append(src)
    if lvl:
        w.append("avg_lvl BETWEEN %s AND %s")
        a += list(lvl)
    if include:
        w.append("names @> %s::text[]")
        a.append(list(include))
    if exclude:
        w.append("NOT (names && %s::text[])")
        a.append(list(exclude))
    return " AND ".join(w), a


def fetch(src=None, lvl=None, days=14, include=(), exclude=()):
    where, args = _where(src, lvl, days, include, exclude)
    with pool.connection() as c:
        return c.execute(f"SELECT deck, win FROM battles WHERE {where}", args).fetchall()

def fill(a, names, owned, force=()):
    deck = [a]
    state = {"champ": owned[a]["rarity"] == "champion"}

    def add(n):
        if n in deck or len(deck) == 8:
            return
        if owned[n]["rarity"] == "champion":
            if state["champ"]:
                return
            state["champ"] = True
        deck.append(n)

    for n in force:
        if n in owned:
            add(n)
    for group in (SPELLS, AIR):
        if not any(c in group for c in deck):
            for n in names:
                if n in group and n not in deck:
                    before = len(deck)
                    add(n)
                    if len(deck) > before:
                        break
    for n in names:
        add(n)
    return deck if len(deck) == 8 else None

def my_owned(tag):
    p = get(f"/players/{enc(tag)}")
    return {c["name"]: c for c in p["cards"]}


def has_evo(c):
    return c.get("evolutionLevel", 0) in (1, 3)


def has_hero(c):
    return c.get("evolutionLevel", 0) in (2, 3)


def load_archetypes(src=None, include=(), exclude=(), lvl=None):
    arch = defaultdict(lambda: {
        "games": 0, "wins": 0,
        "cards": Counter(), "evos": Counter(), "heroes": Counter(),
    })
    for deck, win in fetch(src, lvl, include=include, exclude=exclude):
        names = [n for n, _ in deck]
        a = archetype(names)
        if not a:
            continue
        s = arch[a]
        s["games"] += 1
        s["wins"] += win
        s["cards"].update(names)
        for n, el in deck:
            if el == 1:
                s["evos"][n] += 1
            elif el == 2:
                s["heroes"][n] += 1
    return arch


def build_decks(owned, src=None, min_games=8, freq_w=0.6, evo_bonus=0.1,
                include=(), exclude=(), loose=False, lvl=None):
    out = []
    inc_wc = [c for c in include if c in WIN_ORDER]
    stats = load_archetypes(src, lvl=lvl) if loose else load_archetypes(src, include, exclude, lvl)
    for a, s in stats.items():
        if a not in owned or a in exclude or s["games"] < min_games:
            continue
        if inc_wc and a not in inc_wc:
            continue
        cand = []
        for name, n in s["cards"].items():
            if name == a or name in WIN_CONS or name not in owned or name in exclude:
                continue
            freq = n / s["games"]
            ratio = real_level(owned[name]) / 16
            bonus = evo_bonus if has_evo(owned[name]) and s["evos"][name] else 0
            cand.append((freq * freq_w + ratio * (1 - freq_w) + bonus, name))
        cand.sort(reverse=True)

        deck = fill(a, [n for _, n in cand], owned, force=include)
        if not deck or any(c not in deck for c in include):
            continue

        lvls = [real_level(owned[c]) for c in deck]
        elixir = sum(owned[c].get("elixirCost", 0) for c in deck) / 8
        wr = s["wins"] / s["games"]
        score = wr * 0.7 + (sum(lvls) / 8 / 16) * 0.3

        my_evos = sorted((c for c in deck if has_evo(owned[c])),
                         key=lambda c: -s["evos"][c])[:2]
        my_heroes = sorted((c for c in deck if has_hero(owned[c])),
                           key=lambda c: -s["heroes"][c])[:1]
        out.append({
            "score": score, "arch": a, "wr": wr, "games": s["games"],
            "lvl": sum(lvls) / 8, "elixir": elixir, "deck": deck,
            "my_evos": my_evos, "my_heroes": my_heroes,
            "meta_evos": s["evos"].most_common(3),
            "meta_heroes": s["heroes"].most_common(3),
        })
    return sorted(out, key=lambda d: -d["score"])


def search(owned, src, include, exclude, min_games, lvl=None):
    out = build_decks(owned, src, min_games, include=include, exclude=exclude, lvl=lvl)
    if out or not (include or exclude):
        return out, False
    return build_decks(owned, src, min_games, include=include, exclude=exclude,
                       loose=True, lvl=lvl), True

def exact_decks(src=None, min_games=3, limit=20, include=(), exclude=(), lvl=None, days=14):
    where, args = _where(src, lvl, days, include, exclude)
    sql = f"""SELECT deck, count(*) AS g, avg(win)::float AS wr FROM battles
              WHERE {where} GROUP BY deck HAVING count(*) >= %s
              ORDER BY g DESC, wr DESC LIMIT %s"""
    with pool.connection() as c:
        rows = c.execute(sql, args + [min_games, limit]).fetchall()
    return [{"deck": d, "games": g, "wr": wr} for d, g, wr in rows]

def fmt(pairs, games):
    return ", ".join(f"{n} {c / games:.0%}" for n, c in pairs) or "-"


if __name__ == "__main__":
    owned = my_owned(MY_TAG)
    results = build_decks(owned)
    if not results:
        print("no archetype with enough games. run: uv run .\\deck.py collect")
    for d in results[:10]:
        print(f"\n{d['arch']} | score {d['score']:.2f} | meta wr {d['wr']:.0%} over {d['games']} games | "
              f"your avg lvl {d['lvl']:.1f} | elixir {d['elixir']:.1f}")
        print("  deck:", ", ".join(d["deck"]))
        print("  YOUR evo slots:", ", ".join(d["my_evos"]) or "none owned in this deck")
        print("  YOUR hero slot:", ", ".join(d["my_heroes"]) or "none owned")
        print("  META evo slots:", fmt(d["meta_evos"], d["games"]))
        print("  META hero slots:", fmt(d["meta_heroes"], d["games"]))