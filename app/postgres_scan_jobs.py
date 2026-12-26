"""PostgreSQL implementation of the scan-job store contract.

The SQLite implementation remains the local default. This module is loaded only
when SCAN_JOB_STORAGE=postgres is explicitly selected.
"""
from __future__ import annotations

import os
import re
import threading
from urllib.parse import urlparse

from app.scan_jobs import (
    ActiveScanExists,
    MAX_RETAINED_SCAN_JOBS,
    ScanJobStore,
    _json_bytes,
    _restore_futures_checkpoint,
    _public if False else utc_now,
)
