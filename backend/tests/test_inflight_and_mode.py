"""半截改档失败回退；听法不因请求翻转。"""
from __future__ import annotations

import pytest


def _tier(client) -> str:
    return client.get("/api/档位").json()["档位"]


def _max(client) -> float:
    return client.get("/api/探温").json()["最高"]


def _db_tier(board_id: int) -> str:
    from app.db import db

    with db() as conn:
        row = conn.execute("SELECT tier FROM tier_state WHERE board_id=?", (board_id,)).fetchone()
        return row["tier"] if row else ""


def test_half_inflight_failed_rolls_tier_and_probe_back(client):
    # 起档降频，开半烫，随后进停写并急冷改变探温，失败收口须档名与探温同回。
    assert _tier(client) == "降频"
    assert _max(client) == pytest.approx(74.5)
    started = client.post("/api/半烫/开始", json={"payload": "半4"}).json()
    assert started["tier_at_start"] == "降频"
    assert started["state"] == "在途"

    client.post("/api/档位/请求停写", json={"payload": "丁"})
    assert _tier(client) == "停写"
    client.post("/api/急冷", json={})
    cooled = _max(client)
    assert cooled < 74.5

    fin = client.post("/api/半烫/收口", json={"id": started["id"], "success": False}).json()
    assert fin["状态"] == "回退"
    # 档名同回降频，探温回到起档快照
    assert _tier(client) == "降频"
    assert _max(client) == pytest.approx(74.5)
    # 预算不因失败收口而扣
    assert client.get("/api/预算").json()["旁格"][-1]["deducted"] == 0


def test_half_inflight_success_under_stop_fails_and_keeps_budget(client):
    client.post("/api/档位/请求停写", json={"payload": "丁"})
    started = client.post("/api/半烫/开始", json={"payload": "半丁"}).json()
    assert started["tier_at_start"] == "停写"
    before = client.get("/api/预算").json()["余量"]
    fin = client.post("/api/半烫/收口", json={"id": started["id"], "success": True}).json()
    assert fin["状态"] == "失败收口"
    assert client.get("/api/预算").json()["余量"] == before


def test_listening_mode_温到_rejects_below_threshold_request(client):
    from app.db import db

    with db() as conn:
        conn.execute("UPDATE rules SET listen_mode='温到' WHERE id=1")
    assert client.get("/api/听法").json()["代号"] == "温到"
    assert _tier(client) == "降频"
    r = client.post("/api/档位/请求停写", json={"payload": "丁"}).json()
    assert r["听法"] == "温到"
    assert r["允许"] is False
    # 听温到才准：档名不得停写，保持降频
    assert _tier(client) == "降频"
    # 许写按降频口径（非停写失败）
    w = client.post("/api/许写", json={"payload": "丁"}).json()
    assert w["档位"] == "降频"
    assert w["结果"].startswith("成功")
    # 烫迹无人工进停写可核
    close = client.get("/api/停写收束").json()
    assert close["人工旁证"] == "未见"


def test_listening_mode_温到_threshold_reached_by_temp_goes_to_own_bag(client):
    from app.db import db

    with db() as conn:
        conn.execute("UPDATE rules SET listen_mode='温到' WHERE id=1")
    client.post("/api/负载/升温4甲", json={})
    assert _tier(client) == "停写"
    # 升温4甲自动入口只进自己的袋，不得写进停阈册（本袋）
    assert client.get("/api/停阈册").json()["册"] == []
    assert client.get("/api/升温4甲").json()["册"][0]["source"] == "温到"
    assert client.get("/api/升温4甲").json()["册"][0]["manual"] == "未见"
    # 听温到侧：跨阈停写旁证明确没有人工
    assert client.get("/api/停写收束").json()["人工旁证"] == "未见"

