"""Build a read-only teaching dataset from the pinned OpenFootball archive."""
import argparse
import hashlib
import json
import sqlite3
from datetime import date
from pathlib import Path

SOURCE = "https://raw.githubusercontent.com/openfootball/football.json/6a225eabc8be1f7e354faa55befe790fea93332d/2024-25/it.1.json"
DIGEST = "7d9bb936de3ccaeec54d57371512a58a5eeb21277e7d5f0882911a834d22b659"


def build(source, target):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Expected the pinned OpenFootball season file")
    rows = []
    for match in json.loads(raw)["matches"]:
        matchday = int(match["round"].removeprefix("Matchday "))
        score = match["score"].get("ft")
        home_goals, away_goals, result = None, None, "unknown"
        if score is not None:
            if len(score) != 2 or not all(type(v) is int and v >= 0 for v in score):
                raise ValueError("Invalid final score")
            home_goals, away_goals = score
            result = "draw" if home_goals == away_goals else "home" if home_goals > away_goals else "away"
        rows.append((matchday, date.fromisoformat(match["date"]).isoformat(), match["team1"],
                     match["team2"], home_goals, away_goals, result))
    # Reserve a new path so an existing analyst database cannot be overwritten.
    with target.open("xb"):
        pass
    try:
        db = sqlite3.connect(target)
        try:
            db.execute("""CREATE TABLE matches (
                matchday INTEGER NOT NULL, match_date TEXT NOT NULL,
                home TEXT NOT NULL, away TEXT NOT NULL, home_goals INTEGER,
                away_goals INTEGER, result TEXT NOT NULL,
                PRIMARY KEY(home, away))""")
            db.executemany("INSERT INTO matches VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
            db.execute("CREATE TABLE source (competition TEXT, url TEXT, sha256 TEXT, license TEXT)")
            db.execute("INSERT INTO source VALUES (?, ?, ?, ?)", ("Italian Serie A 2024/25", SOURCE, DIGEST, "CC0-1.0"))
            db.commit()
        finally:
            db.close()
    except BaseException:
        target.unlink()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("new_database", type=Path)
    args = parser.parse_args()
    build(args.source, args.new_database)
