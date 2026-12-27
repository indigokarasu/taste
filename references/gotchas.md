# Gotchas

When to read: before a scan, Styx delta, enrichment run, or dispatch-triggered scan; when a run reports success but the data looks wrong; when debugging sign-in, dedup, backfill, or schema problems. Each entry is a rule with its reason. Names and dates in examples are made up.

## Rules for every run

- **A refused approval is a stop.** Scheduled runs use only the scripts that ship with this skill. If one isn't enough, or a tool call is refused because nobody is there to approve it, write nothing, record `degraded: approval_required` and tell the user. Don't run the same code another way.
- **This skill's own files are read-only to it.** When a script is wrong, report what it did and what it should do. Don't patch it in place; fixes come as a new release.
- **A success message is not proof.** "N created" says what a script meant to do. After any Styx delta run `scripts/verify_taste_delta.py`, and after any scan compare `wc -l signals.jsonl items.jsonl` with the counts from before.

## Sign-in and accounts

- **The wrong account looks like a quiet day.** When the user's token file is missing, empty or refused, `taste_scan.py` falls back to the agent's own account, which has no order emails. The scan then succeeds with 0 messages. Check the line `Initialized Gmail and Calendar with <file>` in every scan. `wc -c` on the token file shows an empty one.
- **A calendar scan can hide this.** The agent may see calendars that the user shared with it, so events are still found, but through the wrong account. Gmail shows the problem, calendar doesn't.
- **`invalid_grant` needs the user.** No retry helps. See `references/cron_failure.md`.
- **Token expiry formats are handled in memory.** `taste_scan.py` reads every known format and never writes to a credential file. See `references/token-repair.md`.
- **Styx delta doesn't need Google sign-in.** It uses `GOOGLE_PLACES_API_KEY`, so it still runs when email and calendar can't.

## Scans

- **`config.json` must have `email_sources`.** Without it an email scan loops over nothing and reports `services_scanned: []` and 0 signals, with no error. The shape is in `references/email_extraction.md`. Calendar scans don't use it.
- **What each command covers.** `scan-incremental` and `scan-historical` read Gmail only. `scan-calendar` reads calendars only. None of them runs the Styx delta or enrichment.
- **Calendar scans read every calendar the user can write to**, not only the primary one, so events from shared calendars are included.
- **A calendar signal keeps the event title as its `venue_name`.** "Lunch with Pat" at Cafe X is stored as "Lunch with Pat". To check one, match on the title and `event_date`, not on the place.
- **Calendar backfills are noisy.** Keep events that mention a restaurant, dinner or lunch, and drop appointments, meetings and calls. Add your own words to skip to `exclude_event_keywords` in `config.json`.
- **Check whether today's run already happened.** Two runs of the same job write the same signals twice. Look the job up in the scheduler's history first, and if it finished, check its result instead of running it again.
- **Two jobs can write the same calendar event.** Group `signals.jsonl` by `created_at[:16]` to see which run wrote what.
- **Old signals can carry the scan time as their date.** Versions before 3.8.0 did this for emails whose `Date` header they couldn't read. See `references/scan_historical_date_bug.md`.
- **`status` and `data-quality` read the default data folder.** If they show 0, set `TASTE_DATA_DIR`, or count with `wc -l`.

## Styx and duplicates

- **Dedup by `place_id`, not by name.** "Sample Tacos" and "Sample Tacos Cantina" can be one place with one `place_id`. If the place exists, link the signal to it. If not, create one item. See `references/styx_delta_placeid_dedup.md`.
- **Never match names by prefix or substring.** Cut-off bank names share long prefixes, so "Robin's Noodles And" is not "Robin's Nursery". Match the exact normalized name or the `place_id`. If neither matches, create a new item and leave it unenriched.
- **One purchase can appear under two merchant names.** When a bank feed renames a merchant, one `transaction_id` maps to two merchants, and a name check sees a new purchase. Compare `transaction_id`, and link when it already has a signal.
- **`transaction_id` lives in `metadata`.** Read `s.get("transaction_id") or (s.get("metadata") or {}).get("transaction_id")`. The same goes for `amount` on signals that came from receipts.
- **The same merchant, day and different amounts are real visits.** Two coffees on one day are two signals. Never collapse them. Collapse only when the `transaction_id` is shared and the amounts match.
- **A shared `transaction_id` with different signal types is fine.** A venue signal and a purchase signal can describe one charge. Keep both.
- **Normalize a stored `dedup_key` before comparing it.** Old rows hold `styx:oolong house:2031-01-01`, new ones `styx:oolonghouse:2031-01-01`. Some old rows also have `date: null`, with the date only inside the key. `styx_delta_corrected.py` handles both.
- **`safe_taste_dedup.py` can't see duplicate items.** It compares names on signals, so it can drop a signal that is the only link to one of two items for the same place. Merge duplicate items first, then run it with `--dry-run`, and check that the kept copy's `item_id` exists in `items.jsonl`.
- **Never run `dispatch_taste_dedup.py` after a Styx delta.** Styx signals have `date`, not `event_date`, so it keeps one per place and deletes the rest. See `references/dispatch_dedup_styx_corruption.md`.
- **Dedup tools that read `name` skip scan signals**, which use `venue_name`, and then report 0 duplicates. Use `safe_taste_dedup.py` or `clean_signals.py`.
- **The dedup key for scans is service, place and day.** The same place on two days gives two signals.

## Enrichment

- **Read the `ENRICHMENT: ok=` line.** When Places refuses the key (`REQUEST_DENIED`, no billing) or the daily quota is used up (HTTP 429), the delta still writes signals and reports `ok=0`. That is a problem with the key to report, not a day without new places. Once it is fixed, enrich the backlog. Don't run the delta again.
- **Cut-off names are fine for Places.** Its text search usually finds the right place from the first 15 characters. Send the name and the city and take the first result.
- **`taste_full_enrich.py` doesn't always save `enriched: true`.** It also writes `item-{name}` ids and `strength` instead of `signal_type`. For daily runs use `styx_delta_corrected.py`, then `taste_enrich_fix.py` for items that are still unenriched.
- **The dedup check in enrichment uses `venue_name`, not `name`.** Keep that in mind when the item schema changes.
- **Loans, transfers, income and fees aren't places.** Don't look them up.
- **Every lookup sends a place name and a city to Google.** Nothing else about the user goes with it.

## Other sources

- **Ratings from a rating app** arrive as `signal_type: "rating"` with `source: "miniapp"`, `likert_score` 1 to 5 and `go_back_choice`. They are first-party and have confidence 1.0. Their key is `miniapp:{venue_name}:{date}`.
- **Spotify stops without a refresh token.** See `references/spotify_oauth_fix.md`.
- **Use a Python that has `googleapiclient`** for Gmail and calendar scans, usually `/usr/bin/python3`.
