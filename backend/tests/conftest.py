from __future__ import annotations

import os
import tempfile
from pathlib import Path

# The app reads THERMCAP_DB at import time; set it before app is imported.
_TMP = Path(tempfile.mkdtemp(prefix="thermcap-tests-"))
os.environ["THERMCAP_DB"] = str(_TMP / "thermcap.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

_TABLES = [
    "boards",
    "probes",
    "tier_state",
    "budget",
    "cool_state",
    "rules",
    "write_log",
    "load_log",
    "inflight",
    "events",
    "verify_proj",
    "store_kv",
    "stop_evidence",
    "heat_b4a",
    "budget_audit",
]


def _reset() -> None:
    from app.db import db
    from app.seed import seed_if_empty

    with db() as conn:
        for table in _TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    seed_if_empty()


@pytest.fixture()
def client():
    _reset()
    from app.main import app

    with TestClient(app) as c:
        yield c
