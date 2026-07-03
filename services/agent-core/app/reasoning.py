"""Pluggable reasoning layer. `ReasoningProvider` is the swappable interface;
`TemplateReasoner` (deterministic, no external calls) is the default used by
the demo. `AnthropicReasoner` is a stub wired to `ANTHROPIC_API_KEY` for
teams that want LLM-narrated reasoning traces instead of templated ones —
it is not required for the prototype to run.
"""
import os
from typing import Protocol

GUARDS = {
    "min_bureau_preapproved": 700,
    "max_foir": 0.55,
    "fraud_review_threshold": 0.30,
    "cool_off_days": 14,
}


class ReasoningProvider(Protocol):
    def reason(self, context: dict) -> list[str]: ...


def _level(value: float, low: float, high: float) -> str:
    if value >= high:
        return "HIGH"
    if value <= low:
        return "LOW"
    return "MEDIUM"


class TemplateReasoner:
    """Deterministic, ordered rules engine producing a human-readable trace."""

    def reason(self, context: dict) -> list[str]:
        scores = context["scores"]
        features = context["features"]
        gaps = context.get("gaps", [])
        days_since_last_outreach = context.get("days_since_last_outreach")
        trace: list[str] = []

        pl, hl, lap, bl = scores.get("propensity_pl", 0), scores.get("propensity_hl", 0), \
            scores.get("propensity_lap", 0), scores.get("propensity_bl", 0)
        approval = scores.get("approval_probability", 0)
        fraud = scores.get("fraud_score", 0)
        emi_headroom = scores.get("affordability_emi", 0)

        trace.append(
            f"PL propensity {pl:.2f} {_level(pl, 0.2, 0.6)}; HL {hl:.2f} {_level(hl, 0.1, 0.4)}; "
            f"LAP {lap:.2f} {_level(lap, 0.1, 0.4)}; BL {bl:.2f} {_level(bl, 0.1, 0.4)}"
        )
        trace.append(f"Approval probability {approval:.2f} {_level(approval, 0.4, 0.75)}; fraud score {fraud:.2f} {_level(fraud, 0.10, 0.30)}")
        trace.append(f"Affordability headroom Rs {emi_headroom:,.0f}/mo")

        if gaps:
            trace.append(f"Gap: AA consent not ACTIVE -> {len(gaps)} bank-statement features unavailable ({', '.join(gaps[:3])}...)")
        else:
            trace.append("AA consent ACTIVE -> full bank-statement feature set available")

        bureau_score = features.get("bureau_score", 0)
        preapproved = bureau_score >= GUARDS["min_bureau_preapproved"]
        trace.append(f"Guard: bureau score {bureau_score} {'>=' if preapproved else '<'} {GUARDS['min_bureau_preapproved']} pre-approval threshold -> {'PASS' if preapproved else 'SOFT OFFER ONLY'}")

        foir = features.get("foir")
        if foir is not None:
            foir_ok = foir <= GUARDS["max_foir"]
            trace.append(f"Guard: FOIR {foir:.0%} {'<=' if foir_ok else '>'} {GUARDS['max_foir']:.0%} ceiling -> {'PASS' if foir_ok else 'FAIL — route to review'}")

        fraud_ok = fraud <= GUARDS["fraud_review_threshold"]
        trace.append(f"Guard: fraud {fraud:.2f} {'<=' if fraud_ok else '>'} {GUARDS['fraud_review_threshold']} review threshold -> {'PASS' if fraud_ok else 'FAIL — route to review'}")

        if days_since_last_outreach is not None:
            cool_off_ok = days_since_last_outreach >= GUARDS["cool_off_days"]
            trace.append(f"Guard: {days_since_last_outreach}d since last outreach {'>=' if cool_off_ok else '<'} {GUARDS['cool_off_days']}d cool-off -> {'PASS' if cool_off_ok else 'FAIL — hold'}")
        else:
            trace.append("Guard: no prior outreach on record -> cool-off PASS")

        return trace


class AnthropicReasoner:
    """Stub LLM-backed reasoner. Wired to ANTHROPIC_API_KEY; produces the same
    kind of trace lines as TemplateReasoner but narrated by the model. Not
    required for the demo — falls back to TemplateReasoner if no key/SDK.
    """

    def __init__(self, model: str = "claude-sonnet-5"):
        self.model = model
        self.api_key = os.environ.get("ANTHROPIC_API_KEY")
        self._fallback = TemplateReasoner()

    def reason(self, context: dict) -> list[str]:
        if not self.api_key:
            return self._fallback.reason(context)
        try:
            import anthropic  # optional dependency, only needed for this path

            client = anthropic.Anthropic(api_key=self.api_key)
            base_trace = self._fallback.reason(context)
            prompt = (
                "Rewrite these underwriting reasoning lines as a concise, professional "
                "narrative for a relationship manager. Keep every number. One line per fact:\n"
                + "\n".join(base_trace)
            )
            resp = client.messages.create(
                model=self.model, max_tokens=400,
                messages=[{"role": "user", "content": prompt}],
            )
            text = "".join(block.text for block in resp.content if hasattr(block, "text"))
            lines = [line.strip("- ") for line in text.splitlines() if line.strip()]
            return lines or base_trace
        except Exception:
            return self._fallback.reason(context)


def get_reasoner() -> ReasoningProvider:
    provider = os.environ.get("REASONING_PROVIDER", "template").lower()
    if provider == "anthropic":
        return AnthropicReasoner()
    return TemplateReasoner()
