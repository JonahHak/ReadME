"""Immutable prediction ledger: append-only JSONL, each entry hash-chained to the previous one, so
a historical prediction can't be silently rewritten after the result is known. Grades are appended
as separate entries; they never edit the original prediction."""
from __future__ import annotations
import hashlib, json, os, datetime

LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "predictions", "ledger.jsonl")


def _last_hash():
    if not os.path.exists(LEDGER):
        return "GENESIS"
    with open(LEDGER) as f:
        lines = [l for l in f if l.strip()]
    return json.loads(lines[-1])["hash"] if lines else "GENESIS"


def append(kind: str, payload: dict) -> dict:
    entry = dict(kind=kind, logged_at_utc=datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
                 prev=_last_hash(), payload=payload)
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True, default=str).encode()).hexdigest()
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a") as f:
        f.write(json.dumps(entry, default=str) + "\n")
    return entry


def verify() -> bool:
    prev = "GENESIS"
    with open(LEDGER) as f:
        for line in f:
            e = json.loads(line)
            h = e.pop("hash")
            if e["prev"] != prev or hashlib.sha256(json.dumps(e, sort_keys=True, default=str).encode()).hexdigest() != h:
                return False
            prev = h
    return True
