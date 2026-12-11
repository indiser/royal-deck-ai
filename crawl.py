import sys
import time
from datetime import datetime, timezone
import atexit
import requests
from psycopg.types.json import Jsonb

from db import pool
from helper import enc, get


def parse_time(s):
    return datetime.strptime(s, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)


def deck_lvl(cards):
    ls = [c["level"] + (16 - c.get("maxLevel", 16)) for c in cards]
    return sum(ls) / len(ls)


def save_battles(tag, src):
    """save battles of tag. return opponent tags."""
    try:
        log = get(f"/players/{enc(tag)}/battlelog")
    except requests.HTTPError as e:
        print("skip", tag, e)
        return []
    opps, rows = [], []
    for b in log:
        if b.get("type") not in ("pathOfLegend", "PvP"):
            continue
        me, opp = b["team"][0], b["opponent"][0]
        opps.append(opp["tag"])
        if len(me["cards"]) != 8:
            continue
        deck = sorted([c["name"], c.get("evolutionLevel", 0)] for c in me["cards"])
        rows.append((f"{tag}-{b['battleTime']}", tag, parse_time(b["battleTime"]),
                     Jsonb(deck), [n for n, _ in deck],
                     int(me["crowns"] > opp["crowns"]), deck_lvl(me["cards"]), src))
    if rows:
        with pool.connection() as c, c.cursor() as cur:
            cur.executemany(
                """INSERT INTO battles (id, tag, battled_at, deck, names, win, avg_lvl, src)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING""", rows)
    return opps


def top_player_tags(n=200):
    data = get("/locations/global/pathoflegend/players")
    return [it["tag"] for it in data["items"][:n]]


def collect_top(n=200):
    for i, tag in enumerate(top_player_tags(n), 1):
        save_battles(tag, "top")
        if i % 25 == 0:
            print(f"top {i}/{n}")


def collect_near(seed, per_seed=100):
    seen, queue, n = set(), [seed], 0
    while queue and n < per_seed:
        tag = queue.pop(0)
        if tag in seen:
            continue
        seen.add(tag)
        n += 1
        queue.extend(save_battles(tag, "crawl"))
    print(f"seed {seed}: {n} players")


def claim():
    with pool.connection() as c:
        return c.execute("""UPDATE crawl_jobs SET status='running'
            WHERE id = (SELECT id FROM crawl_jobs WHERE status='queued'
                        ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED)
            RETURNING tag, lvl""").fetchone()


def set_status(tag, status):
    with pool.connection() as c:
        c.execute("UPDATE crawl_jobs SET status=%s WHERE tag=%s", (status, tag))

def drain(max_seconds=600):
    with pool.connection() as c:
        c.execute("UPDATE crawl_jobs SET status='queued' WHERE status='running'")
    end = time.time() + max_seconds
    while time.time() < end:
        job = claim()
        if not job:
            break
        try:
            collect_near(job[0])
            set_status(job[0], "done")
        except Exception as e:
            print("job failed", job[0], e)
            set_status(job[0], "failed")

def worker():
    while True:
        job = claim()
        if not job:
            time.sleep(10)
            continue
        try:
            collect_near(job[0])
            set_status(job[0], "done")
        except Exception as e:
            print("job failed", job[0], e)
            set_status(job[0], "failed")


if __name__ == "__main__":
    try:
        cmd = sys.argv[1] if len(sys.argv) > 1 else ""
        if cmd == "top":
            collect_top(200)
        elif cmd == "worker":
            worker()
        elif cmd == "near" and len(sys.argv) > 2:
            collect_near(sys.argv[2])
        elif cmd == "drain":
            drain()
        else:
            print("usage: python crawl.py top | worker | near #TAG")
        atexit.register(pool.close)
    finally:
        pool.close()