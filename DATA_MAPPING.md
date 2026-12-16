# Source-to-target mapping

The generator creates three synthetic CSV feeds. A batch produces one staging record per physical data row. The accepted SQL view contains one row per valid payment, keyed by market and payment ID. There are no customer names or account numbers.

| Staging field | Type | United Kingdom (GB) | Germany (DE) | Singapore (SG) | Transformation |
| --- | --- | --- | --- | --- | --- |
| `market` | Text | GB feed | DE feed | SG feed | Set from feed configuration. |
| `source_row` | Integer | CSV record ordinal | CSV record ordinal | CSV record ordinal | Header occupies ordinal 1. Allows source tracing with the market. |
| `payment_id` | Text | `payment_id` | `referenz` | `transfer_ref` | Trim whitespace. Treat blank IDs as missing. |
| `received_utc` | UTC timestamp | `received_at` | `eingang` | `created_time` | Parse offset-aware local ISO 8601 and convert to UTC. Invalid values become null. |
| `settled_utc` | UTC timestamp | `settled_at` | `wertstellung` | `completion_time` | Same as receipt timestamp. Blank is expected for failed payments. |
| `has_settlement` | Boolean | `settled_at` | `wertstellung` | `completion_time` | True for any non-empty source value after trimming. |
| `amount_minor` | Integer | `amount_pence` | `betrag` | `amount` | GB arrives in pence. DE uses decimal comma in euros and SG uses decimal point in dollars. Convert to exact positive integer minor units. |
| `currency` | Text | GBP | EUR | SGD | Assign from feed configuration. |
| `status` | Text | BOOKED → settled, REJECTED → failed | GEBUCHT → settled, ABGEWIESEN → failed | SUCCESS → settled, FAILED → failed | Trim and map code. Unknown codes become null. |

GB and SG use comma-delimited CSV. DE uses semicolon-delimited CSV. Local timestamp offsets come from the London, Berlin and Singapore time zones. File schema drift (header or field count) stops the build.

## Row disposition

SQL applies rules in this order. A row is counted once even when multiple fields fail.

1. `missing_id` for blanks.
2. `invalid_received_time` for missing, timezone-naive or unparseable receipt timestamps.
3. `invalid_amount` for malformed, non-positive or non-integer minor-unit values.
4. `unknown_status` for unmapped source codes.
5. `invalid_settlement_time` for settled payments with a missing, invalid or earlier completion timestamp, or for failed payments with a non-empty completion timestamp.
6. `duplicate_id` when a later valid row repeats a market and payment ID. The first valid source row is authoritative for this demo.

The assessed table also contains `received_month`, `reason` and `within_sla`. Aggregation uses the UTC intake month and market. Dashboard metrics count settlement outcomes only for accepted records; export columns include accepted, failed, settled, on-time and each reason count.
