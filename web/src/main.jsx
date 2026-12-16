import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import "./style.css";

async function request(path, options) {
  const response = await fetch(path, options);
  const isJson = response.headers.get("Content-Type")?.includes("application/json");
  const value = isJson ? await response.json() : await response.text();
  if (!response.ok) throw new Error(value.error ?? value);
  return value;
}

function App() {
  const [config, setConfig] = useState(null);
  const [inputs, setInputs] = useState({});
  const [history, setHistory] = useState([]);
  const [status, setStatus] = useState("");
  const [pending, setPending] = useState(false);
  const loadRows = async () => setHistory(await request("/api/records"));
  useEffect(() => {
    Promise.all([request("/api/config"), request("/api/records")]).then(([meta, rows]) => {
      document.title = meta.title;
      setConfig(meta);
      setInputs(Object.fromEntries(meta.fields.map((f) => [f.name, f.default ?? f.options?.[0] ?? ""])));
      setHistory(rows);
    }).catch((error) => setStatus(error.message));
  }, []);
  async function submit(event) {
    event.preventDefault();
    setPending(true);
    try {
      const payload = Object.fromEntries(config.fields.map((f) => [f.name, f.kind === "number" ? Number(inputs[f.name]) : inputs[f.name]]));
      const reply = await request("/api/records", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
      setStatus(reply.outcome + ": " + reply.explanation);
      await loadRows();
    } catch (error) {
      setStatus(error.message);
    } finally {
      setPending(false);
    }
  }
  return <main>
    <header><p className="eyebrow">OPERATIONS LAB • SYNTHETIC INPUTS</p><h1>{config?.title ?? "Loading desk"}</h1><p>{config?.intro}</p></header>
    <section><h2>Record a decision</h2>{config && <form onSubmit={submit}>
      <div id="fields">{config.fields.map((f) => {
        const edit = (e) => {const next = e.currentTarget.value; setInputs((v) => ({...v,[f.name]:next}));};
        return <label key={f.name}>{f.label}{f.options
          ? <select value={inputs[f.name]} onChange={edit}>{f.options.map((o) => <option key={o} value={o}>{o}</option>)}</select>
          : <input required type={f.kind ?? "text"} maxLength={128} step={f.kind === "number" ? 1 : undefined} value={inputs[f.name]} onChange={edit}/>}</label>;
      })}</div>
      <button disabled={pending} type="submit">{pending ? "Saving…" : "Evaluate and save"}</button>
    </form>}<p aria-live="polite" role="status">{status}</p></section>
    <section><h2>Latest decisions</h2>{history.length === 0 ? <p>No records yet.</p> :
      <ol>{history.map((r) => <li key={r.id}><strong>#{r.id} {r.outcome}</strong><p>{r.explanation}</p><time dateTime={r.created}>{r.created}</time></li>)}</ol>}</section>
    <footer>Reference implementation. Do not use real customer or operational data.</footer>
  </main>;
}
createRoot(document.getElementById("root")).render(<App />);
