"""Verification of price drops against our own daily price snapshots.

Systembolaget reuses article numbers for unrelated products. Price history
(first_seen_prices.json, prissankt_bootstrap.json) is keyed by number alone,
so a new 119 kr wine could inherit an old 919 kr wine's price and show up as
an 87% "price drop". In Dec 2026 this put dozens of fake 50-95% drops in the app.

A drop is shown only if our own snapshots back it up:
  1. the higher price was observed for this number in a daily snapshot,
  2. if any snapshot carries a name fingerprint for a different product, the
     higher price must have been observed with the current product's fingerprint,
  3. the number was not absent for more than MAX_GAP snapshots in a row after
     the last observation of the higher price (absence = possible reuse).
Drops older than the first snapshot cannot be verified and are not shown.
"""
import glob
import hashlib
import os
from functools import lru_cache

from constants import read_snapshot

HIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "history")
MAX_GAP = 3


def fingerprint(name, sub):
    """Same name fingerprint as fetch_systembolaget.save_price_snapshot."""
    return hashlib.md5(f"{name or ''}|{sub or ''}".encode()).hexdigest()[:6]


@lru_cache(maxsize=1)
def _history():
    files = sorted(glob.glob(os.path.join(HIST_DIR, "prices_*.json*")))
    dates, obs = [], {}
    for f in files:
        d = os.path.basename(f)[len("prices_"):].split(".")[0]
        if dates and dates[-1] == d:
            continue  # both .json and .json.gz for the same day
        dates.append(d)
        for nr, row in read_snapshot(f).items():
            if isinstance(row, dict):
                obs.setdefault(nr, {})[d] = (row.get("p"), row.get("n"))
            else:
                obs.setdefault(nr, {})[d] = (row, None)
    return dates, obs


def is_verified_drop(nr, name, sub, old_price):
    """True if our snapshots show this product at old_price (see module doc)."""
    dates, obs = _history()
    seen = obs.get(str(nr))
    if not seen or not old_price:
        return False
    fp = fingerprint(name, sub)
    high = [d for d, (p, _) in seen.items() if p and p >= old_price - 1]
    if any(n and n != fp for _, n in seen.values()):
        high = [d for d in high if seen[d][1] == fp]
    if not high:
        return False
    run = 0
    for d in dates[dates.index(max(high)):]:
        run = 0 if d in seen else run + 1
        if run > MAX_GAP:
            return False
    return True
