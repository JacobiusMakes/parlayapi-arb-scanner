import contextlib
import copy
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from rich.console import Console

import arb_scanner as scanner


SOCCER = Path(__file__).parent / "examples" / "soccer.json"
API_ROW = {
    "side_a": {"bet": "Home", "bookmaker": "North", "odds": "+120"},
    "side_b": {"bet": "Away", "bookmaker": "SOUTH", "odds": -110},
    "profit_pct": 2.0, "other": "preserved",
}


class ScanOptionsTests(unittest.TestCase):
    def run_cli(self, args, response):
        output = io.StringIO()
        with patch.object(sys, "argv", ["scanner", *args]), patch.object(scanner, "get", return_value=response) as get:
            with contextlib.redirect_stdout(output), patch.object(scanner, "console", Console(file=output, width=160)):
                scanner.main()
        return output.getvalue(), get

    def test_http_error_keeps_the_whole_server_message_and_no_key_in_address(self):
        message = "Monthly credit limit reached. " + "x" * 400 + " Prices: https://parlay-api.com/pricing"
        body = json.dumps({"detail": {"error": "CREDIT_LIMIT_REACHED", "message": message}}).encode()
        error = urllib.error.HTTPError("https://parlay-api.com/v1/sports", 403, "Forbidden", {}, io.BytesIO(body))
        errors = io.StringIO()
        with patch.object(scanner, "LIVE", True), patch.object(scanner, "API_KEY", "secret-key"), \
                patch.object(scanner.urllib.request, "urlopen", side_effect=error), contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit):
                scanner.get("/sports")
        self.assertIn("CREDIT_LIMIT_REACHED: " + message, errors.getvalue())
        self.assertNotIn("secret-key", errors.getvalue())

    def test_error_text_accepts_other_shapes(self):
        self.assertEqual(scanner.error_text('{"detail": "Credit limit exceeded"}'), "Credit limit exceeded")
        self.assertEqual(scanner.error_text('{"error": "unknown_sport_key", "detail": "not available"}'),
                         "unknown_sport_key: not available")
        self.assertEqual(scanner.error_text("<html>busy</html>"), "<html>busy</html>")

    def test_empty_answers_mention_the_off_season(self):
        for args, words in (([], "between seasons"), (["--source", "odds"], "No games listed")):
            with self.subTest(args=args):
                out, _ = self.run_cli(args, [])
                self.assertIn(words, out)

    def test_sport_resolution_and_paths(self):
        for given, expected in (
            ("NBA", "basketball_nba"), ("CFB", "americanfootball_ncaaf"), ("ufc", "mma_mixed_martial_arts"),
            ("nba", "basketball_nba"), ("basketball_nba", "basketball_nba"), ("NewSport", "NewSport"),
        ):
            for source, suffix in (("api", "arbitrage"), ("odds", "odds")):
                with self.subTest(given=given, source=source):
                    body = []
                    out, get = self.run_cli([given, "--source", source, "--json"], body)
                    self.assertEqual(json.loads(out), [])
                    self.assertEqual(get.call_args.args[0], f"/sports/{expected}/{suffix}")

    def test_list_and_older_object_answers_give_the_same_rows(self):
        for body in ([API_ROW], {"count": 1, "arbs": [API_ROW]}):
            with self.subTest(body=type(body).__name__):
                table, _ = self.run_cli([], body)
                self.assertIn("(1 found)", table)
                self.assertIn("Home +120 @ North", table)
                machine, _ = self.run_cli(["--json"], body)
                self.assertEqual(json.loads(machine)[0]["side_a"]["bet"], "Home")

    def test_table_names_the_team_and_its_spread_number(self):
        row = {**API_ROW, "market": "SPREAD", "line": 1.5,
               "side_a": {"bet": "over", "selection": "Sabres", "point": 1.5, "bookmaker": "north", "odds": 120},
               "side_b": {"bet": "under", "selection": "Devils", "point": -1.5, "bookmaker": "south", "odds": -110}}
        table, _ = self.run_cli([], [row])
        self.assertIn("Sabres +1.5 +120 @ north", table)
        self.assertIn("Devils -1.5 -110 @ south", table)
        game = {**row, "home_team": "Sabres", "away_team": "Devils", "player": "Devils @ Sabres"}
        table, _ = self.run_cli([], [game])
        self.assertEqual(table.count("Devils @ Sabres"), 1)
        machine, _ = self.run_cli(["--json"], [row])
        self.assertEqual(json.loads(machine)[0]["side_b"]["bet"], "under")

    def test_three_way_row_uses_all_three_legs(self):
        row = {"market": "3-Way Moneyline", "profit_pct": 0.22,
               "side_a": {"bet": "home", "bookmaker": "atg", "odds": 112},
               "side_b": {"bet": "draw", "bookmaker": "sxbet", "odds": 292},
               "side_c": {"bet": "away", "bookmaker": "west", "odds": 269}}
        table, _ = self.run_cli([], [row])
        self.assertIn("away +269 @ west", table)
        self.assertIn("+0.22", table)
        self.assertIn("47.27 / 25.57 / 27.16", table)
        machine, _ = self.run_cli(["--json"], [row])
        saved, = json.loads(machine)
        self.assertAlmostEqual(saved["scanner_two_leg_return_pct"], 0.22, places=1)
        self.assertIn("decimal", saved["side_c"])
        filtered, _ = self.run_cli(["--books", "atg,sxbet", "--json"], [row])
        self.assertEqual(json.loads(filtered), [])
        mixed, _ = self.run_cli([], [row, API_ROW])
        self.assertIn("Side C", mixed)

    def test_three_way_row_names_the_teams(self):
        row = {"home_team": "Owls", "away_team": "Foxes", "profit_pct": 0.5,
               "side_a": {"bet": "home", "bookmaker": "north", "odds": 112},
               "side_b": {"bet": "draw", "bookmaker": "south", "odds": 292},
               "side_c": {"bet": "away", "bookmaker": "west", "odds": 269}}
        table, _ = self.run_cli([], [row])
        for cell in ("Owls +112 @ north", "draw +292 @ south", "Foxes +269 @ west"):
            self.assertIn(cell, table)
        machine, _ = self.run_cli(["--json"], [row])
        self.assertEqual(json.loads(machine)[0]["side_a"]["bet"], "home")

    def test_title_counts_the_rows_that_pass_and_the_rows_shown(self):
        rows = [API_ROW, {**API_ROW, "profit_pct": 1.0}, {**API_ROW, "profit_pct": 0.5}]
        for body in (rows, {"count": 3, "arbs": rows}):
            with self.subTest(body=type(body).__name__):
                self.assertIn("(3 found)", self.run_cli([], body)[0])
                self.assertIn("(2 found)", self.run_cli(["--min-profit", "0.9"], body)[0])
                self.assertIn("(3 found, 1 shown)", self.run_cli(["--limit", "1"], body)[0])

    def test_404_explains_sport_discovery(self):
        error = urllib.error.HTTPError("https://example.invalid", 404, "Missing", {}, io.BytesIO(b"missing"))
        with patch("urllib.request.urlopen", side_effect=error), contextlib.redirect_stderr(io.StringIO()) as err:
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit):
                scanner.get("/sports/new_league/arbitrage")
        self.assertEqual(out.getvalue(), "")
        self.assertIn("HTTP 404", err.getvalue())
        self.assertIn("--list-sports", err.getvalue())

    def test_sport_catalogue_preserves_json_fields_and_human_table(self):
        sports = [{"key": "basketball_nba", "title": "NBA", "active": True}]
        out, get = self.run_cli(["--list-sports", "--json"], sports)
        self.assertEqual(json.loads(out), sports)
        get.assert_called_once_with("/sports")
        table, _ = self.run_cli(["--list-sports"], sports)
        self.assertIn("Sports", table)
        self.assertIn("basketball_nba", table)
        empty, _ = self.run_cli(["--list-sports", "--json"], [])
        self.assertEqual(json.loads(empty), [])

    def test_wrong_response_envelopes_cannot_be_successful_empty_results(self):
        for args, body, expected in (
            ([], {}, "arbitrage response"),
            ([], {"arbs": None}, "arbitrage response"),
            ([], {"arbs": [None]}, "arbitrage response"),
            ([], [None], "arbitrage response"),
            ([], "text", "arbitrage response"),
            (["--list-sports"], {}, "sports response"),
            (["--list-sports"], [{"key": " "}], "sports response"),
            (["--source", "odds"], {}, "odds response"),
            (["--source", "odds"], [None], "odds response"),
        ):
            with self.subTest(args=args, body=body), self.assertRaisesRegex(SystemExit, expected):
                self.run_cli([*args, "--json"], body)

    def test_network_and_decode_failures_keep_stdout_empty(self):
        network = urllib.error.URLError("offline")
        for options, expected in (
            ({"side_effect": network}, "Network error"),
            ({"return_value": io.BytesIO(b"not JSON")}, "Invalid JSON"),
        ):
            with self.subTest(expected=expected), patch("urllib.request.urlopen", **options):
                with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaisesRegex(SystemExit, expected):
                    scanner.get("/sports")
                self.assertEqual(out.getvalue(), "")

    def test_api_filters_both_legs_and_retains_original_values(self):
        other = copy.deepcopy(API_ROW)
        other["side_a"]["bookmaker"] = "West"
        rows = [API_ROW, other]
        args = ["NBA", "--books", " North,soUTH ", "--json"]
        for fmt in ("american", "decimal"):
            out, _ = self.run_cli(args + ["--odds-format", fmt], rows)
            row, = json.loads(out)
            self.assertEqual(row["other"], "preserved")
            self.assertEqual(row["side_a"], {**API_ROW["side_a"], "decimal": 2.2})
            self.assertEqual(row["side_b"]["odds"], -110)
            self.assertAlmostEqual(row["side_b"]["decimal"], 1 + 100/110)
        self.assertNotIn("decimal", API_ROW["side_a"])

    def test_api_filter_message_counts_received_rows_over_threshold(self):
        response = [API_ROW, {**API_ROW, "profit_pct": 0.1}]
        args = ["--books", "north", "--min-profit", "1"]
        out, _ = self.run_cli(args, response)
        self.assertIn("No arbs among your books", out)
        self.assertIn("1 candidate(s)", out)
        machine, _ = self.run_cli(args + ["--json"], response)
        self.assertEqual(json.loads(machine), [])

    def test_api_table_formats_with_unchanged_split(self):
        for args, prices in (([], ("+120", "-110")), (["--odds-format", "decimal"], ("2.20", "1.91"))):
            text, _ = self.run_cli(args, [API_ROW])
            for price in prices:
                self.assertIn(price, text)
            stakes, _ = scanner.stake_split([2.2, 1 + 100/110], 100)
            self.assertIn(" / ".join(f"{stake:.2f}" for stake in stakes), text)

    def test_reported_positive_break_even_or_loss_has_no_split(self):
        for left, right, expected in ((120, -120, 0.0), (100, -120, -4.34782609), (110, -115, -1.09529025)):
            row = copy.deepcopy(API_ROW)
            row["side_a"]["odds"], row["side_b"]["odds"] = left, right
            body = [row]
            out, _ = self.run_cli(["--json"], body)
            record, = json.loads(out)
            self.assertEqual(record["profit_pct"], 2.0)
            self.assertAlmostEqual(record["scanner_two_leg_return_pct"], expected, places=4)
            table, _ = self.run_cli([], body)
            self.assertIn(f"{expected:+.2f}", table)
            self.assertNotRegex(table, r"\d+\.\d{2} / \d+\.\d{2}")

    def test_missing_price_has_unknown_return_and_no_split(self):
        prior = copy.deepcopy(API_ROW)
        for leg in (None, {"odds": 0}, {"odds": "NaN"}, {"odds": 1.5}, {}):
            row = {**prior, "side_b": leg}
            out, _ = self.run_cli(["--json"], [row])
            saved, = json.loads(out)
            self.assertIsNone(saved["scanner_two_leg_return_pct"])
            self.assertEqual(saved["side_b"], leg)
            table, _ = self.run_cli([], [row])
            self.assertIn("Unknown", table)
            self.assertNotRegex(table, r"\d+\.\d{2} / \d+\.\d{2}")

    def test_calculated_positive_below_requested_threshold_has_no_split(self):
        row = {**API_ROW, "profit_pct": 20}
        table, _ = self.run_cli(["--min-profit", "10"], [row])
        self.assertIn("20.00", table)
        self.assertNotRegex(table, r"\d+\.\d{2} / \d+\.\d{2}")

    def test_filtered_local_replay_with_a_configured_key(self):
        args = ["seriea", "--input", str(SOCCER), "--books", " NORTH "]
        with patch.object(scanner, "LIVE", True):
            human, get = self.run_cli(args + ["--odds-format", "decimal"], None)
            get.assert_not_called()
            self.assertIn("3.20", human)
            self.assertIn("105.43", human)
            machine, get = self.run_cli(args + ["--json"], None)
            get.assert_not_called()
        first, second = json.loads(machine)
        self.assertEqual(first["total_implied_pct"], 105.43)
        self.assertFalse(first["is_arb"])
        self.assertEqual(second["total_implied_pct"], 120.45)
        self.assertEqual({p["book"] for p in first["best_prices"].values()}, {"north"})

    def test_raw_odds_book_identity_fallback_and_outcome_guard(self):
        event = json.loads(SOCCER.read_text())[1]
        event["sport_key"] = "icehockey_nhl"
        event["bookmakers"][0]["title"] = "Different label"
        event["bookmakers"][1].pop("key")
        event["bookmakers"][1]["title"] = "South"
        for keys, count in (("NORTH", 1), ("different label", 0), ("sOuTh", 1), ("two-way", 0), ("typo", 0)):
            out, _ = self.run_cli(["nhl", "--source", "odds", "--books", keys, "--json"], [event])
            self.assertEqual(len(json.loads(out)), count)
        out, _ = self.run_cli(["nhl", "--source", "odds", "--books", "typo"], [event])
        self.assertIn("No eligible complete price set among your books (typo)", out)

    def test_empty_book_tokens_are_rejected_before_request(self):
        for keys in ("", ",", "north,  "):
            with self.subTest(keys=keys), patch.object(scanner, "get") as get:
                with patch.object(sys, "argv", ["scanner", "--books", keys]), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as result:
                        scanner.main()
                self.assertEqual(result.exception.code, 2)
                get.assert_not_called()
