import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Panel, StatCard } from "../components/ui.jsx";
import { api } from "../lib/api.js";

export default function LearningLoop() {
  const [summary, setSummary] = useState([]);
  const [feed, setFeed] = useState([]);

  const load = async () => {
    const [s, f] = await Promise.all([
      api.getLearningSummary().catch(() => ({ channels: [] })),
      api.getFeed(null, 200).catch(() => ({ events: [] })),
    ]);
    setSummary(s.channels || []);
    setFeed(f.events || []);
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, []);

  const totalSent = summary.reduce((a, c) => a + c.sent, 0);
  const totalResponded = summary.reduce((a, c) => a + c.responded, 0);
  const totalApplied = summary.reduce((a, c) => a + c.applied, 0);

  const chartData = summary.map((c) => ({
    channel: c.channel, "Response rate %": Math.round(c.response_rate * 100), "Apply rate %": Math.round(c.apply_rate * 100),
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-gold-bright">Learning Loop</h1>
        <p className="text-slate-400 text-sm mt-1">Outreach → response → application funnel, feeding channel-mix decisions back into the agent.</p>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <StatCard label="Total sent" value={totalSent} />
        <StatCard label="Total responded" value={totalResponded} tone="gold" />
        <StatCard label="Total applied" value={totalApplied} tone="green" />
      </div>

      <Panel title="Response & apply rate by channel">
        {chartData.length === 0 ? (
          <p className="text-sm text-slate-500 py-8 text-center">No outreach sent yet — run agent cycles from Command Centre.</p>
        ) : (
          <div style={{ width: "100%", height: 280 }}>
            <ResponsiveContainer>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B2F4A" />
                <XAxis dataKey="channel" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ background: "#132238", border: "1px solid rgba(201,162,39,0.3)", fontSize: 12 }} />
                <Bar dataKey="Response rate %" fill="#C9A227" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Apply rate %" fill="#34d399" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Panel>

      <Panel title="Channel summary">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-400 text-xs uppercase border-b border-white/10">
              <th className="py-2">Channel</th><th>Sent</th><th>Responded</th><th>Applied</th><th>Response rate</th><th>Apply rate</th>
            </tr>
          </thead>
          <tbody>
            {summary.map((c) => (
              <tr key={c.channel} className="border-b border-white/5">
                <td className="py-2 font-mono-num text-gold-bright">{c.channel}</td>
                <td className="font-mono-num">{c.sent}</td>
                <td className="font-mono-num">{c.responded}</td>
                <td className="font-mono-num">{c.applied}</td>
                <td className="font-mono-num">{(c.response_rate * 100).toFixed(1)}%</td>
                <td className="font-mono-num">{(c.apply_rate * 100).toFixed(1)}%</td>
              </tr>
            ))}
            {summary.length === 0 && <tr><td colSpan={6} className="text-slate-500 py-4 text-center">No data yet.</td></tr>}
          </tbody>
        </table>
      </Panel>

      <Panel title="Recent outreach feed">
        <div className="max-h-72 overflow-y-auto space-y-1.5">
          {feed.slice(0, 30).map((e) => (
            <div key={e.event_id} className="flex items-center justify-between text-xs border-b border-white/5 py-1.5">
              <span className="font-mono-num text-slate-300">{e.customer_id}</span>
              <span className="text-slate-400">{e.channel}</span>
              <span className="text-slate-500">{e.status}{e.response ? ` · ${e.response}` : ""}</span>
              <span className="text-slate-500 font-mono-num">{new Date(e.sent_at).toLocaleTimeString()}</span>
            </div>
          ))}
          {feed.length === 0 && <p className="text-sm text-slate-500">No events yet.</p>}
        </div>
      </Panel>
    </div>
  );
}
