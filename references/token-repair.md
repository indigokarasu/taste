# Token expiry formats

Nothing has to be repaired before a scan. `taste_scan.py` reads the user's token file, understands every expiry format below, and never writes to the file.

This page is for reading an error from another tool that uses the same file.

| In the file | What other tools may say |
|---|---|
| `"2031-01-01T10:00:00+00:00"` (offset) | `unconverted data remains: +00:00` |
| `1924992000.5` (a number) | `'float' object has no attribute 'rstrip'` |
| `"2031-01-01T10:00:00.123456"` (fraction) | `unconverted data remains: .123456` |
| `"1924992000"` (a number as text) | a format mismatch |
| `"2031-01-01T10:00:00.123456Z"` (fraction and Z) | `unconverted data remains: .123456Z` |

The expiry is always UTC. An expiry that can't be read counts as expired, and the script then asks Google for a new access token, which it keeps in memory.

If another tool stumbles over its own file, tell the user which tool and which format. Don't edit credential files.

`invalid_grant` is something else: access was withdrawn. See `references/cron_failure.md`.
