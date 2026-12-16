# Banking Payments | Corridor analytics and analyst workspace

Analyse observed cross-border credit transfers from the **European Central Bank**. The baseline dataset contains quarterly sent credit-transfer counts and values for six corridors between Germany, France and the Netherlands for 2022–2025. The local analyst workspace supports CSV import, dataset revisions, case tickets, and a file-backed audit trail.

## Open the project

Run `python3 run.py` with Python 3.10+ and visit `http://127.0.0.1:3101`. No Python packages are needed for the observed-data workflow.

- **Dashboard** shows corridor and time filters, volumes, values, and average transfer value.
- **Analyst workspace** accepts ECB CSV reports or payment-event CSVs. A successful import becomes active. Choose an earlier dataset to switch back.
- **Tickets** record title, description, owner, priority, status, linked dataset and audit notes.
- **Export workspace JSON** downloads the state as written to `work/workspace.json`. The workspace stores the original imported CSV, reporting results, settings, tickets and the audit log. Use `--state` to choose another file. Stop the service before restoring a backup.

Open `docs/index.html` for the static ECB dashboard. Imports and ticket edits use the local server. An independent one-million-row training exercise is available in [`docs/simulation.html`](docs/simulation.html), with its original [case-study documentation](SIMULATION.md).

## Data and mapping

- [Observed data contracts and sample provenance](OBSERVED_DATA.md)
- [Training exercise requirements](REQUIREMENTS.md)
- [Training exercise data mapping](DATA_MAPPING.md)
- [Training exercise implementation and handover](IMPLEMENTATION.md)

The audit trail records actions taken through the app with an analyst label entered by the operator. Run this as a single-user workspace and keep the JSON file private when importing non-public data.
