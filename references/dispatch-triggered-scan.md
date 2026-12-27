# Dispatch-triggered incremental scan

**Trigger:** the dispatcher fires `taste_new_data`.

## Steps

1. Note `wc -l signals.jsonl items.jsonl`.
2. Run the scan:
   ```bash
   /usr/bin/python3 scripts/taste_scan.py scan-incremental 24
   ```
   It prints JSON with `signals_created`, `cancellations`, `services_scanned` and `extractions`. New signals are written by the script.
3. Check the line `Initialized Gmail and Calendar with operator_email.json`. If it names another file, the scan read the wrong account. Report that and stop.
4. Look for repeats:
   ```bash
   /usr/bin/python3 scripts/safe_taste_dedup.py --dry-run
   ```
   Run it without `--dry-run` only when it opened `signals.jsonl`, the Styx count stays the same, and the groups it would collapse are true repeats. It makes a backup next to the file first.
5. Write the journal in `journals/ocas-taste/YYYY-MM-DD/taste-scan-{ts}.json`:
   ```json
   {"run_id": "taste-scan-{ts}", "run_type": "dispatch_scan", "timestamp": "...", "summary": "...",
    "metrics": {"signals_created": 0, "cancellations": 0, "services_scanned": [], "extractions_processed": 0}}
   ```

Taste runs on its own. Run the scan even when the other parts of the same dispatch had nothing to do. If the dispatcher reported changes and the scan found none, note a possible false trigger in the evidence log.

## Why repeats happen

Several dispatches on one day scan the same 24 hours. Each copy gets its own `signal_id` and `created_at`, so a dedup on those finds nothing. The key that works is place, day and source, which is what `safe_taste_dedup.py` uses.

**Don't use `dispatch_taste_dedup.py` on a store that has Styx signals.** Those carry `date`, not `event_date`, so it keeps one per place and deletes the rest. See `references/dispatch_dedup_styx_corruption.md`.

If the scan created nothing, there is nothing to dedup.

## Details

- **Python:** one that has `googleapiclient`, usually `/usr/bin/python3`.
- **Paths:** run the scripts from the skill's own folder, or by their full path. The data folder is `TASTE_DATA_DIR`, or `commons/data/ocas-taste` under the agent root.
- **Expired tokens:** the script gets a new one by itself, in memory. Nothing needs repair before a scan.
