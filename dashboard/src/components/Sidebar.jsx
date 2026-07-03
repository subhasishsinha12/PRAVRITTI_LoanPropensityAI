import { Activity, Banknote, Landmark, LayoutDashboard, ShieldCheck, TrendingUp, Users } from "lucide-react";
import { NavLink } from "react-router-dom";

const NAV = [
  { to: "/", label: "Command Centre", icon: LayoutDashboard },
  { to: "/customer", label: "Customer 360", icon: Users },
  { to: "/decisions", label: "Agent Decisions", icon: Activity },
  { to: "/consent", label: "Consent & Open Banking", icon: Landmark },
  { to: "/governance", label: "Governance", icon: ShieldCheck },
  { to: "/learning", label: "Learning Loop", icon: TrendingUp },
];

export default function Sidebar() {
  return (
    <aside className="w-64 shrink-0 border-r border-gold/15 bg-navy-panel/60 flex flex-col">
      <div className="px-6 py-8">
        <div className="text-4xl font-display text-gold tracking-wide leading-none">प्रवृत्ति</div>
        <div className="mt-1 text-xs font-mono-num tracking-[0.2em] text-slate-400 uppercase">PRAVRITTI</div>
        <div className="mt-1 text-[11px] text-slate-500">Loan Propensity AI</div>
      </div>
      <div className="gold-rule mx-6" />
      <nav className="flex-1 px-3 py-6 space-y-1">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-md text-sm transition-colors ${
                isActive
                  ? "bg-gold/10 text-gold border border-gold/30"
                  : "text-slate-300 border border-transparent hover:bg-white/5 hover:text-gold-bright"
              }`
            }
          >
            <Icon size={16} strokeWidth={1.75} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
      <div className="px-6 py-4 text-[10px] text-slate-500 font-mono-num border-t border-gold/10">
        <Banknote size={12} className="inline mr-1 -mt-0.5" />
        prototype · sandbox data
      </div>
    </aside>
  );
}
