from enum import StrEnum


class CausalAxis(StrEnum):
    ENTITY = "Entity"
    INTENT = "Intent"
    TIMING = "Timing"


NOT_CODED = "Not coded"

CAUSAL_LABELS = {
    CausalAxis.ENTITY: {
        "Human": "1 - Human",
        "AI": "2 - AI",
        "Other": "3 - Other",
        NOT_CODED: "4 - Not coded",
    },
    CausalAxis.INTENT: {
        "Intentional": "1 - Intentional",
        "Unintentional": "2 - Unintentional",
        "Other": "3 - Other",
        NOT_CODED: "4 - Not coded",
    },
    CausalAxis.TIMING: {
        "Pre-deployment": "1 - Pre-deployment",
        "Post-deployment": "2 - Post-deployment",
        "Other": "3 - Other",
        NOT_CODED: "4 - Not coded",
    },
}

DOMAIN_LABELS = {
    "1": "1. Discrimination & Toxicity",
    "2": "2. Privacy & Security",
    "3": "3. Misinformation",
    "4": "4. Malicious Actors & Misuse",
    "5": "5. Human-Computer Interaction",
    "6": "6. Socioeconomic and Environmental",
    "7": "7. AI System Safety, Failures, & Limitations",
}

UNCLASSIFIED_DOMAIN = "X"
UNCLASSIFIED_SUBDOMAIN = "X.1"

SUBDOMAIN_LABELS = {
    "1.1": "1.1 > Unfair discrimination and misrepresentation",
    "1.2": "1.2 > Exposure to toxic content",
    "1.3": "1.3 > Unequal performance across groups",
    "1.X": "1.0 > Discrimination & Toxicity",
    "2.1": (
        "2.1 > Compromise of privacy by leaking or correctly inferring sensitive "
        + "information"
    ),
    "2.2": "2.2 > AI system security vulnerabilities and attacks",
    "2.X": "2.0 > Privacy & Security",
    "3.1": "3.1 > False or misleading information",
    "3.2": "3.2 > Pollution of information ecosystem and loss of consensus reality",
    "3.X": "3.0 > Misinformation",
    "4.1": "4.1 > Disinformation, surveillance, and influence at scale",
    "4.2": "4.2 > Cyberattacks, weapon development or use, and mass harm",
    "4.3": "4.3 > Fraud, scams, and targeted manipulation",
    "4.X": "4.0 > Malicious use",
    "5.1": "5.1 > Overreliance and unsafe use",
    "5.2": "5.2 > Loss of human agency and autonomy",
    "6.1": "6.1 > Power centralization and unfair distribution of benefits",
    "6.2": "6.2 > Increased inequality and decline in employment quality",
    "6.3": "6.3 > Economic and cultural devaluation of human effort",
    "6.4": "6.4 > Competitive dynamics",
    "6.5": "6.5 > Governance failure",
    "6.6": "6.6 > Environmental harm",
    "6.X": "6.0 > Socioeconomic & Environmental",
    "7.1": "7.1 > AI pursuing its own goals in conflict with human goals or values",
    "7.2": "7.2 > AI possessing dangerous capabilities",
    "7.3": "7.3 > Lack of capability or robustness",
    "7.4": "7.4 > Lack of transparency or interpretability",
    "7.5": "7.5 > AI welfare and rights",
    "7.6": "7.6 > Multi-agent risks",
    "7.X": "7.0 > AI system safety, failures, & limitations",
    "X.1": "X.1 > Excluded",
}


def causal_label(axis: CausalAxis, name: str) -> str:
    """The published label for a causal taxonomy value, given its Airtable name."""
    labels = CAUSAL_LABELS[axis]
    if name not in labels:
        raise ValueError(f"{name!r} is not a published {axis} value")
    return labels[name]


def domain_label(code: str) -> str | None:
    """The published label for a domain code. Unclassified risks publish none."""
    if code == UNCLASSIFIED_DOMAIN:
        return None
    if code not in DOMAIN_LABELS:
        raise ValueError(f"{code!r} is not a published domain")
    return DOMAIN_LABELS[code]


def subdomain_label(code: str) -> str:
    """The published label for a subdomain code, which can differ from Airtable's.

    A subdomain `N.X`, for risks that fit domain N but none of its subdomains, is
    published as `N.0`.
    """
    if code not in SUBDOMAIN_LABELS:
        raise ValueError(f"{code!r} is not a published subdomain")
    return SUBDOMAIN_LABELS[code]
