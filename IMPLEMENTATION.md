# Implementation and handover

## Reproduce the report

Run `python3 analysis/build.py` from the repository root with Python 3.10+ and system timezone data. No third-party Python packages are needed. The run writes three local CSV feeds to `work/raw/`, loads them into temporary SQLite staging, applies the SQL quality rules and reconciles the results before replacing the dashboard data and metrics export. The dashboard serves aggregates only. The temporary SQLite database is removed at the end of the run.

For a quick run without changing the published dataset, use `python3 analysis/build.py --rows 10000 --work-dir work/smoke --output work/smoke/report`. To inspect the checked-in full dashboard locally, open `docs/simulation.html` in a browser.

## Proposed operations workflow

| Step | Owner | Action |
| --- | --- | --- |
| Validate | Data Engineering | Confirm source headers and reconcile received, accepted and quarantined counts. Route file-level schema failures back to the feed owner. |
| Triage | Regional Feed Owner | Group quarantined rows by reason and market. Use the source row and payment ID to investigate. Confirm replay versus legitimate amendments before approving any de-duplication decision. |
| Investigate | Payments Operations | Review the market’s settled volume and SLA against the 95% target. Compare intake cohorts and inspect delayed settlement events with the regional team. |
| Publish | Central Reporting | Share the reconciled snapshot and record the disposition of unresolved exceptions. |
| Monitor | Implementation Lead | Track exception backlog, time to disposition, count reconciliation and settlement SLA. Compare the shadow-run baseline with subsequent releases. |

## Proposed rollout

1. Obtain written sign-off on source definitions, duplicate treatment and the 24-hour SLA across the three regions. Confirm how genuine amendments and repeat deliveries are identified.
2. Shadow-run the report alongside the existing workflow for two weekly cycles. Reconcile source counts by market and review an exception sample with each feed owner.
3. Switch reporting over after reconciliation passes and regional owners sign off. Keep the last reconciled snapshot and the previous reporting path available so reporting can revert if a batch fails.
4. At production scale, schedule ingestion, retain immutable source files and store batch IDs and exception history. Restrict raw and exception access to approved roles and keep aggregate reporting scoped to its audience.

The portfolio build demonstrates batch validation and reporting. The rollout, exception ownership and operational controls are proposed for a fictional client.
