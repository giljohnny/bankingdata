-- A physical row receives one disposition. The first valid record wins.
CREATE TABLE assessed AS
WITH validated AS (
    SELECT *,
        substr(received_utc, 1, 7) AS received_month,
        CASE
            WHEN payment_id IS NULL THEN 'missing_id'
            WHEN received_utc IS NULL THEN 'invalid_received_time'
            WHEN amount_minor IS NULL THEN 'invalid_amount'
            WHEN status IS NULL THEN 'unknown_status'
            WHEN status = 'settled'
                AND (settled_utc IS NULL
                    OR unixepoch(settled_utc) < unixepoch(received_utc))
                THEN 'invalid_settlement_time'
            WHEN status = 'failed' AND has_settlement THEN 'invalid_settlement_time'
        END AS validation_issue
    FROM staging
), ranked_valid AS (
    SELECT market, source_row,
        ROW_NUMBER() OVER (PARTITION BY market, payment_id ORDER BY source_row) AS payment_rank
    FROM validated
    WHERE validation_issue IS NULL
)
SELECT v.*,
    CASE
        WHEN v.validation_issue IS NOT NULL THEN v.validation_issue
        WHEN r.payment_rank > 1 THEN 'duplicate_id'
    END AS reason,
    CASE
        WHEN v.status = 'settled'
            AND unixepoch(v.settled_utc) - unixepoch(v.received_utc) <= 86400
        THEN 1 ELSE 0
    END AS within_sla
FROM validated AS v
LEFT JOIN ranked_valid AS r USING (market, source_row);

CREATE VIEW accepted AS
SELECT market, source_row, payment_id, received_utc, settled_utc,
    received_month, currency, amount_minor, status, within_sla
FROM assessed
WHERE reason IS NULL;

CREATE UNIQUE INDEX accepted_keys
ON assessed (market, payment_id)
WHERE reason IS NULL;
