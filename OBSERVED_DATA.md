# Observed data contracts

## Quarterly cross-border credit transfers

Source: [ECB Data Portal PAY](https://data.ecb.europa.eu/data/datasets/PAY). The bundled CSV is an ECB snapshot for 2022-Q1 to 2025-Q4. It contains 192 observations across six directed corridors. The reporting population is Germany, France and the Netherlands.

| Input | Target |
| --- | --- |
| `KEY` + `TIME_PERIOD` | Unique published series observation |
| `REF_AREA`, `COUNT_AREA` | Reporting country and counterparty country |
| `FREQ=Q`, `TYP_TRNSCTN=CT0`, `RL_TRNSCTN=1` | Quarterly credit transfers sent |
| `FRD_TYP=_Z`, `TRANSFORMATION=N` | All fraud categories in the selected series and no transformation |
| `OBS_VALUE × 10^UNIT_MULT` | Transfer count for `PN` or value in EUR for `EUR` |
| `OBS_STATUS`, `CONF_STATUS`, other provider fields | Preserved in the original CSV |

The adapter rejects conflicting values for the same key, counts exact repeats as exclusions and leaves absent observations empty. Average value uses observed count and EUR value at the same grain. Public ECB data has no payment IDs or settlement events, so the dashboard shows corridor metrics for this source.

[ECB source query](https://data-api.ecb.europa.eu/service/data/PAY/Q.DE+FR+NL.FR+DE+NL.CT0.1._Z.N.PN+EUR?startPeriod=2022-Q1&endPeriod=2025-Q4&format=csvdata) · [ECB reuse terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)

## Payment events supplied by the analyst

```csv
payment_id,source_country,destination_country,received_at,settled_at,amount,currency,status
example-001,DE,FR,2025-01-03T09:30:00+01:00,2025-01-03T17:30:00+01:00,1250.00,EUR,settled
example-002,DE,NL,2025-01-03T10:00:00+01:00,,100.00,EUR,pending
```

These example records demonstrate the import format. Use ISO 8601 timestamps with an explicit UTC offset, uppercase country and currency codes, decimal amounts in the source currency, and `settled`, `pending` or `failed`. For settled payments, supply an actual settlement timestamp. Leave settlement blank on other rows. The first valid occurrence of each source-country/payment-ID key wins. The configurable SLA counts only accepted, settled payments and includes the exact cutoff. Mixed-currency totals are left empty until a single currency is selected by using the currency filter.

The [UK Open Banking 4.0.1 payment schema](https://github.com/OpenBankingUK/read-write-api-specs/blob/master/dist/openapi/payment-initiation-openapi.json) can inform an upstream adapter. Map the payment ID, instructed amount/currency and destination country from the international payment response. A status update time records a change in the API resource, and the expected settlement time is an estimate. Use independently verified receipt and settlement events for this CSV.
