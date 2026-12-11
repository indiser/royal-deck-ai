import sys
from collections import Counter, defaultdict

from db import pool
from deck import my_owned
from helper import MY_TAG


def kind(level):
    return {1: "EVO", 2: "HERO", 3: "EVO+HERO"}.get(level)


def report(top=12):
    with pool.connection() as c:
        rows = c.execute("SELECT deck, win FROM battles WHERE src='top'").fetchall()
    total = len(rows)
    if not total:
        print("empty. run: uv run .\\slots.py collect")
        return

    owned = my_owned(MY_TAG)
    mine = {n for n, c in owned.items() if c.get("evolutionLevel", 0) in (1, 3)}

    print(f"games: {total}")
    print("evolutionLevel values seen:", dict(Counter(l for d, _ in rows for _, l in d)))

    usage = defaultdict(lambda: [0, 0])  # (card, kind) -> [games, wins]
    combos = defaultdict(lambda: [0, 0])
    for deck, win in rows:
        evos = sorted(n for n, l in deck if l in (1, 3))
        heroes = sorted(n for n, l in deck if l in (2, 3))
        for n, l in deck:
            k = kind(l)
            if k:
                usage[(n, k)][0] += 1
                usage[(n, k)][1] += win
        if evos or heroes:
            key = (tuple(evos), tuple(heroes))
            combos[key][0] += 1
            combos[key][1] += win

    for label, want in (("EVO", ("EVO", "EVO+HERO")), ("HERO", ("HERO", "EVO+HERO"))):
        print(f"\ntop {label} slot cards:")
        items = [(g, w, n, k) for (n, k), (g, w) in usage.items() if k in want]
        for g, w, n, k in sorted(items, reverse=True)[:top]:
            flag = "  <- YOU HAVE EVO" if label == "EVO" and n in mine else ""
            print(f"  {n:<20} {g / total:>4.0%} of decks | wr {w / g:.0%} | {g} games{flag}")

    print("\ntop evo + hero slot combos:")
    for (evos, heroes), (g, w) in sorted(combos.items(), key=lambda x: -x[1][0])[:top]:
        print(f"  evo: {', '.join(evos) or '-'} | hero: {', '.join(heroes) or '-'} "
              f"| {g / total:.0%} of decks | wr {w / g:.0%}")

    print("\nyour evos unlocked:", sorted(mine) or "none")


if __name__ == "__main__":
    report()