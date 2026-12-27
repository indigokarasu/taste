# Daily pipeline

The order for the daily `taste:scan` job. Nobody is there during a scheduled run, so it uses only the scripts that ship with this skill. A refused approval is a stop: write nothing, record `degraded: approval_required` and tell the user.

1. **Email:** `taste_scan.py scan-incremental 24`. Check the `Initialized Gmail and Calendar with ...` line.
2. **Styx delta:** `styx_delta_corrected.py --dry-run`, then without `--dry-run`. It finds new food transactions, looks the places up and links them.
3. **Check:** `verify_taste_delta.py`. It must print `VERIFY PASSED`. If it doesn't, stop and report.
4. **Unenriched items:** `taste_enrich_fix.py --limit 20`, if any are left.
5. **Journal:** `journals/taste-scan-{YYYY-MM-DD}.json`.

## Details

- **Places key:** `GOOGLE_PLACES_API_KEY` in the environment, or in `secrets/plaid.env` under the agent root.
- **Dedup key:** `{source}:{normalized_venue}:{date[:10]}`, such as `styx:oolonghouse:2031-01-01`.
- **Item schema:** `domain: 'food'`, `signal_type: 'purchase'`, a UUID-style `item_id`.
- **Pause between Places calls:** 100 ms.
- **Data folder:** `TASTE_DATA_DIR`, or `commons/data/ocas-taste` under the agent root.
- **Databases (read only):** `data/styx.db` and `data/transactions.db` under the agent root.

## What `taste_full_enrich.py` does

Three things, despite its name:

1. Food merchants in Styx that aren't in Taste yet.
2. Restaurants in saved email extractions that aren't in Taste yet.
3. Items in `items.jsonl` with `enriched: false`.

It doesn't scan email itself, and it doesn't write to Styx. Items that aren't places, such as songs, flights and products, fail to enrich, and that is expected.

Don't look up loans, income, transfers or bank fees in Places. They aren't venues.
