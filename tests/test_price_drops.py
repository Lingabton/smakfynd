#!/usr/bin/env python3
"""Tests for price_drops.py: a price drop is shown only if our snapshots back it up."""

import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import price_drops  # noqa: E402

FP_OLD = price_drops.fingerprint("Jaboulet", "Ermitage")
FP_NEW = price_drops.fingerprint("Levorato", "Montepulciano")


def history(tmp_path, monkeypatch, days):
    """days: list of {nr: row} snapshots, one per consecutive day."""
    for i, snap in enumerate(days):
        with gzip.open(tmp_path / f"prices_2026-10-{i + 1:02d}.json.gz", "wt") as f:
            json.dump(snap, f)
    monkeypatch.setattr(price_drops, "HIST_DIR", str(tmp_path))
    price_drops._history.cache_clear()


def test_real_drop_is_verified(tmp_path, monkeypatch):
    history(tmp_path, monkeypatch, [{"1": {"p": 149.0, "n": FP_NEW}}] * 3
            + [{"1": {"p": 119.0, "n": FP_NEW}}] * 3)
    assert price_drops.is_verified_drop("1", "Levorato", "Montepulciano", 149.0)


def test_reused_number_is_rejected(tmp_path, monkeypatch):
    # 919 kr belonged to another product with the same article number
    history(tmp_path, monkeypatch, [{"1": {"p": 919.0, "n": FP_OLD}}] * 3
            + [{"1": {"p": 119.0, "n": FP_NEW}}] * 3)
    assert not price_drops.is_verified_drop("1", "Levorato", "Montepulciano", 919.0)


def test_price_never_observed_is_rejected(tmp_path, monkeypatch):
    # old price only from first_seen/bootstrap, never in a snapshot
    history(tmp_path, monkeypatch, [{"1": {"p": 119.0}}] * 5)
    assert not price_drops.is_verified_drop("1", "Levorato", "Montepulciano", 919.0)


def test_long_absence_is_rejected(tmp_path, monkeypatch):
    # number disappears for a week, then returns far cheaper: possible reuse
    history(tmp_path, monkeypatch, [{"1": {"p": 919.0}}] + [{}] * 7 + [{"1": {"p": 119.0}}])
    assert not price_drops.is_verified_drop("1", "Levorato", "Montepulciano", 919.0)


def test_short_absence_is_tolerated(tmp_path, monkeypatch):
    history(tmp_path, monkeypatch, [{"1": {"p": 149.0}}] + [{}] * 2 + [{"1": {"p": 119.0}}])
    assert price_drops.is_verified_drop("1", "Levorato", "Montepulciano", 149.0)


def test_old_float_snapshots_count_as_observations(tmp_path, monkeypatch):
    history(tmp_path, monkeypatch, [{"1": 149.0}, {"1": 119.0}])
    assert price_drops.is_verified_drop("1", "Levorato", "Montepulciano", 149.0)
