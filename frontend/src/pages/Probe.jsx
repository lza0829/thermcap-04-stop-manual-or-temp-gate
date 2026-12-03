import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Probe() {
  const [data, setData] = useState(null);
  const [tier, setTier] = useState(null);
  const [mode, setMode] = useState("");
  const [err, setErr] = useState("");
  const load = () =>
    Promise.all([api("/探温"), api("/档位"), api("/听法"), api("/烫核")])
      .then(([p, t, m, v]) => {
        setData(p);
        setTier(t.档位);
        setMode(m.代号);
        setStop(v);
      })
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const [stop, setStop] = useState(null);
  const max = data?.最高 ?? 0;
  const pct = Math.max(0, Math.min(100, ((max - 20) / 80) * 100));
  const below = stop ? max < stop.停写阈 : null;
  return (
    <div>
      <h1>探温</h1>
      <p className="lead">看各探头当前温度。过阈要不要改档，是后面档位页的事。封面听法：<b>{mode || "-"}</b>。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card">
          <h2>最高℃</h2>
          <div className="metric">{max?.toFixed?.(1) ?? "-"}</div>
          <div className="bar" style={{ marginTop: 10 }}><i style={{ width: `${pct}%` }} /></div>
          <div className="muted" style={{ marginTop: 8 }}>板芯 {data?.板芯 ?? "-"}</div>
        </div>
        {stop && (
          <div className="card">
            <h2>温规 · 同屏</h2>
            <div className="metric">{stop.停写阈?.toFixed?.(1)}</div>
            <div className="muted">停写阈 · 当前档名 {tier || "-"} · 未达阈 {below ? "是" : "否"}</div>
            {stop.未达阈已停写 && <div className="bad">暴露：{stop.暴露}</div>}
          </div>
        )}
        {(data?.探头 || []).map((p) => (
          <div className="card" key={p.id}>
            <h2>{p.name}</h2>
            <div className="metric">{Number(p.celsius).toFixed(1)}</div>
            <div className="muted">存活 {p.alive} · {p.at}</div>
          </div>
        ))}
      </div>
      <div className="row"><button onClick={load}>刷新</button></div>
    </div>
  );
}
