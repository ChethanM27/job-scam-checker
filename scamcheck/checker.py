"""
Run every rule, add up the points, and turn the total into a risk level.

Scoring is a plain sum capped at 100, so it is easy to explain: each red flag
adds its points from rules.POINTS. No weights are learned.
"""

from dataclasses import asdict

from .rules import RULES, Listing

# Risk bands. A single payment request (45) or lookalike domain (40) is enough
# on its own to reach "high"; weak signals need to stack up.
HIGH_RISK = 40
MEDIUM_RISK = 20


def risk_level(score: int) -> str:
    if score >= HIGH_RISK:
        return "high"
    if score >= MEDIUM_RISK:
        return "medium"
    return "low"


def check(text, website="", email="", postings=None, hires=None) -> dict:
    """
    The one function the UI and the evaluator call.
    Returns {"score", "level", "likely_scam", "unclear", "flags": [...]}.
    """
    listing = Listing(text=text or "", website=website or "", email=email or "",
                      postings=postings, hires=hires)
    flags = [f for f in (rule(listing) for rule in RULES) if f is not None]
    score = min(100, sum(f.points for f in flags))
    level = risk_level(score)
    return {
        "score": score,
        "level": level,
        "likely_scam": score >= HIGH_RISK,
        # The medium band is where rules alone can't decide. If an LLM layer is
        # added later, these are the only listings it should be asked about.
        "unclear": level == "medium",
        "flags": [asdict(f) for f in flags],
    }
