# Business requirements

This is a fictional banking operations engagement. The scenario models regional teams delivering three payment files and a central reporting team preparing a common operations review.

## Decisions and stakeholders

| Stakeholder | Decision or need |
| --- | --- |
| Regional Payments Operations | Identify the market and intake month driving missed settlement targets. Escalate delayed settlement to the market’s operations lead. |
| Central Data and Reporting | Publish one agreed definition for each KPI and reconcile reporting totals to physical source rows. |
| Regional Feed Owners and Data Engineering | Retrieve source-row references and resolve malformed records or duplicated deliveries before replay. |
| Implementation Lead | Confirm regional mappings, agree shadow-run acceptance criteria and own the rollout decision. |

## Requirements and acceptance criteria

| ID | Requirement | Acceptance criterion and evidence |
| --- | --- | --- |
| BR-01 | Compare settlement performance across markets and intake months. | Dashboard supports both filters. SLA uses a 24-hour inclusive boundary and a 95% target. The CSV exposes the numerator and denominator for independent calculation. |
| BR-02 | Account for every source record. | For each market and UTC month, received equals accepted plus quarantined. Quarantine reasons sum to the quarantine total. The build stops if these balances fail. |
| BR-03 | Apply consistent reporting rules to regional formats. | Headers, currencies, timestamps, status mappings and validation rules are documented in the [data mapping](DATA_MAPPING.md). Accepted keys are unique within each market. |
| BR-04 | Help teams prioritise exceptions. | Dashboard ranks quarantine reasons for the active selection and table shows market-level exposure. SQL preserves market and source-row number for triage. |
| BR-05 | Make the process repeatable and handover-ready. | A seeded run rebuilds the published aggregates. The [implementation plan](IMPLEMENTATION.md) defines owners, shadow-run sign-off and rollback. |

## Metric definitions

| Metric | Definition |
| --- | --- |
| Rows received | Physical data records in the CSV feeds, excluding headers. Duplicate rows remain in this denominator. |
| Accepted payments | Records with valid fields and the first valid occurrence of each market and payment ID. Includes accepted failed payments. |
| Quarantined rows | Records excluded by the first applicable quality rule, including duplicate occurrences after the first valid record. |
| Settled within 24h | Accepted settled payments completed within 86,400 elapsed seconds of receipt, divided by all accepted settled payments. Exactly 24 hours qualifies. A zero denominator displays a dash. |
| Intake month | The month of the received timestamp after UTC conversion. Records with invalid receipt timestamps are included in unfiltered totals and assigned to an Unassigned bucket. |

The 24-hour SLA and 95% target are case assumptions to validate with regional operations teams. Settlement amounts are retained in source currency minor units. The dashboard compares counts and rates across markets.
