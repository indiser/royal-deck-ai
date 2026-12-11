import os
from dotenv import load_dotenv
from psycopg_pool import ConnectionPool

load_dotenv()

pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=0, max_size=3,
                      kwargs={"autocommit": True}, check=ConnectionPool.check_connection,
                      open=True)


def add_player(tag, lvl):
    with pool.connection() as c:
        c.execute("""INSERT INTO players (tag, avg_lvl) VALUES (%s, %s)
                     ON CONFLICT (tag) DO UPDATE SET avg_lvl = EXCLUDED.avg_lvl, last_seen = now()""",
                  (tag, lvl))


def band_count(lo, hi, days=3):
    with pool.connection() as c:
        return c.execute("""SELECT count(*) FROM battles
                            WHERE avg_lvl BETWEEN %s AND %s
                              AND battled_at > now() - make_interval(days => %s)""",
                         (lo, hi, days)).fetchone()[0]


def enqueue(tag, lvl, width=1.5, enough=2000):
    if band_count(lvl - width, lvl + width) >= enough:
        return
    with pool.connection() as c:
        c.execute("""INSERT INTO crawl_jobs (tag, lvl) VALUES (%s, %s)
                     ON CONFLICT (tag) DO UPDATE SET status='queued', created=now()
                     WHERE crawl_jobs.status IN ('done','failed')""", (tag, lvl))