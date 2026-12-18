#!/usr/bin/env python3
"""health_digest: checks must report the data's real age, not the file's."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import health_digest as hd  # noqa: E402


def gsc(tmp_path, monkeypatch, days_old):
    exported = (datetime.now() - timedelta(days=days_old)).strftime("%Y-%m-%d")
    (tmp_path / "gsc_history.json").write_text(
        json.dumps({"exported": exported, "totals": {"clicks": 1, "impressions": 2}}))
    monkeypatch.setattr(hd, "DATA_DIR", tmp_path)  # file mtime is now: must not matter
    return hd.check_gsc()


def test_gsc_stale_export_is_red_despite_fresh_file(tmp_path, monkeypatch):
    assert gsc(tmp_path, monkeypatch, 160)["level"] == "red"


def test_gsc_fresh_export_is_green(tmp_path, monkeypatch):
    assert gsc(tmp_path, monkeypatch, 1)["level"] == "green"


def test_missing_resend_key_in_ci_is_flagged(monkeypatch):
    monkeypatch.setenv("CI", "true")
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    assert hd.check_alerts()["level"] == "amber"
