import { useEffect, useState } from "react";
import { Badge, Panel } from "../components/ui.jsx";
import { api } from "../lib/api.js";

const ACTION_TONE = {
  SEND_OUTREACH: "gold", NOTIFY_RM: "gold", REQUEST_AA_CONSENT: "amber",
  ROUTE_TO_REVIEW: "red", INITIATE_LOS: "green", NO_ACTION: "default",
};

export default function AgentDecisions() {
  const [cycles, setCycles] = useState([]);
  const [filter, setFilter] = useState("ALL");
  const [selected, setSelected] = useState(null);
  const [auditRecord, setAuditRecord] = useState(null);

  const load = async () => {
    const a = await api.getActivity(null, 100).catch(() => ({ cycles: [] }));
    setCycles(a.cycles || []);
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, []);

  const openAudit = async (c) => {
    setSelected(c);
    setAuditRecord(null);
    try {
      const rec = await api.getAuditRecord(c.audit_id);
      setAuditRecord(rec);
    } catch (e) {
      setAuditRecord({ error: e.message });
    }
  };

  const filtered = filter === "ALL" ? cycles : cycles.filter((c) => c.decision?.action_type === filter);
  const actionTypes = ["ALL", ...new Set(cycles.map((c) => c.decision?.action_type).filter(Boolean))];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-gold-bright">Agent Decisions</h1>
        <p className="text-slate-400 text-sm mt-1">Next-best-action queue with runner-up context and full audit drill-down.</p>
      </div>

      <div className="flex flex-wrap gap-2">
        {actionTypes.map((a) => (
          <button
            key={a}
            onClick={() => setFilter(a)}
            className={`text-xs px-3 py-1.5 rounded-md border ${filter === a ? "border-gold bg-gold/10 text-gold-bright" : "border-white/10 text-slate-400 hover:border-gold/30"}`}
          >
            {a}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Panel title="Decisions" className="lg:col-span-2">
          <div className="space-y-2 max-h-[32rem] overflow-y-auto">
            {filtered.length === 0 && <p className="text-sm text-slate-500 py-4 text-center">No decisions match this filter.</p>}
            {filtered.map((c) => (
              <button
                key={c.cycle_id}
                onClick={() => openAudit(c)}
                className={`w-full text-left border rounded-md px-4 py-3 transition-colors ${selected?.cycle_id === c.cycle_id ? "border-gold/60 bg-gold/5" : "border-white/10 hover:border-gold/30"}`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-mono-num text-gold-bright text-sm">{c.customer_id}</span>
                    <Badge tone={ACTION_TONE[c.decision?.action_type] || "default"}>{c.decision?.action_type}</Badge>
                    {c.decision?.product && <Badge>{c.decision.product}</Badge>}
                  </div>
                  <span className="text-[11px] text-slate-500 font-mono-num">{new Date(c.created_at).toLocaleString()}</span>
                </div>
                {c.decision?.message_text && <p className="text-xs text-slate-400 mt-1.5 line-clamp-2">{c.decision.message_text}</p>}
                {c.decision?.runners_up?.length > 0 && (
                  <div className="flex gap-2 mt-2">
                    {c.decision.runners_up.map((r, i) => (
                      <span key={i} className="text-[10px] font-mono-num text-slate-500 border border-white/10 rounded px-1.5 py-0.5">
                        runner-up: {r.product} EV {r.expected_value}
                      </span>
                    ))}
                  </div>
                )}
              </button>
            ))}
          </div>
        </Panel>

        <Panel title="Audit record" subtitle={selected ? selected.audit_id : "Select a decision"}>
          {!auditRecord && <p className="text-sm text-slate-500">Nothing selected yet.</p>}
          {auditRecord?.error && <p className="text-sm text-rose-400">{auditRecord.error}</p>}
          {auditRecord && !auditRecord.error && (
            <div className="space-y-3 text-xs">
              <div>
                <div className="text-slate-400 uppercase text-[10px]">Snapshot hash</div>
                <div className="font-mono-num text-gold-bright">{auditRecord.snapshot_hash}</div>
              </div>
              <div>
                <div className="text-slate-400 uppercase text-[10px]">Model versions</div>
                <div className="font-mono-num text-slate-300 space-y-0.5">
                  {Object.entries(auditRecord.model_versions || {}).map(([k, v]) => <div key={k}>{k}: {v}</div>)}
                </div>
              </div>
              <div>
                <div className="text-slate-400 uppercase text-[10px]">Reasoning trace</div>
                <div className="font-mono-num text-slate-300 space-y-0.5 max-h-40 overflow-y-auto">
                  {auditRecord.reasoning_trace?.map((l, i) => <div key={i}>&gt; {l}</div>)}
                </div>
              </div>
              {auditRecord.override && (
                <div className="border-t border-white/10 pt-2">
                  <div className="text-slate-400 uppercase text-[10px]">HITL override</div>
                  <div className="text-slate-300">{auditRecord.override.action} by {auditRecord.override.actor}</div>
                  <div className="text-slate-500 italic">"{auditRecord.override.comment}"</div>
                </div>
              )}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
