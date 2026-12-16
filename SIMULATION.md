# Cross-border payments | Data analyst portfolio

A fictional banking operations team receives payment files from the UK, Germany and Singapore. This project turns three regional formats into a reconciled dashboard and shows how to follow a settlement issue from the KPI to the affected feed.

**1,000,000** source rows · **986,086** accepted payments · **13,914** quarantined rows · **95.9%** of accepted, settled payments completed within 24 hours

## Explore the case

To explore the interactive dashboard, [download the ZIP](https://github.com/giljohnny/bankingdata/archive/refs/heads/main.zip), extract it and open `docs/simulation.html` in a browser. The [monthly metrics CSV](docs/monthly-metrics.csv) is ready to inspect in a spreadsheet.

Use **View Singapore in November** in the dashboard to open the incident. Singapore’s on-time rate fell from **96.5% in October to 81.5% in November**, below the 95% target. The November Singapore file also contained **1,692 duplicate IDs**, up from **176** in October. This would warrant separate investigations into delayed settlement and possible file replay. The synthetic incident does not establish a causal link between the two measures.

![Dashboard preview with settlement trends, quarantine reasons and a market breakdown](docs/dashboard-preview.png)

## Portfolio evidence

| Area | Work sample |
| --- | --- |
| Business and data requirements | [Stakeholder decisions, KPI definitions and acceptance criteria](REQUIREMENTS.md) |
| Large datasets and data quality | [Python generator and normalization](analysis/feeds.py), [SQLite quality rules](analysis/quality.sql), [reporting query](analysis/metrics.sql) |
| Requirements and data mappings | [Source-to-target mapping for three regional feeds](DATA_MAPPING.md) |
| Process optimisation and implementation | [Exception routing, shadow run, sign-off and rollback plan](IMPLEMENTATION.md) |
| International banking context | Regional status codes, local timestamps normalised to UTC, source currencies retained and cross-market metrics based on counts and rates. |

## Reproduce the results

Use Python 3.10+ and system timezone data. The build uses the Python standard library and SQLite.

```bash
python3 analysis/build.py
```

Open `docs/simulation.html` in a browser. A run regenerates the source CSVs under ignored `work/raw/` and refreshes the dashboard aggregates and CSV in `docs/`. To run a smaller batch without overwriting the full demo, see the [implementation guide](IMPLEMENTATION.md).

The engagement, payment records and incident are synthetic portfolio material.
