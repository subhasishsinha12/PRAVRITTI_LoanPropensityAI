import { Play, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Badge, Button, Gauge, Panel, ReasonBar } from "../components/ui.jsx";
import { api } from "../lib/api.js";

const PRODUCTS = [
  { key: "propensity_pl", label: "Personal Loan", model: "propensity_pl" },
  { key: "propensity_hl", label: "Home Loan", model: "propensity_hl" },
  { key: "propensity_lap", label: "Loan Against Property", model: "propensity_lap" },
  { key: "propensity_bl", label: "Business Loan", model: "propensity_bl" },
];

export default function Customer360() {
  const [query, setQuery] = useState("CUST-000001");
  const [results, setResults] = useState([]);
  const [customerId, setCustomerId] = useState("CUST-000001");
  const [profile, setProfile] = useState(null);
  const [features, setFeatures] = useState(null);
  const [score, setScore] = useState(null);
  const [consent, setConsent] = useState(null);
  const [activity, setActivity] = useState([]);
  const [selectedModel, setSelectedModel] = useState("propensity_pl");
  const [error, setError] = useState(null);

  const search = async () => {
    try {
      const dir = await api.listCustomers(10, query);
      setResults(dir.customers || []);
    } catch (e) {
      setError(e.message);
    }
  };

  const loadCustomer = async (id) => {
    setError(null);
    setCustomerId(id);
    try {
      const [feat, sc, cons, act] = await Promise.all([
        api.getFeatures(id),
        api.score(id),
        api.getConsent(id).catch(() => ({ status: "NONE" })),
        api.getActivity(id, 10).catch(() => ({ cycles: [] })),
      ]);
      setFeatures(feat);
      setScore(sc);
      setConsent(cons);
      setActivity(act.cycles || []);
      const dir = await api.listCustomers(1, id);
      setProfile(dir.customers?.[0] || null);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    loadCustomer(customerId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runAgent = async () => {
    try {
      await api.runAgent(customerId);
      await loadCustomer(customerId);
    } catch (e) {
      setError(e.message);
    }
  };

  const reasonCodes = score?.reason_codes?.[selectedModel] || [];
  const improvements = score?.what_can_improve?.[selectedModel] || [];
  const consentTone = consent?.status === "ACTIVE" ? "green" : consent?.status === "REVOKED" ? "red" : consent?.status === "PENDING" ? "amber" : "default";

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-md">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            value={query} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && search()}
            placeholder="Search by customer ID or name..."
            className="w-full bg-navy-panel border border-gold/20 rounded-md pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-gold/60"
          />
        </div>
        <Button onClick={search}>Search</Button>
      </div>

      {results.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {results.map((r) => (
            <button
              key={r.customerId}
              onClick={() => loadCustomer(r.customerId)}
              className="text-xs px-3 py-1.5 rounded-md border border-gold/20 hover:bg-gold/10 text-slate-300"
            >
              {r.name} <span className="font-mono-num text-slate-500">({r.customerId})</span>
            </button>
          ))}
        </div>
      )}

      {error && <div className="text-rose-400 text-sm bg-rose-500/10 border border-rose-500/30 rounded-md px-4 py-2">{error}</div>}

      {profile && (
        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-display text-4xl text-gold-bright">{profile.name}</h1>
            <p className="text-slate-400 text-sm font-mono-num">{customerId} · {profile.city} · {profile.occupation} · age {profile.age}</p>
          </div>
          <div className="flex items-center gap-3">
            <Badge tone={consentTone}>AA consent: {consent?.status || "NONE"}</Badge>
            <Button variant="solid" onClick={runAgent}><span className="flex items-center gap-2"><Play size={13} />Run agent cycle</span></Button>
          </div>
        </div>
      )}

      {score && (
        <Panel title="Score gauges">
          <div className="grid grid-cols-3 md:grid-cols-6 gap-4">
            <Gauge label="PL propensity" value={score.propensity_pl} />
            <Gauge label="HL propensity" value={score.propensity_hl} />
            <Gauge label="LAP propensity" value={score.propensity_lap} />
            <Gauge label="BL propensity" value={score.propensity_bl} />
            <Gauge label="Approval" value={score.approval_probability} />
            <Gauge label="Fraud" value={score.fraud_score} />
          </div>
          <div className="grid grid-cols-3 gap-4 mt-4 text-sm">
            <div className="panel rounded-md px-4 py-3">
              <div className="text-[11px] text-slate-400 uppercase">Affordability EMI</div>
              <div className="font-mono-num text-lg text-gold-bright">Rs {score.affordability_emi?.toLocaleString(undefined, { maximumFractionDigits: 0 })}/mo</div>
            </div>
            <div className="panel rounded-md px-4 py-3">
              <div className="text-[11px] text-slate-400 uppercase">CLV (36m)</div>
              <div className="font-mono-num text-lg text-gold-bright">Rs {score.clv_36m?.toLocaleString(undefined, { maximumFractionDigits: 0 })}</div>
            </div>
            <div className="panel rounded-md px-4 py-3">
              <div className="text-[11px] text-slate-400 uppercase">Best channel</div>
              <div className="font-mono-num text-lg text-gold-bright">{score.best_channel}</div>
            </div>
          </div>
        </Panel>
      )}

      {score && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Panel
            title="Explainability (SHAP reason codes)"
            subtitle="Signed impact on the selected model's score"
            right={
              <select
                value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)}
                className="bg-navy-panel border border-gold/20 rounded text-xs px-2 py-1 text-slate-300"
              >
                {PRODUCTS.map((p) => <option key={p.model} value={p.model}>{p.label}</option>)}
                <option value="approval">Approval</option>
                <option value="fraud_ews">Fraud/EWS</option>
                <option value="affordability">Affordability</option>
                <option value="clv">CLV</option>
              </select>
            }
          >
            {reasonCodes.length === 0 ? <p className="text-sm text-slate-500">No reason codes.</p> : reasonCodes.map((c, i) => <ReasonBar key={i} code={c} />)}
            {improvements.length > 0 && (
              <div className="mt-4 pt-4 border-t border-white/10">
                <div className="text-xs uppercase text-slate-400 mb-2">What can improve</div>
                {improvements.map((h, i) => (
                  <div key={i} className="text-sm text-slate-300 mb-1.5">
                    <span className="text-gold-bright">{h.human_label}:</span> {h.advice}
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel title="Feature freshness" subtitle="Source + availability per feature">
            <div className="max-h-80 overflow-y-auto space-y-1">
              {features?.freshness?.map((f, i) => (
                <div key={i} className={`flex items-center justify-between text-xs px-2 py-1.5 rounded ${f.is_available ? "" : "opacity-50"}`}>
                  <span className="text-slate-300">{f.feature_name}</span>
                  <div className="flex items-center gap-2">
                    <Badge tone="default">{f.source}</Badge>
                    {f.is_available ? <Badge tone="green">OK</Badge> : <Badge tone="red" title={f.gap_reason}>GAP</Badge>}
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      )}

      <Panel title="Agent reasoning trace" subtitle="Most recent cycles">
        <div className="space-y-4">
          {activity.length === 0 && <p className="text-sm text-slate-500">No cycles yet for this customer.</p>}
          {activity.map((c) => (
            <div key={c.cycle_id} className="border-l-2 border-gold/30 pl-4">
              <div className="text-[11px] text-slate-500 font-mono-num mb-1">{new Date(c.created_at).toLocaleString()} · {c.decision?.action_type}</div>
              <div className="font-mono-num text-xs text-slate-300 space-y-0.5">
                {c.trace?.map((line, i) => <div key={i}>&gt; {line}</div>)}
              </div>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
