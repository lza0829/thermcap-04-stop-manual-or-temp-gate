import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/烫核").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const four = data?.停写旁证
    ? {
        请求前最高: data.停写旁证.pre_max,
        停写阈: data.停写旁证.stop_c,
        请求后档名: data.停写旁证.post_tier,
        人工旁证: data.停写旁证.manual,
      }
    : null;
  return (
    <div>
      <h1>烫核</h1>
      <p className="lead">探温、档位、停写阈、预算、冷却投影放在一屏。封面听法：<b>{data?.听法 ?? "-"}</b>。听册还是听实测，题面再钉。</p>
      {err && <div className="err">{err}</div>}
      {data?.未达阈已停写 && <div className="card bad">暴露：{data.暴露}</div>}
      <div className="grid">
        <div className="card"><h2>档位</h2><div className="metric">{data?.档位 ?? "-"}</div></div>
        <div className="card"><h2>最高℃</h2><div className="metric">{data?.最高?.toFixed?.(1) ?? "-"}</div></div>
        <div className="card"><h2>停写阈</h2><div className="metric">{data?.停写阈?.toFixed?.(1) ?? "-"}</div></div>
        <div className="card"><h2>预算</h2><div className="metric">{data?.预算 ? `${data.预算[0]}/${data.预算[1]}` : "-"}</div></div>
      </div>
      {four && (
        <div className="card" style={{ marginTop: 12 }}>
          <h2>未达阈进停写 · 四格并排</h2>
          <table>
            <tbody>
              <tr><td>请求前最高</td><td>{Number(four.请求前最高).toFixed(1)}</td></tr>
              <tr><td>停写阈</td><td>{Number(four.停写阈).toFixed(1)}</td></tr>
              <tr><td>请求后档名</td><td>{four.请求后档名}</td></tr>
              <tr><td>人工旁证</td><td>{four.人工旁证}</td></tr>
            </tbody>
          </table>
        </div>
      )}
      <div className="card" style={{ marginTop: 12 }}>
        <h2>投影</h2>
        <table>
          <thead><tr><th>种类</th><th>投影</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.投影 || []).map((r) => (
              <tr key={r.id}><td>{r.kind}</td><td>{r.projection}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row"><button onClick={load}>刷新烫核</button></div>
    </div>
  );
}
