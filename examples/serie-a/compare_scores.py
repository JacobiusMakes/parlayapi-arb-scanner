"""Compare both pinned editions of Serie A 2024/25 and write a CSV to stdout."""
import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

from build_scores import DIGEST

ITALY_DIGEST = "e8eaa0bfed869b661ee86df792c0d53b336ca4c9f2a9c27306fb6b4897b0fc0e"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
DATE = re.compile(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun) ([A-Z][a-z]{2}) (\d{1,2})(?: (\d{4}))?")
FIXTURE = re.compile(
    r"(?:\d{2}:\d{2}\s+)?(.+?)\s+v\s+(.+?)\s+(\d+)-(\d+)(?:\s+\(\d+-\d+\))?"
)
COLUMNS = ("matchday", "date", "home", "away", "json_home_goals", "json_away_goals",
           "txt_home_goals", "txt_away_goals")


def pinned(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected source bytes in {path.name}. Use the edition linked in the README.")
    return raw


def read_italy(text):
    scores = {}
    matchday = year = match_date = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", "=")):
            continue
        if line.startswith("▪ Matchday "):
            matchday = int(line.removeprefix("▪ Matchday "))
            match_date = None
            continue
        header = DATE.fullmatch(line)
        if header:
            weekday, month, day, new_year = header.groups()
            if new_year:
                year = int(new_year)
            if year is None:
                raise ValueError("Match date precedes the season year")
            match_date = date(year, MONTHS.index(month) + 1, int(day))
            if DAYS[match_date.weekday()] != weekday:
                raise ValueError(f"Inconsistent day and date in {line}")
            continue
        fixture = FIXTURE.fullmatch(line)
        if fixture is None or matchday is None or match_date is None:
            raise ValueError(f"Unexpected Football.TXT line: {line}")
        home, away, hg, ag = fixture.groups()
        key = matchday, match_date.isoformat(), home, away
        if key in scores:
            raise ValueError(f"Duplicate Football.TXT fixture: {key}")
        scores[key] = int(hg), int(ag)
    return scores


def compare(json_source, txt_source):
    season = json.loads(pinned(json_source, DIGEST))
    scores = read_italy(pinned(txt_source, ITALY_DIGEST).decode("utf-8"))
    rows = []
    for match in season["matches"]:
        key = (int(match["round"].removeprefix("Matchday ")), match["date"],
               match["team1"], match["team2"])
        if key not in scores:
            raise ValueError(f"Unmatched JSON fixture: {key}")
        txt_ft = scores.pop(key)
        json_ft = match["score"].get("ft")
        if json_ft is not None and tuple(json_ft) != txt_ft:
            raise ValueError(f"Sources disagree on a recorded final score: {key}")
        rows.append((*key, *(json_ft if json_ft is not None else (None, None)), *txt_ft))
    if scores or len(rows) != 380:
        raise ValueError("Expected the same 380 fixtures in both editions")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("season_json", type=Path)
    parser.add_argument("italy_txt", type=Path)
    parser.add_argument("--matchday", type=int, choices=range(1, 39), metavar="1..38")
    args = parser.parse_args()
    rows = compare(args.season_json, args.italy_txt)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(row for row in rows if args.matchday is None or row[0] == args.matchday)
