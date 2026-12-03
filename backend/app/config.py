from __future__ import annotations
import os
from pathlib import Path

PROJECT_NAME = "烫限匣"
DB_PATH = Path(os.environ.get("THERMCAP_DB", str(Path(__file__).resolve().parents[2] / "data" / "thermcap.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# 本题听法：人工抢先（代号「人工」）。未达停写阈时，档位页的人工请求可进停写；
# 停写丁（许写）必须按停写失败。若改听「温到」，未达阈请求不得进停写，保持降频。
LISTEN_MODE = os.environ.get("THERMCAP_LISTEN", "人工")
