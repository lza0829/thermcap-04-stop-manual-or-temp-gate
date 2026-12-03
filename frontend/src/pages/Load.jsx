import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Load() {
  const [data, setData] = useState(null);
  const [bag, setBag] = useState(null);
  const [delta, setDelta] = useState(8);
  const [err, setErr] = useState("");
  const load = () =>
    Promise.all([api("/负载"), api("/升温4甲")])
      .then(([d, b]) => { setData(d); setBag(b); })
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const run = async (path) => {
    setErr("");
    try {
      await api(path, { method: "POST", body: JSON.stringify({ delta_c: Number(delta) }) });
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const heatB4A = async () => {
    setErr("");
    try {
      await api("/负载/升温4甲", { method: "POST", body: JSON.stringify({}) });
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  return (
    <div>
      <h1>负载</h1>
      <p className="lead">加压抬温，卸压降温。抬温后温规可能推动档位。升温4甲是跨阈升温的另一入口、另一袋。</p>
      {err && <div className="err">{err}</div>}
      <div className="row">
        <input type="number" value={delta} onChange={(e) => setDelta(e.target.value)} />
        <button className="primary" onClick={() => run("/负载/加压")}>加压</button>
        <button onClick={() => run("/负载/卸压")}>卸压</button>
        <button onClick={heatB4A}>升温4甲（跨阈）</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <h2>加压记录</h2>
        <table>
          <thead><tr><th>动作</th><th>Δ℃</th><th>结果</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.记录 || []).map((r) => (
              <tr key={r.id}><td>{r.action}</td><td>{r.delta_c}</td><td>{r.result}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {bag && (
        <div className="card" style={{ marginTop: 12 }}>
          <h2>升温4甲袋 · 灰签 {bag.灰签}</h2>
          <div className="muted">甲=升温4 · 口径=温规自动升档 · 旁证 {bag.册?.[0]?.manual ?? "—"}</div>
          <table>
            <thead><tr><th>请求前最高</th><th>停写阈</th><th>后档</th><th>来源</th><th>人工</th></tr></thead>
            <tbody>
              {(bag.册 || []).map((r) => (
                <tr key={r.id}>
                  <td>{Number(r.pre_max).toFixed(1)}</td>
                  <td>{Number(r.stop_c).toFixed(1)}</td>
                  <td>{r.post_tier}</td>
                  <td>{r.source}</td>
                  <td>{r.manual}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
