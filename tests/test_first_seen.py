#!/usr/bin/env python3
"""first_seen_prices.json: reused article numbers reset, drop dates stay put."""

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import fetch_systembolaget as fsb  # noqa: E402
import price_drops  # noqa: E402

TODAY = date.today().isoformat()


def wine(name, price, nr="1"):
    return {"nr": nr, "name": name, "sub": "", "price": price, "vol": 750}


def run(tmp_path, monkeypatch, first_seen, products):
    monkeypatch.setattr(fsb, "HIST_DIR", str(tmp_path))
    monkeypatch.setattr(price_drops, "HIST_DIR", str(tmp_path))
    price_drops._history.cache_clear()
    (tmp_path / "first_seen_prices.json").write_text(json.dumps(first_seen))
    fsb.save_price_snapshot(products)
    return json.loads((tmp_path / "first_seen_prices.json").read_text())


def fp(name):
    return price_drops.fingerprint(name, "")


def test_reused_number_starts_fresh(tmp_path, monkeypatch):
    fs = run(tmp_path, monkeypatch, {"1": {"price": 919.0, "date": "2026-03-24", "n": fp("Ermitage")}},
             [wine("Montepulciano", 119.0)])
    assert fs["1"]["price"] == 119.0 and "drop_price" not in fs["1"]


def test_same_product_keeps_its_drop(tmp_path, monkeypatch):
    fs = run(tmp_path, monkeypatch, {"1": {"price": 149.0, "date": "2026-03-24", "n": fp("Montepulciano")}},
             [wine("Montepulciano", 119.0)])
    assert fs["1"]["price"] == 149.0 and fs["1"]["drop_price"] == 119.0


def test_drop_date_is_not_rewritten_daily(tmp_path, monkeypatch):
    entry = {"price": 149.0, "date": "2026-03-24", "drop_date": "2026-10-01",
             "drop_price": 119.0, "n": fp("Montepulciano")}
    fs = run(tmp_path, monkeypatch, {"1": entry}, [wine("Montepulciano", 119.0)])
    assert fs["1"]["drop_date"] == "2026-10-01"


def test_legacy_entry_reset_when_snapshots_show_another_product(tmp_path, monkeypatch):
    import gzip
    with gzip.open(tmp_path / "prices_2026-10-01.json.gz", "wt") as f:
        json.dump({"1": {"p": 919.0, "n": fp("Ermitage")}}, f)
    fs = run(tmp_path, monkeypatch, {"1": {"price": 919.0, "date": "2026-03-24"}},
             [wine("Montepulciano", 119.0)])
    assert fs["1"] == {"price": 119.0, "date": TODAY, "n": fp("Montepulciano")}
