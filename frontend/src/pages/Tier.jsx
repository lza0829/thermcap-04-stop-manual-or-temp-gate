import React, { useEffect, useState } from "react";
import { api } from "../api";

const TIERS = ["全速", "降频", "只读", "停写"];

export default function Tier() {
  const [tier, setTier] = useState("");
  const [max, setMax] = useState(null);
  const [stopC, setStopC] = useState(null);
  const [mode, setMode] = useState("");
  const [book, setBook] = useState(null);
  const [close, setClose] = useState(null);
  const [payload, setPayload] = useState("丁");
  const [last, setLast] = useState(null);
  const [err, setErr] = useState("");
  const load = () =>
    Promise.all([
      api("/档位"),
      api("/探温"),
      api("/温规"),
      api("/听法"),
      api("/停阈册"),
      api("/停写收束"),
    ])
      .then(([t, p, r, m, b, c]) => {
        setTier(t.档位);
        setMax(p.最高);
        setMode(m.代号);
        // 停写阈 = 升档阈 + 15，与后端同一口径
        setStopC(Number(r.温规.up_celsius) + 15);
        setBook(b);
        setClose(c);
      })
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);

  const setManual = async (t) => {
    setErr("");
    try {
      await api("/档位/手动", { method: "POST", body: JSON.stringify({ tier: t }) });
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };

  const requestStop = async () => {
    setErr("");
    try {
      const r = await api("/档位/请求停写", { method: "POST", body: JSON.stringify({ payload }) });
      setLast(r);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };

  const below = max != null && stopC != null && max < stopC;
  return (
    <div>
      <h1>档位</h1>
      <p className="lead">
        全速、降频、只读、停写。封面听法：<b>{mode || "-"}</b>。未达停写阈时请求进停写，成交与否只听一种。
      </p>
      {err && <div className="err">{err}</div>}

      <div className="grid">
        <div className="card"><h2>当前档位</h2><div className="metric">{tier || "-"}</div></div>
        <div className="card"><h2>最高温℃</h2><div className="metric">{max?.toFixed?.(1) ?? "-"}</div><div className="muted">停写阈 {stopC?.toFixed?.(1) ?? "-"}</div></div>
        <div className="card"><h2>未达停写阈</h2><div className="metric">{below ? "是" : "否"}</div><div className="muted">听法 {mode || "-"}</div></div>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>未达阈进停写 · 请求</h2>
        <div className="muted">
          请求前最高 {max?.toFixed?.(1) ?? "-"} · 停写阈 {stopC?.toFixed?.(1) ?? "-"} · 请求前档名 {tier || "-"}
        </div>
        <div className="row">
          <input value={payload} onChange={(e) => setPayload(e.target.value)} />
          <button className="primary" onClick={requestStop}>请求进停写</button>
        </div>
      </div>

      {last && (
        <div className="card" style={{ marginTop: 12 }}>
          <h2>请求回执 · 四格同窗</h2>
          <div className={last.允许 ? "ok" : "bad"}>
            {last.允许 ? "允许" : "拒绝"} · 听法 {last.听法}
          </div>
          <table>
            <tbody>
              <tr><td>请求前最高</td><td>{Number(last.请求前最高).toFixed(1)}</td></tr>
              <tr><td>停写阈</td><td>{Number(last.停写阈).toFixed(1)}</td></tr>
              <tr><td>请求后档名</td><td>{last.请求后档位}</td></tr>
              <tr><td>人工旁证</td><td>{last.人工旁证}</td></tr>
            </tbody>
          </table>
          {last.原因 && <div className="muted">{last.原因}</div>}
        </div>
      )}

      <div className="row" style={{ marginTop: 12 }}>
        {TIERS.map((t) => (
          <button key={t} className={t === tier ? "primary" : ""} onClick={() => setManual(t)}>{t}</button>
        ))}
        <button onClick={load}>刷新</button>
      </div>

      {book && (
        <div className="card" style={{ marginTop: 12 }}>
          <h2>停阈册4独占 · 册 {book.册?.length || 0}</h2>
          {book.未达阈已停写 && <div className="bad">暴露：{book.暴露}</div>}
          <table>
            <thead><tr><th>来源</th><th>请求前最高</th><th>停写阈</th><th>前档</th><th>后档</th><th>人工旁证</th><th>丁字数</th></tr></thead>
            <tbody>
              {(book.册 || []).map((r) => (
                <tr key={r.id}>
                  <td>{r.source}</td>
                  <td>{Number(r.pre_max).toFixed(1)}</td>
                  <td>{Number(r.stop_c).toFixed(1)} <span className="muted">({r.stop_c_text})</span></td>
                  <td>{r.pre_tier}</td>
                  <td>{r.post_tier}</td>
                  <td>{r.manual}</td>
                  <td>{r.payload_len}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {close && (
        <div className="card" style={{ marginTop: 12 }}>
          <h2>停写收束</h2>
          <table>
            <tbody>
              <tr><td>人工旁证</td><td>{close.人工旁证}</td></tr>
              <tr><td>灰签（升温4甲）</td><td>{close.灰签} {close.灰签袋}</td></tr>
              <tr><td>停写丁回执</td><td>{close.停写丁}</td></tr>
              <tr><td>请求前最高</td><td>{Number(close.四格?.请求前最高 ?? 0).toFixed(1)}</td></tr>
              <tr><td>停写阈</td><td>{Number(close.四格?.停写阈 ?? 0).toFixed(1)}</td></tr>
              <tr><td>请求后档名</td><td>{close.四格?.请求后档名}</td></tr>
              <tr><td>人工旁证（四格）</td><td>{close.四格?.人工旁证}</td></tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
