# Backup and Restore

Taste doesn't back itself up. If the user wants a backup, these files in the data folder hold everything:

| File | Holds |
|---|---|
| `signals.jsonl` | Consumption signals |
| `items.jsonl` | Places and things, with enrichment |
| `extractions.jsonl` | What was read from email and calendar, including parts of emails |
| `links.jsonl` | Links between items |
| `decisions.jsonl` | Audit log |
| `config.json` | Settings, including dietary restrictions |

They say where someone eats, stays and shops, and when. Keep copies on a private disk or in encrypted storage, never in a shared or public repository. Leave out `music/spotify_token.json`, because it is a sign-in.

`styx.db` and `transactions.db` belong to Styx, which has its own backup notes.

## Restore

**Restoring overwrites the current files, and anything added since the backup is lost.** Tell the user that, with the date of the backup, and wait for their yes.

1. Pause every job that writes to the data folder: `taste:scan`, the backfills and the Spotify sync. Check that none is still running.
2. Keep a copy of what is there now:
   ```bash
   cp -a "$TASTE_DATA_DIR" "$TASTE_DATA_DIR.before-restore-$(date +%Y%m%dT%H%M%S)"
   ```
3. Put the backup in a new folder first and check that each line parses:
   ```bash
   python3 -c "import json,sys; print(sum(1 for l in open(sys.argv[1]) if l.strip() and json.loads(l)))" /path/to/backup/signals.jsonl
   ```
4. Copy the files you need into the data folder.
5. Run `python3 scripts/verify_taste_delta.py`. If it finds problems that the copy from step 2 doesn't have, put that copy back.
6. Start the jobs again.
