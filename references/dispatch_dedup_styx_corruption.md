# Why dispatch_taste_dedup.py must not touch Styx signals

## What goes wrong

`dispatch_taste_dedup.py` compares `(venue_name, event_date[:10], extraction_source)`.

- Email and calendar signals carry `event_date`.
- **Styx signals carry `date`, not `event_date`.**

Every Styx signal for a place then has the same key, `(venue_name, "", "styx")`. The script keeps the first and deletes the rest. Run after a daily Styx delta, it removes nearly everything the delta wrote.

## Recovery

Do this with the user's yes, because it replaces the current files.

1. Pause the jobs that write to the data folder.
2. Keep the damaged files:
   ```bash
   cp signals.jsonl signals.jsonl.corrupt.bak
   cp items.jsonl items.jsonl.corrupt.bak
   ```
3. Put back the last good copy of both files, from your backup.
4. Run `python3 scripts/verify_taste_delta.py` and note what it reports before you go on.
5. Run `python3 scripts/styx_delta_corrected.py`. It adds what is missing and repairs links.
6. Run `python3 scripts/verify_taste_delta.py` again. It must print `VERIFY PASSED`, or only what step 4 already showed.

## Rules

- Use `dispatch_taste_dedup.py` only on a store without Styx signals. Everywhere else use `safe_taste_dedup.py`, which reads both date fields and refuses to write if a Styx signal would be lost.
- After any Styx delta the check is `verify_taste_delta.py`.
- "N created" from a script isn't proof.

## What styx_delta_corrected.py takes care of

- One transaction can have several merchant rows. Candidates are compared by name and date before any lookup, so one purchase gives one signal.
- Signals linked to an existing place are written, not only linked in memory.
- Names are compared in the same normalized form everywhere, so old unlinked signals find their item.
- Both files are built in memory and written at the end, so a failed run can't leave half a store.
