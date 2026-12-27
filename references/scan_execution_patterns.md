# Scan commands

Run these from the skill's folder, with a Python that has `googleapiclient` (usually `/usr/bin/python3`).

| What | Command |
|---|---|
| New emails since the last scan | `/usr/bin/python3 scripts/taste_scan.py scan-incremental 24` |
| Older emails | `/usr/bin/python3 scripts/taste_scan.py scan-historical 90` |
| Calendars | `/usr/bin/python3 scripts/taste_scan.py scan-calendar 90` |
| New restaurant charges from Styx | `/usr/bin/python3 scripts/styx_delta_corrected.py` |

The number is hours for `scan-incremental` and days for the others.

**Output:** JSON with `signals_created`, `cancellations`, `services_scanned` and, for a historical scan, `total_messages_processed`.

**Email scans are email only.** They don't run the Styx delta or enrichment.

**Data folder:** `TASTE_DATA_DIR`, or `commons/data/ocas-taste` under the agent root.

## Accounts

| Account | File in the credentials folder | Used for |
|---|---|---|
| The user | `operator_email.json` | Gmail and calendar |
| The agent | `agent_email.json` | Only when the user's can't be used. It has no order emails |

Check in every run that the user's file was loaded. An empty or refused one leads to the agent's account and 0 results.
