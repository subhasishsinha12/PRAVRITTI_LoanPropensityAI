import { AlertTriangle, PlayCircle, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Panel, StatCard } from "../components/ui.jsx";
import { api } from "../lib/api.js";

const PRODUCTS = ["pl", "hl", "lap", "bl"];

export default function CommandCentre() {
  const [customers, setCustomers] = useState([]);
  const [scores, setScores] = useState({});
  const [activity, setActivity] = useState([]);
  const [hitlCount, setHitlCount] = useState(0);
  const [drift, setDrift] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadStatic = async () => {
    try {
      const [hitl, driftLatest] = await Promise.all([
        api.getHitlQueue("PENDING").catch(() => ({ items: [] })),
        api.getDriftLatest().catch(() => null),
      ]);
      setHitlCount(hitl.items?.length || 0);
      setDrift(driftLatest);
    } catch (e) {
      /* non-fatal */
    }
  };

  const loadActivity = async () => {
    try {
      const a = await api.getActivity(null, 20);
      setActivity(a.cycles || []);
    } catch (e) {
      /* non-fatal */
    }
  };

  const scorePortfolio = async () => {
    setLoading(true);
    setError(null);
    try {
      const dir = await api.listCustomers(20);
      setCustomers(dir.customers || []);
      const ids = (dir.customers || []).map((c) => c.customerId);
      const batch = await api.scoreBatch(ids);
      setScores(batch.scores || {});
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const runAgentOn = async (customerId) => {
    try {
      await api.runAgent(customerId);
      await loadActivity();
      await loadStatic();
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    loadStatic();
    loadActivity();
    const t = setInterval(() => {
      loadActivity();
      loadStatic();
    }, 6000);
    return () => clearInterval(t);
  }, []);

  const scoredList = Object.entries(scores);
  const highPropensityByProduct = PRODUCTS.reduce((acc, p) => {
    acc[p] = scoredList.filter(([, s]) => s[`propensity_${p}`] > 0.5).length;
    return acc;
  }, {});
  const actionsToday = activity.filter((c) => {
    const d = new Date(c.created_at);
    const now = new Date();
    return d.toDateString() === now.toDateString();
  }).length;

  const opportunities = scoredList
    .map(([customerId, s]) => {
      const best = PRODUCTS.reduce((a, p) => (s[`propensity_${p}`] > (s[`propensity_${a}`] || 0) ? p : a), "pl");
      const cust = customers.find((c) => c.customerId === customerId);
      return {
        customerId, name: cust?.name || customerId, product: best.toUpperCase(),
        propensity: s[`propensity_${best}`], approval: s.approval_probability,
        ev: (s[`propensity_${best}`] || 0) * (s.approval_probability || 0),
      };
    })
    .sort((a, b) => b.ev - a.ev)
    .slice(0, 10);

  const driftTone = drift?.status === "GREEN" ? "green" : drift?.status === "AMBER" ? "amber" : drift?.status === "RED" ? "red" : "default";

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="font-display text-4xl text-gold-bright">Command Centre</h1>
          <p className="text-slate-400 text-sm mt-1">Portfolio pulse across propensity, risk, and agent activity.</p>
        </div>
        <Button variant="solid" onClick={scorePortfolio} disabled={loading}>
          <span className="flex items-center gap-2">
            {loading ? <RefreshCw size={14} className="animate-spin" /> : <PlayCircle size={14} />}
            Score portfolio sample
          </span>
        </Button>
      </div>

      {error && (
        <div className="flex items-center gap-2 text-rose-400 text-sm bg-rose-500/10 border border-rose-500/30 rounded-md px-4 py-2">
          <AlertTriangle size={14} /> {error}
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Customers scored" value={scoredList.length} tone="gold" />
        <StatCard label="High PL propensity" value={highPropensityByProduct.pl || 0} hint=">50% probability" />
        <StatCard label="Actions today" value={actionsToday} />
        <StatCard label="HITL pending" value={hitlCount} tone={hitlCount > 0 ? "amber" : "green"} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Panel title="Opportunity queue" subtitle="EV-ranked (propensity × approval)" className="lg:col-span-2">
          {opportunities.length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">Click "Score portfolio sample" to populate.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-400 text-xs uppercase tracking-wide border-b border-white/10">
                  <th className="py-2">Customer</th><th>Product</th><th>Propensity</th><th>Approval</th><th>EV</th><th></th>
                </tr>
              </thead>
              <tbody>
                {opportunities.map((o) => (
                  <tr key={o.customerId} className="border-b border-white/5 hover:bg-white/5">
                    <td className="py-2">
                      <Link to="/customer" className="text-gold-bright hover:underline">{o.name}</Link>
                      <div className="text-[11px] text-slate-500 font-mono-num">{o.customerId}</div>
                    </td>
                    <td><Badge tone="gold">{o.product}</Badge></td>
                    <td className="font-mono-num">{(o.propensity * 100).toFixed(0)}%</td>
                    <td className="font-mono-num">{(o.approval * 100).toFixed(0)}%</td>
                    <td className="font-mono-num">{o.ev.toFixed(2)}</td>
                    <td><Button variant="ghost" onClick={() => runAgentOn(o.customerId)}>Run agent</Button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <Panel title="Drift status" subtitle="Latest run">
          {drift ? (
            <div className="space-y-2">
              <Badge tone={driftTone}>{drift.status}</Badge>
              <div className="text-xs text-slate-400">Score PSI: <span className="font-mono-num text-slate-200">{drift.score_psi}</span></div>
              <p className="text-[11px] text-slate-500">Run a fresh check from the Governance page.</p>
            </div>
          ) : (
            <p className="text-sm text-slate-500">No drift run yet — see Governance page.</p>
          )}
        </Panel>
      </div>

      <Panel title="Agent activity feed" subtitle="Live — Observe → Reason → Decide → Act → Learn">
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {activity.length === 0 && <p className="text-sm text-slate-500 py-4 text-center">No cycles run yet.</p>}
          {activity.map((c) => (
            <div key={c.cycle_id} className="flex items-center justify-between border-b border-white/5 py-2 text-sm">
              <div>
                <span className="font-mono-num text-gold-bright">{c.customer_id}</span>
                <span className="text-slate-400 ml-3">{c.decision?.action_type}</span>
                {c.decision?.product && <Badge tone="default">{c.decision.product}</Badge>}
              </div>
              <div className="text-[11px] text-slate-500 font-mono-num">{new Date(c.created_at).toLocaleTimeString()}</div>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
