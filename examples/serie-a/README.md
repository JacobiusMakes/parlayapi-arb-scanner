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

## What happened to the ten missing scores?

Napoli beat Cagliari 2–0 on the last matchday. Inter won 2–0 at Como. Both fixtures have blank full-time scores in the JSON snapshot. The [Italian Football.TXT edition](https://github.com/openfootball/italy/blob/e21d2f8d288dae9c906d174ef49b16a62eda534b/2024-25/1-seriea.txt) supplies all ten. Matchday 38 produced two home wins, eight away wins and zero draws.

| Full-time result | JSON snapshot | Italian Football.TXT |
| --- | ---: | ---: |
| Home win | 149 | 151 |
| Draw | 108 | 108 |
| Away win | 113 | 121 |
| Unknown | 10 | 0 |
| Draws per scored fixture | 108/370 (29.2%) | 108/380 (28.4%) |

[Download the 380-row comparison CSV](season-comparison.csv) or [see the final round in the browser](https://jacobiusmakes.github.io/parlayapi-notebooks/serie-a-draws/#source-check). Each row pairs the two scores by matchday, date, home club and away club. Empty JSON cells mean the score is missing. A zero in a goals column means the club scored zero. All 370 scores recorded in both editions agree.

To rebuild the CSV, save the [season JSON](https://raw.githubusercontent.com/openfootball/football.json/6a225eabc8be1f7e354faa55befe790fea93332d/2024-25/it.1.json) and [Italian Football.TXT](https://raw.githubusercontent.com/openfootball/italy/e21d2f8d288dae9c906d174ef49b16a62eda534b/2024-25/1-seriea.txt) next to the scripts. From this directory run the following command with Python 3.9 or newer. Append `--matchday 38` to print only the last ten fixtures.

```sh
python3 compare_scores.py it.1.json 1-seriea.txt
```
