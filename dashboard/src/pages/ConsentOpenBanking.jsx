import { CheckCircle2, Link2, ShieldOff, XCircle } from "lucide-react";
import { useState } from "react";
import { Badge, Button, Panel } from "../components/ui.jsx";
import { api } from "../lib/api.js";

const AA_FEATURES = [
  "monthly_credits_avg", "monthly_debits_avg", "bounce_count_6m",
  "existing_emi_outflow", "discretionary_spend_ratio", "balance_volatility", "foir",
];

export default function ConsentOpenBanking() {
  const [customerId, setCustomerId] = useState("CUST-000001");
  const [consent, setConsent] = useState(null);
  const [features, setFeatures] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const refresh = async (id = customerId) => {
    setError(null);
    try {
      const [c, f] = await Promise.all([api.getConsent(id), api.getFeatures(id)]);
      setConsent(c);
      setFeatures(f);
    } catch (e) {
      setError(e.message);
    }
  };

  const withBusy = (fn) => async () => {
    setBusy(true);
    try {
      await fn();
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const requestConsent = withBusy(() => api.requestConsent(customerId));
  const approveConsent = withBusy(() => api.approveConsent(customerId));
  const revokeConsent = withBusy(() => api.revokeConsent(customerId));

  const status = consent?.status || "NONE";
  const tone = status === "ACTIVE" ? "green" : status === "REVOKED" ? "red" : status === "PENDING" ? "amber" : "default";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-gold-bright">Consent & Open Banking</h1>
        <p className="text-slate-400 text-sm mt-1">
          Sahamati / ReBIT Account Aggregator consent-artefact lifecycle — PENDING → ACTIVE → REVOKED.
        </p>
      </div>

      <Panel>
        <div className="flex items-end gap-3">
          <div>
            <label className="text-[11px] uppercase text-slate-400">Customer ID</label>
            <input
              value={customerId} onChange={(e) => setCustomerId(e.target.value)}
              className="block mt-1 bg-navy-panel border border-gold/20 rounded-md px-3 py-2 text-sm w-56 focus:outline-none focus:border-gold/60"
            />
          </div>
          <Button onClick={() => refresh()}>Load status</Button>
        </div>
      </Panel>

      {error && <div className="text-rose-400 text-sm bg-rose-500/10 border border-rose-500/30 rounded-md px-4 py-2">{error}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Panel title="Consent artefact" subtitle={consent?.consent_id || consent?.consent_handle || "no consent on record"}>
          <div className="flex items-center gap-3 mb-5">
            <Badge tone={tone}>{status}</Badge>
            {consent?.customer_vua && <span className="text-xs text-slate-400 font-mono-num">{consent.customer_vua}</span>}
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="default" disabled={busy || status === "ACTIVE"} onClick={requestConsent}>
              <span className="flex items-center gap-2"><Link2 size={14} /> Request consent</span>
            </Button>
            <Button variant="solid" disabled={busy || status !== "PENDING"} onClick={approveConsent}>
              <span className="flex items-center gap-2"><CheckCircle2 size={14} /> Approve (simulate AA app)</span>
            </Button>
            <Button variant="danger" disabled={busy || status !== "ACTIVE"} onClick={revokeConsent}>
              <span className="flex items-center gap-2"><ShieldOff size={14} /> Revoke consent</span>
            </Button>
          </div>
          <p className="text-[11px] text-slate-500 mt-4 leading-relaxed">
            Real ECDH key exchange and JWS-signed artefacts are omitted in this sandbox
            (<code className="font-mono-num">keyMaterial: &lt;ECDH-omitted-in-sandbox&gt;</code>) — the
            state machine (request → approve → active → revoke) mirrors the real AA network faithfully.
          </p>
        </Panel>

        <Panel title="Bank-statement features" subtitle="AA-derived, consent-gated">
          <div className="space-y-1.5">
            {AA_FEATURES.map((name) => {
              const fresh = features?.freshness?.find((f) => f.feature_name === name);
              const available = fresh?.is_available;
              return (
                <div key={name} className={`flex items-center justify-between px-3 py-2 rounded-md border ${available ? "border-emerald-500/30 bg-emerald-500/5" : "border-white/5 bg-white/[0.02] opacity-50"}`}>
                  <span className="text-sm text-slate-300">{name}</span>
                  {available ? (
                    <span className="font-mono-num text-xs text-emerald-400">
                      {typeof features.features[name] === "number" ? features.features[name].toLocaleString(undefined, { maximumFractionDigits: 2 }) : "—"}
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-xs text-rose-400"><XCircle size={12} /> gap</span>
                  )}
                </div>
              );
            })}
          </div>
          {!features && <p className="text-sm text-slate-500 mt-2">Load a customer to see feature availability.</p>}
        </Panel>
      </div>
    </div>
  );
}
