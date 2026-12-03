# Where a draw appears in a season of results

The pinned OpenFootball file for Italian Serie A 2024/25 contains 380 fixture rows. Of the 370 with a full-time score, 108 ended level. Another 149 were home wins and 113 were away wins. All ten fixtures on matchday 38 have a missing final score in this file. A missing score stays unknown, even when both half-time scores are present or the real match has long since been played.

[Explore the 108 recorded draws in Datasette Lite](https://lite.datasette.io/?url=https%3A%2F%2Fraw.githubusercontent.com%2FJacobiusMakes%2Fparlayapi-arb-scanner%2Fmain%2Fexamples%2Fserie-a%2Fserie_a.db#/serie_a/matches?result=draw) or [download the SQLite database](serie_a.db). The first browser load downloads the query engine. The database holds scores and fixture identities. The adjacent [price exercise](../soccer.json) uses separate, invented teams and books.

To reproduce the counts in a local SQLite client:

```sql
SELECT result, COUNT(*) AS fixtures
FROM matches GROUP BY result ORDER BY fixtures DESC;

SELECT matchday, match_date, home, away
FROM matches WHERE result = 'unknown' ORDER BY match_date, home;
```

The `source` table identifies the original data and digest. To rebuild the database locally with Python 3.9 or newer, download [the pinned source file](https://raw.githubusercontent.com/openfootball/football.json/6a225eabc8be1f7e354faa55befe790fea93332d/2024-25/it.1.json) and run `python3 build_scores.py it.1.json rebuilt.db`. The original match results are [CC0](https://github.com/openfootball/football.json/blob/6a225eabc8be1f7e354faa55befe790fea93332d/LICENSE.md).
