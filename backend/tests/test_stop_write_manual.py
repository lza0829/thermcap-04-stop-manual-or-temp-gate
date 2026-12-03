"""本题：听人工抢先（代号「人工」）。未达停写阈时由人工请求进入停写。

红线：最高温低于停写阈已停写，且无人工旁证。
"""
from __future__ import annotations

import pytest


STOP = 85.0  # 温规 up=70 + 15
MAX0 = 74.5  # 种子结温


def _db_tier(board_id: int) -> str:
    from app.db import db

    with db() as conn:
        row = conn.execute("SELECT tier FROM tier_state WHERE board_id=?", (board_id,)).fetchone()
        return row["tier"] if row else ""


def test_request_control_exists(client):
    """缺档位改档控件对拍先红：请求进停写的路径必须存在。"""
    r = client.post("/api/档位/请求停写", json={"payload": "丁"})
    assert r.status_code == 200, r.text


def test_below_threshold_request_enters_stop_and_ding_write_fails(client):
    # 确认最高温低于停写阈
    probe = client.get("/api/探温").json()
    rules = client.get("/api/温规").json()["温规"]
    assert probe["最高"] == pytest.approx(MAX0)
    assert probe["最高"] < STOP
    assert rules["up_celsius"] == pytest.approx(70.0)

    # 请求进停写：请求前最高、停写阈、前后档名、人工旁证必须同一响应（同窗）
    before_budget = client.get("/api/预算").json()
    r = client.post("/api/档位/请求停写", json={"payload": "丁"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["听法"] == "人工"
    assert d["允许"] is True
    assert d["请求前最高"] == pytest.approx(MAX0)
    assert d["停写阈"] == pytest.approx(STOP)
    assert d["请求前档位"] == "降频"
    assert d["请求后档位"] == "停写"
    assert d["人工旁证"] == "有"

    # 档名
    assert client.get("/api/档位").json()["档位"] == "停写"
    assert _db_tier(1) == "停写"

    # 进档后再许写停写丁：人工侧必须失败，且预算不因失败写而扣
    w = client.post("/api/许写", json={"payload": "丁"}).json()
    assert w["结果"].startswith("失败")
    assert "停写" in w["结果"]
    assert w["预算余"] == before_budget["余量"]
    assert client.get("/api/预算").json()["余量"] == before_budget["余量"]

    # 预算旁格：失败不扣点必须可核
    budget = client.get("/api/预算").json()
    last = budget["旁格"][0]
    assert last["deducted"] == 0
    assert last["budget_before"] == before_budget["余量"]
    assert last["budget_after"] == before_budget["余量"]
    assert "停写" in last["result"]

    # 停阈册4独占：四格与拓印同窗
    book = client.get("/api/停阈册").json()
    assert book["听法"] == "人工"
    assert len(book["册"]) >= 1
    row = book["册"][0]
    assert row["source"] != "温到"
    assert row["pre_max"] == pytest.approx(MAX0)
    assert row["stop_c"] == pytest.approx(STOP)
    assert row["stop_c_text"] == "85.0"        # 停写阈数字原文
    assert row["pre_tier"] == "降频"           # 请求前档名拓印
    assert row["post_tier"] == "停写"          # 请求后档名拓印
    assert row["manual"] == "有"
    assert row["payload_len"] == 1             # 丁字数
    assert row["四格"] == {
        "请求前最高": pytest.approx(MAX0),
        "停写阈": pytest.approx(STOP),
        "请求后档名": "停写",
        "人工旁证": "有",
    }
    assert book["未达阈已停写"] is False

    # 停写收束：人工旁证、升温4甲灰签、停写丁回执
    close = client.get("/api/停写收束").json()
    assert close["人工旁证"] == "有"
    assert close["灰签"] == "无"
    assert close["停写丁"].startswith("失败")

    # 烫迹：人工进停写可核
    trail = client.get("/api/烫迹").json()["事件"]
    kinds = [e["kind"] for e in trail]
    assert "请求停写" in kinds
    detail = next(e["detail"] for e in trail if e["kind"] == "请求停写")
    assert "人工旁证有" in detail
    assert "74.5" in detail and "85.0" in detail


def test_two_requests_do_not_flip_listening(client):
    assert client.get("/api/听法").json()["代号"] == "人工"
    client.post("/api/档位/请求停写", json={"payload": "第一笔"})
    client.post("/api/档位/请求停写", json={"payload": "第二笔"})
    assert client.get("/api/听法").json()["代号"] == "人工"
    rows = client.get("/api/停阈册").json()["册"]
    assert {r["mode"] for r in rows} == {"人工"}
    assert len(rows) == 2


def test_restart_keeps_four_cells(client):
    client.post("/api/档位/请求停写", json={"payload": "丁"})
    client.post("/api/许写", json={"payload": "丁"})
    # 模拟进程拉起：新客户端读同一库
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c2:
        assert c2.get("/api/档位").json()["档位"] == "停写"
        assert c2.get("/api/探温").json()["最高"] == pytest.approx(MAX0)
        row = c2.get("/api/停阈册").json()["册"][0]
        assert row["pre_max"] == pytest.approx(MAX0)
        assert row["stop_c"] == pytest.approx(STOP)
        assert row["post_tier"] == "停写"
        assert row["manual"] == "有"


def test_secondary_board_not_dragged(client):
    assert _db_tier(2) == "全速"
    client.post("/api/档位/请求停写", json={"payload": "丁"})
    assert _db_tier(1) == "停写"
    assert _db_tier(2) == "全速"
    client.post("/api/板芯/切换", json={"board_id": 2})
    assert client.get("/api/档位").json()["档位"] == "全速"
    assert client.get("/api/停阈册").json()["册"] == []
    client.post("/api/板芯/切换", json={"board_id": 1})
    assert client.get("/api/档位").json()["档位"] == "停写"


def test_force_cool_and_cool_tick_cannot_fake_entering_stop(client):
    assert client.get("/api/停阈册").json()["册"] == []
    client.post("/api/急冷", json={})
    assert client.get("/api/档位").json()["档位"] != "停写"
    client.post("/api/冷却/滴答", json={"seconds": 99})
    assert client.get("/api/档位").json()["档位"] != "停写"
    assert client.get("/api/停阈册").json()["册"] == []
    assert client.get("/api/停写收束").json()["人工旁证"] == "未见"


def test_old_db_below_threshold_stop_exposed_as_missing_manual(client):
    # 旧库未达阈已停写，且无人工旁证
    from app.db import db

    with db() as conn:
        conn.execute("UPDATE tier_state SET tier='停写' WHERE board_id=1")
    v = client.get("/api/烫核").json()
    assert v["未达阈已停写"] is True
    assert "缺旁证" in v["暴露"]
    assert client.get("/api/停阈册").json()["未达阈已停写"] is True
