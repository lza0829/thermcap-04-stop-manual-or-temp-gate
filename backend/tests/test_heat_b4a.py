"""升温4甲：跨阈升温夹具，另一个入口、另一个口袋。灰签不得装进本袋。"""
from __future__ import annotations

import pytest


def test_heat_b4a_uses_load_entry_and_own_bag(client):
    r = client.post("/api/负载/升温4甲", json={})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["袋"] == "升温4甲"
    assert d["甲"] == "升温4"
    assert d["口径"] == "温规自动升档"
    assert d["档位"] == "停写"

    bag = client.get("/api/升温4甲").json()
    assert bag["袋"] == "升温4甲"
    assert bag["册"]
    row = bag["册"][0]
    assert row["source"] == "温到"
    assert row["pre_max"] < row["stop_c"]
    assert row["post_tier"] == "停写"
    assert row["manual"] == "未见"

    # 本袋（未达阈进停写）不得收录升温4甲
    assert client.get("/api/停阈册").json()["册"] == []
    close = client.get("/api/停写收束").json()
    assert close["灰签"] == "有"  # 灰签在，但它属于升温4甲，不进本袋
    assert close["人工旁证"] == "未见"
    # 灰签必须带袋标
    hb = client.get("/api/升温4甲").json()
    assert hb["灰签"] == "有"
    assert hb["册"][-1]["source"] == "温到"
