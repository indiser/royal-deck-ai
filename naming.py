BRIDGE = {"Battle Ram", "Bandit", "Royal Ghost", "Ram Rider"}
BAIT = {"Goblin Gang", "Princess", "Skeleton Army", "Dart Goblin", "Rascals", "Skeletons"}
SPELLBAIT = {"Minion Horde", "Skeleton Army", "Rascals", "Guards", "Skeleton Barrel",
             "Goblin Gang", "Princess", "Dart Goblin", "Goblin Barrel"}

WINCONS = ["Hog Rider", "Giant", "Royal Giant", "Goblin Giant", "Electro Giant", "Battle Ram",
           "Ram Rider", "P.E.K.K.A", "Mega Knight", "Balloon", "Golem", "Lava Hound",
           "Elixir Golem", "Goblin Barrel", "Graveyard", "Royal Hogs", "Three Musketeers",
           "Wall Breakers", "Miner", "Goblin Drill", "X-Bow", "Mortar"]

GUIDES = {
    "bait": "Bait Decks", "beatdown": "Beatdown", "bridge-spam": "Bridge Spam",
    "control": "Control", "cycle": "Cycle", "siege": "Siege (X-Bow and Mortar)",
    "graveyard": "Graveyard", "hog": "Hog Rider", "miner-control": "Miner Control",
    "royal-giant": "Royal Giant",
}
TAGLINES = {
    "bait": "Force opponents into bad trades",
    "beatdown": "Heavy tank pushes with overwhelming force",
    "bridge-spam": "Relentless aggressive pressure",
    "control": "Defensive gameplay and counter-pushes",
    "cycle": "Fast rotation and chip damage",
    "siege": "Long-range building attacks",
    "graveyard": "Spell-based skeleton pressure",
    "hog": "Fast building-targeting pressure",
    "miner-control": "Chip damage plus tight defense",
    "royal-giant": "Range outpaces buildings",
}


def has(s, *cards):
    return all(c in s for c in cards)


def cheap(e, x):
    return e is not None and e <= x


# (name, guide slug, test). First match wins.
RULES = [
    # Siege
    ("IceBow", "siege", lambda s, e: has(s, "X-Bow", "Ice Wizard", "Tornado")),
    ("QueenBow", "siege", lambda s, e: has(s, "X-Bow", "Archer Queen")),
    ("X-Bow Rocket", "siege", lambda s, e: has(s, "X-Bow", "Rocket")),
    ("X-Bow Cycle", "siege", lambda s, e: "X-Bow" in s),
    ("Mortar Bait", "siege", lambda s, e: "Mortar" in s and len(s & SPELLBAIT) >= 3),
    ("Mortar Miner", "siege", lambda s, e: has(s, "Mortar", "Miner")),
    ("Mortar Cycle", "siege", lambda s, e: "Mortar" in s),

    # Multi-wincon hybrids (must beat single wincons)
    ("Giant Graveyard", "graveyard", lambda s, e: has(s, "Giant", "Graveyard")),
    ("LavaLoon", "beatdown", lambda s, e: has(s, "Lava Hound", "Balloon")),
    ("Lava Miner", "beatdown", lambda s, e: has(s, "Lava Hound", "Miner")),
    ("Miner Loon", "cycle", lambda s, e: has(s, "Miner", "Balloon")),
    ("LumberLoon", "cycle", lambda s, e: has(s, "Lumberjack", "Balloon")),
    ("Hog MK", "hog", lambda s, e: has(s, "Hog Rider", "Mega Knight")),
    ("Hog RG", "hog", lambda s, e: has(s, "Hog Rider", "Royal Giant")),

    # Graveyard
    ("Graveyard Freeze", "graveyard", lambda s, e: has(s, "Graveyard", "Freeze")),
    ("Splashyard", "graveyard", lambda s, e: "Graveyard" in s and bool(s & {"Bowler", "Baby Dragon", "Ice Wizard"})),
    ("Graveyard Poison", "graveyard", lambda s, e: has(s, "Graveyard", "Poison")),
    ("Graveyard", "graveyard", lambda s, e: "Graveyard" in s),

    # Bridge Spam
    ("P.E.K.K.A Bridge Spam", "bridge-spam", lambda s, e: "P.E.K.K.A" in s and len(s & BRIDGE) >= 2),
    ("Mega Knight Bridge Spam", "bridge-spam", lambda s, e: "Mega Knight" in s and len(s & BRIDGE) >= 2),
    ("Ram Rider Bridge Spam", "bridge-spam", lambda s, e: "Ram Rider" in s and len(s & BRIDGE) >= 2),
    ("Bridge Spam", "bridge-spam", lambda s, e: len(s & BRIDGE) >= 3),

    # Bait
    ("LogBait", "bait", lambda s, e: "Goblin Barrel" in s and len(s & BAIT) >= 3),
    ("MK Zap Bait", "bait", lambda s, e: "Mega Knight" in s and "Skeleton Barrel" in s and len(s & SPELLBAIT) >= 3),
    ("Fireball Bait", "bait", lambda s, e: has(s, "Royal Hogs", "Royal Recruits")),
    ("Bait", "bait", lambda s, e: len(s & SPELLBAIT) >= 4),

    # Hog Rider
    ("Hog EQ", "hog", lambda s, e: has(s, "Hog Rider", "Earthquake")),
    ("Hog MM", "hog", lambda s, e: has(s, "Hog Rider", "Mighty Miner")),
    ("Hog ExeNado", "hog", lambda s, e: has(s, "Hog Rider", "Executioner", "Tornado")),
    ("Hog Cycle", "hog", lambda s, e: "Hog Rider" in s and cheap(e, 2.8)),
    ("Hog Rider", "hog", lambda s, e: "Hog Rider" in s),

    # Royal Giant
    ("RG Fisherman", "royal-giant", lambda s, e: has(s, "Royal Giant", "Fisherman")),
    ("RG Mother Witch", "royal-giant", lambda s, e: has(s, "Royal Giant", "Mother Witch")),
    ("RG Cycle", "royal-giant", lambda s, e: "Royal Giant" in s and cheap(e, 3.4)),
    ("Royal Giant", "royal-giant", lambda s, e: "Royal Giant" in s),

    # Royal Hogs & Drill
    ("Hogs EQ", "cycle", lambda s, e: has(s, "Royal Hogs", "Earthquake")),
    ("Royal Hogs", "cycle", lambda s, e: "Royal Hogs" in s),
    ("Drill Poison", "cycle", lambda s, e: has(s, "Goblin Drill", "Poison")),
    ("Drill WB", "cycle", lambda s, e: has(s, "Goblin Drill", "Wall Breakers")),
    ("Goblin Drill", "cycle", lambda s, e: "Goblin Drill" in s),

    # Miner
    ("Miner Poison", "miner-control", lambda s, e: has(s, "Miner", "Poison")),
    ("Miner WB", "miner-control", lambda s, e: has(s, "Miner", "Wall Breakers")),
    ("Miner Rocket", "miner-control", lambda s, e: has(s, "Miner", "Rocket")),
    ("Miner Control", "miner-control", lambda s, e: "Miner" in s),

    # Beatdown & 3M
    ("E-Golem Healer", "beatdown", lambda s, e: has(s, "Elixir Golem", "Battle Healer")),
    ("E-Golem Beatdown", "beatdown", lambda s, e: "Elixir Golem" in s),
    ("Lava Beatdown", "beatdown", lambda s, e: "Lava Hound" in s),
    ("Golem Night Witch", "beatdown", lambda s, e: has(s, "Golem", "Night Witch")),
    ("Golem Clone", "beatdown", lambda s, e: has(s, "Golem", "Clone")),
    ("Golem Beatdown", "beatdown", lambda s, e: "Golem" in s),
    ("E-Giant Beatdown", "beatdown", lambda s, e: "Electro Giant" in s),
    ("Giant Double Prince", "beatdown", lambda s, e: has(s, "Giant", "Prince", "Dark Prince")),
    ("Giant Sparky", "beatdown", lambda s, e: has(s, "Giant", "Sparky")),
    ("Giant Beatdown", "beatdown", lambda s, e: "Giant" in s),
    ("Goblin Giant Sparky", "beatdown", lambda s, e: has(s, "Goblin Giant", "Sparky")),
    ("Goblin Giant Beatdown", "beatdown", lambda s, e: "Goblin Giant" in s),
    ("3M Pump", "beatdown", lambda s, e: has(s, "Three Musketeers", "Elixir Collector")),
    ("Three Musketeers", "beatdown", lambda s, e: "Three Musketeers" in s),
    ("Balloon Cycle", "cycle", lambda s, e: "Balloon" in s and cheap(e, 3.4)),
    ("Balloon Beatdown", "beatdown", lambda s, e: "Balloon" in s),

    # Control fallback
    ("P.E.K.K.A Control", "control", lambda s, e: "P.E.K.K.A" in s),
    ("Mega Knight Control", "control", lambda s, e: "Mega Knight" in s),
]

def fallback(s, e):
    wc = next((w for w in WINCONS if w in s), None)
    if wc in ("Goblin Barrel", "Miner", "Wall Breakers", "Goblin Drill", "Royal Hogs", "Elixir Golem"):
        return wc, None
    if e is None:
        style, guide = "", None
    elif e <= 3.1:
        style, guide = "Cycle", "cycle"
    elif e >= 4.0:
        style, guide = "Beatdown", "beatdown"
    else:
        style, guide = "Control", "control"
    return " ".join(x for x in (wc, style) if x) or "Unnamed", guide


def deck_info(names, cat=None):
    s = set(names)
    costs = [cat[n]["elixirCost"] for n in names if cat and n in cat and cat[n].get("elixirCost")]
    e = sum(costs) / len(costs) if costs else None
    for name, guide, test in RULES:
        if test(s, e):
            break
    else:
        name, guide = fallback(s, e)
    return {"name": name, "guide": guide if guide in GUIDES else None,
            "tagline": TAGLINES.get(guide, "")}
