import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Budget() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/预算").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const reset = async () => {
    setErr("");
    try {
      await api("/预算/重置", { method: "POST", body: "{}" });
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const left = data?.余量 ?? 0;
  const cap = data?.上限 ?? 1;
  const pct = Math.max(0, Math.min(100, (left / cap) * 100));
  return (
    <div>
      <h1>预算</h1>
      <p className="lead">热预算点数。档位允许写但点数不够时，许写仍应失败。</p>
      {err && <div className="err">{err}</div>}
      <div className="card">
        <h2>余量 / 上限</h2>
        <div className="metric">{left} / {cap}</div>
        <div className="bar" style={{ marginTop: 10 }}><i style={{ width: `${pct}%` }} /></div>
      </div>
      <div className="row">
        <button className="primary" onClick={reset}>重置预算</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <h2>预算旁格 · 失败写不扣点</h2>
        <table>
          <thead><tr><th>结果</th><th>载荷</th><th>实扣</th><th>扣前</th><th>扣后</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.旁格 || []).map((r) => (
              <tr key={r.id}><td>{r.result}</td><td>{r.payload}</td><td>{r.deducted}</td><td>{r.budget_before}</td><td>{r.budget_after}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
