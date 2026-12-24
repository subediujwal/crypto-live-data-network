"""Read-only reader for the private, versioned GitHub signal archive branch."""
from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class SignalArchiveNotConfigured(RuntimeError):
    pass


class SignalArchiveError(RuntimeError):
    pass


class GitHubSignalArchive:
    def __init__(self, token: str | None, repository: str, branch: str = "signals/archive", timeout: float = 10):
        self.token = token.strip() if isinstance(token, str) and token.strip() else None
        self.repository = repository
        self.branch = branch
        self.timeout = timeout

    def _json_request(self, url: str):
        if not self.token:
            raise SignalArchiveNotConfigured("GITHUB_ARCHIVE_TOKEN is not configured.")
        request = Request(url, headers={
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Crypto-Live-Data-Network-Signal-Archive",
        })
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code == 403:
                raise SignalArchiveError("GitHub archive access was denied or the API rate limit was reached.") from exc
            raise SignalArchiveError(f"GitHub archive request failed with HTTP {exc.code}.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise SignalArchiveError("GitHub signal archive could not be reached.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SignalArchiveError("GitHub signal archive returned invalid JSON.") from exc

    def _contents(self, path: str):
        url = f"https://api.github.com/repos/{self.repository}/contents/{quote(path, safe='/')}?ref={quote(self.branch, safe='')}"
        payload = self._json_request(url)
        if payload is None:
            return None
        if not isinstance(payload, dict) or payload.get("encoding") != "base64" or not isinstance(payload.get("content"), str):
            raise SignalArchiveError("GitHub archive file has an unsupported contents representation.")
        try:
            raw = base64.b64decode(payload["content"], validate=False)
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SignalArchiveError("GitHub archive file is not valid JSON.") from exc

    def list_runs(self, *, days: int = 30, limit: int = 50):
        if not 1 <= days <= 365 or not 1 <= limit <= 365:
            raise ValueError("days and daily-file limit must be 1–365")
        tree_url = f"https://api.github.com/repos/{self.repository}/git/trees/{quote(self.branch, safe='')}?recursive=1"
        payload = self._json_request(tree_url)
        if not isinstance(payload, dict) or not isinstance(payload.get("tree"), list):
            raise SignalArchiveError("GitHub signal archive branch or tree is unavailable.")
        if payload.get("truncated"):
            raise SignalArchiveError("GitHub signal archive tree was truncated; refusing an incomplete history.")
        cutoff = datetime.now(timezone.utc).date() - timedelta(days=days)
        paths = []
        for item in payload["tree"]:
            path = item.get("path") if isinstance(item, dict) else None
            if not isinstance(path, str) or not path.startswith("data/signals/") or not path.endswith(".json"):
                continue
            if path.endswith("/performance.json") or path == "data/signals/performance.json":
                continue
            parts = path.split("/")
            if len(parts) < 6:
                continue
            try:
                day = datetime.strptime("/".join(parts[2:5]), "%Y/%m/%d").date()
            except ValueError:
                continue
            if day >= cutoff:
                paths.append(path)
        paths.sort(reverse=True)
        runs = []
        for path in paths[:limit]:
            day_archive = self._contents(path)
            if not isinstance(day_archive, dict) or not isinstance(day_archive.get("runs"), list):
                continue
            for run in day_archive["runs"]:
                if isinstance(run, dict):
                    run = dict(run)
                    run["archive_path"] = path
                    runs.append(run)
        runs.sort(key=lambda run: run.get("generated_at", ""), reverse=True)
        signals = [signal for run in runs for signal in (run.get("signals") or []) if isinstance(signal, dict)]
        return {
            "schema_version": "1.0",
            "data_status": "available",
            "storage_mode": "private_github_versioned_archive",
            "durable": True,
            "repository": self.repository,
            "branch": self.branch,
            "days": days,
            "runs": runs,
            "signals": sorted(signals, key=lambda signal: signal.get("generated_at", ""), reverse=True),
            "run_count": len(runs),
            "signal_count": len(signals),
            "source": "GitHub private repository branch",
        }

    def performance(self):
        payload = self._contents("data/signals/performance.json")
        if not isinstance(payload, dict):
            return {
                "schema_version": "1.0",
                "data_status": "not_yet_generated",
                "storage_mode": "private_github_versioned_archive",
                "durable": True,
                "total_records": 0,
                "outcome_counts": {},
                "win_rate_pct": None,
                "average_r_multiple": None,
            }
        return payload

    def health(self):
        return {
            "archive_configured": self.token is not None,
            "storage_mode": "private_github_versioned_archive" if self.token else "ephemeral_local_fallback",
            "durable": self.token is not None,
            "repository": self.repository,
            "branch": self.branch,
            "warning": None if self.token else "Configure a read-only GITHUB_ARCHIVE_TOKEN in Render to read the durable signals/archive branch; local SQLite is ephemeral.",
        }
