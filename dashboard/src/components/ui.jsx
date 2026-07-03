export function Panel({ title, subtitle, children, className = "", right = null }) {
  return (
    <div className={`panel rounded-lg p-5 ${className}`}>
      {(title || right) && (
        <div className="flex items-start justify-between mb-3">
          <div>
            {title && <h3 className="font-display text-xl text-gold-bright leading-tight">{title}</h3>}
            {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
          </div>
          {right}
        </div>
      )}
      {children}
    </div>
  );
}

export function StatCard({ label, value, hint, tone = "default" }) {
  const toneClass = {
    default: "text-slate-100",
    gold: "text-gold-bright",
    green: "text-emerald-400",
    amber: "text-amber-400",
    red: "text-rose-400",
  }[tone];
  return (
    <div className="panel rounded-lg px-5 py-4">
      <div className="text-[11px] uppercase tracking-wider text-slate-400">{label}</div>
      <div className={`font-mono-num text-2xl mt-1 ${toneClass}`}>{value}</div>
      {hint && <div className="text-[11px] text-slate-500 mt-1">{hint}</div>}
    </div>
  );
}

export function Badge({ children, tone = "default" }) {
  const toneClass = {
    default: "bg-white/5 text-slate-300 border-white/10",
    gold: "bg-gold/10 text-gold-bright border-gold/30",
    green: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
    amber: "bg-amber-500/10 text-amber-400 border-amber-500/30",
    red: "bg-rose-500/10 text-rose-400 border-rose-500/30",
  }[tone];
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-mono-num border ${toneClass}`}>
      {children}
    </span>
  );
}

export function Button({ children, onClick, variant = "default", disabled, className = "" }) {
  const base = "px-3.5 py-1.5 rounded-md text-sm transition-colors border disabled:opacity-40 disabled:cursor-not-allowed";
  const variants = {
    default: "border-gold/40 text-gold-bright hover:bg-gold/10",
    solid: "border-gold bg-gold/90 text-navy font-medium hover:bg-gold",
    ghost: "border-transparent text-slate-300 hover:text-gold-bright hover:bg-white/5",
    danger: "border-rose-500/40 text-rose-400 hover:bg-rose-500/10",
  };
  return (
    <button onClick={onClick} disabled={disabled} className={`${base} ${variants[variant]} ${className}`}>
      {children}
    </button>
  );
}

export function Gauge({ label, value, max = 1, format = (v) => `${Math.round(v * 100)}%` }) {
  const pct = Math.max(0, Math.min(1, value / max));
  const color = pct > 0.66 ? "#34d399" : pct > 0.33 ? "#C9A227" : "#fb7185";
  const circumference = 2 * Math.PI * 34;
  return (
    <div className="flex flex-col items-center">
      <svg width="90" height="90" viewBox="0 0 90 90">
        <circle cx="45" cy="45" r="34" fill="none" stroke="#1B2F4A" strokeWidth="8" />
        <circle
          cx="45" cy="45" r="34" fill="none" stroke={color} strokeWidth="8" strokeLinecap="round"
          strokeDasharray={circumference} strokeDashoffset={circumference * (1 - pct)}
          transform="rotate(-90 45 45)"
        />
        <text x="45" y="50" textAnchor="middle" className="font-mono-num" fontSize="16" fill="#e2e8f0">
          {format(value)}
        </text>
      </svg>
      <div className="text-xs text-slate-400 mt-1 text-center">{label}</div>
    </div>
  );
}

export function ReasonBar({ code }) {
  const positive = code.direction === "positive";
  const width = Math.min(100, Math.abs(code.impact_pct));
  return (
    <div className="flex items-center gap-3 py-1.5">
      <div className="w-40 shrink-0 text-xs text-slate-300 truncate" title={code.human_label}>{code.human_label}</div>
      <div className="flex-1 h-4 bg-white/5 rounded relative overflow-hidden">
        <div
          className={`h-full rounded ${positive ? "bg-emerald-500/70" : "bg-rose-500/70"}`}
          style={{ width: `${width}%`, marginLeft: positive ? "50%" : `${50 - width}%` }}
        />
        <div className="absolute left-1/2 top-0 bottom-0 w-px bg-white/20" />
      </div>
      <div className={`w-14 text-right font-mono-num text-xs ${positive ? "text-emerald-400" : "text-rose-400"}`}>
        {code.impact_pct > 0 ? "+" : ""}{code.impact_pct}%
      </div>
    </div>
  );
}
