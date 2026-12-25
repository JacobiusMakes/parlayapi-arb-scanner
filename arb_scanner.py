#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = [
#     "rich>=13.0",
# ]
# ///
"""parlayapi-arb-scanner: find sportsbook arbitrage with the ParlayAPI odds API.

Zero-setup by default: runs against ParlayAPI's keyless sandbox endpoints.
Set the PARLAY_API_KEY environment variable to scan live odds instead.

Usage:
    uv run arb_scanner.py                       # sandbox NBA, server-side arb feed
    uv run arb_scanner.py --list-sports         # what can I scan?
    uv run arb_scanner.py icehockey_nhl         # another sport
    uv run arb_scanner.py --source odds         # compute arbs locally from raw odds
    uv run arb_scanner.py --bankroll 500        # stake split for a $500 bankroll
    uv run arb_scanner.py soccer_italy_serie_a --input examples/soccer.json

Built by the ParlayAPI team. Docs: https://parlay-api.com/docs
"""

import argparse
import json
import math
import os
import shlex
import sys
import urllib.error
import urllib.parse
import urllib.request

try:
    from rich import box
    from rich.console import Console
    from rich.table import Table
except ImportError:
    again = shlex.join(["arb_scanner.py"] + sys.argv[1:])
    sys.exit("This scanner needs one library, rich, which this Python does not have.\n"
             "Run it with uv, which installs it:   uv run " + again + "\n"
             "or install it in a virtual environment:\n"
             "  python3 -m venv .venv && .venv/bin/pip install 'rich>=13'\n"
             "  .venv/bin/python " + again)

API_KEY = os.environ.get("PARLAY_API_KEY", "").strip()
LIVE = bool(API_KEY)
BASE = "https://parlay-api.com/v1" if LIVE else "https://parlay-api.com/v1/sandbox"

SPORT_ALIASES = {
    "nba": "basketball_nba",
    "wnba": "basketball_wnba",
    "ncaab": "basketball_ncaab",
    "nfl": "americanfootball_nfl",
    "ncaaf": "americanfootball_ncaaf",
    "cfb": "americanfootball_ncaaf",
    "mlb": "baseball_mlb",
    "nhl": "icehockey_nhl",
    "epl": "soccer_epl",
    "premier-league": "soccer_epl",
    "laliga": "soccer_spain_la_liga",
    "bundesliga": "soccer_germany_bundesliga",
    "serie_a": "soccer_italy_serie_a",
    "seriea": "soccer_italy_serie_a",
    "ligue1": "soccer_france_ligue_one",
    "mls": "soccer_usa_mls",
    "ucl": "soccer_uefa_champs_league",
    "europa": "soccer_uefa_europa_league",
    "tennis": "tennis",
    "mma": "mma_mixed_martial_arts",
    "ufc": "mma_mixed_martial_arts",
}

console = Console()


def error_text(body):
    """The server's own message, whole, so that reset dates and links are not cut off."""
    try:
        data = json.loads(body)
    except ValueError:
        return body[:1000]
    detail = data.get("detail", data) if isinstance(data, dict) else data
    if isinstance(detail, str) and isinstance(data, dict) and isinstance(data.get("error"), str):
        detail = data  # the sandbox puts the code and the text side by side
    if isinstance(detail, dict):
        parts = [detail.get("error"), detail.get("message") or detail.get("detail")]
        text = ": ".join(part for part in parts if isinstance(part, str) and part)
        if text:
            return text
    return detail if isinstance(detail, str) else body[:1000]


def get(path, params=None):
    """GET a ParlayAPI endpoint, return parsed JSON."""
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    req = urllib.request.Request(url, headers={"User-Agent": "parlayapi-arb-scanner/1.0"})
    if LIVE:
        req.add_header("X-API-Key", API_KEY)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        with e:
            body = e.read(20000).decode("utf-8", "replace")
        print(f"HTTP {e.code} from {url}\n{error_text(body)}", file=sys.stderr)
        if e.code == 404:
            print("Try --list-sports for valid keys, or a shortcut like nba, nfl, mlb, nhl.", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        raise SystemExit(f"Network error reaching {url}: {e.reason}") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise SystemExit(f"Invalid JSON response from {url}") from None


def object_array(value):
    return isinstance(value, list) and all(isinstance(row, dict) for row in value)


def american_to_decimal(a):
    """Convert American odds (+115 / -110) to decimal odds (2.15 / 1.909)."""
    a = float(a)
    if a > 0:
        return 1.0 + a / 100.0
    return 1.0 + 100.0 / abs(a)


def fmt_american(a):
    a = int(round(float(a)))
    return f"+{a}" if a > 0 else str(a)


def fmt_price(american, odds_format):
    if odds_format == "decimal":
        return f"{american_to_decimal(american):.2f}"
    return fmt_american(american)


def book_key(name):
    return name.strip().casefold() if isinstance(name, str) else ""


def parse_books(value):
    keys = {book_key(part) for part in value.split(",")}
    if "" in keys:
        raise argparse.ArgumentTypeError("use a comma-separated list of nonempty bookmaker keys")
    return keys


def decimal_price(leg):
    if not isinstance(leg, dict):
        return None
    try:
        american = float(leg.get("odds"))
    except (TypeError, ValueError, OverflowError):
        return None
    if math.isfinite(american) and abs(american) >= 100:
        return american_to_decimal(american)
    return None


def legs_of(arb):
    """The legs of one candidate: two, or three when the draw is a separate side_c."""
    names = ("side_a", "side_b", "side_c") if "side_c" in arb else ("side_a", "side_b")
    return [(name, arb.get(name)) for name in names]


def leg_label(leg, arb):
    """The team to back when the answer names it (with its spread number), else over, under or draw."""
    label = leg.get("selection") or leg.get("bet") or "?"
    if label in ("home", "away"):  # home/draw/away legs: the event carries the team names
        label = arb.get(f"{label}_team") or label
    point = leg.get("point")
    if type(point) in (int, float):
        label = f"{label} {point:+g}"
    return label


def two_leg_return(decimals):
    if None in decimals:
        return None
    implied = sum(1.0 / price for price in decimals)
    return round(100.0 * (1.0 / implied - 1.0), 8)


def api_json_row(arb):
    row = dict(arb)
    decimals = []
    for side, leg in legs_of(arb):
        value = decimal_price(leg)
        decimals.append(value)
        if value is not None and "decimal" not in leg:
            row[side] = {**leg, "decimal": value}
    row.setdefault("scanner_two_leg_return_pct", two_leg_return(decimals))
    return row


def stake_split(decimals, bankroll):
    """Split a bankroll across outcomes so every result pays the same.

    Returns (stakes, guaranteed_profit). Only meaningful when
    sum(1/d for d in decimals) < 1 (a true arbitrage).
    """
    inv = sum(1.0 / d for d in decimals)
    stakes = [bankroll * (1.0 / d) / inv for d in decimals]
    payout = bankroll / inv
    return stakes, payout - bankroll


def mode_banner():
    if LIVE:
        console.print(f"[bold green]LIVE[/bold green] mode: {BASE} (key from PARLAY_API_KEY)")
    else:
        console.print(
            f"[bold yellow]SANDBOX[/bold yellow] mode: {BASE} (synthetic data, no key needed). "
            "Set PARLAY_API_KEY for live odds."
        )


def cmd_list_sports(as_json=False):
    sports = get("/sports")
    if not object_array(sports) or not all(isinstance(s.get("key"), str) and s["key"].strip() for s in sports):
        raise SystemExit("Invalid sports response: expected an array of objects with sport keys.")
    if as_json:
        print(json.dumps(sports, indent=2))
        return
    table = Table(title="Sports", box=box.ASCII)
    table.add_column("key", style="cyan")
    table.add_column("group")
    table.add_column("title")
    for s in sports:
        table.add_row(s["key"], s.get("group", ""), s.get("title", ""))
    console.print(table)


def cmd_scan_api(sport, min_profit, bankroll, limit, as_json, books=None, odds_format="american"):
    """Server-side scan: ParlayAPI's /sports/{key}/arbitrage endpoint."""
    params = {}
    if LIVE:
        params = {"minProfit": min_profit, "limit": max(limit * 5, 100)}
    data = get(f"/sports/{sport}/arbitrage", params)
    if isinstance(data, list):  # the live and sandbox routes answer with a list
        data = {"arbs": data}
    if not isinstance(data, dict) or not object_array(data.get("arbs")):
        raise SystemExit("Invalid arbitrage response: expected an array of objects, or an object with an 'arbs' array.")
    arbs = [a for a in data["arbs"] if a.get("profit_pct", 0) >= min_profit]
    unfiltered_count = len(arbs)
    if books is not None:
        arbs = [arb for arb in arbs if all(
            isinstance(leg, dict) and book_key(leg.get("bookmaker")) in books
            for _, leg in legs_of(arb)
        )]
    if as_json:
        print(json.dumps([api_json_row(arb) for arb in arbs], indent=2))
        return
    matched_count = len(arbs)
    arbs.sort(key=lambda a: a.get("profit_pct", 0), reverse=True)
    arbs = arbs[:limit]
    if not arbs:
        if books is not None:
            console.print(
                f"No arbs among your books ({', '.join(sorted(books))}) at or above {min_profit}%. "
                f"Before the book filter, {unfiltered_count} candidate(s) met that threshold in this response.",
                markup=False,
            )
            return
        console.print(f"No arbs at or above {min_profit}% profit right now for {sport}.")
        console.print("That is normal. Real arbitrage is rare and disappears in minutes.")
        console.print("A sport with no upcoming games, for example between seasons, also answers empty.")
        return
    count = f"{matched_count} found"
    if len(arbs) < matched_count:
        count += f", {len(arbs)} shown"
    table = Table(title=f"Arbitrage: {sport} ({count})", box=box.ASCII)
    table.add_column("Matchup")
    table.add_column("Market")
    table.add_column("Side A", style="cyan")
    table.add_column("Side B", style="magenta")
    three_way = any("side_c" in a for a in arbs)
    if three_way:
        table.add_column("Side C", style="green")
    table.add_column("API profit %", justify="right")
    table.add_column("Return %", justify="right")
    table.add_column(f"Stakes (${bankroll:g})", justify="right")
    for a in arbs:
        legs = [leg for _, leg in legs_of(a)]
        decimals = [decimal_price(leg) for leg in legs]
        calculated = two_leg_return(decimals)
        split = "-"
        if calculated is not None and calculated > 0 and calculated >= min_profit:
            stakes, _ = stake_split(decimals, bankroll)
            split = " / ".join(f"{stake:.2f}" for stake in stakes)
        cells = []
        for leg, decimal in zip(legs, decimals):
            if not isinstance(leg, dict):
                cells.append("Unknown leg")
                continue
            price = "Unknown" if decimal is None else fmt_price(leg["odds"], odds_format)
            cells.append(f"{leg_label(leg, a)} {price} @ {leg.get('bookmaker') or '?'}")
        if three_way and len(cells) == 2:
            cells.append("-")
        matchup = f"{a.get('away_team', '?')} @ {a.get('home_team', '?')}"
        market = a.get("market", a.get("market_key", ""))
        if a.get("player") and a["player"] != matchup:  # game lines repeat the matchup here
            market += f" {a['player']}"
        if a.get("line") is not None:
            market += f" {a['line']}"
        table.add_row(
            matchup,
            market,
            *cells,
            f"{a.get('profit_pct', 0):.2f}",
            "Unknown" if calculated is None else f"{calculated:+.2f}",
            split,
        )
    console.print(table)
    console.print(
        "Return uses every displayed quote and assumes the legs cover all outcomes under the same rules. "
        "Stake splits require a positive calculated return at or above the selected threshold."
    )
    if data.get("note"):
        console.print(f"[dim]{data['note']}[/dim]")


def best_h2h_prices(event, sport, books=None):
    """Compare books only when their h2h market names the same complete result set."""
    if event.get("sport_key", sport) != sport:
        return {}
    home, away = event.get("home_team"), event.get("away_team")
    if not all(isinstance(team, str) and team.strip() for team in (home, away)):
        return {}
    teams = {name.strip().casefold(): name.strip() for name in (home, away)}
    if len(teams) != 2 or set(teams) & {"draw", "tie"}:
        return {}

    markets = []
    requires_draw = sport.startswith("soccer_")
    for book in event.get("bookmakers") or []:
        if not isinstance(book, dict):
            continue
        book_name = book.get("title") or book.get("key")
        if not isinstance(book_name, str) or not book_name.strip():
            continue
        selected = books is None or (book_key(book.get("key")) or book_key(book_name)) in books
        for market in book.get("markets") or []:
            if not isinstance(market, dict) or market.get("key") != "h2h":
                continue
            outcomes = market.get("outcomes") or []
            if not isinstance(outcomes, list) or not all(isinstance(o, dict) for o in outcomes):
                continue
            prices = {}
            invalid = False
            for outcome in outcomes:
                raw_name = outcome.get("name")
                name = raw_name.strip().casefold() if isinstance(raw_name, str) else ""
                if name in ("draw", "tie"):
                    name = "draw"
                    requires_draw = True
                price = outcome.get("price")
                try:
                    american = float(price)
                except (TypeError, ValueError, OverflowError):
                    american = 0.0
                if (not math.isfinite(american) or abs(american) < 100 or
                        name in prices or (name not in teams and name != "draw")):
                    invalid = True
                    continue
                prices[name] = (price, american_to_decimal(american), book_name)
            # A reported draw still identifies the outcome set even on an unselected book.
            if selected and not invalid:
                markets.append(prices)

    if requires_draw:
        teams["draw"] = "Draw"
    best = {}
    for prices in markets:
        if prices.keys() != teams.keys():
            continue
        for name, label in teams.items():
            if label not in best or prices[name][1] > best[label][1]:
                best[label] = prices[name]
    return best


def cmd_scan_odds(sport, min_profit, bankroll, limit, as_json, events=None, books=None, odds_format="american"):
    """Scan American h2h prices from a response or an explicitly supplied file."""
    if events is None:
        events = get(f"/sports/{sport}/odds", {"markets": "h2h", "oddsFormat": "american"})
        if not object_array(events):
            raise SystemExit("Invalid odds response: expected an array of event objects.")
    rows = []
    for ev in events:
        best = best_h2h_prices(ev, sport, books)
        if not best:
            continue
        decimals = [v[1] for v in best.values()]
        total_implied = sum(1.0 / d for d in decimals) * 100.0
        profit_pct = (100.0 / total_implied - 1.0) * 100.0
        rows.append((ev, best, total_implied, profit_pct))
    rows.sort(key=lambda r: r[2])
    if as_json:
        print(json.dumps([
            {
                "event": f"{r[0].get('away_team')} @ {r[0].get('home_team')}",
                "commence_time": r[0].get("commence_time"),
                "best_prices": {k: {"odds": v[0], "book": v[2], "decimal": v[1]} for k, v in r[1].items()},
                "total_implied_pct": round(r[2], 2),
                "profit_pct": round(r[3], 2),
                "is_arb": r[3] > 0,
            } for r in rows
        ], indent=2))
        return
    if not rows and books is not None:
        console.print(f"No eligible complete price set among your books ({', '.join(sorted(books))}).", markup=False)
        return
    table = Table(title=f"Best-price scan from raw odds: {sport} (h2h)", box=box.ASCII)
    table.add_column("Matchup")
    table.add_column("Best prices (book)")
    table.add_column("Implied %", justify="right")
    table.add_column("Profit %", justify="right")
    table.add_column(f"Stakes (${bankroll:g})", justify="right")
    n_arbs = 0
    for ev, best, total_implied, profit_pct in rows[:limit]:
        is_arb = profit_pct > 0 and profit_pct >= min_profit
        if is_arb:
            n_arbs += 1
        prices = ", ".join(
            f"{name} {fmt_price(v[0], odds_format)} ({v[2]})" for name, v in best.items()
        )
        stakes, _ = stake_split([v[1] for v in best.values()], bankroll)
        stakes_str = " / ".join(f"{s:.2f}" for s in stakes) if is_arb else "-"
        style = "green" if is_arb else None
        table.add_row(
            f"{ev.get('away_team', '?')} @ {ev.get('home_team', '?')}",
            prices,
            f"{total_implied:.2f}",
            f"{profit_pct:+.2f}",
            stakes_str,
            style=style,
        )
    if not rows and not events:
        console.print(f"No games listed for {sport} right now. It may be between seasons.")
        return
    console.print(table)
    console.print(
        f"{n_arbs} arb(s) at or above {min_profit}% profit. "
        "This is a price calculation. Confirm settlement rules, timing and available stakes separately."
    )
    if len(events) > len(rows):
        console.print(f"Withheld {len(events) - len(rows)} event(s) without an eligible complete price set.")


def main():
    p = argparse.ArgumentParser(
        prog="arb_scanner",
        description="Scan sportsbook odds for arbitrage using ParlayAPI.",
    )
    p.add_argument("sport", nargs="?", default="basketball_nba",
                   help="sport key or shortcut, e.g. nba (default), nfl, mlb, nhl, seriea. See --list-sports.")
    p.add_argument("--odds-format", choices=["american", "decimal"], default="american",
                   help="table price format (default american). JSON includes raw odds and decimal prices.")
    p.add_argument("--books", type=parse_books, metavar="KEY,KEY",
                   help="include only these bookmaker keys (comma-separated, case-insensitive)")
    p.add_argument("--source", choices=["api", "odds"],
                   help="api: server-side /arbitrage feed (default). odds: fetch raw /odds and compute locally.")
    p.add_argument("--min-profit", type=float, default=0.0, metavar="PCT",
                   help="only show arbs with at least this profit percent (default 0)")
    p.add_argument("--bankroll", type=float, default=100.0,
                   help="bankroll used for the stake split columns (default 100)")
    p.add_argument("--limit", type=int, default=20, help="max rows to display (default 20)")
    p.add_argument("--list-sports", action="store_true", help="list available sport keys and exit")
    p.add_argument("--json", action="store_true", help="print raw JSON instead of a table")
    p.add_argument("--input", metavar="FILE", help="scan a local American-odds event array without a network request")
    args = p.parse_args()
    sport = SPORT_ALIASES.get(args.sport.casefold(), args.sport)
    options = {"books": args.books, "odds_format": args.odds_format}

    if args.input is not None:
        if args.source == "api" or args.list_sports:
            p.error("--input works with the local odds scan only")
        try:
            with open(args.input, encoding="utf-8-sig") as source:
                events = json.load(source)
        except (OSError, ValueError) as error:
            p.error(f"cannot read odds file: {error}")
        if not object_array(events):
            p.error("--input expects a JSON array of event objects")
        cmd_scan_odds(sport, args.min_profit, args.bankroll, args.limit, args.json, events, **options)
        return

    if not args.json:
        mode_banner()
    if args.list_sports:
        cmd_list_sports(args.json)
    elif args.source == "odds":
        cmd_scan_odds(sport, args.min_profit, args.bankroll, args.limit, args.json, **options)
    else:
        cmd_scan_api(sport, args.min_profit, args.bankroll, args.limit, args.json, **options)


if __name__ == "__main__":
    main()
