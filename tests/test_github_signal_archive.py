import base64
import json
from datetime import datetime, timezone

import pytest

from app.storage.github_archive import GitHubSignalArchive, SignalArchiveNotConfigured


def _encoded(value):
    return {"encoding":"base64","content":base64.b64encode(json.dumps(value).encode()).decode()}


def test_github_archive_lists_recent_runs_and_flattens_signals(monkeypatch):
    today=datetime.now(timezone.utc).date()
    path=f"data/signals/{today:%Y/%m/%d}/runs.json"
    run={"run_id":"run-1","signals":[{"signal_id":"signal-1","symbol":"BTCUSDT"}]}
    day_archive={"date":today.isoformat(),"runs":[run]}
    archive=GitHubSignalArchive("read-only-token","owner/repo","signals/archive")
    def fake_request(url):
        if "/git/trees/" in url:
            return {"tree":[{"path":path},{"path":"data/signals/performance.json"}],"truncated":False}
        if path in url:
            return _encoded(day_archive)
        raise AssertionError(url)
    monkeypatch.setattr(archive,"_json_request",fake_request)
    result=archive.list_runs(days=30,limit=10)
    assert result["durable"] is True
    assert result["run_count"] == 1
    assert result["signal_count"] == 1
    assert result["signals"][0]["symbol"] == "BTCUSDT"
    assert result["runs"][0]["archive_path"] == path


def test_github_archive_reads_performance_file(monkeypatch):
    archive=GitHubSignalArchive("read-only-token","owner/repo")
    payload={"data_status":"available","total_records":20,"win_rate_pct":55.0}
    monkeypatch.setattr(archive,"_json_request",lambda url:_encoded(payload))
    assert archive.performance()["total_records"] == 20


def test_github_archive_requires_token():
    archive=GitHubSignalArchive(None,"owner/repo")
    assert archive.health()["durable"] is False
    with pytest.raises(SignalArchiveNotConfigured):
        archive.list_runs()


def test_github_archive_validates_history_bounds():
    archive=GitHubSignalArchive("token","owner/repo")
    with pytest.raises(ValueError):
        archive.list_runs(days=366)
