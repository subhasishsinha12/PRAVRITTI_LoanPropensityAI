"""Personalised message template library (8 templates across products +
guard states) with slots for name/product/amount/rate-band/reason-hook."""

PRODUCT_LABELS = {"PL": "Personal Loan", "HL": "Home Loan", "LAP": "Loan Against Property", "BL": "Business Loan"}
RATE_BANDS = {"PL": "11.5%-13.5% p.a.", "HL": "8.5%-9.5% p.a.", "LAP": "9.5%-11% p.a.", "BL": "12%-15% p.a."}

OFFER_TEMPLATES = {
    "PL": "Hi {name}, based on your relationship with us, you're pre-approved for a Personal Loan up to Rs {amount:,.0f} at {rate_band} over {tenor} months — {reason_hook}. Tap to check your exact offer.",
    "HL": "Hi {name}, you may pre-qualify for a Home Loan up to Rs {amount:,.0f} at {rate_band} over {tenor} months — {reason_hook}. Let's help you find your home.",
    "LAP": "Hi {name}, unlock funds against your property up to Rs {amount:,.0f} at {rate_band} over {tenor} months — {reason_hook}.",
    "BL": "Hi {name}, grow your business with a Business Loan up to Rs {amount:,.0f} at {rate_band} over {tenor} months — {reason_hook}.",
}

SOFT_TEMPLATES = {
    "PL": "Hi {name}, a Personal Loan tailored to your profile may be available — {reason_hook}. Check your eligibility in the app.",
    "HL": "Hi {name}, thinking about a home? Explore Home Loan options tailored to your profile — {reason_hook}.",
    "LAP": "Hi {name}, explore how much you could unlock against your property — {reason_hook}.",
    "BL": "Hi {name}, explore Business Loan options that could support your growth — {reason_hook}.",
}

RM_BRIEF_TEMPLATE = "RM outreach for {name}: {product_label} interest signal — {reason_hook}. Suggested offer: Rs {amount:,.0f} at {rate_band}."

REVIEW_TEMPLATE = "{name}'s application has been routed for manual review — {reason}."

CONSENT_REQUEST_TEMPLATE = "Hi {name}, connect your bank statements via Account Aggregator to unlock a sharper, faster pre-approval — takes under a minute."


def offer_message(product: str, name: str, amount: float, tenor: int, reason_hook: str) -> str:
    return OFFER_TEMPLATES[product].format(
        name=name, amount=amount, rate_band=RATE_BANDS[product], tenor=tenor, reason_hook=reason_hook,
    )


def soft_message(product: str, name: str, reason_hook: str) -> str:
    return SOFT_TEMPLATES[product].format(name=name, reason_hook=reason_hook)


def rm_brief(product: str, name: str, amount: float, reason_hook: str) -> str:
    return RM_BRIEF_TEMPLATE.format(
        name=name, product_label=PRODUCT_LABELS[product], amount=amount, rate_band=RATE_BANDS[product],
        reason_hook=reason_hook,
    )
