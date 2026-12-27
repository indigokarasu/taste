#!/usr/bin/python3
"""verify_taste_delta.py — integrity check after a Styx->Taste delta write.

Usage:
  /usr/bin/python3 scripts/verify_taste_delta.py [--data-dir DIR]
The default is $TASTE_DATA_DIR, else commons/data/ocas-taste under $AGENT_ROOT (~/.hermes).

Asserts (exits non-zero on any violation):
  - zero duplicate item_id across items.jsonl
  - zero place_id collisions across items.jsonl (same place_id on >1 item)
  - zero signals.jsonl rows whose item_id does not resolve to a real item
  - zero (merchant_name, date) duplicates among source=styx signals
If --expect-place-ids is given (comma-separated place_ids), also asserts exactly one
item per given place_id.

A successful ingestion SCRIPT return ("N created") is NOT proof of integrity. This
script is the proof. Status is testimony, not action.
"""
import sys
if __name__ == "__main__" and ("--help" in sys.argv or "-h" in sys.argv):
    print('Verify Styx delta write integrity: place_id collisions, item dupes, orphaned signals.')
    print("Usage: verify_taste_delta.py [options]")
    print("Run with no arguments for default behavior; see SKILL.md for flags.")
    print("  -h, --help  Show this help message")
    sys.exit(0)
import json
import os
import collections
import argparse

AGENT_ROOT = os.environ.get("AGENT_ROOT") or os.path.expanduser("~/.hermes")
DATA = os.environ.get("TASTE_DATA_DIR") or os.path.join(AGENT_ROOT, "commons", "data", "ocas-taste")


def load(p):
    out = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect-place-ids", default="",
                    help="comma-separated canonical place_ids; asserts exactly 1 item each")
    ap.add_argument("--data-dir", default=DATA)
    args = ap.parse_args()
    items = load(f"{args.data_dir}/items.jsonl")
    sigs = load(f"{args.data_dir}/signals.jsonl")

    errors = []

    # 1) item_id uniqueness
    idc = collections.Counter(it.get("item_id") for it in items)
    id_dupes = [k for k, c in idc.items() if c > 1]
    if id_dupes:
        errors.append(f"item_id duplicates: {id_dupes}")

    # 2) place_id collisions
    pidc = collections.defaultdict(list)
    for it in items:
        if it.get("place_id"):
            pidc[it["place_id"]].append(it.get("item_id"))
    coll = {p: ids for p, ids in pidc.items() if len(ids) > 1}
    if coll:
        errors.append(f"place_id collisions: {coll}")

    # 3) orphaned signals
    ids = {it.get("item_id") for it in items}
    orphans = []
    for s in sigs:
        iid = s.get("item_id")
        if iid and iid not in ids:
            orphans.append((s.get("merchant_name"), iid, s.get("date")))
    if orphans:
        errors.append(f"orphaned signals (item_id not found): {orphans[:5]}"
                     + (f" (+{len(orphans)-5} more)" if len(orphans) > 5 else ""))

    # 4) (merchant_name, date) dupes among source=styx
    # Legacy styx signals carry venue/date only in `dedup_key` ("styx:{name}:{date}");
    # without the fallback they all collapse to (None, None) and look like
    # one false duplicate. Parse the key when the fields are absent.
    # A merchant can legitimately charge twice in one day (two visits, two cards).
    # Only treat as duplicate when the transaction itself matches, so prefer
    # transaction_id and fall back to the dedup_key's trailing discriminator.
    def _mkey(s):
        m, d = s.get("merchant_name"), s.get("date")
        # Styx writes the transaction id under metadata.transaction_id; older rows
        # use a bare top-level field. Without the metadata fallback every such row
        # keys as (None, date, None), so two DIFFERENT venues charged on the same
        # day (Cafe X and Oolong House, say) collapse into one false
        # duplicate and mask the real violations behind it.
        txn = s.get("transaction_id") or (s.get("metadata") or {}).get("transaction_id")
        if txn:
            return (m or s.get("venue_name") or s.get("merchant_name"), d, txn)
        dk = s.get("dedup_key") or ""
        if dk.startswith("styx:"):
            rest = dk[len("styx:"):]
            stem, _, disc = rest.rpartition(":")
            if stem and disc and not disc[:4].isdigit():
                return (stem, d, disc)   # transaction-scoped key
        if m is None and d is None:
            parts = dk[len("styx:"):].rsplit(":", 1) if dk.startswith("styx:") else []
            if len(parts) == 2:
                return (parts[0], parts[1])
        return (m, d, None)

    k = collections.Counter(_mkey(s) for s in sigs if s.get("source") == "styx")
    sdup = [x for x, c in k.items() if c > 1]
    if sdup:
        errors.append(f"duplicate (merchant,date) styx signals: {sdup}")

    # 5) optional: exactly-one-item per expected place_id
    if args.expect_place_ids:
        for pid in [p for p in args.expect_place_ids.split(",") if p]:
            recs = [it for it in items if it.get("place_id") == pid]
            if len(recs) != 1:
                errors.append(f"expected 1 item for place {pid}, found {len(recs)}")

    print(f"items={len(items)} signals={len(sigs)}")
    if errors:
        print("VERIFY FAILED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("VERIFY PASSED")


if __name__ == "__main__":
    main()