import { useEffect, useState } from "react";
import { Badge, Button, Panel } from "../components/ui.jsx";
import { api } from "../lib/api.js";

function HitlModal({ item, onClose, onResolve }) {
  const [comment, setComment] = useState("");
  const [action, setAction] = useState("approve");
  if (!item) return null;
  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={onClose}>
      <div className="panel rounded-lg p-6 w-full max-w-lg" onClick={(e) => e.stopPropagation()}>
        <h3 className="font-display text-2xl text-gold-bright mb-1">Resolve HITL item</h3>
        <p className="text-xs text-slate-400 mb-4 font-mono-num">{item.customer_id} — {item.reason}</p>
        <div className="flex gap-2 mb-4">
          {["approve", "modify", "reject"].map((a) => (
            <button key={a} onClick={() => setAction(a)} className={`px-3 py-1.5 rounded text-xs border ${action === a ? "border-gold bg-gold/10 text-gold-bright" : "border-white/10 text-slate-400"}`}>
              {a}
            </button>
          ))}
        </div>
        <textarea
          value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Comment (mandatory)..."
          className="w-full bg-navy border border-gold/20 rounded-md px-3 py-2 text-sm h-24 focus:outline-none focus:border-gold/60"
        />
        <div className="flex justify-end gap-2 mt-4">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button variant="solid" disabled={!comment} onClick={() => onResolve(item.hitl_id, action, comment)}>Submit</Button>
        </div>
      </div>
    </div>
  );
}

export default function Governance() {
  const [registry, setRegistry] = useState([]);
  const [drift, setDrift] = useState(null);
  const [fairness, setFairness] = useState(null);
  const [hitlQueue, setHitlQueue] = useState([]);
  const [dataAccess, setDataAccess] = useState([]);
  const [modalItem, setModalItem] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [reg, dr, fr, hq, da] = await Promise.all([
      api.getModelRegistry().catch(() => ({ models: [] })),
      api.getDriftLatest().catch(() => null),
      api.getFairnessLatest().catch(() => null),
      api.getHitlQueue("PENDING").catch(() => ({ items: [] })),
      api.getDataAccess().catch(() => ({ records: [] })),
    ]);
    setRegistry(reg.models || []);
    setDrift(dr);
    setFairness(fr);
    setHitlQueue(hq.items || []);
    setDataAccess((da.records || []).slice(0, 30));
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, []);

  const runDrift = async (inject) => {
    setBusy(true);
    try {
      const r = await api.runDrift(inject);
      setDrift(r);
    } finally {
      setBusy(false);
    }
  };

  const runFairness = async () => {
    setBusy(true);
    try {
      const r = await api.runFairness();
      setFairness(r);
    } finally {
      setBusy(false);
    }
  };

  const resolveHitl = async (id, action, comment) => {
    await api.resolveHitl(id, action, "compliance-officer", comment);
    setModalItem(null);
    await load();
  };

  const driftTone = (s) => (s === "GREEN" ? "green" : s === "AMBER" ? "amber" : s === "RED" ? "red" : "default");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-gold-bright">Governance</h1>
        <p className="text-slate-400 text-sm mt-1">Model registry, drift, fairness, human-in-the-loop, and DPDP data access.</p>
      </div>

      <Panel title="Model registry" subtitle="Champion versions, metrics vs. gate">
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
          {registry.map((m) => (
            <div key={m.model} className="border border-white/10 rounded-md px-4 py-3">
              <div className="flex items-center justify-between">
                <span className="font-mono-num text-sm text-gold-bright">{m.model}</span>
                <Badge tone={m.status === "PASS" ? "green" : "red"}>{m.status}</Badge>
              </div>
              <div className="text-xs text-slate-400 mt-1">{m.metric}: <span className="font-mono-num text-slate-200">{m.value}</span> (gate {m.gate})</div>
              <div className="text-[10px] text-slate-500 mt-1">{m.registry_status} · {m.data_hash}</div>
            </div>
          ))}
          {registry.length === 0 && <p className="text-sm text-slate-500 col-span-3">No registry entries yet — run `make train`.</p>}
        </div>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Panel
          title="Drift monitor"
          right={
            <div className="flex gap-2">
              <Button disabled={busy} onClick={() => runDrift(false)}>Run check</Button>
              <Button disabled={busy} variant="danger" onClick={() => runDrift(true)}>Inject drift (demo)</Button>
            </div>
          }
        >
          {drift ? (
            <div>
              <Badge tone={driftTone(drift.status)}>{drift.status}</Badge>
              <div className="mt-3 space-y-1.5">
                {Object.entries(drift.psi_by_feature || {}).map(([f, v]) => (
                  <div key={f} className="flex items-center gap-2 text-xs">
                    <span className="w-40 text-slate-400 truncate">{f}</span>
                    <div className="flex-1 h-2 bg-white/5 rounded overflow-hidden">
                      <div
                        className={`h-full ${v < 0.1 ? "bg-emerald-500" : v < 0.25 ? "bg-amber-500" : "bg-rose-500"}`}
                        style={{ width: `${Math.min(100, (v / 0.5) * 100)}%` }}
                      />
                    </div>
                    <span className="font-mono-num w-14 text-right">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : <p className="text-sm text-slate-500">No drift run yet.</p>}
        </Panel>

        <Panel title="Fairness" right={<Button disabled={busy} onClick={runFairness}>Run check</Button>}>
          {fairness ? (
            <div className="space-y-4">
              {Object.entries(fairness.results || {}).map(([group, r]) => (
                <div key={group}>
                  <div className="text-xs uppercase text-slate-400 mb-1">{group}</div>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(r.disparate_impact_ratio || {}).map(([k, v]) => (
                      <Badge key={k} tone={v < 0.8 ? "red" : "green"}>{k}: {v}</Badge>
                    ))}
                  </div>
                  {r.flagged_groups?.length > 0 && (
                    <p className="text-[11px] text-rose-400 mt-1">Flagged: {r.flagged_groups.join(", ")}</p>
                  )}
                </div>
              ))}
            </div>
          ) : <p className="text-sm text-slate-500">No fairness run yet.</p>}
        </Panel>
      </div>

      <Panel title="HITL queue" subtitle={`${hitlQueue.length} pending`}>
        <div className="space-y-2">
          {hitlQueue.length === 0 && <p className="text-sm text-slate-500">Queue is clear.</p>}
          {hitlQueue.map((item) => (
            <div key={item.hitl_id} className="flex items-center justify-between border border-white/10 rounded-md px-4 py-2.5">
              <div>
                <span className="font-mono-num text-sm text-gold-bright">{item.customer_id}</span>
                <p className="text-xs text-slate-400">{item.reason}</p>
              </div>
              <Button onClick={() => setModalItem(item)}>Review</Button>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="DPDP data-access log" subtitle="Every data pull, source, purpose">
        <div className="max-h-64 overflow-y-auto text-xs space-y-1">
          {dataAccess.map((r) => (
            <div key={r.access_id} className="flex justify-between border-b border-white/5 py-1">
              <span className="font-mono-num text-slate-300">{r.customer_id}</span>
              <span className="text-slate-400">{r.source}</span>
              <span className="text-slate-500 truncate max-w-xs">{r.purpose}</span>
              <span className="text-slate-500 font-mono-num">{new Date(r.accessed_at).toLocaleTimeString()}</span>
            </div>
          ))}
          {dataAccess.length === 0 && <p className="text-slate-500">No data-access records yet.</p>}
        </div>
      </Panel>

      <HitlModal item={modalItem} onClose={() => setModalItem(null)} onResolve={resolveHitl} />
    </div>
  );
}
