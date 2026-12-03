"""收口口径与旧库暴露的边界。"""
from __future__ import annotations

import pytest


def _tier(client) -> str:
    return client.get("/api/档位").json()["档位"]


def test_manual_stop_goes_through_evidence_not_silent(client):
    r = client.post("/api/档位/手动", json={"tier": "停写"}).json()
    assert r["允许"] is True
    assert r["人工旁证"] == "有"
    assert _tier(client) == "停写"
    # 不暴露：人工旁证在
    assert client.get("/api/停阈册").json()["未达阈已停写"] is False


def test_four_cells_keep_request_window_after_temp_changes(client):
    client.post("/api/档位/请求停写", json={"payload": "丁"})
    # 回温后四格仍记请求时的最高温，而非当前温度
    from app.db import db

    with db() as conn:
        conn.execute("UPDATE probes SET celsius=celsius-10 WHERE board_id=1 AND alive='是'")
    close = client.get("/api/停写收束").json()
    assert close["四格"]["请求前最高"] == pytest.approx(74.5)
    assert close["四格"]["停写阈"] == pytest.approx(85.0)
    assert close["四格"]["请求后档名"] == "停写"
    assert close["四格"]["人工旁证"] == "有"
    book = client.get("/api/停阈册").json()["册"][0]
    assert book["pre_max"] == pytest.approx(74.5)


def test_listen_windao_valid_cross_record_not_exposed(client):
    """听温到侧：确曾跨阈进停写，之后回温低于阈，不算错账。"""
    from app.db import db

    with db() as conn:
        conn.execute("UPDATE rules SET listen_mode='温到' WHERE id=1")
    client.post("/api/负载/升温4甲", json={})
    assert _tier(client) == "停写"
    assert client.get("/api/烫核").json()["未达阈已停写"] is False
    # 仓里有记录，但停阈册（本袋）仍为空
    assert client.get("/api/停阈册").json()["册"] == []


def test_listen_windao_stale_stop_without_cross_record_is_exposed(client):
    """听温到侧：未达阈停写且无跨阈记录 → 暴露。"""
    from app.db import db

    with db() as conn:
        conn.execute("UPDATE rules SET listen_mode='温到' WHERE id=1")
        conn.execute("UPDATE tier_state SET tier='停写', stop_evidence_id=NULL WHERE board_id=1")
    v = client.get("/api/烫核").json()
    assert v["未达阈已停写"] is True
    assert "温到" in v["暴露"]
