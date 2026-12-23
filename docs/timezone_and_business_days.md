# Timezone Handling and Business Days

## Storage convention

All timestamps in control and audit tables (and, by default, in Ore/Bronze) are stored in **UTC**.

- The file-arrival helper explicitly uses `datetime.now(timezone.utc)`.
- Spark `TimestampType` is stored as microseconds since the Unix epoch (UTC under the hood).
- Session timezone (`spark.sql.session.timeZone`) only affects display and conversion functions; it does not change the stored value.

Conversion to a local time zone is performed only when needed for presentation or for business rules.

## Business-day / end-of-day considerations (Silver & Gold)

Some validation rules in Silver and transformation rules in Gold need a **local time zone** to determine business-day boundaries.

Examples:

- A claim or eligibility file that arrives at 23:30 UTC may still belong to the prior business day in US Eastern time, or the next business day in a western time zone.
- “End of day” cutoffs for claims processing, remittance, or eligibility effective dates are typically defined in the payer’s or the source system’s local time zone, not UTC.
- Business dates themselves are usually date-only (no time component), but the *time of day relative to a specific zone* decides which business date a timestamp falls into.

### Guidance for later rules

When implementing Silver validation or Gold business logic that depends on business day:

1. Keep the raw timestamp in UTC.
2. Convert to the relevant local time zone only for the rule (e.g. `from_utc_timestamp(arrival_timestamp, 'America/New_York')`).
3. Derive the business date from the converted timestamp (truncating to date after the conversion).
4. Document the chosen time zone for each rule or source (payer HQ zone, source-system zone, etc.).
5. Prefer storing the derived business date as a separate `date` column rather than overwriting the original UTC timestamp.

This keeps the audit trail unambiguous while still supporting correct business-day logic.

## Related

- File arrival catalog: `docs/file_arrival_audit.md`
- Helper implementation: `src/python/file_catalog.py`
