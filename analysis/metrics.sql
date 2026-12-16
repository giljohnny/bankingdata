-- Group by intake month in UTC. Keep unparseable dates in their own bucket.
SELECT market, COALESCE(received_month, 'unassigned') AS month, COUNT(*) AS received,
    COUNT(*) FILTER (WHERE reason IS NULL) AS accepted,
    COUNT(*) FILTER (WHERE reason IS NOT NULL) AS quarantined,
    COUNT(*) FILTER (WHERE reason IS NULL AND status = 'settled') AS settled,
    COUNT(*) FILTER (WHERE reason IS NULL AND status = 'failed') AS failed,
    COUNT(*) FILTER (WHERE reason IS NULL AND within_sla = 1) AS on_time,
    COUNT(*) FILTER (WHERE reason = 'duplicate_id') AS duplicate_id,
    COUNT(*) FILTER (WHERE reason = 'missing_id') AS missing_id,
    COUNT(*) FILTER (WHERE reason = 'invalid_amount') AS invalid_amount,
    COUNT(*) FILTER (WHERE reason = 'unknown_status') AS unknown_status,
    COUNT(*) FILTER (WHERE reason = 'invalid_received_time') AS invalid_received_time,
    COUNT(*) FILTER (WHERE reason = 'invalid_settlement_time') AS invalid_settlement_time
FROM assessed
GROUP BY market, month
ORDER BY month, market;
