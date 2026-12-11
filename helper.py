import os
import json
import requests
from urllib.parse import quote
from dotenv import load_dotenv
import time
import threading

load_dotenv()
TOKEN = os.environ.get("CR_TOKEN")
MY_TAG = os.environ.get("MY_TAG", "#")
BASE = "https://proxy.royaleapi.dev/v1"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
_lock = threading.Lock()
_last = 0.0


def get(path):
    global _last
    with _lock:
        wait = 0.1 - (time.time() - _last)
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
    r = requests.get(f"{BASE}{path}", headers=HEADERS, timeout=15)
    r.raise_for_status()
    return r.json()



def enc(tag):
    return quote(tag if tag.startswith("#") else f"#{tag}", safe="")


def real_level(c):
    return c["level"] + (16 - c["maxLevel"])


def is_evo(c):
    return c.get("evolutionLevel", 0) in (1, 3)


def is_hero(c):
    return c.get("evolutionLevel", 0) in (2, 3)


def my_cards(tag):
    """name -> level fraction of 16, using in-game level"""
    p = get(f"/players/{enc(tag)}")
    return {c["name"]: real_level(c) / 16 for c in p["cards"]}


def show_profile(tag):
    p = get(f"/players/{enc(tag)}")
    cards = p["cards"]

    print(f"{p['name']} | trophies {p['trophies']} (best {p['bestTrophies']})")
    print(f"arena: {p.get('arena', {}).get('name')}")

    print("\nraw non-card fields (find king level here):")
    for k, v in p.items():
        if k not in ("cards", "supportCards", "currentDeck", "badges", "achievements", "clan", "arena"):
            print(f"  {k}: {v}")

    print("\nevolutionLevel values seen:",
          sorted({c.get("evolutionLevel") for c in cards if "evolutionLevel" in c}))

    evos = [c["name"] for c in cards if is_evo(c)]
    heroes = [c["name"] for c in cards if is_hero(c)]
    print(f"\ntotal cards: {len(cards)}")
    print(f"evos unlocked ({len(evos)}): {evos}")
    print(f"heroes unlocked ({len(heroes)}): {heroes}")
    print(f"hero-capable, not owned: {sum('heroMedium' in c.get('iconUrls', {}) for c in cards) - len(heroes)}")

    print("\nby rarity:")
    for rarity in ("common", "rare", "epic", "legendary", "champion"):
        group = [c for c in cards if c["rarity"] == rarity]
        if group:
            avg = sum(real_level(c) for c in group) / len(group)
            print(f"  {rarity}: {len(group)} cards, avg lvl {avg:.1f}")

    print("\nsupport (tower) cards:")
    for c in p.get("supportCards", []):
        print(f"  {c['name']} lvl {real_level(c)}")

    print("\nall cards:")
    for c in sorted(cards, key=real_level, reverse=True):
        tags = ("EVO " if is_evo(c) else "") + ("HERO" if is_hero(c) else "")
        print(f"  {c['name']:<22} lvl {real_level(c):>2}  {c['rarity']:<9} {c['count']:>5} copies {tags}")


if __name__ == "__main__":
    show_profile(MY_TAG)