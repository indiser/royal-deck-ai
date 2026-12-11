import re
import time

import requests
from flask import Flask, make_response, render_template, request, abort
from naming import deck_info, GUIDES
from helper import enc, get, real_level
from stats import profile_view, sync_battles, tracked
from pathlib import Path
import markdown
from deck import WIN_ORDER, archetype, exact_decks, my_owned, search
from db import add_player, band_count, enqueue

GUIDE_DIR = Path(__file__).parent / "guides"
app = Flask(__name__)
_own = {}  # tag -> (time, owned)
_cat = {}
ORDER = {1: 0, 2: 1, 0: 2}
ICON = {1: "evolutionMedium", 2: "heroMedium"}
TAG_RE = re.compile(r"^[0289PYLQGRJCUV]{3,15}$")
EMPTY_F = {"inc": [], "exc": [], "wc": None, "me": None, "mg": None, "so": "best"}
_prof = {}


def profile_cached(tag):
    t, p = _prof.get(tag, (0, None))
    if not p or time.time() - t > 300:
        p = get(f"/players/{enc(tag)}")
        _prof[tag] = (time.time(), p)
    return p


def clean_tag(raw):
    raw = (raw or "").strip().upper().replace("O", "0").lstrip("#")
    return "#" + raw if TAG_RE.match(raw) else None

def my_level(owned):
    lv = sorted((real_level(c) for c in owned.values()), reverse=True)[:16]
    return sum(lv) / len(lv) if lv else 9.0


def level_band(owned, width=1.5):
    m = my_level(owned)
    return round(m - width, 1), round(m + width, 1)

def ctx():
    """-> (tag, owned, cat, error)"""
    typed = request.args.get("tag")
    tag = clean_tag(typed) or clean_tag(request.cookies.get("tag"))
    if not tag:
        return None, None, None, ("That tag is not valid." if typed else None)
    try:
        t, owned = _own.get(tag, (0, None))
        if not owned or time.time() - t > 600:
            owned = my_owned(tag)
            _own[tag] = (time.time(), owned)
            lv = my_level(owned)
            add_player(tag, lv)
            enqueue(tag, lv)
        if not _cat:
            _cat.update({c["name"]: c for c in get("/cards")["items"]})
    except requests.HTTPError as e:
        code = e.response.status_code
        msg = {404: "Tag not found. Check it in game: profile, under your name.",
               403: "API key or IP rejected. Server problem, not your tag.",
               429: "Rate limited. Wait a minute."}.get(code, f"API error {code}.")
        return tag, None, None, msg
    except requests.RequestException:
        return tag, None, None, "API unreachable."
    return tag, owned, _cat, None


def parse(src):
    def num(k, cast):
        try:
            return cast(request.args.get(k, ""))
        except ValueError:
            return None

    inc = [c for c in request.args.getlist("inc") if c in src][:2]
    exc = [c for c in request.args.getlist("exc") if c in src and c not in inc][:3]
    wc = request.args.get("wc")
    return {"inc": inc, "exc": exc, "wc": wc if wc in WIN_ORDER else None,
            "me": num("me", float), "mg": num("mg", int),
            "so": request.args.get("so", "best")}


def make(owned, cat, pairs, title, sub, wr, games):
    """pairs = [(card name, 0 normal | 1 evo | 2 hero)]"""
    pairs = sorted(pairs, key=lambda p: ORDER.get(p[1], 2))
    cards, lvls = [], []
    for name, k in pairs:
        c = cat.get(name, {})
        icons = c.get("iconUrls", {})
        mine = owned.get(name)
        slot_ok = None
        if mine:
            lvls.append(real_level(mine))
            have = mine.get("evolutionLevel", 0)
            if k == 1:
                slot_ok = have in (1, 3)
            if k == 2:
                slot_ok = have in (2, 3)
        cards.append({
            "name": name,
            "img": icons.get(ICON.get(k, "")) or icons.get("medium"),
            "no_art": bool(k) and not icons.get(ICON.get(k, "")),
            "kind": {1: "EVO", 2: "HERO"}.get(k),
            "cost": c.get("elixirCost", "?"),
            "lvl": real_level(mine) if mine else None,
            "slot_ok": slot_ok,
        })
    costs = [c["cost"] for c in cards if isinstance(c["cost"], (int, float))]
    ids = ";".join(str(cat[n]["id"]) for n, _ in pairs if n in cat)
    slots = ";".join(str(k) for n, k in pairs if n in cat)
    info = deck_info([n for n, _ in pairs], cat)
    return {
        "title": info["name"], "guide": info["guide"], "tagline": info["tagline"],
        "sub": sub, "cards": cards, "wr": wr, "games": games,
        "elixir": sum(costs) / len(costs) if costs else 0,
        "avg_lvl": sum(lvls) / len(lvls) if lvls else 0,
        "own": f"you own {len(lvls)}/8" + (f" · your avg lvl {sum(lvls) / len(lvls):.1f}" if lvls else ""),
        "link": f"https://link.clashroyale.com/en?clashroyale://copyDeck?deck={ids}&slots={slots}&l=Royals&tt=159000000",
        "text": ", ".join(n for n, _ in pairs),
    }

def page_size(default):
    try:
        n = int(request.args.get("n", default))
    except ValueError:
        n = default
    return max(default, min(n, 200))

def finish(decks, f, n):
    if f["me"]:
        decks = [d for d in decks if d["elixir"] <= f["me"]]
    key = {"wr": lambda d: -d["wr"], "games": lambda d: -d["games"],
           "lvl": lambda d: -d["avg_lvl"]}.get(f["so"])
    if key:
        decks = sorted(decks, key=key)
    return decks[:n], len(decks) > n


def show(tag, heading, note, decks, f, src, loose=False, more=None):
    pick = sorted(({"name": n, "img": c.get("iconUrls", {}).get("medium")} for n, c in src.items()),
                  key=lambda p: p["name"])
    resp = make_response(render_template(
        "index.html", decks=decks, heading=heading, note=note, f=f, pick=pick,
        wincons=WIN_ORDER, loose=loose, tag=tag or "", more_n=more))
    if tag and src:
        resp.set_cookie("tag", tag.lstrip("#"), max_age=60 * 60 * 24 * 30, samesite="Lax")
    return resp


def landing(tag, err):
    return show(tag, "Enter your player tag",
                err or "Find it in game: tap your name, tag is under it. Then press Load.",
                [], EMPTY_F, {})

@app.route("/guide/<slug>")
def guide(slug):
    f = GUIDE_DIR / f"{slug}.md"
    if slug not in GUIDES or not f.exists():
        abort(404)
    body = markdown.markdown(f.read_text(encoding="utf-8"), extensions=["nl2br"])
    return render_template("guide.html", title=GUIDES[slug], body=body)

@app.route("/")
def mine():
    tag, owned, cat, err = ctx()
    if err or not owned:
        return landing(tag, err)
    f = parse(owned)  # pickers: only cards you own
    band = level_band(owned)
    raw, loose = search(owned, None, tuple(f["inc"]), tuple(f["exc"]), f["mg"] or 8, band)
    decks = []
    for d in raw:
        if f["wc"] and d["arch"] != f["wc"]:
            continue
        pairs = [(n, 1 if n in d["my_evos"] else 0) for n in d["deck"]]
        sub = f"near-level wr {d['wr']:.0%} over {d['games']} games · avg lvl {d['lvl']:.1f}"
        decks.append(make(owned, cat, pairs, d["arch"], sub, d["wr"], d["games"]))
    step = 10
    n = page_size(step)
    shown, has_more = finish(decks, f, n)
    note = "Your best cards inside near-level archetypes."
    if band_count(*band) < 200:
        note = "Collecting battles for your level. Refresh in a few minutes."
    return show(tag, "Built for you", note, shown, f, owned, loose, more=n + step if has_more else None)


def exact_page(src, default_min, heading, note, use_band):
    tag, owned, cat, err = ctx()
    if err or not owned:
        return landing(tag, err)
    f = parse(cat)  # any card
    band = level_band(owned)
    note = note.format(lo=band[0], hi=band[1])
    decks = []
    for d in exact_decks(src, f["mg"] or default_min, 200, tuple(f["inc"]), tuple(f["exc"]),
                         lvl=band if use_band else None):
        arch = archetype([n for n, _ in d["deck"]])
        if f["wc"] and arch != f["wc"]:
            continue
        decks.append(make(owned, cat, d["deck"], arch or "No win con",
                          f"{d['games']} games · wr {d['wr']:.0%}", d["wr"], d["games"]))
    step = 20
    n = page_size(step)
    shown, has_more = finish(decks, f, n)
    return show(tag, heading, note, shown, f, cat, more=n + step if has_more else None)


@app.route("/meta")
def meta():
    return exact_page("top", 3, "Meta (top 200)",
                      "Exact decks top players ran. Levels 15-16, many evos and heroes.", False)


@app.route("/near")
def near():
    return exact_page(None, 2, "Near your level",
                      "Exact decks from players at level {lo}-{hi}.", True)

@app.route("/stats")
def stats_page():
    tag, owned, cat, err = ctx()
    if err or not owned:
        return landing(tag, err)
    try:
        p = profile_cached(tag)
    except requests.RequestException:
        return landing(tag, "API error loading profile.")
    note = ""
    try:
        sync_battles(tag)
    except requests.RequestException:
        note = "Battle log sync failed. Showing saved battles only."
    resp = make_response(render_template(
        "stats.html", tag=tag, note=note, P=profile_view(p, cat), B=tracked(tag, cat)))
    resp.set_cookie("tag", tag.lstrip("#"), max_age=60 * 60 * 24 * 30, samesite="Lax")
    return resp

if __name__ == "__main__":
    app.run(debug=True)