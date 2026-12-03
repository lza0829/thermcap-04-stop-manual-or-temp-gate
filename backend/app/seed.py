from __future__ import annotations
from app.db import db, init_schema
from app.services.common import now
from app.services.thermal import refresh_verify, stop_state, add_event
from app.config import LISTEN_MODE


def seed_if_empty() -> None:
    with db() as conn:
        init_schema(conn)
        n = conn.execute("SELECT COUNT(*) AS c FROM boards").fetchone()["c"]
        if not n:
            _seed(conn)
        # 旧库若未达阈已停写，启动第一屏按所听暴露（写烫迹一次，便于纸面复核）。
        for bid in (1, 2):
            state = stop_state(conn, bid)
            if state["未达阈已停写"]:
                seen = conn.execute(
                    "SELECT 1 FROM events WHERE board_id=? AND kind='启动暴露' AND detail=? LIMIT 1",
                    (bid, state["暴露"]),
                ).fetchone()
                if not seen:
                    add_event(conn, bid, "启动暴露", state["暴露"])


def _seed(conn) -> None:
    conn.execute("INSERT INTO boards(id, name, active) VALUES (1, '主芯', '是')")
    conn.execute("INSERT INTO boards(id, name, active) VALUES (2, '副芯', '否')")
    ts = now()
    conn.execute(
        "INSERT INTO probes(board_id, name, celsius, alive, at) VALUES (1, '壳温', 72.0, '是', ?)",
        (ts,),
    )
    conn.execute(
        "INSERT INTO probes(board_id, name, celsius, alive, at) VALUES (1, '结温', 74.5, '是', ?)",
        (ts,),
    )
    conn.execute(
        "INSERT INTO probes(board_id, name, celsius, alive, at) VALUES (2, '壳温', 41.0, '是', ?)",
        (ts,),
    )
    conn.execute("INSERT INTO tier_state(board_id, tier, at) VALUES (1, '降频', ?)", (ts,))
    conn.execute("INSERT INTO tier_state(board_id, tier, at) VALUES (2, '全速', ?)", (ts,))
    conn.execute("INSERT INTO budget(board_id, points_left, points_cap) VALUES (1, 40, 100)")
    conn.execute("INSERT INTO budget(board_id, points_left, points_cap) VALUES (2, 100, 100)")
    conn.execute(
        "INSERT INTO cool_state(board_id, remain_sec, forced, fan) VALUES (1, 12, '否', '怠速')"
    )
    conn.execute(
        "INSERT INTO cool_state(board_id, remain_sec, forced, fan) VALUES (2, 0, '否', '怠速')"
    )
    conn.execute(
        "INSERT INTO rules(id, up_celsius, down_celsius, cool_seconds, write_cost, frozen, listen_mode) "
        "VALUES (1, 70.0, 45.0, 20, 5, '否', ?)",
        (LISTEN_MODE,),
    )
    conn.execute(
        "INSERT INTO events(board_id, kind, detail, at) VALUES (1, '种子', '主芯降频待命', ?)",
        (ts,),
    )
    conn.execute(
        "INSERT INTO store_kv(board_id, key, value) VALUES (1, '样本', '甲')"
    )
    refresh_verify(conn, 1)
    refresh_verify(conn, 2)
