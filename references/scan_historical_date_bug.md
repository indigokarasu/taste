# Signals dated with the scan time

**Fixed.** `taste_scan.py` reads the email's `Date` header with `email.utils.parsedate_to_datetime`, which handles all the usual forms. Versions before 3.8.0 knew one form only and gave every other email the time of the scan as its date.

Read this when old signals look wrong: many `event_date` values within the same minute, on a day when a scan ran.

## Why it matters

Old habits then look recent. Decay has no effect, and the model leans to whatever was scanned last.

## Find them

```python
import collections, json
c = collections.Counter((json.loads(l).get("event_date") or "")[:16] for l in open("signals.jsonl") if l.strip())
print([x for x in c.most_common(10) if x[1] > 20])
```

A minute with dozens of signals is a scan, not a day out.

## Remove them

This rewrites the user's data, so tell them what you found and wait for their yes.

1. Pause the jobs that write to the data folder.
2. Copy `signals.jsonl` to `signals.jsonl.before-date-fix`.
3. Write a new file without the signals from those minutes, and check that every line parses.
4. Replace `signals.jsonl` with it.
5. Run the historical scan again. It gives the right dates.
6. Run `scripts/safe_taste_dedup.py --dry-run` and look at the counts yourself.

`items.jsonl` may keep one extra count or date per place. Recommendations go by the signals, so that has little effect.

## Dedup and scan signals

A dedup that reads `name` or `normalized_name` skips scan signals, which use `venue_name`, and reports 0 duplicates. `clean_signals.py` and `safe_taste_dedup.py` read the right field.
