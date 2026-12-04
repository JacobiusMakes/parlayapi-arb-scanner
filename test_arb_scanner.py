import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import arb_scanner as scanner


SPORT = "soccer_italy_serie_a"
FIXTURE = Path(__file__).parent / "examples" / "soccer.json"


class MoneylineScanTests(unittest.TestCase):
    def setUp(self):
        self.events = json.loads(FIXTURE.read_text())

    def output(self, events, sport=SPORT, as_json=True):
        with patch.object(scanner, "get", return_value=events), contextlib.redirect_stdout(io.StringIO()) as stream:
            scanner.cmd_scan_odds(sport, 0, 100, 20, as_json)
        return json.loads(stream.getvalue()) if as_json else stream.getvalue()

    def test_soccer_with_no_draw_is_withheld_in_both_outputs(self):
        self.assertEqual(self.output(self.events[:1]), [])
        self.assertIn("Withheld 1 event", self.output(self.events[:1], as_json=False))

    def test_only_complete_same_book_markets_supply_prices(self):
        candidate, ordinary = self.output(self.events)
        self.assertEqual((candidate["total_implied_pct"], candidate["profit_pct"], candidate["is_arb"]), (93.75, 6.67, True))
        self.assertEqual((ordinary["total_implied_pct"], ordinary["profit_pct"], ordinary["is_arb"]), (115.91, -13.73, False))
        self.assertEqual(ordinary["best_prices"]["Draw"], {"odds": 300, "book": "north", "decimal": 4.0})
        self.assertEqual({v["book"] for v in ordinary["best_prices"].values()}, {"north", "south"})

    def test_partial_or_incompatible_rows_cannot_complete_each_other(self):
        event = self.events[1]
        event["bookmakers"][0]["markets"][0]["outcomes"].pop(0)
        event["bookmakers"][1]["markets"][0]["outcomes"].pop(-1)
        self.assertEqual(self.output([event]), [])

    def test_malformed_price_and_unidentified_side_refuse_that_market(self):
        base = self.events[1]
        for value in (0, 1.2, None, False, "NaN", "Infinity", "off"):
            with self.subTest(value=value):
                event = copy.deepcopy(base)
                event["bookmakers"] = event["bookmakers"][:1]
                event["bookmakers"][0]["markets"][0]["outcomes"][0]["price"] = value
                self.assertEqual(self.output([event]), [])
        for name in ("Other FC", "draw", None, ""):
            with self.subTest(name=name):
                event = copy.deepcopy(base)
                event["bookmakers"] = event["bookmakers"][:1]
                event["bookmakers"][0]["markets"][0]["outcomes"][0]["name"] = name
                self.assertEqual(self.output([event]), [])

    def test_two_way_basketball_and_explicit_three_way_non_soccer(self):
        event = self.events[0]
        event["sport_key"] = "basketball_nba"
        row, = self.output([event], sport="basketball_nba")
        self.assertEqual(set(row["best_prices"]), {event["home_team"], event["away_team"]})
        self.assertEqual(self.output([event], sport=SPORT), [])
        event = self.events[1]
        event["sport_key"] = "icehockey_nhl"
        row, = self.output([event], sport="icehockey_nhl")
        self.assertEqual(row["total_implied_pct"], 115.91)

    def test_saved_file_uses_no_network_even_when_a_key_exists(self):
        argv = ["arb_scanner.py", SPORT, "--input", str(FIXTURE), "--json"]
        with patch.object(sys, "argv", argv), patch.object(scanner, "LIVE", True), patch.object(scanner, "get", side_effect=AssertionError("network call")):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                scanner.main()
            self.assertEqual(json.loads(output.getvalue()), self.output(self.events))


if __name__ == "__main__":
    unittest.main()
