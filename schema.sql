DROP TABLE IF EXISTS players, battles, crawl_jobs, my_battles;

CREATE TABLE players (
  tag TEXT PRIMARY KEY, avg_lvl REAL,
  first_seen TIMESTAMPTZ DEFAULT now(), last_seen TIMESTAMPTZ DEFAULT now());

CREATE TABLE battles (
  id TEXT PRIMARY KEY, tag TEXT NOT NULL, battled_at TIMESTAMPTZ NOT NULL,
  deck JSONB NOT NULL, names TEXT[] NOT NULL, win SMALLINT NOT NULL,
  avg_lvl REAL NOT NULL, src TEXT NOT NULL);  -- src: 'top' or 'crawl'
CREATE INDEX battles_lvl ON battles (avg_lvl, battled_at);
CREATE INDEX battles_time ON battles (battled_at);
CREATE INDEX battles_names ON battles USING GIN (names);

CREATE TABLE crawl_jobs (
  id BIGSERIAL PRIMARY KEY, tag TEXT UNIQUE, lvl REAL,
  status TEXT DEFAULT 'queued', created TIMESTAMPTZ DEFAULT now());

CREATE TABLE my_battles (
  id TEXT PRIMARY KEY, tag TEXT, ts TEXT, mode TEXT, deck TEXT,
  result TEXT, crowns INTEGER, opp_crowns INTEGER, trophy INTEGER, opp_deck TEXT);
CREATE INDEX my_battles_tag ON my_battles (tag);