# Historical scans: which account

A historical scan must read the user's own account. The agent's account has no order emails and no old calendar, so a scan through it finds nothing and still succeeds.

Before a backfill:

1. Run a short one: `taste_scan.py scan-historical 1`.
2. Check that it says `Initialized Gmail and Calendar with operator_email.json`.
3. If it names another file, stop. The line above says why the user's file was skipped. See `references/cron_failure.md`.

Then run the real one in steps, such as `scan-historical 90` or `scan-calendar 90`. Count `signals.jsonl` before and after each, and run `safe_taste_dedup.py --dry-run`.

Read-only access is enough. See `references/api_auth.md`.
