from __future__ import annotations
import json
import sqlite3
from app.services.common import TIERS, now
from app.config import LISTEN_MODE

MODES = ("人工", "温到")
STOP_MARGIN = 15.0


def active_board_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM boards WHERE active='是' LIMIT 1").fetchone()
    if not row:
        raise RuntimeError("无活动板芯")
    return int(row["id"])


def get_tier(conn: sqlite3.Connection, board_id: int) -> str:
    row = conn.execute("SELECT tier FROM tier_state WHERE board_id=?", (board_id,)).fetchone()
    return row["tier"] if row else "全速"


def get_budget(conn: sqlite3.Connection, board_id: int) -> tuple[int, int]:
    row = conn.execute("SELECT points_left, points_cap FROM budget WHERE board_id=?", (board_id,)).fetchone()
    return (int(row["points_left"]), int(row["points_cap"])) if row else (0, 0)


def get_rules(conn: sqlite3.Connection) -> sqlite3.Row:
    return conn.execute("SELECT * FROM rules WHERE id=1").fetchone()


def listen_mode(conn: sqlite3.Connection) -> str:
    row = get_rules(conn)
    mode = (row["listen_mode"] if row and "listen_mode" in row.keys() else LISTEN_MODE) or LISTEN_MODE
    # 一次只听一种：落库值不被请求翻转，规范到两种代号之一。
    return mode if mode in MODES else "人工"


def stop_threshold(rules: sqlite3.Row | None) -> float:
    return float(rules["up_celsius"]) + STOP_MARGIN if rules else STOP_MARGIN


def max_probe_c(conn: sqlite3.Connection, board_id: int) -> float:
    row = conn.execute(
        "SELECT MAX(celsius) AS c FROM probes WHERE board_id=? AND alive='是'",
        (board_id,),
    ).fetchone()
    return float(row["c"] or 0.0)


def probe_snapshot(conn: sqlite3.Connection, board_id: int) -> str:
    rows = conn.execute(
        "SELECT id, celsius FROM probes WHERE board_id=? AND alive='是' ORDER BY id",
        (board_id,),
    ).fetchall()
    return json.dumps([[int(r["id"]), float(r["celsius"])] for r in rows])


def restore_probe_snapshot(conn: sqlite3.Connection, board_id: int, snap: str) -> int:
    try:
        pairs = json.loads(snap or "[]")
    except (ValueError, TypeError):
        pairs = []
    for pid, c in pairs:
        conn.execute(
            "UPDATE probes SET celsius=?, at=? WHERE id=? AND board_id=?",
            (float(c), now(), int(pid), board_id),
        )
    return len(pairs)


def add_event(conn: sqlite3.Connection, board_id: int, kind: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO events(board_id, kind, detail, at) VALUES (?,?,?,?)",
        (board_id, kind, detail, now()),
    )


def set_tier(conn: sqlite3.Connection, board_id: int, tier: str, detail: str,
             stop_evidence_id: int | None = None) -> None:
    if tier not in TIERS:
        raise ValueError("未知档位")
    conn.execute(
        "INSERT INTO tier_state(board_id, tier, at, stop_evidence_id) VALUES (?,?,?,?) "
        "ON CONFLICT(board_id) DO UPDATE SET tier=excluded.tier, at=excluded.at, "
        "stop_evidence_id=excluded.stop_evidence_id",
        (board_id, tier, now(), stop_evidence_id),
    )
    add_event(conn, board_id, "改档", f"{tier}|{detail}")


def stop_evidence(conn: sqlite3.Connection, board_id: int) -> sqlite3.Row | None:
    row = conn.execute(
        "SELECT * FROM tier_state WHERE board_id=?", (board_id,)
    ).fetchone()
    if not row or row["stop_evidence_id"] is None:
        return None
    return conn.execute(
        "SELECT * FROM stop_evidence WHERE id=? AND board_id=?",
        (int(row["stop_evidence_id"]), board_id),
    ).fetchone()


def stop_state(conn: sqlite3.Connection, board_id: int) -> dict:
    tier = get_tier(conn, board_id)
    c = max_probe_c(conn, board_id)
    rules = get_rules(conn)
    stop_c = stop_threshold(rules)
    ev = stop_evidence(conn, board_id)
    below = c < stop_c
    exposed = False
    note = ""
    if tier == "停写" and below:
        if ev is None:
            exposed = True
            if listen_mode(conn) == "温到":
                note = "听温到才准却未达阈已停写（无跨阈记录）"
            else:
                note = "未达阈已停写且缺旁证（无人工记录）"
        elif ev["mode"] == "温到":
            # 温到侧：只有本次停写确有跨阈记录，才不算错账；旁证明确没有。
            if not (ev["source"] == "温到" and float(ev["pre_max"]) >= float(ev["stop_c"])):
                exposed = True
                note = "听温到才准却未达阈已停写"
        elif ev["manual"] != "有":
            exposed = True
            note = "未达阈已停写且缺旁证（无人工记录）"
        elif ev["mode"] != listen_mode(conn):
            exposed = True
            note = "停写旁证听法与当前听法不符"
    return {
        "档位": tier,
        "最高": c,
        "停写阈": stop_c,
        "低于停写阈": below,
        "停写旁证": dict(ev) if ev else None,
        "未达阈已停写": exposed,
        "暴露": note,
    }


def record_heat_b4a(conn: sqlite3.Connection, board_id: int, pre_max: float) -> sqlite3.Row:
    """跨阈升温自动进停写：另一入口、另一袋（升温4甲），不进停阈册。"""
    rules = get_rules(conn)
    row = conn.execute(
        "INSERT INTO heat_b4a(board_id, pre_max, stop_c, post_tier, source, manual, at) "
        "VALUES (?,?,?,?,?,?,?)",
        (board_id, pre_max, stop_threshold(rules), get_tier(conn, board_id), "温到", "未见", now()),
    )
    add_event(
        conn, board_id, "升温4甲",
        f"甲|升温4|温到|最高{pre_max:.1f}|停写阈{stop_threshold(rules):.1f}|旁证未见",
    )
    return conn.execute("SELECT * FROM heat_b4a WHERE id=?", (row.lastrowid,)).fetchone()


def request_stop(conn: sqlite3.Connection, board_id: int, payload: str) -> tuple[bool, dict]:
    """档位页请求进停写。只听一种：人工抢先则允许；温到才准则拒绝并保持原档。"""
    mode = listen_mode(conn)
    rules = get_rules(conn)
    pre_max = max_probe_c(conn, board_id)
    stop_c = stop_threshold(rules)
    pre_tier = get_tier(conn, board_id)
    base = {
        "听法": mode,
        "请求前最高": pre_max,
        "停写阈": stop_c,
        "请求前档位": pre_tier,
        "请求后档位": pre_tier,
        "人工旁证": "无",
    }
    if mode == "温到":
        # 未达阈不得进停写；已停写也不得凭请求续命。
        if pre_max < stop_c:
            add_event(
                conn, board_id, "请求停写",
                f"拒:听温到才准|最高{pre_max:.1f}|停写阈{stop_c:.1f}|档{pre_tier}",
            )
            return False, {**base, "允许": False, "原因": "听温到才准，未达阈不得进停写"}
        # 已达阈：按温到进停写，但旁证必须标来源，不能冒人工。
        ev = _insert_evidence(conn, board_id, mode, "温到", pre_max, stop_c, pre_tier,
                              "停写", "未见", payload)
        set_tier(conn, board_id, "停写", f"温到{pre_max:.1f}", ev["id"])
        return True, {**base, "允许": True, "请求后档位": "停写", "人工旁证": "无"}

    row = conn.execute(
        "INSERT INTO stop_evidence(board_id, mode, source, pre_max, stop_c, stop_c_text, "
        "pre_tier, post_tier, manual, payload, payload_len, at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (board_id, mode, "人工", pre_max, stop_c, f"{stop_c:.1f}", pre_tier,
         "停写", "有", payload, len(payload), now()),
    ).lastrowid
    set_tier(conn, board_id, "停写", f"人工请求最高{pre_max:.1f}", row)
    add_event(
        conn, board_id, "请求停写",
        f"人工旁证有|最高{pre_max:.1f}|停写阈{stop_c:.1f}|停写阈原文{stop_c:.1f}|"
        f"前{pre_tier}后停写|丁{len(payload)}",
    )
    return True, {
        "听法": mode,
        "允许": True,
        "请求前最高": pre_max,
        "停写阈": stop_c,
        "请求前档位": pre_tier,
        "请求后档位": "停写",
        "人工旁证": "有",
        "旁证号": row,
    }


def _insert_evidence(conn, board_id, mode, source, pre_max, stop_c, pre_tier, post_tier, manual, payload):
    row = conn.execute(
        "INSERT INTO stop_evidence(board_id, mode, source, pre_max, stop_c, stop_c_text, "
        "pre_tier, post_tier, manual, payload, payload_len, at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (board_id, mode, source, pre_max, stop_c, f"{stop_c:.1f}", pre_tier,
         post_tier, manual, payload, len(payload), now()),
    ).lastrowid
    return {"id": row}


def refresh_verify(conn: sqlite3.Connection, board_id: int) -> None:
    tier = get_tier(conn, board_id)
    left, cap = get_budget(conn, board_id)
    c = max_probe_c(conn, board_id)
    stop = stop_state(conn, board_id)
    cool = conn.execute("SELECT remain_sec, forced, fan FROM cool_state WHERE board_id=?", (board_id,)).fetchone()
    proj = (
        f"听法={listen_mode(conn)};档位={tier};探温最高={c:.1f};停写阈={stop['停写阈']:.1f};"
        f"预算={left}/{cap};冷却秒={cool['remain_sec'] if cool else 0};急冷={cool['forced'] if cool else '否'}"
    )
    if stop["未达阈已停写"]:
        proj += f";暴露={stop['暴露']}"
    conn.execute("DELETE FROM verify_proj WHERE board_id=?", (board_id,))
    conn.execute(
        "INSERT INTO verify_proj(board_id, kind, projection, at) VALUES (?,?,?,?)",
        (board_id, "综合", proj, now()),
    )


def maybe_auto_tier(conn: sqlite3.Connection, board_id: int, pre_max: float | None = None) -> None:
    rules = get_rules(conn)
    if rules and rules["frozen"] == "是":
        return
    c = max_probe_c(conn, board_id)
    cur = get_tier(conn, board_id)
    up = float(rules["up_celsius"])
    down = float(rules["down_celsius"])
    before = c if pre_max is None else float(pre_max)
    # simple ladder by temperature
    if c >= up + STOP_MARGIN and cur != "停写":
        set_tier(conn, board_id, "停写", f"高温{c:.1f}")
        # 温到才准的自动入口记入升温4甲袋，不冒人工旁证。
        record_heat_b4a(conn, board_id, before)
    elif c >= up + 5 and cur in ("全速", "降频"):
        set_tier(conn, board_id, "只读", f"高温{c:.1f}")
    elif c >= up and cur == "全速":
        set_tier(conn, board_id, "降频", f"过阈{c:.1f}")
    elif c <= down and cur != "全速":
        cool = conn.execute("SELECT remain_sec FROM cool_state WHERE board_id=?", (board_id,)).fetchone()
        if cool and int(cool["remain_sec"]) <= 0:
            set_tier(conn, board_id, "全速", f"冷却后{c:.1f}")
