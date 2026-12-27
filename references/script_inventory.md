# Script Inventory

Quick reference for what each script in `scripts/` does and when to use it.

| Script | Purpose | Full pipeline? | Needs OAuth? | Needs GOOGLE_PLACES_API_KEY? |
|---|---|---|---|---|
| `taste_scan.py` | Email/calendar scan + CLI entry point | Email/calendar only | Yes, read-only (Gmail/Calendar) | No |
| `taste_full_enrich.py` | Styx delta + cross-source dedup + enrichment | Yes (Styx→Taste) | No | Yes |
| `taste_cleanup_and_enrich.py` | Cross-source dedup + retry failed enrichments | Recovery only | No | Yes |
| `clean_signals.py` | Remove generic meal titles + dedup signals | Dedup only | No | No |
| `email_scan.py` | Simple scanner for subjects and events, without reading email bodies | Email/calendar only | Yes, read-only | No |
| `styx_delta_corrected.py` | Daily Styx delta, linked by `place_id` | Styx only | No | Yes |
| `taste_enrich_fix.py` | Enrich items that are still unenriched | Enrichment only | No | Yes |
| `verify_taste_delta.py` | Check the store after a delta | Check only | No | No |
| `spotify_history_puller.py` | Print recent Spotify plays | Spotify only | Spotify sign-in | No |

## Key Distinction

**`taste_scan.py scan-historical N`** scans Gmail only. It fails entirely if OAuth is broken.

**`taste_full_enrich.py [--limit N]`** runs the full Styx-to-Taste pipeline:
1. Queries styx.db for food merchants not yet in taste
2. Scans email extractions for restaurants not in taste
3. Cross-source dedup
4. Enriches all unenriched items via Google Places
5. Works without OAuth: uses `GOOGLE_PLACES_API_KEY` from the environment or `secrets/plaid.env`

It reads Styx and never writes to it.

**`clean_signals.py <path>`** deduplicates signals JSONL:
- Removes generic meal titles (Breakfast, Lunch, Dinner, Brunch)
- Deduplicates on (venue_name, event_date, extraction_source, domain)
- Overwrites the file in-place with cleaned set
- Run after enrichment passes

## Non-food merchants

Taste doesn't look up shops, services or transport for Styx. Styx has its own enrichment, and Taste leaves its tables alone.

## When OAuth is Broken

What still works:
- `taste_full_enrich.py` (Styx delta + enrichment)
- Manual signal ingestion
- `taste_cleanup_and_enrich.py` (dedup + retry)
- `clean_signals.py` (signal dedup)
- Enrichment via Places API

What fails:
- `taste_scan.py scan-historical` (email)
- `taste_scan.py scan-calendar` (calendar)
- Any MCP-based Gmail/Calendar access
- Spotify sync (separate auth issue)

## Invocation

Run a script from the skill's folder, with a Python that has `googleapiclient` for the scans:

```bash
/usr/bin/python3 scripts/<script>.py --help
```

The data folder is `TASTE_DATA_DIR`, or `commons/data/ocas-taste` under `AGENT_ROOT` (default `~/.hermes`).
