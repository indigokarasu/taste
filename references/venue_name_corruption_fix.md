# `venue_name` holds part of an email subject

Names in the examples are made up.

## What it looks like

Order confirmations have subjects like "Your order from Cafe X is confirmed". A scan can store the end of the subject as part of the name:

- `"Cafe X is confirmed"`
- `"Oolong House (Leaf St) is confirmed"`

Only `venue_name` on signals is affected. Items keep their right names, so these signals don't count for their place.

## Check

```bash
grep -c "is confirmed" signals.jsonl
```

## Fix

This rewrites the user's data, so say how many signals it changes and wait for their yes. Copy `signals.jsonl` first. The same rule applied twice changes nothing more.

```python
import json, re
out = []
for line in open("signals.jsonl"):
    if line.strip():
        s = json.loads(line)
        for field in ("venue_name", "merchant_name"):
            if " is confirmed" in (s.get(field) or ""):
                s[field] = re.sub(r"\s+is confirmed.*$", "", s[field]).strip()
        out.append(json.dumps(s))
open("signals.jsonl.fixed", "w").write("\n".join(out) + "\n")
```

Compare the line counts, then replace `signals.jsonl` with the new file. Cleaned names can show real duplicates, so run `scripts/safe_taste_dedup.py --dry-run` afterwards.

## If new scans still do it

The name is read from the subject line, in the DoorDash part of `taste_scan.py`. Report it as a bug with a made-up example of the subject. Cleaning the data again only hides it.
