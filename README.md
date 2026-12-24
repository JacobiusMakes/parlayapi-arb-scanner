# parlayapi-arb-scanner

**ParlayAPI account:** Free 1,000 credits a month, no card. Starter is $5 a month for 20,000 credits ([all plans](https://parlay-api.com/pricing)).

**First command**, from a clone, no key needed (fictional matches, needs [uv](https://docs.astral.sh/uv/)):

```sh
git clone https://github.com/JacobiusMakes/parlayapi-arb-scanner.git
cd parlayapi-arb-scanner
uv run arb_scanner.py soccer_italy_serie_a --input examples/soccer.json
```

Without uv, any Python 3.9 or newer works:

```sh
python3 -m venv .venv
.venv/bin/pip install 'rich>=13'
.venv/bin/python arb_scanner.py soccer_italy_serie_a --input examples/soccer.json
```

For real odds, [use your own free key](#account-requests).

A Python CLI example that displays arbitrage candidates from ParlayAPI responses
or calculates them from returned odds. A displayed candidate does not establish
complete compatible outcomes, current source prices or an executable profit.

The code selects a sandbox request path when no key is configured and account
requests when `PARLAY_API_KEY` is set. Check current endpoint access and exact
scope before a private evaluation; the local soccer exercise uses fictional records.

<a id="existing-command-line-quickstart"></a>

## Run your first scan

Requires [uv](https://docs.astral.sh/uv/). Dependencies resolve automatically on first run.

```bash
git clone https://github.com/JacobiusMakes/parlayapi-arb-scanner.git
cd parlayapi-arb-scanner
uv run arb_scanner.py seriea --input examples/soccer.json --odds-format decimal
```

## Replay three fictional soccer matches

Two team prices of +120 leave a draw unpriced. Run the example with the Python CLI to see which matches qualify for comparison. The input file uses invented teams and American odds. The scanner reads the file locally even if an account key is configured.

```bash
uv run arb_scanner.py soccer_italy_serie_a --input examples/soccer.json
```

| Match | What the local scanner finds |
| --- | --- |
| Porto Verde vs AC Ponte | Both teams have prices. The draw is absent, so the event is withheld. |
| Riva FC vs Sporting Olmo | The best complete-market prices are +120, +300 and +120 for home, draw and away. Their implied percentages sum to 115.91%. A separate two-outcome market is excluded. |
| Torre Blu vs Stella FC | Across complete books, all three best prices are +220. The total is 93.75%, a theoretical candidate before execution costs, limits and settlement checks. |

[Inspect the three fictional matches](examples/soccer.json). Add `--json` to print the two eligible events as a JSON array.

In the 2024/25 Italian Serie A results file, 108 of 370 scored fixtures ended in a draw and ten fixtures have no final score recorded. [Explore the season in Datasette or SQLite](examples/serie-a/). [Compare both score archives across all 380 fixtures](examples/serie-a/season-comparison.csv).

### What changes when you can use only one book?

For Torre Blu vs Stella FC, the best prices across the three fictional books are 3.20 for every result. Now keep just North. Home is still 3.20, but the draw drops to 2.80 and away to 2.60. The implied total moves from 93.75% to 105.43%, so the apparent opportunity disappears.

```bash
uv run arb_scanner.py seriea --input examples/soccer.json --books north --odds-format decimal
```

Use a comma-separated list such as `--books north,south` to compare a different subset. With `--source odds` or a saved file, prices are recomputed among selected books. With `--source api`, the scanner retains server-returned candidates only when the book of every leg is in your list. JSON keeps each original American price in `odds` and adds its numeric `decimal` equivalent.

For a server scan, **API profit %** comes from the response. **Return %** is recalculated from the quoted prices (two legs, or three on a home, draw, away market), assuming they cover every outcome under compatible rules. Each leg shows the team to back when the answer names it, with its spread number, and a home, draw, away market shows the two team names and `draw`. Totals and props show `over` or `under`, and so does a moneyline or spread side for which the answer names no team. For example, +120 and −120 imply exactly 100% in total and a 0% two-leg return. A positive API figure alongside those prices does not qualify for a stake split. In JSON, compare the original `profit_pct` with `scanner_two_leg_return_pct` (it covers every leg of the candidate, three on a home, draw, away market); a missing or invalid price gives a calculated value of `null`.

## What it does

Two scan modes against two ParlayAPI endpoints:

- `--source api` (default): hits `/v1/sports/{sport}/arbitrage`, ParlayAPI's server-side arb feed, and renders it with an equal-payout stake split for your bankroll.
- `--source odds`: hits `/v1/sports/{sport}/odds`, compares best prices across eligible books for each event. Each contributing head-to-head market must price the named home and away sides. Soccer also requires a priced draw in that same market. Other sports include the draw when it appears in the event’s head-to-head markets. Check settlement rules and observation times before using those prices.

```bash
uv run arb_scanner.py --list-sports                    # what can I scan?
uv run arb_scanner.py nhl                              # alias for icehockey_nhl
uv run arb_scanner.py --source odds                    # compute arbs locally from raw odds
uv run arb_scanner.py --min-profit 1.5 --bankroll 500  # filter, and size stakes for $500
uv run arb_scanner.py --json                           # machine-readable output
```

### Read the sport catalogue from a script

With `PARLAY_API_KEY` unset, the first command reads the public sandbox. The second prints one sport key per line. Run them from the project directory.

```bash
uv run arb_scanner.py --list-sports --json > sports.json &&
  python3 -c 'import json; print(*(s["key"] for s in json.load(open("sports.json"))), sep="\n")'
```

Use a returned key in the next command, for example `uv run arb_scanner.py basketball_nba --json`. Sandbox prices are fictional. On success the scanner writes a JSON array to standard output. A successful scan can return `[]` when no candidates qualify. A failed request or an unexpected response envelope exits with an error on standard error. Check the exit status before reading the file.

## Plan a private evaluation

Use the free [workload planner](https://parlay-api.com/tools/api-workload?utm_source=github&utm_medium=tool_readme&utm_campaign=arb-scanner)
to record your polling interval, active window, separately requested sports,
endpoints, pages and active days. It needs no account or key and makes no API
requests. Keep credit cost unknown until the exact unit cost is verified.

For several request shapes with different or unknown unit costs, use the
[offline request-budget kit](https://github.com/JacobiusMakes/parlayapi-notebooks/tree/main/labs/request-budget).
It includes a CSV template, exact JSON export and a self-contained notebook
for Python 3.9 or later. Unpriced work keeps the total credit estimate unknown.

## Account requests

Create your own [account](https://parlay-api.com/signup?utm_source=github&utm_medium=tool_readme&utm_campaign=arb-scanner) (free, no card), keep its key private, then set it in your shell:

```bash
export PARLAY_API_KEY=your_key_here
uv run arb_scanner.py nba
```

The key is sent in a request header, not in the address. What a scan costs:

| Command | Credits per run | Runs on 1,000 free credits a month |
|---|---|---|
| `uv run arb_scanner.py nba` (server arb feed) | 10 | 100 |
| `uv run arb_scanner.py nba --source odds` (`us` region, moneyline) | 1 | 1,000 |

A sport with no upcoming or running games, for example between seasons, returns an empty result, and such calls are free from a day after its last game. When credits run out the scanner prints the server's message with the reset date. See the [documentation](https://parlay-api.com/docs) and [pricing](https://parlay-api.com/pricing) for current rules.

Without a key the sandbox has fewer sports: the keys from `--list-sports`, plus other keys that start with `soccer_`, `tennis_`, `basketball_` and similar. A shortcut such as `ufc` needs a key.

## How the arb math works

Decimal odds `d` imply a probability of `1/d`. For one market, take the best price on each outcome across all books and sum the implied probabilities. For a complete, compatible outcome set, the example uses the following equal-payout arithmetic. It assumes the entered numbers remain available and does not prove execution or profit:

```text
inv    = 1/d_1 + 1/d_2 + ... + 1/d_n     (arb if inv < 1)
stake_i = bankroll * (1/d_i) / inv        (every outcome pays the same)
profit  = bankroll * (1/inv - 1)
```

This is arithmetic on the entered numbers. The `--source odds` mode applies it
to returned records. Verify their exact event, market, settlement rules and
complete outcome set separately. A calculated payout is not an executed wager
or a verified market opportunity. The retained sandbox records are invented.

## Options

| Flag | Default | What it does |
|---|---|---|
| `sport` (positional) | `basketball_nba` | Sport key or shortcut, such as `nba`, `nfl`, `nhl`, `seriea` or `epl`. See `--list-sports` |
| `--source api\|odds` | `api` | Server-side arb feed, or local math from raw odds |
| `--min-profit PCT` | `0` | Hide arbs below this profit percent |
| `--bankroll N` | `100` | Bankroll used for the stake split columns |
| `--limit N` | `20` | Max rows displayed |
| `--books KEY,KEY` | all | Match bookmaker keys without regard to case |
| `--odds-format FORMAT` | american | Table display format. Decimal prices have two decimal places. |
| `--json` | off | JSON records instead of a table |
| `--input FILE` | off | Read a local American-odds event array for the selected sport |
| `--list-sports` | off | List available sport keys and exit |

## About

Built by the ParlayAPI team. See the current [Python client source](https://github.com/JacobiusMakes/parlay-api-python), [MCP server source](https://github.com/JacobiusMakes/parlay-api-mcp) and [documentation](https://parlay-api.com/docs).

MIT-licensed code, see [LICENSE](LICENSE). Sharing the software does not grant
permission to redistribute API data. Use your own account and applicable data-use
permissions for a private project.

---

Explore related source projects at [github.com/JacobiusMakes](https://github.com/JacobiusMakes).
